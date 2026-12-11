"""FIRE72 native driver, public ledger and account engine unchanged."""
from pathlib import Path
import argparse
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference,session_scope,load_session
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.runner import run_campaign
import policy_v3 as policy
ROOT=policy.ROOT;RUN=policy.RUN;OUT=policy.OUT;REPORT=ROOT/'reports'/RUN;PLAN=REPORT/'plan.md';POLICY=Path(policy.__file__)
SNAPSHOTS=policy.SNAPSHOTS
TITLES=dict(zip(policy.KEYS,['下跌以后实际交易金额的滞后响应','剔除资产处置入口的年度现金积累','报告融资余额下降期的价格条件韧性','隔夜与日内价格变动的负协方差','报告信用新借与偿还比例的同期关联']))
CLASS={k:('variant' if i<2 else 'new') for i,k in enumerate(policy.KEYS)}
FORMULAS=dict(zip(policy.KEYS,[
'positive Pearson(loss_left,logCNYamount_right); samepositive同期control; negative Pearson(logamount_left,lossright) parent; meanamountleft extra; exactsameadjacentpairs bothloss/logstd checked;120sessions90valid60pairs first2commonwarmup',
'(annualnetcashincrease-netdisposal_longasset-netdisposal_business)/exact previousyear assets; control cashincrease/assets,parent (CFO+min(invest_CF,0))/assets,extra -bothdisposals/assets; original40pages exactfiscal/values/availability verified; bothdisposals>=0 explicitnonmissing; expiry550',
'mean logfullreturn when rawrzye/priorrzye-1<0; control allvalidmeanr,parent negativemeandecrease,extra negativeVar r;120historycutoffpreviousnative session; finalmarginmask90valid60pairs>=15declines; first2warmup; notforcedliquidation',
'negativepopulationCov(logopen/prevclose,logclose/open),control -Var g,parent -Var(g+h),extra -Var h,identicalfulldaymask andreturnidentitytolerance checked;120sessions90valid60pairs >=15negativeg conservativeeligibility; first2warmup; relatedF67notdirectparent',
'negativePearson(rawrzmre/priorrzye,rawrzche/priorrzye); control negativePearson(rawCNYrzmre,rawCNYrzche); parent negativemeanmin(rateborrow,raterepay); extra negativemeanabs(rzye/priorrzye-1); allfourrole samefinaldailyvalidmask,bothraw/rate std>0,120sessions90valid60pairs; previoussessioncutoff; first2warmup; onlyvendorreportedseriesnotactualrollover']))
JOBS=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False)]
for role in ('candidate','control','parent','extra'):
    if role in ('parent','extra'):JOBS.append((role,role,1.,1,False))
    JOBS.extend([(role+'_cost',role,2.,1,False),(role+'_delay',role,1.,2,False),(role+'_withdrawal',role,1.,1,True),(role+'_withdrawal_cost',role,2.,1,True)])
assert len(JOBS)==21
def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
def designs():
    return [Experiment(item_id=f'FIRE72-{i:02}',lane='bank_fire_cashflow',round_number=72,mechanism=TITLES[k],hypothesis=TITLES[k]+'能否比同池必要强控和真实每日Base改善净财富、风险与实际提款现金？',falsifier='同池强控解释全部优势或真实Base风险、财富、提款不胜则不升级；来源混淆未排除仅描述；只关闭具体冻结实现。',formula=FORMULAS[k]+'; 50%equity10*.05,35/15government; industry+logcap+logADV+beta+vol residual; codeascendingties; reverse mainascending codeascending',formula_key='bank_fire_cashflow:fire72:'+k+':v1',sources=('immutable native actualCNY amount/open/close/prevclose','currentvendor annualcashflow40verifiedpages andexactpriorassets','raw reportedstockmargin rzye/rzmre/rzche CNY','native paidcash actions andlegal two government ETFs','true deployed daily FIRE Base'),timing='alltargets availability conservatively formationclose; originalannual maxann/fann nextsession individually recorded;03/05marginprevioussessioncutoff;T+1/T+2 actualopen; no firstvintagePIT',universe='nativelegal liquidmainboard pastpaidcash positive;100share close*100<=43000; commonpool>=40 industry2tennames;511010/511260 only',comparison='969sessions2022-01-04..2025-12-31 CNY1m emptystart;candidate/control/parent/extra5casesreverse1trueBase5;immutablecost/ADV/14quantityslots/reserve;firstyearwithdraw40000thenannualgrowth2%',historical_delta=CLASS[k]+';2historyimprovementsF71signandarrow/F59F64disposalcash,2independentpressureconditionprice/covprices,1flexdailyreportedcreditcoflow;oldpayrolldenominatorv1withdrawnzeroaccounts;sourceanomalycauseunknown;allwindowexposed',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,k in enumerate(policy.KEYS,1)]
def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,cash,same,balance=policy.load(a);cache={};targets_cache={};states={}
    def targets(key,direction):
        token=(key,direction)
        if token not in targets_cache:
            t,d,s=policy.targets(a,key,direction,f,ev,cash,same,balance,cache);targets_cache[token]=(t,d);states[f'{key}:{direction}']=s
        return targets_cache[token]
    a.targets=targets;a.keys=list(policy.KEYS);a.specs=designs();a.account_jobs=JOBS;a.target_directions={'candidate':1,'control':0,'parent':2,'extra':3,'reverse':-1};a.state_receipts=states
    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),'source_rules_ref':reference(POLICY.with_name('sources_v3.py')),'common_ref':reference(POLICY.with_name('common.py')),'plan_ref':reference(PLAN),'source_frame_ref':reference(OUT/'source-frame-v1.parquet'),'source_actions_ref':reference(OUT/'source-actions-v1.parquet'),'source_check_ref':reference(OUT/'source-audit-v3.json'),'financial_proof_ref':reference(OUT/'cash-source-common-proof.json'),'margin_origin_ref':reference(OUT/'margin-origin-audit.json'),'models':{k:(TITLES[k],CLASS[k]) for k in policy.KEYS},'scope':'FIRE72 CNY1m exposeddevelopment50%equityformation60'}
    return a
