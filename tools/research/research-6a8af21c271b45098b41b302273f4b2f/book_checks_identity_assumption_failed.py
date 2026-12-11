"""Reconcile frozen implementation with native books; no new accounts."""
import argparse
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.session import reference
from quant_research.continuity.implementation import inspect_participation
from quant_research.runner import frame_identity
from quant_research.core.evaluation import metrics,paired_metrics
from study import OUT

def main(item):
    r=read_json(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')
    cache=RunStore(OUT/'campaign/_accounts');proof=read_json(OUT/'target-preflight-v1.json')[item]
    records={};windows={};series={}
    for role,ref in {**r['accounts'],**r['base_accounts']}.items():
        t,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
        d=t['daily_equity'].set_index('trade_date').sort_index();delay=ref['identity']['delay']
        if role.startswith('base:'):
            start='2022-07-06' if item in ('FIRE69-03','FIRE69-04') else '2022-01-04'
            first=d.index[d.index>pd.Timestamp(start)][delay-1]
        else:
            key=next(x for x in ('candidate','control','parent','extra','reverse') if role==x or role.startswith(x+'_'))
            check=proof['implementation'][key]
            assert ref['identity']['implementation_check']==check
            assert frame_identity(t['frozen_targets'])==check['targets_sha256']==ref['identity']['targets']
            assert frame_identity(t['formation_receipt'])==check['receipt_sha256']==ref['identity']['formation_receipt']
            audit=inspect_participation(t,check,delay);assert audit['status']=='passed'
            records[role]={'account_id':ref['account_id'],'delay':delay,'frozen_check':check,'receipt':audit}
            first=pd.Timestamp(audit['first_execution'])
        new=d.loc[d.index>=first];warm=d.loc[d.index<first];series[role]=new.daily_return
        po=t['positions'];active=po[pd.to_datetime(po.trade_date).ge(first)]
        contribution=active.groupby('ts_code').pnl_contribution_cny.sum().sort_values()
        before=float(warm.total_wealth_cny.iloc[-1]) if len(warm) else 1e6
        assert abs(float(contribution.sum())-(float(d.total_wealth_cny.iloc[-1])-before))<.1
        windows[role]={'account_id':ref['account_id'],'delay':delay,'first_execution':str(first.date()),'new_rule_sessions':len(new),'warmup_sessions':len(warm),
            'new_rule_metrics':metrics(new.daily_return),'warmup_metrics':metrics(warm.daily_return) if len(warm)>1 else None,
            'new_rule_net_pnl_cny':float(contribution.sum()),'new_rule_contribution_top5':contribution.tail(5).sort_values(ascending=False).to_dict(),
            'mean_cash_fraction':float((new.cash_cny/new.nav_cny).mean()),'minimum_cash_cny':float(new.cash_cny.min()),
            'new_rule_fee_tax_cny':float(new.cost_cny.sum()),'new_rule_filled_orders':int((t['orders'].trade_date.ge(first)&t['orders'].fill_quantity.ne(0)).sum())}
    assert len(records)==21
    pairs={}
    for suffix in ('','_cost','_delay','_withdrawal','_withdrawal_cost'):
        pairs[suffix or 'normal']={ctrl:paired_metrics(series['candidate'+suffix],series[ctrl+suffix]) for ctrl in ('control','parent','extra','base:candidate')}
    folder=OUT/'analysis'/item
    write_json(folder/'participation-audit.json',{'item_id':item,'source_preflight_ref':reference(OUT/'target-preflight-v1.json'),'non_base_roles':21,'all_passed':True,'records':records})
    write_json(folder/'active-window.json',{'item_id':item,'roles':windows,'comparisons':pairs,'method':'Actual same-cohort accounts; each role own delay-aligned execution date and denominator. Warmup slicing is descriptive, no fresh account or independent OOS.'})
    print(item,'21 frozen nonBase participation checks passed; active/warmup own-delay slices reconciled',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)
