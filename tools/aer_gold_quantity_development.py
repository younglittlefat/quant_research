"""One preregistered stock-quantity study, after source73 input completion."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref

ROOT=Path(__file__).resolve().parents[1]
READY=ROOT/'artifacts/aer-ready-base-v3'
OBSERVED=ROOT/'artifacts/aer-day-night-data-v1'
QUANTITIES=ROOT/'artifacts/aer-gold-monthly-completion-v1'
OUT=ROOT/'artifacts/aer-gold-quantity-development-v1'
PREP=ROOT/'artifacts/aer-gold-quantity-preparation-v1'
HISTORY=ROOT/'artifacts/aer-history-v27'
TRIAL='AER-GOLD-QUANTITY-DEVELOPMENT-74'
DIRECTION='official-gold-stock-reserve-preference'


def main():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    before=ledger.status();state=before['state'];original=deepcopy(ledger.mandate(state));m=deepcopy(original)
    assert before==read_json(HISTORY/'lane-before.json')
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists() and not PREP.exists()
    assert DIRECTION not in state['directions']
    source=read_json(QUANTITIES/'review.json')
    assert source['source_ready_for_development'] and source['verified_months']==62 and source['base_daily_prefixes']==1222
    assert not source['first_vintage_certified'] and source['tushare_permission_ceiling']==8000
    assert {'gold_stock_10000_oz','adjacent_month_stock_change_10000_oz','conditional_available_at'}<=set(source['source_qualified_fields'])
    assert read_json(READY/'result.json')['candidate_design_allowed']
    assert read_json(OBSERVED/'result.json')['candidate_design_allowed']
    assert state['used']['trials']==73 and m['budget']['trials']==73
    assert m['plan_allocation']=={'engineering':59,'research':14}
    assert m['budget']['attempts']-state['used']['attempts']==1
    input_proofs=[]
    for parent,names in [(QUANTITIES,['review.json','release_based_gold_quantities.parquet','daily-known-input.parquet']),
                         (READY,['result.json','legacy-return-library.parquet','permission-receipts.json']),
                         (OBSERVED,['result.json','observed_components.parquet'])]:
        bundle_path=parent/'artifact_bundle.json';manifest=read_json(store.resolve(file_hash(bundle_path)))
        for name in names:
            obj=manifest['files'][name]
            assert file_hash(parent/name)==obj['sha256'] and store.resolve(obj['sha256']).read_bytes()==(parent/name).read_bytes()
            input_proofs.append({'bundle_sha256':file_hash(bundle_path),'member':name,'sha256':obj['sha256'],'nas_bytes_verified':True})
    history=store.freeze_tree(HISTORY)
    m['budget']['trials']+=1;m['plan_allocation']['research']+=1
    m['requirements_ref']=ref(ROOT/'docs/adaptive-etf-gold-quantity-development.md')
    a=deepcopy(original);b=deepcopy(m)
    for x in [a,b]:x.pop('requirements_ref');x['budget'].pop('trials');x['plan_allocation'].pop('research')
    assert a==b
    PREP.mkdir();write_json(PREP/'lane-before.json',before)
    write_json(PREP/'input-proofs.json',input_proofs)
    write_json(PREP/'frozen-mandate.json',m)
    for name in ['docs/adaptive-etf-gold-quantity-development.md','docs/adaptive-etf-data-ready-continuation.md',
                 'tools/aer_gold_quantity_provider.py','tools/aer_gold_quantity_development.py','tests/test_aer_gold_quantity.py',
                 'tools/aer_development_evaluation.py','tools/aer_a12_decomposition.py','tools/closeout.py']:
        dest=PREP/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,dest)
    write_json(PREP/'test-receipt.json',{'tests':'tests/test_aer_gold_quantity.py','result':'3 passed in1.92s',
        'command':'python -B -m pytest tests/test_aer_gold_quantity.py -q -p no:cacheprovider',
        'scope':'In-memory engineering fixtures: signal deletion, future prefix and individual risk cap; no research qualification.'})
    preparation=store.freeze_tree(PREP)
    ledger.revise({'mandate':m,'reason':'Source73 completed all conditional gold inputs and exact history was reviewed; add only one research plan using the existing attempt balance. Preserve all other resources, old failures, exposure, capital, execution and scientific criteria.',
        'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    revised=ledger.status()['state']
    for key in ['used','trials','exposures','confirmations','rounds']:assert state[key]==revised[key]
    providers={'deployed':deepcopy(m['benchmarks']['deployed'])}
    for role in ['information','fixed_gold']:
        provider=deepcopy(providers['deployed'])
        provider.update(entrypoint=ref(ROOT/'tools/aer_gold_quantity_provider.py'),strategy_id='A205/gold-reserve-stock/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        provider['config'].update(role=role,risk_returns_ref=ref(READY/'legacy-return-library.parquet'),
            observed_ref=ref(OBSERVED/'observed_components.parquet'),gold_quantity_ref=ref(QUANTITIES/'release_based_gold_quantities.parquet'))
        providers[role]=provider
    delta=read_json(HISTORY/'history-application.json')['difference']
    delta+=' Bounded lexical history has10 missing external documents and truncated gold matches; no full-novelty claim. Retained monthly stock differences are not net purchases or immutable first releases.'
    ledger.direction({'direction_id':DIRECTION,'mechanism':'官方黄金存量增加所透露的储备组合偏好与黄金／国债配置',
        'difference':delta,'scope':{'assets':m['constraints']['assets'],'holding_sessions':20,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'Too little implemented activity/power, no after-cost improvement beyond fixed gold, or worsened realized risk.',
        'priority_reason':'Source73 supplied62 monthly observations and1222 complete conditional daily reads before design; both carriers already qualified.',
        'memory_query':'黄金','memory_application':delta})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'One source-ready reserve-stock information hypothesis and a true fixed-gold deletion control, with unchanged original gates.',
        'next_action':'Apply target activity, required-capital and native participation gates, then the original four development power comparisons.'})
    experiment=Experiment(item_id='A205-01',lane=m['lane'],round_number=ledger.handoff(compact=True)['next_round'],
        mechanism=DIRECTION,
        hypothesis='Latest reported official gold-stock increase may reveal persistent reserve-portfolio demand that improves subsequent gold/nominal-CNY-government-bond allocation beyond fixed gold exposure.',
        falsifier='Insufficient implemented activity or power, no after-cost increment beyond fixed gold or worse realized risk; prior pricing, gold beta, duration, currency conversion and costs may dominate.',
        formula='Latestknownmonth D=Q-Qprev in10000oz;D>0=>goldp1,elsep0;controlp.5. Raw=.8Base+.2BaseGross*(p518880+(1-p)511260). Eachrole individually Cov63 downscales<=BaseRisk,gross<=Base,longonly;control risk never consumes information p. Firsteligible/ordinal%20/selectedsourceexpiry reads;latestpublicationage<=62days. Missingrisk/carrier/finiteadjacentquantity=>Base. 23:59formation,T+1firstprint.',
        formula_key='a205_reported_gold_stock_preference_v1',
        sources=('retained_monthly_gold_reserve_publications','fund_daily','fund_div','sourced_share_actions','official_trade_cal'),
        timing='Retained report own publication by23:59 Asia/Shanghai;20session reads and62calendar-day freshness;next-session first tradable print. Not certified immutable first vintage.',
        universe='43 source-qualified ETFs; predefined20% gross basket of518880.SH and511260.SH.',
        comparison='Actual deployed daily Base and fixed gold half; same capital,cost,timing and individual Base exante-risk caps; explicit necessary native participation.',
        historical_delta=delta,holding_sessions=20,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.)
    selection={'history_refs':[history],'preparation_ref':preparation,'history_application':delta,
        'mechanism_difference':experiment.formula,
        'data_availability':{'etf_ready_ref':ref(READY/'artifact_bundle.json'),'quantity_ready_ref':ref(QUANTITIES/'artifact_bundle.json'),
            'observed_ref':ref(OBSERVED/'artifact_bundle.json'),'permission_ref':ref(READY/'permission-receipts.json')},
        'matched_controls':'Fixed p.5 deletes quantity sign; each role separately capped at Base risk. Shared data availability only; realized gold beta,duration and cash need not match.',
        'observations':'609 exposed development sessions; repeated monthly states and rebalance dates are not independent experiments.',
        'active_risk_assumptions':'Official quantities do not identify trades or causal demand; gold beta,duration,currency conversion and publication lags can explain outcomes.',
        'required_sleeve_rule':'Both518880/511260 required for bothroles;first-positive close/50000 lot screen before accounts,buyfills/positiveholdings before stats;financial review checks active mechanism dates.',
        'effect_threshold':.01,'power_method':'Original20-day blocks,alpha.05/4,1ppannual MDE,80%power,12interventions/42activedays.',
        'falsifier':experiment.falsifier,'stop_condition':'Any original gate failure stops full returns; no sign,sleeve,funding,tenor,month or frequency tuning.'}
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'development',
        'window':{'start':'2021-07-01','end':'2023-12-29'},
        'expected':'Reserve-portfolio quantity information may improve gold/bond allocation; slow release, gold beta or costs may erase the increment.',
        'falsifier':experiment.falsifier,'resources':{'seconds':600.,'data_calls':0,'storage_bytes':33554432},
        'memory_application':delta,'experiment':experiment.to_dict(),'candidate':providers['information'],
        'controls':{'fixed_gold':providers['fixed_gold']},
        'required_instruments':{role:['518880.SH','511260.SH'] for role in ['information','fixed_gold']},
        'data_refs':[ref(QUANTITIES/'artifact_bundle.json'),ref(READY/'legacy-return-library.parquet'),ref(OBSERVED/'artifact_bundle.json'),
            m['requirements_ref'],ref(ROOT/'tools/aer_development_evaluation.py'),ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'tools/closeout.py')],
        'selection_card':selection,'diagnostic_code_ref':ref(__file__)}
    ledger.plan(plan);OUT.mkdir()
    write_json(OUT/'budget-preservation.json',{'before':state['used'],'after_revision':revised['used'],
        'only_budget_change':{'trials':[73,74]},'plan_allocation':m['plan_allocation'],'other_budget_fields_unchanged':True})
    write_json(OUT/'selection.json',selection);write_json(OUT/'experiment.json',experiment.to_dict())
    write_json(OUT/'design.json',{'plan':plan,'providers':providers,'mandate':m})
    result,bundle,development,review=evaluate(ledger,ROOT,OUT,m,providers,plan,'fixed_gold')
    write_json(ROOT/'reports/aer-gold-quantity-development.json',{'result':result,'development_metrics':development,
        'development_review':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)})
    print(json.dumps({'result':result,'development_metrics':development,'evidence_ref':bundle},ensure_ascii=False))


if __name__=='__main__':main()
