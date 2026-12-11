"""FIRE69 standard native campaign; source-bound contracts and preflight."""
from pathlib import Path
import argparse,hashlib
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference,session_scope,load_session
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.runner import run_campaign
import policy_v3 as policy
ROOT=policy.ROOT;RUN=policy.RUN;OUT=policy.OUT;REPORT=ROOT/'reports'/RUN
PLAN=REPORT/'plan-v3-slot-fix.md';POLICY=Path(policy.__file__)
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
TITLES={'filing_refresh':'两年弱FCF的财务信息事件刷新','capital_cash_sleeves':'保留资本与历史90日实付现金独立双袖','negative_amount_impact':'负收益日实际成交金额冲击代理','signed_amount':'有符号实际成交金额参与','payroll_increment':'客户实收变化的职工现金成本负担'}
CLASS={'filing_refresh':'variant','capital_cash_sleeves':'variant','negative_amount_impact':'new','signed_amount':'new','payroll_increment':'variant'}
HYPOTHESES={'filing_refresh':'年度弱FCF信息未变时合法续持、信息改变才释放席位，能否比每期重排和纯合法续持更好保存净财富与真实现金？','capital_cash_sleeves':'同共同池把留存资本质量与历史未来90自然日实付现金分开配置，能否胜两纯成分及宽池FIRE68直接父的提款财富风险？','negative_amount_impact':'负收益日逐日损失/实际成交额均值能否胜同日纯损失、全日同公式与纯成交額控制的风险与财富？','signed_amount':'收盘涨跌符号加权实际成交额比能否胜同有效日纯价、纯金额及无金额涨跌日数差，并改善总体财富？','payroll_increment':'实收变化扣职工现金付款变化能否胜两分量及ΔCFO同池残差控制，改善净财富与真实提款？'}
FORMULAS={'filing_refresh':'min(two annual (CFO-capex payment)/assets) residual; candidate retains unchanged fiscal/amount tuple, releases only economic update or legal invalidity; control legal-only retention, parent every-formation exact FIRE68 residual, extra raw floor; all rebalance equal weights every60','capital_cash_sleeves':'two independent 25% sleeves each6 industry-cap2; weak FCF residual and original3 complete positive pay calendar-years next90-natural-day cash-season ranking; overlaps combine <=8.333333% per issuer and <=16.666667% per industry; common lot<=23000; controls common pure6 floor, original broad10 floor, common pure6 cash','negative_amount_impact':'-mean(|log return|/(source amount*1000 CNY)); controls all-valid mean same ratio, negative mean absolute return, valid mean actual amount; same120 sessions/valid90/negative20/positive20; first2 formations shared paid-yield warmup; all residual on same pool','signed_amount':'sum(sign(log return)*actual CNY amount)/sum(amount), zero returns keep denominator; controls sum(valid log return), mean amount, (upcount-downcount)/validcount; same120 sessions and common source masks as03; first2 common warmups; residual on same pool','payroll_increment':'(delta customer cash receipts-delta employee cash payment)/prior assets; controls delta receipts/prior assets, negative delta employee payment/prior assets, delta CFO/prior assets; negative changes allowed; same exact annual adjacent reports and residual pool'}
JOBS=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False)]
for role in ('candidate','control','parent','extra'):
    if role in ('parent','extra'):JOBS.append((role,role,1.,1,False))
    JOBS.extend([(role+'_cost',role,2.,1,False),(role+'_delay',role,1.,2,False),(role+'_withdrawal',role,1.,1,True),(role+'_withdrawal_cost',role,2.,1,True)])
assert len(JOBS)==21
def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
def designs():
    return [Experiment(item_id=f'FIRE69-{i:02}',lane='bank_fire_cashflow',round_number=69,mechanism=TITLES[k],hypothesis=HYPOTHESES[k],falsifier='必要强控未见相称净财富/风险/实际净付款增量或来源执行不合法则削弱当前实现；真实Base及原科学门仍强制。',formula=FORMULAS[k]+'; exact policy_v3.py and plan-v3-slot-fix.md',formula_key='bank_fire_cashflow:fire69:'+k+(':v2_slot6' if k=='capital_cash_sleeves' else ':v1'),sources=('SHA annual reports/native historical paid cash actions','stocks original normalized daily amount/quotes','native stock/two-government-bond book','true deployed daily FIRE Base'),timing='formation close visible; T+1 or T+2 actual open; annual reports visible<=formation and prior strictly before, exact fiscal adjacency; current vendor revision is not certified first PIT; raw quote actions excluded from new volume features',universe='admitted mainboard positive-paid stocks and511010/511260; exact common pools and100-share lot gates in frozen plan',comparison='2022-01-04 to2025-12-31,969 sessions,CNY1m empty start; candidate/three strong controls/reverse/real daily Base; normal,doublecost,T+2,withdrawal,doublecostwithdrawal',historical_delta=CLASS[k]+'; two historical economic improvements,two independent mechanism explorations,one flexible payroll variant; exact parent originals, failure boundaries and economic changes in plan-v2; exposed descriptive cohort',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,k in list(enumerate(policy.KEYS,1))[1:]]
def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,events=policy.sources(a);amount,same=policy.amount_source(a)
    pool_cache={};target_cache={};states={}
    def targets(key,direction):
        token=(key,direction)
        if token not in target_cache:
            t,d,s=policy.targets(a,key,direction,f,events,amount,same,pool_cache)
            target_cache[token]=(t,d);states[f'{key}:{direction}']=s
        return target_cache[token]
    a.targets=targets;a.keys=list(policy.KEYS[1:]);a.specs=designs();a.account_jobs=JOBS;a.target_directions={'candidate':1,'control':0,'parent':2,'extra':3,'reverse':-1}
    a.source_frame=f;a.state_receipts=states
    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),'plan_ref':reference(PLAN),'source_frame_ref':reference(OUT/'source-frame-v1.parquet'),'source_actions_ref':reference(OUT/'source-actions-v1.parquet'),'source_check_ref':reference(OUT/'policy-source-check-v3-slot-fix.json'),'models':{k:(TITLES[k],CLASS[k]) for k in policy.KEYS},'scope':'FIRE69 CNY1m formation60 exposed descriptive cohort'}
    return a
