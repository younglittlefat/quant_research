from collections import Counter, defaultdict
from hashlib import sha256
import json
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from quant_research.adapters import stock_source_capture as capture
from quant_research.adapters import stock_source_freeze as freeze


def test_actual_ticker_and_complementary_limits_at_code_change():
    audit = defaultdict(Counter)
    old, new = '000043.SZ', '001914.SZ'
    rows = [[old,'20191213',12.5], [new,'20191213',12.5]]
    for ordered in (rows, rows[::-1]):
        assert freeze.by_entity(ordered, 'daily', '20191213', audit) == {old: rows[0]}
        assert freeze.by_entity(ordered, 'daily', '20191216', audit) == {old: rows[1]}
    assert freeze.by_entity([rows[0]], 'stk_limit', '20191213', audit)[old][0] == old
    assert not any(capture.a_share(k) for k in ('920001.BJ','200022.SZ','900901.SH','510300.SH','T600001.SH'))
    assert all(capture.a_share(k) for k in ('000022.SZ','300114.SZ','689009.SH','302132.SZ'))
    assert not freeze.ordinary_share('689009.SH') and freeze.ordinary_share('688001.SH')


def test_name_effective_and_publication_clocks():
    days = ['20240506','20240507','20240508','20240509','20240510']
    rows = [dict(name='A', start_date='20200101', ann_date='20191231', end_date=days[0]),
            dict(name='*ST A', start_date=days[1], ann_date=days[1], end_date=days[3]),
            dict(name='A', start_date=days[4], ann_date=days[3], end_date=None)]
    state = freeze.name_state(rows, days)
    assert state.tolist() == [0,-1,1,1,0]
    assert freeze.name_state(rows[:2], days[:3]).tolist() == state[:3].tolist()
    assert freeze.name_state([dict(rows[0],ann_date=None)],days).tolist() == [-1]*5


def test_native_or_proven_unrestricted_or_missing():
    state = freeze.limit_state(np.array([11, 99, np.nan, np.nan]), np.array([9, 1, np.nan, np.nan]),
                               np.array([False, True, True, False]))
    assert state.tolist() == ['native','unrestricted','unrestricted','missing']
    assert freeze.limit_state(np.array([1000000.]), np.array([.01]), False).item() == 'missing'


def test_amount_quantile_and_unknown_halt_are_not_zero():
    amounts = np.tile([19e6,21e6,100e6,200e6,400e6],(20,1))
    amounts[:2,2] = 0
    amounts[0,3] = np.nan
    amounts[:3,4] = 0
    selected, medians, threshold = freeze.membership(amounts, np.ones(5,dtype=bool))
    assert threshold == pytest.approx(19.8e6)
    assert selected.tolist() == [False,True,True,False,False]
    assert medians[2] == 100e6
    assert freeze.halt_state({('S','')},False) == 'full_day'
    assert freeze.halt_state({('S','')},True) == 'uncertain_halt'
    assert freeze.halt_state({('S','10:00-11:00')},True) == 'timed_halt'
    assert freeze.halt_state({('R','')},True) == 'resumption'


def capture_zip(path, api, records, params=None):
    fields = capture.FIELDS[api].split(',')
    data = dict(fields=fields, items=[[r.get(k) for k in fields] for r in records], has_more=False)
    raw = freeze.encoded(dict(code=0, data=data))
    page = dict(api=api, member='a.json', sha256=sha256(raw).hexdigest(), bytes=len(raw),
                rows=len(records), params=params or {}, fetched_at='fixture', fields=fields, retry_errors=[])
    with ZipFile(path, 'w') as z:
        freeze.put(z,'a.json',raw)
        freeze.put(z,'pages.json',freeze.encoded([page]))


def test_dividend_implementation_clocks_and_separate_leg_denominators(tmp_path):
    path = tmp_path/'000001.SZ.zip'
    event = dict(ts_code='000001.SZ', div_proc='实施', imp_ann_date='20190605', record_date='20190610',
                 ex_date='20190611', pay_date='20190612', cash_div_tax=.2)
    capture_zip(path,'dividend',[event,event,dict(event,div_proc='预案',pay_date=None),
        dict(event,imp_ann_date='20190620'),dict(event,imp_ann_date=None),
        dict(event,cash_div_tax=None,stk_co_rate=.1)])
    actions, counts = freeze.corporate_actions([path], '20190620')
    assert len(actions) == 2
    assert counts['identical_copies'] == counts['cash'] == counts['conversion'] == 1
    assert counts['conversion_missing_div_listdate'] == 1 and 'cash_missing_pay_date' not in counts
    assert counts['overlapping_implementation_groups'] == 1
    assert not freeze.corporate_actions([path], '20190605')[0]