def freeze():
    l=ledger();l._preflight(l.status()['state']);s,_,_=load_session(l);assert s['run_id']==RUN and s['round_number']==72 and s['round_scope'] and s['reference_inheritance']['status']=='inherited'
    assert read_json(REPORT/'freeze-approval.json')['approved_before_targets_and_returns']
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],'research_policy':adapter().research_policy,'parent_feedback_ref':reference(REPORT/'parent-feedback.md'),'approval_ref':reference(REPORT/'freeze-approval.json'),'financial_proof_ref':reference(OUT/'cash-source-common-proof.json'),'margin_origin_ref':reference(OUT/'margin-origin-audit.json'),'history_refs':[reference(OUT/'history-originals.json'),reference(OUT/'history-extra-originals.json')],'returns_observed':False,'targets_generated':False})
    print('FIRE72 five formulas/source/controls frozen before targets',flush=True)
def prepare():
    assert (OUT/'designs.json').exists();a=adapter();l=ledger();mandate=l.mandate(l.status()['state']);proof={}
    for e,k in zip(a.specs,a.keys):
        pairs={r:a.targets(k,d) for r,d in a.target_directions.items()};checks={r:a.preflight(*v) for r,v in pairs.items()};impl={r:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for r,v in pairs.items()}
        wide={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for r,(t,_) in pairs.items()}
        slots={r:w.gt(0).sum(axis=1).astype(int).to_dict() for r,w in wide.items()};assert all(n<=14 for z in slots.values() for n in z.values())
        assert all(n==12 for z in slots.values() for n in z.values())
        if k in (policy.KEYS[0],policy.KEYS[2],policy.KEYS[3],policy.KEYS[4]):
            for r in a.target_directions:
                for ix in (0,1):assert a.state_receipts[f'{k}:{a.target_directions[r]}'][ix]['selected']==a.state_receipts[f'{k}:1'][ix]['selected']
        diff={r:int(wide['candidate'].sub(wide[r],fill_value=0).abs().sum(axis=1).gt(1e-8).sum()) for r in ('control','parent','extra','reverse')}
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,'positive_target_slot_counts':slots,'native_slot_limit':14,'formation_states':{r:a.state_receipts[f'{k}:{d}'] for r,d in a.target_directions.items()},'returns_observed':False};print(e.item_id,diff,flush=True)
    RunStore(OUT).freeze('target-preflight.json',proof)
    cards={e.item_id:{'classification':CLASS[k],'parent_mechanism':TITLES[k],'history_refs':[reference(PLAN),reference(REPORT/'parent-feedback.md')],'source_status':'available','coverage':'969sessions17formations,sourcewindowsandcommonpoolsvalidated; knownwarmup first2 for01/03/04/05','publication_frequency':'annual/daily sources not same as targetformations','effective_events':proof[e.item_id]['target_interventions']['control'],'effective_event_unit':'formation target difference,notfills/releases/power','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'actualsource/frozenformula/strongcontrols checked beforetargets/returns,exposeddevelopment','next_step':'nativefullcohort andimmediatefirst economicreview'} for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility.json',cards);print('FIRE72 all roles implementation andtargets frozen',flush=True)
def execute(limit):
    assert (OUT/'target-preflight.json').exists();l=ledger()
    with session_scope(l):r=run_campaign(adapter(),OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE72 completed comparisons',len(r),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('freeze','prepare','execute'));p.add_argument('--limit',type=int);args=p.parse_args();execute(args.limit) if args.action=='execute' else globals()[args.action]()
