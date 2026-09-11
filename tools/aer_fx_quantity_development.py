"""One preregistered FX quantity study after source53 completes all inputs."""
from copy import deepcopy
import json
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref

ROOT=Path(__file__).resolve().parents[1]
READY=ROOT/'artifacts/aer-ready-base-v3'
OBSERVED=ROOT/'artifacts/aer-day-night-data-v1'
QUANTITIES=ROOT/'artifacts/aer-foreign-currency-source-v2'
OUT=ROOT/'artifacts/aer-fx-quantity-development-v1'
TRIAL='AER-FX-QUANTITY-DEVELOPMENT-54'
DIRECTION='foreign-currency-net-borrowing-equity-geography'


def main():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    state=ledger.status()['state'];original=deepcopy(ledger.mandate(state));m=deepcopy(original)
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    source=read_json(QUANTITIES/'result.json')
    assert source['source_ready_for_development'] and not source['missing_months'] and source['required_months']==62
    assert {'loan_change','deposit_change'}<=set(source['source_qualified_fields'])
    assert read_json(READY/'result.json')['candidate_design_allowed']
    assert read_json(OBSERVED/'result.json')['candidate_design_allowed']
    assert state['used']['trials']==53 and m['budget']['trials']==56
    assert m['plan_allocation']=={'engineering':41,'research':15}
    m['requirements_ref']=ref(ROOT/'docs/adaptive-etf-fx-quantity-development.md')
    assert {k:v for k,v in m.items() if k!='requirements_ref'}=={k:v for k,v in original.items() if k!='requirements_ref'}
    ledger.revise({'mandate':m,'reason':'Bind A203 source-ready FX bank-quantity study; all capital, execution, criteria, resources and old usage preserved.',
        'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    revised=ledger.status()['state']
    for key in ['used','trials','exposures','confirmations','rounds']:assert state[key]==revised[key]
    history=CentralStore().freeze_tree(ROOT/'artifacts/aer-history-v20')
    providers={'deployed':deepcopy(m['benchmarks']['deployed'])}
    for role in ['information','fixed_geography']:
        provider=deepcopy(providers['deployed'])
        provider.update(entrypoint=ref(ROOT/'tools/aer_fx_quantity_provider.py'),strategy_id='A203/fx-bank-quantity/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        provider['config'].update(role=role,risk_returns_ref=ref(READY/'legacy-return-library.parquet'),
            observed_ref=ref(OBSERVED/'observed_components.parquet'),fx_quantity_ref=ref(QUANTITIES/'release_based_fx_quantities.parquet'))
        providers[role]=provider
    delta=('New PBOC bank foreign-currency quantity information, not I98/I130 FX-price/rate stress or I194-R08/A196 currency translation. '
        'A201 RMB credit maturity and A202 fiscal deposits/tenor remain separate failed definitions. '
        'Net foreign-currency borrowing contraction can represent debt repayment or deposit accumulation; nonbanks, multiple currencies, seasonal trade and valuation/revision effects prevent a pure corporate capital-outflow or dollar-funding identity. '
        'Only bounded exact-history distinction is claimed;10 older external document gaps remain. I87/R12 calendars stay closed.')
    ledger.direction({'direction_id':DIRECTION,'mechanism':'外币银行净借款数量变化与人民币投资者的中美权益配置',
        'difference':delta,'scope':{'assets':m['constraints']['assets'],'holding_sessions':20,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'Insufficient implemented interventions/power, no after-cost incremental gain beyond fixed geography, or worsened realized risk.',
        'priority_reason':'Source53 completed63 original releases/62 monthly quantities before design; both predefined ETFs already source-qualified.',
        'memory_query':'外币','memory_application':delta})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'One source-qualified quantity hypothesis with fixed geography deletion control and unchanged admission rules.',
        'next_action':'Check target activity and required-instrument capital first, then native participation and original development gates.'})
    experiment=Experiment(item_id='A203-01',lane=m['lane'],round_number=ledger.handoff()['next_round'],
        mechanism='foreign-currency-net-borrowing-equity-geography',
        hypothesis='Contraction of published onshore bank net foreign-currency borrowing may contain RMB-exposure information that improves China/US equity allocation beyond a fixed-geography mix.',
        falsifier='Too little implemented activity/power, no after-cost gain beyond fixed geography or worsened risk; FX expectations may already be priced, and quantities may reflect seasonality, nonbanks or debt-risk relief.',
        formula='Latest3adjacentpublishedmonth sumN=loan_change-deposit_change. N<0/ >0/ ==0 gives US p1/0/.5;controlp.5. Raw=.8Base+.2BaseGross*(p513500+(1-p)510300). CommonCov63 downscale to minimumBase/twoRaw risk;gross<=Base,longonly. Firsteligible/ordinal%20/selectedsourceexpiry update;dailyBase/riskrecompute. Latestreleaseage<=62days,3months+63observationsneeded;missing=>Base. 23:59formation,T+1firstprint.',
        formula_key='a203_fx_bank_quantity_geography_v1',
        sources=('official_PBOC_foreign_currency_loan_deposit_release','fund_daily','fund_div','sourced_share_actions','official_trade_cal'),
        timing='Original publication available_at by23:59 Asia/Shanghai;20session source update,62calendar-day latest-release freshness;next-session first tradable print.',
        universe='43 source-qualified ETFs; predefined20% gross basket of510300.SH and513500.SH only.',
        comparison='Actual daily deployed Base and fixed p=.5 geography;same capital/cost/timing,common exante risk cap and explicit necessary instrument participation.',
        historical_delta=delta,holding_sessions=20,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.)
    selection={'history_refs':[history,ref(ROOT/'artifacts/aer-history-v19/artifact_bundle.json')],
        'history_application':delta,'mechanism_difference':experiment.formula,
        'data_availability':{'etf_ready_ref':ref(READY/'artifact_bundle.json'),'quantity_ready_ref':ref(QUANTITIES/'artifact_bundle.json'),
            'observed_ref':ref(OBSERVED/'artifact_bundle.json'),'permission_ref':ref(READY/'permission-receipts.json')},
        'matched_controls':'Same20% gross China/US basket, fixed US half removes net-quantity sign. Shared risk ceiling is not equal realized country beta, holdings or cash.',
        'observations':'609 exposed development sessions;three-month source overlap and repeated daily signals are not independent monthly experiments.',
        'active_risk_assumptions':'Bank quantities do not identify total capital flows;common scaling,foreign equity beta,FX translation and QDII premium can explain performance.',
        'required_sleeve_rule':'Both510300/513500 explicitly required for both roles;first-positive close/50000 lot check before accounts,buy fills/positiveholdings before summaries.',
        'effect_threshold':.01,'power_method':'Original20-day blocks,alpha.05/4,1ppannual MDE,80%power.',
        'falsifier':experiment.falsifier,'stop_condition':'Any original gate failure stops full returns;no sign,sleeve,funding,geography or frequency tuning.'}
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'development',
        'window':{'start':'2021-07-01','end':'2023-12-29'},
        'expected':'Quantity-based currency-exposure information might improve cross-country allocation;lags,country beta or costs may dominate.',
        'falsifier':experiment.falsifier,'resources':{'seconds':600.,'data_calls':0,'storage_bytes':33554432},
        'memory_application':delta,'experiment':experiment.to_dict(),'candidate':providers['information'],
        'controls':{'fixed_geography':providers['fixed_geography']},
        'required_instruments':{role:['510300.SH','513500.SH'] for role in ['information','fixed_geography']},
        'data_refs':[ref(QUANTITIES/'artifact_bundle.json'),ref(READY/'legacy-return-library.parquet'),ref(OBSERVED/'artifact_bundle.json'),
            m['requirements_ref'],ref(ROOT/'tools/aer_development_evaluation.py'),ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'tools/closeout.py')],
        'selection_card':selection,'diagnostic_code_ref':ref(__file__)}
    ledger.plan(plan);OUT.mkdir()
    write_json(OUT/'budget-preservation.json',{'before':state['used'],'after_revision':revised['used'],'budget_unchanged':m['budget']==original['budget'],'plan_allocation':m['plan_allocation']})
    write_json(OUT/'selection.json',selection);write_json(OUT/'experiment.json',experiment.to_dict())
    write_json(OUT/'design.json',{'plan':plan,'providers':providers,'mandate':m})
    result,bundle,development,review=evaluate(ledger,ROOT,OUT,m,providers,plan,'fixed_geography')
    write_json(ROOT/'reports/aer-fx-quantity-development.json',{'result':result,'development_metrics':development,'development_review':review,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)})
    print(json.dumps({'result':result,'development_metrics':development,'evidence_ref':bundle},ensure_ascii=False))


if __name__=='__main__':main()
