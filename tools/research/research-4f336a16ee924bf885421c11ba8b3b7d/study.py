"""FIRE75 public native campaign driver; no targets before parent approval."""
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
PLAN=REPORT/'plan.md';ledger=policy.ledger
TITLES=dict(zip(policy.KEYS,['收益符号转移的条件熵','扣指定折旧摊销的经营现金','行业相对全池因子的部分载荷','有效交易日恰零价格变动','剔列示非现金调节的现金利润差']))
CLASS=dict(zip(policy.KEYS,['variant','variant','new','new','variant']))
FORMULAS=dict(zip(policy.KEYS,[
 '-plugin_MLE_H(sign(r_right)|sign(r_left)); rawcentclose logreturns, physicaladjacentpairs neither endpointzero, >=75 pairs >=15 eachprecedessor sign; controls -H(right),mean(signright),+persistencefraction,-Var(right) onexactpairmask; signflipinvariant',
 '(cash75_n_cashflow_act-D)/exactpreviousassets; D=reporteddepr_fa_coga_dpba+amort_intang_assets+lt_amort_deferred_exp allnonmissing>=0; controls CFO/assets,(CFO-capex)/assets,-D/assets; notmaintenancecash orcomplete consumption',
 '-jointOLS sectorcoefficient withintercept andglobalpeer; finalsharedpool eachdateleaveoneoutmedian ownindustry andallpool; >=5 otheractualsectorpeers eachownvalid,90valid; standardizedtwofactorcondition<=100 positivevariance determinant; controls -singlesectorbeta,-singlebroadbeta,-rawownvar sameownmask',
 '-fraction(exactrawquotedclose==priorrawquotedclose) on90of120activedays; noaction/suspensionadjacency,positiveamount/volume rawsource/nativeconsistent; controls +meanrawamount,+medianrawprice,-rawownvar; detector not causalpricediscovery',
 '(cash75_im_net_cashflow_oper_act-cash75_net_profit-D-cash75_prov_depr_assets)/exactpreviousassets; signedreportedprovision adjustment,nofillmissing; controls +sameNPcashgap,-specifiedadjustmentssum,+imCFO,-sameNP allsamepool; incompletepartialreconciliation notworkingcapital/freecash']))
def normal_roles(key):return ['candidate',*policy.CONTROLS[key]]
def directions(key):return {r:d for d,r in policy.ROLES.items() if r in normal_roles(key)+['reverse']}
def jobs(key):
    j=[]
    for r in normal_roles(key):j.extend([(r,r,1.,1,False),(r+'_cost',r,2.,1,False),(r+'_delay',r,1.,2,False),(r+'_withdrawal',r,1.,1,True),(r+'_withdrawal_cost',r,2.,1,True)])
    return j+[('reverse','reverse',1.,1,False)]
def designs():
    return [Experiment(item_id=f'FIRE75-{i:02}',lane='bank_fire_cashflow',round_number=75,mechanism=TITLES[k],hypothesis=TITLES[k]+'能否在必要同池强控制和真实每日Base之间改善净财富、可承受风险和实付提款？',falsifier='分量、直接历史参照、简单risk/nominalprice/stay控制可解释优势，或财富/风险/提款未胜真实Base，当前冻结实现不升级；不否定整个机制家族。',formula=FORMULAS[k]+'; rawallrolesnoresidual;50%equity10*.05 government35/15;codeascendingequalmain industrymax2;reverse onlymainascending;first2sharedpaidyieldwarmup01/03/04',formula_key='bank_fire_cashflow:fire75:'+k+':v1',sources=('native centquotedprices/amount*1000CNY/positivevolume/corporateactions/suspension','actualeachformationindustrylabels','cashflow_vip annualtype1 reportedCFO,indirectCFO,NP,specifieddepreciation/amortization/provision,exactpreviousnativeassets','completedhistoricalpaidcash andtwolegalgovernmentETF','true deployed dailyFIRE Base'),timing='dailyfeatures120actualsessions cutoffprevioussession; financialownmaxann/fann andnextsessionavailable; currentvendoruncertifiedfirstPIT;formationclose/T+1/T+2 opens',universe='contractlegal liquidmainboardcompletedcash;100sharesclose<=43000;commonpool>=40 industry2capacity>=10;localfinancialindustrialtype1/everyformationactualbank/nonbankmask only02/05;twolegalbonds',comparison='969sessions2022-01-04..2025-12-31 CNY1m emptystart;candidate+allnecessarycontrols fivecases,reverse1,trueBase5;14positivequantityslots,originalcostADVcapacityannual40000withdraw2%growth8%reserve',historical_delta=CLASS[k]+'; sourcequestion andpreciseoriginalboundary inpre-returnplan;01conditionalbinarytransitions different67runs/70amplitudecov;02specifiedaccountingconsumption differentcapexpayment;03partialindustry vs74globalasymmetry;04tickzerodetector vs45/48amount;05sameNPspecifiednoncashgap not51recurringparent;exposeddevelopment',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.)for i,k in enumerate(policy.KEYS,1)]
