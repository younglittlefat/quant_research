"""FIRE73 native campaign driver. Public ledger, engine and contract unchanged."""
from pathlib import Path
import argparse
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json
from quant_research.continuity.session import reference,session_scope,load_session
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.runner import run_campaign
import policy_v5 as policy
ROOT=policy.ROOT;RUN=policy.RUN;OUT=policy.OUT;REPORT=policy.REPORT
PLAN=REPORT/'plan.md';POLICY=Path(policy.__file__);SNAPSHOTS=policy.SNAPSHOTS
TITLES=dict(zip(policy.KEYS,['报告融资余额状态的跨会话价格响应','日内与次日隔夜的价格抵消','共同股票池弱日的次会话相对响应','年度现金采购与应计成本的范围差','融资余额下降的连续时长']))
CLASS={k:('variant' if i in (0,1,4) else 'new') for i,k in enumerate(policy.KEYS)}
FORMULAS=dict(zip(policy.KEYS,[
    'residual conditional nextreturn difference by leftbalance sign; control residual unconditional nextmean; parent residual sameleft negativebalance mean; extra RAW -Var nextreturn; risk residual NEGATIVE nonnegativebalance nextmean; both conditions >=15 exactadjacentpairs',
    'RAW -Cov(leftintra,nextgap); control RAW same-day -Cov(gap,intra); parent residual same-day -Cov; extra RAW -Var(leftintra+nextgap); risk RAW -Var(nextfullreturn); matched pairs and bridge components diagnostic, no full-day serial exclusion claim',
    'RAW nextmean difference by leave-self commonpool daily median sign; control unconditional nextmean; parent sameleft conditional difference; extra -Var(nextreturn); risk ownleftsign nextmean difference; own andpeerconditions >=15 before ranking, fixed sourcepool then peer secondmask mustretainall',
    'RAW (oper_cost-c_paid_goods_s)/exactpreviousyearassets; control -goods cash/assets; parent POSITIVE oper_cost/assets; extra supplierpayable/assets; risk CFO/assets; allcurrentyear inputs exactfiscal/maxann-fann-nextsession available, currentvendor notfirstPIT; VAT,inventory/labor/timing notbridged; notpayable release',
    'RAW negative longest continuous balance decline run; invalid/zero/positive break; control sumvalid log(1+b), parent negative declinefrequency, extra -Var(fullr), risk negative meanabs b; >=15negative valid days; discrete ties codeascending; not dailyveto or cumulative trend']))
JOBS=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False)]
for role in ('candidate','control','parent','extra','risk'):
    if role in ('parent','extra','risk'):JOBS.append((role,role,1.,1,False))
    JOBS.extend([(role+'_cost',role,2.,1,False),(role+'_delay',role,1.,2,False),(role+'_withdrawal',role,1.,1,True),(role+'_withdrawal_cost',role,2.,1,True)])
assert len(JOBS)==26
ledger=policy.ledger

def designs():
    return [Experiment(item_id=f'FIRE73-{i:02}',lane='bank_fire_cashflow',round_number=73,mechanism=TITLES[k],hypothesis=TITLES[k]+'能否比同池四必要控制和真实每日Base改善净财富、风险与实际提款？',falsifier='直接控制解释全部优势，或财富、风险、提款不胜真实Base，则本精确冻结方案不升级；只描述供应商系列与已暴露窗。',formula=FORMULAS[k]+'; 30%equity10*.03 andgovernment49/21;120actualsessions cutoffprevioussession 90valid60pairs; first2shared paidyield warmup except annual04; residual onlyexplicitroles; codeascendingties; reverse mainascending',formula_key='bank_fire_cashflow:fire73:'+k+':v1',sources=('native actual CNY quote amount/open/close/previousclose','reported stockmargin balance rzye CNY','currentvendor exactyear income/cashflow/balance and previous assets','native completed paidcash events and two legalgovernment ETFs','true deployed daily FIRE Base'),timing='alltargets formationclose; daily featureprevioussession; eachannual maxann/fann and nextnative session available; T+1/T+2 actualopens; firstvintage PIT absent',universe='nativelegal liquidmainboard historicalcash positive;100shareclose<=27000; commonpool>=40 and industry2 capacity>=10; 511010/511260 only',comparison='969sessions2022-01-04..2025-12-31 CNY1m emptystart; candidate/control/parent/extra/risk 5cases reverse1 trueBase5; originalcost/ADV/14positivequantityslots/reserve; firstyearwithdraw40000thenannualgrowth2%',historical_delta=CLASS[k]+';2substantive historyvariants72-03/04 transferacrosssessions,2independent peerlag/costcashscope,1flexcreditrunfamily; sourcezero paymentdelay withdrawn withzeroaccounts; originalhistorynotcompleteacademicnovelty; exposeddevelopment',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,k in enumerate(policy.KEYS,1)]

def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,amount,same,margin=policy.load(a);cache={};tc={};states={}
    def targets(key,direction):
        token=(key,direction)
        if token not in tc:
            t,d,s=policy.targets(a,key,direction,f,ev,amount,same,margin,cache);tc[token]=(t,d);states[f'{key}:{direction}']=s
        return tc[token]
    a.targets=targets;a.keys=list(policy.KEYS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'parent':2,'extra':3,'risk':4,'reverse':-1};a.state_receipts=states;a.source_pools=cache
    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),'source_rules_ref':reference(POLICY.with_name('sources_v3.py')),'common_ref':reference(POLICY.with_name('common.py')),'plan_ref':reference(PLAN),'source_frame_ref':reference(OUT/'source-frame-v1.parquet'),'source_actions_ref':reference(OUT/'source-actions-v1.parquet'),'source_check_ref':reference(OUT/'source-final-audit.json'),'financial_proof_ref':reference(OUT/'financial-common-proof.json'),'raw_source_diagnostics_ref':reference(OUT/'source-signal-diagnostics.parquet'),'margin_origin_ref':reference(OUT/'history/prior-credit/margin-origin-audit.json'),'models':{k:(TITLES[k],CLASS[k]) for k in policy.KEYS},'scope':'FIRE73 CNY1m exposeddevelopment30%equityformation60'}
    return a

