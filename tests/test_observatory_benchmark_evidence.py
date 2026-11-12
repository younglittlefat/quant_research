import hashlib
import json

import pandas as pd
import pytest

from quant_research_observatory.benchmark_evidence import load_benchmark_evidence


class Objects:
    def __init__(self, root):
        self.root = root

    def object_path(self, sha):
        return self.root / sha

    def put(self, raw):
        sha = hashlib.sha256(raw).hexdigest()
        self.object_path(sha).write_bytes(raw)
        return {'sha256': sha, 'byte_size': len(raw)}

    def json(self, body):
        return self.put(json.dumps(body).encode())

    def stage_object(self, source, expected=None):
        ref = self.put(source.read_bytes())
        assert expected is None or expected == ref['sha256']
        return ref


def fixture(tmp_path, factors=None, **halt_changes):
    store = Objects(tmp_path)
    parquet = tmp_path / 'factors.parquet'
    pd.DataFrame(factors or [
        {'ts_code': '513100.SH', 'trade_date': '20220112', 'adj_factor': 1.0},
        {'ts_code': '513100.SH', 'trade_date': '20220113', 'adj_factor': 1.0},
        {'ts_code': '513100.SH', 'trade_date': '20220114', 'adj_factor': 5.0019},
    ]).to_parquet(parquet, index=False)
    ref = store.put(parquet.read_bytes())
    mark = dict(code='513100.SH', date='2022-01-13', previous_session='2022-01-12',
                resume_session='2022-01-14', valuation_only=True, observed_quote=False,
                tradable=False, adjusted_value_policy='previous_session_adjusted_close',
                split_ratio=5, previous_raw_close=5.192, raw_valuation_mark=1.0384,
                source_rows=[dict(trade_date='2022-01-13', observed_quote=False, volume=0, close=1.0384)],
                announcement_ref=store.put(b'frozen issuer announcement'))
    mark.update(halt_changes)
    ancillary = store.json({'status': 'received'})
    manifest = dict(schema='observatory_benchmark_evidence.v1', generated_at='2026-11-13',
                    factor_method='current provider vintage', network_calls=2,
                    factors=[dict(code='513100.SH', rows=len(factors or [1, 2, 3]), start='20220112',
                                  end='20220114', ref=ref)],
                    halts=[dict(code=mark['code'], date=mark['date'], ref=store.json(mark))],
                    receipt_ref=ancillary, requests_ref=ancillary, timing_ref=ancillary, collection_ref=ancillary)
    path = tmp_path / 'manifest.json'
    path.write_text(json.dumps(manifest), encoding='utf-8')
    return store, path, manifest


def test_provider_precision_and_nontrading_mark_remain_distinct(tmp_path):
    store, path, _ = fixture(tmp_path)
    result = load_benchmark_evidence(store, path)
    assert result['factors']['513100.SH']['2022-01-14'] == 5.0019
    mark = result['halts']['513100.SH']['2022-01-13']
    assert mark['split_ratio'] == 5  # Issuer ratio is not the provider factor ratio.
    assert mark['tradable'] is False
    assert mark['adjusted_value_policy'] == 'previous_session_adjusted_close'
    assert '2022-01-17' not in result['factors']['513100.SH']
    assert result['source']['mysql_written'] is False


def test_changed_archived_factor_bytes_fail_before_use(tmp_path):
    store, path, manifest = fixture(tmp_path)
    store.object_path(manifest['factors'][0]['ref']['sha256']).write_bytes(b'changed')
    with pytest.raises(ValueError, match='bytes differ'):
        load_benchmark_evidence(store, path)


def test_duplicate_factor_rows_cannot_silently_overwrite(tmp_path):
    rows = [dict(ts_code='513100.SH', trade_date=day, adj_factor=factor)
            for day, factor in [('20220112', 1), ('20220112', 2), ('20220114', 5.0019)]]
    store, path, _ = fixture(tmp_path, factors=rows)
    with pytest.raises(ValueError, match='duplicate'):
        load_benchmark_evidence(store, path)


