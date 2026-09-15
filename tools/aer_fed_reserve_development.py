"""One preregistered US-bank reserve study after source79 complete input validation."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment
from aer_development_evaluation import evaluate, ref

ROOT = Path(__file__).resolve().parents[1]
READY = ROOT/'artifacts/aer-ready-base-v3'
OBSERVED = ROOT/'artifacts/aer-day-night-data-v1'
RESERVES = ROOT/'artifacts/aer-fed-vintage-input-v1'
OUT = ROOT/'artifacts/aer-fed-reserve-development-v1'
PREP = ROOT/'artifacts/aer-fed-reserve-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v30'
TRIAL = 'AER-FED-RESERVE-DEVELOPMENT-80'
DIRECTION = 'us-bank-settlement-reserve-liquidity'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); store = CentralStore()
    before = ledger.status(); state = before['state']; original = deepcopy(ledger.mandate(state)); mandate = deepcopy(original)
    assert before == read_json(HISTORY/'lane-before.json')
    assert state['lease'] is None and TRIAL not in state['trials'] and DIRECTION not in state['directions']
    assert not OUT.exists() and not PREP.exists()
    source = read_json(RESERVES/'review.json')
    assert source['source_ready_for_development'] and source['observed']['daily_prefixes'] == 1222
    assert source['observed']['admitted_reports'] == 288 and source['observed']['source78_conflicts_retained'] == 81
    assert not source['first_vintage_certified'] and source['observed']['tushare_permission_ceiling'] == 8000
    assert {'reserve_balances_weekly_average', 'reserve_balances_published_week_change',
        'reserve_balances_published_year_change', 'reserve_balances_wednesday_stock'} <= set(source['source_qualified_fields'])
    assert read_json(READY/'result.json')['candidate_design_allowed'] and read_json(OBSERVED/'result.json')['candidate_design_allowed']
    assert state['used']['trials'] == mandate['budget']['trials'] == 79
    assert state['used']['attempts'] == mandate['budget']['attempts'] == 78
    assert mandate['plan_allocation'] == {'engineering': 64, 'research': 15}
    input_proofs = []
    for parent, names in [(RESERVES, ['review.json', 'release-based-input.parquet', 'daily-known-input.parquet']),
            (READY, ['result.json', 'legacy-return-library.parquet', 'permission-receipts.json']),
            (OBSERVED, ['result.json', 'observed_components.parquet'])]:
        manifest = read_json(store.resolve(file_hash(parent/'artifact_bundle.json')))
        for name in names:
            obj = manifest['files'][name]
            assert file_hash(parent/name) == obj['sha256'] and store.resolve(obj['sha256']).read_bytes() == (parent/name).read_bytes()
            input_proofs.append({'bundle_sha256': file_hash(parent/'artifact_bundle.json'), 'member': name,
                'sha256': obj['sha256'], 'nas_bytes_verified': True})
    history = store.freeze_tree(HISTORY)
    mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['plan_allocation']['research'] += 1
    mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-fed-reserve-development.md')
    a = deepcopy(original); b = deepcopy(mandate)
    for x in [a, b]:
        x.pop('requirements_ref'); x['budget'].pop('trials'); x['budget'].pop('attempts'); x['plan_allocation'].pop('research')
    assert a == b
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'input-proofs.json', input_proofs)
    write_json(PREP/'frozen-mandate.json', mandate)
    for name in ['docs/adaptive-etf-fed-reserve-development.md', 'docs/adaptive-etf-data-ready-continuation.md',
            'tools/aer_fed_reserve_provider.py', 'tools/aer_fed_reserve_development.py', 'tests/test_aer_fed_reserve.py',
            'tools/aer_development_evaluation.py', 'tools/aer_a12_decomposition.py', 'tools/closeout.py']:
        target = PREP/name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, target)
    write_json(PREP/'test-receipt.json', {'tests': 'tests/test_aer_fed_reserve.py', 'result': '3 passed in 1.51s',
        'command': 'python -B -m pytest tests/test_aer_fed_reserve.py -q -p no:cacheprovider',
        'scope': 'In-memory fixtures: own published value semantics, control information deletion, future prefix, quarantine, expiry, missing source and individual risk caps. No research evidence.'})
    preparation = store.freeze_tree(PREP)
    ledger.revise({'mandate': mandate,
        'reason': 'Source79 completed all original conditional reserve inputs and exact economic history was reviewed; add only one research plan and attempt. Preserve other ceilings, old failures, all exposure, capital and scientific criteria.',
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    revised = ledger.status()['state']
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert state[key] == revised[key]
    assert revised['versions'][:-1] == state['versions'] and len(revised['versions']) == len(state['versions'])+1
    providers = {'deployed': deepcopy(mandate['benchmarks']['deployed'])}
    for role in ['information', 'fixed_us']:
        provider = deepcopy(providers['deployed'])
        provider.update(entrypoint=ref(ROOT/'tools/aer_fed_reserve_provider.py'), strategy_id='A206/us-bank-reserve/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        provider['config'].update(role=role, risk_returns_ref=ref(READY/'legacy-return-library.parquet'),
            observed_ref=ref(OBSERVED/'observed_components.parquet'), reserve_release_ref=ref(RESERVES/'release-based-input.parquet'))
        providers[role] = provider
    application = read_json(HISTORY/'history-application.json')
    delta = application['difference']+' '+application['coverage_boundary']
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '美国银行结算准备金变化与美元风险配置',
        'difference': delta, 'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 5, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': 'Too little implemented activity/power, no net increment beyond fixedUS exposure or worsening realized risk.',
        'priority_reason': 'Source79completed all original field and1222daily timing checks before design; both predefined carriers are already source-qualified.',
        'memory_query': 'reserve balances', 'memory_application': delta})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'One source-ready settlement-reserve information hypothesis and independent fixedUS control under unchanged gates.',
        'next_action': 'Check target activity, required-capital feasibility and native participation before four original development power contrasts.'})
    experiment = Experiment(item_id='A206-01', lane=mandate['lane'], round_number=ledger.handoff(compact=True)['next_round'],
        mechanism=DIRECTION,
        hypothesis='Latest own published weekly reserve-balance increase may proxy reduced US-bank settlement liquidity pressure and improve subsequent broadUS-equity/RMB-government-bond allocation beyond fixedUS exposure.',
        falsifier='Insufficient implemented activity/power, no after-cost increment beyond fixedUS or worse realized risk; ample-reserve buffering, precautionary demand, prior pricing, FX conversion and costs may dominate.',
        formula='Latest admitted own published reserve-week-changeD in millionUSD;D>0=>USp1,elsep0;controlp.5. Raw=.8Base+.2BaseGross*(p513500+(1-p)511260). Eachrole individuallyCov63downscales<=BaseRisk,gross<=Base,longonly;fixed control risk never consumesD/information targets. Every23:59formation uses latest admitted source<=cutoff,age<=21days;Jan2quarantined. Missing finite original fields/risk/carrier observations=>Base. T+1firstprint;publishedchanges never derived by subtracting separate vintages.',
        formula_key='a206_own_published_reserve_week_change_v1',
        sources=('retained_H41_release_vintages', 'fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal'),
        timing='Latest original release under explicit next-midnightET conditional bound by23:59Asia/Shanghai; actual restoration later bound;21day freshness;T+1first print. Not immutable first vintage.',
        universe='43 source-qualified ETFs; predefined20% gross basket of513500.SH and511260.SH.',
        comparison='Actual deployed dailyBase and fixed halfUS;same capital,cost,timing and individualBase exante risk caps;necessary native participation.',
        historical_delta=delta, holding_sessions=5, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [history], 'preparation_ref': preparation, 'history_application': delta,
        'mechanism_difference': experiment.formula,
        'data_availability': {'etf_ready_ref': ref(READY/'artifact_bundle.json'), 'reserve_ready_ref': ref(RESERVES/'artifact_bundle.json'),
            'observed_ref': ref(OBSERVED/'artifact_bundle.json'), 'permission_ref': ref(READY/'permission-receipts.json')},
        'matched_controls': 'Fixedp.5 deletes reserve-change sign;eachrole capped separately at BaseRisk. Realized US beta,FX,duration,cash and fees need not match.',
        'observations': '609 exposed development sessions;weekly release states and daily reweighting are not independent experiments.',
        'active_risk_assumptions': 'Reserve changes do not identify exogenous policy or risk-market inflows;ample regime may absorb changes without price impact. ETF returns include currency translation.',
        'required_sleeve_rule': 'Both513500/511260required in bothroles;first-positive close/50000lot screen before accounts,buyfills/positiveholdings before statistics;financial review checks nonfallback mechanism dates.',
        'effect_threshold': .01, 'power_method': 'Original20-day blocks,alpha.05/4,1ppannualMDE,80%power,12interventions/42activedays.',
        'falsifier': experiment.falsifier,
        'stop_condition': 'Any original gate failure stops full returns;no sign,sleeve,capital,tenor,frequency or source-date tuning.'}
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development',
        'window': {'start': '2021-07-01', 'end': '2023-12-29'},
        'expected': 'Published reserve quantities may contain incremental US allocation information;institutional buffers,reflected information and costs can erase the increment.',
        'falsifier': experiment.falsifier, 'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 33554432},
        'memory_application': delta, 'experiment': experiment.to_dict(), 'candidate': providers['information'],
        'controls': {'fixed_us': providers['fixed_us']},
        'required_instruments': {role: ['513500.SH', '511260.SH'] for role in ['information', 'fixed_us']},
        'data_refs': [ref(RESERVES/'artifact_bundle.json'), ref(READY/'legacy-return-library.parquet'), ref(OBSERVED/'artifact_bundle.json'),
            mandate['requirements_ref'], ref(ROOT/'tools/aer_development_evaluation.py'), ref(ROOT/'tools/aer_a12_decomposition.py'), ref(ROOT/'tools/closeout.py')],
        'selection_card': selection, 'diagnostic_code_ref': ref(__file__)}
    ledger.plan(plan); OUT.mkdir()
    write_json(OUT/'budget-preservation.json', {'before': state['used'], 'after_revision': revised['used'],
        'budget_delta': {'trials': 1, 'attempts': 1}, 'plan_allocation': mandate['plan_allocation'], 'other_budget_fields_unchanged': True})
    write_json(OUT/'selection.json', selection); write_json(OUT/'experiment.json', experiment.to_dict())
    write_json(OUT/'design.json', {'plan': plan, 'providers': providers, 'mandate': mandate})
    result, bundle, development, review = evaluate(ledger, ROOT, OUT, mandate, providers, plan, 'fixed_us')
    write_json(ROOT/'reports/aer-fed-reserve-development.json', {'result': result, 'development_metrics': development,
        'development_review': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)})
    print(json.dumps({'result': result, 'development_metrics': development, 'evidence_ref': bundle}, ensure_ascii=False))


if __name__ == '__main__': main()
