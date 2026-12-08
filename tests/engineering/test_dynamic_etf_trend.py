"""Exercise the approved candidate and control formation functions on observable histories."""
import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime.dynamic_etf_trend import form_targets, orders_for_close
from quant_research_signals.dynamic_etf import eligibility


MECHANISMS = ['compression_breakout', 'intraday_pressure', 'volume_confirmation',
              'acceleration', 'pullback_restart']


def sample():
    rng = np.random.default_rng(159)
    dates = pd.bdate_range('2011-01-03', periods=109)
    symbols = list('abcdefghijk')
    def frame(values):
        return pd.DataFrame(values, index=dates, columns=symbols)
    ret = rng.normal(.002, .015, (len(dates), len(symbols)))
    closes = frame(np.exp(ret.cumsum(axis=0)))
    opens = closes * np.exp(frame(rng.normal(-.002, .01, ret.shape)))
    amounts = frame(rng.uniform(11000, 18000, ret.shape))
    volume = frame(np.ones(ret.shape))
    eligible = {}
    for symbol in symbols:
        # One constituent leaves during the test. Another cannot mature before its end.
        listing = dates[80] if symbol == 'k' else dates[0]
        end = dates[89] if symbol == 'a' else None
        eligible[symbol], _ = eligibility(dates, listing, end, volume[symbol], amounts[symbol],
                                          np.log(closes[symbol]).diff())
    return closes, opens, closes.copy(), amounts, pd.DataFrame(eligible)


