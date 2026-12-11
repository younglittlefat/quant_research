"""Use existing AER plan/claim/evaluate/finish for the five frozen propositions."""
from copy import deepcopy
from pathlib import Path
import json
import sys

ROOT=Path.cwd().resolve();RUN='research-29693e0b47e345f1996b9d23d489f48f';LANE='adaptive_etf_rotation'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import Snapshot,read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from quant_research.adapters.admission import assess_feasibility
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate

ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
CODE=ROOT/'tools/research'/RUN
WINDOW={'start':'2021-07-01','end':'2023-12-29'}
ref=session.reference
DEFINITIONS=[
 {'kind':'acceleration','name':'收益加速度选择','hypothesis':'A positive slope in daily log returns can identify strengthening exposures beyond ordinary cumulative momentum.',
  'formula':'Information maximizes OLS slope of log(1+r) on centered session ordinal over trailing63; matched maximizes sum log(1+r) over the same63. No fitted price-level slope, slope*R2, path efficiency or threshold search.',
  'history':'Prior five-round A02 path efficiency and B05 recent Amihud ratios were found and excluded before targets. A08 regresses log price level on time; this proposal regresses daily log return on time, asking acceleration rather than trend level. I184-A04/C03 concern quarterly active-fund demand acceleration, unavailable here and not reused.'},
 {'kind':'duration','name':'回撤持续时间选择','hypothesis':'Among broad equity, growth, government bonds and gold, faster return to a recent wealth high can distinguish recovery persistence from drawdown depth.',
  'formula':'Information maximizes negative sessions since the most recent maximum of trailing63 compounded total-return wealth; matched maximizes current wealth/maximum trailing63 wealth minus1.',
  'history':'Five-round D05-D08 measure maximum/mean/squared depth or fraction of underwater observations. This proposal measures current time since the last local high, controlling current depth. I117-D01 instead gates Base risk-state exits with composite age/return/vol/depth; no state-age exit rule is reused.'},
 {'kind':'overnight','name':'隔夜与日内收益差选择','hypothesis':'A carrier with persistent positive overnight-versus-intraday return composition may provide a different multi-session payoff than total-return momentum.',
  'formula':'Information maximizes sum63[log(raw_open/raw_pre_close)-log(raw_close/raw_open)]; matched maximizes sum63 total returns. Formation uses only already observed sessions; no same-morning signal/price is used for that morning execution.',
  'history':'Five-round A03/A04 separately scale overnight or intraday mean by its own standard deviation; A05 uses their cross product, D12 uses overnight risk. I105-A01..A05 throttle risk entries around gaps. This fixed component difference ranks optional carriers under a common risk ceiling; it is a variant, not a newly discovered return source.'},
 {'kind':'clustering','name':'波动聚集回避选择','hypothesis':'Persistence of absolute daily returns may distinguish repeated shock risk beyond ordinary volatility level.',
  'formula':'Information maximizes negative lag1 Pearson correlation of absolute daily total returns over trailing63; matched maximizes negative sample standard deviation over the same63.',
  'history':'I29-B02 caps a two-asset risk allocation from volatility shock and estimated half-life. This proposal compares cross-carrier absolute-return persistence with volatility level at identical ex-ante risk; no old exponential cap or adjacent threshold is reused. Five-round A12 is signed-return autocorrelation multiplied by direction, not absolute-return persistence.'},
 {'kind':'tracker','name':'同指数ETF相对偏离修复','hypothesis':'Lagging recent total return between two verified CSI300 ETF trackers may reverse while preserving the Base CSI300 allocation and other asset weights.',
  'formula':'At each scheduled selection, the information role maps only the Base combined 159919.SZ+510300.SH target weight to the lower trailing21 sum log(1+r) tracker; matched divides the same combined weight equally. Other Base positions remain unchanged before common risk scaling.',
  'history':'I105-C04 uses the pair amount ratio as an entry warning, not relative total-return convergence. A196-10 uses ETF NAV dislocation and requires executable NAV timing; no NAV estimate or arbitrage claim is used here. Identical tracked index and dated identity are verified; real tracking drift and trading fees remain falsifiers.'}
]
COMMON=('Same 609-session exposed development cohort, 50000 CNY empty start; retain all44 Base carriers. '
 'Except tracker, choose one of159915/159919/511260/518880 at first ready63-observation date and every20th cohort session; '
 'raw=.5 current Base+.5 BaseGross selected carrier. Tracker changes only the CSI300 pair. '
 'Both candidate and matched raw portfolios are scaled down daily to common Cov63 variance=min(Base,candidate raw,matched raw); '
 'long-only and gross<=Base, never scale up. Missing required observations or nonfinite signal falls back to Base. '
 'Lexicographic maximum breaks ties. No asset is mandatory: they are alternatives; full native fills/cash leakage will be reviewed. '
 'Normal5bps/T+1, cost20bps/T+1, delay5bps/T+2; native minimum commissions and100-share lots. '
 'Four original normal/cost power comparisons and12-activity/42-day gates unchanged. No full-window or prospective claims.')

