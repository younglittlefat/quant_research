"""Historical derivation reads signed/native bytes; it never runs an account."""

from hashlib import sha256
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from ops.backtest_service import backfill_trend_attribution as backfill
from quant_research.adapters.central import CentralStore
from quant_research.core.experiment import canonical_hash


def _put(root, raw, name):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return {'path': str(path), 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


class Store:
    def __init__(self):
        self.paths = {}

    def add(self, ref):
        self.paths[ref['sha256']] = Path(ref['path'])

    def resolve(self, digest):
        path = self.paths[digest]
        assert sha256(path.read_bytes()).hexdigest() == digest
        return path


def _account(tmp_path):
    days = pd.to_datetime(['2026-01-02', '2026-01-05', '2026-01-06'])
    frames = {
        'daily_account': pd.DataFrame({'trade_date': days, 'reported_nav': [99., 89., 94.],
                                       'position_count': [1, 1, 1]}),
        'positions': pd.DataFrame({'trade_date': days, 'ts_code': 'ETF',
                                   'market_value': [49., 39., 42.]}),
        'fills': pd.DataFrame({'trade_date': days[:1], 'ts_code': ['ETF'],
                               'fill_notional': [49.], 'cost': [1.]}),
        'corporate_actions': pd.DataFrame({'trade_date': days[2:], 'ts_code': ['ETF'],
                                           'kind': ['dividend_ex'], 'receivable_delta': [2.]}),
        'execution_contract': pd.DataFrame({'initial_cash': [100.]})}
    identity = {'source': 'frozen', 'initial_cash': 100.}
    aid = canonical_hash(identity)
    store = Store()
    tables = {}
    for name, frame in frames.items():
        file = tmp_path / 'accounts' / aid / (name + '.parquet')
        file.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(file, index=False)
        ref = {'path': str(file), 'sha256': sha256(file.read_bytes()).hexdigest(), 'bytes': file.stat().st_size}
        store.add(ref)
        tables[name] = {'file': file.name, 'sha256': ref['sha256'],
                        'rows': len(frame), 'columns': list(frame.columns)}
    manifest = {'identity': identity, 'audit': {'status': 'passed'}, 'tables': tables}
    manifest_ref = _put(tmp_path, json.dumps(manifest).encode(), f'accounts/{aid}/manifest.json')
    store.add(manifest_ref)
    members = {f'accounts/{aid}/manifest.json': {'sha256': manifest_ref['sha256'],
                                                  'byte_size': manifest_ref['bytes']}}
    for ref in tables.values():
        file = tmp_path / 'accounts' / aid / ref['file']
        members[f'accounts/{aid}/{ref["file"]}'] = {'sha256': ref['sha256'],
                                                     'byte_size': file.stat().st_size}
    bundle_ref = _put(tmp_path, json.dumps({'schema': 1, 'files': members}).encode(), 'bundle.json')
    store.add(bundle_ref)
    labels = pd.DataFrame({'trade_date': days, 'ts_code': 'ETF',
                           'regime': ['up', 'up', 'down'],
                           'episode_id': ['ETF:up:2026-01-02', 'ETF:up:2026-01-02',
                                          'ETF:down:2026-01-06'],
                           'episode_start': [days[0], days[0], days[2]]})
    registry = {'as_of': '2026-01-06',
                'coverage': {'by_symbol': {'ETF': {'start': '2026-01-02', 'end': '2026-01-06'}}}}
    return store, backfill.BookReader(store, labels, registry, 'r' * 64), aid, manifest_ref, bundle_ref


def test_native_and_signed_account_members_use_exact_original_bytes(tmp_path):
    store, reader, aid, manifest, bundle = _account(tmp_path)
    native = {'account_id': aid, 'manifest_ref': manifest, 'audit_status': 'passed',
              'availability': 'original_path'}
    report, saved, refs = reader.attribute(native)
    assert report['status'] == 'available'
    assert report['trend_income_cny'] == -11.
    assert sum(report['pnl_by_regime_cny'].values()) == -6.
    assert set(refs) == set(backfill.REQUIRED_BOOK)
    signed = {**native, 'availability': 'signed_artifact_ref', 'artifact_ref': bundle,
              'manifest_ref': {**manifest, 'path': f'accounts/{aid}/manifest.json'}}
    signed_report, _, _ = reader.attribute(signed)
    assert signed_report == report
    broken = {**signed, 'manifest_ref': {**signed['manifest_ref'], 'sha256': '0' * 64}}
    with pytest.raises(ValueError, match='signed account member differs'):
        reader.attribute(broken)


def test_fixture_and_blocked_are_unavailable_and_shared_books_compute_once():
    row = {'role': 'candidate', 'account_id': 'a' * 64,
           'manifest_ref': {'path': 'unused', 'sha256': 'b' * 64}, 'audit_status': 'passed'}
    fixture = {'comparison_id': 'fixture', 'cohort': 'continuous', 'window': {}, 'signed_or_native': 'native_qa_fixture',
               'result_ref': None, 'economic_review_ref': None, 'source_quote_ref': None,
               'account_refs': {'candidate_normal': row, 'base_control_normal': [row]}, 'service_run_id': None}
    blocked = {**fixture, 'comparison_id': 'blocked',
               'account_refs': {'candidate_normal': None, 'base_control_normal': []}}
    market = {**fixture, 'comparison_id': 'market', 'signed_or_native': 'native_framework',
              'account_refs': {'candidate_normal': row, 'base_control_normal': [row, row]}}
    inventory = {'qa_fixture_comparisons': ['fixture'], 'missing_candidate_account_comparisons': ['blocked'],
                 'strategies': [{'candidate_id': 'one', 'item_id': 'one', 'cohorts': [fixture, blocked, market]}]}
    calls = []
    class Reader:
        registry_sha = 'r' * 64
        store = None
        def verify_reference(self, account):
            assert account['account_id'] == row['account_id']
        def attribute(self, account):
            calls.append(account['account_id'])
            return ({'status': 'available', 'trend_income_cny': 4.},
                    {'identity': {'source': 'frozen'}}, {'daily_account': {'sha256': 'c' * 64}})
    # Keep the mocked reader's identity consistent with the inventory address.
    row['account_id'] = canonical_hash({'source': 'frozen'})
    accounts, comparisons = io.StringIO(), io.StringIO()
    counts = backfill.derive(inventory, Reader(), account_sink=accounts, comparison_sink=comparisons)
    assert calls == [row['account_id']]
    assert counts['base_control_total_refs'] == 3
    assert counts['unique_accounts'] == 1
    lines = [json.loads(line) for line in comparisons.getvalue().splitlines()]
    assert [line['status'] for line in lines] == ['unavailable', 'unavailable', 'available']
    assert all(slot.get('metric') is None for line in lines[:2] for slot in line['accounts'])


def test_signed_binding_retains_original_attestation_and_result(tmp_path):
    store = Store()
    aid = 'a' * 64
    artifact = {'sha256': 'b' * 64, 'bytes': 10}
    envelope = {'manifest': {'run_id': 'c' * 32, 'artifact_ref': artifact,
                             'key_id': 'engineering', 'accounts': [{'computation_id': aid}]},
                'signature': 'd' * 128}
    result = {'service_run_id': 'c' * 32, 'artifact_ref': artifact,
              'service_supersession': {'artifact_ref': artifact,
                                       'signed_attestation': envelope,
                                       'signed_wire_ref': {'sha256': 'e' * 64}}}
    ref = _put(tmp_path, json.dumps(result).encode(), 'signed-result.json')
    store.add(ref)
    cohort = {'signed_or_native': 'signed_service_current', 'result_ref': ref,
              'service_run_id': 'c' * 32,
              'account_refs': {'candidate_normal': {'account_id': aid, 'artifact_ref': artifact}}}
    proof = backfill.signed_binding(cohort, store)
    assert proof['signature'] == envelope['signature']
    assert proof['attestation_sha256'] == canonical_hash(envelope)
    assert proof['signed_wire_ref'] == result['service_supersession']['signed_wire_ref']
    assert proof['verification'] == 'original_signature_reference_only'


def test_failed_streams_and_error_log_are_preserved(tmp_path):
    accounts = backfill._new_stream(tmp_path, 'accounts')
    comparisons = backfill._new_stream(tmp_path, 'comparisons')
    accounts.write('partial account\n')
    comparisons.write('partial comparison\n')
    args = SimpleNamespace(inventory_sha256='a' * 64, registry_sha256='b' * 64)
    backfill._preserve_failure(tmp_path, (accounts, comparisons), 'derive',
                               ValueError('original table differs'), args)
    failed = sorted(tmp_path.glob('*.failed'))
    assert len(failed) == 2
    assert {path.read_text() for path in failed} == {'partial account\n', 'partial comparison\n'}
    failure = json.loads(next(tmp_path.glob('failure-*.json')).read_text())
    assert failure['stage'] == 'derive'
    assert failure['error'] == 'original table differs'
    assert set(failure['evidence_paths']) == {str(path) for path in failed}


def test_run_reuses_one_injected_catalog_connection_and_still_hashes_each_resolve(tmp_path, monkeypatch):
    records, opened = {}, []

    class Cursor:
        def __init__(self):
            self.digest = None
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            pass
        def execute(self, sql, values):
            assert sql.startswith('SELECT byte_size,uri FROM qr_object WHERE sha256=')
            self.digest = values[0]
        def fetchone(self):
            return records.get(self.digest)

    class Connection:
        def __init__(self):
            self.commits = self.rollbacks = self.closes = 0
        def cursor(self):
            return Cursor()
        def commit(self):
            self.commits += 1
        def rollback(self):
            self.rollbacks += 1
        def close(self):
            self.closes += 1

    def connect():
        connection = Connection()
        opened.append(connection)
        return connection

    store = CentralStore(connect=connect, archive_root=tmp_path / 'archive')
    inventory = _put(tmp_path, b'{"counts":{}}', 'inventory.json')
    registry = _put(tmp_path, b'{}', 'registry.json')
    for ref in (inventory, registry):
        target = store.object_path(ref['sha256'])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(Path(ref['path']).read_bytes())
        records[ref['sha256']] = (ref['bytes'], str(target))

    monkeypatch.setattr(backfill, 'load_inventory',
                        lambda path, digest, backend: backfill.frozen_json(path, digest, backend))
    monkeypatch.setattr(backfill, 'load_registry',
                        lambda path, digest, backend: (backfill.frozen_json(path, digest, backend), None))

    def derive(_inventory, reader, **_kwargs):
        reader.store.resolve(inventory['sha256'])
        reader.store.resolve(registry['sha256'])
        return {'comparisons': 0}

    monkeypatch.setattr(backfill, 'derive', derive)
    args = SimpleNamespace(inventory=Path(inventory['path']), inventory_sha256=inventory['sha256'],
                           registry=Path(registry['path']), registry_sha256=registry['sha256'],
                           output=tmp_path / 'output', apply=False, start=0, limit=1)
    result = backfill.run(args, store)
    assert len(opened) == 1
    assert (opened[0].commits, opened[0].rollbacks, opened[0].closes) == (4, 0, 1)
    assert result['central_io']['connections'] == 1
    assert result['central_io']['catalog_queries'] == 4

    store.object_path(inventory['sha256']).write_bytes(b'changed same length')
    with store.batch_connections(), pytest.raises(Exception, match='registered archive object missing or changed'):
        store.resolve(inventory['sha256'])
