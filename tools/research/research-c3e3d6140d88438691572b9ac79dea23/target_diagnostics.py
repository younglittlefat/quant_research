"""FIRE66 target-only economic and initial board-lot diagnostics, no accounts."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json
from quant_research.continuity.session import reference
from quant_research.markets.cash_account import transaction_cost
from study import ROOT,RUN,OUT,PLAN,POLICY,adapter,policy

def main():
    proof=read_json(OUT/'target-preflight-v1.json')
    a=adapter()
    frame=a.source_frame[['formation_date','ts_code','close_price']].drop_duplicates(['formation_date','ts_code'])
    assert not frame.duplicated(['formation_date','ts_code']).any()
    evidence={}
    for i,key in enumerate(policy.KEYS,1):
        item=f'FIRE66-{i:02}'
        roles={}
        for role,direction in a.target_directions.items():
            table,_=a.targets(key,direction)
            stock=table[~table.ts_code.isin(policy.BONDS)].merge(frame,on=['formation_date','ts_code'],how='left',validate='many_to_one')
            assert len(stock)==170 and stock.close_price.notna().all(),(item,role,len(stock))
            rows=[]
            for r in stock.itertuples():
                day=pd.Timestamp(r.formation_date)
                next_day=a.market.next_session(day)
                lot=100.*float(r.close_price)
                fee=transaction_cost(lot,next_day,True,False)
                budget=920000.*float(r.target_weight)
                rows.append({'formation':str(day.date()),'ts_code':r.ts_code,
                             'target_weight':float(r.target_weight),
                             'formation_lot_plus_fee_cny':float(lot+fee),
                             'initial_withdrawal_investable_sleeve_cny':budget,
                             'proxy_affordable':bool(lot+fee<=budget+1e-8)})
            bad=[r for r in rows if not r['proxy_affordable']]
            states=a.state_receipts[f'{key}:{direction}']
            roles[role]={'target_rows':len(table),'stock_rows':len(stock),
                         'proxy_unaffordable_count':len(bad),'proxy_unaffordable_examples':bad[:20],
                         'max_lot_plus_fee_cny':max(r['formation_lot_plus_fee_cny'] for r in rows),
                         'min_initial_sleeve_cny':min(r['initial_withdrawal_investable_sleeve_cny'] for r in rows),
                         'states':states}
            print(item,role,'proxy unaffordable',len(bad),flush=True)
        candidate=roles['candidate']['states']
        diagnostic={'roles':roles,
                    'target_interventions':proof[item]['target_interventions'],
                    'returns_observed':False,'accounts_run':False}
        if key=='season_due_budget':
            diagnostic['nominal_cash_shortfall_formations']=[s['formation'] for s in candidate if s.get('shortfall_signal')]
            diagnostic['stock_budget_40_formations']=[s['formation'] for s in candidate if s.get('stock_budget')==.4]
            diagnostic['stock_budget_50_formations']=[s['formation'] for s in candidate if s.get('stock_budget')==.5 and not s.get('warmup')]
            diagnostic['common_fallback_formations']=[s['formation'] for s in candidate if s.get('warmup')]
        if key=='bond_coloss':
            active=[s for s in candidate if not s.get('warmup')]
            diagnostic['high_weight_bond_counts']={c:sum(s.get('chosen_bond')==c for s in active) for c in policy.BONDS}
            diagnostic['bond_switch_count']=sum(active[k].get('chosen_bond')!=active[k-1].get('chosen_bond') for k in range(1,len(active)))
        if key=='ex_price_recovery':
            diagnostic['warmup_formations']=[s['formation'] for s in candidate if s.get('warmup')]
        evidence[item]=diagnostic
    result={'schema':'fire66_target_only_diagnostics_v1','run_id':RUN,
            'policy_ref':reference(POLICY),'plan_ref':reference(PLAN),
            'target_preflight_ref':reference(OUT/'target-preflight-v1.json'),
            'initial_capital_cny':1e6,'withdrawal_reserve_cny':80000.,
            'proxy_limit':'Formation close plus exact one-lot buy fee compared with initial 920k investable sleeve. This is a necessary initial affordability proxy, not next-open price/whole-portfolio cash or later NAV guarantee.',
            'items':evidence,'returns_observed':False,'accounts_run':False}
    RunStore(OUT).freeze('target-only-diagnostics-v1.json',result)
    print('FIRE66 target-only economic diagnostics saved',flush=True)

if __name__=='__main__':main()
