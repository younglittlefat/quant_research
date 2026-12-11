"""Reconcile frozen implementation with native books; no new accounts."""
import argparse
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.session import reference
from quant_research.continuity.implementation import inspect_participation
from quant_research.runner import frame_identity
from quant_research.core.evaluation import metrics,paired_metrics
from study import OUT,normal_roles,jobs,policy
KEY_BY_ITEM={f'FIRE75-{i:02}':k for i,k in enumerate(policy.KEYS,1)}

def main(item):
    from paths import result_path,account_cache
    r=read_json(result_path(item))
    cache=account_cache(item);proof_path=OUT/'target-preflight.json';proof=read_json(proof_path)[item]
    records={};windows={};series={};execution={}
    for role,ref in {**r['accounts'],**r['base_accounts']}.items():
        t,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
        d=t['daily_equity'].set_index('trade_date').sort_index();delay=ref['identity']['delay']
        if role.startswith('base:'):
            start=proof['implementation']['candidate']['declaration']['signal_start']
            first=d.index[d.index>pd.Timestamp(start)][delay-1]
        else:
            key=next(x for x in ('candidate','control','parent','extra','risk','reverse') if role==x or role.startswith(x+'_'))
            check=proof['implementation'][key]
            if 'implementation_check' in ref['identity']:assert ref['identity']['implementation_check']==check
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
        orders=t['orders'];fills=orders[orders.fill_quantity.ne(0)]
        holdings=po[po.position_after.gt(0)]
        slots=holdings.groupby('trade_date').ts_code.nunique()
        per_signal=[]
        for day,targets in t['frozen_targets'].groupby('formation_date'):
            future=d.index[d.index>pd.Timestamp(day)]
            if len(future)<delay:continue
            effective=future[delay-1]
            held=set(holdings.loc[holdings.trade_date.eq(effective),'ts_code'])
            intended=set(targets.loc[targets.target_weight.gt(0),'ts_code'])
            od=orders[pd.to_datetime(orders.formation).eq(pd.Timestamp(day))]
            per_signal.append({'formation':str(pd.Timestamp(day).date()),'execution':str(effective.date()),'intended_positive':len(intended),'intended_not_held_first_execution':sorted(intended-held),'non_target_held_first_execution':sorted(held-intended),'filled_orders':int(od.fill_quantity.ne(0).sum()),'filled_buys':int(od.fill_quantity.gt(0).sum()),'filled_sells':int(od.fill_quantity.lt(0).sum())})
        execution[role]={'account_id':ref['account_id'],'status_counts':orders.status.value_counts().to_dict(),'reason_counts':orders.reason.value_counts().to_dict(),'max_actual_positive_slots':int(slots.max()) if len(slots) else 0,'two_bond_signed_orders':{c:{'buys':int(((fills.ts_code==c)&fills.fill_quantity.gt(0)).sum()),'sells':int(((fills.ts_code==c)&fills.fill_quantity.lt(0)).sum())} for c in ('511010.SH','511260.SH')},'signals':per_signal}
    assert len(records)==len(jobs(KEY_BY_ITEM[item]))
    pairs={}
    for suffix in ('','_cost','_delay','_withdrawal','_withdrawal_cost'):
        pairs[suffix or 'normal']={ctrl:paired_metrics(series['candidate'+suffix],series[ctrl+suffix]) for ctrl in policy.CONTROLS[KEY_BY_ITEM[item]]+['base:candidate']}
    folder=OUT/'analysis'/item
    write_json(folder/'participation-audit.json',{'item_id':item,'source_preflight_ref':reference(proof_path),'non_base_roles':len(records),'all_passed':True,'records':records})
    write_json(folder/'active-window.json',{'item_id':item,'roles':windows,'comparisons':pairs,'method':'Actual same-cohort accounts; each role own delay-aligned execution date and denominator. Warmup slicing is descriptive, no fresh account or independent OOS.'})
    write_json(folder/'target-execution-audit.json',{'item_id':item,'roles':execution,'formation_states':proof['formation_states'],'classification_mapping':'Researcher supplemental:511010/511260 government,518880 gold,other admitted codes stocks; original native account_summary class unknown. Independent reserve balance not persisted.','method':'Actual signed orders and first delay-aligned holdings against frozen target rows; target cardinality does not guarantee exact whole-window fills.'})
    print(item,str(len(records))+' frozen nonBase participation checks passed; active/warmup own-delay slices reconciled',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)