def adapter(item=None):
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=policy.load(a);cache={};tc={};states={}
    def targets(key,direction):
        if(key,direction)not in tc:
            t,d,s=policy.targets(a,key,direction,f,ev,A,same,C,cache);tc[key,direction]=(t,d);states[f'{key}:{direction}']=s
        return tc[key,direction]
    a.targets=targets;a.keys=list(policy.KEYS);a.specs=designs();a.state_receipts=states;a.source_pools=cache
    if item:
        index=[e.item_id for e in a.specs].index(item);a.keys=[a.keys[index]];a.specs=[a.specs[index]];a.account_jobs=jobs(a.keys[0]);a.target_directions=directions(a.keys[0])
    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(Path(policy.__file__)),'source_rules_ref':reference(Path(policy.__file__).with_name('sources.py')),'common_ref':reference(Path(policy.__file__).with_name('common.py')),'plan_ref':reference(PLAN),'source_frame_ref':reference(OUT/'source-frame-v2.parquet'),'source_actions_ref':reference(OUT/'source-actions-v1.parquet'),'source_check_ref':reference(OUT/'source-audit-v2.json'),'source_components_ref':reference(OUT/'source-components.json'),'source_semantics_ref':reference(OUT/'source-semantics.json'),'models':{k:(TITLES[k],CLASS[k])for k in policy.KEYS},'common_statistical_family':{'items':[e.item_id for e in designs()],'size':5,'method':'publicHolm onfive nativep descriptiveonly; singletonfamily1 notqualification;preservecentralcumulativeexposure'},'scope':'FIRE75 CNY1m exposeddevelopment balanced50%equityformation60; sourceidentified partialstatistics; originalindependentpowerqualificationnotexecuted'}
    return a
def freeze():
    l=ledger();l._preflight(l.status()['state']);s,_,_=load_session(l)
    assert s['run_id']==RUN and s['round_number']==75 and s['reference_inheritance']['status']=='inherited'
    assert read_json(REPORT/'freeze-approval.json')['approved_before_targets_and_returns']
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict()for e in designs()],'research_policy':adapter().research_policy,'approval_ref':reference(REPORT/'freeze-approval.json'),'history_refs':[reference(OUT/x)for x in('history-originals.json','history-extra-originals.json')],'targets_generated':False,'returns_observed':False})
    print('FIRE75 five definitions frozen beforetargets/returns',flush=True)
def prepare():
    assert(OUT/'designs.json').exists();a=adapter();l=ledger();mandate=l.mandate(l.status()['state']);proof={}
    for e,k in zip(a.specs,a.keys):
        pairs={r:a.targets(k,d)for r,d in directions(k).items()};checks={r:a.preflight(*v)for r,v in pairs.items()};impl={r:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints'])for r,v in pairs.items()}
        wide={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)for r,(t,_)in pairs.items()};slots={r:w.gt(0).sum(axis=1).astype(int).to_dict()for r,w in wide.items()};assert all(n==12 for z in slots.values()for n in z.values())
        diff={r:int(wide['candidate'].sub(wide[r],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())for r in[*policy.CONTROLS[k],'reverse']};ties=[]
        for role,direction in directions(k).items():
            for st in a.state_receipts[f'{k}:{direction}']:
                if st['warmup']:continue
                p,_=a.source_pools[k,pd.Timestamp(st['formation'])];field=('candidate'if role=='reverse'else role)+'_raw';selected=p.set_index('ts_code').loc[st['selected']];boundary=float(selected[field].max()if role=='reverse'else selected[field].min());at=p.loc[p[field].eq(boundary),'ts_code'];chosen=selected.index[selected[field].eq(boundary)]
                ties.append({'formation':st['formation'],'role':role,'boundary':boundary,'fullpool_at_score':len(at),'selected_at_score':list(chosen),'unselected_at_score':len(set(at)-set(chosen)),'limit':'industry2alsoapplies codeascendingequalmain'})
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,'positive_target_slot_counts':slots,'native_slot_limit':14,'formation_states':{r:a.state_receipts[f'{k}:{d}']for r,d in directions(k).items()},'boundary_ties':ties,'returns_observed':False};print(e.item_id,diff,flush=True)
    RunStore(OUT).freeze('target-preflight.json',proof)
    cards={e.item_id:{'classification':CLASS[k],'parent_mechanism':TITLES[k],'history_refs':[reference(PLAN),reference(REPORT/'parent-feedback.md')],'source_status':'available','coverage':'17actualsourcecommonpools perdefinition,120actualsessions price,actualreportcalendar annualownvisible','publication_frequency':'annual/daily sources nottargetevents','effective_events':proof[e.item_id]['target_interventions']['control'],'effective_event_unit':'formationtargetdifference notfills/releases/power','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'actualcommonmask/source/formula andminimalstrongcontrols exposeddevelopment originalqualificationseparate','next_step':'nativefullcohort immediatefirstreview'}for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility.json',cards);print('FIRE75 frozenrole preflight complete',flush=True)
def execute(item):
    assert(OUT/'target-preflight.json').exists();l=ledger()
    with session_scope(l):r=run_campaign(adapter(item),OUT/'campaign'/item,feasibility={item:read_json(OUT/'feasibility.json')[item]},account_cache=OUT/'shared-accounts')
    print('FIRE75 completecomparison',item,len(r),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('freeze','prepare','execute'));p.add_argument('--item');x=p.parse_args();execute(x.item)if x.action=='execute'else globals()[x.action]()
