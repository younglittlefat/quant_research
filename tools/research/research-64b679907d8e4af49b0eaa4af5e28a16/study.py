"""Use existing AER plan/claim/evaluate/finish for the five frozen propositions."""
from copy import deepcopy
from pathlib import Path
import json
import sys

ROOT=Path.cwd().resolve();RUN='research-64b679907d8e4af49b0eaa4af5e28a16';LANE='adaptive_etf_rotation'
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
 {'kind':'diversify_lowvol','name':'低波动父项的逆波动分散','allocation':'existing_improvement','hypothesis':'Single-carrier low-volatility selection can concentrate exposure in bonds. A four-carrier inverse-volatility allocation may diversify that risk and retain more equity/gold return without exceeding Base risk.',
 'formula':'At first63-observation date and every20th cohort session compute sample_sd63. Information raw=.5*Base+.5*BaseGross*normalized(1/sd63) across159915/159919/511260/518880. Matched raw=.5*Base+.5*BaseGross*single minimum-sd63 carrier; ties smallest code. Freeze allocation between formation dates; daily risk scaling remains.',
 'history':'AER219-05 ordinary-vol control and five-round D01 are direct low-volatility selectors. I29-D04 mixes two defensive bonds by inverse-volatility; this experiment diversifies the entire four-carrier sleeve, not its estimation window. Direct strong low-vol control retained, not promoted into a new candidate. Known portfolio-family variant, no global novelty claim.'},
 {'kind':'target_ensemble','name':'每日Base目标的五点共识配置','allocation':'existing_improvement','hypothesis':'A cross-asset average of recent daily target vectors may reduce unstable one-day rotations. A two-session-delayed Base distinguishes averaging from the same mean information age.',
 'formula':'Each ready date t, information allocation=mean(Base[t-4:t]) normalized to current BaseGross; matched=Base[t-2] normalized to current BaseGross. Zero source gross falls back to current Base. Five equally weighted vintages have mean age2 sessions, but this does not make their holdings equal to a2-day lag. All44 permitted Base carriers retained; no entry/exit override or no-trade threshold.',
 'history':'A197 covariance-cost buffer and I77 thresholds/frequency changes stay closed; existing execution already filters small/reversed orders. I105-D01/D02 split new entries, I110 weak-flip rules condition on risk-on transitions. This averages complete daily cross-asset target compositions continuously and controls mean signal age; known target-ensemble variant, no threshold/fill-rule retuning. Cross-lane trend phase ensembles also exist and do not establish novelty.'},
 {'kind':'constant_mix','name':'独立等资本组合的定期再平衡','allocation':'independent_exploration','hypothesis':'Periodically restoring capital shares may harvest relative price reversals across equities, duration and gold; sustained divergent trends and costs can defeat this mechanism.',
 'formula':'No Base composition. Initialize both four-carrier allocation vectors at1/4 on first ready date. Thereafter multiply previous allocation by current observed(1+r) and renormalize daily. Information resets to1/4 each ordinal%20==0; matched never resets. Both multiply current BaseGross then face common Cov63 ceiling. Matched is equal-initial-weight natural-drift allocation, NOT a zero-trade buy-hold account because gross/risk rescaling and native execution still operate.',
 'history':'Related I29 defensive mix, I146 same-risk pool and I147 span selection require different selection/gates; none of the read originals defines this fixed-pool reset-versus-drift comparison. Exact rebalance-premium search empty is only bounded lexical evidence. Independent weight-generation exploration of a known rebalancing family; retain Base gross/risk/warmup dependency and unknown older coverage.'},
 {'kind':'absolute_trend','name':'独立正趋势逆波动组合','allocation':'independent_exploration','hypothesis':'Assets with positive cumulative total return may retain exposure to persistent risk premia while negative-trend assets are excluded; frequent reversals and duration trends can erase net gains.',
 'formula':'No Base composition. At first ready date and every20th cohort session select carriers with sum63(log(1+r))>0; weight selected carriers by normalized1/sd63. No eligible asset means cash. Matched removes the positive-trend gate and uses all-four inverse volatility at same raw gross (zero if information has no eligible carrier). Weights held between formation dates, common daily risk scaling.',
 'history':'Known absolute-momentum/risk-allocation family, not novel. Five-round A01..A15 rank persistence/shape metrics into an overlay; AER219-VR tests multiday serial dependence. This portfolio entirely replaces Base asset weights with a multi-asset positive-trend support, not a new ranking field in50%Base. Trend lane252-day seven-asset parents are separate existing definitions, not imported as AER evidence or renamed successes. Fixed63 window is available in this frozen AER input; no window scan.'},
 {'kind':'class_budget','name':'股权国债黄金三类等资本预算','allocation':'flexible','hypothesis':'A pool with two equity carriers but only one duration and one gold carrier may embed unintended class budgets. Equal capital per economic class can change concentration without forecasting which individual ETF wins.',
 'formula':'No Base composition. At first ready date and every20th cohort session assign1/3 capital to equities159915+159919 split inverse-sd63 within group,1/3 to511260,1/3 to518880. Matched is all-four normalized inverse-sd63 without class budgets. These are CAPITAL shares, not equal risk contributions. Daily common Cov63 ceiling and BaseGross still apply.',
 'history':'Known asset-class allocation variant, independently generated weights; not a new risk-parity algorithm. I29-D04 is two-bond mix, I146/I147 are gated pool expansion, trend class_budget uses other assets and trend eligibility. The initial20-day cross-sectional reversal draft was screened out BEFORE targets/returns because five-round C13 already tests relative reversal; it is not counted or retuned.'}
]
COMMON=('Same exposed609-session development cohort2021-07-01..2023-12-29;50000CNY empty start;actual deployed44-carrier Base unchanged. '
 'Four optional carriers are explicitly within actual mandate; target_ensemble may hold any permitted Base carrier. '
 'For every ready date candidate and necessary matched raw vectors scale DOWN to min(Cov63 variance(Base),variance(candidate_raw),variance(matched_raw)); never scale up; long-only,gross<=current BaseGross<=1. '
 'Missing/nonfinite full63 observations for any needed active carrier causes both roles to fallback to actual Base. Input risk library starts2021-07-01: no pre-window observations are supplied by this frozen library, not a claim that no broader source could exist. '
 'First62 cohort days fallback to Base. Weight generation of standalone designs is independent; gross ceiling,risk cap,warmup still inherit Base. Common ex-ante variance is not identical actual cash,gross,risk or realized holdings. '
 'Formation atT close23:59, native next-session raw opening print; normal5bps/T+1,cost20bps/T+1,delay5bps/T+2;100-share lots,min5CNY commission and raw execution/capacity audits unchanged. '
 'Original12 actual intervention,42 activity-day and1pp MDE80%power gates stay; descriptive nine-role delivery regardless of scientific gate failure; no future OOS claim or post-return retuning.')

