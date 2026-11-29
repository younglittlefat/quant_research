"""Admit source-rebuilt FIRE reserve accounts to the isolated engineering queue."""

import argparse
from pathlib import Path
import sys
import traceback


PERIODS = {'cash_start_2020': ('2020-01-02', '2020-12-31'), 'cash_start_2021': ('2021-01-04', '2021-12-31'),
           'cash_start_2022': ('2022-01-04', '2022-12-30'), 'cash_start_2023': ('2023-01-03', '2023-12-29'),
           'cash_start_2024': ('2024-01-02', '2024-12-31'), 'cash_start_2025': ('2025-01-02', '2025-12-31'),
           'cash_start_2026': ('2026-01-05', '2026-09-30'), 'continuous': ('2020-01-02', '2026-09-30')}


def prepare_carrier(origin, proof, destination, store):
    from quant_research.adapters.storage import read_json, write_json
    from quant_research_backtest_service.historical_replay_catalog import _registered_objects
    from quant_research_backtest_service.historical_replay_inventory import _ref

    catalog = read_json(origin['archive_catalog_ref']['path'])
    targets = read_json(store.resolve(proof['catalog_sha256']))['items'][proof['item']]['directions']
    digests = {row[name]['sha256'] for row in targets.values() for name in ('targets_ref', 'receipt_ref')}
    objects = _registered_objects(store, digests)
    write_json(destination, {**catalog, 'objects': {**catalog['objects'], **objects}})
    return {**origin, 'archive_catalog_ref': _ref(destination)}


def old_descriptor(row, templates, workspace, root, store):
    from quant_research_backtest_service.historical_replay_inventory import (classify_historical_cell,
                                                                              direct_native_operator_cell)

    if old := templates.get(row['comparison_id']):
        if old['definition_sha256'] == row['candidate_id'] and all(old['execution'][key]['sha256'] == row[key]['sha256']
                                                                   for key in ('plan_ref', 'result_ref', 'workload_ref')):
            return old['execution'], [{'cohort': c['cohort'], 'scenario': c['scenario'], 'role': c['role']}
                                      for c in old['accounts']]
    recipe = classify_historical_cell(row, workspace)
    result = (recipe if recipe['state'] == 'descriptor_ready' else
              direct_native_operator_cell(recipe, workspace, root, store=store, capture_reads=True))
    return result['execution'], [{key: c[key] for key in ('cohort', 'scenario', 'role')} for c in result['matrix']]


