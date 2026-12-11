"""Use existing AER plan/claim/evaluate/finish for the five frozen propositions."""
from copy import deepcopy
from pathlib import Path
import json
import sys

ROOT=Path.cwd().resolve();RUN='research-7ec7c15ba1d446e998a0b04316d757be';LANE='adaptive_etf_rotation'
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
 {'kind':'anchor','name':'成交加权价格锚修复','hypothesis':'A low current total-return wealth level relative to its recent turnover-weighted median may identify temporary selling pressure better than a time-weighted median anchor.',
  'formula':'Over trailing63 sessions W=cumprod(1+r), A=observed raw_amount. Information maximizes -log(W_last/weighted_median(W,weights=A)); matched maximizes -log(W_last/median(W)). Weighted median sorts W ascending and chooses first cumulative weight>=half total. This is a turnover-weighted historical price proxy, not investors actual cost basis.',
  'history':'Five-round B01/B02/B10 use signed volume, up/down amount totals or intraday close location, not the distribution of historical total-return price levels weighted by turnover. AER218 tracker is same-index relative return convergence; this rule is within each carrier then cross-carrier selection. Exact price-anchor query has no match, which does not certify novelty; classify variant.'},
 {'kind':'loss_concentration','name':'亏损日集中度回避','hypothesis':'Concentration of downside squared returns in a few sessions may distinguish fragile tail risk from the overall size of downside fluctuations.',
  'formula':'For trailing63 L=min(r,0)^2, information maximizes -sum((L/sum(L))^2); matched maximizes -sqrt(mean(L)). Undefined denominator falls back to Base. Concentration uses all negative sessions, is scale-invariant, and is not a downside volatility parameter change.',
  'history':'Five-round A07 discounts momentum by the five largest absolute days; D02/D03/D04 measure downside amplitude or tail mean, while D10/D11 are skew/kurtosis. I146/I147 loss-concentration language concerns monthly/yearly active contribution or cross-asset tail overlap. This within-carrier negative-square HHI is a risk-family variant, with ordinary downside risk as explicit control.'},
 {'kind':'variance_ratio','name':'多日收益持续性选择','hypothesis':'Persistence across several consecutive sessions may contain selection information beyond one-day linear autocorrelation.',
  'formula':'Information maximizes sign(sum63 log(1+r))*(Var(overlapping5-session summed log returns)/(5*Var(daily log returns))-1); matched maximizes sign(sum63 log(1+r))*lag1 autocorrelation of daily log returns. Sample variance uses ddof1, no finite-sample correction or significance claim. Undefined variance falls back to Base.',
  'history':'Five-round A12 uses lag1 autocorrelation multiplied by mean/standard deviation and A11 uses sign runs; AER218 uses absolute-return clustering. The proposed multi-session covariance aggregation is distinct from their exact formula and explicitly compared with signed lag1 persistence. It is an inherited serial-dependence variant, not five window variants or a new data source.'},
 {'kind':'impact_asymmetry','name':'涨跌日冲击不对称选择','hypothesis':'Relative daily price movement per unit turnover on rising versus falling days may distinguish upward demand pressure from downside fragility beyond overall illiquidity.',
  'formula':'I=abs(total_return)/raw_amount over63 observed sessions. Information maximizes log(mean(I where r>0)/mean(I where r<0)); matched maximizes -mean(I). Zero/missing conditional means fall back to Base. No inference of actual buyer/seller order flow or causal market impact.',
  'history':'Five-round B05 tracks recent-versus-older Amihud, B06 averages downside impact and B15 divides mean return by average impact. This conditions the same proxy on up/down signs and compares relative asymmetry with total level; a liquidity-family variant. It does not reopen A197 fee buffer or call turnover actual flow.'},
 {'kind':'after_loss_volatility','name':'下跌后波动放大回避','hypothesis':'An asset whose next-session squared returns rise strongly after a loss may carry asymmetric risk beyond ordinary volatility level.',
  'formula':'In trailing63 pair the last62 squared daily returns r_t^2 with preceding return sign. Information maximizes -log(mean(r_t^2|r_(t-1)<0)/mean(r_t^2|r_(t-1)>=0)); matched maximizes -sample_sd63(r). Undefined conditional mean falls back to Base. Both members of every pair are already observed by formation close.',
  'history':'AER218 clustering measures autocorrelation of absolute returns without conditioning on sign; five-round E03/E09 predict next-day mean returns from sign/downshock while D02 measures contemporaneous downside magnitude. This measures the next-day second moment after prior losses, not either exact formula. It is an asymmetric-volatility variant; no corporate leverage data or GARCH fit claimed.'}
]

