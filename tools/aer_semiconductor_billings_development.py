"""One A210 study after source114 readiness and exact history-v44 freeze."""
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
SOURCE = ROOT/'artifacts/aer-semiconductor-daily-input-v1'
MARKET = ROOT/'artifacts/aer-energy-annual-input-v1'
OUT = ROOT/'artifacts/aer-semiconductor-billings-development-v1'
PREP = ROOT/'artifacts/aer-semiconductor-billings-development-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v44'
TEST = ROOT/'artifacts/aer-semiconductor-billings-test-v1'
TRIAL = 'AER-SEMICONDUCTOR-BILLINGS-DEVELOPMENT-115'
DIRECTION = 'reported-global-semiconductor-billings-allocation'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); store = CentralStore()
    before = ledger.status(); state = before['state']; original = deepcopy(ledger.mandate(state)); mandate = deepcopy(original)
    assert before == read_json(HISTORY/'source-ready-state.json')
    handoff = ledger.handoff(compact=True)
    assert state['lease'] is None and not handoff['pending_trials'] and handoff['next_round'] == 210
    assert TRIAL not in state['trials'] and DIRECTION not in state['directions'] and not OUT.exists() and not PREP.exists()
    assert state['used']['trials'] == mandate['budget']['trials'] == 114
    assert state['used']['attempts'] == mandate['budget']['attempts'] == 113
    assert mandate['plan_allocation'] == {'engineering': 95, 'research': 19}
    assert handoff['budget_remaining']['storage_bytes']+96*1024**2 >= 128*1024**2
    assert file_hash(ROOT/'tools/aer_development_evaluation.py') == read_json(HISTORY/'code-before.json')['evaluator_sha256']
    source_ref = state['trials']['AER-SEMICONDUCTOR-DAILY-INPUT-114']['outcome']['evidence_refs'][0]
    market_ref = state['trials']['AER-ENERGY-ANNUAL-INPUT-110']['outcome']['evidence_refs'][0]
    proof = []
    for parent, bundle, names in [
        (SOURCE, source_ref, ['review.json', 'daily-validation.json', 'market-input-check.json', 'reported-vintages.json', 'daily-reported-sales.parquet']),
        (MARKET, market_ref, ['review.json', 'market-validation.json', 'rights-review.json', 'base-provider.json', 'return-library44.parquet', 'observed-components44.parquet', 'accounts.json'])]:
        manifest = read_json(store.resolve(bundle['sha256']))
        assert bundle['sha256'] == file_hash(parent/'artifact_bundle.json')
        for name in names:
            obj = manifest['files'][name]
            assert store.resolve(obj['sha256']).read_bytes() == (parent/name).read_bytes()
            proof.append({'bundle_sha256': bundle['sha256'], 'member': name, 'sha256': obj['sha256'], 'nas_bytes_verified': True})
    source = read_json(SOURCE/'review.json'); market = read_json(MARKET/'market-validation.json')
    assert source['source_ready_for_development'] and not source['first_vintage_certified']
    assert source['current_original_field_cells'] == 390 and source['daily_source_cells'] == 7332
    assert source['market_carriers'] == market['carriers'] == 44 and market['native_tables_equal'] == 42
    assert all(r['status'] == 'verified' and r['points'] <= 8000 for r in market['permission_receipts'])
    assert read_json(MARKET/'base-provider.json') == mandate['benchmarks']['deployed']
    history = ref(HISTORY/'artifact_bundle.json'); hm = read_json(store.resolve(history['sha256']))
    for name, obj in hm['files'].items():
        assert store.resolve(obj['sha256']).read_bytes() == (HISTORY/name).read_bytes()
    test = read_json(TEST/'test-receipt.json'); assert test['returncode'] == 0 and test['passed'] == 3
    for name, sha in test['code_hashes'].items():
        assert file_hash(ROOT/name) == sha
    application = read_json(HISTORY/'history-application.json')
    delta = application['memory_application']+' Boundaries: '+' '.join(application['limits'])
    mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['plan_allocation']['research'] += 1
    mandate['budget']['storage_bytes'] += 96*1024**2
    mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-semiconductor-billings-development.md')
    a = deepcopy(original); b = deepcopy(mandate)
    for x in [a, b]:
        x.pop('requirements_ref'); x['budget'].pop('trials'); x['budget'].pop('attempts')
        x['budget'].pop('storage_bytes'); x['plan_allocation'].pop('research')
    assert a == b
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'input-proofs.json', proof)
    write_json(PREP/'frozen-mandate.json', mandate)
    for name in ['docs/adaptive-etf-semiconductor-billings-development.md', 'docs/adaptive-etf-data-ready-continuation.md',
            'tools/aer_semiconductor_billings_provider.py', 'tools/aer_semiconductor_billings_development.py', 'tests/test_aer_semiconductor_billings.py',
            'tools/aer_development_evaluation.py', 'tools/aer_a12_decomposition.py', 'tools/closeout.py']:
        target = PREP/name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, target)
    shutil.copytree(TEST, PREP/'test-evidence')
    preparation = store.freeze_tree(PREP)
    ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Source114 complete conditional own-current nominal3MMA levels and actual44ETF inputs passed before history-v44 and one industry-billings hypothesis. Standing authorization adds one research plan/attempt and96MiB to cover measured73.2MB history plus preparation/nativeaccounts under128MiBreservation. All prior consumption, failures, exposure and scientific limits preserved; no time/request ceiling change.'})
    revised = ledger.status()['state']
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']:
        assert revised[key] == state[key]
    assert revised['versions'][:-1] == state['versions']
    providers = {'deployed': deepcopy(mandate['benchmarks']['deployed'])}
    for role in ['information', 'fixed_semiconductor']:
        provider = deepcopy(providers['deployed'])
        provider.update(entrypoint=ref(ROOT/'tools/aer_semiconductor_billings_provider.py'), strategy_id='A210/reported-global-billings/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        provider['config'].update(role=role, risk_returns_ref=ref(MARKET/'return-library44.parquet'),
            observed_ref=ref(MARKET/'observed-components44.parquet'), semiconductor_vintages_ref=ref(SOURCE/'reported-vintages.json'))
        providers[role] = provider
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '已公布全球半导体销售金额与中国行业股票配置',
        'difference': delta, 'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': 'Insufficient implemented activity/power, no increment beyond fixed industry exposure or worse risk; nominal billings may not transmit to Chinese ETF profitability.',
        'priority_reason': 'Actual qualified current-level reports and whole512480carrier precede this single revenue-cycle hypothesis; no quantity, demandshock, seasonality removal or surprise identification.',
        'memory_query': 'semiconductor', 'memory_application': delta, 'history_refs': [history, source_ref, market_ref]})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'One retained worldwide nominal billings sequence and independent fixedindustry control with unchanged original gates.',
        'next_action': 'Required target and native participation gates, then four frozen development power comparisons.'})
    experiment = Experiment(item_id='A210-01', lane=mandate['lane'], round_number=210, mechanism=DIRECTION,
        hypothesis='Increasing published worldwide nominal semiconductor billings may carry industry revenue-cycle information for Chinese semiconductor equity cashflow expectations beyond fixedindustry exposure; neither physical demand nor causal profitability is identified.',
        falsifier='Insufficient original activity/power, no after-cost increment or worse risk. Seasonality, ASP/productmix, inventories, currencies, capacity, tradepolicy, prior pricing and discount rates may dominate.',
        formula='Latest visible monthm own-current worldwide3MMA minus consecutive monthm-1 own-current level, bothadmitted by23:59China;D>0=>semip1,else0;fixedp.5. Raw=.8Base+.2BaseGross*(p512480+(1-p)511260). Eachrole independentlyCov63downscales<=BaseRisk,gross<=Base,longonly. Missingpair/risk/requiredobservations=>bothBase;never skipmonth or regressmonth. Retainedcross-reportlevels,notprintMoM. T+1firstprint;no retuning.',
        formula_key='a210_retained_worldwide_billings_sequence_v1',
        sources=('retained_SIA_WSTS_original_current_3MMA_levels', 'fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal'),
        timing='Both own-current reports use maxHTMLpublished/modified/PDFcreated/modified by23:59Shanghai;latestmonth cannot regress,consecutiveprior required. T+1firstprint;firstvintage/delivery unproven.',
        universe='44 source-qualified ETFs; predefined20%gross basket512480.SH/511260.SH, whole China semiconductor product/equipment equityfund.',
        comparison='Actual dailyBase and fixedhalfsemiconductor basket; same capital/cost/clock, independent Base exante caps and required native participation.',
        historical_delta=delta, holding_sessions=20, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [history], 'preparation_ref': preparation, 'history_application': delta,
        'mechanism_difference': experiment.formula,
        'data_availability': {'semiconductor_ready_ref': source_ref, 'market_ready_ref': market_ref,
            'market_validation_ref': ref(SOURCE/'market-input-check.json'), 'daily_validation_ref': ref(SOURCE/'daily-validation.json')},
        'matched_controls': 'Fixedp.5 deletes billingsdirection/magnitude;eachrisk cap is independent. Both share sourcepair availability. Actual beta,cash,fees and duration need not match.',
        'observations': '609 previously exposed development sessions;monthly reports, overlapping3MMA and dailyreweighting are dependent, not extra independent month counts. No firstvintage or productionequivalence certification.',
        'active_risk_assumptions': read_json(HISTORY/'primary-method-review.json'),
        'required_sleeve_rule': 'Both512480/511260required in bothroles;first-positive50000lot screen,actualbuy/holding and independentnonfallback review.',
        'effect_threshold': .01, 'power_method': 'Original20dayblocks,alpha.05/4,1ppannualMDE,80%power,12interventions/42activedays.',
        'falsifier': experiment.falsifier, 'stop_condition': 'Any originalgatefailure stops fullreturns;no sign,month,field,lookback,sleeve,capital orfrequency tuning.'}
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development',
        'window': {'start': '2021-07-01', 'end': '2023-12-29'}, 'expected': experiment.hypothesis,
        'falsifier': experiment.falsifier, 'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 128*1024**2},
        'memory_application': delta, 'experiment': experiment.to_dict(), 'candidate': providers['information'],
        'controls': {'fixed_semiconductor': providers['fixed_semiconductor']},
        'required_instruments': {role: ['512480.SH', '511260.SH'] for role in ['information', 'fixed_semiconductor']},
        'data_refs': [source_ref, market_ref, ref(MARKET/'return-library44.parquet'), ref(MARKET/'observed-components44.parquet'),
            mandate['requirements_ref'], ref(ROOT/'tools/aer_development_evaluation.py'), ref(ROOT/'tools/aer_a12_decomposition.py'), ref(ROOT/'tools/closeout.py')],
        'selection_card': selection, 'diagnostic_code_ref': ref(__file__)}
    ledger.plan(plan); OUT.mkdir()
    shutil.copytree(HISTORY, OUT/'provenance/history'); shutil.copytree(PREP, OUT/'provenance/preparation')
    write_json(OUT/'budget-preservation.json', {'before': state['used'], 'after_revision': revised['used'],
        'budget_delta': {'trials': 1, 'attempts': 1, 'storage_bytes': 96*1024**2}, 'plan_allocation': mandate['plan_allocation'],
        'other_budget_fields_unchanged': True, 'history_and_preparation_bytes_included': True})
    write_json(OUT/'selection.json', selection); write_json(OUT/'experiment.json', experiment.to_dict())
    write_json(OUT/'design.json', {'plan': plan, 'providers': providers, 'mandate': mandate})
    result, bundle, development, review = evaluate(ledger, ROOT, OUT, mandate, providers, plan, 'fixed_semiconductor')
    summary = {'result': result, 'development_metrics': development, 'development_review': review,
        'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-semiconductor-billings-development.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'result': result, 'development_metrics': development, 'evidence_ref': bundle}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
