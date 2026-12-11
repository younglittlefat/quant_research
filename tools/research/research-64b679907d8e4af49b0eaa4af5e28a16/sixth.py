"""A separate frozen sixth definition, after preserving the fifth implementation failure."""
from copy import deepcopy
from pathlib import Path
import sys,json
import numpy as np
import pandas as pd
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json,Snapshot
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes import aer_actual
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate
from provider_minvar import generate,CARRIERS
RUN='research-64b679907d8e4af49b0eaa4af5e28a16';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN
ITEM='AER220-06';TID='AER220-MINIMUM_VARIANCE-DEVELOPMENT';FOLDER=ART/'candidates'/ITEM;ref=session.reference
D={'item_id':ITEM,'trial_id':TID,'kind':'minimum_variance','name':'独立长仓最小方差配置','allocation':'additional_exploration',
 'hypothesis':'Given identical four-asset long-only fully allocated raw budgets, using cross-covariances may avoid redundant risk compared with diagonal-covariance minimum variance. This estimates risk only and does not forecast returns; fees/round lots may erase any continuous-weight advantage.',
 'formula':'First ready63-observation date and every20th cohort session: minimize w^T Cov63 w subject to w>=0,sum(w)=1 on159915/159919/511260/518880. Enumerate15 nonempty supports, solve S^-1*1 normalized; skip submatrix condition number>1e12 or solve failure/nonpositive denominator; reject weight<-1e-12, clip remaining tiny negative weights and renormalize. Single corners always included. Variance ties within1e-14 choose lexicographically smallest support tuple. Matched is diagonal-covariance GMV, normalized1/sample_variance63. Multiply current BaseGross; both scale down to min(fullCov variance(Base),candidate_raw,matched_raw). No Base asset-weight blend. Risk/long-only/calendar/execution engine unchanged; unavailable full44-dimensional covariance or needed observations falls back to Base. Between20-session selection points retain allocation proportions but rescale daily. No parameter, covariance estimator, return forecast or asset search.',
 'history':'Appended after five exposed comparisons because AER220-05 failed its economic three-class implementation. It is not05 with a repaired weight or instrument. Exact minimum_variance/minimum variance center searches and local scoped search did not locate an exact prior registered formula, but missing AER104/105 and lexical limits preclude novelty. Read I29-D01/D04 risk/defensive mix, I146/I147 pool-gating formulas, five-round C01..C15 and D01..D15 rank selectors; none is this simplex GMV-versus-diagonal-GMV definition. Classify known portfolio-risk variant, not new economic discovery.'}
COMMON=('609 exposed sessions2021-07-01..2023-12-29;50000CNY empty start;actual44-carrier Base retained. Normal5bps/T+1,cost20bps/T+1,delay5bps/T+2,100-share lots,min commission5CNY. Actual63-day warmup and Base-dependent gross/risk cap remain. Four assets are optimization choices, NOT four required simultaneous legs;511260 duration anchor is declared necessary in BOTH candidate and diagonal-GMV control and must have post-warmup buy fills/positive holdings in each scenario, not just inherited warmup. A single-asset GMV corner is allowed and must be called concentration, not balanced diversification. Original12/42/1pp80% gates and all qualification retained. No returns have been computed for this new definition at freeze; prior five outcomes remain exposed. No post-return tuning.')

