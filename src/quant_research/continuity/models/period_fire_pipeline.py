"""Refresh pipeline evidence through the original saved-account APIs.

No model, financial runtime, Source version or successful account is changed.
The representative checks remain in representative/session; this only supplies
their existing cached input and records their new receipt with the original CAS.
"""
from copy import deepcopy
from contextlib import contextmanager
import json
from pathlib import Path
import time

STAGE_VERSION = 'pipeline-representative-refresh'


@contextmanager
def profile_span(ctx, label, folder):
    """Observe one selected parent span; never inspect contents or wrap workers."""
    import cProfile
    from collections import Counter
    import os
    import pstats
    import sys
    from quant_research.adapters.storage import write_json
    from quant_research.continuity.cell_spec import nas_output

    selected = label in ctx.parameters.get('profile_stages', ())
    if label == 'M':
        selected = selected and not getattr(ctx, '_M_profile_observed', False)
        if selected:
            ctx._M_profile_observed = True
    if not selected:
        yield
        return
    output = nas_output(folder)/'profile'
    output.mkdir(parents=True, exist_ok=False)
    opens = Counter()
    active = True

    def observe(event, args):
        if active and event == 'open' and isinstance(args[0], str):
            mode = args[1]
            writable = (any(c in mode for c in 'wax+') if isinstance(mode, str)
                        else bool(args[2] & (os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC)))
            opens[(os.path.abspath(args[0]), 'write' if writable else 'read')] += 1

    sys.addaudithook(observe)
    profiler = cProfile.Profile()
    start = time.perf_counter()
    profiler.enable()
    try:
        yield
    finally:
        profiler.disable()
        active = False
        elapsed = time.perf_counter()-start
        profiler.dump_stats(str(output/'calls.prof'))
        stats = pstats.Stats(profiler)
        functions = [dict(file=key[0], line=key[1], function=key[2], primitive_calls=value[0],
                          total_calls=value[1], own_seconds=value[2], cumulative_seconds=value[3])
                     for key, value in stats.stats.items()]
        write_json(output/'functions.json', sorted(functions, key=lambda row: row['cumulative_seconds'], reverse=True))
        write_json(output/'opens.json', [dict(path=key[0], mode=key[1], calls=count)
                                          for key, count in opens.most_common()])
        write_json(output/'summary.json', dict(label=label, wall_seconds=elapsed,
            top_cumulative=sorted(functions,key=lambda row:row['cumulative_seconds'],reverse=True)[:50],
            top_own=sorted(functions,key=lambda row:row['own_seconds'],reverse=True)[:50],
            file_open_calls=sum(opens.values()), distinct_paths=len({key[0] for key in opens}),
            scope='Parent process only, includes profiler overhead. Nested cumulative times are not additive; open events count attempts, not bytes or physical NAS bandwidth. No financial inputs or outputs changed.'))


def _read(ref, workspace):
    # Original session and representative APIs use path+SHA. New stage
    # envelopes additionally bind bytes; retain both existing protocols.
    from quant_research.continuity.contracts import verify_ref
    path = verify_ref(ref, workspace)
    assert 'bytes' not in ref or path.stat().st_size == ref['bytes']
    return json.loads(path.read_bytes())


