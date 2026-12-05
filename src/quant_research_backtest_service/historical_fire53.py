"""FIRE53-04 source-bound formations and fresh historical cash-start books."""

import json
from collections import Counter
from pathlib import Path
from time import perf_counter, process_time

import pandas as pd

from quant_research import runner
from quant_research.adapters.storage import RunStore, file_hash, json_value, read_json, write_json
from quant_research.continuity.contracts import require
from quant_research.continuity.implementation import prepare_check
from quant_research.core.evaluation import paired_metrics, session_returns
from quant_research.core.experiment import canonical_hash
from quant_research.core.fire_evaluation import household_cash
from quant_research_signals.fire import crop_coherent_frame

from .historical_fire68 import source_path
from .historical_replay_catalog import historical_catalog_scope
from .protocol import digest


ITEM = 'FIRE53-04'
DEFINITION = '714e27b03995570ccc5ea86de496f695621cb776595239e766ab6aaf4577b9aa'
LANE = 'bank_fire_cashflow'
ORIGINAL_TASK = 'research-period-fire-20261009'
TASK = 'research-fire53-salvage-20261129'
BASE = 'bank_fire_i9a3_exdiv_reentry_margin_veto'
FIRE_LIVE_DAILY_COST = 'fire_live_daily_20261204'
ORIGINAL_TRIALS = {
    'cash_start_2024': 'campaign:5fb9563a26b3daffa36bdeb77166dddd5979bc69c2bcbae39802db1fee2e64da:FIRE53-04',
    'cash_start_2025': 'campaign:5a767b61ba39d52c3307966f222bd3dba06440d1c4a71ef8d293651c4c9a7bfd:FIRE53-04',
    'continuous': 'campaign:93ef5d1e12fe4b5c19e5dfa078ca36d51ff20d2992e3cf344bef644cfee89c80:FIRE53-04',
}
NEW_COHORTS = {f'cash_start_{year}' for year in (2020, 2021, 2022, 2023, 2026)}
ROLES = {'candidate', 'control', 'parent', 'reverse', 'base'}
SCHEMA = 'fire53_historical_cash_start_v1'


def is_source_plan(plan):
    execution = plan['execution']
    source = execution.get('independent_signal_source_ref')
    return (plan['runner'] == 'historical' and plan['lane'] == LANE and plan['definition_sha256'] == DEFINITION
            and plan['task_id'] == execution.get('run_id') == ORIGINAL_TASK
            and ORIGINAL_TRIALS.get(execution.get('cohort')) == plan['trial_id'] == execution.get('comparison_id')
            and isinstance(source, dict) and digest(source.get('sha256')) and 'verified_reuse' not in execution)


class Formations:
    def __init__(self, ref, workspace, window):
        self.ref = ref
        self.workspace = workspace
        self.proof_bytes = source_path(ref, workspace).read_bytes()
        proof = json.loads(self.proof_bytes)
        require(proof['schema'] == 'fire53_source_reconstruction_v1' and proof['item'] == ITEM
                and proof['definition_sha256'] == DEFINITION and set(proof['roles']) == ROLES
                and proof['funded_accounts'] == 0 and proof['coherent_target_full_exact'] is True,
                'FIRE53 independent formation proof differs')
        calendar = pd.DatetimeIndex(read_json(source_path(proof['calendar_ref'], workspace)))
        self.calendar = calendar
        self.sessions = calendar[(calendar >= window['start']) & (calendar <= window['end'])]
        require(len(self.sessions) > 30 and str(self.sessions[0].date()) == window['start']
                and str(self.sessions[-1].date()) == window['end'], 'FIRE53 cohort leaves its source calendar')
        self.streams = {}
        for role, record in proof['roles'].items():
            frames = {name: pd.read_parquet(source_path(record[name + '_ref'], workspace))
                      for name in ('targets', 'receipt')}
            require(len(frames['targets']) == record['rows'], 'FIRE53 target reference row count differs', role=role)
            targets, receipt = (crop_coherent_frame(frames[name], calendar, **window) for name in ('targets', 'receipt'))
            decisions = pd.DatetimeIndex(receipt.formation_date)
            mode = 'deployed_daily_carry' if role == 'base' else 'formation60'
            require(len(decisions) and decisions.is_unique and decisions.is_monotonic_increasing
                    and pd.DatetimeIndex(targets.formation_date.unique()).equals(decisions)
                    and record['mode'] == mode and set(receipt.economic_policy) == {mode},
                    'FIRE53 frozen formation stream policy or dates differ', role=role)
            self.streams[role] = targets, {'receipt': receipt, 'mode': mode, 'decisions': decisions}


