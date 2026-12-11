"""Use existing AER plan/claim/evaluate/finish for the five frozen propositions."""
from copy import deepcopy
from pathlib import Path
import json
import sys

ROOT=Path.cwd().resolve();RUN='research-b6082933c3a34069906a2dc5988c3ced';LANE='adaptive_etf_rotation'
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
 {'kind':'downside_budget','name':'下行损失预算替代对称风险预算','allocation':'existing_improvement',
 'hypothesis':'The strong AER220 diagonal-risk control penalizes upside and downside variability alike. Inverse loss-second-moment weights may preserve defensive compounding while reducing capital assigned to asymmetric loss risk; may collapse into the same bond position after round lots.',
 'formula':'At first ready day and every20th cohort session, four-carrier information raw weights normalize1/mean63(min(r,0)^2); matched normalize1/sampleVar63(r). Both multiply current BaseGross and independently scale only down to BaseCov63 variance. No cross-covariance optimizer or fitted return estimate.',
 'history':'AER220-06 lost to its diagonal1/variance control in all scenarios; use that simpler allocation as direct strong parent. Five-round D02 ranks downside deviation into a Base overlay, and I36-B05 adds a small residual-trend-minus-semivariance sleeve. This instead changes the risk penalty within a standalone capital budget. It does not reopen the failed full-covariance optimizer or retune63. Known downside-risk variant; optional equity/gold rounding may leave bond dominance.'},
 {'kind':'bond_hurdle','name':'以可投资国债收益为门槛的趋势配置','allocation':'existing_improvement',
 'hypothesis':'A positive absolute trend can still underperform the investible duration alternative. Admit risk carriers only when trailing return beats the bond, retaining bond as the opportunity-cost anchor; this can overconcentrate duration when rates reverse.',
 'formula':'First ready day/every20th cohort session, four-carrier information selects159915/159919/518880 only if sum63(log(1+r_i)) exceeds511260;511260 always eligible. Normalize selected1/sd63. Matched selects any of four with positive sum63 log return then normalizes1/sd63, cash if none. Both multiply BaseGross and independently downscale to BaseCov63 ceiling.',
 'history':'AER220-04 positive-trend portfolio had a small historical clue, but below1pp and failed delayed Base comparison. The zero hurdle ignored an investible alternative. Read I146/I147 pool/rank gates and I193 broad allocation contracts: their multi-horizon/252-row price controls, residual rules and credit duration residuals are not this63-day four-carrier opportunity-cost allocation. This is known relative/absolute momentum family, not a new discovery or window rescue.'},
 {'kind':'duration_rotation','name':'国债载体相对趋势轮动','allocation':'independent_exploration',
 'hypothesis':'Persistent changes in the interest-rate environment may make relative total-return leadership between511010 and511260 useful; switching costs and rate reversal can make a single stable bond stronger.',
 'formula':'First ready day/every20th cohort session, choose max sum63 log total return among511010 and511260; ties ascending code. Allocate BaseGross to winner, independently downscaled to BaseCov63. Necessary strong control uses only511260 at same gross/risk cap; no synthetic bond index or theoretical buy-hold exception.',
 'history':'I29-D04 inverse-volatility mixes two defensive ETFs and its risk-sleeve context differs; the new rule predicts relative leadership and can fully switch the carrier. I193-B03 uses credit-minus-duration return and different credit carriers, not two treasury ETFs. Known relative-strength family, independent of Base asset selection; bounded exact query misses do not prove novelty.'},
 {'kind':'participation_budget','name':'成交方向参与驱动股债预算','allocation':'independent_exploration',
 'hypothesis':'A broad equity advance supported by more trading participation may warrant more equity risk than a sequence of equally weighted up days. Signed turnover is a demand-pressure proxy, not investor net flows; noisy participation can add turnover without information.',
 'formula':'At first ready day/every20th session, for each159915/159919 compute sum63(amount*sign(total_return))/sum63(amount); average the two balances d. Equity weight=max(0,d) in159919, remainder511260. Matched replaces each amount-weighted balance by mean63(sign(r)); same transform and carriers. Both raw budgets multiply BaseGross and independently downscale to BaseCov63.',
 'history':'Five-round B01/B02 rank each carrier by signed volume or up/down turnover; I36-A02 and I146-A04 use downside diffusion or trend breadth with extra gates. Here pooled participation sets a complete two-asset capital budget, with unweighted directional breadth as direct mechanism-removal control. This is a known volume/breadth variant at portfolio level, not new data or retuned old ranking.'},
 {'kind':'calendar_allocation','name':'月末月初日历股债配置','allocation':'flexible',
 'hypothesis':'Regular month-boundary investment demand may make equity exposure around a known calendar state more productive than distributing the same nominal monthly allocation through time. This hypothesis can fail because timing is absent, delayed execution misses it, or switching consumes it; no actual flow source is claimed.',
 'formula':'After63-day risk readiness, information raw equity159919=1 on formation dates in the first3 or last1 official trading sessions of each month, otherwise511260=1. Matched always holds159919 at4/21 and511260 at17/21, a prespecified nominal duty-cycle control. Both multiply BaseGross and independently downscale to BaseCov63; target at T close executes T+1/T+2, so this is formation-calendar timing rather than pure month-end-to-close return harvesting.',
 'history':'Exact turn-of-month lookup found no indexed original but coverage is bounded. I125-D03 suppresses an option-event parent near expiry, with option DTM inputs and unrelated calendar null; it is not this public month-boundary allocation. The75 price/volume/risk/conditional forecasts lack this calendar formula. Known calendar-anomaly family; no global novelty claim, no month/weekday scan.'}
]
COMMON=('Exposed609-session2021-07-01..2023-12-29 cohort;50000CNY empty start;real daily44-carrier Base unchanged. '
 'All new portfolios replace Base asset composition but retain BaseGross and mandated trailing63 covariance risk ceiling. '
 'Each candidate/control is independently scaled down to min(1,sqrt(BaseVariance/rawVariance)); no cross-role min-variance matching and no scale-up. This preserves economic design budgets but does not force equal realized risk/gross/cash. '
 'The old220 direct-parent formulas are evaluated here under this independent ceiling, so previous jointly scaled account numbers need not reproduce; they remain historical evidence, not silently weakened references. '
 'All44 return-library columns must be finite for covariance, all active Base and required signal carriers must have63 observed rows; missing readiness means both roles fallback to actual Base. '
 'Initial63-observation readiness and actual first rule date must be recorded. Every target date is a daily native signal formation because the risk cap updates daily even when allocation proportions update every20th session. '
 'T-close23:59; ordinary5bps/T+1,cost20bps/T+1,delay5bps/T+2;100-share lots,min5CNY commission,raw opening and capacity audits unchanged. '
 'Mandatory implementation legs:511260 for first two;both bonds for duration candidate and511260 for its control;159919+511260 for participation and calendar roles. '
 'Other risk-allocation carriers are optional opportunities, not a promised equal-weight or all-asset-hold strategy. Actual new-rule buys/holdings must be checked excluding Base warmup. '
 'Original12 actual interventions,42 active days,1ppMDE80%power and all provenance/capacity/future gates unchanged; full legal descriptive9-role comparison required even if qualification fails. '
 'Stop after at least5 distinct economically implemented comparisons/all reviews/NAS closeout, or retain incomplete with real blocker. Failed implementation cannot count; no return-driven parameter searches.')

