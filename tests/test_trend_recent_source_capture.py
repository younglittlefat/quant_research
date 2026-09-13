"""Coverage failures must not turn into successful empty source tails."""
import json

import pandas as pd
import pytest

import trend_history_recent_sources_capture as capture


class Ledger:
    def heartbeat(self, token, lease_seconds):
        pass


def paged_plan():
    return dict(requests=[dict(endpoint='financial', mode='pages', page_limit=9, max_pages=10,
        params=dict(period='20260630', offset=0, limit=9), query_id='Q1', attempt=1, parent=None,
        date_field='end_date', expected_period='20260630')], fields={'financial': 'ts_code,end_date,value'},
        max_provider_calls=10, max_seconds=600, max_storage_bytes=200_000_000)


def test_short_page_needs_empty_continuation_and_repeated_page_fails(tmp_path, monkeypatch):
    monkeypatch.setenv('TUSHARE_TOKEN', 'fixture-token-no-network')
    monkeypatch.setattr(capture.time, 'sleep', lambda _: None)
    offsets = []
    def fetch(item, fields, token):
        offset = item['params']['offset']
        offsets.append(offset)
        rows = [(str(i), '20260630', float(i)) for i in range(offset, min(offset + 2, 4))]
        return pd.DataFrame(rows, columns=fields.split(',')), 0, ''
    monkeypatch.setattr(capture, 'fetch', fetch)
    a = tmp_path / 'complete'
    a.mkdir()
    receipts, leaves, pending = capture.capture(paged_plan(), a, Ledger(), 'fixture')
    assert offsets == [0, 2, 4]
    assert [r['status'] for r in receipts] == ['page_progress', 'page_progress', 'empty_continuation']
    assert leaves[0]['coverage'] == 'complete_pagination' and leaves[0]['total_rows'] == 4 and not pending
    first = pd.DataFrame([('A', '20260630', 1.)], columns=['ts_code', 'end_date', 'value'])
    monkeypatch.setattr(capture, 'fetch', lambda *args: (first.copy(), 0, ''))
    b = tmp_path / 'repeated'
    b.mkdir()
    receipts, leaves, pending = capture.capture(paged_plan(), b, Ledger(), 'fixture')
    assert len(receipts) == 3 and not pending
    assert leaves[0]['coverage'] == 'unresolved_error'
    assert len(list((b / 'raw').glob('*.parquet'))) == 3


def test_caps_split_without_overlap_and_holding_uses_monthly_mapping():
    request = dict(endpoint='fut_mapping', mode='interval', cap=2000, query_id='Q1',
                   params=dict(ts_code='IF.CFX', start_date='20260523', end_date='20260526'))
    split = capture.split_interval(request, 1)
    assert [(r['params']['start_date'], r['params']['end_date']) for r in split] == [
        ('20260523', '20260524'), ('20260525', '20260526')]
    frame = pd.DataFrame([('IF.CFX', '20260525', 'IF2606.CFX'), ('IF.CFX', '20260526', 'IF2606.CFX')],
                         columns=['ts_code', 'trade_date', 'mapping_ts_code'])
    child = capture.holding_requests(frame, request, 2)[0]
    assert child['params'] == dict(symbol='IF2606', exchange='CFFEX', start_date='20260525', end_date='20260526')
    assert child['mapped_dates'] == ['20260525', '20260526']
    frame['mapping_ts_code'] = 'IF.CFX'
    with pytest.raises(Exception, match='not a monthly contract'):
        capture.holding_requests(frame, request, 2)


def test_permission_failure_retains_skipped_coverage_on_disk(tmp_path, monkeypatch):
    monkeypatch.setenv('TUSHARE_TOKEN', 'fixture-token-no-network')
    monkeypatch.setattr(capture.time, 'sleep', lambda _: None)
    monkeypatch.setattr(capture, 'fetch', lambda *args: (None, 2002, '没有访问该接口的权限'))
    plan = paged_plan()
    plan['requests'].append({**plan['requests'][0], 'query_id': 'Q2'})
    receipts, leaves, pending = capture.capture(plan, tmp_path, Ledger(), 'fixture')
    assert len(receipts) == 1 and not pending
    assert [row['coverage'] for row in leaves] == ['unresolved_permission', 'not_attempted_after_permission_denial']
    assert json.loads((tmp_path / 'leaf-coverage.json').read_text(encoding='utf-8')) == leaves


def test_multi_stock_rewards_does_not_confuse_reporting_and_announcement_dates():
    item = dict(endpoint='stk_rewards', params=dict(ts_code='000001.SZ,600000.SH', end_date='20260630'),
                date_field='end_date', expected_period='20260630')
    fields = 'ts_code,ann_date,end_date,hold_vol'
    frame = pd.DataFrame([('000001.SZ', '20260808', '20260630', 0.),
                          ('600000.SH', '20260829', '20260630', 12500.)], columns=fields.split(','))
    capture.validate(frame, item, fields)
    unrelated = frame.copy()
    unrelated.loc[0, 'ts_code'] = '000002.SZ'
    with pytest.raises(Exception, match='unrelated'):
        capture.validate(unrelated, item, fields)
    wrong_period = frame.copy()
    wrong_period.loc[0, 'end_date'] = '20260331'
    with pytest.raises(Exception, match='reporting period'):
        capture.validate(wrong_period, item, fields)


def test_top10_validates_market_rank_and_preserves_unavailable_flow_fields():
    item = dict(endpoint='hsgt_top10', params=dict(trade_date='20260908', market_type='1'), date_field='trade_date')
    fields = 'trade_date,ts_code,market_type,rank,amount,net_amount'
    frame = pd.DataFrame([('20260908', '600000.SH', '1', 1, 10000., None)], columns=fields.split(','))
    capture.validate(frame, item, fields)
    assert frame.net_amount.isna().all()
    wrong = frame.copy()
    wrong.loc[0, 'market_type'] = '3'
    with pytest.raises(Exception, match='unrelated'):
        capture.validate(wrong, item, fields)
    with pytest.raises(Exception, match='duplicate top10'):
        capture.validate(pd.concat([frame, frame]), item, fields)