class RebuiltFormations(Formations):
    evidence_key = 'independent_fire53_signal_source'
    formation_source = 'independent_fire53_and_i9a3_sources'

    def __init__(self, execution, plan, gold, workspace):
        from .historical_replay import logical_account

        cohort = execution['cohort']
        require(execution['run_id'] == ORIGINAL_TASK and execution['comparison_id'] == ORIGINAL_TRIALS.get(cohort)
                and plan['lane'] == LANE and plan['initial_cash'] == 1e6
                and plan['delivery_contract']['base_provider']['strategy_id'] == BASE
                and any(row['item_id'] == ITEM and row['formula_key'] == 'bank_fire_cashflow:fire53:payment_month_complement:v1'
                        for row in plan['experiments']) and 'verified_reuse' not in execution,
                'FIRE53 reconstruction is outside the original funded comparison contract')
        sessions = plan['delivery_contract']['sessions']
        super().__init__(execution['independent_signal_source_ref'], workspace, {'start': sessions[0], 'end': sessions[-1]})
        require(self.sessions.strftime('%Y-%m-%d').tolist() == sessions, 'FIRE53 original cohort calendar changed')
        self.slots = {}
        for name, original in gold.items():
            role, _ = logical_account(name, plan)
            role = 'base' if role.startswith('base:') else role
            self.slots[name] = role
            targets, details = self.streams[role]
            identity = original['identity']
            require(identity['targets'] == runner.frame_identity(targets)
                    and identity['formation_receipt'] == runner.frame_identity(details['receipt'])
                    and identity['decision_dates'] == [str(date) for date in details['decisions']],
                    'FIRE53 freshly formed inputs differ from the original account', role=name)
        require(set(self.slots.values()) == ROLES, 'FIRE53 original account role set differs')

    def for_account(self, name):
        return self.streams[self.slots[name]]


def load_new(execution):
    from .historical_replay import _load
    from .historical_replay_legacy import NativeCampaign

    cohort = execution['cohort']
    require(execution['schema'] == SCHEMA and execution['item'] == ITEM and cohort in NEW_COHORTS,
            'Unknown FIRE53 historical cash-start scope')
    origin = execution['original_execution']
    require(origin['run_id'] == ORIGINAL_TASK and origin['cohort'] == 'continuous'
            and origin['comparison_id'] == ORIGINAL_TRIALS['continuous'], 'FIRE53 cash-start carrier differs')
    workspace, plan, request, _, _, gold, _, _, _ = _load({**origin, 'mandate_ref': execution['mandate_ref']})
    base = plan['delivery_contract']['base_provider']
    require(plan['initial_cash'] == 1e6 and plan['lane'] == LANE and request['experiment']['item_id'] == ITEM
            and base['strategy_id'] == BASE and {row['identity']['engine'] for row in gold.values()} == {'PeriodFIRE'},
            'FIRE53 cash-start original carrier or financing differs')
    window = execution['window']
    formations = Formations(execution['source_proof_ref'], workspace, window)
    year = int(cohort.removeprefix('cash_start_'))
    expected = formations.calendar[formations.calendar.year == year]
    require(formations.sessions.equals(expected) and (year != 2026 or window['end'] == '2026-09-30'),
            'FIRE53 cash-start cutoff changed')
    carrier = NativeCampaign(plan, {**request, 'window': window}, base, workspace, execution=origin)
    return plan, formations, carrier, request['constraints']


def prepare_new_roles(plan, formations, carrier, constraints):
    roles = {}
    for role in sorted(ROLES):
        adapter, expected, native = carrier.prepare('__base__' if role == 'base' else role, 'PeriodFIRE')
        targets, rebuilt = formations.streams[role]
        require(adapter.initial_cash == 1e6 and adapter.evaluation_sessions.equals(formations.sessions)
                and rebuilt['mode'] == native['mode'], 'FIRE53 cash-start account binding differs', role=role)
        pd.testing.assert_frame_equal(targets, expected, check_exact=True)
        pd.testing.assert_frame_equal(rebuilt['receipt'], native['receipt'], check_exact=True)
        details = {**native, **rebuilt}
        adapter.preflight(targets, details)
        if role != 'base':
            details['_implementation_check'] = prepare_check(
                adapter, targets, details, formations.sessions, constraints,
                historical_admission=plan['historical_supplement'])
        roles[role] = adapter, targets, details
    return roles