COMMON=('Same 609-session exposed development cohort, 50000 CNY empty start; retain all44 Base carriers. '
 'Choose one of159915/159919/511260/518880 at first ready63-observation date and every20th cohort session; '
 'raw=.5 current Base+.5 BaseGross selected carrier. '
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
    history={'classification':'variant','coverage':'Eleven exact lexical center searches plus nine original contracts/decision indexes and the complete Round5 report; bounded results, missing originals and synonym coverage do not certify global novelty.',
       'queries':[ref(p) for p in history_files if p.name.startswith(('query','history'))],
       'originals':[ref(p) for p in history_files if p.name.startswith('original')],
       'screened_out_before_targets':{'semivariance_skew_ordinary_volume':'Existing five-round A13/D02/D10/B01..B15 formulas; no direct repeats.','AER218':'All five completed prior candidates excluded; no window/parameter rescues.','AER217':'Exact joint-downside hedge stays closed.'},
       'selected':[{'name':v['name'],'kind':v['kind'],'history_application':v['history']} for v in DEFINITIONS]}
    write_json(REPORT/'history-screen.json',history)
    scope='AER219: five distinct return-blind propositions: turnover-weighted price anchor, downside loss concentration, multi-session variance ratio, sign-conditional price-impact proxy, and post-loss conditional volatility. Complete each native development cohort with actual deployed Base and necessary control, all3 scenarios and100% economic review; if fewer than5 valid candidates remain, search distinct source-ready directions. No retuning exposed outcomes and no relaxation of qualification.'
    session.prepare_session(l,resume=True,round_scope=scope)
    with session.session_scope(l) as timer,timer.stage('candidate_design'):
        l.preflight();m=l.mandate(l.status()['state'])
        rows=[]
        for i,d in enumerate(DEFINITIONS,1):
            item='AER219-'+str(i).zfill(2);folder=REPORT/'candidates'/item;folder.mkdir(parents=True,exist_ok=True)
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
                    strategy_id='AER219/'+d['kind']+'/'+role)
                p['config'].update(kind=d['kind'],role=role,risk_returns_ref=read_json(ART/'source-check.json')['returns'],observed_ref=read_json(ART/'source-check.json')['observed'])
                providers[role]=p
            experiment=Experiment(item_id=item,lane=LANE,round_number=219,mechanism=d['name'],hypothesis=d['hypothesis'],falsifier=selection['falsifier'],
              formula=d['formula']+' '+COMMON,formula_key='aer219_'+d['kind']+'_same_risk_v1',sources=('retained fund_daily and corporate actions','official trade calendar','dated ETF identity'),
              timing='Asia/Shanghai23:59 formation;trailing observed data only;T+1 first print;current-vintage retrospective.',universe='44 actual Base carriers;four dated optional liquid carriers, or verified CSI300 tracker pair only.',
              comparison=COMMON,historical_delta=d['history'],holding_sessions=1,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.).to_dict()
            trial_id='AER219-'+d['kind'].upper()+'-DEVELOPMENT';direction='aer219-'+d['kind']+'-same-risk'
            plan={'trial_id':trial_id,'direction_id':direction,'round_key':'AER219-five-independent-propositions','kind':'diagnostic','stage':'development',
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
