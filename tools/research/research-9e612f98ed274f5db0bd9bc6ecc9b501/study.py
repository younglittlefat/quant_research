"""FIRE78 native single-item campaigns, strictly serial after review approval."""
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
TITLES=dict(zip(policy.KEYS,['组合名单的联合全日风险','涨停收盘后开盘延续','自身亏盈状态方差不对称','正商誉余额低强度','中心四阶风险低形状']))
CLASS=dict(zip(policy.KEYS,['variant','new','variant','variant','variant']))
FORMULAS=dict(zip(policy.KEYS,[
 '8slot industrymax2 greedymin E[(centeredfixedbond .25*r511010+.15*r511260+.0625*sumcenteredselected+.0625*next)^2];120complete actualgrossrightslog;controls individuallowvar,equityonlysamegreedy,individuallowcovwithfixedbond; tiescodeascending;reversegreedymaxsamecode;notglobaloptimal oractualconstantweightgrossNAV',
 'mean(nextopenrawloggap|prioractualclosecent==priorup_limitcent);events>=2 actualadjacent pairs>=60; controls unconditionalnextgapmean,upperclosedfraction,negativeunconditionalgapvariance;>=90valid120 actualsessions;nodailystrategyprofit orindependentpowerclaim',
 '-(populationVar(nextreturn|ownpriornegative)-populationVar(nextreturn|ownpriorpositive));eachconditionalgroup>=15;zero priorexcluded;controls negativefirstconditionalvar,positivepositiveconditionalvar,negativeunconditionalvarianceonunion; owncenteringpergroup;mixturemeancontrastnotcandidate',
 '-positivegoodwill/samecurrentannualtotalassets; samepageintangible/assetnegative,CFO/exactpriorassets,actualpastyeargrosspaidyieldcontrols;actualindustrialcomp1 positivegoodwill finite notmissing/zero;currentcapturedrevisions notfirstPIT;notimpairmentexpense/completeacquisitioncash',
 '-E[(r-meanr)^4]/populationVar(r)^2; var>0 samevalidmask; controls -var,-centralfourthmoment,+var,-maxabscentered/sqrtvar;positivenegativebothincluded;notautomaticallylowlossrisk']))

def normal_roles(key):return ['candidate',*policy.CONTROLS[key]]
def directions(key):return {r:d for d,r in policy.ROLES.items()if r in normal_roles(key)+['reverse']}
def jobs(key):
    result=[]
    for role in normal_roles(key):result.extend([(role,role,1.,1,False),(role+'_cost',role,2.,1,False),(role+'_delay',role,1.,2,False),(role+'_withdrawal',role,1.,1,True),(role+'_withdrawal_cost',role,2.,1,True)])
    return result+[('reverse','reverse',1.,1,False)]

def designs():
    return [Experiment(item_id=f'FIRE78-{i:02}',lane='bank_fire_cashflow',round_number=78,mechanism=TITLES[k],hypothesis=TITLES[k]+'能否对必要同池强控制和真实每日Base改善净财富、风险与实际提款？',falsifier='分量或简单控制解释差异，或者净财富/风险/实付压力不能胜真实Base，则不升级当前冻结实现；资格缺口保留。',formula=FORMULAS[k]+'; rawnoresidual 8stocks*.0625 twolegalbonds25/15 10%currentNAVcash; industrymax2 codeascendingties reverseonlyprimary;01first3paidyieldwarmup otherspricefirst2;04startfirstformation',formula_key='bank_fire_cashflow:fire78:'+k+':v1',sources=('actual native/rawcentquotes openclosevolumeup_limit andactions/suspensions','eachformationindustrylabels currentvintageuncertifiedfirstPIT','04actualannualbalance78 pages pluscash76 CFO andexactpriornativeassets;eachownmaxann/fann nextactualsession','true dailydeployedFIRE Base'),timing='120actualsession cutoffpriorformationday;04ownsource strictlybeforeformation visible nextsessionavailable;currentvendorrevisions notfirstPIT; formationclose T+1/T+2 opens',universe='originalmainboardcompletedpositivecash/liquidlegalpool100sharesclose<=38000;commonpool>=40industrymax2 capacity>=8;04actualpositivegoodwill comp1 nonfinancialindustrylabels;511010/511260',comparison='969sessions2022-01-04..2025-12-31CNY1mempty;candidateandnecessarycontrolsfivecases reverse1 trueBase5; originalfeesADV14positivequantityslots40000annualwithdraw2%growth max(0,80000-monthlydue)reserve',historical_delta=CLASS[k]+'; independentquestionsandfamilies inexactplan/history; cashmaturityF65-03 andownconditionalmeansF73control withdrawnzeroaccounts;noacademicnovelty/fullhistorycoverageclaim; exposeddevelopment',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.)for i,k in enumerate(policy.KEYS,1)]