def _run(execution, output, replay_receipt=None):
    with historical_catalog_scope(execution['original_execution']):
        plan, formations, carrier, constraints = load_new(execution)
        roles = prepare_new_roles(plan, formations, carrier, constraints)
        return run_new_cash_starts(execution, output, replay_receipt, plan, formations, carrier, roles,
                                   proof_key='independent_fire53_signal_source', audit_version=SCHEMA)


def run_new_cash_starts(execution, output, replay_receipt, plan, formations, carrier, roles, *, proof_key, audit_version):
    from .historical_replay import _participation, logical_account

    start, cpu = perf_counter(), process_time()
    checking = replay_receipt is not None
    cost_policy = execution.get('cost_policy')
    if cost_policy is not None:
        require(cost_policy == FIRE_LIVE_DAILY_COST, 'FIRE cash-start cost policy differs')
    identity_sha = canonical_hash(execution)
    if checking:
        require(replay_receipt['execution_sha256'] == identity_sha, 'FIRE53 cash-start replay identity differs')
    store = RunStore(output)
    proof_path = output / 'independent-signal-proof.json'
    if checking:
        require(proof_path.read_bytes() == formations.proof_bytes, 'FIRE53 cash-start source proof differs')
    else:
        proof_path.write_bytes(formations.proof_bytes)
    books, evidence, returns, activity = {}, [], {}, {}
    audited_aliases = {}
    independent_checks = 0
    role_counts = Counter(row['account_id'] for row in replay_receipt['accounts'].values()) if checking else {}
    jobs = {name: (role, cost, delay, withdrawal) for name, role, cost, delay, withdrawal in plan['account_jobs']}
    jobs.update({'base:' + name: ('base', cost, delay, withdrawal)
                 for name, (role, cost, delay, withdrawal) in tuple(jobs.items()) if role == 'candidate'})
    files = {role: {**runner.computation_identity(adapter), **getattr(carrier, 'computation_files', {}),
                    'account_adapter': file_hash(adapter.replay.__func__.__code__.co_filename),
                    'account_auditor': file_hash(adapter.audit.__func__.__code__.co_filename),
                    proof_key: formations.ref['sha256']}
             for role, (adapter, _, _) in roles.items()}
    for name, (stream, cost, delay, withdrawal) in jobs.items():
        adapter, targets, details = roles[stream]
        kwargs = {'cost': cost, 'delay': delay, 'withdrawal': withdrawal}
        identity = runner.account_identity(adapter, targets, details, **kwargs, computation_files=files[stream])
        cost_options = {}
        if cost_policy is not None:
            require(cost in (1., 2.), 'FIRE cash-start cost scenario differs')
            cost_options = {'slippage_bps': int(5 * cost), 'statutory_fixed': True}
            identity.update(cost_policy=cost_policy, **cost_options)
        aid = canonical_hash(identity)
        relative = Path('accounts') / aid
        manifest_path = output / relative / 'manifest.json'
        if not checking and aid not in {row['account_id'] for row in books.values()}:
            tables, audit = adapter.replay(targets, details, account_id=aid, **kwargs, **cost_options)
            audit = _participation(tables, audit, identity)
            require(audit['status'] == 'passed' and set(plan['delivery_contract']['required_tables']) <= set(tables),
                    'FIRE53 cash-start full account audit failed', role=name)
            store.save_account(aid, tables, identity, audit)
        books[name] = {'account_id': aid, 'manifest_sha256': file_hash(manifest_path)}
        if checking:
            require(books[name] == replay_receipt['accounts'][name], 'FIRE53 cash-start account identity differs', role=name)
            key = aid, books[name]['manifest_sha256']
            if key in audited_aliases:
                frozen, formation, paths, series, facts = audited_aliases[key]
            else:
                tables, manifest = store.load_account(aid, identity, required=True)
                independent_checks += 1
                audit = _participation(tables, adapter.audit(tables, targets, cost, **cost_options), identity)
                require(audit['status'] == 'passed' and json_value(audit) == manifest['audit'],
                        'FIRE53 cash-start independent audit differs', role=name)
                frozen, formation = tables['frozen_targets'], tables['formation_receipt']
                paths = [(relative / 'manifest.json').as_posix(), proof_path.name,
                         *((relative / ref['file']).as_posix() for ref in manifest['tables'].values())]
                series = session_returns(tables['daily_equity'], formations.sessions)
                facts = account_activity(tables)
                if role_counts[aid] > 1:
                    audited_aliases[key] = frozen, formation, paths, series, facts
            pd.testing.assert_frame_equal(frozen, targets, check_exact=True)
            pd.testing.assert_frame_equal(formation, details['receipt'], check_exact=True)
            role, scenario = logical_account(name, plan)
            evidence.append({'role': role, 'cohort': execution['cohort'], 'scenario': scenario, 'computation_id': aid,
                             'evidence': paths})
            returns[role, scenario] = series
            activity[name] = dict(facts)
            if cost_options:
                activity[name]['slippage_bps'] = cost_options['slippage_bps']
            if details.get('warmup_only'):
                activity[name]['warmup_only'] = True
    timings = {'wall_seconds': perf_counter() - start, 'cpu_seconds': process_time() - cpu}
    if not checking:
        require(len(books) == len(jobs), 'FIRE cash-start account set differs')
        return {'execution_sha256': identity_sha, 'accounts': books, 'new_accounts': len({row['account_id'] for row in books.values()}),
                'reused_verified_accounts': 0, 'replay_input': 'reconstructed_formation', **timings}
    require(books == replay_receipt['accounts'], 'FIRE53 cash-start account set differs on readback')
    evaluation = {'source_proof_ref': formations.ref, 'initial_cash': 1e6, 'window': execution['window'],
                  'cohort': execution['cohort'], 'item': execution['item'], 'activity': activity,
                  'comparisons': {role + '/' + scenario: paired_metrics(returns['candidate', scenario], series)
                                  for (role, scenario), series in returns.items() if role != 'candidate'},
                  'qualification': {'basis': 'new_historical_cash_start', 'published_first_vintage_verified': False,
                                    'independent_confirmation': False, 'production_adoption_certified': False}}
    if cost_policy is not None:
        evaluation['cost_policy'] = cost_policy
        evaluation['qualification']['limitations'] = ['daily_open_proxy_no_intraday_replay']
        audit_version = 'fire_cash_start_live_daily_cost_v1'
    write_json(output / 'evaluation.json', evaluation)
    return {'audit_version': audit_version, 'accounts': evidence, 'evaluation': evaluation,
            'independent_account_checks': independent_checks, **timings}