def synthetic(sessions):
    code = '000001.SZ'
    record = dict(ts_code=code, list_date='20100101', delist_date='20240201', list_status='D',
                  vintage_id='fixture', source_ref='master.zip', known_at='20260101')
    names = {code:[dict(name='A', start_date='20100101', ann_date='20100101', end_date=None)]}
    return freeze.Coverage({code: record}, sessions, list(pd.bdate_range('2013-01-01',periods=120).strftime('%Y%m%d')), names, {})


def tables(date, stock_st=False):
    code = '000001.SZ'
    return {'daily':[[code,date,10,10,10,10,10,100,30000]], 'adj_factor':[[code,date,1]],
            'stk_limit':[[code,date,10,11,9]], 'daily_basic':[[code,date,1,60000]], 'suspend_d':[],
            'stock_st':[[code,'ST A',date,'ST','风险警示板']] if stock_st else []}


def test_action_restriction_uses_announced_revision_only():
    dates = ['20240102','20240103','20240104','20240105']
    history = synthetic(dates)
    event = dict(entity_id='000001.SZ', end_date='20231231', imp_ann_date=dates[0],
                 ex_date=dates[-1], record_date=dates[-2], cash_div_tax=.2, pay_date=None,
                 stk_bo_rate=None, stk_co_rate=None, stk_div=None, overlapping_implementation=False)
    history.restrict_unverified_actions([event, dict(event,imp_ann_date=dates[2],pay_date=dates[-1])])
    assert history.action_unknown[:,0].tolist() == [False,True,True,False]
    prefix = synthetic(dates[:3])
    prefix.restrict_unverified_actions([event])
    assert prefix.action_unknown[:,0].tolist() == history.action_unknown[:3,0].tolist()


def test_capture_reads_server_limited_pages_and_resumes_without_refetch(tmp_path, monkeypatch):
    path = tmp_path/'day.zip'
    offsets = []

    def page(api, params, _token):
        offset = params['offset']
        offsets.append(offset)
        code = ['000001.SZ','000002.SZ'][offset]
        data = dict(fields=capture.FIELDS[api].split(','), items=[[code,'20150105',1.0]], has_more=offset == 0)
        return freeze.encoded(dict(code=0,data=data)), data, []

    monkeypatch.setattr(capture,'get_page',page)
    queries = [('adj_factor',dict(trade_date='20150105'))]
    capture.collect(path,queries,'fixture')
    capture.collect(path,queries,'fixture')
    assert offsets == [0,1]
    assert len(list(capture.read_pages(path))) == 2
    assert not list(tmp_path.glob('*.partial'))


def test_same_right_under_two_publication_dates_is_paid_once(tmp_path):
    fields = dict(entity_id='300114.SZ',end_date='20141231',record_date='20150526',ex_date='20150527',
                  pay_date='20150527',div_listdate=None,cash_div_tax=.05,stk_bo_rate=None,stk_co_rate=.3,stk_div=.3)
    values = [dict(fields,source_code='302132.SZ',imp_ann_date='20150519'),
              dict(fields,source_code='300114.SZ',imp_ann_date='20150520')]
    path = tmp_path/'events.zip'
    with ZipFile(path,'w') as z:
        freeze.put(z,'implemented_dividends.parquet',freeze.parquet(pd.DataFrame(values)))
    with ZipFile(path) as z:
        assert freeze.actions_asof(z,'20150520').empty
        assert freeze.actions_asof(z,'20150521').source_code.tolist() == ['300114.SZ']
        assert len(freeze.actions_asof(z,'20261207')) == 1


