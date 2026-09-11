"""Register and run the single A197 cost hypothesis on exposed development data."""
from copy import deepcopy
from pathlib import Path
import json
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.execution import prepare, variants, account_request
from quant_research.core.evaluation import metrics, paired_metrics
from quant_research.core.experiment import canonical_hash, Experiment
from quant_research.runner import execute_account
from aer_a12_decomposition import effectiveness
from closeout import account_pnl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-tracking-cost-v1'
READY = ROOT/'artifacts/aer-ready-base-v3'
TRIAL = 'AER-TRACKING-COST-28'
DIRECTION = 'factor-equivalent-switch-cost'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def review_accounts(tables, prepared):
    output = {}
    for key, table in tables.items():
        pnl = account_pnl(table)
        daily = table['daily_equity'].set_index('trade_date')
        expected = daily.nav_cny.diff()
        expected.iloc[0] = daily.nav_cny.iloc[0]-50000.
        attributed = pnl.groupby('trade_date').pnl_contribution_cny.sum().reindex(daily.index, fill_value=0.)
        closure = float((attributed-expected).abs().max())
        assert closure < 1e-6
        holdings = table['holding_ledger']
        means = holdings.groupby('ts_code').weight.sum()/len(daily)
        output[key] = {'asset_pnl_cny': pnl.groupby('ts_code').pnl_contribution_cny.sum().to_dict(),
            'maximum_daily_closure_error_cny': closure,
            'annual_regimes': {str(year): float((1+group.daily_return).prod()-1)
                               for year, group in daily.groupby(daily.index.year)},
            'maximum_mean_asset_weight': float(means.max()) if len(means) else 0.,
            'mean_asset_weights': means.to_dict(),
            'fees_cny': float(daily.commission_cny.sum()),
            'filled_orders': int(table['order_ledger'].filled_shares.ne(0).sum())}
    comparisons = {}
    for variant in ['normal', 'cost']:
        a = tables['information:'+variant]['daily_equity'].set_index('trade_date')
        for other in ['deployed', 'no_correlation']:
            b = tables[other+':'+variant]['daily_equity'].set_index('trade_date')
            excess = a.daily_return-b.daily_return
            rolling = excess.rolling(20).sum().dropna()
            bad_end = rolling.idxmin()
            begin = excess.index.get_loc(bad_end)-19
            comparisons[other+':'+variant] = {'worst_20session_start': str(excess.index[begin].date()),
                'worst_20session_end': str(bad_end.date()),
                'sum_daily_active_returns': float(rolling.loc[bad_end]),
                'interpretation': 'Post-hoc development risk path; not a separate compound investment return.'}
    receipt = prepared['information']['details']['receipt']
    return {'roles': output, 'bad_windows': comparisons,
            'decision_counts': {'warmup_base_days': int(receipt.warmup_base_fallback.sum()),
                'information_retained': int(receipt.information_retained.dropna().sum()),
                'no_correlation_retained': int(receipt.no_correlation_retained.dropna().sum())}}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']; mandate = deepcopy(ledger.mandate(state))
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    assert read_json(READY/'result.json')['candidate_design_allowed'] is True
    OUT.mkdir()
    provider = mandate['benchmarks']['deployed']
    ready_codes = provider['config']['execution_codes']
    mandate['constraints']['assets'] = ready_codes
    mandate['constraints']['design_data_readiness_ref'] = ref(READY/'artifact_bundle.json')
    mandate['requirements_ref'] = ref(ROOT/'docs/adaptive-etf-tracking-cost-development.md')
    for p in list(mandate['benchmarks'].values())+[mandate['qualification']]:
        p['config']['permission_receipts'] = read_json(READY/'permission-receipts.json')
    ledger.revise({'mandate': mandate,
        'reason': 'Bind the verified 43-carrier source universe, six Base-account parity receipts and actual <=8000-point permissions before A197 economic selection. All historical usage and risk/statistical thresholds are retained.',
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    history = CentralStore().freeze_tree(ROOT/'artifacts/aer-history-v2')
    write_json(OUT/'history-ref.json', history)
    providers = {'deployed': deepcopy(mandate['benchmarks']['deployed'])}
    for role in ['information', 'no_correlation']:
        p = deepcopy(providers['deployed'])
        p.update(entrypoint=ref(ROOT/'tools/aer_tracking_cost_provider.py'),
            strategy_id='A197/factor-equivalent-switch-cost/'+role,
            dependencies=[ref(ROOT/'src/quant_research/lanes/aer_actual.py')])
        p['config'].update(role=role, risk_returns_ref=ref(READY/'legacy-return-library.parquet'))
        providers[role] = p
    ledger.direction({'direction_id': DIRECTION,
        'mechanism': '共同风险暴露近似等价时的换仓费用与单日跟踪损失',
        'difference': 'Relative target-vector covariance prices the risk removed by a switch. Unlike iter77 score-gap/expected-alpha/holding-age routers, this uses no new alpha estimate and includes a no-correlation matched-risk control. It is a new conditional proposition within the existing cost family, not a claim of never-studied transaction costs.',
        'scope': {'assets': ready_codes, 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': 'No sufficient independent filled interventions or 1pp/80% power; saved fees offset by risk-path losses; no advantage versus diagonal covariance.',
        'priority_reason': 'All inputs are ready; earlier funding allocation changes had too much active risk. This narrowly tests implementation frictions while preserving the actual Base risk ceiling.',
        'memory_query': 'tracking_error',
        'memory_application': 'Keep iter77 score/cost and holding-period closures, iter27 covariance-selection distinction, A01/A02/A12 power failures and original 24-plan exhaustion. Do not infer novelty from bounded search misses.'})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Source-qualified, prespecified cost-risk hypothesis; one development evaluation.',
        'next_action': 'Compute native development accounts and frozen effectiveness/power before any full candidate returns.'})
    experiment = Experiment(item_id='A197-01', lane=mandate['lane'], round_number=ledger.handoff()['next_round'],
        mechanism='factor-equivalent-switch-cost',
        hypothesis='Shared covariance can identify switches whose expected one-day absolute tracking benefit is smaller than frozen actual-account fee estimates, improving net returns without higher ex-ante risk.',
        falsifier='Cost saving is insufficient after actual fills, or no correlation information value, or original development power/effectiveness gates fail.',
        formula='Choose retained downward-risk-capped previous target iff C(previous,retained)+sqrt(2/pi)*sqrt((retained-Base)^T Cov63 (retained-Base)) < C(previous,Base); then common downward risk cap across covariance/diagonal-control and Base; daily reassessment; C=sum(max(5,0.0003*N)+0.0002*N)/50000.',
        formula_key='a197_factor_equivalent_one_day_tracking_cost_v1',
        sources=('fund_daily', 'fund_div', 'sourced_share_actions', 'official_trade_cal', 'actual_base_current_rule_prefix'),
        timing='Use only returns through formation close; 23:59 Asia/Shanghai; T+1 first print under preserved historical execution semantics.',
        universe='43 source-ready carriers fixed before formula, preserving all actual Base nonzero targets.',
        comparison='Actual deployed Base and no-correlation control; 5/20bps development; all later full gates unchanged.',
        historical_delta='Different target-vector covariance proposition within iter77 cost family; no score/hold-age retune, no claim of independent unseen history.',
        holding_sessions=1, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
    selection = {'history_refs': [history], 'history_application': experiment.historical_delta,
        'mechanism_difference': experiment.formula,
        'data_availability': {'readiness_ref': ref(READY/'artifact_bundle.json'),
                              'permission_ref': ref(READY/'permission-receipts.json'),
                              'warmup': 'Both groups equal Base until the required 63 return observations exist.'},
        'matched_controls': 'Diagonal covariance removes cross-asset correlation from the decision metric; common actual-covariance downward scaling equalizes decision-time risks.',
        'observations': '1222 available full sessions, development2021-07-01..2023-12-29; all exposed. Actual changed fills required; activity is not assumed.',
        'active_risk_assumptions': 'Gaussian absolute-deviation estimate is a frozen heuristic, not a calibrated guarantee. Native realized risk and bad windows independently reviewed.',
        'effect_threshold': .01, 'power_method': 'Existing effectiveness(): nonoverlapping20-session blocks, alpha.05/4,80%power at1pp annual MDE.',
        'falsifier': experiment.falsifier, 'stop_condition': 'Any development effectiveness/power failure stops full candidate returns; retain exact definition and return to broad search.'}
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'development',
        'window': {'start': '2021-07-01', 'end': '2023-12-29'},
        'expected': 'Some correlated switches can be suppressed, but cost savings may be too small or native tracking risk too large for frozen 1pp/80% development gate.',
        'falsifier': experiment.falsifier,
        'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 33554432},
        'memory_application': selection['history_application'], 'experiment': experiment.to_dict(),
        'candidate': providers['information'], 'controls': {'no_correlation': providers['no_correlation']},
        'data_refs': [ref(READY/'artifact_bundle.json'), ref(READY/'legacy-return-library.parquet'),
                      ref(ROOT/'docs/adaptive-etf-tracking-cost-development.md'),
                      ref(ROOT/'tools/aer_a12_decomposition.py'), ref(ROOT/'tools/closeout.py')],
        'selection_card': selection, 'diagnostic_code_ref': ref(Path(__file__))}
    write_json(OUT/'design.json', {'plan': plan, 'providers': providers, 'mandate': mandate})
    ledger.plan(plan)
    complete(ledger, mandate, providers, plan, OUT)


def complete(ledger, mandate, providers, plan, out, cache_root=None):
    OUT = out
    selection = plan['selection_card']
    experiment = Experiment(**plan['experiment'])
    token = ledger.claim(plan['trial_id'], owner='primary-agent-aer197', lease_seconds=900)['token']
    started = time.perf_counter()
    try:
        store = RunStore(OUT/'run'); prepared, refs, tables = {}, {}, {}
        cache = RunStore(cache_root) if cache_root else store
        request = {'lane': mandate['lane'], 'window': plan['window'], 'execution': mandate['execution'],
                   'constraints': mandate['constraints'], 'experiment': experiment.to_dict(),
                   'data_refs': plan['data_refs'], 'runtime': runtime_identity()}
        for role, p in providers.items():
            prep = prepare(p, request, ROOT); prepared[role] = prep
            assert prep['adapter'].sources == prepared['deployed']['adapter'].sources
            for variant in ['normal', 'cost']:
                cost, delay = variants(mandate['execution'])[variant]
                identity = account_request(request, p, prep, cost, delay)
                account_id = canonical_hash(identity); key = role+':'+variant
                if cache_root:
                    cache.load_account(account_id, identity, required=True)
                    store.copy_account_from(cache, account_id, identity)
                    store.load_account(account_id, identity, required=True)
                _, refs[key] = execute_account(prep['adapter'], store, store, account_id, identity,
                    prep['targets'], prep['details'], cost=cost, delay=delay, withdrawal=False)
                tables[key], _ = store.load_account(account_id, identity, required=True)
                prepared['deployed']['adapter'].audit(tables[key], prep['targets'], cost)
        gates = {other+':'+variant: effectiveness(tables['information:'+variant], tables[other+':'+variant],
            prepared['information']['targets'], prepared[other]['targets'], mandate['criteria'])
            for other in ['deployed', 'no_correlation'] for variant in ['normal', 'cost']}
        passed = all(g['passed'] for g in gates.values())
        development = {key: metrics(t['daily_equity'].daily_return.to_numpy()) for key, t in tables.items()}
        attribution = review_accounts(tables, prepared)
        write_json(OUT/'accounts.json', refs)
        write_json(OUT/'development-metrics.json', development)
        write_json(OUT/'development-review.json', attribution)
        result = {'status': 'development_admissible' if passed else 'insufficient_effective_sample',
            'full_candidate_replay_allowed': passed, 'gates': gates, 'development_accounts': len(refs),
            'accounts_reused_without_replay': len(refs) if cache_root else 0,
            'candidate_full_return': None, 'deployment_qualified': False,
            'next_action': 'Freeze full fixed evaluation only if all original development gates passed; otherwise retain this definition as inconclusive and seek a materially different mechanism.'}
        write_json(OUT/'result.json', result)
        bundle = CentralStore().freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed': result['status'],
                'explanation': 'Frozen four-contrast design checks actual intervention power; source completeness does not imply a statistically detectable strategy effect.',
                'memory_application': selection['history_application'], 'next_action': result['next_action'],
                'asset_attribution': {'ref': ref(OUT/'development-review.json'), 'section': 'roles.asset_pnl_cny'},
                'regime_attribution': {'ref': ref(OUT/'development-review.json'), 'section': 'roles.annual_regimes'},
                'bad_windows': {'ref': ref(OUT/'development-review.json'), 'section': 'bad_windows'},
                'concentration': {'ref': ref(OUT/'development-review.json'), 'section': 'roles.mean_asset_weights'},
                'information_clock': 'Only up-to-close risk inputs; each actual fill uses preserved delayed Base engine; historical source vintage and opening depth remain unproven.',
                'control_findings': {'ref': ref(OUT/'result.json'), 'comparisons': ['deployed', 'no_correlation']},
                'failure_boundary': 'Development-only; all historical data exposed; no full-period alpha or future qualification from insufficient power.'})
        if not passed:
            ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive',
                'reason': 'At least one frozen intervention or 1pp/80% development power gate failed.',
                'failure_boundary': 'Exact covariance-vs-diagonal switching definition; insufficient evidence is not a negative alpha certificate.',
                'reopen_condition': 'New independent, source-qualified observations sufficient for the original effect/power; no adjacent threshold or window scan.',
                'next_action': 'Read the development decomposition, retain failure memory and select a materially different data-ready mechanism.'})
        write_json(ROOT/'reports/aer-tracking-cost-v1.json', {'result': result, 'evidence_ref': bundle,
            'development_metrics': development, 'handoff': ledger.handoff(compact=True)})
        print(json.dumps({'result': result, 'development_metrics': development,
                          'decision_counts': attribution['decision_counts']}, ensure_ascii=True))
    except Exception as exc:
        ledger.fail(token, kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


def recover():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']
    assert state['lease'] is None and state['trials'][TRIAL]['status'] == 'blocked'
    trial = 'AER-TRACKING-COST-30'
    out = ROOT/'artifacts/aer-tracking-cost-recovery-v2'
    assert trial not in state['trials']
    assert not out.exists() or set(p.name for p in out.iterdir()) == {'design.json'}
    design = read_json(OUT/'design.json')
    mandate = ledger.mandate(state)
    assert mandate == design['mandate']
    plan = deepcopy(design['plan'])
    plan.update(trial_id=trial, repair_of=TRIAL,
        repair_reason='Correct DataFrame attribution and explicitly copy six verified cache accounts before destination readback. Same targets, providers, inputs, account identities, sample and original gates; no replay.',
        repair_refs=[ref(OUT/'artifact_bundle.json'), ref(ROOT/'artifacts/aer-tracking-cost-recovery-v1/artifact_bundle.json')],
        resources={'seconds': 180., 'data_calls': 0, 'storage_bytes': 16777216},
        diagnostic_code_ref=ref(Path(__file__)),
        expected='Exact reuse of six prior development accounts; complete missing financial attribution and original evidence decision.')
    if state['mode'] != 'focused':
        ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
            'reason': 'Explicit same-parent report repair after original failure reflection.',
            'next_action': 'Finish the original development study using only its six verified cached accounts.'})
    else:
        assert state['current_direction'] == DIRECTION
    out.mkdir(exist_ok=True)
    write_json(out/'design.json', {'plan': plan, 'providers': design['providers'], 'mandate': mandate})
    ledger.plan(plan)
    complete(ledger, mandate, design['providers'], plan, out, OUT/'run')


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['--recover']:
        recover()
    else:
        assert not sys.argv[1:]
        main()
