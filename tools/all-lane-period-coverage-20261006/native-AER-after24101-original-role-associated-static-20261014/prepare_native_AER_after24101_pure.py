"""Root-only PURE checks of the fourteen original annual scopes after AER241-01. Default STOP.

No replay, account execution, representative run, research write or Source mutation.
The Parent must freeze Source180 requests/checkpoint first; this tool creates none.
"""
from pathlib import Path
from copy import deepcopy
from datetime import datetime, timezone
import argparse
import importlib.util
import os
import sys
import time
import traceback
import native_after24101_context as context

P = Path('D:/git/quant-research-period-coverage-20261006')
B = 'all-lane-period-coverage-20261006'
T = P / 'tools/research' / B
SELECTION = context.SELECTION
SELECTION_SHA = context.SELECTION_SHA
OUTPUT_NAME = context.PURE_NAME
EXPECTED = context.EXPECTED
SCENARIOS = (('', 1., 1), ('_cost', 4., 1), ('_delay', 1., 2))


def main(args):
    # CLI opt-in is not a fresh-state substitute. All following refs are mandatory.
    assert Path.cwd().resolve() == P.resolve()
    assert Path(sys.executable).resolve() == Path('D:/miniconda3/envs/backtesting/python.exe').resolve()
    assert Path(os.environ.get('PYTHONPATH', '')).resolve() == (P / 'src').resolve()
    sys.path.insert(0, str(T))
    import quant_research
    assert Path(quant_research.__file__).resolve().is_relative_to(P / 'src')
    import pandas as pd
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import Snapshot, file_hash, json_value, read_json, write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import canonical_hash, runtime_identity
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.implementation import prepare_check
    from quant_research.continuity.period_coverage import implementation_constraints, supplement_admission
    from quant_research.lanes.aer_actual import ActualDailyETF
    from quant_research import runner
    from archive_c112_and_adopt_c113 import archive

    def ref(path):
        path = Path(path).resolve()
        return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}

    def verified_path(r):
        assert file_hash(r['path']) == r['sha256'], r['path']
        if 'bytes' in r:
            assert Path(r['path']).stat().st_size == r['bytes'], r['path']
        return Path(r['path'])

    def read(r):
        return read_json(verified_path(r))

    selection_ref = {'path': str(SELECTION), 'sha256': SELECTION_SHA}
    selected, definitions, original_cases = context.load_selection()
    context.origin_signal_inputs()
    expected_cases = {(c['item_id'], c['cohort']): c for c in original_cases}
    assert len(expected_cases) == 14 and ('AER241-01','cash_start_2025') not in expected_cases and ('AER241-01','cash_start_2026') not in expected_cases
    input_link_ref = {'path': args.fresh_input_link, 'sha256': args.fresh_input_link_sha256}
    link = read(input_link_ref)
    inputs, input_archive = read(link['result_ref']), read(link['archive_ref'])
    assert input_archive['status'] == 'passed' and input_archive['proof_ref'] == link['result_ref']
    assert inputs['schema'] == 'Root_frozen_AER_after24101_exact14_PURE_v1'
    assert inputs['status'] == 'frozen_fresh_requests_only_no_pure_or_funds'
    assert inputs['parent_author'] == '/root' and inputs['Source_version'] == 180
    assert inputs['selection_ref']['sha256'] == SELECTION_SHA
    assert read(inputs['selection_ref']) == selected
    assert inputs['financial_calls'] == inputs['Source_changes'] == inputs['research_ledger_writes'] == 0
    assert inputs['output_name'] == OUTPUT_NAME and len(inputs['requests']) == 14
    assert inputs['baseline_old_q_ref'] == context.BASELINE_Q
    assert inputs['selection_checks_ref'] == ref(context.CHECKS)
    authorized = context.approval(inputs['Root_authorization_ref'], 'pure_prepare', selected)
    assert authorized['current_checkpoint'] == inputs['before']
    mandate, provider = read(inputs['current_mandate_ref']), read(inputs['current_provider_ref'])
    verified_path(inputs['current_validation_ref'])
    assert mandate['benchmarks'][mandate['target']] == provider
    baseline = read(selected['Source180_snapshot_only']['current_provider_ref'])
    for key in ('entrypoint', 'function', 'config', 'strategy_id'):
        assert provider[key] == baseline[key], ('Original Source180 target baseline changed', key)
    catalog_ref = selected['catalog_ref']
    catalog = read(catalog_ref)
    provider_catalog_ref = provider['config']['previous_provider']['config']['previous_config']['original']['catalog_ref']
    assert set(provider_catalog_ref) == {'path', 'sha256'}
    provider_catalog_path = verified_path(provider_catalog_ref)
    assert catalog_ref == {**provider_catalog_ref, 'bytes': provider_catalog_path.stat().st_size}
    assert read(provider_catalog_ref) == catalog
    assert len(catalog['codes']) == 51 and mandate['execution']['initial_cash'] == 50000
    assert mandate['execution']['cost_multiple'] == 1. and mandate['execution']['stress_cost_multiple'] == 4.
    assert mandate['execution']['delay_sessions'] == 1 and mandate['execution']['stress_delay_sessions'] == 2
    pins = read(inputs['Public_pin_proof_ref'])
    assembly = read(pins['assembly_ref'])
    guard_path = verified_path(inputs['process_guard_ref'])
    verified_path(inputs['inspected_process_receipt_ref'])
    # Parent-supplied exact guard, never a list synthesized or broadened here.
    guard_spec = importlib.util.spec_from_file_location('parent_frozen_native14_guard', guard_path)
    guard_module = importlib.util.module_from_spec(guard_spec)
    sys.modules[guard_spec.name] = guard_module
    exec(compile(guard_path.read_bytes(), str(guard_path), 'exec'), guard_module.__dict__)
    no_financial_process = guard_module.no_financial_process
    assert Path(guard_module.RECEIPT).resolve() == verified_path(inputs['inspected_process_receipt_ref']).resolve()
    assert guard_module.SHA == inputs['inspected_process_receipt_ref']['sha256']
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=P, store=store)

    def current():
        process_proof = no_financial_process()
        assert runner.code_identity() == inputs['current_code'] and runtime_identity() == inputs['current_runtime']
        status = ledger.status()
        body, _, revision = session.load_session(ledger, state=status['state'], materialize_accounts=False)
        assert status['state']['active_version'] == 180 and ledger.mandate(status['state']) == mandate
        assert body['run_id'] == inputs['run_id'] == context.RUN_ID
        assert body['started_at'] == inputs['started_at'] == context.STARTED_AT
        assert body['validation_ref'] == inputs['current_validation_ref']
        assert body['status'] == 'active' and body['scope'] == 'historical_supplement'
        assert not status['state'].get('lease') and not status['state'].get('pending') and not body.get('pending')
        assert not any(t['status'] in ('planned', 'running', 'retryable') for t in status['state']['trials'].values())
        cp = context.checkpoint(status, body, revision)
        assert cp == inputs['before'], 'Fresh Source180 checkpoint differs; no automatic refresh/retry.'
        for cell in expected_cases.values():
            assert not any(c['candidate_id'] == cell['candidate_id'] and c['window'] == cell['window'] for c in body['comparisons'])
        return body, cp, process_proof

    body, before, process_proof = current()
    frozen_requests = {}
    for cell in inputs['requests']:
        key = (cell['item_id'], cell['cohort'])
        assert key in expected_cases and key not in frozen_requests
        chosen, definition = expected_cases[key], definitions[key[0]]
        request = read(cell['request_ref'])
        assert cell['candidate_id'] == chosen['candidate_id'] and cell['window'] == chosen['window']
        assert request['experiment'] == definition['full_experiment'] and request['window'] == chosen['window']
        assert candidate_identity(request['experiment']) == chosen['candidate_id']
        assert canonical_hash(request['experiment']) == chosen['complete_experiment_sha256']
        assert request['lane'] == 'adaptive_etf_rotation' and request['execution'] == mandate['execution']
        assert request['mandate'] == mandate and request['runtime'] == inputs['current_runtime']
        assert request['require_dependency_modules'] is True
        assert request['historical_admission'] == supplement_admission([request['experiment']], body, P)
        assert request['constraints'] == implementation_constraints(mandate, body, chosen['candidate_id'], P, experiment=request['experiment'])
        frozen_requests[key] = (cell, request)
    assert set(frozen_requests) == set(expected_cases)

    D = Path(store.archive_root) / 'quant_research/working' / B / OUTPUT_NAME
    assert not D.exists(), 'Keep original failure/results; no overwrite or automatic retry.'
    D.mkdir(parents=True)
    tick, cpu = time.perf_counter(), time.process_time()
    rows, request_rows = [], []
    write_json(D / 'started.json', {'UTC': datetime.now(timezone.utc).isoformat(), 'PID': os.getpid(),
        'driver_ref': ref(__file__), 'input_link_ref': ref(args.fresh_input_link), 'selection_ref': ref(SELECTION),
        'Parent_only': True, 'financial_calls': 0, 'research_ledger_writes': 0, 'Source_changes': 0})
    write_json(D / 'checkpoint.json', {'before': before, 'process_guard_proof': process_proof,
        'process_guard_ref': inputs['process_guard_ref'], 'receipt_ref': inputs['inspected_process_receipt_ref'],
        'full_accounts_materialized': False, 'accounts_certified': False})
    try:
        with Snapshot.reuse_scope():
            for key, chosen in expected_cases.items():
                item, cohort = key
                cell, request = frozen_requests[key]
                no_financial_process()  # Keep exact ownership; lane checkpoint checked before/after batch.
                original_row = catalog['items'][item]
                assert original_row['candidate_id'] == chosen['candidate_id']
                x = prepare(provider, deepcopy(request), P, role='benchmark')
                base = x['adapter']
                assert type(base).__name__ == 'PeriodAER' and base.item_id is None
                assert base.initial_cash == 50000 and base.audit.__func__ is ActualDailyETF.audit
                assert base.__class__.__init__.__globals__['ActualDailyETF'] is ActualDailyETF
                assert file_hash(base.__class__.__init__.__globals__['__file__']) == provider['dependency_modules']['aer_period_provider']['sha256']
                assert Path(base.audit.__code__.co_filename).resolve() == P / 'src/quant_research/lanes/aer_actual.py'
                assert x['_dependency_receipt']['shared_runtime'] == inputs['current_runtime']
                assert x['targets'].index.equals(base.sessions) and list(x['targets'].columns) == catalog['codes']
                proof_ref = next(s['proof_ref'] for s in assembly['scopes'] if s['cohort'] == cohort)
                proof = read(proof_ref)
                original_base = pd.read_parquet(verified_path(proof['base_targets_ref'])).set_index('formation_date')
                original_base.index = pd.to_datetime(original_base.index)
                pd.testing.assert_frame_equal(x['targets'], original_base.reindex(columns=x['targets'].columns, fill_value=0.), check_exact=True)
                original_base_receipt = pd.read_parquet(verified_path(proof['base_receipt_ref']))
                original_base_receipt['formation_date'] = pd.to_datetime(original_base_receipt['formation_date'])
                if 'source_qualified' not in original_base_receipt:
                    original_base_receipt['source_qualified'] = 1
                # This exact Source route uses the frozen catalog's Base receipt,
                # not the differently shaped C889 model-proof receipt. No columns
                # of either evidence are dropped or made interchangeable.
                source_base_receipt = pd.read_parquet(verified_path(catalog['base_receipt_ref']))
                source_base_receipt['formation_date'] = pd.to_datetime(source_base_receipt['formation_date'])
                source_base_receipt = source_base_receipt[source_base_receipt.formation_date.isin(base.sessions)].reset_index(drop=True)
                source_base_receipt['source_qualified'] = 1
                pd.testing.assert_frame_equal(x['details']['receipt'], source_base_receipt, check_exact=True)
                route = {'item_id': item, 'cohort': cohort, 'candidate_id': chosen['candidate_id'],
                    'experiment_sha256': chosen['complete_experiment_sha256'], 'window': chosen['window'],
                    'config': {'catalog_ref': catalog_ref}}
                a = type(base)(route['config'], request['window'], item_id=item, cohort=cohort)
                assert a.sources == base.sources and a.sessions.equals(base.sessions)
                assert a.specs[0].to_dict() == request['experiment']
                assert a.role_names == ['candidate', 'matched', 'deployed_base'] and len(a.account_jobs) == 9
                directions, roles, frame_by_direction = [], [], {}
                for direction, role in enumerate(a.role_names):
                    targets, details = a.targets(item, direction)
                    assert targets.index.equals(a.sessions) and len(a.sessions) == (243 if cohort == 'cash_start_2025' else 181)
                    assert targets[list(context.ZERO_COLUMNS)].eq(0.).all().all(), 'Original seven added carrier columns must stay zero'
                    preflight = a.preflight(targets, details)
                    assert preflight['status'] == 'passed'
                    check, stored_refs = None, None
                    if role != 'deployed_base':
                        stored = catalog['cohorts'][cohort]['providers'][original_row['providers'][role]]
                        original_selected = chosen['roles'][role]['annual_record']
                        assert stored == original_selected and stored['status'] == 'prepared'
                        stored_refs = {k: stored[k] for k in ('target_ref', 'receipt_ref', 'details_ref', 'warnings_ref')}
                        for r in stored_refs.values():
                            verified_path(r)
                        original_targets = pd.read_parquet(verified_path(stored['target_ref'])).set_index('formation_date')
                        original_targets.index = pd.to_datetime(original_targets.index)
                        pd.testing.assert_frame_equal(targets, original_targets.reindex(columns=catalog['codes'], fill_value=0.), check_exact=True)
                        original_receipt = pd.read_parquet(verified_path(stored['receipt_ref']))
                        if 'source_qualified' not in original_receipt:
                            original_receipt['source_qualified'] = 1
                        pd.testing.assert_frame_equal(details['receipt'], original_receipt, check_exact=True)
                        original_details = read(stored['details_ref'])
                        for k, v in original_details.items():
                            if k not in ('decisions', 'receipt'):
                                assert json_value(details[k]) == v, ('Original details changed', item, role, k)
                        assert pd.DatetimeIndex(details['decisions']).equals(pd.DatetimeIndex(original_details['decisions']))
                        assert details['implementation']['participation'] == EXPECTED[item][direction]
                        assert set(details['implementation']['required_instruments']) == set(EXPECTED[item][direction])
                        check = prepare_check(a, targets, details, a.sessions, request['constraints'], historical_admission=request['historical_admission'])
                        assert check['status'] == 'passed'
                    else:
                        pd.testing.assert_frame_equal(targets, x['targets'], check_exact=True)
                        pd.testing.assert_frame_equal(details['receipt'], x['details']['receipt'], check_exact=True)
                    frame_by_direction[direction] = (targets, details)
                    directions.append({'direction': direction, 'economic_role': role, 'preflight': preflight,
                        'actual_implementation_check': check, 'implementation': details.get('implementation'),
                        'targets': runner.frame_identity(targets), 'receipt': runner.frame_identity(details['receipt']),
                        'original_input_refs': stored_refs})
                # Original nine jobs plus three actual PUBLIC Source target Base aliases.
                # These are preparation identities, never executed or counted as accounts.
                assert len(a.account_jobs) == 9
                for label, target_key, cost, delay, withdrawal in a.account_jobs:
                    assert withdrawal is False and target_key in a.target_directions
                    direction = a.target_directions[target_key]
                    targets, details = frame_by_direction[direction]
                    identity = json_value(runner.account_identity(a, targets, details, cost=cost, delay=delay, withdrawal=False))
                    roles.append({'role': label, 'economic_role': a.role_names[direction], 'cost': cost, 'delay': delay,
                        'prepared_native_identity': identity, 'prepared_native_id': canonical_hash(identity), 'executed': False})
                for suffix, cost, delay in SCENARIOS:
                    identity = json_value(runner.account_identity(base, x['targets'], x['details'], cost=cost, delay=delay, withdrawal=False))
                    roles.append({'role': 'Base' + suffix, 'economic_role': 'Source_target_Base', 'cost': cost, 'delay': delay,
                        'alias_of': 'reverse' + suffix, 'prepared_native_identity': identity,
                        'prepared_native_id': canonical_hash(identity), 'executed': False})
                    assert roles[-1]['prepared_native_id'] == next(r['prepared_native_id'] for r in roles if r['role'] == 'reverse' + suffix)
                assert len(roles) == 12
                out = D / item / cohort
                write_json(out / 'route.json', route)
                write_json(out / 'actual-pure.json', json_value({'status': 'passed_actual_pure_no_funds',
                    'item_id': item, 'candidate_id': chosen['candidate_id'], 'cohort': cohort, 'window': chosen['window'],
                    'request_ref': cell['request_ref'], 'route_ref': ref(out / 'route.json'), 'directions': directions,
                    'all_12_original_roles': roles, 'native_account_job_count': 9, 'Base_alias_count': 3,
                    'dependency_receipt': x['_dependency_receipt'], 'Public_Base_proof_ref': proof_ref,
                    'Source_frozen_Base_receipt_ref': catalog['base_receipt_ref'],
                    'Source_frozen_Base_receipt_exact': True,
                    'C889_mathematical_Base_targets_exact_after_original_zero_columns': True,
                    'C889_receipt_is_separate_model_proof_not_the_bound_Source_receipt': True,
                    'C889_model_receipt_identity': runner.frame_identity(original_base_receipt),
                    'Source_bound_receipt_identity': runner.frame_identity(source_base_receipt),
                    'C889_full_receipt_equality_claimed': False,
                    'Source_version': 180, 'funding': 50000, 'financial_calls': 0, 'research_ledger_writes': 0,
                    'Source_changes': 0, 'accounts_certified': False, 'scientific_promotion': False}))
                rows.append({'item_id': item, 'candidate_id': chosen['candidate_id'], 'cohort': cohort,
                    'window': chosen['window'], 'result_ref': ref(out / 'actual-pure.json'), 'route_ref': ref(out / 'route.json')})
                request_rows.append(cell)
                print({'PID': os.getpid(), 'item': item, 'cohort': cohort, 'status': 'actual_pure_passed_no_funds'}, flush=True)
        _, after, _ = current()
        assert before == after and len(rows) == 14
        result = D / 'result.json'
        write_json(result, {'status': 'passed_actual_after24101_original14_PURE_Source180_STOP_before_money', 'before': before, 'after': after,
            'source_fresh_input_ref': link['result_ref'], 'input_archive_ref': link['archive_ref'],
            'selection_ref': ref(SELECTION), 'driver_ref': ref(__file__), 'requests': request_rows, 'cells': rows,
            'Root_authorization_ref': inputs['Root_authorization_ref'], 'baseline_old_q_ref': context.BASELINE_Q,
            'origin_signal_provenance_ref': inputs['origin_signal_provenance_ref'], 'selection_checks_ref': inputs['selection_checks_ref'],
            'current_code_source_binding': 'Existing Source180 only; no new Source or money admission',
            'current_mandate_ref': inputs['current_mandate_ref'], 'current_provider_ref': inputs['current_provider_ref'],
            'current_code': inputs['current_code'], 'current_runtime': inputs['current_runtime'],
            'Source_version': 180, 'actual_Base_preparations': 14, 'prepared_role_identities': 168,
            'financial_calls': 0, 'research_ledger_writes': 0, 'Source_changes': 0, 'periods_added': 0,
            'accounts_certified': False, 'automatic_retry': False, 'automatic_economic_review': False,
            'archive_catalog_writes': 'Separate NAS/CAS/object catalog receipt; research session/lane writes remain zero'})
        write_json(D / 'clock.json', {'UTC': datetime.now(timezone.utc).isoformat(), 'PID': os.getpid(),
            'wall_seconds_before_archive': time.perf_counter() - tick, 'CPU_seconds': time.process_time() - cpu, 'human_seconds': None})
        refs = [ref(result), ref(D / 'clock.json'), ref(D / 'checkpoint.json'), ref(D / 'started.json'), ref(__file__),
            ref(SELECTION), ref(args.fresh_input_link), link['result_ref'], link['archive_ref'], inputs['current_mandate_ref'],
            inputs['current_provider_ref'], catalog_ref, inputs['process_guard_ref'], inputs['inspected_process_receipt_ref'],
            inputs['Public_pin_proof_ref'], pins['assembly_ref'],
            inputs['Root_authorization_ref'], inputs['origin_signal_provenance_ref'], inputs['selection_checks_ref'], context.BASELINE_Q,
            ref(Path(context.__file__)),
            {'path': 'D:/git/quant-research-period-history-scopes-20261006/tools/all-lane-period-coverage-20261006/native-AER-next13-pure-20261013/prepare_native_AER_next13_v5.py',
             'sha256': '740c2dfb16d03076857803d242b98929a3d9b50c6ec0329057468a09480e785b'},
            *[c['request_ref'] for c in request_rows],
            *[r for c in rows for r in (c['route_ref'], c['result_ref'])]]
        archive(store, refs, Path(store.archive_root) / 'quant_research/period_readbacks' / B / OUTPUT_NAME,
            D / 'archive.json', {'proof_ref': ref(result), 'financial_calls': 0, 'research_ledger_writes': 0, 'Source_changes': 0})
        write_json(context.WG / 'reports' / B / 'native-AER-after24101-pure-20261013/actual-pure-link.json',
            {'result_ref': ref(result), 'archive_ref': ref(D / 'archive.json'), 'clock_ref': ref(D / 'clock.json')})
    except BaseException:
        write_json(D / 'failure.json', {'traceback': traceback.format_exc(), 'PID': os.getpid(), 'finished_pure_cells': rows,
            'financial_calls': 0, 'research_ledger_writes': 0, 'Source_changes': 0, 'automatic_retry': False})
        write_json(D / 'failure-clock.json', {'UTC': datetime.now(timezone.utc).isoformat(),
            'wall_seconds': time.perf_counter() - tick, 'CPU_seconds': time.process_time() - cpu, 'human_seconds': None})
        # Original failure persists. Parent may archive it with the existing archive path.
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--parent-authorized-pure', action='store_true')
    parser.add_argument('--fresh-input-link')
    parser.add_argument('--fresh-input-link-sha256')
    args = parser.parse_args()
    if not args.parent_authorized_pure:
        print('DEFAULT STOP: Parent Source180 fresh requests and explicit invocation required; no calls.')
    elif not args.fresh_input_link or not args.fresh_input_link_sha256:
        parser.error('Parent frozen fresh input link and its exact SHA are mandatory; no calls.')
    else:
        main(args)
