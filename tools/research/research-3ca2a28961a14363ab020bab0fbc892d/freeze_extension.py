"""Freeze sixth capital-feasible AER226 hypothesis before target and return inspection."""
from copy import deepcopy
from pathlib import Path
import json,sys
ROOT=Path.cwd().resolve();RUN='research-3ca2a28961a14363ab020bab0fbc892d';LANE='adaptive_etf_rotation'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN
sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(CODE))
from quant_research.adapters.storage import read_json,write_json
from quant_research.adapters.admission import assess_feasibility
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.core.experiment import Experiment
from provider_v2 import REQUIRED
ref=session.reference
WINDOW={'start':'2021-07-01','end':'2023-12-29'}
COMMON=('609 exposed official sessions 2021-07-01..2023-12-29;50000 CNY empty start. Actual deployed daily44-carrier Base in every normal/cost/delay cohort. '
'Each candidate/control uses the same BaseGross each formation and its own down-only trailing63 full-universe covariance cap; no scale-up or ex-post volatility matching. '
'Every formation is a T-close daily native decision because input statistics and the risk cap can change daily; T+1 native raw open normal5bps and cost20bps, T+2 delay5bps, 100-share lots and minimum5CNY commission. '
'All44 return-library columns finite and all currently active Base plus five mechanism source carriers observed for full63 days, otherwise actual Base target fallback. '
'No first-vintage or exact opening-capacity certification. Original12 target/effective interventions,42 active return days,1pp MDE at80% power, risk/net/stress/PIT/capacity and future confirmation unchanged. '
'Actual event_blocks_v2 target count is independent from filled events and power. Descriptive9-account comparison continues after scientific gate failure if legal and implementable. '
'No outcome-driven coefficient, window or carrier scan; five implemented candidates with complete reviews are the minimum stop.')
DEFS=read_json(CODE/'design-extension.json')
def freeze():
 assert not (ART/'frozen-extension.json').exists()
 source=read_json(ART/'source-check.json');assert source['candidate_returns_computed'] is False
 assert source['window_sessions']==609 and all(v==0 for v in source['selected_return_missing'].values())
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('candidate_design'):
  l.preflight();state=l.status()['state'];m=l.mandate(state)
  assert m['criteria']['activity_definition']=='event_blocks_v2'
  rows=[];history_ref=ref(ART/'history-readback.json')
  for i,d in [(6,DEFS)]:
   item='AER226-'+str(i).zfill(2);folder=REPORT/'candidates'/item;folder.mkdir(parents=True,exist_ok=True)
   plantext='# '+d['name']+'：收益前冻结计划\n\n'+d['hypothesis']+'\n\n'+d['formula']+'\n\n历史应用：'+d['history']+'\n\n可推翻结果：'+d['falsifier']+'\n\n'+COMMON+'\n'
   (folder/'plan.md').write_text(plantext,encoding='utf-8')
   feas=assess_feasibility({'parent_mechanism':d['kind'],'history_refs':[history_ref],
    'source_status':'available','coverage':'565 source bundle members SHA checked; return-library dates and609 exposed cohort sessions; all selected carrier return and quote rows complete.',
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
    p=deepcopy(providers['deployed']);p.update(entrypoint=ref(CODE/'provider_v2.py'),dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')],
      strategy_id='AER226/'+d['kind']+'/fixed_bond/'+role)
    p['config'].update(kind=d['kind'],role=role,risk_returns_ref=source['returns'],observed_ref=source['observed'])
    providers[role]=p
   exp=Experiment(item_id=item,lane=LANE,round_number=226,mechanism=d['name'],hypothesis=d['hypothesis'],falsifier=d['falsifier'],
    formula=d['formula']+' '+COMMON,formula_key='aer226_'+d['kind']+'_fixed_bond_same_risk_v1',
    sources=('retained fund_daily and corporate actions','official trade calendar','dated ETF identity'),
    timing='Asia/Shanghai23:59 formation; trailing observed close only; T+1 first print; current-vintage retrospective.',
    universe='Actual44-carrier Base plus selected159915/159919/511010/511260/518880; no asset permission expansion.',
    comparison=COMMON,historical_delta=d['history'],holding_sessions=1,minimum_effect=.01,
    max_volatility_increment=0.,max_drawdown_increment=0.).to_dict()
   tid='AER226-'+d['kind'].upper()+'-FIXED_BOND-DEVELOPMENT';direction='aer226-'+d['kind']+'-fixed-bond-same-risk'
   plan={'trial_id':tid,'direction_id':direction,'round_key':'task:'+RUN,'kind':'diagnostic','stage':'development',
     'comparison_protocol':'descriptive_comparison_v1','window':WINDOW,'expected':d['hypothesis'],'falsifier':d['falsifier'],
     'resources':{'seconds':1200.,'data_calls':0,'storage_bytes':402653184},
     'memory_application':d['history'],'feasibility':feas,'selection_card':card,'experiment':exp,
     'candidate':providers['information'],'controls':{'matched':providers['matched']},
     'required_instruments':{role:list(REQUIRED[d['kind']][role]) for role in ['information','matched']},
     'data_refs':[ref(folder/'plan.md'),history_ref,ref(ART/'source-check.json'),ref(ART/'source-units-window.json'),ref(ART/'pre-return-capital-failure-05.json'),ref(CODE/'design-extension.json'),
        ref(CODE/'provider_v2.py'),ref(ROOT/'tools/aer_development_evaluation.py'),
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
  write_json(ART/'frozen-extension.json',{'definitions':rows,'common':COMMON,'window':WINDOW,
    'target_or_return_inspected_before_freeze':False,'criteria_activity_definition':m['criteria']['activity_definition'],
    'evaluator_refs':[ref(ROOT/'tools/aer_development_evaluation.py'),ref(ROOT/'tools/aer_a12_decomposition.py')]})
  (REPORT/'plan-extension.md').write_text('# AER226：第06项收益前补充机制'+'\\n\\n'+COMMON+'\\n\\n'+DEFS['hypothesis']+'\\n\\n'+DEFS['formula']+'\\n\\n'+DEFS['history']+'\\n\\n'+DEFS['falsifier']+'\\n',encoding='utf-8')
  print(json.dumps({'frozen':len(rows),'ref':ref(ART/'frozen-extension.json')},ensure_ascii=False))
if __name__=='__main__':freeze()