def refresh_representative(ctx, q):
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import RunStore, Snapshot, json_value, write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.cell_spec import pinned, nas_output
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.implementation import prepare_check
    from quant_research.continuity.period_coverage import implementation_constraints, supplement_admission
    from quant_research.continuity.representative import validate_delivery, compare_account_tables

    read = lambda ref: _read(ref, ctx.workspace)
    assert q == json.loads(pinned(ctx.stage['request_ref']).read_bytes()) and q['author'] == '/root'
    assert q['financial_replay_authorized'] is q['automatic_retry'] is False
    out = nas_output(q['output_root'])
    assert not out.exists()
    out.mkdir(parents=True)
    tick = time.perf_counter()
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ctx.workspace, store=CentralStore())
    status = ledger.status()
    state = status['state']
    source = state['active_version']
    runtime, environment = runtime_identity(), environment_identity()
    assert source == q['Source'] and not state.get('lease') and not state.get('pending')
    assert state['versions'][source]['runtime'] == runtime
    assert state['versions'][source]['environment'] == environment
    stored, _, revision = session.load_session(ledger, state=state, materialize_accounts=False)
    assert stored['run_id'] == q['run_id'] and stored['started_at'] == q['started_at']
    assert not stored.get('pending') and stored['status'] == 'active'
    assert stored['validation_ref'] == q['previous_validation_ref']
    write_json(out/'before-compact.json', stored, compact=True)
    old_rep = read(stored['validation_ref'])
    old_request = read(q['representative_request_ref'])
    prep = read(q['preparation_ref'])
    expected_ni = read(prep['identity_ref'])
    mandate = ledger.mandate(state)
    assert old_request['runtime'] == runtime and old_request['mandate'] == mandate
    assert old_request['environment'] == environment
    assert prep['table_count'] == 10 and prep['financial_replays'] == 0
    assert {row['account_id'] for row in old_rep['account_refs']} == {prep['account_id']}
    for row in read(q['financial_source_check_ref'])['files']:
        assert reference(row['path'])['sha256'] == row['baseline_sha256']
    body = session.materialize_session_body(stored, ctx.workspace)
    provider = read(prep['provider_ref'])
    assert provider == mandate['benchmarks'][mandate['target']]

    def fresh():
        assert ledger.status() == status
        current, _, rev = session.load_session(ledger, state=state, materialize_accounts=False)
        assert current == stored and rev == revision
        assert runtime_identity() == runtime and environment_identity() == environment

    def forbidden(*args, **kwargs):
        raise AssertionError('Pipeline representative cannot replay a successful account')

    with session.session_scope(ledger), Snapshot.reuse_scope():
        prepared = prepare(provider, deepcopy(old_request), ctx.workspace, role='deployed')
        adapter = prepared['adapter']
        adapter.replay = forbidden
        experiment = old_request['experiment']
        constraints = implementation_constraints(mandate, body, candidate_identity(experiment),
                                                ctx.workspace, experiment=experiment)
        history = supplement_admission([experiment], body, ctx.workspace)
        assert constraints == old_request['constraints'] and history == old_request['historical_admission']
        targets, details = adapter.targets(adapter.keys[0], adapter.target_directions['candidate'])
        details['_implementation_check'] = prepare_check(adapter, targets, details,
            prepared['sessions'], constraints, historical_admission=history)
        assert details['_implementation_check']['status'] == 'passed'
        prepared = {**prepared, 'targets': targets, 'details': details}
        ni = json_value(runner.account_identity(adapter, targets, details, cost=1., delay=1, withdrawal=False))
        assert ni == expected_ni and runner.canonical_hash(ni) == prep['account_id']
        aid = prep['account_id']
        cache = RunStore(prep['current_saved_account_root'])
        books, manifest = cache.load_account(aid, ni, required=True)
        assert manifest == read(prep['current_saved_account_manifest_ref'])
        original_manifest = read(prep['reference_manifest_ref'])
        originals, other = RunStore(prep['reference_root']).load_account(
            prep['reference_account_id'], original_manifest['identity'], required=True)
        assert other == original_manifest and set(books) == set(adapter.account_tables) and len(books) == 10
        comparison = compare_account_tables(books, originals, account_id=aid, identity=ni,
            reference_id=prep['reference_account_id'], reference_identity=original_manifest['identity'])
        audit = adapter.audit(books, targets, cost=1.)
        assert audit == read(q['production_audit_ref']) and audit['status'] == 'passed'
        signatures = {name: runner.frame_identity(frame) for name, frame in books.items()}
        RunStore(out/'delivery/accounts').save_account(aid, books, ni, audit)

        def callback():
            fresh()
            return prepared

        receipt_ref = validate_delivery(callback, root=out/'delivery', reference_root=prep['reference_root'],
            reference_account=dict(account_id=prep['reference_account_id'], identity=original_manifest['identity'],
                manifest_sha256=prep['reference_manifest_ref']['sha256']), cost=1., delay=1, store=ledger.store,
            bindings=dict(request_ref=ctx.stage['request_ref'], previous_validation_ref=stored['validation_ref'],
                financial_replays=0, Source_unchanged=source, purpose='qualified_pipeline_receipt_refresh'))
        receipt = session.validate_representative(receipt_ref, ctx.workspace, adapter=adapter)
        assert len(receipt['account_refs']) == 1 and receipt['account_refs'][0]['reused'] is True
        assert receipt['account_refs'][0]['cache_origin'] == 'run'
    fresh()
    session.record_validation(ledger, receipt_ref)
    after, _, after_revision = session.load_session(ledger, state=state, materialize_accounts=False)
    assert ledger.status() == status
    expected = deepcopy(stored)
    expected['validation_ref'] = receipt_ref
    assert after == expected
    with session.readonly_session_reads():
        session.require_session(ledger, state, batch=True, publication=True, materialize_accounts=False)
    write_json(out/'after-compact.json', after, compact=True)
    result = dict(status='passed_saved_account_pipeline_representative_refresh', Source=source,
        financial_calls=0, new_closed=0, source_changes=0, representative_ref=receipt_ref,
        all_ten_tables_exact=True, all_audit_fields_exact=True, comparison=comparison,
        frame_signatures=signatures, original_full_NI=ni, account_id=aid,
        previous_validation_ref=stored['validation_ref'], before_revision=revision, after_revision=after_revision,
        downstream_PUBLIC_session_gate='passed', wall_seconds=time.perf_counter()-tick)
    write_json(out/'result.json', result)
    return result
