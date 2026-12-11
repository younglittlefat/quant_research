"""Read already computed FIRE60-05 native holdings/orders; no replay."""
from pathlib import Path
import json
import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/research-sessions/research-92269b354ed24ca9829df26b3a602936'
ITEM='FIRE60-05'
BONDS={'511010.SH','511260.SH'}

def main():
    result=read_json(OUT/'campaign/bank_fire_cashflow/items'/ITEM/'result.json')
    target=read_json(OUT/'target-preflight-v2.json')[ITEM]['formation_states']['candidate']
    states=[{'date':s['date'],'bank_budget':s['bank_weight'],'pressure':s['pressure']} for s in target]
    signals=[s for i,s in enumerate(states) if i and s['bank_budget']!=states[i-1]['bank_budget']]
    assert len(states)==17 and sum(s['pressure'] for s in states)==3 and len(signals)==1
    signal=pd.Timestamp(signals[0]['date'])
    cache=RunStore(OUT/'campaign/_accounts')
    roles={}
    for role in ('candidate','control','parent','reverse','candidate_delay'):
        ref=result['accounts'][role]
        books,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
        p=books['positions'].copy();d=books['daily_equity'].set_index('trade_date')
        p['kind']=p.ts_code.map(lambda c:'government' if c in BONDS else 'bank')
        wide=p.groupby(['trade_date','kind']).market_value.sum().unstack(fill_value=0)
        exposure=wide.reindex(d.index,fill_value=0).div(d.nav_cny,axis=0)
        o=books['orders'].copy()
        window=exposure.loc[signal-pd.Timedelta(days=4):signal+pd.Timedelta(days=10)]
        fill=o[(o.trade_date>=signal)&(o.trade_date<=signal+pd.Timedelta(days=10))&o.fill_quantity.ne(0)].copy()
        fill['kind']=fill.ts_code.map(lambda c:'government' if c in BONDS else 'bank')
        role_rows=[{'date':str(k.date()),'bank_market_value_nav':float(v['bank']),
                    'government_market_value_nav':float(v['government'])}
                   for k,v in window.iterrows()]
        after=exposure.loc[exposure.index>signal]
        immediate=after.head(5)
        roles[role]={'account_id':ref['account_id'],'near_switch_daily':role_rows,
            'first_five_after_bank_exposure_range':[float(immediate.bank.min()),float(immediate.bank.max())],
            'first_five_after_government_exposure_range':[float(immediate.government.min()),float(immediate.government.max())],
            'fills_near_switch':{'bank_orders':int(fill.kind.eq('bank').sum()),
                'government_orders':int(fill.kind.eq('government').sum()),
                'bank_net_trade_notional_cny':float((fill.loc[fill.kind.eq('bank'),'fill_quantity']*
                    fill.loc[fill.kind.eq('bank'),'execution_price']).sum()),
                'government_net_trade_notional_cny':float((fill.loc[fill.kind.eq('government'),'fill_quantity']*
                    fill.loc[fill.kind.eq('government'),'execution_price']).sum()),
                'fill_dates':sorted(str(x.date()) for x in fill.trade_date.unique())}}
    proof={'kind':'native_read_only_budget_switch','item_id':ITEM,'signal_states':states,
           'switch_signals':signals,'returns_observed_by_this_script':False,
           'roles':roles,'interpretation':'One 50% to 25% target reduction at 2025-06-26 and no subsequent reverse signal in exposed window; actual delayed fills/market-value exposures from native account only; weight drift prevents exact fixed exposure.'}
    dest=OUT/'analysis'/ITEM/'budget-switch-audit.json';write_json(dest,proof)
    print(json.dumps({'signals':signals,'roles':{k:{'first_five_after_bank_exposure_range':v['first_five_after_bank_exposure_range'],
      'first_five_after_government_exposure_range':v['first_five_after_government_exposure_range'],
      'fills_near_switch':v['fills_near_switch']} for k,v in roles.items()}},ensure_ascii=False),flush=True)

if __name__=='__main__':main()