def freeze():
    l=MySQLResearchLedger(LANE,workspace=ROOT)
    assert not (ART/'frozen-designs.json').exists()
    assert read_json(ART/'source-check.json')['candidate_returns_computed'] is False
    history_files=sorted((ART/'history').glob('*.json'))
    history={'classification':'variant','coverage':'Twelve exact lexical center searches plus seven original contracts/decision indexes; bounded results, missing originals and synonym coverage do not certify global novelty.',
       'queries':[ref(p) for p in history_files if p.name.startswith('query')],
       'originals':[ref(p) for p in history_files if p.name.startswith('original')],
       'screened_out_before_targets':{'path_efficiency':'Matches five-round A02; not a new candidate.','relative_Amihud':'Too close to five-round B05; not a new candidate.','AER217':'Exact joint-downside hedge direction stays closed; no parameter/window retuning.'},
       'selected':[{'name':v['name'],'kind':v['kind'],'history_application':v['history']} for v in DEFINITIONS]}
    write_json(REPORT/'history-screen.json',history)
    scope='AER218: five distinct return-blind propositions: return acceleration, drawdown age, overnight/intraday composition, absolute-return clustering, and same-index tracker convergence. Complete each native development cohort with actual deployed Base and necessary control, all3 scenarios and100% economic review; if fewer than5 valid candidates remain, search distinct source-ready directions. No retuning exposed outcomes and no relaxation of qualification.'
    session.prepare_session(l,resume=True,round_scope=scope)
    with session.session_scope(l) as timer,timer.stage('candidate_design'):
        l.preflight();m=l.mandate(l.status()['state'])
        rows=[]
        for i,d in enumerate(DEFINITIONS,1):
            item='AER218-'+str(i).zfill(2);folder=REPORT/'candidates'/item;folder.mkdir(parents=True,exist_ok=True)
            design='# '+d['name']+'：冻结计划\n\n'+d['hypothesis']+'\n\n'+d['formula']+'\n\n'+COMMON+'\n\n历史关系（variant）：'+d['history']+'\n\n原数据、时点、风险、功效和未来确认门槛不变；活动不足仍按新协议做合法描述性比较。未满足5个完整候选不得结案。\n'
            (folder/'plan.md').write_text(design,encoding='utf-8')
            feasibility=assess_feasibility({'parent_mechanism':d['kind'],'history_refs':[ref(REPORT/'history-screen.json')],
              'source_status':'available','coverage':'565 retained market files SHA verified;1222 dates;609 development sessions;dated ETF metadata and official calendar.',
              'publication_frequency':'Formation-close retained daily market prints;609 observations are not609 independent interventions.',
              'effective_events':609,'vintage_status':'conditional','question':d['hypothesis'],'decision':'proceed_historical',
              'reason':'All frozen daily inputs and carriers exist before design. No first-vintage/opening-depth certification; original gates evaluated separately.',
              'next_step':'Freeze exact formula; execute all legal descriptive normal/cost/delay accounts, review all results, then inspect unchanged qualification.'},workspace=ROOT)
            selection={'classification':'variant','parent_mechanism':d['kind'],'mechanism_difference':d['formula'],
              'history_application':d['history'],'history_refs':[ref(REPORT/'history-screen.json')],
              'data_availability':read_json(ART/'source-check.json'),'observations':'609 exposed daily observations; count true targets/fills/active days separately.',
              'matched_controls':COMMON,'active_risk_assumptions':'Common trailing63 sample covariance ceiling and gross<=actual Base; realized risk still evaluated.',
              'effect_threshold':.01,'power_method':'Original effectiveness:20-session blocks,alpha .05/4,MDE1pp annual,target power.8; original12/42 thresholds.',
              'falsifier':'No net improvement versus true Base and information control under original risk/cost conditions, or insufficient original activity/power; retain legal descriptive returns either way.',
              'stop_condition':'No adjacent parameter/window/carrier scan after returns; after all five full comparisons and all reviews, conclude no replacement unless original qualification supports further fixed evaluation.'}
            providers={'deployed':deepcopy(m['benchmarks']['deployed'])}
            for role in ['information','matched']:
                p=deepcopy(providers['deployed']);p.update(entrypoint=ref(CODE/'provider.py'),dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')],
                    strategy_id='AER218/'+d['kind']+'/'+role)
                p['config'].update(kind=d['kind'],role=role,risk_returns_ref=read_json(ART/'source-check.json')['returns'],observed_ref=read_json(ART/'source-check.json')['observed'])
                providers[role]=p
            experiment=Experiment(item_id=item,lane=LANE,round_number=218,mechanism=d['name'],hypothesis=d['hypothesis'],falsifier=selection['falsifier'],
              formula=d['formula']+' '+COMMON,formula_key='aer218_'+d['kind']+'_same_risk_v1',sources=('retained fund_daily and corporate actions','official trade calendar','dated ETF identity'),
              timing='Asia/Shanghai23:59 formation;trailing observed data only;T+1 first print;current-vintage retrospective.',universe='44 actual Base carriers;four dated optional liquid carriers, or verified CSI300 tracker pair only.',
              comparison=COMMON,historical_delta=d['history'],holding_sessions=1,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.).to_dict()
            trial_id='AER218-'+d['kind'].upper()+'-DEVELOPMENT';direction='aer218-'+d['kind']+'-same-risk'
            plan={'trial_id':trial_id,'direction_id':direction,'round_key':'AER218-five-independent-propositions','kind':'diagnostic','stage':'development',
              'comparison_protocol':'descriptive_comparison_v1','window':WINDOW,'expected':d['hypothesis'],'falsifier':selection['falsifier'],
              'resources':{'seconds':1200.,'data_calls':0,'storage_bytes':402653184},'memory_application':d['history'],'feasibility':feasibility,
              'selection_card':selection,'experiment':experiment,'candidate':providers['information'],'controls':{'matched':providers['matched']},
              'required_instruments':{'information':[],'matched':[]},'data_refs':[ref(folder/'plan.md'),ref(REPORT/'history-screen.json'),ref(ART/'source-check.json'),
                ref(CODE/'provider.py'),ref(CODE/'test_provider.py'),ref(ROOT/'tools/aer_development_evaluation.py'),ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'tools/closeout.py')],
              'diagnostic_code_ref':ref(Path(__file__)),'diagnostic_question':d['hypothesis']}
            direction_input={'direction_id':direction,'mechanism':d['hypothesis'],'difference':d['formula'],'classification':'variant',
               'scope':{'assets':m['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'available',
               'first_falsifier':selection['falsifier'],'priority_reason':'Distinct economic definition after original history review;available dated market inputs and matched controls.',
               'memory_query':d['kind'],'memory_application':d['history'],'history_refs':[ref(REPORT/'history-screen.json')],'feasibility':feasibility}
            output=ART/'candidates'/item;output.mkdir(parents=True,exist_ok=True)
            write_json(output/'plan-input.json',plan);write_json(output/'direction-input.json',direction_input);write_json(output/'providers.json',providers)
            rows.append({'item_id':item,**d,'trial_id':trial_id,'plan_ref':ref(output/'plan-input.json')})
        write_json(ART/'frozen-designs.json',{'definitions':rows,'common':COMMON,'window':WINDOW,'targets_or_returns_observed':False})
        print(json.dumps({'frozen':len(rows),'ref':ref(ART/'frozen-designs.json')}))

def run(index):
    d=read_json(ART/'frozen-designs.json')['definitions'][int(index)-1];folder=ART/'candidates'/d['item_id']
    l=MySQLResearchLedger(LANE,workspace=ROOT)
    with session.session_scope(l) as timer,timer.stage('development_evaluation'):
        l.preflight();state=l.status()['state'];tid=d['trial_id']
        if tid not in state['trials']:
            direction=read_json(folder/'direction-input.json')
            if direction['direction_id'] not in state['directions']:l.direction(direction)
            l.decide({'mode':'focused','direction_id':direction['direction_id'],'reason':'Execute the next return-blind frozen distinct proposition after history and representative validation.',
                      'next_action':'Complete registered descriptive comparison;read original gates and economic attribution.'})
            l.plan(read_json(folder/'plan-input.json'))
        state=l.status()['state'];trial=state['trials'][tid]
        assert all(trial[k]==v for k,v in read_json(folder/'plan-input.json').items())
        if trial['status']=='completed':print(json.dumps({'already_completed':tid}));return
        output=folder/'evaluation';output.mkdir(exist_ok=True)
        with Snapshot.reuse_scope():
            result,bundle,development,review=evaluate(l,ROOT,output,l.mandate(state),read_json(folder/'providers.json'),trial,'matched')
        write_json(folder/'evaluation-receipt.json',{'trial_id':tid,'result_ref':ref(output/'result.json'),'bundle':bundle,'metrics_ref':ref(output/'development-metrics.json'),'review_ref':ref(output/'development-review.json')})
        session.record_delivery(l,item_id=d['item_id'],trial_id=tid,classification='variant',status='completed',result_ref=ref(output/'result.json'))
        print(json.dumps({'trial_id':tid,'accounts':result['development_accounts'],'status':result['status'],'stop_stage':result['stop_stage'],'bundle':bundle},ensure_ascii=False))

if __name__=='__main__':
    freeze() if sys.argv[1]=='freeze' else run(sys.argv[2])
