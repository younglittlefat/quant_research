"""Freeze five economically distinct AER222 hypotheses before target and return inspection."""
from copy import deepcopy
from pathlib import Path
import json,sys
ROOT=Path.cwd().resolve();RUN='research-47c857de41fc4649acc0af245b2c6426';LANE='adaptive_etf_rotation'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN
sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(CODE))
from quant_research.adapters.storage import read_json,write_json
from quant_research.adapters.admission import assess_feasibility
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.core.experiment import Experiment
from provider import REQUIRED
ref=session.reference
WINDOW={'start':'2021-07-01','end':'2023-12-29'}
COMMON=('609 exposed official sessions 2021-07-01..2023-12-29;50000 CNY empty start. Actual deployed daily44-carrier Base in every normal/cost/delay cohort. '
'Each candidate/control uses the same BaseGross each formation and its own down-only trailing63 full-universe covariance cap; no scale-up or ex-post volatility matching. '
'Every formation is a T-close daily native decision because input statistics and the risk cap can change daily; T+1 native raw open normal5bps and cost20bps, T+2 delay5bps, 100-share lots and minimum5CNY commission. '
'All44 return-library columns finite and all currently active Base plus four source carriers observed for full63 days, otherwise actual Base target fallback. '
'No first-vintage or exact opening-capacity certification. Original12 target/effective interventions,42 active return days,1pp MDE at80% power, risk/net/stress/PIT/capacity and future confirmation unchanged. '
'Actual event_blocks_v2 target count is independent from filled events and power. Descriptive9-account comparison continues after scientific gate failure if legal and implementable. '
'No outcome-driven coefficient, window or carrier scan; five implemented candidates with complete reviews are the minimum stop.')
DEFS=[
 {'kind':'duration_drawdown','name':'国债回撤强度决定现金缓冲','allocation':'existing_improvement',
  'hypothesis':'AER221-03 relative treasury leadership switched bonds but lost to fixed511260 after cost. The unresolved question is whether drawdown severity in the investible duration carrier merits temporary cash protection without predicting a winning bond. Primary claim is lower drawdown at tolerable foregone net return, not alpha.',
  'formula':'From 63 prior close total returns construct 511260 cumulative wealth and its peak drawdown dd<=0. Set 511260 raw share clip(1+dd/(sd63*sqrt(20)),0,1), residual cash; control always 100%511260. Recompute daily, then multiply BaseGross and apply each role independent BaseCov63 down-only cap.',
  'history':'AER221-03 candidate normal2.311%, fixed511260 control2.912%, and candidate lagged control in all three scenarios; strict old control new-buy audit failed but holdings and still-positive targets were real. This candidate changes the economic action from cross-bond momentum rotation to loss-conditioned exposure reduction and tests a risk objective against that same fixed bond, using v2 holding declaration without rewriting old failure.',
  'falsifier':'If drawdown reduction is absent, cost/return concession is excessive, or no true duration-to-cash exits occur, the fixed definition does not improve the duration decision.'},
 {'kind':'breadth_concordance','name':'双权益方向一致性约束股债预算','allocation':'existing_improvement',
  'hypothesis':'AER221-04 amount-weighted up/down participation raised equity losses relative to unweighted breadth. The unresolved issue is whether cross-market agreement, rather than traded amount, can prevent equity exposure on divided advances. Primary claim is net signal increment versus the unweighted parent.',
  'formula':'For each159915 and159919, compute mean sign of 63 daily total returns b1,b2. Candidate159919 raw share max(0,min(b1,b2)); remainder511260. Direct parent control raw equity max(0,(b1+b2)/2); remainder511260. Update daily, BaseGross and independent down-only BaseCov63 cap.',
  'history':'AER221-04 normal1.667% versus unweighted parent2.170%, with extra equity loss and no cost/delay advantage. This definition removes amount weighting and tests a conjunctive two-market confirmation rule against that exact economic parent; it is not a repeat of signed-turnover ranking. Previous failure does not certify the breadth family.',
  'falsifier':'If concordance adds no net gain versus the unweighted parent in normal/cost/delay or simply changes cash/risk without identifiable selective equity decisions, no signal increment is supported.'},
 {'kind':'conditional_gold','name':'权益下行时以黄金替代部分国债','allocation':'independent_exploration',
  'hypothesis':'Gold may hedge an equity selloff while Treasury remains the stable reserve, but persistent gold allocation may be cheaper. Primary claim is a conditional defensive allocation benefit, not direct equity alpha.',
  'formula':'If the 20-session compounded159919 total return through T close is negative, raw 50%518880 gold plus50%511260; otherwise100%511260. Matched control is constant25%gold/75%treasury, a prespecified half-time nominal gold budget. Daily decision, BaseGross and separate down-only BaseCov63 cap.',
  'history':'AER221-02 lost gold profits by raising the trend hurdle; AER221-01 profits came mostly from bonds with smaller gold. This hypothesis uses equity decline as a demand state to choose a gold hedge, rather than weighting gold by its own momentum or downside variance. Known defensive-switch family; exact historical novelty remains unknown under bounded search.',
  'falsifier':'If conditional gold does not beat the static hedge net of costs at comparable risk, or no real gold-on/off occurs, the conditional protection claim fails in this window.'},
 {'kind':'equity_reversal','name':'权益五日下跌后的短期反转持仓','allocation':'independent_exploration',
  'hypothesis':'A broad equity ETF may rebound after a short loss run; delayed opening fills and repeated false dips can destroy the premium. Primary claim is positive net reversal increment versus passive same-carrier exposure.',
  'formula':'If the last five available159919 close total returns compound below zero, raw50%159919+50%511260, otherwise100%511260; matched control constant25%159919+75%511260. Daily formation, BaseGross, independent down-only BaseCov63 cap. No future data or intraday trigger.',
  'history':'AER221-05 calendar equity lost to cost and had large cash disparity; this probes a price reversal trigger with no month position. Earlier momentum/ranking studies are not proof for a five-day mean-reversion allocation; family novelty is not claimed. Static same-carrier mix is the mechanism removal control.',
  'falsifier':'If trading cost or T+2 eliminates the candidate-control net difference, or realized equity entries do not occur, this precise reversal rule is unsupported.'},
 {'kind':'volatility_breakout','name':'波动扩张与正趋势同时出现时增加权益','allocation':'flexible',
  'hypothesis':'A rising volatility episode accompanied by an advancing broad market may represent informative breakout rather than pure danger, but it may simply magnify risk and costs. Primary claim is incremental net reward per added breakout exposure versus a persistent modest equity sleeve.',
  'formula':'Base raw equity159915 share20% and treasury51126080%. Add30 percentage points equity (subtract treasury) only if its last20-session sample volatility exceeds trailing63-session volatility and its 20-session compounded return is positive. Control retains fixed20%equity/80%treasury. Daily, BaseGross and independent down-only BaseCov63 cap.',
  'history':'Earlier AER trend and covariance budgets exist; this rule conditions a prespecified incremental equity sleeve on a joint volatility expansion and positive return, not a volatility-minimizing portfolio. It is a known breakout family variant; no search miss is novelty proof.',
  'falsifier':'If breakout increments do not occur, or incremental return is weaker than fixed exposure after costs and risk, the joint-state trigger lacks support.'}
]
def freeze():
 assert not (ART/'frozen-designs.json').exists()
 source=read_json(ART/'source-check.json');assert source['candidate_returns_computed'] is False
 assert source['window_sessions']==609 and all(v==0 for v in source['selected_return_missing'].values())
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('candidate_design'):
  l.preflight();state=l.status()['state'];m=l.mandate(state)
  assert m['criteria']['activity_definition']=='event_blocks_v2'
  rows=[];history_ref=ref(ART/'history-readback.json')
  for i,d in enumerate(DEFS,1):
   item='AER222-'+str(i).zfill(2);folder=REPORT/'candidates'/item;folder.mkdir(parents=True,exist_ok=True)
   plantext='# '+d['name']+'：收益前冻结计划\n\n'+d['hypothesis']+'\n\n'+d['formula']+'\n\n历史应用：'+d['history']+'\n\n可推翻结果：'+d['falsifier']+'\n\n'+COMMON+'\n'
   (folder/'plan.md').write_text(plantext,encoding='utf-8')
   feas=assess_feasibility({'parent_mechanism':d['kind'],'history_refs':[history_ref],
    'source_status':'available','coverage':'565 source bundle members SHA checked;1222 library dates and609 exposed cohort sessions; all selected carrier return and quote rows complete.',
    'publication_frequency':'Retained formation-close daily ETF prints, but609 source dates are not609 independent economic events.',
    'effective_events':None,'effective_events_unit':'unknown until return-blind target probe; source dates are coverage only',
    'vintage_status':'conditional','question':d['hypothesis'],'decision':'bounded_probe',
    'reason':'Selected price and corporate-action inputs available with actual window/units/time checked; first-vintage and exact opening depth uncertified.',
    'next_step':'Count real target changes under event_blocks_v2, inspect target lots then register only legal descriptive comparisons.'},workspace=ROOT)
   card={'classification':'variant','research_allocation':d['allocation'],'parent_mechanism':d['kind'],
    'mechanism_difference':d['formula'],'history_application':d['history'],'history_refs':[history_ref],
    'data_availability':source,'observations':'609 exposed sessions, actual target and fill events distinct from publication coverage.',
    'matched_controls':d['formula']+' Actual deployed daily Base and the fixed matched role in all three native scenarios.',
    'active_risk_assumptions':'Each role independently capped to actual Base trailing63 predicted covariance variance; realized cash and risk not forcibly matched; return differences cannot be called pure signal effects.',
    'effect_threshold':.01,'power_method':'Original1pp/80% effectiveness; event_blocks_v220-session fixed blocks with>=20 separation; count not independent power.',
    'falsifier':d['falsifier'],'stop_condition':'No adjacent parameter scan after returns; finish all five complete comparisons/reviews or preserve real blocker.'}
   providers={'deployed':deepcopy(m['benchmarks']['deployed'])}
   for role in ['information','matched']:
    p=deepcopy(providers['deployed']);p.update(entrypoint=ref(CODE/'provider.py'),dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')],
      strategy_id='AER222/'+d['kind']+'/'+role)
    p['config'].update(kind=d['kind'],role=role,risk_returns_ref=source['returns'],observed_ref=source['observed'])
    providers[role]=p
   exp=Experiment(item_id=item,lane=LANE,round_number=222,mechanism=d['name'],hypothesis=d['hypothesis'],falsifier=d['falsifier'],
    formula=d['formula']+' '+COMMON,formula_key='aer222_'+d['kind']+'_same_risk_v1',
    sources=('retained fund_daily and corporate actions','official trade calendar','dated ETF identity'),
    timing='Asia/Shanghai23:59 formation; trailing observed close only; T+1 first print; current-vintage retrospective.',
    universe='Actual44-carrier Base plus selected159915/159919/511260/518880; no asset permission expansion.',
    comparison=COMMON,historical_delta=d['history'],holding_sessions=1,minimum_effect=.01,
    max_volatility_increment=0.,max_drawdown_increment=0.).to_dict()
   tid='AER222-'+d['kind'].upper()+'-DEVELOPMENT';direction='aer222-'+d['kind']+'-same-risk'
   plan={'trial_id':tid,'direction_id':direction,'round_key':'task:'+RUN,'kind':'diagnostic','stage':'development',
     'comparison_protocol':'descriptive_comparison_v1','window':WINDOW,'expected':d['hypothesis'],'falsifier':d['falsifier'],
     'resources':{'seconds':1200.,'data_calls':0,'storage_bytes':402653184},
     'memory_application':d['history'],'feasibility':feas,'selection_card':card,'experiment':exp,
     'candidate':providers['information'],'controls':{'matched':providers['matched']},
     'required_instruments':{role:list(REQUIRED[d['kind']][role]) for role in ['information','matched']},
     'data_refs':[ref(folder/'plan.md'),history_ref,ref(ART/'source-check.json'),
        ref(CODE/'provider.py'),ref(ROOT/'tools/aer_development_evaluation.py'),
        ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'tools/closeout.py')],
     'diagnostic_code_ref':ref(Path(__file__)),'diagnostic_question':d['hypothesis']}
   direction_payload={'direction_id':direction,'mechanism':d['hypothesis'],'difference':d['formula'],
     'classification':'variant','scope':{'assets':m['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
     'data_status':'available','first_falsifier':d['falsifier'],
     'priority_reason':'History question and economic control fixed before targets/returns; actual source panel complete.',
     'memory_query':d['kind'],'memory_application':d['history'],'history_refs':[history_ref],'feasibility':feas}
   output=ART/'candidates'/item;output.mkdir(parents=True,exist_ok=True)
   write_json(output/'probe-plan.json',plan);write_json(output/'direction-input.json',direction_payload);write_json(output/'providers.json',providers)
   rows.append({'item_id':item,**d,'trial_id':tid,'probe_plan_ref':ref(output/'probe-plan.json')})
  write_json(ART/'frozen-designs.json',{'definitions':rows,'common':COMMON,'window':WINDOW,
    'target_or_return_inspected_before_freeze':False,'criteria_activity_definition':m['criteria']['activity_definition'],
    'evaluator_refs':[ref(ROOT/'tools/aer_development_evaluation.py'),ref(ROOT/'tools/aer_a12_decomposition.py')]})
  (REPORT/'plan.md').write_text('# AER222：五项收益前冻结机制\n\n'+COMMON+'\n\n'+'\n\n'.join('## '+v['name']+'\n\n'+v['hypothesis']+'\n\n'+v['formula']+'\n\n'+v['history'] for v in DEFS),encoding='utf-8')
  print(json.dumps({'frozen':len(rows),'ref':ref(ART/'frozen-designs.json')},ensure_ascii=False))
if __name__=='__main__':freeze()