def freeze():
    l=ledger();l._preflight(l.status()['state']);s,_,_=load_session(l)
    assert s['run_id']==RUN and s['round_number']==73 and s['round_scope'] and s['reference_inheritance']['status']=='inherited'
    assert read_json(REPORT/'freeze-approval.json')['approved_before_targets_and_returns']
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],'research_policy':adapter().research_policy,'parent_feedback_ref':reference(REPORT/'parent-feedback.md'),'approval_ref':reference(REPORT/'freeze-approval.json'),'history_refs':[reference(OUT/x) for x in ('history-originals.json','history-extra-originals.json','history-final-originals.json')],'source_final_receipt_ref':reference(REPORT/'receipts/source-final.json'),'returns_observed':False,'targets_generated':False})
    print('FIRE73 five formulas/source/controls frozen before targets',flush=True)

def prepare():
    assert (OUT/'designs.json').exists();a=adapter();l=ledger();mandate=l.mandate(l.status()['state']);proof={}
    for e,k in zip(a.specs,a.keys):
        pairs={r:a.targets(k,d) for r,d in a.target_directions.items()}
        checks={r:a.preflight(*v) for r,v in pairs.items()};impl={r:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for r,v in pairs.items()}
        wide={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for r,(t,_) in pairs.items()}
        slots={r:w.gt(0).sum(axis=1).astype(int).to_dict() for r,w in wide.items()};assert all(n==12 and n<=14 for z in slots.values() for n in z.values())
        if k!=policy.KEYS[3]:
            for r in a.target_directions:
                for ix in (0,1):assert a.state_receipts[f'{k}:{a.target_directions[r]}'][ix]['selected']==a.state_receipts[f'{k}:1'][ix]['selected']
        diff={r:int(wide['candidate'].sub(wide[r],fill_value=0).abs().sum(axis=1).gt(1e-8).sum()) for r in ('control','parent','extra','risk','reverse')}
        assert diff['control']>=12
        ties=[]
        if k==policy.KEYS[4]:
            for role in ('candidate','reverse'):
                for st in a.state_receipts[f'{k}:{a.target_directions[role]}']:
                    if st['warmup']:continue
                    p,_=a.source_pools[k,pd.Timestamp(st['formation'])];selected=p.set_index('ts_code').loc[st['selected']]
                    boundary=float(selected.candidate_raw.max() if role=='reverse' else selected.candidate_raw.min())
                    tied=p.loc[p.candidate_raw.eq(boundary),'ts_code'];chosen=selected.index[selected.candidate_raw.eq(boundary)]
                    ties.append({'formation':st['formation'],'role':role,'boundary_score':boundary,'full_pool_names_at_score':len(tied),'selected_at_score':list(chosen),'unselected_names_at_score':len(set(tied)-set(chosen)),'limit':'industry cap also affects choice; code ascending breaks equal main scores, no continuity-only attribution'})
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,'positive_target_slot_counts':slots,'native_slot_limit':14,'formation_states':{r:a.state_receipts[f'{k}:{d}'] for r,d in a.target_directions.items()},'run_boundary_ties':ties,'returns_observed':False};print(e.item_id,diff,flush=True)
    RunStore(OUT).freeze('target-preflight.json',proof)
    cards={e.item_id:{'classification':CLASS[k],'parent_mechanism':TITLES[k],'history_refs':[reference(PLAN),reference(REPORT/'parent-feedback.md')],'source_status':'available','coverage':'969sessions17formations sourcewindowsandcommonpoolsvalidated; sharedfirst2warmup except04','publication_frequency':'annual/daily sources are not targetformation events','effective_events':proof[e.item_id]['target_interventions']['control'],'effective_event_unit':'formation target difference,notfills/releases/power','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'source/frozenformula/fourstrongcontrols pretargets; exposeddevelopment','next_step':'native fullcohort and immediatefirst economicreview'} for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility.json',cards);print('FIRE73 all6 targetroles implementation andtargets frozen',flush=True)

def execute(limit):
    assert (OUT/'target-preflight.json').exists();l=ledger()
    with session_scope(l):r=run_campaign(adapter(),OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE73 completed comparisons',len(r),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('freeze','prepare','execute'));p.add_argument('--limit',type=int);x=p.parse_args();execute(x.limit) if x.action=='execute' else globals()[x.action]()
