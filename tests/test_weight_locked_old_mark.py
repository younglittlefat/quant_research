from dataclasses import replace
import pandas as pd
import pytest
from quant_research.markets.weight_account import ShareExchange,prepare_share_exchange_prices,simulate_weight_target_portfolio
from quant_research.markets.weight_integrity import ExecutionIntegrityError,validate_share_exchange_marks

def event(mark=20.):
    return ShareExchange('board','OLD','BOARD','2025-05-26','2025-05-27','2025-07-18',2.,1.,1.,'b'*64,mark)

def market():
    rows=[]
    for date in ['2025-05-23','2025-05-26','2025-05-27','2025-05-28','2025-07-18','2025-07-21']:
        rows.append(dict(trade_date=pd.Timestamp(date),ts_code='OLD',open=20. if date<'2025-05-27' else 0.,close=20. if date<'2025-05-27' else 0.,is_suspended=date>='2025-05-27',is_delisted=date>='2025-05-27',adv20=1e9))
        if date>='2025-07-18':
            rows.append(dict(trade_date=pd.Timestamp(date),ts_code='BOARD',open=10.,close=10.,is_suspended=True,is_delisted=False,adv20=float('nan')))
    return pd.DataFrame(rows)

def test_explicit_locked_old_mark_no_successor_before_release_and_source_digest():
    p=market();before=p.copy(deep=True);e=event();m=prepare_share_exchange_prices(p,[e])
    pd.testing.assert_frame_equal(p,before)
    pd.testing.assert_frame_equal(m[m.trade_date.lt(e.effective_date)].reset_index(drop=True),p[p.trade_date.lt(e.effective_date)].reset_index(drop=True))
    assert not m[m.ts_code.eq('BOARD')&m.trade_date.lt(e.release_date)].shape[0]
    assert validate_share_exchange_marks(m,[e])['status']=='passed'
    t=pd.DataFrame([('2025-05-23','OLD',.5),('2025-05-26','OLD',0.)],columns=['formation_date','ts_code','target_weight'])
    daily,h,orders,audit=simulate_weight_target_portfolio(p,t,cost_bps=0,declared_aum=1e8,share_exchanges=[e],return_integrity=True)
    assert daily.nav.eq(1.).all() and orders[orders.ts_code.eq('BOARD')].fill_quantity.eq(0).all()
    release=h[h.trade_date.eq(pd.Timestamp(e.release_date))].set_index('ts_code')
    assert release.loc['BOARD','shares']==pytest.approx(5e6)
    assert release.noncash_transfer_cny.sum()==0 and release.loc['OLD','shares']==0
    assert audit['execution_contract']['source_watermarks']['share_exchanges'][0]['pre_release_old_adjusted_mark']==20.

def test_default_c4_still_requires_same_day_new_prices_and_invalid_mark_fails():
    with pytest.raises(ExecutionIntegrityError,match='SHARE_EXCHANGE_MARK_MISSING'):
        prepare_share_exchange_prices(market(),[event(None)])
    for mark in [0.,-1.,float('nan'),float('inf')]:
        with pytest.raises(ExecutionIntegrityError,match='SHARE_EXCHANGE_INVALID'):event(mark)
    a=event(None);assert a.unit_ratio==event().unit_ratio

def test_explicit_mark_never_covers_missing_old_row_or_missing_release_quote():
    p=market();e=event()
    # Retain the known calendar day through an unrelated security row.
    p=pd.concat([p,p.loc[p.trade_date.eq(pd.Timestamp('2025-05-27'))].assign(ts_code='UNRELATED',open=1.,close=1.)],ignore_index=True)
    with pytest.raises(ExecutionIntegrityError,match='SHARE_EXCHANGE_OLD_MARK_MISSING'):
        prepare_share_exchange_prices(p[~(p.ts_code.eq('OLD')&p.trade_date.eq(pd.Timestamp('2025-05-27')))],[e])
    with pytest.raises(ExecutionIntegrityError,match='SHARE_EXCHANGE_MARK_MISSING'):
        prepare_share_exchange_prices(p[~(p.ts_code.eq('BOARD')&p.trade_date.eq(pd.Timestamp(e.release_date)))],[e])