def test_star_receipt_keeps_lot_rule_without_entering_percentile():
    dates = list(pd.bdate_range('2024-01-01',periods=20).strftime('%Y%m%d'))
    original = '000001.SZ'
    cdr = '689009.SH'
    first = synthetic(dates).stocks[original]
    names = {key:[dict(name='N', start_date='20100101',ann_date='20100101',end_date=None)] for key in (original,cdr)}
    prior = list(pd.bdate_range('2013-01-01',periods=120).strftime('%Y%m%d'))
    history = freeze.Coverage({original:first,cdr:dict(first,ts_code=cdr)},dates,prior,names,{})
    for i,date in enumerate(dates):
        data = tables(date)
        for rows in data.values():
            if rows:
                rows.append([cdr,*rows[0][1:]])
        data['daily'][1][-1] = 90000
        frame = history.frame(i,data,[dict(member='daily.json',sha256='fixture',fetched_at='fixture')])
    by_key = frame.set_index('entity_id')
    assert by_key.loc[cdr,['min_buy_qty','buy_qty_step','eligible']].tolist() == [200,1,False]
    assert by_key.loc[original,'eligible'] and history.widths[-1]['q20_cny'] == 30_000_000


def test_real_entry_pool_delisting_old_code_and_physical_prefix():
    dates = list(pd.bdate_range('2024-01-01','2024-02-05').strftime('%Y%m%d'))
    prefix = synthetic(dates[:22])
    full = synthetic(dates)
    for i,d in enumerate(dates):
        data = tables(d, stock_st=i == 20)
        data['daily'].append(['000099.SZ',d,10,10,10,10,10,100,30000])
        pages = [dict(member='daily.json',sha256='fixture',fetched_at='fixture')]
        frame = full.frame(i,data,pages)
        if i < 22:
            pd.testing.assert_frame_equal(prefix.frame(i,data,pages),frame)
        assert frame.eligible.item() == (i >= 19 and i != 20 and d < '20240201')
    assert full.annual['2024']['post_delist_admissions'] == 0
    assert freeze.finish_directory(full)[-1]['identity_state'] == 'unresolved_daily_only'


def test_deterministic_zip_and_corrupt_page_rejected(tmp_path):
    paths = [tmp_path/'a.zip',tmp_path/'b.zip']
    for path in paths:
        capture_zip(path,'daily_basic',[])
    assert sha256(paths[0].read_bytes()).digest() == sha256(paths[1].read_bytes()).digest()
    with ZipFile(paths[0]) as z:
        pages = json.loads(z.read('pages.json'))
    with ZipFile(paths[0],'w') as z:
        freeze.put(z,'a.json',b'{}')
        freeze.put(z,'pages.json',freeze.encoded(pages))
    with pytest.raises(ValueError,match='response changed'):
        list(capture.read_pages(paths[0]))


def test_whole_packet_determinism_and_public_reader(tmp_path, monkeypatch):
    dates = ['20240102','20240103']
    raw = tmp_path/'raw'
    (raw/'days').mkdir(parents=True)
    (raw/'dividend').mkdir()
    monkeypatch.setattr(freeze,'ALIASES',{})
    fixture = synthetic(dates)
    monkeypatch.setattr(freeze,'master',lambda _: (fixture.stocks,dates))
    capture_zip(raw/'master.zip','stock_basic',[])
    capture_zip(raw/'namechange.zip','namechange',[])
    capture_zip(raw/'new_share.zip','new_share',[])
    capture_zip(raw/'prior_calendar.zip','trade_cal',[dict(exchange=e,cal_date=d,is_open=1)
        for e in ('SSE','SZSE') for d in pd.bdate_range('2013-01-01',periods=120).strftime('%Y%m%d')])
    capture_zip(raw/'dividend'/'000001.SZ.zip','dividend',[])
    for date in dates:
        with ZipFile(raw/'days'/(date+'.zip'),'w') as archive:
            pages = []
            for api, items in tables(date).items():
                fields = capture.FIELDS[api].split(',')
                if date == dates[-1] and api == 'daily':
                    items[0][5] = 123
                data = freeze.encoded(dict(data=dict(fields=fields, items=items)))
                freeze.put(archive,api+'.json',data)
                pages.append(dict(member=api+'.json',api=api, params=dict(offset=0,trade_date=date),
                    sha256=sha256(data).hexdigest(), bytes=len(data), rows=len(items), retry_errors=[]))
            freeze.put(archive,'pages.json',freeze.encoded(pages))
    first, second = tmp_path/'a.zip', tmp_path/'b.zip'
    freeze.build(raw,first)
    freeze.build(raw,second)
    assert first.read_bytes() == second.read_bytes()
    with ZipFile(first) as packet:
        before = freeze.market_asof(packet,dates[0])
        assert before.close.tolist() == [10] and before.trade_date.tolist() == [dates[0]]
        assert not any(c.endswith('_source_code') or c == 'delist_date' for c in before)
        assert freeze.market_asof(packet,dates[1]).close.tolist() == [123]
