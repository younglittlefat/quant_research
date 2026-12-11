"""FIRE74 native same-cohort driver; targets remain gated by direction approval."""
import argparse
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json
from quant_research.continuity.session import reference,session_scope,load_session
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.runner import run_campaign
import policy
ROOT,RUN,OUT,REPORT,SNAPSHOTS=policy.ROOT,policy.RUN,policy.OUT,policy.REPORT,policy.SNAPSHOTS
PLAN=REPORT/'plan-v2.md';ledger=policy.ledger
TITLES=dict(zip(policy.KEYS,['融资余额下降幅度的集中性','经营净现金剔除列示税费返还','现金等价物与货币资金的范围差','经营现金与少吸收投资的共同筛选','上下行peer参与的非对称']))
CLASS={k:('variant' if k in (policy.KEYS[0],policy.KEYS[4]) else 'new') for k in policy.KEYS}
FORMULAS=dict(zip(policy.KEYS,[
 '-sum(d*d)/sum(d)^2; d=max(-log(rzye/current_previous_rzye),0),valid mask; controls +positive_decline_count,-longest_negative_run,-conditional_CV2,-raw_price_variance; H=(1+CV2)/n; n not frequency and scaleinvariant',
 '(cash74_n_cashflow_act-cash74_recp_tax_rends)/exact_previous_assets; controls +CFO/assets,-reported_tax/assets; allownvisible andavailable andtaxnotmissing>=0; not recurringcash proof',
 '(fin_c_cash_equ_end_period-p_balance_money_cap)/exact_previous_assets; controls +CE/assets,-M/assets; eachownsource dates; two-table scope difference not restrictions or guaranteed quality',
 'min(average_percentilerank(CFO/assets),average_percentilerank(-c_recp_cap_contrib/assets)); controls RAW CFO/assets,-K/assets; reportedK>=0 notmissing; not parentissuance/dilution or causality/minoptimality',
 'beta_positive_peer-beta_negative_peer; controls +beta_positive,-beta_negative,-beta_all,-raw_ownvariance; eachownpairedmask centered covariance divided by matching peer variance; >=15 each state and90 all; finalcommonpool daily leaveoneoutmedian']))

def normal_roles(key):return ['candidate',*policy.CONTROLS[key]]
def directions(key):return {r:d for d,r in policy.ROLES.items() if r in normal_roles(key)+['reverse']}
def jobs(key):
    j=[]
    for r in normal_roles(key):
        j.extend([(r,r,1.,1,False),(r+'_cost',r,2.,1,False),(r+'_delay',r,1.,2,False),(r+'_withdrawal',r,1.,1,True),(r+'_withdrawal_cost',r,2.,1,True)])
    return j+[('reverse','reverse',1.,1,False)]

def designs():
    return [Experiment(item_id=f'FIRE74-{i:02}',lane='bank_fire_cashflow',round_number=74,mechanism=TITLES[k],hypothesis=TITLES[k]+'能否比最简单的必要同池分量/父控制和真实每日Base改善净财富、风险与实付提款？',falsifier='分量、直接父或低风险控制解释优势，或财富/风险/提款不胜真实Base，则当前精确冻结实现不升级；不否定整个机制家族。',formula=FORMULAS[k]+'; RAW allroles,noresidual; 50%equity10*.05 andgovernment35/15;120actualsessions cutoffprevioussession;first2shared paidyield warmup only01/05; codeascendingties,industrymax2;reverse mainascending',formula_key='bank_fire_cashflow:fire74:'+k+':v1',sources=('native quote open/close/previousclose andamount*1000CNY','reported margin rzye CNY','currentvendor annual ownvisible/available CFO/tax/CE/M/K exactpreviousassets','native completed paidcash andtwolegalgovernmentETFs','true deployed daily FIRE Base'),timing='formationclose; dailyfeature cutoffprevioussession; annual maxann/fann nextnative session;T+1/T+2 actualopens; uncertifiedfirstvintage',universe='nativelegal liquidmainboard withcompletedhistoricalcash;100shareclose<=43000; commonpool>=40 industry2capacity>=10; only511010/511260 bonds',comparison='969sessions2022-01-04..2025-12-31 CNY1m emptystart; candidate+necessarycontrols each5cases,reverse1,trueBase5;14positivequantityslots originalcost/ADV/withdrawalreserve;original40000annualwithdraw+2%growth',historical_delta=CLASS[k]+';01balanceconcentration versus73longestdecline;05two-state asymmetry versusFSTA05-04single downbeta;02taxsource,03CE-Mscope,04jointinternalcash/capital not oldborrownet orresourcechange; boundedhistory not academicnovelty; exposeddevelopment',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,k in enumerate(policy.KEYS,1)]

def adapter(item=None):
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,m=policy.load(a);cache={};tc={};states={}
    def targets(key,direction):
        if (key,direction) not in tc:
            t,d,s=policy.targets(a,key,direction,f,ev,A,same,m,cache);tc[key,direction]=(t,d);states[f'{key}:{direction}']=s
        return tc[key,direction]
    a.targets=targets;a.keys=list(policy.KEYS);a.specs=designs();a.state_receipts=states;a.source_pools=cache
    if item:
        index=[e.item_id for e in a.specs].index(item);a.keys=[a.keys[index]];a.specs=[a.specs[index]]
        a.account_jobs=jobs(a.keys[0]);a.target_directions=directions(a.keys[0])
    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(Path(policy.__file__)),'source_rules_ref':reference(Path(policy.__file__).with_name('sources.py')),'common_ref':reference(Path(policy.__file__).with_name('common.py')),'plan_ref':reference(PLAN),'source_frame_ref':reference(OUT/'source-frame-v2.parquet'),'source_actions_ref':reference(OUT/'source-actions-v1.parquet'),'source_check_ref':reference(OUT/'source-audit-v1.json'),'financial_proof_ref':reference(OUT/'financial-raw-mapping.json'),'source_component_ref':reference(OUT/'source-component-proof.json'),'models':{k:(TITLES[k],CLASS[k]) for k in policy.KEYS},'common_statistical_family':{'items':[e.item_id for e in designs()],'size':5,'method':'public holm on five native raw pvalues after allresults; descriptive only; native singleton holm_family1 notqualification; preserve central cumulativeexposure/confirmation budget'},'scope':'FIRE74 CNY1m exposeddevelopment50%equityformation60; singletoncampaigns onlynecessaryrolecounts; no independentpowerqualification'}
    return a