def freeze():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);m=l.mandate(l.status()['state'])
    assert not (ART/'expanded-designs.json').exists();FOLDER.mkdir(parents=True);folder=REPORT/'candidates'/ITEM;folder.mkdir(parents=True)
    history={'classification':'variant','history_application':D['history'],'query_refs':[ref(ART/'history'/name) for name in ['query-8-minimum-variance.json','query-9-minimum-variance-space.json']],
      'prior_history_refs':[ref(REPORT/'history-screen.json')],'prior_exposure':[x['trial_id'] for x in read_json(ART/'frozen-designs.json')['definitions']],
      'reason':'Fifth three-class economic mechanism was unimplemented after warmup; add a different risk-only optimization question without changing original task, capital, risk, files or candidate identities.'}
    write_json(REPORT/'sixth-history-screen.json',history)
    (folder/'plan.md').write_text('# '+D['name']+'：第六候选冻结计划\n\n'+D['hypothesis']+'\n\n'+D['formula']+'\n\n'+COMMON+'\n\n'+D['history']+'\n',encoding='utf-8')
    providers={'deployed':deepcopy(m['benchmarks']['deployed'])};source=read_json(ART/'source-check.json')
    for role in ['information','matched']:
        p=deepcopy(providers['deployed']);p.update(entrypoint=ref(CODE/'provider_minvar.py'),dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')],strategy_id='AER220/minimum_variance/'+role)
        p['config'].update(role=role,kind='minimum_variance',risk_returns_ref=source['returns'],observed_ref=source['observed']);providers[role]=p
    old=read_json(ART/'candidates/AER220-01/plan-input.json');plan=deepcopy(old)
    falsifier='No joint return/risk improvement versus actual Base and diagonal-GMV, or insufficient original activity/power, or missing necessary duration-anchor implementation. Retain every account/review and do not tune.'
    plan.update(trial_id=TID,direction_id='aer220-minimum-variance',expected=D['hypothesis'],falsifier=falsifier,memory_application=D['history'],diagnostic_question=D['hypothesis'],diagnostic_code_ref=ref(Path(__file__)),candidate=providers['information'],controls={'matched':providers['matched']},required_instruments={'information':['511260.SH'],'matched':['511260.SH']})
    plan['selection_card'].update(parent_mechanism='minimum_variance',research_allocation='additional_exploration',mechanism_difference=D['formula'],history_application=D['history'],history_refs=[ref(REPORT/'sixth-history-screen.json')],matched_controls=COMMON,falsifier=falsifier)
    plan['feasibility'].update(parent_mechanism='minimum_variance',history_refs=[ref(REPORT/'sixth-history-screen.json')],question=D['hypothesis'],reason='Same verified source window; freeze formula then screen actual duration target against100-share units before economic registration. Key leg is explicitly mandatory; source dates are not interventions.')
    plan['experiment']=Experiment(item_id=ITEM,lane='adaptive_etf_rotation',round_number=220,mechanism=D['name'],hypothesis=D['hypothesis'],falsifier=falsifier,formula=D['formula']+' '+COMMON,formula_key='aer220_long_only_gmv_v1',sources=('retained fund_daily and corporate actions','official trade calendar','dated ETF identity'),timing='Formation T close; T+1/T+2 native first print. Current-vintage retrospective.',universe='Four explicit permitted optional optimizer choices;511260 duration anchor mandatory; unchanged44 actual Base carriers.',comparison=COMMON,historical_delta=D['history'],holding_sessions=1,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.).to_dict()
    plan['data_refs']=[ref(p) for p in [folder/'plan.md',REPORT/'sixth-history-screen.json',ART/'source-check.json',ART/'input-window-audit.json',CODE/'provider_minvar.py',CODE/'test_minvar.py',ROOT/'tools/aer_development_evaluation.py',ROOT/'tools/aer_a12_decomposition.py',ROOT/'tools/closeout.py']]
    direction=deepcopy(read_json(ART/'candidates/AER220-01/direction-input.json'));direction.update(direction_id=plan['direction_id'],mechanism=D['hypothesis'],difference=D['formula'],memory_query='minimum_variance',memory_application=D['history'],history_refs=[ref(REPORT/'sixth-history-screen.json')],feasibility=plan['feasibility'],first_falsifier=falsifier)
    write_json(FOLDER/'plan-input.json',plan);write_json(FOLDER/'providers.json',providers);write_json(FOLDER/'direction-input.json',direction)
    designs=read_json(ART/'frozen-designs.json');designs['definitions'].append({**D,'plan_ref':ref(FOLDER/'plan-input.json')});designs['expansion_reason']='Fifth mechanism unimplemented; sixth added after preserving prior exposure, original frozen-designs remains byte-identical.'
    write_json(ART/'expanded-designs.json',designs)
    session.prepare_session(l,resume=True,round_scope='Same AER220 round. Preserve first five exposed comparisons and all reviews. AER220-05 three-class mechanism failed actual duration implementation and is excluded from five economically testable deliveries; append distinct sixth long-only GMV with mandatory511260 post-warmup participation and diagonal-GMV control. Complete six descriptive comparisons/reviews, at least five economically implemented definitions, archive/readback before closeout. No capital/risk/parameter relaxation.')
    print(json.dumps({'frozen_sixth':ref(FOLDER/'plan-input.json')}))

def precheck():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);m=l.mandate(l.status()['state']);source=read_json(ART/'source-check.json')
    with session.session_scope(l) as timer,timer.stage('sixth_actual_target_capital_precheck'),Snapshot.reuse_scope():
        l.preflight();plan=read_json(FOLDER/'plan-input.json');base=aer_actual.prepare({'workspace':ROOT,'config':m['benchmarks']['deployed']['config'],'window':plan['window'],'constraints':m['constraints'],'execution':m['execution']})
        r=pd.read_parquet(source['returns']['path']).set_index('trade_date');r.index=pd.to_datetime(r.index);seen=pd.read_parquet(source['observed']['path']).set_index('trade_date');seen.index=pd.to_datetime(seen.index)
        targets,receipt=generate(base['targets'],r,seen);rows={};ready=receipt.loc[receipt.risk_ready,'formation_date']
        for role,target in targets.items():
            prices=base['adapter'].quotes['close'].loc[ready,'511260.SH'];budgets=50000*target.loc[ready,'511260.SH'];lots=np.floor((budgets-5)/(prices*100)).astype(int)
            assert (lots>=1).all(),'necessary post-warmup duration anchor cannot fund100 shares'
            assert set(target.columns[target.gt(0).any()])<=set(m['constraints']['assets'])
            rows[role]={'minimum_511260_initial_capital_lots':int(lots.min()),'minimum_511260_target_weight':float(target.loc[ready,'511260.SH'].min()),'maximum_511260_target_weight':float(target.loc[ready,'511260.SH'].max()),'ready_dates':len(ready),'first_ready':str(ready.iloc[0]),'mean_gross':float(target.sum(axis=1).mean()),'mean_raw_allocations':{c:float(receipt[role+'_raw_carrier_'+c].mean()) for c in CARRIERS}}
        assert not targets['information'].equals(targets['matched'])
        write_json(REPORT/'candidates'/ITEM/'pre-execution-capital.json',{'run_id':RUN,'trial_id':TID,'plan_ref':ref(FOLDER/'plan-input.json'),'candidate_returns_computed':False,'rows':rows,'scope':'At each ready date use fixed initial50000 CNY and observable close, subtract5 fee, floor100-share lots; necessary only. Actual next-open prices, realized NAV and fills still checked after run. Both roles require511260 post-warmup; other optimizer coordinates may round to zero without implying four-asset diversification.'})
        print(json.dumps(rows,ensure_ascii=False))

