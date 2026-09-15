"""Register one fiscal-cash proxy hypothesis after original deposit-source admission."""
from copy import deepcopy
import json
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref

ROOT = Path(__file__).resolve().parents[1]
READY = ROOT / 'artifacts/aer-ready-base-v3'
OBSERVED = ROOT / 'artifacts/aer-day-night-data-v1'
DEPOSITS = ROOT / 'artifacts/aer-deposit-composition-source-v1'
OUT = ROOT / 'artifacts/aer-fiscal-maturity-development-v1'
TRIAL = 'AER-FISCAL-MATURITY-DEVELOPMENT-51'
DIRECTION = 'fiscal-cash-accumulation-maturity-exposure'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']; original = deepcopy(ledger.mandate(state)); m = deepcopy(original)
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    source = read_json(DEPOSITS / 'result.json')
    assert source['source_ready_for_development'] and not source['missing_monthly_changes']
    assert 'fiscal_deposit' in source['source_qualified_fields']
    assert read_json(READY / 'result.json')['candidate_design_allowed']
    assert read_json(OBSERVED / 'result.json')['candidate_design_allowed']
    assert state['used']['trials'] == 50 and m['budget']['trials'] == 52
    assert m['plan_allocation'] == {'engineering': 39, 'research': 13}
    m['requirements_ref'] = ref(ROOT / 'docs/adaptive-etf-fiscal-maturity-development.md')
    assert {k: v for k, v in m.items() if k != 'requirements_ref'} == {k: v for k, v in original.items() if k != 'requirements_ref'}
    ledger.revise({'mandate': m, 'reason': 'Bind source-ready A202 requirements; all criteria, execution, constraints, budget and previous consumption unchanged.',
                   'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md')})
    revised = ledger.status()['state']
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert state[key] == revised[key], key
    history = CentralStore().freeze_tree(ROOT / 'artifacts/aer-history-v17')
    providers = {'deployed': deepcopy(m['benchmarks']['deployed'])}
    for role in ['information', 'fixed_duration']:
        p = deepcopy(providers['deployed'])
        p.update(entrypoint=ref(ROOT / 'tools/aer_fiscal_maturity_provider.py'), strategy_id='A202/fiscal-maturity/' + role,
                 dependencies=[ref(ROOT / 'src/quant_research/lanes/aer_actual.py')])
        p['config'].update(role=role, risk_returns_ref=ref(READY / 'legacy-return-library.parquet'),
            observed_ref=ref(OBSERVED / 'observed_components.parquet'),
            deposit_source_ref=ref(DEPOSITS / 'release_based_monthly_changes.parquet'))
        providers[role] = p
    delta = ('New original fiscal-deposit flow proxy applied only to existing Base government-bond maturity exposure. '
        'A201 loan-maturity, I95/I124 money aggregates, I135 bank-stock deposit franchises and A196-01 SHIBOR slope are related but different definitions. '
        'I194-H05 curve roll-down/holdings-duration source failure remains; no carry or key-rate duration estimate is computed. '
        'Fiscal deposits are broader than PBOC government deposits and not a reserve-injection identity. '
        'Seasonality, monetary offset, weak demand, release lag and static duration/cash exposure are alternative explanations; no causal or global-novelty claim.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '财政资金积累的流动性代理与国债期限持有风险', 'difference': delta,
        'scope': {'assets': m['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': 'Insufficient interventions/power, no after-cost gain beyond fixed duration mix, or worse realized risk.',
        'priority_reason': 'Source50 completed all62 deposit flow changes before design; both government-bond carriers already admitted in43 ETF universe.',
        'memory_query': '财政; fiscal; tax receipts; 国债期限', 'memory_application': delta})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'One source-ready fiscal accumulation hypothesis, fixed deleted-information maturity mix and unchanged gates.',
                   'next_action': 'Run necessary target activity then, only if admitted, six native development accounts and original power tests.'})
    e = Experiment(item_id='A202-01', lane=m['lane'], round_number=ledger.handoff()['next_round'],
        mechanism='fiscal-cash-accumulation-maturity-exposure',
        hypothesis='Published fiscal-deposit accumulation may proxy financing pressure useful for maturity exposure in the existing Base government-bond sleeve beyond a fixed shorter-maturity allocation.',
        falsifier='Too few interventions, insufficient power, no after-cost information gain or worsened risk; proxy measurement, seasonality and policy offsets may defeat the effect.',
        formula='Latest fiscal deposit monthly change positive/negative/zero=>information p1/0/.5;deleted-information control p.5. Raw=b; transfer .5*b[511260]*p from511260 to511010. Common scale-down to minimum Cov63 risk of Base/two raw roles;gross<=Base. Source available by23:59 and<=62calendar days old,63observed risk days required. Read first eligible/ordinal%20==0/selected-source expiry;otherwise retain signal but recomputeBase/risk daily. Missing=>exactBase. T+1first-print.',
        formula_key='a202_fiscal_accumulation_maturity_v1',
        sources=('official_PBOC_deposit_composition_release', 'fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal'),
        timing='Original published values and chronological cumulative differences only; formation23:59 Asia/Shanghai,20-session updates,62-calendar-day source expiry and next-session first tradable print.',
        universe='43 source-qualified ETF carriers; existing511260.SH sleeve can partly move to511010.SH.',
        comparison='Actual daily deployed Base and fixed p=.5 maturity control; same capital/cost/timing and common exante risk cap.',
        historical_delta=delta, holding_sessions=20, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [history, ref(ROOT / 'artifacts/aer-history-v16/artifact_bundle.json')],
        'history_application': delta, 'mechanism_difference': e.formula,
        'data_availability': {'etf_ready_ref': ref(READY / 'artifact_bundle.json'), 'deposit_ready_ref': ref(DEPOSITS / 'artifact_bundle.json'),
            'observed_ref': ref(OBSERVED / 'artifact_bundle.json'), 'permission_ref': ref(READY / 'permission-receipts.json')},
        'matched_controls': 'Identical half-of-existing-bond sleeve; fixed p=.5 removes current fiscal sign. Common risk/capital does not imply equal realized duration, holdings or cash.',
        'observations': '609 exposed development sessions; one monthly source is not multiplied into independent daily or carrier observations.',
        'active_risk_assumptions': 'Fiscal-deposit proxy can mismeasure reserve changes and be priced before publication; benchmark tenor not a measured key-rate duration.',
        'effect_threshold': .01, 'power_method': 'Original20-day blocks,alpha.05/4,1ppannual MDE,80%power.',
        'falsifier': e.falsifier, 'stop_condition': 'Any original target/native gate failure stops full returns; no sign, sleeve, tenor or frequency retuning.'}
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development',
        'window': {'start': '2021-07-01', 'end': '2023-12-29'},
        'expected': 'An imperfect fiscal-cash proxy might avoid long-bond funding-pressure losses; publication lag, seasonality and minimum fees may dominate.',
        'falsifier': e.falsifier, 'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 33554432},
        'memory_application': delta, 'experiment': e.to_dict(), 'candidate': providers['information'],
        'controls': {'fixed_duration': providers['fixed_duration']},
        'data_refs': [ref(DEPOSITS / 'artifact_bundle.json'), ref(READY / 'legacy-return-library.parquet'), ref(OBSERVED / 'artifact_bundle.json'),
            m['requirements_ref'], ref(ROOT / 'tools/aer_development_evaluation.py'),
            ref(ROOT / 'tools/aer_a12_decomposition.py'), ref(ROOT / 'tools/closeout.py')],
        'selection_card': selection, 'diagnostic_code_ref': ref(__file__)}
    ledger.plan(plan); OUT.mkdir()
    write_json(OUT / 'budget-preservation.json', {'before': state['used'], 'after_revision': revised['used'],
        'budget_unchanged': m['budget'] == original['budget'], 'plan_allocation': m['plan_allocation']})
    write_json(OUT / 'selection.json', selection); write_json(OUT / 'experiment.json', e.to_dict())
    write_json(OUT / 'design.json', {'plan': plan, 'providers': providers, 'mandate': m})
    result, bundle, development, review = evaluate(ledger, ROOT, OUT, m, providers, plan, 'fixed_duration')
    write_json(ROOT / 'reports/aer-fiscal-maturity-development.json', {'result': result, 'development_metrics': development,
        'development_review': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)})
    print(json.dumps({'result': result, 'development_metrics': development, 'evidence_ref': bundle}, ensure_ascii=False))


if __name__ == '__main__':
    main()
