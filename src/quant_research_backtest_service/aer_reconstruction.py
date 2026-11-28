"""Fund independently reconstructed ETF targets on an admitted historical market."""
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research import runner
from quant_research.adapters.storage import RunStore, file_hash, json_value, read_json, write_json
from quant_research.continuity.contracts import require
from quant_research.continuity.representative import compare_account_tables
from quant_research.core.evaluation import paired_metrics, session_returns
from quant_research.core.experiment import canonical_hash
from quant_research_signals import aer_historical
from .historical_readback import OriginalTables
from .historical_replay import _Accounts
from .historical_replay_catalog import historical_catalog_scope

SCENARIOS = {'normal': (1., 1), 'cost': (4., 1), 'delay': (1., 2)}
ORIGINAL_NAMES = {'candidate': 'candidate', 'matched': 'control', 'deployed': 'base:candidate'}
FIXED_ROLES = {'AER235-02-R2': {'fixed_five_year', 'fixed_ten_year'}, 'AER232-04': {'fixed_dividend'}}
DEFINITIONS = {'AER235-02-R2': '98e5b919c797af05afbabc5d0000ea218d528cd7c83509c342d0357667c5686d',
               'AER232-04': '4b2490adc34aaa92df79ad068b2fbbd1e18a2470e334734bd0511f3e88352340'}


def pinned(ref):
    path = Path(ref['path'])
    require(path.is_file() and path.stat().st_size == ref['bytes'] and file_hash(path) == ref['sha256'],
            'ETF reconstruction input differs', path=str(path))
    return path


def load_inputs(execution):
    require(execution['schema'] == 'aer_reconstruction_v1', 'unknown reconstruction contract')
    template = read_json(pinned(execution['market_plan_ref']))
    item = execution['item']
    reference = execution['original_comparison']
    formation = read_json(pinned(execution['formation_ref']))
    require(template['runner'] == 'historical' and template['lane'] == 'adaptive_etf_rotation'
            and template['execution']['cohort'] == execution['cohort'] == formation['cohort']
            and formation['item'] == item and formation['candidate_id'] == DEFINITIONS[item]
            and set(formation['roles']) == set(ORIGINAL_NAMES) | FIXED_ROLES[item]
            and formation['signal_code_ref']['sha256'] == file_hash(Path(aer_historical.__file__)),
            'ETF reconstruction market, roles or calendar differs')
    if reference:
        require(template['definition_sha256'] == DEFINITIONS[item], 'wrong original ETF strategy')
    else:
        require(item == 'AER232-04' and execution['cohort'] == 'cash_start_2020'
                and template['definition_sha256'] == DEFINITIONS['AER235-02-R2'], 'unsupported unpaired market')
    return template['execution'], formation


def form_targets(formation, adapter):
    sources = formation['source_evidence']['risk_sources']
    returns = pd.read_parquet(pinned(sources['returns'])).set_index('trade_date')
    observed = pd.read_parquet(pinned(sources['observed'])).set_index('trade_date')
    base, _ = adapter.base_targets()
    require(base.columns.tolist() == formation['execution_codes'] and returns.columns.tolist() == formation['math_codes']
            and observed.columns.equals(returns.columns) and observed.index.equals(returns.index)
            and base.loc[:, base.columns.difference(returns.columns)].eq(0).all().all(),
            'ETF source markets, order or Base exposures differ')
    method = aer_historical.duration_cost_hurdle if formation['item'] == 'AER235-02-R2' else aer_historical.style_volatility_regime
    targets, _ = method(base.loc[:, returns.columns], returns, observed)
    targets['candidate'] = targets.pop('information')
    targets['deployed'] = base
    return {role: frame.reindex(columns=base.columns, fill_value=0.).rename_axis(None) for role, frame in targets.items()}


def role_inputs(refs, adapter):
    targets = pd.read_parquet(pinned(refs['targets_ref'])).set_index('formation_date').rename_axis(None)
    receipt = pd.read_parquet(pinned(refs['receipt_ref']))
    decisions = pd.DatetimeIndex(read_json(pinned(refs['details_ref']))['decisions'])
    require(targets.index.equals(adapter.sessions) and targets.columns.equals(adapter.quotes['close'].columns)
            and decisions.equals(targets.index)
            and np.isfinite(targets.to_numpy()).all() and targets.ge(0).all().all()
            and targets.sum(axis=1).le(1.0000000001).all(), 'ETF reconstruction target, dates or gross outside contract')
    details = {'decisions': decisions, 'receipt': receipt}
    adapter.preflight(targets, details)
    return targets, details