def run():
    assert read_json(REPORT/'candidates'/ITEM/'pre-execution-capital.json')['candidate_returns_computed'] is False
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    with session.session_scope(l) as timer,timer.stage('development_evaluation'):
        l.preflight();state=l.status()['state'];plan=read_json(FOLDER/'plan-input.json');direction=read_json(FOLDER/'direction-input.json')
        if TID not in state['trials']:
            l.direction(direction);l.decide({'mode':'focused','direction_id':direction['direction_id'],'reason':'A distinct frozen sixth economic definition after fifth implementation failure, with explicit mandatory duration screen.','next_action':'Complete native nine-role comparison and review, then check post-warmup anchor.'});l.plan(plan)
        state=l.status()['state'];trial=state['trials'][TID];assert all(trial[k]==v for k,v in plan.items());out=FOLDER/'evaluation';out.mkdir()
        with Snapshot.reuse_scope():result,bundle,development,review=evaluate(l,ROOT,out,l.mandate(state),read_json(FOLDER/'providers.json'),trial,'matched')
        write_json(FOLDER/'evaluation-receipt.json',{'trial_id':TID,'result_ref':ref(out/'result.json'),'bundle':bundle,'metrics_ref':ref(out/'development-metrics.json'),'review_ref':ref(out/'development-review.json')})
        session.record_delivery(l,item_id=ITEM,trial_id=TID,classification='variant',status='completed',result_ref=ref(out/'result.json'))
        print(json.dumps({'trial_id':TID,'accounts':result['development_accounts'],'status':result['status'],'bundle':bundle},ensure_ascii=False))

if __name__=='__main__':globals()[sys.argv[1]]()
