"""FIRE71 native driver, public ledger and account engine unchanged."""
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
import policy
ROOT=policy.ROOT;RUN=policy.RUN;OUT=policy.OUT;REPORT=ROOT/'reports'/RUN;PLAN=REPORT/'plan.md';POLICY=Path(policy.__file__)
SNAPSHOTS=policy.SNAPSHOTS
TITLES=dict(zip(policy.KEYS,['未去趋势的实际金额顺序关联','客户信用占用的账面来源补全','最新单季经营现金的同季同比变化','同日流通占比的端点变化','实际金额与次日下跌幅度的跨时点关联']))
CLASS={k:('variant' if i<2 else 'new') for i,k in enumerate(policy.KEYS)}
FORMULAS={policy.KEYS[0]:'Pearson(log actualCNYamount_left,log actualCNYamount_right),trueadjacent valid120sessions>=90valid>=60pairs; controls meanamount,negativepopulationCV²,negative max/mean; both pairedlog std>0; no downsidefilter; first2paidyieldwarmup',policy.KEYS[1]:'(delta sales cashreceipt-max(delta(accounts_receiv+notes_receiv+receiv_financing),0))/selectedannualt previousannualt-1 assets; controls delta cashreceipt/sameassets,(delta cashreceipt-max(delta accountsreceiv,0))/sameassets,negative max(delta broadcredit,0)/sameassets; individualsourceavailability,nozeroimputation',policy.KEYS[2]:'(latestavailable singlequarterCFO-prioryear samequarterCFO)/selectedannualt previousannualt-1 assets; controls currentquarterCFO,priorquarterCFO,annualdeltaCFO/sameassets; report_type1,maxann/fann nextsession,quarterage200,Q1itselfelse sameyear adjacentYTDdifference,eachinputavailable',policy.KEYS[3]:'negative independentlyquantized raw(circ_mv/total_mv atformation minus samefraction exact120native sessions earlier); controls negative independentlyquantized currentfraction,priorfraction,totalsharesrelativegrowth=(total_mv/rawclose)/(lagtotal_mv/lagrawclose)-1; rint(raw/1e-5)*1e-5,keepzeros; rawclose exactendpoint nativeparity; first2paidyieldwarmup',policy.KEYS[4]:'negative Pearson(log actualamount_left,max(-logreturn_right,0)); samepair controls negative Pearson(logamount_right,lossright),negative meanlossright,meanactualamountleft; pairedbothlogamount andleft/rightloss std>0,120sessions90valid60pairs; first2paidyieldwarmup'}
JOBS=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False)]
for role in ('candidate','control','parent','extra'):
    if role in ('parent','extra'):JOBS.append((role,role,1.,1,False))
    JOBS.extend([(role+'_cost',role,2.,1,False),(role+'_delay',role,1.,2,False),(role+'_withdrawal',role,1.,1,True),(role+'_withdrawal_cost',role,2.,1,True)])
assert len(JOBS)==21
def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
def designs():
    return [Experiment(item_id=f'FIRE71-{i:02}',lane='bank_fire_cashflow',round_number=71,mechanism=TITLES[k],hypothesis=TITLES[k]+'能否比必要同池强控与真实每日Base改善净财富、风险和提款现金？来源混淆与最小证伪见冻结plan。',falsifier='强控揭示仅低风险、金额尺度、季度水平、分母变化或赢家集中；真实Base总经济价值或风险/提款未胜则不升级；只关闭精确实现。',formula=FORMULAS[k]+'; common40%equity10*.04,42/18government; industry+logcap+logADV+beta+vol residual; codeascendingties',formula_key='bank_fire_cashflow:fire71:'+k+':v1',sources=('immutable native actualdailyamount andrawclose','current-vintage annual financial andquarterCFO reports','same-date stock_daily_basic circulating/totalcaps','native actualpaidcash actions andlegaltwo government ETFs','true daily deployed FIRE Base'),timing='owninput maxann/fann nextnative session cutoff; exactformation andlagclose; T+1/T+2 realopen; vendorcurrentvintage not firstPIT',universe='nativeadmitted liquidmainboard pastpaidcash positive; 100share formationprice<=36800; commonstockpool>=40 withindustrycap2tennames; only511010/511260',comparison='969sessions2022-01-04..2025-12-31 CNY1m emptystart; candidate/control/parent/extra5casesreverse1trueBase5; immutablecost/ADV/reserve/withdrawal/14slots',historical_delta=CLASS[k]+'; 2historicalimprovementsF70unorderedCV²andF64accountreceiv,2independentquarterCFOyoyandcirculatingfraction,1flexibleamountnextdownside; rejectedR&Dcoreduplicate preservedwithoutaccounts; currentvintage exposedhistorical window',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,k in enumerate(policy.KEYS,1)]
def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,cash,same=policy.load(a);q=pd.read_parquet(OUT/'quarter-source.parquet');cache={};targets_cache={};states={}
    def targets(key,direction):
        token=(key,direction)
        if token not in targets_cache:
            t,d,s=policy.targets(a,key,direction,f,ev,cash,same,q,cache);targets_cache[token]=(t,d);states[f'{key}:{direction}']=s
        return targets_cache[token]
    a.targets=targets;a.keys=list(policy.KEYS);a.specs=designs();a.account_jobs=JOBS;a.target_directions={'candidate':1,'control':0,'parent':2,'extra':3,'reverse':-1};a.state_receipts=states
    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),'source_rules_ref':reference(POLICY.with_name('sources_v3.py')),'common_ref':reference(POLICY.with_name('common.py')),'plan_ref':reference(PLAN),'source_frame_ref':reference(OUT/'source-frame-v3.parquet'),'source_actions_ref':reference(OUT/'source-actions-v1.parquet'),'quarter_source_ref':reference(OUT/'quarter-source.parquet'),'source_check_ref':reference(OUT/'source-audit-v2.json'),'float_source_ref':reference(OUT/'float-close-audit.json'),'models':{k:(TITLES[k],CLASS[k]) for k in policy.KEYS},'scope':'FIRE71 native CNY1m exposeddevelopment40%equityformation60'}
    return a