@pytest.mark.parametrize('change', [dict(tradable=True), dict(split_ratio=5.0019),
                                  dict(previous_session='2022-01-13'),
                                  dict(source_rows=[dict(trade_date='2022-01-13', observed_quote=True,
                                                         volume=100, close=1.0384)])])
def test_halt_requires_exact_source_and_valid_valuation_policy(tmp_path, change):
    store, path, _ = fixture(tmp_path, **change)
    with pytest.raises(ValueError):
        load_benchmark_evidence(store, path)


def test_refresh_pages_at_provider_cap_before_adopting_manifest(tmp_path, monkeypatch):
    from quant_research_observatory import refresh_evidence as module
    monkeypatch.setattr(module, 'PROVIDER_CAP', 2)
    store, path, _ = fixture(tmp_path)
    observed = []

    def query(endpoint, **parameters):
        assert endpoint == 'fund_adj'
        observed.append(parameters)
        days = ['20220114', '20220113'] if parameters['end_date'] == '20220114' else ['20220112']
        return pd.DataFrame([dict(ts_code=parameters['ts_code'], trade_date=day, adj_factor=1.0121)
                             for day in days])

    result = module.refresh(tmp_path / 'collection', path, '20220114', query=query, store=store)
    assert result['network_calls'] == 6
    assert result['rows'] == {code: 3 for code in module.CODES}
    assert [x['end_date'] for x in observed] == ['20220114'] * 3 + ['20220112'] * 3
    loaded = load_benchmark_evidence(store, path)
    assert loaded['factors']['511010.SH']['2022-01-13'] == 1.0121
    assert loaded['halts']['513100.SH']['2022-01-13']['tradable'] is False


@pytest.mark.parametrize('failure', ['duplicate', 'provider_exception', 'out_of_range'])
def test_refresh_failure_preserves_prior_manifest_and_sanitizes_receipt(tmp_path, failure):
    from quant_research_observatory.refresh_evidence import refresh
    store, path, _ = fixture(tmp_path)
    previous = path.read_bytes()
    sensitive = 'credential-value-must-never-be-reported'

    def query(endpoint, **parameters):
        if failure == 'provider_exception':
            raise RuntimeError(sensitive)
        days = ['20220114', '20220114'] if failure == 'duplicate' else ['20220117']
        return pd.DataFrame([dict(ts_code=parameters['ts_code'], trade_date=day, adj_factor=1)
                             for day in days])

    with pytest.raises(RuntimeError, match='previous manifest retained') as caught:
        refresh(tmp_path / 'collection', path, '20220114', query=query, store=store)
    assert sensitive not in str(caught.value)
    assert path.read_bytes() == previous
    receipt = (tmp_path / 'collection/provider-0/receipt.json').read_text(encoding='utf-8')
    assert sensitive not in receipt
    assert json.loads(receipt)['requests'][0]['status'] == 'request_failed'


def test_refresh_uses_only_environment_or_explicit_plain_text_token_file(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace
    from quant_research_observatory.refresh_evidence import _provider_query
    observed = []

    def api(token, timeout):
        observed.append((token, timeout))
        return SimpleNamespace(query=lambda *args, **kwargs: None)

    monkeypatch.setitem(sys.modules, 'tushare', SimpleNamespace(pro_api=api))
    monkeypatch.delenv('TUSHARE_TOKEN', raising=False)
    with pytest.raises(RuntimeError, match='TUSHARE_TOKEN'):
        _provider_query()
    token_path = tmp_path / 'explicit-token.txt'
    token_path.write_text('  file-token-fixture\n', encoding='utf-8')
    _provider_query(token_path)
    monkeypatch.setenv('TUSHARE_TOKEN', ' env-token-fixture ')
    _provider_query(token_path)
    assert observed == [('file-token-fixture', 25), ('env-token-fixture', 25)]
