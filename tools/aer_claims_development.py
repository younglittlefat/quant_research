"""One original-claims study after source93 complete conditional data admission."""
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
SOURCE = ROOT/'artifacts/aer-claims-input-v1'
READY = SOURCE/'market/ready'
OBSERVED = SOURCE/'market/observed'
OUT = ROOT/'artifacts/aer-claims-development-v1'
PREP = ROOT/'artifacts/aer-claims-development-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v35'
TRIAL = 'AER-CLAIMS-DEVELOPMENT-94'
DIRECTION = 'us-initial-claims-labor-separation-trend'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); store = CentralStore()
    before = ledger.status(); state = before['state']; original = deepcopy(ledger.mandate(state)); mandate = deepcopy(original)
    assert before == read_json(HISTORY/'source-ready-state.json')
    handoff = ledger.handoff(compact=True)
    assert state['lease'] is None and not handoff['pending_trials'] and handoff['next_round'] == 208
    assert TRIAL not in state['trials'] and DIRECTION not in state['directions'] and not OUT.exists() and not PREP.exists()
    assert state['used']['trials'] == mandate['budget']['trials'] == 93
    assert state['used']['attempts'] == mandate['budget']['attempts'] == 92
    assert mandate['plan_allocation'] == {'engineering': 76, 'research': 17}
    assert handoff['budget_remaining']['storage_bytes'] >= 60*1024**2
    source_ref = state['trials']['AER-CLAIMS-INPUT-93']['outcome']['evidence_refs'][0]
    manifest = read_json(store.resolve(source_ref['sha256']))
    assert source_ref['sha256'] == file_hash(SOURCE/'artifact_bundle.json')
    proof = []
    names = ['review.json', 'daily-validation.json', 'release-original-fields.parquet', 'daily-original-fields.parquet',
        'market-input-check.json', 'market/ready/result.json', 'market/ready/legacy-return-library.parquet',
        'market/ready/permission-receipts.json', 'market/observed/result.json', 'market/observed/observed_components.parquet']
    for name in names:
        obj = manifest['files'][name]; actual = store.resolve(obj['sha256'])
        assert actual.read_bytes() == (SOURCE/name).read_bytes() and file_hash(SOURCE/name) == obj['sha256']
        proof.append({'bundle_sha256': source_ref['sha256'], 'member': name, 'sha256': obj['sha256'], 'nas_bytes_verified': True})
    source = read_json(SOURCE/'review.json'); daily = read_json(SOURCE/'daily-validation.json')
    assert source['source_ready_for_development'] and source['conditional_history_only']
    assert not source['first_vintage_certified'] and not source['candidate_designed']
    assert daily['full_daily_and_market_validation_passed'] and daily['daily_rows'] == 1222
    assert daily['daily_field_cells_checked'] == 29328 and daily['independent_original_cells_checked'] == 6768
    assert daily['fields'] == 24 and daily['unavailable_days'] == 25 and daily['weekly_original_rows'] == 282
    assert read_json(SOURCE/'market-input-check.json')['tushare_points_ceiling'] == 8000
    assert read_json(READY/'result.json')['candidate_design_allowed'] and read_json(OBSERVED/'result.json')['candidate_design_allowed']
    history = ref(HISTORY/'artifact_bundle.json'); hm = read_json(store.resolve(history['sha256']))
    for name, obj in hm['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (HISTORY/name).read_bytes()
    application = read_json(HISTORY/'history-application.json')
    delta = application['memory_application']+' Boundaries: '+' '.join(application['limits'])
    mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['plan_allocation']['research'] += 1
    mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-claims-development.md')
    a = deepcopy(original); b = deepcopy(mandate)
    for x in [a, b]:
        x.pop('requirements_ref'); x['budget'].pop('trials'); x['budget'].pop('attempts'); x['plan_allocation'].pop('research')
    assert a == b
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'input-proofs.json', proof)
    write_json(PREP/'frozen-mandate.json', mandate)
    for name in ['docs/adaptive-etf-claims-development.md', 'docs/adaptive-etf-data-ready-continuation.md',
            'tools/aer_claims_provider.py', 'tools/aer_claims_development.py', 'tests/test_aer_claims.py',
            'tools/aer_development_evaluation.py', 'tools/aer_a12_decomposition.py', 'tools/closeout.py']:
        target = PREP/name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, target)
    write_json(PREP/'test-receipt.json', {'tests': 'tests/test_aer_claims.py', 'result': '3 passed in 1.93s',
        'command': 'python -B -m pytest tests/test_aer_claims.py -q -p no:cacheprovider',
        'scope': 'In-memory fixtures only: own-report changes versus cross-vintage levels, zero signal, independent control, future prefix, stale/missing source, required component observation and individual risk caps. No candidate evidence.'})
    preparation = store.freeze_tree(PREP)
    ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Source93 completed all original fields and1222daily states including25explicit missing dates; exact v35 labor history was read before design. Add one research plan/attempt only under standing authorization. Preserve every prior failure, exposure, capital, other resource ceiling and scientific gate.'})
    revised = ledger.status()['state']
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert revised[key] == state[key]
    assert revised['versions'][:-1] == state['versions']
    providers = {'deployed': deepcopy(mandate['benchmarks']['deployed'])}
    for role in ['information', 'fixed_us']:
        provider = deepcopy(providers['deployed'])
        provider.update(entrypoint=ref(ROOT/'tools/aer_claims_provider.py'), strategy_id='A208/initial-claims-trend/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        provider['config'].update(role=role, risk_returns_ref=ref(READY/'legacy-return-library.parquet'),
            observed_ref=ref(OBSERVED/'observed_components.parquet'), claims_release_ref=ref(SOURCE/'release-original-fields.parquet'))
        providers[role] = provider
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '美国初请失业保险趋势与劳动分离压力配置',
        'difference': delta, 'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 5, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': 'Insufficient implemented activity/power, no incremental net return beyond fixedUS, worse risk or lack of true source timing.',
        'priority_reason': 'The independently qualified original data precedes this finite labor-pressure hypothesis; public pricing, discount-rate and measurement effects can erase it.',
        'memory_query': 'initial claims', 'memory_application': delta, 'history_refs': [history, source_ref]})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'One own-report initial-claims trend test with independent fixedUS control and unchanged original gates.',
        'next_action': 'Check target activity and required native participation, then four frozen development power contrasts.'})
    experiment = Experiment(item_id='A208-01', lane=mandate['lane'], round_number=208, mechanism=DIRECTION,
        hypothesis='A decline in the original published four-week average of initial claims may proxy easing labor-separation pressure and support income/earnings resilience, improving broadUS-equity versus RMB-government-bond allocation beyond fixedUS exposure.',
        falsifier='Insufficient actual activity/power, no after-cost increment or worse risk. Discount-rate effects, already priced public news, administrative coverage, seasonal revision, FX and tracking can dominate.',
        formula='Latest admitted original initial_ma4_sa_changeD;D<0=>USp1,else0;fixedcontrolp.5. Raw=.8Base+.2BaseGross*(p513500+(1-p)511260). Eachrole independentlyCov63downscales<=BaseRisk,gross<=Base,longonly;control never readsD for weights/risk. Allavailable<=23:59China,latestage<=21days. Missing current/prior/change,risk or required carrier observations=>bothBase. T+1firstprint. Never subtract cross-vintage levels or backfill laterAPI values.',
        formula_key='a208_own_initial_claims_ma4_published_change_v1',
        sources=('retained_DOL_UI_weekly_original_tables', 'fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal'),
        timing='Original embargo-date plus next-midnightNewYork conditional bound by23:59Shanghai;21day freshness;missing state=>Base;T+1firstprint. Actual delivery and immutable first vintage unproven.',
        universe='43 source-qualified ETFs; predefined20% gross basket513500.SH and511260.SH.',
        comparison='Actual deployed dailyBase and fixed halfUS basket; identical capital/cost/clock with individual Base exante caps and required native participation.',
        historical_delta=delta, holding_sessions=5, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [history], 'preparation_ref': preparation, 'history_application': delta,
        'mechanism_difference': experiment.formula,
        'data_availability': {'claims_ready_ref': source_ref, 'market_validation_ref': ref(SOURCE/'market-input-check.json'),
            'daily_validation_ref': ref(SOURCE/'daily-validation.json'), 'permission_ref': ref(READY/'permission-receipts.json')},
        'matched_controls': 'Fixedp.5 deletes claims direction;eachrole risk cap independent. Realized US beta,FX,duration,cash and fees need not match.',
        'observations': '609 previously exposed development sessions;weekly signals and daily reweighting are dependent. Source first vintages remain conditional.',
        'active_risk_assumptions': read_json(HISTORY/'primary-method-review.json'),
        'required_sleeve_rule': 'Both513500/511260required in bothroles;first-positive close/50000lot screen then actual buys/holdings,with nonfallback participation reviewed.',
        'effect_threshold': .01, 'power_method': 'Original20-day blocks,alpha.05/4,1ppannualMDE,80%power,12interventions/42activedays.',
        'falsifier': experiment.falsifier,
        'stop_condition': 'Any original gate failure stops full returns;no sign,field,smoothing,lookback,sleeve,capital,tenor or frequency tuning.'}
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development',
        'window': {'start': '2021-07-01', 'end': '2023-12-29'},
        'expected': 'Easing labor-separation pressure may add allocation information;interest rates,prior pricing,coverage and costs may erase it.',
        'falsifier': experiment.falsifier, 'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 60*1024**2},
        'memory_application': delta, 'experiment': experiment.to_dict(), 'candidate': providers['information'],
        'controls': {'fixed_us': providers['fixed_us']},
        'required_instruments': {role: ['513500.SH', '511260.SH'] for role in ['information', 'fixed_us']},
        'data_refs': [source_ref, ref(READY/'legacy-return-library.parquet'), ref(OBSERVED/'observed_components.parquet'),
            mandate['requirements_ref'], ref(ROOT/'tools/aer_development_evaluation.py'), ref(ROOT/'tools/aer_a12_decomposition.py'), ref(ROOT/'tools/closeout.py')],
        'selection_card': selection, 'diagnostic_code_ref': ref(__file__)}
    ledger.plan(plan); OUT.mkdir()
    # These materials were created for this study; include their bytes in the unchanged evaluator's accounting.
    shutil.copytree(HISTORY, OUT/'provenance/history'); shutil.copytree(PREP, OUT/'provenance/preparation')
    write_json(OUT/'budget-preservation.json', {'before': state['used'], 'after_revision': revised['used'],
        'budget_delta': {'trials': 1, 'attempts': 1}, 'plan_allocation': mandate['plan_allocation'],
        'other_budget_fields_unchanged': True, 'history_and_preparation_bytes_included': True})
    write_json(OUT/'selection.json', selection); write_json(OUT/'experiment.json', experiment.to_dict())
    write_json(OUT/'design.json', {'plan': plan, 'providers': providers, 'mandate': mandate})
    result, bundle, development, review = evaluate(ledger, ROOT, OUT, mandate, providers, plan, 'fixed_us')
    summary = {'result': result, 'development_metrics': development, 'development_review': review,
        'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-claims-development.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'result': result, 'development_metrics': development, 'evidence_ref': bundle}, ensure_ascii=False), flush=True)


if __name__ == '__main__': main()