def freeze():
    l=ledger();l._preflight(l.status()['state']);s,_,_=load_session(l);assert s['run_id']==RUN and s['round_number']==71 and s['round_scope'] and s['reference_inheritance']['status']=='inherited'
    assert read_json(OUT/'source-supplement.json')['different_numeric_values_samekey_groups']==0
    assert read_json(REPORT/'freeze-approval.json')['approved_before_targets_and_returns']
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],'research_policy':adapter().research_policy,'parent_feedback_ref':reference(REPORT/'parent-feedback.md'),'approval_ref':reference(REPORT/'freeze-approval.json'),'source_supplement_ref':reference(OUT/'source-supplement.json'),'history_refs':[reference(OUT/'history-originals-v1.json'),reference(OUT/'history-originals-v2.json')],'returns_observed':False,'targets_generated':False})
    print('FIRE71 five formulas/source/controls frozen before targets',flush=True)
def prepare():
    assert (OUT/'designs.json').exists();a=adapter();l=ledger();mandate=l.mandate(l.status()['state']);proof={}
    for e,k in zip(a.specs,a.keys):
        pairs={r:a.targets(k,d) for r,d in a.target_directions.items()};checks={r:a.preflight(*v) for r,v in pairs.items()};impl={r:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for r,v in pairs.items()}
        wide={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for r,(t,_) in pairs.items()}
        slots={r:w.gt(0).sum(axis=1).astype(int).to_dict() for r,w in wide.items()};assert all(n<=14 for z in slots.values() for n in z.values())
        assert all(n==12 for z in slots.values() for n in z.values())
        if k in (policy.KEYS[0],policy.KEYS[3],policy.KEYS[4]):
            for r in a.target_directions:
                for ix in (0,1):assert a.state_receipts[f'{k}:{a.target_directions[r]}'][ix]['selected']==a.state_receipts[f'{k}:1'][ix]['selected']
        diff={r:int(wide['candidate'].sub(wide[r],fill_value=0).abs().sum(axis=1).gt(1e-8).sum()) for r in ('control','parent','extra','reverse')}
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,'positive_target_slot_counts':slots,'native_slot_limit':14,'formation_states':{r:a.state_receipts[f'{k}:{d}'] for r,d in a.target_directions.items()},'returns_observed':False};print(e.item_id,diff,flush=True)
    RunStore(OUT).freeze('target-preflight.json',proof)
    cards={e.item_id:{'classification':CLASS[k],'parent_mechanism':TITLES[k],'history_refs':[reference(PLAN),reference(REPORT/'parent-feedback.md')],'source_status':'available','coverage':'969sessions17formations,sourcewindowsandcommonpoolsvalidated; knownwarmup first2 for01/04/05','publication_frequency':'annual/quarter/daily sources not same as targetformations','effective_events':proof[e.item_id]['target_interventions']['control'],'effective_event_unit':'formation target difference,notfills/releases/power','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'actualsource/frozenformula/strongcontrols checked beforetargets/returns,exposeddevelopment','next_step':'nativefullcohort andimmediatefirst economicreview'} for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility.json',cards);print('FIRE71 all roles implementation andtargets frozen',flush=True)
def execute(limit):
    assert (OUT/'target-preflight.json').exists();l=ledger()
    with session_scope(l):r=run_campaign(adapter(),OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE71 completed comparisons',len(r),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('freeze','prepare','execute'));p.add_argument('--limit',type=int);args=p.parse_args();execute(args.limit) if args.action=='execute' else globals()[args.action]()
