"""UNEXECUTED Root-only native197 proposal finite-ten Public Pure caller.

Default STOP. Original saved frames only; no target generation, account
execute/load/save, campaign, Source transition or Central research writes.
Central metadata reads and existing NAS artifact registration are explicit.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import importlib.util
from importlib.machinery import SourceFileLoader
import json
import os
import sys
import time
import traceback

P = Path('D:/git/quant-research-period-coverage-20261006')
B = 'all-lane-period-coverage-20261006'
CARRIER_SHA = '58fc3bf73811db0fb4bae39cf42ea69f2063bcc8fb95e2d489afbd5f181ba062'
MANIFEST_SHA = '8e1dc1deb243c79be039bb13cc40e1dfa85ed5d860c969ee50d408d4a790a619'
CATALOG_SHA = 'f8144e5b3aed3e7d12b5dcbbf91b7aff715918802afa89b97ec13c3974578648'
SOURCE50_SHA = 'a537ab1ea34b8d541e8a73e4732306b9b81d00d58afd422b0cade7eefc686927'
SELECTION_SHA = 'e78bf224f1ee8924ad2740f07b61cdfca0f975fa86dd6a6b4d9da8f0341dc896'
CIDS = frozenset((
    'ab466b25b470e1fda40ceae2eccc10f2323c76c7fa8addeb85221dc6611fc673',
    'd641cd746b00da830bdb44979c5267ecd085906b9dde89f6859be4f4a63fd9fc',
    'e50e802565f125ab413de5b48cc548a42ac8e7fb4e59e3167dd62444b8648eac',
    'be0ab279d399a368bb857abbacdc63f52657e5ae3838f171792651e6be2e63aa',
    'f6111cf58abb41669c1b2824c4834c4455add6596d519d6ab40d5182aa6fde5b',
))
WINDOWS = frozenset((('2025-01-02', '2025-12-31'),
                     ('2026-01-05', '2026-09-30')))
SEEN = {}


def checked(ref, expected_sha=None):
    assert isinstance(ref, dict) and set(ref) in (
        {'path', 'sha256'}, {'path', 'sha256', 'bytes'})
    path = Path(ref['path']).resolve()
    raw = path.read_bytes()
    actual = {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(),
              'bytes': len(raw)}
    assert actual['sha256'] == ref['sha256']
    assert expected_sha is None or actual['sha256'] == expected_sha
    assert 'bytes' not in ref or (type(ref['bytes']) is int and
                                  actual['bytes'] == ref['bytes'])
    SEEN[str(path)] = actual
    return path


def read(ref, expected_sha=None):
    return json.loads(checked(ref, expected_sha).read_text(encoding='utf-8-sig'))


def same_ref(left, right):
    assert checked(left).resolve() == checked(right).resolve()
    assert left['sha256'] == right['sha256']


def main(args):
    qref = {'path': str(Path(args.parent_request).resolve()), 'sha256': args.request_sha}
    q = read(qref)
    assert q['schema'] == 'native197_finite_ten_Root_actual_Pure_request_v1'
    assert q['author'] == '/root' and q['status'] == 'Root_actual_Pure_only_inputs_frozen'
    for field in ('Root_Pure_only_authorized', 'Root_actual_full_helper_and_diff_read',
                  'Root_actual_full_carrier_diff_and_native197_catalog_read',
                  'Root_actual_original_five_formula_source_chain_read',
                  'Root_actual_process_guard_and_receipt_read',
                  'Root_unique_Python_window_verified'):
        assert q[field] is True, field
    same_ref(q['helper_ref'], {'path': __file__,
                              'sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    assert q['financial_calls'] == q['Source_changes'] == q['central_research_writes'] == 0
    assert q['target_generations'] == q['new_accounts'] == 0
    assert Path.cwd().resolve() == P.resolve()
    assert Path(os.environ.get('PYTHONPATH', '')).resolve() == (P / 'src').resolve()
    assert Path(sys.executable).resolve() == Path(q['expected_python_executable']).resolve()
    assert os.environ.get('QR_STORAGE_BACKEND') != 'offline'
    leaf = q['destination_leaf']
    assert isinstance(leaf, str) and leaf.startswith('parent-native197-ten-public-pure-')
    assert '/' not in leaf and '\\' not in leaf and leaf not in ('.', '..')

    # Actual Root-approved process guard BEFORE any Central or Public imports.
    guard_ref, guard_receipt = q['actual_process_guard_ref'], q['actual_process_guard_receipt_ref']
    guard_path = checked(guard_ref); checked(guard_receipt)
    loader = SourceFileLoader('_native197_Root_pure_guard_' + guard_ref['sha256'], str(guard_path))
    gs = importlib.util.spec_from_file_location(loader.name, guard_path, loader=loader)
    guard = importlib.util.module_from_spec(gs)
    exec(compile(guard_path.read_bytes(), str(guard_path), 'exec'), guard.__dict__)
    assert Path(guard.RECEIPT).resolve() == checked(guard_receipt).resolve()
    assert guard.SHA == guard_receipt['sha256']
    initial_guard = guard.no_financial_process()

    sys.path.insert(0, str(P / 'tools/research' / B))
    import quant_research
    assert Path(quant_research.__file__).resolve().is_relative_to(P / 'src')
    import numpy as np
    import pandas as pd
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import Snapshot, json_value, file_hash
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.execution import prepare, provider_dependencies
    from quant_research.continuity.implementation import prepare_check
    from quant_research.continuity.period_coverage import supplement_admission, implementation_constraints
    from quant_research.continuity.contracts import runtime_identity, environment_identity, canonical_hash
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.runner import account_identity, code_identity, computation_identity

    def assert_exact_value(left, right, location='details'):
        """Preserve actual types and ordered data; never truth-test a pandas object."""
        assert type(left) is type(right), (location, type(left), type(right))
        if isinstance(left, pd.DataFrame):
            pd.testing.assert_frame_equal(left, right, check_exact=True)
        elif isinstance(left, pd.Series):
            pd.testing.assert_series_equal(left, right, check_exact=True)
        elif isinstance(left, pd.Index):
            pd.testing.assert_index_equal(left, right, exact=True, check_order=True)
        elif isinstance(left, np.ndarray):
            assert left.shape == right.shape and left.dtype == right.dtype, location
            np.testing.assert_array_equal(left, right)
        elif isinstance(left, dict):
            # Mapping field order is not economic order; values and typed keys
            # are exact. Arrays, lists, tuples, indices and table axes stay ordered.
            assert {(type(k), k) for k in left} == {(type(k), k) for k in right}, location
            for key in left:
                assert_exact_value(left[key], right[key], location + '.' + str(key))
        elif isinstance(left, (list, tuple)):
            assert len(left) == len(right), location
            for index, (a, b) in enumerate(zip(left, right)):
                assert_exact_value(a, b, location + '[' + str(index) + ']')
        elif left is right:
            return  # None/NA/NaT and identical scalar values, after type check.
        elif isinstance(left, (float, np.floating)) and np.isnan(left) and np.isnan(right):
            return  # Same typed missing scalar; never convert missing to zero/None.
        else:
            equality = left == right
            assert isinstance(equality, (bool, np.bool_)) and bool(equality), location

    store = CentralStore()
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=P, store=store)
    dest = Path(store.archive_root) / 'quant_research/working' / B / leaf
    back = Path(store.archive_root) / 'quant_research/period_readbacks' / B / (leaf + '-actual')
    assert not dest.exists() and not back.exists(), 'preserve prior run; no overwrite/retry'
    dest.mkdir(parents=True)
    started, tick, cpu = datetime.now(timezone.utc).isoformat(), time.perf_counter(), time.process_time()
    phase, cell, rows, public_calls = 'actual_full_Source50_checkpoint', None, [], 0
    result_path, error_info = None, None
    before_status = before_body = before_revision = None

    def write(name, value):
        path = dest / name
        assert not path.exists()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(json_value(value), ensure_ascii=False, indent=2,
                                   allow_nan=False) + '\n', encoding='utf-8')
        return session.reference(path)

    def frame_file(name, frame):
        path = dest / name
        assert not path.exists()
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(path, index=True)
        return session.reference(path)

    def fp(frame):
        header = json.dumps([(str(c), str(d)) for c, d in zip(frame.columns, frame.dtypes)],
                            ensure_ascii=False).encode()
        return {'rows': len(frame), 'columns': list(frame.columns),
                'dtypes': {c: str(d) for c, d in frame.dtypes.items()},
                'ordered_all_column_pandas_hash_sha256': hashlib.sha256(
                    header + pd.util.hash_pandas_object(frame, index=True).values.tobytes()).hexdigest()}

    def fresh():
        process = guard.no_financial_process()
        status = ledger.status()
        body, _, revision = session.load_session(ledger, state=status['state'])
        assert status == before_status and body == before_body and revision == before_revision
        assert status['state']['active_version'] == 50
        assert ledger._preflight(status['state'])['status'] == 'passed'
        assert code_identity() == q['current_code_identity']
        assert runtime_identity() == q['current_runtime_identity']
        assert environment_identity() == q['current_environment_identity']
        return process, status, body, revision

    try:
        before_status = ledger.status()
        state = before_status['state']
        before_body, _, before_revision = session.load_session(ledger, state=state)
        assert state['active_version'] == 50 and ledger._preflight(state)['status'] == 'passed'
        assert not state.get('pending') and not state.get('lease') and not before_body.get('pending')
        assert before_body['status'] == 'active' and before_body['scope'] == 'historical_supplement'
        assert not any(t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values())
        assert before_status == read(q['actual_full_status_ref'])
        assert before_body == read(q['actual_full_materialized_body_ref'])
        assert isinstance(q['session_revision'], str) and len(q['session_revision']) == 64
        assert before_revision == q['session_revision']
        assert code_identity() == q['current_code_identity']
        assert runtime_identity() == q['current_runtime_identity']
        assert environment_identity() == q['current_environment_identity'] == state['versions'][50]['environment']
        assert q['current_runtime_identity'] == state['versions'][50]['runtime']
        old_mandate = ledger.mandate(state)
        assert old_mandate == read(q['actual_Source50_mandate_ref'])
        old_provider = read(q['original_Source50_descriptor_ref'], SOURCE50_SHA)
        assert old_mandate['benchmarks'][old_mandate['target']] == old_provider
        assert old_mandate['execution']['initial_cash'] == 1000000.0

        manifest = read(q['original_native197_manifest_ref'], MANIFEST_SHA)
        catalog = read(q['original_catalog_ref'], CATALOG_SHA)
        selection = read(q['frozen_original_selection_ref'], SELECTION_SHA)
        provider = read(q['actual_proposed_provider_ref'])
        adoption = read(q['actual_Root_carrier_route_adoption_ref'])
        adoption_arc = read(q['actual_Root_carrier_route_adoption_archive_ref'])
        assert adoption['author'] == '/root' and adoption['status'] == 'approved_original_native197_route_source_only'
        assert adoption_arc['status'] == 'passed'
        same_ref(adoption_arc['proof_ref'], q['actual_Root_carrier_route_adoption_ref'])
        same_ref(provider['config']['native197_parent_route_adoption_ref'], q['actual_Root_carrier_route_adoption_ref'])
        same_ref(provider['config']['native197_manifest_ref'], q['original_native197_manifest_ref'])
        same_ref(provider['config']['native197_Source50_descriptor_ref'], q['original_Source50_descriptor_ref'])
        assert provider['entrypoint']['sha256'] == CARRIER_SHA
        for ref in [provider['entrypoint'], *provider['dependencies'], *provider['dependency_modules'].values()]:
            checked(ref)
        assert set(provider['dependency_modules']) == {'fire_period_provider_v' + str(i) for i in range(2, 7)}
        assert {k: v for k, v in provider['config'].items() if not k.startswith('native197_')} == old_provider['config']
        proposed_mandate = read(q['actual_proposed_mandate_ref'])
        assert proposed_mandate == {**old_mandate, 'benchmarks': {
            **old_mandate['benchmarks'], old_mandate['target']: provider}}
        assert len(manifest['members']) == 197 and len(catalog['items']) == 212
        assert q['cases'] == selection['cases'] and len(q['cases']) == 10
        assert {(c['candidate_id'], c['window']['start'], c['window']['end']) for c in q['cases']} == {
            (cid, start, end) for cid in CIDS for start, end in WINDOWS}
        assert set(q['definitions']) == CIDS
        before_ref = write('before-full-checkpoint.json', {
            'full_status_original_ref': q['actual_full_status_ref'],
            'full_materialized_body_original_ref': q['actual_full_materialized_body_ref'],
            'observed_full_status_sha256': canonical_hash(before_status),
            'observed_full_body_sha256': canonical_hash(before_body), 'session_revision': before_revision,
            'code': code_identity(), 'runtime': runtime_identity(), 'environment': environment_identity(),
            'process_guard': initial_guard, 'Source_version': 50})

        base_ids = {}
        with Snapshot.reuse_scope():
            for cell in q['cases']:
                cid, window = cell['candidate_id'], cell['window']
                phase = 'original_full_definition_and_history_constraints'
                matches = [(key, r) for key, r in catalog['items'].items() if r['candidate_id'] == cid]
                assert len(matches) == 1
                key, definition = matches[0]
                assert key == cell['catalog_key'] and candidate_identity(definition['experiment']) == cid
                for name in ('experiment', 'account_jobs', 'target_directions', 'directions',
                             'research_policy', 'original_plan_ref'):
                    assert definition[name] == cell[name]
                assert len(definition['account_jobs']) == 21 and len(definition['target_directions']) == 5
                assert not any(d['source_gaps'] for d in definition['directions'].values())
                assert not any(s['candidate_id'] == cid and s['window'] == window for s in before_body['comparisons'])
                fixed = q['definitions'][cid]
                assert fixed['experiment'] == definition['experiment']
                hist = supplement_admission([fixed['experiment']], before_body, P)
                constraints = implementation_constraints(old_mandate, before_body, cid, P,
                                                         experiment=fixed['experiment'])
                assert hist == fixed['historical_admission']
                assert constraints == fixed['actual_implementation_constraints']
                assert hist['schema'] == 'archived_definition_supplement_v1'
                assert hist['status'] == 'descriptive_supplement_only' and hist['deployment_allowed'] is False
                checked(hist['period_plan_ref']); checked(hist['historical_inventory_ref'])
                req = {'lane': old_mandate['lane'], 'window': window,
                       'execution': old_mandate['execution'], 'constraints': constraints,
                       'mandate': proposed_mandate, 'experiment': fixed['experiment'], 'candidate_id': cid,
                       'runtime': q['current_runtime_identity'], 'implementation_checks': True,
                       'historical_admission': hist, 'require_dependency_modules': True}
                fresh()
                phase = 'actual_Public_prepare_proposed_Base_explicit_full_CID'
                prepared = prepare(provider, req, P, role='deployed'); public_calls += 1
                # The actual Public Base request omits candidate_id; exercise that
                # exact request shape too, without changing the Public kernel.
                base_req = {'lane': old_mandate['lane'], 'window': window,
                            'execution': old_mandate['execution'], 'constraints': old_mandate['constraints'],
                            'mandate': proposed_mandate, 'experiment': fixed['experiment'],
                            'data_refs': provider.get('reference_refs', []), 'runtime': runtime_identity(),
                            'require_dependency_modules': True}
                phase = 'actual_Public_prepare_Base_full_experiment_no_supplied_CID'
                base_prepared = prepare(provider, base_req, P, role='deployed'); public_calls += 1
                adapter, sessions = prepared['adapter'], prepared['sessions']
                assert adapter.row['candidate_id'] == cid and adapter.specs[0].to_dict() == fixed['experiment']
                assert adapter.initial_cash == 1000000.0 and adapter.account_window == window
                assert adapter.execution_units == 'a_share_board_v1' and 'share_exchange_ledger' in adapter.account_tables
                assert adapter.account_jobs == [tuple(j) for j in definition['account_jobs']]
                assert adapter.target_directions == definition['target_directions']
                assert fixed['experiment']['holding_sessions'] == 60
                assert base_prepared['adapter'].sources == adapter.sources
                assert base_prepared['adapter'].session == adapter.session
                pd.testing.assert_index_equal(base_prepared['sessions'], sessions, exact=True)

                # Original v6 reference construction is explicit fullCID->catalog
                # key, never Source50 legacy fallback (which would choose44-03).
                with provider_dependencies(provider, P, strict=True):
                    from fire_period_provider_v6 import PeriodFIRE as Original
                    original = Original(old_provider['config'], window, item=key)
                    ob, obd = original.base_targets()
                    pd.testing.assert_index_equal(sessions, original.evaluation_sessions, exact=True)
                    pd.testing.assert_frame_equal(prepared['targets'], ob, check_exact=True)
                    pd.testing.assert_frame_equal(prepared['details']['receipt'], obd['receipt'], check_exact=True)
                    pd.testing.assert_frame_equal(base_prepared['targets'], ob, check_exact=True)
                    pd.testing.assert_frame_equal(base_prepared['details']['receipt'], obd['receipt'], check_exact=True)
                    assert_exact_value(prepared['details'], obd, 'proposed.Base.details')
                    assert_exact_value(base_prepared['details'], obd, 'PUBLIC.Base.details')
                    assert {k: v for k, v in adapter.sources.items() if not k.startswith('native197_')} == original.sources
                    assert {k: v for k, v in adapter.session.items() if not k.startswith('native197_')} == original.session
                    assert adapter.exchange_descriptor == original.exchange_descriptor
                    cal = pd.DatetimeIndex(adapter.market.calendar)
                    pd.testing.assert_index_equal(sessions, cal[(cal >= pd.Timestamp(window['start'])) &
                                                               (cal <= pd.Timestamp(window['end']))], exact=True)
                    lo = cal[max(0, cal.get_loc(sessions[0]) - 2)]
                    def crop(frame):
                        dates = pd.to_datetime(frame.formation_date)
                        return frame[dates.ge(lo) & dates.lt(pd.Timestamp(window['end']))].sort_values(
                            'formation_date', kind='stable').reset_index(drop=True)
                    base_entry = original.snapshot.manifest['entries']['base_targets.parquet']
                    raw_base_ref = {'path': str(original.snapshot.root / base_entry['file']),
                                    'sha256': base_entry['sha256']}
                    same_ref(raw_base_ref, q['original_Base_targets_ref'])
                    same_ref(session.reference(original.snapshot.root / 'manifest.json'),
                             q['original_Base_snapshot_manifest_ref'])
                    raw_base = pd.read_parquet(checked(raw_base_ref))
                    bt = crop(raw_base)
                    br = bt.groupby('formation_date', as_index=False).agg(
                        source_qualified=('ts_code', 'size'), target_gross=('target_weight', 'sum'))
                    br['economic_policy'] = 'deployed_daily_carry'
                    pd.testing.assert_frame_equal(ob, bt, check_exact=True)
                    pd.testing.assert_frame_equal(obd['receipt'], br, check_exact=True)
                    base_pf = adapter.preflight(ob, obd)
                    original_base_pf = original.preflight(ob, obd)
                    assert base_pf['status'] == 'passed'
                    assert_exact_value(base_pf, original_base_pf, 'Base.preflight')
                    assert 'implementation' not in obd  # deployed Base's original method, no candidate declaration substituted
                    expected_days = pd.DatetimeIndex(catalog['global_formations'])
                    expected_days = expected_days[(expected_days >= lo) & (expected_days < pd.Timestamp(window['end']))]
                    phase = 'all_five_saved_directions_full_frames_and_original_v6_checks'
                    sets, directions = {}, []
                    case_dir = cid + '/' + cell['cohort'] + '/'
                    for role, direction in definition['target_directions'].items():
                        saved = definition['directions'][str(direction)]
                        targets, details = adapter.targets(adapter.keys[0], direction)
                        ot, od = original.targets(original.keys[0], direction)
                        et = crop(pd.read_parquet(checked(saved['targets_ref'])))
                        er = crop(pd.read_parquet(checked(saved['receipt_ref'])))
                        pd.testing.assert_frame_equal(targets, et, check_exact=True)
                        pd.testing.assert_frame_equal(targets, ot, check_exact=True)
                        pd.testing.assert_frame_equal(details['receipt'], er, check_exact=True)
                        pd.testing.assert_frame_equal(details['receipt'], od['receipt'], check_exact=True)
                        assert_exact_value(details, od, role + '.details')
                        days = pd.DatetimeIndex(details['decisions'])
                        pd.testing.assert_index_equal(days, expected_days, exact=True)
                        pd.testing.assert_index_equal(days, pd.DatetimeIndex(sorted(pd.to_datetime(et.formation_date).unique())), exact=True)
                        assert np.isfinite(targets.target_weight).all() and targets.target_weight.ge(0).all()
                        pf = adapter.preflight(targets, details); opf = original.preflight(ot, od)
                        check = prepare_check(adapter, targets, details, sessions, constraints, historical_admission=hist)
                        oc = prepare_check(original, ot, od, sessions, constraints, historical_admission=hist)
                        assert pf['status'] == check['status'] == 'passed'
                        assert_exact_value(pf, opf, role + '.preflight')
                        assert_exact_value(check, oc, role + '.prepare_check')
                        sets[role] = (targets, details)
                        directions.append({'role': role, 'direction': direction, 'targets': fp(targets),
                            'receipt': fp(details['receipt']), 'decisions': [str(d.date()) for d in days],
                            'preflight': pf, 'prepare_check': check, 'implementation': details['implementation'],
                            'original_implementation': details['original_implementation'],
                            'original_targets_ref': saved['targets_ref'], 'original_receipt_ref': saved['receipt_ref'],
                            'cropped_targets_ref': frame_file(case_dir + role + '-targets.parquet', targets),
                            'cropped_receipt_ref': frame_file(case_dir + role + '-receipt.parquet', details['receipt']),
                            'full_frame_exact_original_v6_and_saved_stream': True})
                    # Same candidate-only declaration check as the real native
                    # runner; no fabricated account manifest or empty-cash books.
                    sets['candidate'][1]['_implementation_check'] = prepare_check(
                        adapter, *sets['candidate'], sessions, constraints, historical_admission=hist)
                    natives = {}
                    for role, target_role, cost, delay, withdrawal in definition['account_jobs']:
                        ident = account_identity(adapter, *sets[target_role], cost=cost, delay=delay,
                                                 withdrawal=withdrawal)
                        assert ident['initial_cash'] == 1000000.0 and ident['account_window'] == window
                        assert ident['computation_files'] == computation_identity(adapter)
                        natives[role] = {'account_id_candidate_only': canonical_hash(ident),
                                         'identity': ident, 'not_seeded_or_saved': True}
                    bases = []
                    computation = {**q['current_runtime_identity'], 'provider': canonical_hash(provider)}
                    jobs = [j for j in definition['account_jobs'] if j[1] == 'candidate']
                    assert len(jobs) == 5
                    for role, _, cost, delay, withdrawal in jobs:
                        ident = account_identity(base_prepared['adapter'], base_prepared['targets'],
                            base_prepared['details'], cost=cost, delay=delay, withdrawal=withdrawal,
                            computation_files=computation)
                        assert ident['initial_cash'] == 1000000.0 and ident['account_window'] == window
                        assert ident['computation_files'] == computation and 'implementation_check' not in ident
                        bases.append({'role': 'base:' + role, 'account_id_candidate_only': canonical_hash(ident),
                                      'identity': ident, 'not_seeded_or_saved': True})
                    wk = (window['start'], window['end'])
                    ids = [z['account_id_candidate_only'] for z in bases]
                    assert wk not in base_ids or base_ids[wk] == ids
                    base_ids[wk] = ids
                    cw = sets['candidate'][0].pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0)
                    bw = sets['control'][0].pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0)
                    deltas = cw.sub(bw, fill_value=0).abs().sum(axis=1)
                    rows.append({'candidate_id': cid, 'catalog_key': key, 'cohort': cell['cohort'], 'window': window,
                        'sessions': len(sessions), 'original_holding_sessions': 60,
                        'original_global_phase_decisions': [str(d.date()) for d in expected_days],
                        'historical_admission': hist, 'actual_implementation_constraints': constraints,
                        'directions': directions, 'native_identity_candidates': natives,
                        'Base': {'targets': fp(bt), 'receipt': fp(br), 'preflight': base_pf,
                            'cropped_targets_ref': frame_file(case_dir + 'Base-targets.parquet', bt),
                            'cropped_receipt_ref': frame_file(case_dir + 'Base-receipt.parquet', br),
                            'identity_candidates': bases, 'empty_cash_start_declared_only': 1000000,
                            'full_frame_exact': True, 'actual_books_or_paid_rights_audit_created': False},
                        'source_only_target_events': {'unit': 'formation target difference vs necessarycontrol; not source publication/fill/activity/power',
                            'threshold': 1e-8, 'count': int(deltas.gt(1e-8).sum()),
                            'formation_L1_deltas': {str(d.date()): float(v) for d, v in deltas.items()},
                            'scientific_qualification_granted': False},
                        'sources': dict(adapter.sources), 'session': dict(adapter.session),
                        'share_exchange_descriptor': adapter.exchange_descriptor,
                        'dependency_receipt': prepared['_dependency_receipt'],
                        'account_jobs': adapter.account_jobs, 'actual_Agent_economic_review_count': 0})
                fresh()
                print(cid, cell['cohort'], 'all full frames/Original v6/Pure/identity candidates checked; no money', flush=True)
        phase = 'actual_after_checkpoint_equals_before'
        _, after_status, after_body, after_revision = fresh()
        after_ref = write('after-full-checkpoint.json', {
            'full_status_original_ref': q['actual_full_status_ref'],
            'full_materialized_body_original_ref': q['actual_full_materialized_body_ref'],
            'observed_full_status_sha256': canonical_hash(after_status),
            'observed_full_body_sha256': canonical_hash(after_body),
            'session_revision': after_revision, 'Source_version': 50, 'before_equals_after': True})
        result_path = dest / 'result.json'
        write('result.json', {'schema': 'native197_finite_ten_actual_Public_Pure_result_v1',
            'status': 'passed_actual_Pure_only_not_Source_or_funds', 'request_ref': qref, 'cells': rows,
            'cell_count': len(rows), 'distinct_full_CIDs': len({r['candidate_id'] for r in rows}),
            'direction_count': sum(len(r['directions']) for r in rows), 'actual_public_prepare_calls': public_calls,
            'native_potential_identity_count': sum(len(r['native_identity_candidates']) for r in rows),
            'Base_potential_identity_count': sum(len(r['Base']['identity_candidates']) for r in rows),
            'before_checkpoint_ref': before_ref, 'after_checkpoint_ref': after_ref,
            'actual_Source50_unchanged': True, 'before_equals_after': True,
            'proposed_carrier_ref': provider['entrypoint'], 'representative_passed_for_proposal': False,
            'new_Source': 0, 'new_accounts': 0, 'financial_calls': 0, 'target_generations': 0,
            'central_research_writes': 0, 'scientific_promotion': False})
    except BaseException:
        error_info = sys.exc_info()
        result_path = dest / 'failure.json'
        failure_checkpoint_error = None
        if before_status is not None:
            try:
                fresh()
            except BaseException:
                failure_checkpoint_error = traceback.format_exc()
        write('failure.json', {'status': 'STOP_Pure_failure_retained', 'phase': phase, 'cell': cell,
            'traceback': ''.join(traceback.format_exception(*error_info)), 'passed_cells': rows,
            'failure_checkpoint_or_guard_error': failure_checkpoint_error,
            'actual_public_prepare_calls': public_calls, 'automatic_retry': False,
            'financial_calls': 0, 'target_generations': 0, 'Source_changes': 0, 'central_research_writes': 0})
    finally:
        write('read-refs.json', list(SEEN.values()))
        write('clock.json', {'started_at': started, 'ended_at': datetime.now(timezone.utc).isoformat(),
            'wall_seconds': time.perf_counter() - tick, 'CPU_seconds': time.process_time() - cpu,
            'manual_read_seconds': None, 'passed_cells': len(rows), 'financial_calls': 0,
            'Source_changes': 0, 'central_research_writes': 0, 'target_generations': 0})
    # Existing finite NAS object bundle: artifact registration is explicit, never
    # a Source/session/trial/comparison/delivery mutation.
    bundle = store.freeze_tree(dest)
    store.restore_tree(bundle['sha256'], back)
    bm = json.loads(store.resolve(bundle['sha256']).read_text(encoding='utf-8'))
    assert all(file_hash(back / name) == meta['sha256'] and
               (back / name).stat().st_size == meta['byte_size'] for name, meta in bm['files'].items())
    archive_ref = write('archive.json', {'status': 'passed', 'proof_ref': session.reference(result_path),
        'bundle_ref': bundle, 'readback': str(back), 'actual_members': len(bm['files']),
        'artifact_object_catalog_registration_only': True, 'Source_changes': 0, 'central_research_writes': 0})
    store.register_objects([store.stage_object(dest / 'archive.json')])
    if before_status is not None and error_info is None:
        try:
            fresh()
        except BaseException:
            error_info = sys.exc_info()
            associated_failure_ref = write('after-archive-state-guard-failure.json', {
                'status': 'STOP_after_archive_full_checkpoint_or_process_guard_changed',
                'prior_result_ref': session.reference(result_path), 'prior_archive_ref': archive_ref,
                'traceback': ''.join(traceback.format_exception(*error_info)),
                'financial_calls': 0, 'Source_changes': 0, 'central_research_writes': 0,
                'do_not_adopt_prior_Pure_result_before_Root_failure_review': True})
            store.register_objects([store.stage_object(dest / 'after-archive-state-guard-failure.json')])
            assert file_hash(store.resolve(associated_failure_ref['sha256'])) == associated_failure_ref['sha256']
    print(json.dumps({'result_ref': session.reference(result_path), 'archive_ref': archive_ref,
                      'financial_calls': 0, 'central_research_writes': 0}), flush=True)
    if error_info is not None:
        raise error_info[1].with_traceback(error_info[2])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-pure', action='store_true')
    parser.add_argument('--parent-request')
    parser.add_argument('--request-sha')
    arguments = parser.parse_args()
    if not arguments.run_pure:
        print('DEFAULT STOP: Root frozen request required; no live imports/API/Source/funds')
    else:
        assert arguments.parent_request and arguments.request_sha
        main(arguments)
