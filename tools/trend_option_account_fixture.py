"""Integrated synthetic ETF/option funding and reconstruction checks."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import json

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref
from trend_option_account import replay,audit
from trend_account import replay as etf_replay


def data(gross=.95):
    dates=pd.bdate_range('2020-01-01',periods=26);q=pd.DataFrame(dict(trade_date=dates,ts_code='ETF',open=10.,high=11.,low=9.,
        close=10.,pre_close=10.,volume_shares=1000000.,up_limit=11.,down_limit=9.,source_admitted=True,valuation_only=False))
    weights=pd.DataFrame(gross,index=dates[::5],columns=['ETF'])
    o=pd.DataFrame([dict(trade_date=d,ts_code=code,close=p,settle=p,vol=100.,per_unit=10000.,exercise_price=k,
        maturity_date=pd.Timestamp(expiry),call_put=kind,underlying_close=4.,source_admitted=True,opening_margin=2400.,days_to_maturity=(pd.Timestamp(expiry)-d).days)
        for d in dates for code,p,k,kind,expiry in [('LONG',.05,4.,'P','2020-04-22'),('SHORT',.01,3.5,'P','2020-04-22'),
            ('LONG2',.04,4.,'P','2020-05-27'),('SHORT2',.015,3.5,'P','2020-05-27'),('CALL',.01,4.5,'C','2020-04-22')]])
    def selector(item,**kwargs):
        if item=='I11-B01':return [SimpleNamespace(ts_code='LONG',side=1,tranche='single')]
        if item in ['I11-B02','I11-B03','BCTRL_roll_delay5']:return [SimpleNamespace(ts_code='LONG',side=1,tranche='single'),SimpleNamespace(ts_code='SHORT',side=-1,tranche='single')]
        if item=='BCTRL_call_mirror':return [SimpleNamespace(ts_code='CALL',side=1,tranche='single')]
        if item=='I11-B04':return [SimpleNamespace(ts_code='LONG',side=1,tranche='single'),SimpleNamespace(ts_code='CALL',side=-1,tranche='single')]
        if item=='I11-B05':return [SimpleNamespace(ts_code=c,side=s,tranche=t) for c,s,t in [('LONG',1,'short'),('SHORT',-1,'short'),('LONG2',1,'long'),('SHORT2',-1,'long')]]
        return []
    return dates,q,weights,o,selector


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);args=parser.parse_args()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True);checks=[]
    for item in ['I11-B01','I11-B02','I11-B03','I11-B04','I11-B05','BCTRL_call_mirror','BCTRL_roll_delay5']:
        for cost,delay in [(1.,1),(2.,1),(1.,2)]:
            dates,q,w,o,selector=data()
            tables,checked=replay(q,[],dates,w,o,item,cost=cost,delay=delay,option_selector=selector)
            assert tables['daily_account'].cash_after.min()>=0
            if item=='I11-B04':assert tables['option_fills'].empty
            else:assert tables['fills'].query('asset_class == "option"').trade_date.min()==str(dates[delay+(5 if item=='BCTRL_roll_delay5' else 0)].date())
            assert tables['daily_account'].iloc[0].reported_nav==100000.
            folder=root/f'{item}-{cost}-{delay}';folder.mkdir()
            for name,frame in tables.items():frame.to_parquet(folder/(name+'.parquet'),index=False)
            restored={name:pd.read_parquet(folder/(name+'.parquet')) for name in tables}
            audit(restored,q,[],o)
            checks.append(dict(case=f'{item}_{cost}_{delay}_persisted',audit=checked))
    # The ETF buys first: a fully invested intended target exhausts option cash.
    dates,q,w,o,selector=data(1.)
    for col in ['open','high','low','close','pre_close','up_limit','down_limit']:q[col]/=10
    tables,checked=replay(q,[],dates,w,o,'I11-B01',option_selector=selector)
    assert tables['option_fills'].empty and tables['option_positions'].empty
    assert tables['option_attempts'].filled_quantity.sum()==0
    def decision(day,portfolio):
        return dict(orders=[],rebalance=pd.Timestamp(day) in w.index,target_portfolio={'target_positions':{'ETF':{'target_weight':1.}}})
    parent,_=etf_replay(q,[],dates.strftime('%Y-%m-%d'),decision,cost=1.,delay=1,initial_cash=100000.,
        open_target_policy=dict(minimum_order_notional=1000.,symbol_order=['ETF'],preserve_odd_lot_residue=True))
    np.testing.assert_array_equal(parent['daily_account'].reported_nav,tables['daily_account'].reported_nav)
    checks.append(dict(case='etf_first_insufficient_option_cash_exact_parent_parity',audit=checked))
    # Today's future option close cannot enter today's ETF opening target size.
    dates,q,w,o,selector=data(.95)
    baseline,_=replay(q,[],dates,w,o,'I11-B01',option_selector=selector)
    shocked=o.copy();shocked.loc[shocked.trade_date.eq(dates[6])&shocked.ts_code.eq('LONG'),'close']=5.
    changed,_=replay(q,[],dates,w,shocked,'I11-B01',option_selector=selector)
    a=baseline['etf_order_intentions'].query('trade_date == "2020-01-09"')
    b=changed['etf_order_intentions'].query('trade_date == "2020-01-09"')
    assert not a.empty
    pd.testing.assert_frame_equal(a,b,check_exact=True)
    checks.append(dict(case='same_day_option_close_not_used_at_etf_open',passed=True))
    dates,q,w,o,selector=data(.8)
    events=[dict(kind='cash_dividend',symbol='ETF',record_date=str(dates[2].date()),ex_date=str(dates[3].date()),pay_date=str(dates[8].date()),cash_per_share=.1),
        dict(kind='split',symbol='ETF',ex_date=str(dates[10].date()),share_ratio='2',rounding='exact_integer')]
    for col in ['open','high','low','close','pre_close','up_limit','down_limit']:q.loc[q.trade_date>=dates[10],col]/=2
    tables,checked=replay(q,events,dates,w,o,'I11-B02',option_selector=selector)
    assert tables['daily_account'].iloc[3].receivables==800.
    assert tables['daily_account'].iloc[8].settlement_cashflow==800.
    assert tables['corporate_actions'].query('kind == "split"').position_adjustment.sum()>0
    checks.append(dict(case='dividend_record_payment_and_split_with_options',audit=checked))
    for field in ['cash_after','option_market_value']:
        broken={k:v.copy(deep=True) for k,v in tables.items()};broken['daily_account'].loc[3,field]+=1
        rejected=False
        try:audit(broken,q,events,o)
        except AssertionError:rejected=True
        assert rejected;checks.append(dict(case='reject_corrupt_'+field,passed=True))
    for table,column in [('option_margin_events','temporarily_required_margin'),('option_attempts','cash_before')]:
        broken={k:v.copy(deep=True) for k,v in tables.items()};assert not broken[table].empty
        broken[table].loc[0,column]+=1;rejected=False
        try:audit(broken,q,events,o)
        except AssertionError:rejected=True
        assert rejected;checks.append(dict(case='reject_corrupt_'+table+'_'+column,passed=True))
    for cost,delay in [(1.,1),(2.,1),(1.,2)]:
        dates,q,w,o,selector=data(.8)
        base,_=replay(q,[],dates,w,o,'I11-B01',cost=cost,delay=delay,option_selector=selector)
        missing=q.copy();missing['ts_code']='UNLISTED'
        for column in ['open','high','low','close','pre_close']:missing[column]=np.nan
        extended=pd.concat([q,missing],ignore_index=True);weights=w.assign(UNLISTED=0.)
        kept,checked=replay(extended,[],dates,weights,o,'I11-B01',cost=cost,delay=delay,option_selector=selector)
        for table in ['daily_account','daily_equity','fills','positions']:
            pd.testing.assert_frame_equal(base[table],kept[table],check_exact=True)
        weights['UNLISTED']=.1;rejected=False
        try:replay(extended,[],dates,weights,o,'I11-B01',cost=cost,delay=delay,option_selector=selector)
        except AssertionError:rejected=True
        assert rejected
        checks.append(dict(case=f'unused_unlisted_does_not_change_books_active_missing_source_rejected_{cost}_{delay}',audit=checked))
    import trend_option_cash,trend_option_account
    result=dict(schema='trend_option_account_fixture.v1',passed=len(checks),checks=checks,candidate_accounts_executed=0,
        code_refs=[file_ref(__file__),file_ref(trend_option_cash.__file__),file_ref(trend_option_account.__file__)])
    (root/'fixture.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(passed=len(checks),candidate_accounts_executed=0)),flush=True)


if __name__=='__main__':main()
