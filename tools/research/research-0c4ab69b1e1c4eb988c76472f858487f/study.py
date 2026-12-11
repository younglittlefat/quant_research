"""FIRE70 native frozen campaign; no private account engine."""
from pathlib import Path
import argparse
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference,session_scope,load_session
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.runner import run_campaign
import policy
ROOT=policy.ROOT;RUN=policy.RUN;OUT=policy.OUT;REPORT=ROOT/'reports'/RUN
PLAN=REPORT/'plan-v2.md';POLICY=Path(policy.__file__)
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
TITLES=dict(zip(policy.KEYS,['弱FCF同名单的共同下行二阶矩分担','最近四连续季度内部现金缺口','实际成交金额相对离散度','真实相邻会话收益的冲击传递','价格幅度与实际成交金额的同期关联']))
CLASS={k:('variant' if i==0 else 'new') for i,k in enumerate(policy.KEYS)}
FORMULAS={
policy.KEYS[0]:'same ten floorFCF names from lot<=23000/native120-valid90 common pool; normalized bounded[.05,.15] long-only min(mean(min(r,0).T min(r,0))); threecontrols diagonal same loss moment,equalweights,full centeredcov same>=60 shared dates; ridge1e-10,SLSQP frozen nofallback; 50% stocks35/15government',
policy.KEYS[1]:'report_type1 current-vintage final visible records; Q1 itself,Q2/3/4 sameyear cumulative differencing; four consecutive latest quarters own input next-session availability<=formation; last fiscal end age<=200; capexdiff>=0,CFO/FCF maynegative; sum(min(quarterFCF,0))/known currentannual assets; controls total4qFCF,minquarter,annual2yrweakFCF samepool',
policy.KEYS[2]:'-populationVar(actualCNYamount)/mean(amount)^2; equals negative(nHHI-1)=negativeCV²; controls meanamount,negative rawvar,negative max/mean; same120 sessions90valid/60adjacent; first2 common paid-yield warmup',
policy.KEYS[3]:'negative mean of separately centered true adjacent lag/current logreturn products; samepair controls negative halfsum marginalvariance,sum rightreturn,negative rightdownfraction; native120 sessions90valid60pairs independently fromamount; firstdate sourceavailable',
policy.KEYS[4]:'positive PearsonCorr(log(actualCNYamount),abs(logreturn)); zero varianceexcluded; samevalid controls meanamount,negative meanabsreturn,negative mean(absreturn/amount); same12090valid60pairs; first2 common paid-yield warmup'}
JOBS=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False)]
for role in ('candidate','control','parent','extra'):
    if role in ('parent','extra'):JOBS.append((role,role,1.,1,False))
    JOBS.extend([(role+'_cost',role,2.,1,False),(role+'_delay',role,1.,2,False),(role+'_withdrawal',role,1.,1,True),(role+'_withdrawal_cost',role,2.,1,True)])
assert len(JOBS)==21
def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
def designs():
    return [Experiment(item_id=f'FIRE70-{i:02}',lane='bank_fire_cashflow',round_number=70,mechanism=TITLES[k],hypothesis=TITLES[k]+'是否比必要强控与真实每日Base更好保留实际净财富、风险和提款后财富/现金？机制假设、混淆及最小证伪见收益前plan-v2。',falsifier='若必要强控揭示仅仓位/低风险/金额尺度/少数赢家，或净财富风险及真实净实付不足，则削弱该精确实现；Base与原科学门强制，不因弱单分量领先晋级。',formula=FORMULAS[k],formula_key='bank_fire_cashflow:fire70:'+k+':v1',sources=('native current-vintage annual and quarterly cashflow/balance reports','actual native rawclose and normalized tradedCNYamount','native settled payment events and two government ETF carriers','true daily deployed FIRE Base'),timing='Tclose visible; T+1/T+2 nativeopen; requiredreport maxann/fann nextsession cutoff; allsamefiscal cumulative quarter differences owninputavailable; currentvendor notcertified firstPIT',universe='admitted liquid mainboard positiveactualpaid pool and511010/511260; specific commonpools and100share lotgates inplan-v2',comparison='2022-01-04..2025-12-31,969sessions,CNY1m empty start; normal,doublecost,T+2,withdrawal,doublecostwithdrawal; candidate3strongcontrolsreverse5trueBase',historical_delta=CLASS[k]+'; FIRE68 residualFCF/FIRE50 closedcovariance and FIRE69 amount original boundaries read;1historical improvement3independent1flexible sourcevalidated mechanisms; quarterly internalcash notpast dividendseason; source/history scopes limited, exposed descriptive sample',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,k in enumerate(policy.KEYS,1)]
def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,amount,same=policy.load(a);q=pd.read_parquet(OUT/'quarter-source.parquet')
    pool_cache={};target_cache={};states={}
    def targets(key,direction):
        token=(key,direction)
        if token not in target_cache:
            t,d,s=policy.targets(a,key,direction,f,ev,amount,same,q,pool_cache);target_cache[token]=(t,d);states[f'{key}:{direction}']=s
        return target_cache[token]
    a.targets=targets;a.keys=list(policy.KEYS);a.specs=designs();a.account_jobs=JOBS;a.target_directions={'candidate':1,'control':0,'parent':2,'extra':3,'reverse':-1};a.state_receipts=states
    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),'source_rules_ref':reference(POLICY.with_name('source_rules.py')),'plan_ref':reference(PLAN),'source_frame_ref':reference(OUT/'source-frame-v1.parquet'),'source_actions_ref':reference(OUT/'source-actions-v1.parquet'),'quarter_source_ref':reference(OUT/'quarter-source.parquet'),'source_check_ref':reference(OUT/'source-audit-v3.json'),'models':{k:(TITLES[k],CLASS[k]) for k in policy.KEYS},'scope':'FIRE70 nativeCNY1m formation60 exposed development'}
    return a
