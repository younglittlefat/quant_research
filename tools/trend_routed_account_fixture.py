"""Synthetic, independently priced checks for the native routing cash bridge."""
from pathlib import Path
import argparse
import json

import pandas as pd

from trend_early_definitions import file_ref
from trend_routed_account import replay,audit
from trend_review import attribute


def fixture():
    calendar=pd.bdate_range('2020-01-01',periods=8);symbol='FIXTURE'
    quotes=pd.DataFrame(dict(trade_date=calendar,ts_code=symbol,open=10.,high=11.,low=9.,close=10.,
        pre_close=10.,volume_shares=1000000.,up_limit=11.,down_limit=9.,source_admitted=True,valuation_only=False))
    def panel(value):return pd.DataFrame(value,index=calendar,columns=[symbol])
    context=dict(calendar=calendar,symbols=(symbol,),raw_open=panel(10.),raw_high=panel(11.),
        raw_low=panel(9.),raw_close=panel(10.),adj_factor=panel(1.),sigma20=panel(.01),adv20=panel(1000000.),
        illiq20=panel(.02),illiq_q75=panel(.01),cs20=panel(.02),cs_q75=panel(.01),
        gap=panel(0.),gap_q75=panel(.01),mean_routes={},q90_routes={})
    weights=pd.DataFrame(1.,index=calendar[:1],columns=[symbol])
    return calendar,quotes,weights,context


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);args=parser.parse_args()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    results=[]
    for family in ['A','B','C']:
        for n in range(1,6):
            item=f'I29-{family}{n:02}'
            for variant,cost,delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
                dates,quotes,weights,context=fixture()
                tables,checked=replay(quotes,[],dates,weights,context,item,cost=cost,delay=delay)
                fills=tables['fills'];positive=fills[fills.fill_quantity!=0] if not fills.empty else fills
                if not positive.empty:
                    assert pd.to_datetime(positive.trade_date).min()>=dates[delay]
                assert tables['daily_account'].cash_after.min()>=0
                attribution,_=attribute(tables)
                assert attribution['max_daily_nav_attribution_error']<1e-6
                results.append(dict(case=item+'_'+variant,audit=checked,filled_shares=int(fills.fill_quantity.sum()) if not fills.empty else 0))
    dates,quotes,weights,context=fixture()
    tables,checked=replay(quotes,[],dates,weights,context,'I29-A02')
    first=tables['fills'];first=first[first.trade_date==str(dates[1].date())]
    assert first.session.tolist()==['open','close'] and first.fill_quantity.tolist()==[5000,4900]
    expected_cash=100000-9900*10.005-(5000*10.005*.0003+4900*10.005*.0003)
    assert abs(tables['daily_account'].iloc[1].cash_after-expected_cash)<1e-7
    results.append(dict(case='open_close_integer_cash',expected_cash=expected_cash,audit=checked))
    # A later payment must not fund the second route leg on ex-date.
    dates,quotes,weights,context=fixture()
    events=[dict(kind='cash_dividend',symbol='FIXTURE',record_date=str(dates[1].date()),
        ex_date=str(dates[2].date()),pay_date=str(dates[5].date()),cash_per_share=.1)]
    quotes.loc[2:,'close']=9.9;context['raw_close'].iloc[2:]=9.9
    tables,checked=replay(quotes,events,dates,weights,context,'I29-A03')
    assert tables['daily_account'].iloc[2].receivables==500.
    assert tables['daily_account'].iloc[4].receivables==500.
    assert tables['daily_account'].iloc[5].receivables==0.
    assert tables['daily_account'].iloc[5].settlement_cashflow==500.
    results.append(dict(case='record_ex_pay_separation',audit=checked))
    # Split an existing holding and the still-pending second open leg.
    dates,quotes,weights,context=fixture()
    events=[dict(kind='split',symbol='FIXTURE',ex_date=str(dates[2].date()),share_ratio='2',rounding='exact_integer')]
    for field in ['open','high','low','close','pre_close','up_limit','down_limit']:
        quotes.loc[2:,field]/=2
    for field in ['raw_open','raw_high','raw_low','raw_close']:context[field].iloc[2:]/=2
    context['adj_factor'].iloc[2:]*=2
    tables,checked=replay(quotes,events,dates,weights,context,'I29-A03')
    split_rows=tables['positions'][tables['positions'].trade_date==events[0]['ex_date']]
    assert split_rows.position_adjustment.sum()==5000
    assert split_rows.position_after.sum()==19900
    results.append(dict(case='split_pending_child_units',audit=checked))
    # A valuation-only daily row cannot produce an opening or closing fill.
    dates,quotes,weights,context=fixture();quotes.loc[1,'valuation_only']=True
    tables,checked=replay(quotes,[],dates,weights,context,'I29-A02')
    assert tables['fills'].query('trade_date == "2020-01-02"').fill_quantity.sum()==0
    assert tables['daily_account'].iloc[2].market_value>0
    results.append(dict(case='halt_defer_all_child_sessions',audit=checked))
    # The persisted audit must reject a broken cash identity, independent of replay.
    corrupted={k:v.copy(deep=True) for k,v in tables.items()}
    corrupted['daily_account'].loc[2,'cash_after']+=1
    rejected=False
    try:audit(corrupted,quotes,[])
    except AssertionError:rejected=True
    assert rejected
    results.append(dict(case='corrupted_persisted_cash_rejected',passed=True))
    dates,quotes,weights,context=fixture();weights[:]=0.
    empty,checked=replay(quotes,[],dates,weights,context,'I29-A01')
    attribution,_=attribute(empty)
    assert attribution['total_pnl_cny']==0 and empty['fills'].empty
    results.append(dict(case='all_cash_empty_table_attribution',audit=checked))
    # An explicitly evidenced morning halt blocks only the opening route.
    dates,quotes,weights,context=fixture()
    quotes['opening_halt']=False;quotes['full_session_halt']=False;quotes['afternoon_halt']=False
    quotes['observed_open']=quotes.open
    quotes.loc[1,'observed_open']=10.2;context['raw_open'].iloc[1]=10.2
    quotes.loc[1,['opening_halt','valuation_only']]=True
    morning,checked=replay(quotes,[],dates,weights,context,'I29-A02')
    first=morning['fills'].query('trade_date == "2020-01-02"')
    assert first.loc[first.session.eq('open'),'fill_quantity'].sum()==0
    assert first.loc[first.session.eq('close'),'fill_quantity'].sum()>0
    results.append(dict(case='opening_halt_preserves_actual_close_route',audit=checked))
    dates,quotes,weights,context=fixture()
    quotes['afternoon_halt']=False;quotes.loc[1,'afternoon_halt']=True
    afternoon,checked=replay(quotes,[],dates,weights,context,'I29-A02')
    first=afternoon['fills'].query('trade_date == "2020-01-02"')
    assert first.loc[first.session.eq('open'),'fill_quantity'].sum()>0
    assert first.loc[first.session.eq('close'),'fill_quantity'].sum()==0
    results.append(dict(case='afternoon_halt_preserves_actual_open_route',audit=checked))
    for name,table in tables.items():table.to_parquet(root/(name+'.parquet'),index=False)
    body=dict(status='engineering_fixture_passed',cases=results,case_count=len(results),
        candidate_returns_computed=0,market_data_calls=0,
        code_refs=[file_ref(__file__),file_ref(Path(__file__).with_name('trend_routed_account.py'))],
        boundary='Synthetic accounting and routing checks only; no real source admission, lane trial, candidate result or historical qualification.')
    (root/'fixture.json').write_text(json.dumps(body,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(status=body['status'],case_count=len(results),candidate_returns_computed=0)))


if __name__=='__main__':main()
