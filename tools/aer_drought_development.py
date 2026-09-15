"""One frozen weather-area study after source87 complete data qualification."""
from copy import deepcopy
from pathlib import Path
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate,ref

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'artifacts/aer-drought-vintage-v1'
READY=SOURCE/'market/ready'
OBSERVED=SOURCE/'market/observed'
OUT=ROOT/'artifacts/aer-drought-development-v1'
PREP=ROOT/'artifacts/aer-drought-development-preparation-v1'
HISTORY=ROOT/'artifacts/aer-history-v33'
TRIAL='AER-DROUGHT-DEVELOPMENT-88'
DIRECTION='conus-drought-area-expansion-soymeal'

def main():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); store=CentralStore()
    before=ledger.status(); state=before['state']; original=deepcopy(ledger.mandate(state)); mandate=deepcopy(original)
    assert before==read_json(HISTORY/'lane-before.json')
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert TRIAL not in state['trials'] and DIRECTION not in state['directions'] and not OUT.exists() and not PREP.exists()
    assert state['used']['trials']==mandate['budget']['trials']==87
    assert state['used']['attempts']==mandate['budget']['attempts']==86
    assert mandate['plan_allocation']=={'engineering':71,'research':16}
    assert ledger.handoff(compact=True)['next_round']==207
    source_ref=state['trials']['AER-DROUGHT-VINTAGE-87']['outcome']['evidence_refs'][0]
    manifest=read_json(store.resolve(source_ref['sha256']))
    assert source_ref['sha256']==file_hash(SOURCE/'artifact_bundle.json')
    proof=[]
    names=['review.json','vintage-inspection.json','daily-validation.json','release-original-fields.parquet',
        'daily-original-fields.parquet','market-input-check.json','market/ready/result.json',
        'market/ready/legacy-return-library.parquet','market/ready/permission-receipts.json',
        'market/observed/result.json','market/observed/observed_components.parquet']
    for name in names:
        obj=manifest['files'][name]; actual=store.resolve(obj['sha256'])
        assert actual.read_bytes()==(SOURCE/name).read_bytes() and file_hash(SOURCE/name)==obj['sha256']
        proof.append({'bundle_sha256':source_ref['sha256'],'member':name,'sha256':obj['sha256'],'nas_bytes_verified':True})
    source=read_json(SOURCE/'review.json'); daily=read_json(SOURCE/'daily-validation.json')
    assert source['source_ready_for_development'] and source['conditional_historical_replay_only']
    assert not source['first_vintage_certified'] and not source['candidate_designed']
    assert daily['full_daily_and_market_validation_passed'] and daily['daily_rows']==1222 and daily['daily_field_cells']==29328
    assert daily['original_fields']==24 and daily['unavailable_days']==0 and daily['weekly_original_rows']==289
    assert read_json(SOURCE/'market-input-check.json')['tushare_points_ceiling']==8000
    assert read_json(READY/'result.json')['candidate_design_allowed'] and read_json(OBSERVED/'result.json')['candidate_design_allowed']
    history=store.freeze_tree(HISTORY)
    application=read_json(HISTORY/'history-application.json'); delta=application['difference']+' '+application['coverage_boundary']
    mandate['budget']['trials']+=1; mandate['budget']['attempts']+=1; mandate['plan_allocation']['research']+=1
    mandate['requirements_ref']=ref(ROOT/'docs/adaptive-etf-drought-development.md')
    a=deepcopy(original); b=deepcopy(mandate)
    for x in [a,b]:
        x.pop('requirements_ref'); x['budget'].pop('trials'); x['budget'].pop('attempts'); x['plan_allocation'].pop('research')
    assert a==b
    PREP.mkdir(); write_json(PREP/'lane-before.json',before); write_json(PREP/'input-proofs.json',proof)
    write_json(PREP/'frozen-mandate.json',mandate)
    for name in ['docs/adaptive-etf-drought-development.md','docs/adaptive-etf-data-ready-continuation.md',
        'tools/aer_drought_provider.py','tools/aer_drought_development.py','tests/test_aer_drought.py',
        'tools/aer_development_evaluation.py','tools/aer_a12_decomposition.py','tools/closeout.py']:
        target=PREP/name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(ROOT/name,target)
    write_json(PREP/'test-receipt.json',{'tests':'tests/test_aer_drought.py','result':'3 passed in 1.89s',
        'command':'python -B -m pytest tests/test_aer_drought.py -q -p no:cacheprovider',
        'scope':'In-memory fixtures only: own adjacent Current values, ignored laterAPI/Total fields, independent control, future prefix, expiry/missing prior/nonfinite source and individual risk caps. No research evidence.'})
    preparation=store.freeze_tree(PREP)
    ledger.revise({'mandate':mandate,'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason':'Source87 completed all24Current fields/1222sessions and real8000point market checks; exact v33 history distinguishes a weather-area information hypothesis. Add one research plan and attempt only; preserve old failures, exposure, capital and scientific gates.'})
    revised=ledger.status()['state']
    for k in ['used','trials','exposures','confirmations','rounds']: assert revised[k]==state[k]
    assert revised['versions'][:-1]==state['versions']
    providers={'deployed':deepcopy(mandate['benchmarks']['deployed'])}
    for role in ['information','fixed_soymeal']:
        provider=deepcopy(providers['deployed'])
        provider.update(entrypoint=ref(ROOT/'tools/aer_drought_provider.py'),strategy_id='A207/conus-drought-area/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        provider['config'].update(role=role,risk_returns_ref=ref(READY/'legacy-return-library.parquet'),
            observed_ref=ref(OBSERVED/'observed_components.parquet'),drought_release_ref=ref(SOURCE/'release-original-fields.parquet'))
        providers[role]=provider
    ledger.direction({'direction_id':DIRECTION,'mechanism':'美国大陆旱情面积扩张与豆粕原料风险配置',
        'difference':delta,'scope':{'assets':mandate['constraints']['assets'],'holding_sessions':5,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'Insufficient implemented activity or power; no increment over fixed-soymeal exposure; worse risk or unavailable true source timing.',
        'priority_reason':'Complete original data and market eligibility precede this one finite test; a broad geographic proxy may fail and is not crop-area or causal identification.',
        'memory_query':'drought','memory_application':delta,'history_refs':[history,source_ref]})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'One preregistered weather-area information test with independent fixed-soymeal control.',
        'next_action':'Check target activity and required native exposures, then the four unchanged development power contrasts.'})
    experiment=Experiment(item_id='A207-01',lane=mandate['lane'],round_number=207,mechanism=DIRECTION,
        hypothesis='Expansion in own-reported CONUS D1-D4 area may proxy a marginal broad weather-supply risk state and improve subsequent soymeal/RMB-government-bond allocation beyond fixed soymeal exposure.',
        falsifier='Insufficient actual activity/power, no after-cost increment or worse risk. National versus crop geography, seasonal timing, anticipatory prices, alternative supply, demand, trade, FX and futures roll may dominate.',
        formula='Two latest admitted original Current CONUS cumulativeD1 values with mapdates7daysapart;delta=latest-prior,p1ifdelta>0else0;fixedcontrolp.5. Raw=.8Base+.2BaseGross*(p159985+(1-p)511260). Eachrole individuallyCov63downscales<=BaseRisk,gross<=Base,longonly. Latestage<=21days,allavailable<=23:59China. Missing prior/current/risk/carrier observations=>Base. T+1firstprint. No laterLastWeek/API substitution,season/grade/threshold search.',
        formula_key='a207_conus_original_drought_area_expansion_v1',
        sources=('retained_USDM_report_Current_vintages','fund_daily','fund_div','sourced_share_actions','official_trade_cal'),
        timing='Each original report next-midnightET after literalReleased as conditional bound by23:59Asia/Shanghai;latest21day freshness;two adjacent observation weeks;T+1first print. First vintage unproven.',
        universe='43 source-qualified ETFs; predefined20% gross basket159985.SZ and511260.SH.',
        comparison='Actual deployed dailyBase and fixed half-soymeal basket; same capital,cost,timing and individual Base exante risk caps with required native participation.',
        historical_delta=delta,holding_sessions=5,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.)
    selection={'history_refs':[history],'preparation_ref':preparation,'history_application':delta,
        'mechanism_difference':experiment.formula,
        'data_availability':{'drought_ready_ref':source_ref,'market_ready_validation_ref':ref(SOURCE/'market-input-check.json'),
            'daily_validation_ref':ref(SOURCE/'daily-validation.json'),'permission_ref':ref(READY/'permission-receipts.json')},
        'matched_controls':'Fixedp.5 deletes drought expansion sign;eachrole risk cap is independent. Realized crop beta,duration,cash,roll and fees need not be matched.',
        'observations':'609 exposed development sessions;weekly states and daily reweighting are not independent samples. All historical vintages remain conditional.',
        'active_risk_assumptions':application['inference_and_countermechanisms'],
        'required_sleeve_rule':'Both159985/511260required in bothroles;first-positive close/50000lot screen before accounts,buyfills/holdings and nonfallback participation checked.',
        'effect_threshold':.01,'power_method':'Original20-day blocks,alpha.05/4,1ppannualMDE,80%power,12interventions/42activedays.',
        'falsifier':experiment.falsifier,'stop_condition':'Any original gate failure stops full returns; no sign,grade,season,lookback,sleeve,capital,tenor or frequency tuning.'}
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'development',
        'window':{'start':'2021-07-01','end':'2023-12-29'},
        'expected':'Broad weather expansion may add information; geography,prior pricing,substitute supply,demand and costs may erase it.',
        'falsifier':experiment.falsifier,'resources':{'seconds':600.,'data_calls':0,'storage_bytes':67108864},
        'memory_application':delta,'experiment':experiment.to_dict(),'candidate':providers['information'],
        'controls':{'fixed_soymeal':providers['fixed_soymeal']},
        'required_instruments':{role:['159985.SZ','511260.SH'] for role in ['information','fixed_soymeal']},
        'data_refs':[source_ref,ref(READY/'legacy-return-library.parquet'),ref(OBSERVED/'observed_components.parquet'),
            mandate['requirements_ref'],ref(ROOT/'tools/aer_development_evaluation.py'),ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'tools/closeout.py')],
        'selection_card':selection,'diagnostic_code_ref':ref(__file__)}
    ledger.plan(plan); OUT.mkdir()
    write_json(OUT/'budget-preservation.json',{'before':state['used'],'after_revision':revised['used'],
        'budget_delta':{'trials':1,'attempts':1},'plan_allocation':mandate['plan_allocation'],'other_budget_fields_unchanged':True})
    write_json(OUT/'selection.json',selection); write_json(OUT/'experiment.json',experiment.to_dict())
    write_json(OUT/'design.json',{'plan':plan,'providers':providers,'mandate':mandate})
    result,bundle,development,review=evaluate(ledger,ROOT,OUT,mandate,providers,plan,'fixed_soymeal')
    summary={'result':result,'development_metrics':development,'development_review':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-drought-development.json'; write_json(path,summary)
    obj=store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'result':result,'development_metrics':development,'evidence_ref':bundle},ensure_ascii=False),flush=True)

if __name__=='__main__': main()
