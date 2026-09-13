"""Synthetic-only checks for funded dynamic family allocation."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import time

import numpy as np
import pandas as pd
from backtesting import Strategy

from trend_early_definitions import file_ref
from trend_family_cash import replay_family
from trend_family_audit import audit_family


class Hold(Strategy):
    def init(self):pass
    def next(self):
        if not self.position:self.buy(size=.9)


def fixture(periods=28,base=None,policy=None,prices=None):
    dates=pd.bdate_range('2021-01-04',periods=periods)
    base=base or {'macd_core':.5,'supertrend_capture':.5}
    policy=policy or dict(policy_type='northbound_flow_regime_switch',flow_window_bars=20,
        zscore_lookback_bars=120,zscore_threshold=.25,risk_on_weights={'macd_core':.8,'supertrend_capture':.2})
    prices=np.full(periods,10.) if prices is None else np.asarray(prices)
    specs=[]
    for c,weight in base.items():
        q=pd.DataFrame(dict(trade_date=dates,ts_code='TEST.SH',open=prices,high=prices*1.02,
            low=prices*.98,close=prices,pre_close=np.r_[prices[0],prices[:-1]],volume_shares=1e7,
            up_limit=prices*1.2,down_limit=prices*.8,source_admitted=True,valuation_only=False))
        signals=pd.DataFrame(dict(Open=prices,High=prices*1.02,Low=prices*.98,Close=prices,Volume=1e7),index=dates)
        specs.append(dict(sleeve_id=c+'-TEST',component_id=c,initial_cash=100000*weight,
            strategy_class=Hold,parameters={},quotes=q,events=[],signal_bars=signals))
    state=pd.DataFrame(dict(state_raw=np.arange(periods)>=2,source_admitted=True),index=dates.strftime('%Y-%m-%d'))
    return specs,dates,base,policy,state


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);parser.add_argument('--compiled',required=True)
    args=parser.parse_args();root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    started=time.perf_counter();records=[]
    def run(name,data,delay=1,cost=1.):
        specs,dates,base,policy,flow=data
        tables=replay_family(specs,dates,base,policy,delay=delay,cost=cost,flow_state=flow)
        report=audit_family(tables,specs,flow_state=flow)
        from trend_review import attribute
        report['attribution']=attribute(tables)[0]
        records.append(dict(name=name,**report));print(name,'passed',flush=True)
        return tables
    data=fixture();tables=run('flat_manual_currency',data)
    normal=tables['fills'];native=normal[normal.intent_kind.eq('fraction_of_available_open_cash')]
    assert native.fill_quantity.tolist()==[4400,4400]
    first=tables['allocation'].query("trade_date=='2021-01-07'")
    assert np.allclose(sorted(first.requested_weight),[.2,.8])
    family=normal[normal.trade_date.eq('2021-01-07')&normal.intent_kind.str.startswith('family_')]
    assert sorted(family.fill_quantity)==[-2600,2600]
    assert tables['daily_account'].reported_nav.le(100000).all()
    # Flat prices make final aggregate loss equal all actual slippage plus fees.
    expected=100000-normal.cost.sum()-normal.slippage_cost.sum()
    assert abs(tables['daily_account'].reported_nav.iloc[-1]-expected)<1e-7
    # Increasing capital does not manufacture unitized component gains.
    assert tables['allocation'].unit_nav.le(1+1e-12).all()
    run('double_slippage',fixture(),cost=2.)
    delayed=run('one_more_session_delay',fixture(),delay=2)
    assert delayed['allocation'].query("trade_date=='2021-01-07'").requested_weight.eq(.5).all()
    assert delayed['allocation'].query("trade_date=='2021-01-08'").requested_weight.max()==.8
    data_halt=fixture();q=data_halt[0][1]['quotes'];q.loc[3,'valuation_only']=True;q.loc[3,'volume_shares']=0.
    halted=run('halt_donor_cash_cap',data_halt)
    family=halted['fills'].query("trade_date=='2021-01-07' and intent_kind=='family_withdrawal'")
    assert family.fill_quantity.eq(0).all()
    assert abs(halted['allocation'].query("trade_date=='2021-01-07'").actual_transfer).max()<6000
    dividend=fixture()
    for spec in dividend[0]:
        spec['events']=[dict(kind='cash_dividend',symbol='TEST.SH',record_date='2021-01-06',
            ex_date='2021-01-07',pay_date='2021-01-11',cash_per_share=.1)]
    div=run('record_date_entitlement_after_family_sale',dividend)
    assert div['corporate_actions'].query("kind=='dividend_pay'").cash_paid.sum()==880.
    split=fixture()
    for spec in split[0]:
        spec['events']=[dict(kind='split',symbol='TEST.SH',ex_date='2021-01-07',share_ratio=2.,rounding='exact_integer')]
        for key in ['open','high','low','close','pre_close','up_limit','down_limit']:spec['quotes'].loc[3:,key]/=2.
    run('split_then_funded_family_rescale',split)
    listed=fixture()
    spec=listed[0][1];spec['quotes']['pre_inception']=False;spec['quotes']['listed_date']='2021-01-11'
    spec['quotes'].loc[:4,'pre_inception']=True
    spec['quotes'].loc[:4,['open','high','low','close','pre_close']]=np.nan
    spec['signal_bars']=spec['signal_bars'].iloc[5:]
    run('prelisting_cash_receives_internal_funding',listed)
    short=fixture(periods=20);prefix=run('complete_account_prefix',short)
    pd.testing.assert_frame_equal(tables['daily_account'].iloc[:20].reset_index(drop=True),prefix['daily_account'],check_exact=True)
    multiple=fixture();extended=[]
    for spec in multiple[0]:
        for suffix,price_factor in [('A',1.),('B',1.71)]:
            part=deepcopy(spec);part['sleeve_id']+='-'+suffix;part['initial_cash']/=2
            part['quotes']['ts_code']='TEST'+suffix+'.SH'
            for key in ['open','high','low','close','pre_close','up_limit','down_limit']:part['quotes'][key]*=price_factor
            part['signal_bars'].loc[:,['Open','High','Low','Close']]*=price_factor
            extended.append(part)
    run('two_assets_per_family_currency_conservation',(extended,*multiple[1:]))
    empty=fixture(prices=np.full(28,100000.));cash_only=run('all_cash_zero_round_lots',empty)
    assert cash_only['daily_account'].reported_nav.eq(100000.).all()
    for name,table,column in [('cash','daily_account','cash_after'),('unit_issue','fund_unit_events','units_after'),
        ('cash_transfer','transfers','amount'),('allocation_request','allocation','requested_weight'),
        ('order_quantity','fills','requested_quantity')]:
        bad={k:v.copy(deep=True) for k,v in tables.items()};bad[table].loc[bad[table].index[0],column]+=1.
        try:audit_family(bad,data[0],flow_state=data[4])
        except AssertionError:records.append(dict(name='reject_'+name,status='passed'))
        else:raise AssertionError('tamper accepted: '+name)
    # Saved and reloaded tables must support the same independent audit.
    saved=root/'serialized';saved.mkdir()
    for name,frame in tables.items():frame.to_parquet(saved/(name+'.parquet'),index=False)
    loaded={p.stem:pd.read_parquet(p) for p in saved.glob('*.parquet')}
    records.append(dict(name='serialized_reaudit',**audit_family(loaded,data[0],flow_state=data[4])))
    # Full native parameter sets, with one synthetic symbol per family only.
    from strategies.catalog import load_strategy_class
    compilation=json.loads(Path(args.compiled).read_text(encoding='utf-8'))
    definitions=[r for r in compilation['records'] if r['allocation_policy']]
    assert len(definitions)==7
    prices=10*np.exp(.035*np.sin(np.arange(90)/4)+.01*np.cos(np.arange(90)/11))
    for definition in definitions:
        base={c['component_id']:c['weight'] for c in definition['components']}
        test=fixture(90,base,definition['allocation_policy'],prices)
        for spec,component in zip(test[0],definition['components']):
            spec['strategy_class']=load_strategy_class(component['strategy']);spec['parameters']=component['parameters']
        for variant,delay,cost in [('normal',1,1.),('cost',1,2.),('delay',2,1.)]:
            run(definition['definition_id']+'-'+variant,test,delay,cost)
    # Same-day future close cannot change earlier opening family/native fills.
    shocked=fixture();shocked[0][0]['quotes'].loc[12,'close']*=1.07
    shocked[0][0]['signal_bars'].iloc[12,3]*=1.07
    result=run('opening_does_not_consume_current_close',shocked)
    first=tables['fills'][tables['fills'].trade_date.le('2021-01-20')]
    second=result['fills'][result['fills'].trade_date.le('2021-01-20')]
    columns=['trade_date','sleeve_id','intent_kind','requested_quantity','fill_quantity','execution_price','fill_notional','cost']
    pd.testing.assert_frame_equal(first[columns].reset_index(drop=True),second[columns].reset_index(drop=True),check_exact=True)
    body=dict(purpose='synthetic engineering only; no real candidate accounts or market returns',checks=records,passed=len(records),
        code_refs=[file_ref(__file__),file_ref(Path(__file__).with_name('trend_family_cash.py')),file_ref(Path(__file__).with_name('trend_family_audit.py')),
            file_ref(Path(__file__).with_name('trend_early_account.py'))],
        compilation_ref=file_ref(args.compiled),provider_api_calls=0,candidate_returns_computed=0,seconds=time.perf_counter()-started)
    (root/'fixture.json').write_text(json.dumps(body,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(passed=len(records),seconds=body['seconds']),indent=2))


if __name__=='__main__':main()