@pytest.mark.parametrize('mechanism', MECHANISMS)
@pytest.mark.parametrize('control', [True, False])
def test_causal_grid_and_blind_transformations(mechanism, control):
    frames = sample()
    dates = frames[0].index[75:]
    def form(frames, dates):
        return form_targets(mechanism, dates, *frames, control=control)
    baseline = form(frames, dates)
    assert any(baseline.values())
    # Flatten the historical price path. All five positive-trend entry rules must stop.
    neutral = [frames[0]*0+1, *frames[1:]]
    assert not any(form(neutral, dates).values())
    first = next(day for day,weights in baseline.items() if weights)
    portfolio = {'holdings':{},'cash':100000.,'total_value':100000.}
    expected = orders_for_close(baseline,first,portfolio,frames[2])
    assert expected and all(o['shares']%100==0 for o in expected)
    changed = frames[2].copy()
    changed.loc[changed.index > first] *= 200
    assert orders_for_close(baseline,first,portfolio,changed)==expected
    for pos in range(1, len(dates)):
        # Last date supplies the execution session only. Its data must have no effect.
        end = dates[pos]
        expected = {d: w for d, w in baseline.items() if d < end}
        assert form([f.loc[:end] for f in frames], dates[:pos+1]) == expected
    cutoff = dates[len(dates)//2]
    poisoned = [f.copy() for f in frames]
    for f in poisoned[:-1]:
        f.loc[cutoff:] *= 1000
    poisoned[-1].loc[cutoff:] = False
    perturbed = form(poisoned, dates)
    assert {d:w for d,w in perturbed.items() if d < cutoff} == {d:w for d,w in baseline.items() if d < cutoff}
    assert not any(form([*frames[:-1], frames[-1] & False], dates).values())
    renamed = dict(zip(frames[0].columns, reversed(list('0123456789Z'))))
    shifted = pd.Timedelta(days=773)
    transformed = []
    for frame in frames:
        other = frame.iloc[:, ::-1].rename(columns=renamed)
        other.index = other.index + shifted
        transformed.append(other)
    assert form(transformed, dates+shifted) == {
        d+shifted:{renamed[c]:w for c,w in row.items()} for d,row in baseline.items()}
    # Unavailable future constituent with extreme observations cannot change today's ranks.
    contaminated = [f.assign(future=(False if i == 4 else 1.e9)) for i,f in enumerate(frames)]
    assert form(contaminated, dates) == baseline
    assert all('k' not in w for w in baseline.values())
    if mechanism != 'compression_breakout':
        assert all('a' not in w for d,w in baseline.items() if d >= frames[0].index[89])


def test_one_payment_with_two_ex_dates_needs_published_venue_terms():
    from quant_research_signal_runtime.dynamic_etf_market import adjudicated_dividends

    first = dict(record_date='20210910', pay_date='20210914', div_cash=.07,
                 div_proc='实施', imp_anndate='20210828', ex_date='20210910')
    second = dict(first, ex_date='20210913')
    rows = [first, second, second]
    dates = {'20210910', '20210913'}
    with pytest.raises(ValueError, match='conflicting ex dates'):
        adjudicated_dividends('ETF', rows, dates, {}, {})
    terms = {('ETF', '20210914'): dict(ex_date='20210913', cash_per_share=.07, record_date='20210910')}
    result = adjudicated_dividends('ETF', rows, dates, {}, terms)
    assert result == {'20210913': ('20210910', '20210914', .07)}


def test_frozen_close_grid_distinguishes_liquidation_hold_and_unexecutable_tail():
    from ops.backtest_service.dynamic_trend_orders import FrozenCloses

    days = ['2025-01-02', '2025-01-03', '2025-01-06', '2025-01-07']
    prices = {d: {'ETF': {'close': 2.}} for d in days}
    account = {'holdings': {'ETF': {'shares': 300}}, 'total_value': 100000.}
    grid = {days[0]: {}, days[2]: {'ETF': .5}}
    normal = FrozenCloses(days,prices,1)._decision(grid)
    delay = FrozenCloses(days,prices,2)._decision(grid)
    assert normal(days[0],account)['orders'] == [
        dict(symbol='ETF',action='sell',shares=300,reason='target_exit')]
    assert normal(days[1],account)['orders'] == []
    assert normal(days[2],account)['orders'][0]['shares'] == 24700
    assert delay(days[2],account)['orders'] == []


def test_published_morning_halt_blocks_positive_daily_open_without_losing_close(tmp_path):
    from hashlib import sha256
    from io import BytesIO
    import json
    from zipfile import ZipFile
    from quant_research_signal_runtime.dynamic_etf_execution import projected_market

    days=['20250127','20250205']
    fields=['trade_date','open','high','low','close','pre_close','vol']
    raw=json.dumps({'data':{'fields':fields,'items':[[d,1.55,1.62,1.53,1.60,1.54,1000] for d in days]}}).encode()
    member=BytesIO()
    with ZipFile(member,'w') as z:
        z.writestr('bars.json',raw)
        z.writestr('pages.json',json.dumps([dict(api='fund_daily',member='bars.json',
                        sha256=sha256(raw).hexdigest(),bytes=len(raw))]))
    data=member.getvalue()
    packet=tmp_path/'market.zip'
    with ZipFile(packet,'w') as z:
        z.writestr('raw/159561.SZ.zip',data)
        z.writestr('metadata.json',json.dumps({'source_versions':{
            '159561.SZ.zip':dict(sha256=sha256(data).hexdigest(),bytes=len(data))}}))
    sessions=['2025-01-27','2025-02-05']
    book=projected_market(packet,dict(sha256=sha256(packet.read_bytes()).hexdigest(),bytes=packet.stat().st_size),
                          sessions,['159561.SZ'],{('159561.SZ',sessions[0]):'morning'},[],{},{},{})
    first,second=(book['quotes'][d]['159561.SZ'] for d in sessions)
    assert first['opening_halt'] and not first['full_session_halt'] and first['observed_open'] is None
    assert first['close']==second['close']==1.60 and first['volume']==100000
    assert second['observed_open']==1.55 and not second['opening_halt']


def test_formed_dynamic_inventory_requires_frozen_roles_and_all_three_scenarios():
    from ops.backtest_service.formed_research_orders import study_matrix
    from quant_research_backtest_service.protocol import ServiceError

    roles=['trend','passive','direct']
    matrix=[dict(role=r,cohort='early',scenario=s) for r in roles for s in ('normal','cost','delay')]
    study=dict(formation_contract='trend_round',lane='trend_following',task_id='research-test',
               accounts=matrix,candidate_roles=['trend'],base_roles=['passive'],control_roles=['direct'])
    groups=[{r} for r in roles]
    study_matrix(study,matrix,dynamic_inventory=groups)
    with pytest.raises(ServiceError,match='deployed_role_differs'):
        study_matrix(study,matrix)
    with pytest.raises(ServiceError,match='role_inventory_differs'):
        study_matrix(study,matrix,dynamic_inventory=[{'trend'},{'direct'},{'passive'}])
    with pytest.raises(ServiceError,match='scenarios_incomplete'):
        study_matrix(dict(study,accounts=matrix[:-1]),matrix[:-1],dynamic_inventory=groups)


def test_formed_central_readback_rejects_wrong_execution_date_and_fabricated_target():
    import json
    from quant_research.continuity.formed_service_delivery import implementation_readback
    from quant_research.core.experiment import EvidenceError

    days=['2025-01-02','2025-01-03','2025-01-06']
    def decision(day,positions,orders):
        return json.dumps(dict(decision_date=day,rebalance=bool(positions),orders=orders,
                               target_portfolio=dict(target_positions=positions)))
    result=[decision(days[0],{'ETF':{'target_weight':.5}},[dict(action='buy',symbol='ETF',shares=100)]),
            decision(days[1],{},[])]
    tables=dict(decisions=pd.DataFrame(dict(formation_date=days[:-1],execution_in_window=[True,False],result_json=result)),
                fills=pd.DataFrame([dict(formation_date=days[0],trade_date=days[2],ts_code='ETF',side='buy',
                                         requested_quantity=100,fill_quantity=100)]),
                targets=pd.DataFrame([dict(formation_date=days[0],ts_code='ETF',target_weight=.5)]))
    identity=dict(delay=2,targets='frozen-grid')
    grid={days[0]:{'ETF':.5},days[1]:{'ETF':1.}}
    assert implementation_readback(tables,identity,days,grid)['filled_requests']==1
    with pytest.raises(EvidenceError,match='frozen close policy'):
        implementation_readback(tables,identity,days,{days[0]:{'ETF':1.}})
    tables['fills'].loc[0,'trade_date']=days[1]
    with pytest.raises(EvidenceError,match='decision clock'):
        implementation_readback(tables,identity,days,grid)


def test_central_formed_period_readiness_keeps_the_early_window_and_mandatory_windows(monkeypatch, tmp_path):
    import json
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity.formed_service_delivery import declared_cohorts
    from quant_research.continuity.session import reference
    from quant_research.core.experiment import EvidenceError

    def save(name, value):
        path=tmp_path/name
        path.write_text(json.dumps(value),encoding='utf8')
        return path

    early=['2015-01-05','2015-01-06']
    late=['2020-01-02','2020-01-03']
    index={}
    for name,days in [('before',early),('after',late)]:
        save(name+'-market',dict(sessions=days))
        save(name,dict(task_id='original',source_execution=dict(cohort=name),market_ref=dict(sha256=name+'-market')))
        index[name]=dict(sha256=name)
    monkeypatch.setattr(CentralStore,'resolve',lambda self,key:tmp_path/key)
    monkeypatch.setattr(CentralStore,'__init__',lambda self:None)
    task=dict(run_id='original',formed_service_delivery=dict(index_ref=reference(save('index',index))))
    assert declared_cohorts(task,dict(standard=late),tmp_path)==dict(before=early,after=late)
    save('before-market',dict(sessions=late))
    with pytest.raises(EvidenceError,match='duplicate a mandatory'):
        declared_cohorts(task,dict(standard=late),tmp_path)
    save('before-market',dict(sessions=early))
    save('after-market',dict(sessions=early))
    with pytest.raises(EvidenceError,match='omit or duplicate'):
        declared_cohorts(task,dict(standard=late),tmp_path)