def freeze():
    l=ledger();l._preflight(l.status()['state']);s,_,_=load_session(l)
    assert s['run_id']==RUN and s['round_number']==74 and s['reference_inheritance']['status']=='inherited'
    assert read_json(REPORT/'freeze-approval.json')['approved_before_targets_and_returns']
    RunStore(OUT).freeze('designs-v2.json',{'experiments':[e.to_dict() for e in designs()],'research_policy':adapter().research_policy,'approval_ref':reference(REPORT/'freeze-approval.json'),'history_refs':[reference(OUT/x) for x in ('history-originals.json','history-extra-originals.json')],'targets_generated':True,'returns_observed':False,'previous_design_ref':reference(OUT/'designs.json'),'correction_ref':reference(REPORT/'receipts/preflight-correction.json')})
    print('FIRE74 allfive designs andnecessarycontrols frozen beforetargets',flush=True)

def prepare():
    assert (OUT/'designs-v2.json').exists();a=adapter();l=ledger();mandate=l.mandate(l.status()['state']);proof={}
    for e,k in zip(a.specs,a.keys):
        pairs={r:a.targets(k,d) for r,d in directions(k).items()}
        checks={r:a.preflight(*v) for r,v in pairs.items()};impl={r:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for r,v in pairs.items()}
        wide={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for r,(t,_) in pairs.items()}
        slots={r:w.gt(0).sum(axis=1).astype(int).to_dict() for r,w in wide.items()};assert all(n==12 for z in slots.values() for n in z.values())
        if k in (policy.KEYS[0],policy.KEYS[4]):
            for r,d in directions(k).items():
                for i in (0,1):assert a.state_receipts[f'{k}:{d}'][i]['selected']==a.state_receipts[f'{k}:1'][i]['selected']
        diff={r:int(wide['candidate'].sub(wide[r],fill_value=0).abs().sum(axis=1).gt(1e-8).sum()) for r in [*policy.CONTROLS[k],'reverse']}
        ties=[]
        for role,direction in directions(k).items():
            for st in a.state_receipts[f'{k}:{direction}']:
                if st['warmup']:continue
                p,_=a.source_pools[k,pd.Timestamp(st['formation'])];field=('candidate' if role=='reverse' else role)+'_raw';selected=p.set_index('ts_code').loc[st['selected']]
                boundary=float(selected[field].max() if role=='reverse' else selected[field].min());at=p.loc[p[field].eq(boundary),'ts_code'];chosen=selected.index[selected[field].eq(boundary)]
                ties.append({'formation':st['formation'],'role':role,'boundary':boundary,'fullpool_at_score':len(at),'selected_at_score':list(chosen),'unselected_at_score':len(set(at)-set(chosen)),'limit':'industry2alsoapplies,codeascending equalmain'})
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,'positive_target_slot_counts':slots,'native_slot_limit':14,'formation_states':{r:a.state_receipts[f'{k}:{d}'] for r,d in directions(k).items()},'boundary_ties':ties,'returns_observed':False};print(e.item_id,diff,flush=True)
    RunStore(OUT).freeze('target-preflight.json',proof)
    cards={e.item_id:{'classification':CLASS[k],'parent_mechanism':TITLES[k],'history_refs':[reference(PLAN),reference(REPORT/'parent-feedback.md')],'source_status':'available','coverage':'17formations source85rows,financial51rawmapped;first2sharedwarmup01/05','publication_frequency':'sourceannual/daily nottargetevents','effective_events':proof[e.item_id]['target_interventions']['control'],'effective_event_unit':'formationtargetdifference notfills/releases/power','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'actualsource/frozenformula andminimalstrongcontrols,exposeddevelopment','next_step':'nativefullcohort immediatefirstreview'} for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility.json',cards);print('FIRE74 allnecessary targetroles/preflight frozen',flush=True)

def execute(item):
    assert (OUT/'target-preflight.json').exists();l=ledger()
    with session_scope(l):r=run_campaign(adapter(item),OUT/'campaign'/item,feasibility={item:read_json(OUT/'feasibility.json')[item]},account_cache=OUT/'shared-accounts')
    print('FIRE74 completecomparison',item,len(r),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('freeze','prepare','execute'));p.add_argument('--item');x=p.parse_args();execute(x.item) if x.action=='execute' else globals()[x.action]()