def test_independent_audit_rejects_mark_and_tradability_tampering():
    e=event();p=prepare_share_exchange_prices(market(),[e]);p.loc[p.trade_date.eq(pd.Timestamp('2025-05-27')),'close']=0.
    with pytest.raises(ExecutionIntegrityError,match='SHARE_EXCHANGE_MARK_AUDIT'):validate_share_exchange_marks(p,[e])
    p=prepare_share_exchange_prices(market(),[e]);p.loc[p.ts_code.eq('OLD')&p.trade_date.eq(pd.Timestamp('2025-05-27')),'is_suspended']=False
    with pytest.raises(ExecutionIntegrityError,match='SHARE_EXCHANGE_MARK_AUDIT'):validate_share_exchange_marks(p,[e])

def test_old_buy_expires_on_original_effective_not_later_release():
    t=pd.DataFrame([('2025-05-23','OLD',.5)],columns=['formation_date','ts_code','target_weight'])
    daily,h,orders=simulate_weight_target_portfolio(market(),t,cost_bps=20,declared_aum=1e8,execution_lag=2,share_exchanges=[event()])
    assert orders.iloc[0].trade_date==pd.Timestamp('2025-05-27')
    assert orders.reason.eq('old_share_exchange').all() and orders.fill_quantity.eq(0).all() and daily.nav.eq(1.).all()

def test_current_fsta_reuse_audit_checks_noncash_unit_bridge_without_old_receipt():
    from quant_research.lanes.fsta import FSTAResearch,LANE
    from quant_research.core.experiment import EvidenceError
    e=event();p=prepare_share_exchange_prices(market(),[e])
    t=pd.DataFrame([('2025-05-23','OLD',.5),('2025-05-26','OLD',0.)],columns=['formation_date','ts_code','target_weight'])
    daily,h,orders=simulate_weight_target_portfolio(p,t,cost_bps=0,declared_aum=1e8,share_exchanges=[e])
    a=FSTAResearch.__new__(FSTAResearch);a.initial_cash=1e8;a.lane=LANE;a.prices=p;a.share_exchanges=(e,)
    result={'daily_equity':daily,'holdings':h,'trade_ledger':orders}
    audit=a.audit(result,t,cost=0.)
    assert audit['share_exchange_marks']['status']=='passed' and audit['noncash_transfers']['status']=='passed'
    bad=h.copy(deep=True)
    bad.loc[bad.trade_date.eq(pd.Timestamp(e.release_date))&bad.ts_code.eq('BOARD'),'position_adjustment']*=2
    with pytest.raises(EvidenceError,match='position transition|quantity bridge'):
        a.audit({**result,'holdings':bad},t,cost=0.)
    with pytest.raises(EvidenceError,match='position transition'):
        a.audit({**result,'holdings':h.assign(position_adjustment=0.,noncash_transfer_cny=0.)},t,cost=0.)
    with pytest.raises(EvidenceError,match='missing noncash'):
        a.audit({**result,'holdings':h.drop(columns=['position_adjustment','noncash_transfer_cny'])},t,cost=0.)

def test_zero_rights_original_book_keeps_original_schema_on_fresh_audit():
    from quant_research.lanes.fsta import FSTAResearch,LANE
    from quant_research.core.experiment import EvidenceError
    p=market();extra=p.loc[p.ts_code.eq('OLD')].assign(ts_code='OTHER',open=10.,close=10.,is_suspended=False,is_delisted=False)
    p=pd.concat([p,extra],ignore_index=True)
    t=pd.DataFrame([('2025-05-23','OTHER',.5)],columns=['formation_date','ts_code','target_weight'])
    d,h,orders=simulate_weight_target_portfolio(p,t,cost_bps=0,declared_aum=1e8)
    a=FSTAResearch.__new__(FSTAResearch);a.initial_cash=1e8;a.lane=LANE;a.prices=prepare_share_exchange_prices(p,[event()]);a.share_exchanges=(event(),)
    result={'daily_equity':d,'holdings':h,'trade_ledger':orders}
    assert a.audit(result,t,cost=0.)['noncash_transfers']['status']=='not_applicable'
    assert 'noncash_transfer_cny'not in h
    with pytest.raises(EvidenceError,match='incomplete noncash'):
        a.audit({**result,'holdings':h.assign(position_adjustment=0.)},t,cost=0.)
    with pytest.raises(EvidenceError,match='rights data requires'):
        a.audit({**result,'rights_ledger':pd.DataFrame()},t,cost=0.)