def account_activity(tables, *, initial_cash=1e6):
    equity = tables['daily_equity']
    orders = tables['orders']
    paid = tables['corporate_actions']
    paid = paid.loc[paid.phase.isin(('pay_close', 'weekend_pay_open')) & paid.cash.gt(0)]
    household = household_cash(tables, initial_cash)
    withdrawals = equity.loc[equity.withdrawal_cny.ne(0) | equity.unmet_withdrawal_cny.ne(0)]
    by_month = paid.groupby(pd.to_datetime(paid.trade_date).dt.strftime('%Y-%m')).cash.sum()
    last = equity.iloc[-1]
    summary = {'end_nav_cny': float(last.nav_cny), 'end_wealth_cny': float(last.total_wealth_cny),
            'mean_cash_fraction': float((equity.cash_cny / equity.nav_cny).mean()), 'fees_cny': household['trade_fee_cny'],
            'tax_cny': household['tax_paid_cny'], 'filled_orders': int(orders.fill_quantity.ne(0).sum()),
            'paid_withdrawals_cny': float(equity.withdrawal_cny.sum()),
            'unmet_withdrawals_cny': float(equity.unmet_withdrawal_cny.sum()),
            'forced_sales': int(equity.forced_sale_count.sum()), 'reserve_breach_days': int(equity.reserve_breach.sum()),
            'gross_paid_dividends_cny': household['cash_paid_cny'],
            'net_paid_dividends_cny': household['cash_paid_cny'] - household['tax_paid_cny'],
            'net_paid_coverage': household['net_paid_coverage'],
            'paid_dividends_by_month_cny': by_month.to_dict(),
            'withdrawal_dates': [str(day.date()) for day in pd.to_datetime(withdrawals.trade_date)]}
    if 'slippage_cny' in orders:
        summary['slippage_cny'] = float(orders.slippage_cny.sum())
    return summary


def replay(execution, output):
    return _run(execution, output)


def verify(execution, output, receipt):
    return _run(execution, output, receipt)