def freeze():
    p=read_json(OUT/'policy-source-check-v3-slot-fix.json');c=read_json(OUT/'policy-consistency-v3.json')
    assert p['formations']==17 and not p['targets_generated'] and not p['rankings_generated'] and p['positive_amount_native_conflict_cells']==0
    assert p['policy_sha256']==file_hash(POLICY) and c['final_policy_sha256']==file_hash(Path(policy.__file__).with_name('policy.py')) and c['identical_source_pools'] and c['raw_tolerance_passed']
    l=ledger();l._preflight(l.status()['state']);s,_,_=load_session(l);assert s['run_id']==RUN and s['round_number']==69 and s['round_scope'] and s['reference_inheritance']['status']=='inherited'
    RunStore(OUT).freeze('designs-v2.json',{'experiments':[e.to_dict() for e in designs()],'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),'plan_ref':reference(PLAN),'source_audit_refs':[reference(OUT/x) for x in ('source-audit-v2.json','source-supplement-v1.json','amount-audit-v1.json','policy-source-check-v3-slot-fix.json','policy-consistency-v3.json')],'new_comparison_returns_observed':False,'new_version_targets_generated':False,'original_01_returns_observed':True,'old_02_targets_generated':True})
    print('FIRE69 formulas, controls, sources and code frozen before targets',flush=True)
def prepare():
    assert (OUT/'designs-v2.json').exists();a=adapter();l=ledger();mandate=l.mandate(l.status()['state']);proof={}
    for e,key in zip(a.specs,a.keys):
        pairs={role:a.targets(key,d) for role,d in a.target_directions.items()};checks={role:a.preflight(*v) for role,v in pairs.items()};impl={role:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for role,v in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for role,(t,_) in pairs.items()}
        slot_counts={role:w.gt(0).sum(axis=1).astype(int).to_dict() for role,w in wide.items()}
        assert all(n<=14 for counts in slot_counts.values() for n in counts.values()),'native positive target slots exceed14'
        diff={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum()) for role in ('control','parent','extra','reverse')}
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,'positive_target_slot_counts':slot_counts,'native_slot_limit':14,'formation_states':{role:a.state_receipts[f'{key}:{d}'] for role,d in a.target_directions.items()},'returns_observed':False,'observation_scope':'This comparison02-05;01 returns already observed,original02-05 targets observed.'};print(e.item_id,diff,flush=True)
    RunStore(OUT).freeze('target-preflight-v2.json',proof)
    cards={e.item_id:{'classification':CLASS[k],'parent_mechanism':TITLES[k],'history_refs':[reference(PLAN)],'source_status':'available','coverage':'969 sessions/17formations; direction-specific original source-common pools and warmups audited','publication_frequency':'annual report or actual daily price/amount and settled payment','effective_events':proof[e.item_id]['target_interventions']['control'],'effective_event_unit':'formation target difference vs necessarycontrol; not source publication/fill/activity/power','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'sources/formulas/controls frozen before targets and returns; exposed descriptive cohort','next_step':'complete native same-cohort accounts and immediate economic review'} for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility-v2.json',cards);print('five-role source/target/implementation preflight passed before returns',flush=True)
def execute(limit):
    assert (OUT/'target-preflight-v2.json').exists();l=ledger();a=adapter()
    with session_scope(l):r=run_campaign(a,OUT/'campaign-v2',feasibility=read_json(OUT/'feasibility-v2.json'),limit=limit)
    print('FIRE69 complete comparisons',len(r),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('freeze','prepare','execute'));p.add_argument('--limit',type=int);args=p.parse_args();execute(args.limit) if args.action=='execute' else globals()[args.action]()