def admit_item(path, evidence, original, origin, registered, workspace, store, root, settings, wanted, independent,
               share_exchange=None, requested_endpoint=None):
    from quant_research.adapters.storage import read_json, write_json
    from quant_research.continuity.contracts import require
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.historical_fire_reserve import (EXCHANGE_DESCRIPTORS, FRESH_SCHEMA, LANE,
                                                                         R8_EXCHANGE_PREDECESSORS, SOURCE_SCHEMA, TASK,
                                                                         load_new, prepare_new_roles)
    from quant_research_backtest_service.historical_replay import _Accounts, logical_account
    from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope
    from quant_research_backtest_service.historical_replay_inventory import _ref
    from quant_research_backtest_service.protocol import PlanRegistry, canonical_bytes, plan_filename
    from admit import publish
    from carry_fire_reserve_plans import original_cas

    proof = read_json(path)
    item, definition = proof['item'], proof['definition_sha256']
    evidence = evidence / item
    evidence.mkdir(parents=True, exist_ok=True)
    fresh_carrier = prepare_carrier(origin, proof, evidence / 'cash-start-carrier-catalog.json', store)
    source = _ref(path)
    summary = []

    for cohort in wanted:
        start, end = PERIODS[cohort]
        cells = [row for row in original if row['candidate_id'] == definition and row['cohort'] == cohort
                 and (row['start'], row['end']) == (start, end) and row['run_id'] in
                 {'research-period-fire-20261009', 'research-selected-history-fire-20261112'}]
        completed = [row for row in cells if row['status'] == 'completed' and row['economic_review']]
        try:
            attempts = []
            exact = False
            if completed and not share_exchange:
                # Prefer already-registered original identities where multiple
                # completed historic attempts exist. Check every alternate if
                # the preferred attempt has nonidentical source bindings.
                candidates = sorted(completed, key=lambda cell: cell['comparison_id'] not in registered)
                for cell in candidates:
                    try:
                        execution, matrix = old_descriptor(cell, registered, workspace, evidence / 'original-material', store)
                        execution = {**execution, 'fire_reserve_exact': SOURCE_SCHEMA, 'independent_signal_source_ref': source}
                        execution.pop('verified_reuse', None)
                        with historical_catalog_scope(execution):
                            comparison = _Accounts(execution)
                            for name in comparison.accounts:
                                comparison.by_name(name)
                                comparison.original_manifest(name)
                        objects, missing = original_cas(store, execution)
                        execution['restored_source_refs'] = {**execution.get('restored_source_refs', {}), **objects}
                        trial, task = execution['comparison_id'], execution['run_id']
                        revision, runner = execution['plan_ref']['sha256'], 'historical'
                        exact = True
                        break
                    except Exception as exc:
                        attempts.append({'comparison_id': cell['comparison_id'], 'error': repr(exc), 'traceback': traceback.format_exc()})
                else:
                    if not independent:
                        raise RuntimeError(attempts)
            if not exact:
                execution = {'schema': FRESH_SCHEMA, 'item': item, 'definition_sha256': definition,
                             'cohort': cohort, 'window': {'start': start, 'end': end},
                             'source_proof_ref': source, 'account_carrier': fresh_carrier}
                if share_exchange:
                    descriptor = read_json(share_exchange)
                    registered_ref = _ref(share_exchange)
                    if descriptor.get('event_id') == '002013_20230316':
                        require(item == 'FIRE73-05' and not completed and requested_endpoint in descriptor['endpoints'],
                                'FIRE73 share exchange requires a frozen endpoint and a new standard cash start')
                        endpoint = requested_endpoint
                        amendment = {'event_id': descriptor['event_id'], 'comparison_id': None}
                    else:
                        endpoint = descriptor['event']['endpoint']
                        original_id = R8_EXCHANGE_PREDECESSORS.get(cohort)
                        require(item == 'FIRE-R8-01' and original_id in {c['comparison_id'] for c in completed}
                                and registered_ref['sha256'] == EXCHANGE_DESCRIPTORS.get(endpoint)
                                and requested_endpoint in (None, endpoint),
                                'Share exchange amendment requires the known affected original and a frozen endpoint')
                        amendment = {'comparison_id': original_id}
                    execution['share_exchange_amendment'] = {**amendment, 'endpoint': endpoint,
                                                               'descriptor_ref': registered_ref}
                if attempts:
                    gap = evidence / (cohort + '-original-contract-unavailable.json')
                    write_json(gap, {'item': item, 'cohort': cohort, 'original_comparisons': attempts})
                    execution['original_contract_gap_ref'] = _ref(gap)
                with historical_catalog_scope(fresh_carrier):
                    plan, formations, carrier, constraints = load_new(execution)
                    roles = prepare_new_roles(plan, formations, carrier, constraints)
                jobs = plan['account_jobs']
                names = [name for name, *_ in jobs] + ['base:' + name for name, role, *_ in jobs if role == 'candidate']
                matrix = [dict(cohort=cohort, **dict(zip(('role', 'scenario'), logical_account(name, plan), strict=True)))
                          for name in names]
                require(set(roles) == {role for _, role, *_ in jobs} | {'base'}, 'FIRE reserve cash-start roles differ')
                trial, task, revision, runner = f'{TASK}:{item}:{cohort}', TASK, canonical_hash(execution), 'fire_reserve_reconstruction'
                if share_exchange:
                    trial += ':share_exchange_' + endpoint
            approved = dict(schema='qr-backtest-plan-v1', trial_id=trial, task_id=task, lane=LANE,
                            definition_sha256=definition, plan_revision=revision, build_sha256=settings['build_sha256'],
                            principals=['research'], runner=runner, execution=execution, accounts=matrix, disclosure='owner')
            PlanRegistry([approved])
            prospective = root / 'plans' / plan_filename(trial, definition)
            publish(prospective.parent, prospective.name, canonical_bytes(approved))
            row = {'item': item, 'cohort': cohort, 'runner': runner, 'plan_ref': _ref(prospective), 'roles': len(matrix),
                   'old_comparisons': [cell['comparison_id'] for cell in cells], 'status': 'admitted'}
        except Exception as exc:
            row = {'item': item, 'cohort': cohort, 'status': 'preflight_failed', 'error': repr(exc),
                   'traceback': traceback.format_exc()}
        write_json(evidence / (cohort + '.json'), row)
        summary.append(row)
        print({k: v for k, v in row.items() if k != 'traceback'}, flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--central-cells', type=Path, required=True)
    parser.add_argument('--carrier', type=Path, required=True)
    parser.add_argument('--source-proof', type=Path, required=True, nargs='+')
    parser.add_argument('--prior-release', type=Path, required=True)
    parser.add_argument('--cohort', choices=PERIODS, nargs='+', default=list(PERIODS))
    parser.add_argument('--independent-after-original-gap', action='store_true',
                        help='Admit an independent same-window study only if original replay is unavailable')
    parser.add_argument('--share-exchange-descriptor', type=Path,
                        help='Admit a frozen integer exchange endpoint for an affected FIRE reserve cohort')
    parser.add_argument('--share-exchange-endpoint', choices=('floor', 'ceil'))
    args = parser.parse_args()
    release = args.release.resolve(strict=True)
    sys.path.insert(0, str(release / 'src'))
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import read_json, write_json
    from quant_research.continuity.contracts import require
    from quant_research_backtest_service.historical_fire_reserve import LANE, PREFIX

    settings = read_json(release / 'installation.json')
    require(settings['environment'] == 'engineering' and settings['store_prefix'] == PREFIX,
            'FIRE reserve must use the isolated engineering release')
    cells = read_json(args.central_cells)
    require(not cells['source_errors'], 'FIRE reserve original delivery source has errors')
    templates = {}
    for path in (args.prior_release / 'plans').glob('*.json'):
        plan = read_json(path)
        if plan['lane'] == LANE and plan['runner'] == 'historical':
            templates[plan['trial_id']] = plan
    workspace = Path(__file__).resolve().parents[2]
    carrier = read_json(args.carrier)['cash_start_2020']
    origin = {**carrier['original_execution'], 'mandate_ref': carrier['mandate_ref']}
    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=False)
    store = CentralStore()
    rows = []
    for path in args.source_proof:
        rows.extend(admit_item(path.resolve(strict=True), evidence, cells['rows'], origin, templates, workspace, store,
                               release, settings, args.cohort, args.independent_after_original_gap,
                               args.share_exchange_descriptor, args.share_exchange_endpoint))
    write_json(evidence / 'admission.json', {'rows': rows})


if __name__ == '__main__':
    main()