def freeze():
    l=ledger();l._preflight(l.status()['state']);s,_,_=load_session(l);assert s['run_id']==RUN and s['round_number']==70 and s['reference_inheritance']['status']=='inherited'
    audit=read_json(OUT/'source-audit-v3.json');assert not audit['targets_generated'] and not audit['rankings_generated'] and len(audit['rows'])==17
    assert (REPORT/'parent-feedback.md').exists() and read_json(OUT/'source-supplement.json')['different_numeric_values_samekey_groups']==0
    RunStore(OUT).freeze('designs.json',{'experiments':[x.to_dict() for x in designs()],'research_policy':adapter().research_policy,'parent_feedback_ref':reference(REPORT/'parent-feedback.md'),'source_supplement_ref':reference(OUT/'source-supplement.json'),'historical_originals_ref':reference(OUT/'history-originals.json'),'quarter_history_ref':reference(OUT/'quarter-history-originals.json'),'original_annual_filter_ref':reference(ROOT/'tools/research/research-6a8af21c271b45098b41b302273f4b2f/source_audit.py'),'original_fcf_parent_ref':reference(ROOT/'tools/research/research-c5ede6d6e26342ce89d883fe4368189f/policy.py'),'returns_observed':False,'targets_generated':False})
    print('FIRE70 five formulas/controls/source/code frozen before targets',flush=True)
def prepare():
    assert (OUT/'designs.json').exists();a=adapter();l=ledger();mandate=l.mandate(l.status()['state']);proof={}
    for e,k in zip(a.specs,a.keys):
        pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
        checks={r:a.preflight(*v) for r,v in pairs.items()};impl={r:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for r,v in pairs.items()}
        wide={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for r,(t,_) in pairs.items()}
        slots={r:w.gt(0).sum(axis=1).astype(int).to_dict() for r,w in wide.items()};assert all(n<=14 for x in slots.values() for n in x.values())
        if k==policy.KEYS[0]:
            for r in a.target_directions:
                states=a.state_receipts[f'{k}:{a.target_directions[r]}']
                for ix,st in enumerate(states):
                    assert st['selected']==a.state_receipts[f'{k}:1'][ix]['selected'] and st['common_sessions']>=60
                    weights=list(st['weights'].values());assert abs(sum(weights)-.5)<1e-7 and min(weights)>=.025-1e-7 and max(weights)<=.075+1e-7
        diff={r:int(wide['candidate'].sub(wide[r],fill_value=0).abs().sum(axis=1).gt(1e-8).sum()) for r in ('control','parent','extra','reverse')}
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,'positive_target_slot_counts':slots,'native_slot_limit':14,'formation_states':{r:a.state_receipts[f'{k}:{d}'] for r,d in a.target_directions.items()},'returns_observed':False}
        print(e.item_id,diff,flush=True)
    RunStore(OUT).freeze('target-preflight.json',proof)
    cards={e.item_id:{'classification':CLASS[k],'parent_mechanism':TITLES[k],'history_refs':[reference(PLAN),reference(REPORT/'parent-feedback.md')],'source_status':'available','coverage':'969sessions/17formations; specific commonpools,PITavailable windows/quarter cumulative inputsgates validated','publication_frequency':'quarter/annual report or actual daily price/amount; settled historical payments','effective_events':proof[e.item_id]['target_interventions']['control'],'effective_event_unit':'formation target difference vs necessary control; notsource releases,fills,activity,power','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'actualsource and frozenformula/controls checked beforetargets/returns; exposeddevelopment','next_step':'native full samecohort accounts and immediatefirst economic review'} for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility.json',cards);print('FIRE70 all five target/source/implementation preflight frozen',flush=True)
def execute(limit):
    assert (OUT/'target-preflight.json').exists();l=ledger()
    with session_scope(l):r=run_campaign(adapter(),OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE70 complete comparisons',len(r),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('freeze','prepare','execute'));p.add_argument('--limit',type=int);args=p.parse_args();execute(args.limit) if args.action=='execute' else globals()[args.action]()