def perform(execution, output, replay_receipt=None):
    market, formation = load_inputs(execution)
    checking = replay_receipt is not None
    if checking:
        require(replay_receipt['execution_sha256'] == canonical_hash(execution), 'ETF replay belongs to another plan')
    origin = OriginalTables()
    store = RunStore(output)
    outputs, accounts, returns, comparisons, books, activity = {}, [], {}, {}, {}, {}
    with historical_catalog_scope(market):
        workload = _Accounts(market, output, original_tables=origin)
        adapter, _, _, _, template_id = workload.by_name('candidate')
        require(adapter.initial_cash == 50000., 'ETF historical funding changed')
        files = template_id['computation_files']
        formed = None if checking else form_targets(formation, adapter)
        for role, refs in formation['roles'].items():
            targets, details = role_inputs(refs, adapter)
            if formed is not None:
                pd.testing.assert_frame_equal(formed[role], targets, check_exact=True)
                targets = formed[role]
            for scenario, (cost, delay) in SCENARIOS.items():
                options = dict(cost=cost, delay=delay, withdrawal=False)
                identity = runner.account_identity(adapter, targets, details, **options, computation_files=files)
                aid = canonical_hash(identity)
                name = role + '/' + scenario
                outputs[name] = {'account_id': aid}
                if not checking:
                    if aid not in books:
                        tables, audit = adapter.replay(targets, details, account_id=aid, **options)
                        saved_tables = {key for key, value in tables.items() if isinstance(value, pd.DataFrame)}
                        require(audit['status'] == 'passed' and saved_tables == set(adapter.account_tables),
                                'incomplete ETF account', status=audit['status'], tables=sorted(saved_tables))
                        store.save_account(aid, tables, identity, audit)
                        books[aid] = True
                    continue
                require(replay_receipt['accounts'].get(name) == outputs[name], 'ETF book input differs on readback')
                if aid not in books:
                    tables, manifest = store.load_account(aid, identity, required=True)
                    independent = adapter.audit(tables, targets, cost)
                    require(json_value(independent) == manifest['audit'] and independent['status'] == 'passed',
                            'ETF independent audit differs')
                    pd.testing.assert_frame_equal(tables['frozen_targets'], targets.rename_axis('formation_date').reset_index(), check_exact=True)
                    pd.testing.assert_frame_equal(tables['formation_receipt'], details['receipt'], check_exact=True)
                    books[aid] = tables, manifest
                tables, manifest = books[aid]
                prefix = 'accounts/' + aid + '/'
                evidence = [prefix + 'manifest.json', 'formation.json']
                evidence.extend(prefix + ref['file'] for ref in manifest['tables'].values())
                accounts.append(dict(role=role, scenario=scenario, cohort=execution['cohort'], computation_id=aid, evidence=evidence))
                returns[role, scenario] = session_returns(tables['daily_equity'], adapter.sessions)
                orders = tables['order_ledger']
                fills = orders.loc[orders.filled_shares.ne(0)]
                eligible_dates = (pd.DatetimeIndex(details['receipt'].loc[details['receipt'].risk_ready, 'formation_date'])
                                  if 'risk_ready' in details['receipt'] else adapter.sessions)
                active = fills.loc[pd.to_datetime(fills.signal_date).isin(eligible_dates)]
                equity = tables['daily_equity']
                activity[name] = {'filled_orders': len(fills), 'commission_cny': float(equity.commission_cny.sum()),
                                  'mean_cash_fraction': float(equity.cash_weight.mean()),
                                  'ready_day_fills_by_asset': {str(k): int(v) for k, v in active.ts_code.value_counts().items()},
                                  'capacity_passed': manifest['audit']['capacity']['daily_adv_passed']}
                if execution['original_comparison'] and role in ORIGINAL_NAMES:
                    old_name = ORIGINAL_NAMES[role] + ('' if scenario == 'normal' else '_' + scenario)
                    old = workload.gold[old_name]
                    folder, old_manifest, _ = workload.original_manifest(old_name)
                    original = origin.account(folder, old_manifest, workload.workspace)
                    # Formation receipts also carry program-specific diagnostics. Financial books and
                    # target weights receive separate exact comparisons against the original account.
                    match = {}
                    for key in sorted(tables):
                        try:
                            compare_account_tables({key: tables[key]}, {key: original[key]}, account_id=aid, identity=identity,
                                                   reference_id=old['account_id'], reference_identity=old['identity'])
                            match[key] = True
                        except AssertionError:
                            match[key] = False
                    comparisons[name] = match
    if not checking:
        write_json(output / 'formation.json', read_json(pinned(execution['formation_ref'])))
        return {'execution_sha256': canonical_hash(execution), 'accounts': outputs, 'new_accounts': len(books),
                'reused_verified_accounts': 0, 'replay_input': 'reconstructed_targets'}
    require(outputs == replay_receipt['accounts'], 'ETF reconstructed accounts differ')
    pairs = {role + '/' + scenario: paired_metrics(returns['candidate', scenario], series)
             for (role, scenario), series in returns.items() if role != 'candidate'}
    return {'audit_version': 'aer-reconstruction-v1', 'accounts': accounts,
            'evaluation': {'original_table_exact': comparisons, 'comparisons': pairs, 'activity': activity,
                           'initial_cash': 50000, 'cohort': execution['cohort'], 'item': execution['item'],
                           'original_comparison': execution['original_comparison'], 'formation_ref': execution['formation_ref'],
                           'qualification': 'historical diagnostic; exposed window; engineering signature; first vintage and actual opening depth unverified'}}


def replay(execution, output):
    return perform(execution, output)


def verify(execution, output, receipt):
    return perform(execution, output, receipt)