def freeze():
    l=MySQLResearchLedger(LANE,workspace=ROOT)
    assert not (ART/'frozen-designs.json').exists()
    assert read_json(ART/'source-check.json')['candidate_returns_computed'] is False
    history_files=sorted((ART/'history').glob('*.json'))
    history={'classification':'variant','coverage':'Eight exact center queries, nine NAS-restored original definitions, AER219 report/provider and execution-friction history read. Bounded lexical results, missing AER104/105 originals and synonyms do not certify global novelty.',
       'queries':[ref(p) for p in history_files if p.name.startswith(('query','history'))],
       'originals':[ref(p) for p in history_files if p.name.startswith('original')],
       'screened_out_before_targets':{'semivariance_skew_ordinary_volume':'Existing five-round A13/D02/D10/B01..B15 formulas; no direct repeats.','AER218':'All five completed prior candidates excluded; no window/parameter rescues.','AER217':'Exact joint-downside hedge stays closed.'},
       'selected':[{'name':v['name'],'kind':v['kind'],'history_application':v['history']} for v in DEFINITIONS]}
    write_json(REPORT/'history-screen.json',history)
    scope='AER220:2 existing improvements (inverse-vol diversification of low-vol parent; Base target ensemble),2 independent weight-generation explorations (periodic equal-capital resets; absolute trend),1 flexible class-capital budget. At least5 full same-cohort native comparisons, true Base and necessary matched controls, all3 scenarios and100% reviews. Reversal draft excluded before returns as related old C13. Stop after complete round and NAS closeout with qualified findings or no replacement; no retuning or relaxed gates.'
    session.prepare_session(l,resume=True,round_scope=scope)
    with session.session_scope(l) as timer,timer.stage('candidate_design'):
        l.preflight();m=l.mandate(l.status()['state'])
        rows=[]
        for i,d in enumerate(DEFINITIONS,1):
            item='AER220-'+str(i).zfill(2);folder=REPORT/'candidates'/item;folder.mkdir(parents=True,exist_ok=True)
            design='# '+d['name']+'：冻结计划\n\n'+d['hypothesis']+'\n\n'+d['formula']+'\n\n'+COMMON+'\n\n历史关系（variant）：'+d['history']+'\n\n原数据、时点、风险、功效和未来确认门槛不变；活动不足仍按新协议做合法描述性比较。未满足5个完整候选不得结案。\n'
            (folder/'plan.md').write_text(design,encoding='utf-8')
            feasibility=assess_feasibility({'parent_mechanism':d['kind'],'history_refs':[ref(REPORT/'history-screen.json')],
              'source_status':'available','coverage':'565 retained market files SHA verified;1222 dates;609 development sessions;dated ETF metadata and official calendar.',
              'publication_frequency':'Formation-close retained daily market prints;609 observations are not609 independent interventions.',
              'effective_events':609,'effective_events_unit':'formation-close source observations, not independent target or fill interventions','vintage_status':'conditional','question':d['hypothesis'],'decision':'proceed_historical',
              'reason':'All frozen daily inputs and carriers exist before design. No first-vintage/opening-depth certification; original gates evaluated separately.',
              'next_step':'Freeze exact formula; execute all legal descriptive normal/cost/delay accounts, review all results, then inspect unchanged qualification.'},workspace=ROOT)
            selection={'classification':'variant','research_allocation':d['allocation'],'parent_mechanism':d['kind'],'mechanism_difference':d['formula'],
              'history_application':d['history'],'history_refs':[ref(REPORT/'history-screen.json')],
              'data_availability':read_json(ART/'source-check.json'),'observations':'609 exposed daily observations; count true targets/fills/active days separately.',
              'matched_controls':COMMON,'active_risk_assumptions':'Common trailing63 sample covariance ceiling and gross<=actual Base; realized risk still evaluated.',
              'effect_threshold':.01,'power_method':'Original effectiveness:20-session blocks,alpha .05/4,MDE1pp annual,target power.8; original12/42 thresholds.',
              'falsifier':'No net improvement versus true Base and information control under original risk/cost conditions, or insufficient original activity/power; retain legal descriptive returns either way.',
              'stop_condition':'No adjacent parameter/window/carrier scan after returns; after all five full comparisons and all reviews, conclude no replacement unless original qualification supports further fixed evaluation.'}
            providers={'deployed':deepcopy(m['benchmarks']['deployed'])}
            for role in ['information','matched']:
                p=deepcopy(providers['deployed']);p.update(entrypoint=ref(CODE/'provider.py'),dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')],
                    strategy_id='AER220/'+d['kind']+'/'+role)
                p['config'].update(kind=d['kind'],role=role,risk_returns_ref=read_json(ART/'source-check.json')['returns'],observed_ref=read_json(ART/'source-check.json')['observed'])
                providers[role]=p
            experiment=Experiment(item_id=item,lane=LANE,round_number=220,mechanism=d['name'],hypothesis=d['hypothesis'],falsifier=selection['falsifier'],
              formula=d['formula']+' '+COMMON,formula_key='aer220_'+d['kind']+'_same_risk_v1',sources=('retained fund_daily and corporate actions','official trade calendar','dated ETF identity'),
              timing='Asia/Shanghai23:59 formation;trailing observed data only;T+1 first print;current-vintage retrospective.',universe='Actual44 deployed Base carriers unchanged;four optional permitted carriers159915/159919/511260/518880;target ensemble uses only actual historical Base carriers.',
              comparison=COMMON,historical_delta=d['history'],holding_sessions=1,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.).to_dict()
            trial_id='AER220-'+d['kind'].upper()+'-DEVELOPMENT';direction='aer220-'+d['kind']+'-same-risk'
            plan={'trial_id':trial_id,'direction_id':direction,'round_key':'task:'+RUN,'kind':'diagnostic','stage':'development',
              'comparison_protocol':'descriptive_comparison_v1','window':WINDOW,'expected':d['hypothesis'],'falsifier':selection['falsifier'],
              'resources':{'seconds':1200.,'data_calls':0,'storage_bytes':402653184},'memory_application':d['history'],'feasibility':feasibility,
              'selection_card':selection,'experiment':experiment,'candidate':providers['information'],'controls':{'matched':providers['matched']},
              'required_instruments':{'information':[],'matched':[]},'data_refs':[ref(folder/'plan.md'),ref(REPORT/'history-screen.json'),ref(ART/'source-check.json'),ref(ART/'input-window-audit.json'),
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
