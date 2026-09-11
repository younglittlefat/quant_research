"""Source qualification must reject missing evidence without inventing prices."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import zipfile

import pandas as pd
import pytest

from quant_research.adapters.storage import write_json, read_json, file_hash
from quant_research.core.experiment import EvidenceError


@pytest.fixture
def source_case(tmp_path, monkeypatch):
    path = Path(__file__).resolve().parents[1]/'tools/trend_source_audit.py'
    spec = importlib.util.spec_from_file_location('trend_source_audit_fixture', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    monkeypatch.setattr(module, 'OUT', tmp_path)
    base = tmp_path/'base-recovery'; base.mkdir()
    snap = tmp_path/'snapshot'; snap.mkdir()
    for name in ['actions_share_actions', 'actions_cash_events']:
        write_json(snap/(name+'.json'), [])
    write_json(snap/'post_split_dividend_basis.json', {})
    write_json(base/'corporate_actions.json', [])
    write_json(base/'data_admission.json', {'symbols': [{'symbol': 'TEST.SH', 'verified_halts': []}]})
    with zipfile.ZipFile(base/'frozen_inputs.zip', 'w'):
        pass
    dates = ['20200813', '20200814', '20200817']
    frames = {
        'calendar': pd.DataFrame({'cal_date': dates, 'is_open': 1}),
        'fund_basic': pd.DataFrame([{'ts_code': 'TEST.SH', 'list_date': '20100101'}]),
        'etf_basic': pd.DataFrame([{'ts_code': 'TEST.SH', 'list_date': '20100101'}]),
        'fund_daily-TEST.SH': pd.DataFrame({'ts_code': 'TEST.SH', 'trade_date': dates,
            'open': 10., 'high': 11., 'low': 9., 'close': 10., 'pre_close': 10.,
            'vol': 1000., 'amount': 1000., 'change': 0., 'pct_chg': 0.}),
        'fund_adj-TEST.SH': pd.DataFrame({'ts_code': 'TEST.SH', 'trade_date': dates, 'adj_factor': 1.}),
        'etf_limit-TEST.SH': pd.DataFrame({'ts_code': 'TEST.SH', 'trade_date': dates,
                                        'up_limit': 11., 'down_limit': 9.}),
        'fund_div-TEST.SH': pd.DataFrame(columns=['ts_code', 'ex_date', 'record_date', 'pay_date', 'div_cash']),
    }
    class MissingArchive:
        def resolve(self, digest):
            raise EvidenceError('central_storage', 'object is not registered')
    monkeypatch.setattr(module, 'CentralStore', MissingArchive)
    def run():
        receipts = []
        for name, frame in frames.items():
            target = tmp_path/(name+'.parquet'); frame.to_parquet(target, index=False)
            receipts.append({'id': name, 'endpoint': name.split('-')[0], 'params': {'ts_code': 'TEST.SH'},
                'status': 'returned', 'points': 2000, 'cap': 2000, 'rows': len(frame),
                'data_ref': {'path': str(target), 'sha256': file_hash(target)}})
        output = tmp_path/'result'; output.mkdir()
        return module.audit(receipts, SimpleNamespace(root=snap, manifest={'entries': {}}), output,
                            {'code': 'PARTIAL.SH'})
    return tmp_path, frames, run


def test_complete_source_passes_and_units_are_explicit(source_case):
    root, frames, run = source_case
    report = run()
    assert report['ready_symbols'] == ['TEST.SH']
    quotes = pd.read_parquet(report['data_refs']['quotes']['path'])
    assert quotes.volume_shares.eq(100000).all() and quotes.amount_cny.eq(1000000).all()


def test_missing_quote_stays_blocked_not_zero_or_forward_fill(source_case):
    root, frames, run = source_case
    frames['fund_daily-TEST.SH'] = frames['fund_daily-TEST.SH'].iloc[[0, 2]]
    report = run()
    assert report['ready_symbols'] == []
    assert report['symbols'][0]['unexplained_quote_dates'] == ['2020-08-14']
    assert 'unexplained_missing_daily_quotes' in report['symbols'][0]['blockers']


def test_missing_issuer_proof_is_a_data_blocker(source_case):
    root, frames, run = source_case
    write_json(root/'base-recovery/corporate_actions.json', [{'symbol': 'TEST.SH', 'kind': 'split',
        'ex_date': '2020-08-14', 'share_ratio': 2., 'rounding': 'floor', 'source_sha256': '1'*64}])
    report = run()
    assert report['ready_symbols'] == []
    assert report['missing_event_proof_hashes'] == ['1'*64]
    assert 'issuer_event_proof_not_in_archive' in report['symbols'][0]['blockers']


def test_legacy_cash_event_uses_actual_parent_identity(source_case):
    root, frames, run = source_case
    original = {'symbol': 'TEST.SH', 'kind': 'cash_dividend', 'ex_date': '2020-08-17',
        'record_date': '2020-08-14', 'pay_date': '2020-08-17', 'cash_per_share': .1,
        'source': 'legacy parent-bound vendor event'}
    event_path = root/'base-recovery/corporate_actions.json'
    write_json(event_path, [original])
    frames['fund_div-TEST.SH'] = pd.DataFrame([{'ts_code': 'TEST.SH', 'ex_date': '20200817',
        'record_date': '20200814', 'pay_date': '20200817', 'div_cash': .1}])
    report = run()
    assert report['ready_symbols'] == ['TEST.SH']
    event = read_json(report['data_refs']['events']['path'])[0]
    assert event['source_sha256'] == file_hash(event_path)
    assert read_json(event_path) == [original]