def freeze():
    l=MySQLResearchLedger(LANE,workspace=ROOT)
    assert not (ART/'frozen-designs.json').exists()
    assert read_json(ART/'source-check.json')['candidate_returns_computed'] is False
    history_files=sorted((ART/'history').glob('*.json'))
    history={'classification':'variant','coverage':'Fifteen exact central queries; previous_completed_task results and economic reports actually restored by SHA, including control clarification; earlier five-round75 formulas/I29/I36/I125/I146/I147/I193 original MySQL bodies read. Some old NAS digests absent but original inline MySQL bodies recovered. Bounded lexical searches and known older gaps prevent global novelty.',
       'queries':[ref(p) for p in history_files if p.name.startswith('query')],
       'originals':[ref(p) for p in history_files if p.name.startswith(('original','AER220','predecessor'))],
       'selected':[{'name':v['name'],'kind':v['kind'],'history_application':v['history']} for v in DEFINITIONS],
       'not_reused':'No covariance-optimizer sweep, class-budget repair, smoothing length, reversal window, Amihud or overnight ranking copy; I193 equal-risk solver is already historical, so not proposed as new flexible item.'}
    write_json(REPORT/'history-screen.json',history)
    scope='AER221 one round:2 existing improvements (loss-only diagonal budget;investible bond hurdle),2 independent portfolios (relative treasury leadership;pooled signed participation),1 flexible calendar allocation. At least5 different implemented native comparisons and100% reviews, Base plus necessary strong control in all3 scenarios. Prior exposure retained; seek mechanism evidence and only original-qualified promotion, no preset winner. Complete first review before next candidate; close only after NAS readback.'
    session.prepare_session(l,resume=True,round_scope=scope)
    with session.session_scope(l) as timer,timer.stage('candidate_design'):
        l.preflight();m=l.mandate(l.status()['state'])
        rows=[]
        for i,d in enumerate(DEFINITIONS,1):
            item='AER221-'+str(i).zfill(2);folder=REPORT/'candidates'/item;folder.mkdir(parents=True,exist_ok=True)
            design='# '+d['name']+'：冻结计划\n\n'+d['hypothesis']+'\n\n'+d['formula']+'\n\n'+COMMON+'\n\n历史关系（variant）：'+d['history']+'\n\n原数据、时点、风险、功效和未来确认门槛不变；活动不足仍按新协议做合法描述性比较。未满足5个完整候选不得结案。\n'
            (folder/'plan.md').write_text(design,encoding='utf-8')
            feasibility=assess_feasibility({'parent_mechanism':d['kind'],'history_refs':[ref(REPORT/'history-screen.json')],
              'source_status':'available','coverage':'565 retained market files SHA verified;1222 dates;609 development sessions;dated ETF metadata and official calendar.',
              'publication_frequency':'Formation-close retained daily market prints;609 observations are not609 independent interventions.',
              'effective_events':None,'effective_events_unit':'unknown before bounded target probe;source609 dates are only coverage','vintage_status':'conditional','question':d['hypothesis'],'decision':'bounded_probe',
              'reason':'All frozen daily inputs and carriers exist before design. No first-vintage/opening-depth certification; original gates evaluated separately.',
              'next_step':'Bounded return-blind target probe then record true target events; only afterwards admit legal descriptive comparison with unchanged original gates.'},workspace=ROOT)
            selection={'classification':'variant','research_allocation':d['allocation'],'parent_mechanism':d['kind'],'mechanism_difference':d['formula'],
              'history_application':d['history'],'history_refs':[ref(REPORT/'history-screen.json')],
              'data_availability':read_json(ART/'source-check.json'),'observations':'609 exposed daily observations; count true targets/fills/active days separately.',
              'matched_controls':COMMON,'active_risk_assumptions':'Independent down-only BaseCov63 ceiling and gross<=Base;nominal or actual risk not forcibly matched;actual exposure/cash and opportunity cost reviewed.',
              'effect_threshold':.01,'power_method':'Original effectiveness:20-session blocks,alpha .05/4,MDE1pp annual,target power.8; original12/42 thresholds.',
              'falsifier':'No net improvement versus true Base and information control under original risk/cost conditions, or insufficient original activity/power; retain legal descriptive returns either way.',
              'stop_condition':'No adjacent parameter/window/carrier scan after returns; after all five full comparisons and all reviews, conclude no replacement unless original qualification supports further fixed evaluation.'}
            providers={'deployed':deepcopy(m['benchmarks']['deployed'])}
            for role in ['information','matched']:
                p=deepcopy(providers['deployed']);p.update(entrypoint=ref(CODE/'provider.py'),dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')],
                    strategy_id='AER221/'+d['kind']+'/'+role)
                p['config'].update(kind=d['kind'],role=role,risk_returns_ref=read_json(ART/'source-check.json')['returns'],observed_ref=read_json(ART/'source-check.json')['observed'])
                providers[role]=p
            experiment=Experiment(item_id=item,lane=LANE,round_number=221,mechanism=d['name'],hypothesis=d['hypothesis'],falsifier=selection['falsifier'],
              formula=d['formula']+' '+COMMON,formula_key='aer221_'+d['kind']+'_same_risk_v1',sources=('retained fund_daily and corporate actions','official trade calendar','dated ETF identity'),
              timing='Asia/Shanghai23:59 formation;trailing observed data only;T+1 first print;current-vintage retrospective.',universe='Actual44-carrier Base retained; candidate carriers159915/159919/511010/511260/518880 according to exact design; no scope expansion.',
              comparison=COMMON,historical_delta=d['history'],holding_sessions=1,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.).to_dict()
            trial_id='AER221-'+d['kind'].upper()+'-DEVELOPMENT';direction='aer221-'+d['kind']+'-same-risk'
            plan={'trial_id':trial_id,'direction_id':direction,'round_key':'task:'+RUN,'kind':'diagnostic','stage':'development',
              'comparison_protocol':'descriptive_comparison_v1','window':WINDOW,'expected':d['hypothesis'],'falsifier':selection['falsifier'],
              'resources':{'seconds':1200.,'data_calls':0,'storage_bytes':402653184},'memory_application':d['history'],'feasibility':feasibility,
              'selection_card':selection,'experiment':experiment,'candidate':providers['information'],'controls':{'matched':providers['matched']},
              'required_instruments':{role:(['511260.SH'] if d['kind']=='duration_rotation' and role=='matched' else __import__('provider').REQUIRED[d['kind']]) for role in ['information','matched']},'data_refs':[ref(folder/'plan.md'),ref(REPORT/'history-screen.json'),ref(ART/'source-check.json'),ref(ART/'input-window-audit.json'),
                ref(CODE/'provider.py'),ref(ROOT/'tools/aer_development_evaluation.py'),ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'tools/closeout.py')],
              'diagnostic_code_ref':ref(Path(__file__)),'diagnostic_question':d['hypothesis']}
            direction_input={'direction_id':direction,'mechanism':d['hypothesis'],'difference':d['formula'],'classification':'variant',
               'scope':{'assets':m['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'available',
               'first_falsifier':selection['falsifier'],'priority_reason':'Distinct economic definition after original history review;available dated market inputs and matched controls.',
               'memory_query':d['kind'],'memory_application':d['history'],'history_refs':[ref(REPORT/'history-screen.json')],'feasibility':feasibility}
            output=ART/'candidates'/item;output.mkdir(parents=True,exist_ok=True)
            write_json(output/'probe-plan.json',plan);write_json(output/'direction-input.json',direction_input);write_json(output/'providers.json',providers)
            rows.append({'item_id':item,**d,'trial_id':trial_id,'probe_plan_ref':ref(output/'probe-plan.json')})
        write_json(ART/'frozen-designs.json',{'definitions':rows,'common':COMMON,'window':WINDOW,'targets_or_returns_observed':False})
        (REPORT/'plan.md').write_text('# AER221：收益前计划\n\n'+scope+'\n\n'+COMMON+'\n\n'+'\n\n'.join('## '+v['name']+'\n\n'+v['hypothesis']+'\n\n'+v['formula']+'\n\n'+v['history'] for v in DEFINITIONS),encoding='utf-8')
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
