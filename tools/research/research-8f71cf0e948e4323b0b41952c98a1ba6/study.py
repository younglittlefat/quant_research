"""FIRE77 public native campaign driver; no targets before parent approval."""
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
TITLES=dict(zip(policy.KEYS,['序位联合下尾低频率','列示现金投资收益与调节低差额','列示公允价值调节年度低变化','实际支付税费年度低变化','组合弱年实付现金互补']))
CLASS=dict(zip(policy.KEYS,['variant','new','new','new','variant']))
FORMULAS=dict(zip(policy.KEYS,[
 '-mean(own<linear25quantile(own) andpeer<linear25quantile(peer)); sameownvalidmask>=90of120actualsessions rawcentlogreturns noexaction/suspensionadjacency; finalpool leaveoneoutmedian>=20peer; exacttiesexcluded andmarginalfrequencyreported; controls -mean(max(-own,0)*max(-peer,0)),-cov(own,peer)/var(peer),-var(own); matchedcontinuouscontrol notoldresidualfather; notasymptotictaildependence',
 '-abs(C+S)/exactpreviousassets; C=c_recp_return_invest>=0 S=signedinvest_loss; controls C/assets,-S/assets,CFO/assets,-(absC+absS)/assets; partialreportedcashincome/indirectadjustmentdifference notcompleteaccrual/cashconversion; exactzero main ties codeascending withoutcashrealizationpriority',
 '-abs(FVcurrent-FVexactprevious)/exactpreviousassets; signedloss_fv_chg onlyamong atleastsingleyearnonzero ownvisible industrialtype1; controls -absFVcurrent/assets,-absinvest_loss/assets,CFO/assets; annualnoncashremeasurementinstability notinvestmentvaluationvolatility orCFOresidual',
 '-abs(taxescurrent-taxesexactprevious)/exactpreviousassets; c_paid_for_taxes>=0 independentownvisible currentandprevious; controls -taxescurrent/assets,-abs(CFOcurrent-CFOprevious)/assets,CFOcurrent/assets; alltaxcashincludingVAT notincometaxrate orrisk',
 'eachof10slots maximize min(sum(selectedannualvectors)+nextannualvector); firstslot emptyzero-vector; tie mean(nextannualvector)descending thencodeascending; industrymax2; reverse minimizesprimary eachslot only withsamesecondary; exact3completedpositivepaidyears convertedthroughavailablelateractions andformationclose; parentperstockmin sameF65-02formula rebuilt ownpool40%,control3yearmean,extraTTMpaidyield; greedy notglobaloptimum notfuturecashguarantee']))
def normal_roles(key):return ['candidate',*policy.CONTROLS[key]]
def directions(key):return {r:d for d,r in policy.ROLES.items() if r in normal_roles(key)+['reverse']}
def jobs(key):
    j=[]
    for r in normal_roles(key):j.extend([(r,r,1.,1,False),(r+'_cost',r,2.,1,False),(r+'_delay',r,1.,2,False),(r+'_withdrawal',r,1.,1,True),(r+'_withdrawal_cost',r,2.,1,True)])
    return j+[('reverse','reverse',1.,1,False)]
