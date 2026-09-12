"""One preregistered commercial petroleum balance study after source106/110."""
from copy import deepcopy
from pathlib import Path
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'artifacts/aer-petroleum-font-repair-input-v1'
MARKET = ROOT/'artifacts/aer-energy-annual-input-v1'
OUT = ROOT/'artifacts/aer-energy-balance-development-v1'
PREP = ROOT/'artifacts/aer-energy-balance-development-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v42'
TEST = ROOT/'artifacts/aer-energy-balance-test-v1'
TRIAL = 'AER-ENERGY-BALANCE-DEVELOPMENT-111'
DIRECTION = 'us-commercial-crude-balance-energy-equity'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); store = CentralStore()
    before = ledger.status(); state = before['state']; original = deepcopy(ledger.mandate(state)); mandate = deepcopy(original)
    assert before == read_json(HISTORY/'source-ready-state.json')
    handoff = ledger.handoff(compact=True)
    assert state['lease'] is None and not handoff['pending_trials'] and handoff['next_round'] == 209
    assert TRIAL not in state['trials'] and DIRECTION not in state['directions'] and not OUT.exists() and not PREP.exists()
    assert state['used']['trials'] == mandate['budget']['trials'] == 110
    assert state['used']['attempts'] == mandate['budget']['attempts'] == 109
    assert mandate['plan_allocation'] == {'engineering': 92, 'research': 18}
    assert handoff['budget_remaining']['storage_bytes'] >= 80*1024**2
    assert file_hash(ROOT/'tools/aer_development_evaluation.py') == read_json(HISTORY/'code-before.json')['evaluator_sha256']
    source_ref = state['trials']['AER-PETROLEUM-FONT-REPAIR-106']['outcome']['evidence_refs'][0]
    market_ref = state['trials']['AER-ENERGY-ANNUAL-INPUT-110']['outcome']['evidence_refs'][0]
    proof = []
    for parent, bundle, names in [
        (SOURCE, source_ref, ['review.json', 'daily-validation.json', 'field-review.json', 'release-current-flows.parquet', 'daily-current-flows.parquet']),
        (MARKET, market_ref, ['review.json', 'market-validation.json', 'rights-review.json', 'base-provider.json', 'return-library44.parquet', 'observed-components44.parquet', 'accounts.json'])]:
        manifest = read_json(store.resolve(bundle['sha256']))
        assert bundle['sha256'] == file_hash(parent/'artifact_bundle.json')
        for name in names:
            obj = manifest['files'][name]
            assert store.resolve(obj['sha256']).read_bytes() == (parent/name).read_bytes()
            proof.append({'bundle_sha256': bundle['sha256'], 'member': name, 'sha256': obj['sha256'], 'nas_bytes_verified': True})
    source = read_json(SOURCE/'review.json'); market = read_json(MARKET/'market-validation.json')
    assert source['source_ready_for_development'] and not source['first_vintage_certified']
    assert source['current_cells_checked'] == 10097 and source['daily_current_cells'] == 45214
    assert market['carriers'] == 44 and market['native_tables_equal'] == 42
    assert all(r['status'] == 'verified' and r['points'] <= 8000 for r in market['permission_receipts'])
    assert read_json(MARKET/'base-provider.json') == mandate['benchmarks']['deployed']
    history = ref(HISTORY/'artifact_bundle.json'); hm = read_json(store.resolve(history['sha256']))
    for name, obj in hm['files'].items(): assert store.resolve(obj['sha256']).read_bytes() == (HISTORY/name).read_bytes()
    test = read_json(TEST/'test-receipt.json'); assert test['returncode'] == 0 and test['passed'] == 3
    # The failed preflight driver is preserved in test-evidence/startup-failure.
    # Unit tests exercise the unchanged provider; they do not validate this ledger driver.
    for name, sha in test['code_hashes'].items():
        if name != 'tools/aer_energy_balance_development.py': assert file_hash(ROOT/name) == sha
    application = read_json(HISTORY/'history-application.json')
    delta = application['memory_application']+' Boundaries: '+' '.join(application['limits'])
    mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['plan_allocation']['research'] += 1
    mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-energy-balance-development.md')
    a = deepcopy(original); b = deepcopy(mandate)
    for x in [a, b]:
        x.pop('requirements_ref'); x['budget'].pop('trials'); x['budget'].pop('attempts'); x['plan_allocation'].pop('research')
    assert a == b
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'input-proofs.json', proof)
    write_json(PREP/'frozen-mandate.json', mandate)
    for name in ['docs/adaptive-etf-energy-balance-development.md', 'docs/adaptive-etf-data-ready-continuation.md',
            'tools/aer_energy_balance_provider.py', 'tools/aer_energy_balance_development.py', 'tests/test_aer_energy_balance.py',
            'tools/aer_development_evaluation.py', 'tools/aer_a12_decomposition.py', 'tools/closeout.py']:
        target = PREP/name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, target)
    shutil.copytree(TEST, PREP/'test-evidence')
    preparation = store.freeze_tree(PREP)
    ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Source106 full original current flows and source110 actual44ETF inputs/6Base42tables passed before history-v42 and one physical commercial-balance hypothesis. Add one research plan/attempt only under standing authorization; preserve all old failures/exposure and all other resource/scientific ceilings.'})
    revised = ledger.status()['state']
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert revised[key] == state[key]
    assert revised['versions'][:-1] == state['versions']
    providers = {'deployed': deepcopy(mandate['benchmarks']['deployed'])}
    for role in ['information', 'fixed_energy']:
        provider = deepcopy(providers['deployed'])
        provider.update(entrypoint=ref(ROOT/'tools/aer_energy_balance_provider.py'), strategy_id='A209/commercial-crude-balance/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        provider['config'].update(role=role, risk_returns_ref=ref(MARKET/'return-library44.parquet'),
            observed_ref=ref(MARKET/'observed-components44.parquet'), petroleum_release_ref=ref(SOURCE/'release-current-flows.parquet'))
        providers[role] = provider
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '美国商业原油库存平衡与中国能源股票现金流配置',
        'difference': delta, 'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 5, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': 'Insufficient implemented activity/power, no net increment beyond fixedenergy or worse risk; local inventory and mixed equity transmission may be unrelated.',
        'priority_reason': 'Source-qualified physical commercial balance and the whole mixedenergy equity carrier precede this finite hypothesis; seasonal, pricing, policy and cashflow countermechanisms are preserved.',
        'memory_query': 'commercial stock', 'memory_application': delta, 'history_refs': [history, source_ref, market_ref]})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'One own-report commercial crude flow test and independent fixedenergy control with unchanged original gates.',
        'next_action': 'Required target and native participation gates, then four frozen development power comparisons.'})
    experiment = Experiment(item_id='A209-01', lane=mandate['lane'], round_number=209, mechanism=DIRECTION,
        hypothesis='Reported US commercial crude draw may indicate current oil-balance tightness and support mixed Chinese energy-equity cashflow expectations beyond fixedenergy exposure. Neither global shortage nor pure oil exposure is identified.',
        falsifier='Insufficient original activity/power, no after-cost increment or worse risk. Seasonal/trade/refinery conditions, prior public pricing, coal weights, integrated margins, domestic policies and discount rates can dominate.',
        formula='Latest admitted own current crude_commercial_stock_change D in kbd;D<0=>energyp1,else0;fixedp.5. Raw=.8Base+.2BaseGross*(p159930+(1-p)511260). Eachrole independentlyCov63downscales<=BaseRisk,gross<=Base,longonly. By23:59China;tieslatestdataweek;age<=21days. MissingD/risk/requiredobservations=>bothBase. T+1firstprint. No cross-edition differences, SPRpolicy,ProductsSupplied,consensus or tunedthresholds.',
        formula_key='a209_own_commercial_crude_flow_v1',
        sources=('retained_EIA_original_current_flows', 'fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal'),
        timing='Original report release date plus next-midnightNewYork conditional bound by23:59Shanghai;tie latestdataweek,21dayfreshness,T+1firstprint. Firstvintage anddelivery unproven.',
        universe='44 source-qualified ETFs; predefined20%gross basket159930.SZ/511260.SH, wholemixedenergy equityfund.',
        comparison='Actual dailyBase and fixedhalfenergy basket; same capital/cost/clock, independent Base exante caps and actual required participation.',
        historical_delta=delta, holding_sessions=5, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [history], 'preparation_ref': preparation, 'history_application': delta,
        'mechanism_difference': experiment.formula,
        'data_availability': {'petroleum_ready_ref': source_ref, 'market_ready_ref': market_ref,
            'market_validation_ref': ref(MARKET/'market-validation.json'), 'daily_validation_ref': ref(SOURCE/'daily-validation.json')},
        'matched_controls': 'Fixedp.5 deletes commercialflow sign;eachrisk cap is independent. Both share source availability. Actual beta,cash,fees and duration need not match.',
        'observations': '609 previously exposed development sessions;weekly balance observations and dailyreweighting are dependent. All firstvintage/productionequivalence boundaries remain.',
        'active_risk_assumptions': read_json(HISTORY/'primary-method-review.json'),
        'required_sleeve_rule': 'Both159930/511260required in bothroles;first-positive50000lot screen, actualbuy/holding and independentnonfallback review.',
        'effect_threshold': .01, 'power_method': 'Original20dayblocks,alpha.05/4,1ppannualMDE,80%power,12interventions/42activedays.',
        'falsifier': experiment.falsifier, 'stop_condition': 'Any originalgatefailure stops fullreturns;no sign,field,lookback,sleeve,capital orfrequency tuning.'}
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development',
        'window': {'start': '2021-07-01', 'end': '2023-12-29'}, 'expected': experiment.hypothesis,
        'falsifier': experiment.falsifier, 'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 80*1024**2},
        'memory_application': delta, 'experiment': experiment.to_dict(), 'candidate': providers['information'],
        'controls': {'fixed_energy': providers['fixed_energy']},
        'required_instruments': {role: ['159930.SZ', '511260.SH'] for role in ['information', 'fixed_energy']},
        'data_refs': [source_ref, market_ref, ref(MARKET/'return-library44.parquet'), ref(MARKET/'observed-components44.parquet'),
            mandate['requirements_ref'], ref(ROOT/'tools/aer_development_evaluation.py'), ref(ROOT/'tools/aer_a12_decomposition.py'), ref(ROOT/'tools/closeout.py')],
        'selection_card': selection, 'diagnostic_code_ref': ref(__file__)}
    ledger.plan(plan); OUT.mkdir()
    shutil.copytree(HISTORY, OUT/'provenance/history'); shutil.copytree(PREP, OUT/'provenance/preparation')
    write_json(OUT/'budget-preservation.json', {'before': state['used'], 'after_revision': revised['used'],
        'budget_delta': {'trials': 1, 'attempts': 1}, 'plan_allocation': mandate['plan_allocation'],
        'other_budget_fields_unchanged': True, 'history_and_preparation_bytes_included': True})
    write_json(OUT/'selection.json', selection); write_json(OUT/'experiment.json', experiment.to_dict())
    write_json(OUT/'design.json', {'plan': plan, 'providers': providers, 'mandate': mandate})
    result, bundle, development, review = evaluate(ledger, ROOT, OUT, mandate, providers, plan, 'fixed_energy')
    summary = {'result': result, 'development_metrics': development, 'development_review': review,
        'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-energy-balance-development.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'result': result, 'development_metrics': development, 'evidence_ref': bundle}, ensure_ascii=False), flush=True)


if __name__ == '__main__': main()
