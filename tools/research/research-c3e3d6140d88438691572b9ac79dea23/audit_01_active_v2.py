"""FIRE66-01 post-signal and forced-sale readback; no account rerun."""
from pathlib import Path
import json
import pandas as pd

from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.core.evaluation import metrics
import study as study

ITEM='FIRE66-01'
ROOT=study.OUT
RESULT=read_json(ROOT/'campaign/bank_fire_cashflow/items'/ITEM/'result.json')
CACHE=RunStore(ROOT/'campaign/_accounts')
ROLES={**RESULT['accounts'],**RESULT['base_accounts']}
START=pd.Timestamp('2022-07-07')

def book(role):
    r=ROLES[role]
    return CACHE.load_account(r['account_id'],r['identity'],required=True)[0]

def main():
    relevant=('candidate','control','parent','extra','base:candidate',
              'candidate_withdrawal','candidate_withdrawal_cost',
              'control_withdrawal','control_withdrawal_cost',
              'parent_withdrawal','parent_withdrawal_cost',
              'extra_withdrawal','extra_withdrawal_cost',
              'base:candidate_withdrawal','base:candidate_withdrawal_cost')
    active={};forced={};payments={};common_dd={}
    for role in relevant:
        b=book(role);d=b['daily_equity'].copy()
        d.trade_date=pd.to_datetime(d.trade_date)
        a=d[d.trade_date.ge(START)]
        assert len(a)>700
        m=metrics(a.daily_return)
        active[role]={'start':str(START.date()),'end':str(a.trade_date.iloc[-1].date()),
                      'sessions':len(a),'start_nav_cny':float(d.loc[d.trade_date.lt(START),'nav_cny'].iloc[-1]),
                      'end_nav_cny':float(a.nav_cny.iloc[-1]),'continuing_account_metrics':m}
        nav=d.nav_cny;dd=nav/nav.cummax()-1
        trough=dd.idxmin();peak=nav.loc[:trough].idxmax()
        common_dd[role]={'full_peak':str(d.loc[peak,'trade_date'].date()),
                         'full_trough':str(d.loc[trough,'trade_date'].date()),
                         'full_max_drawdown':float(dd.loc[trough]),
                         'both_before_signal':bool(d.loc[trough,'trade_date']<START)}
        if 'withdrawal' in role:
            fs=d[d.forced_sale_count.gt(0)]
            orders=b['orders'].copy();orders.trade_date=pd.to_datetime(orders.trade_date)
            forced[role]=[]
            for r in fs.itertuples():
                on=orders[(orders.trade_date.eq(r.trade_date))&orders.fill_quantity.lt(0)]
                forced[role].append({'date':str(r.trade_date.date()),'forced_sale_count':int(r.forced_sale_count),
                    'withdrawal_cny':float(r.withdrawal_cny),'end_day_cash_cny':float(r.cash_cny),
                    'end_day_reserve_breach':bool(r.reserve_breach),
                    'all_filled_sell_orders_on_day':[{'code':z.ts_code,'quantity':float(z.fill_quantity),
                        'gross_cny':float(-z.fill_quantity*z.execution_price),'reason':str(z.reason)} for z in on.itertuples()]})
            ca=b['corporate_actions'].copy()
            paid=ca[ca.phase.isin(('pay_close','weekend_pay_open')) & ca.cash.gt(0)].copy()
            paid.trade_date=pd.to_datetime(paid.trade_date)
            months=paid.groupby(paid.trade_date.dt.to_period('M')).cash.sum()
            all_months=pd.period_range('2022-01','2025-12',freq='M')
            payments[role]={'positive_payment_months':int(months.gt(0).sum()),
                            'calendar_months':len(all_months),
                            'positive_by_year':{str(y):int(months[months.index.year==y].gt(0).sum())
                                                for y in (2022,2023,2024,2025)},
                            'zero_payment_months':[str(x) for x in all_months if x not in months.index]}
    assert common_dd['candidate']['full_peak']==common_dd['control']['full_peak']
    assert common_dd['candidate']['full_trough']==common_dd['control']['full_trough']
    out={'schema':'fire66_01_account_readback_clarification_v2','item_id':ITEM,
         'source_result':str(ROOT/'campaign/bank_fire_cashflow/items'/ITEM/'result.json'),
         'no_account_rerun':True,'start_note':'2022-07-07 is the first execution session following the 2022-07-06 first non-warmup formation; metrics are continuing-account conditional slices, not a new empty-start cohort or independent sample.',
         'active':active,'common_drawdown':common_dd,'forced_sales':forced,'payment_months':payments}
    dest=ROOT/'analysis'/ITEM/'active-and-payment-readback-v2.json'
    assert not dest.exists()
    write_json(dest,out)
    print(json.dumps({'full_dd':{k:common_dd[k] for k in ('candidate','control')},
      'active':{k:active[k]['continuing_account_metrics'] for k in ('candidate','control','parent','extra','base:candidate')},
      'forced':{k:[x['date'] for x in v] for k,v in forced.items()},
      'payment_months':{k:v['positive_payment_months'] for k,v in payments.items()}},ensure_ascii=False),flush=True)

if __name__=='__main__':main()