def designs():
    return [Experiment(item_id=f'FIRE77-{i:02}',lane='bank_fire_cashflow',round_number=77,mechanism=TITLES[k],hypothesis=TITLES[k]+'能否在必要同池强控制和真实每日Base之间改善净财富、可承受风险及实际提款？',falsifier='必要分量或低risk控制解释差异，风险/财富/实付不能胜Base则不升级当前精确定义；来源时点及独立确认缺口不放宽。',formula=FORMULAS[k]+'; rawnoresidual;40%equity10*.04 bonds35/15 cash10%ofcurrentNAVtarget;industrymax2 codeascendingequalmain reverseonlymainascending;01first2sharedpaidyieldwarmup',formula_key='bank_fire_cashflow:fire77:'+k+':v1',sources=('native centquotedprice/amount*1000CNY andactualactions/suspension','eachformationindustrylabels','02/03 cash76 20261003 currentvendor industrialcomp_type1 annualtype1 signedcomponents;04 FIRE58 original cashflow_vip pages annualreport_type1 comp_typeunknown; allownvisible nextsessionavailable','exactpreviousnativeassets ownvisible andcompletedhistoricalcash','true dailydeployedFIRE Base'),timing='120actualsessions cutoffprevioussession; eachfinancialsourceown maxann/fann strictlybeforeformation nextsessionavailable; currentvendorfirstPITuncertified; formationclose T+1/T+2 opens',universe='contractmainboardliquidcompletedcash;100sharesclose<=38000;commonpool>=40 industrymax2 capacity>=10; 02..04 actualnonfinancialindustrylabels;02/03 cash76industrialcomp_type1;04p_cashcomp_typeunknown;05 completedannualpaidvectors; twolegalbonds',comparison='969sessions2022-01-04..2025-12-31 CNY1m empty;candidate+necessarycontrols fivecases reverse1 trueBase5;originalADVcapacity annual40000withdraw2%growth dynamicmax(0,80000-monthlydue)reserve and14positivequantityslots',historical_delta=CLASS[k]+'; twohistoricalvariants01ordinaljointtails05portfoliocashfloor twosourceexplorations02partialinvestmentgap03fairvalueannualchange flexible04cashalltaxannualchange; notrerunold65quarterselectors orF75CFOresidual/F76taxnet; exacthistoryrefs and economicdistinction inplan; exposeddevelopment',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,k in enumerate(policy.KEYS,1)]
def adapter(item=None):
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=policy.load(a);cache={};tc={};states={}
    def targets(key,direction):
        if(key,direction)not in tc:
            t,d,s=policy.targets(a,key,direction,f,ev,A,same,C,cache);tc[key,direction]=(t,d);states[f'{key}:{direction}']=s
        return tc[key,direction]
    a.targets=targets;a.keys=list(policy.KEYS);a.specs=designs();a.state_receipts=states;a.source_pools=cache
    if item:
        index=[e.item_id for e in a.specs].index(item);a.keys=[a.keys[index]];a.specs=[a.specs[index]];a.account_jobs=jobs(a.keys[0]);a.target_directions=directions(a.keys[0])
    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(Path(policy.__file__)),'source_rules_ref':reference(Path(policy.__file__).with_name('sources.py')),'source_detail_ref':reference(OUT/'input-detail-v1.json'),'upstream_source_detail_ref':reference(OUT/'source-detail-audit.json'),'tax_original_ref':reference(OUT/'tax-source-audit-v1.json'),'source_pool_ref':reference(OUT/'source-common-pool-v2.parquet'),'source_semantics_correction_ref':reference(OUT/'source-semantics77-v2.json'),'source_formula_probe_ref':reference(OUT/'input-detail-v1.json'),'common_ref':reference(Path(policy.__file__).with_name('common.py')),'plan_ref':reference(PLAN),'source_frame_ref':reference(OUT/'source-frame-v4.parquet'),'source_actions_ref':reference(OUT/'source-actions-v1.parquet'),'source_check_ref':reference(OUT/'source-audit-v2.json'),'source_components_ref':reference(OUT/'source-components.json'),'source_semantics_ref':reference(OUT/'source-semantics.json'),'models':{k:(TITLES[k],CLASS[k])for k in policy.KEYS},'common_statistical_family':{'items':[e.item_id for e in designs()],'size':5,'method':'publicHolm onfive nativep descriptiveonly; singletonfamily1 notqualification;preservecentralcumulativeexposure'},'scope':'FIRE77 CNY1m exposeddevelopment jointordinaltails reportedinvestmentgap fairvaluenoncashannualchange alltaxcashannualchange portfolioweakyearcash; originalindependentpowerqualificationnotexecuted'}
    return a