def adapter(item=None):
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,C,O,U,same=policy.load(a);cache={};target_cache={};states={}
    def targets(key,direction):
        if(key,direction)not in target_cache:
            t,d,s=policy.targets(a,key,direction,f,ev,C,O,U,same,cache);target_cache[key,direction]=(t,d);states[f'{key}:{direction}']=s
        return target_cache[key,direction]
    a.targets=targets;a.keys=list(policy.KEYS);a.specs=designs();a.state_receipts=states;a.source_pools=cache
    if item:
        index=[e.item_id for e in a.specs].index(item);a.keys=[a.keys[index]];a.specs=[a.specs[index]];a.account_jobs=jobs(a.keys[0]);a.target_directions=directions(a.keys[0])
    names=['source-frame-v5.parquet','source-actions-v1.parquet','source-audit-v3.json','source-common-pool-v3.parquet','goodwill-source-audit-v1.json','asset-unit-ratios.json','input-formula-probe-v1.json']
    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(Path(policy.__file__)),'sources_ref':reference(Path(policy.__file__).with_name('sources.py')),'common_ref':reference(Path(policy.__file__).with_name('common.py')),'plan_ref':reference(PLAN),'source_refs':{n:reference(OUT/n)for n in names},'models':{k:(TITLES[k],CLASS[k])for k in policy.KEYS},'common_statistical_family':{'items':[e.item_id for e in designs()],'size':5,'method':'publicHolm fiveoriginalp descriptiveonly singletonfamily1notqualification cumulativeexposurepreserved'},'scope':'FIRE78 8equity50/bonds25/15/cash10 currentNAV sourcefamilyquestions exposeddevelopment; independentpowernotexecuted'}
    return a

def freeze():
    l=ledger();l._preflight(l.status()['state']);s,_,_=load_session(l)
    assert s['run_id']==RUN and s['round_number']==78 and s['reference_inheritance']['status']=='inherited'
    assert read_json(REPORT/'freeze-approval.json')['approved_before_targets_and_returns']
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict()for e in designs()],'research_policy':adapter().research_policy,'approval_ref':reference(REPORT/'freeze-approval.json'),'history_refs':[reference(OUT/n)for n in ['history-originals.json','history-focused-originals.json','history-entry-originals.json','history-exact-originals.json','history-previous-campaign-originals-v2.json']],'targets_generated':False,'returns_observed':False})
    print('FIRE78 frozen beforetargets/returns',flush=True)

def prepare():
    assert(OUT/'designs.json').exists();a=adapter();l=ledger();mandate=l.mandate(l.status()['state']);proof={}
    for e,k in zip(a.specs,a.keys):
        pairs={r:a.targets(k,d)for r,d in directions(k).items()};checks={r:a.preflight(*v)for r,v in pairs.items()};impl={r:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints'])for r,v in pairs.items()}
        wide={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)for r,(t,_)in pairs.items()};slots={r:w.gt(0).sum(axis=1).astype(int).to_dict()for r,w in wide.items()};assert all(n==policy.STOCK_N+2 for z in slots.values()for n in z.values())
        diff={r:int(wide['candidate'].sub(wide[r],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())for r in [*policy.CONTROLS[k],'reverse']};ties=[]
        for role,direction in directions(k).items():
            for st in a.state_receipts[f'{k}:{direction}']:
                if st['warmup']:continue
                if st['greedy_trace']:ties.append({'formation':st['formation'],'role':role,'greedy_trace':st['greedy_trace'],'limit':'eachslotrawvariance thencodeascending industrymax2 non-global'});continue
                p,_,_=a.source_pools[k,pd.Timestamp(st['formation'])];field=('candidate'if role=='reverse'else role)+'_raw';selected=p.set_index('ts_code').loc[st['selected']];boundary=float(selected[field].max()if role=='reverse'else selected[field].min());at=p.loc[p[field].eq(boundary),'ts_code'];chosen=selected.index[selected[field].eq(boundary)]
                ties.append({'formation':st['formation'],'role':role,'boundary':boundary,'fullpool_at_score':len(at),'selected_at_score':list(chosen),'unselected_at_score':len(set(at)-set(chosen)),'limit':'industrymax2;codeascendingequalprimary'})
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,'positive_target_slot_counts':slots,'native_slot_limit':14,'formation_states':{r:a.state_receipts[f'{k}:{d}']for r,d in directions(k).items()},'boundary_ties':ties,'returns_observed':False};print(e.item_id,diff,flush=True)
    RunStore(OUT).freeze('target-preflight.json',proof)
    cards={e.item_id:{'classification':CLASS[k],'parent_mechanism':TITLES[k],'history_refs':[reference(PLAN),reference(REPORT/'parent-feedback.md')],'source_status':'available','coverage':'17formation actualcommonmask120sessions prices;ownfinancialreleaseperiodavailable','publication_frequency':'annual/daily sourcecounts nottargetevents','effective_events':proof[e.item_id]['target_interventions']['control'],'effective_event_unit':'formationtargetdifference notfills/releases/power','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'actualsourceformula/directcontrols exposeddevelopment originalqualificationseparate','next_step':'nativefullcohort immediatefirstreview'}for e,k in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility.json',cards);print('FIRE78 allrolepreflight complete',flush=True)

def execute(item):
    assert(OUT/'target-preflight.json').exists();assert read_json(REPORT/'target-approval.json')['approved_before_first_returns'];l=ledger()
    if item!='FIRE78-01':assert read_json(REPORT/'first-economic-approval.json')['approved_before_remaining_returns']
    with session_scope(l):r=run_campaign(adapter(item),OUT/'campaign'/item,feasibility={item:read_json(OUT/'feasibility.json')[item]},account_cache=OUT/'shared-accounts')
    print('FIRE78 completecomparison',item,len(r),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','execute']);p.add_argument('--item');x=p.parse_args();execute(x.item)if x.action=='execute'else globals()[x.action]()