def freeze():
    l=ledger();l._preflight(l.status()['state']);s,_,_=load_session(l)
    assert s['run_id']==RUN and s['round_number']==77 and s['reference_inheritance']['status']=='inherited'
    assert read_json(REPORT/'freeze-approval.json')['approved_before_targets_and_returns']
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict()for e in designs()],'research_policy':adapter().research_policy,'approval_ref':reference(REPORT/'freeze-approval.json'),'history_refs':[reference(OUT/x)for x in('history-originals.json','history-focused-originals.json','history-entry-originals.json','history-exact-originals.json')],'targets_generated':False,'returns_observed':False})
    print('FIRE77 five definitions frozen beforetargets/returns',flush=True)
def prepare():
    assert(OUT/'designs.json').exists();a=adapter();l=ledger();mandate=l.mandate(l.status()['state']);proof={}
    for e,k in zip(a.specs,a.keys):
        pairs={r:a.targets(k,d)for r,d in directions(k).items()};checks={r:a.preflight(*v)for r,v in pairs.items()};impl={r:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints'])for r,v in pairs.items()}
        wide={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)for r,(t,_)in pairs.items()};slots={r:w.gt(0).sum(axis=1).astype(int).to_dict()for r,w in wide.items()};assert all(n==12 for z in slots.values()for n in z.values())
        diff={r:int(wide['candidate'].sub(wide[r],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())for r in[*policy.CONTROLS[k],'reverse']};ties=[]
        for role,direction in directions(k).items():
            for st in a.state_receipts[f'{k}:{direction}']:
                if st['warmup']:continue
                if st['greedy_trace']:
                    ties.append({'formation':st['formation'],'role':role,'greedy_trace':st['greedy_trace'],'limit':'per-slot primary thenindividualmean descending codeascending; industry2; non-globaloptimal'});continue
                p,_=a.source_pools[k,pd.Timestamp(st['formation'])];field=('candidate'if role=='reverse'else role)+'_raw';selected=p.set_index('ts_code').loc[st['selected']];boundary=float(selected[field].max()if role=='reverse'else selected[field].min());at=p.loc[p[field].eq(boundary),'ts_code'];chosen=selected.index[selected[field].eq(boundary)]
                ties.append({'formation':st['formation'],'role':role,'boundary':boundary,'fullpool_at_score':len(at),'selected_at_score':list(chosen),'unselected_at_score':len(set(at)-set(chosen)),'limit':'industry2alsoapplies codeascendingequalmain'})
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,'positive_target_slot_counts':slots,'native_slot_limit':14,'formation_states':{r:a.state_receipts[f'{k}:{d}']for r,d in directions(k).items()},'boundary_ties':ties,'returns_observed':False};print(e.item_id,diff,flush=True)
    RunStore(OUT).freeze('target-preflight.json',proof)
    cards={e.item_id:{'classification':CLASS[k],'parent_mechanism':TITLES[k],'history_refs':[reference(PLAN),reference(REPORT/'parent-feedback.md')],'source_status':'available','coverage':'17actualsourcecommonpools perdefinition,120actualsessions price,actualreportcalendar annualownvisible','publication_frequency':'annual/daily sources nottargetevents','effective_events':proof[e.item_id]['target_interventions']['control'],'effective_event_unit':'formationtargetdifference notfills/releases/power','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'actualcommonmask/source/formula andminimalstrongcontrols exposeddevelopment originalqualificationseparate','next_step':'nativefullcohort immediatefirstreview'}for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility.json',cards);print('FIRE77 frozenrole preflight complete',flush=True)
def execute(item):
    assert(OUT/'target-preflight.json').exists();l=ledger()
    with session_scope(l):r=run_campaign(adapter(item),OUT/'campaign'/item,feasibility={item:read_json(OUT/'feasibility.json')[item]},account_cache=OUT/'shared-accounts')
    print('FIRE77 completecomparison',item,len(r),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('freeze','prepare','execute'));p.add_argument('--item');x=p.parse_args();execute(x.item)if x.action=='execute'else globals()[x.action]()
