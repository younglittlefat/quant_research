"""Unadopted original FIRE contract/continuation stages with spec inputs.

Complete M/N/PUBLIC admission remains pending. Importing never dispatches an
account; saved numerical work lives in the separately qualified numbers stage.
"""
STAGE_VERSION = 1


def prepare_contract(ctx, q):
    """Freeze the actual original FIRE provider's whole per-cell contract.

    This read-only stage cannot dispatch accounts or mutate the task. The
    original provider retains CID routing, all source/PIT checks, targets,
    implementation constraints, heterogeneous jobs and the genuine Base.
    """
    from copy import deepcopy
    from datetime import datetime, timezone
    import json
    import os
    from pathlib import Path
    import sys
    import time
    from unittest.mock import patch

    import pandas as pd

    from quant_research import runner
    from quant_research.adapters.central import CentralStore, read_evidence_operation
    from quant_research.adapters.storage import Snapshot, json_value, write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.cell_spec import nas_output, pinned
    from quant_research.continuity.contracts import (
        runtime_identity, environment_identity, verify_ref)
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.implementation import prepare_check
    from quant_research.continuity.period_coverage import (
        supplement_admission, implementation_constraints)
    from quant_research.continuity.campaign_delivery import contract_binding, prepare_base
    from quant_research.core.experiment import canonical_hash

    assert __debug__ and not sys.flags.optimize
    assert q == json.loads(pinned(ctx.stage['request_ref']).read_bytes())
    assert q['author'] == '/root' and q['actual_owner_PID'] == os.getpid()
    assert q['schema'] == 'Root_original_FIRE_readonly_contract_request_v1'
    assert q['financial_calls_authorized'] is q['PUBLIC_authorized'] is False
    assert q['automatic_retry'] is False
    assert Path.cwd().resolve() == ctx.workspace
    identity = json.loads(pinned(q['identity_ref']).read_bytes())
    assert runtime_identity() == identity['runtime_identity']
    assert runner.code_identity() == identity['code_identity']
    assert environment_identity() == identity['environment_identity']
    output = nas_output(q['output_root'])
    if ctx.spec['purpose'] == 'engineering_fixture':
        assert output.resolve().is_relative_to(nas_output(ctx.parameters['fixture_root']).resolve())
    assert not output.exists()
    catalog = json.loads(verify_ref(q['catalog_ref'], ctx.workspace).read_bytes())
    assert len(q['items']) == len(set(q['items'])) and 1 <= len(q['items']) <= 10
    assert all(item in catalog['items'] for item in q['items'])
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ctx.workspace, store=CentralStore())
    status = ledger.status()
    assert ledger._preflight(status['state'])['status'] == 'passed'
    assert status['state']['active_version'] == q['Source_version']
    assert not status['state'].get('lease') and not status['state'].get('pending')
    body, _, revision = session.load_session(ledger, state=status['state'], materialize_accounts=False)
    assert revision == q['expected_body_revision'] and not body.get('pending')
    assert body['run_id'] == q['run_id'] and body['started_at'] == q['started_at']
    assert body['scope'] == 'historical_supplement'
    mandate = ledger.mandate(status['state'])
    assert mandate['purpose'] == 'research' and mandate['execution']['initial_cash'] == 1_000_000
    assert mandate['account_cache'] == ctx.parameters['account_cache']
    provider = deepcopy(mandate['benchmarks'][mandate['target']])
    assert provider == json.loads(verify_ref(q['registered_provider_ref'], ctx.workspace).read_bytes())
    assert provider['config']['target_catalog_ref'] == q['catalog_ref']
    output.mkdir(parents=True)
    rows, failures, began = [], [], time.perf_counter()
    numeric = ctx.module('numeric')
    with patch.object(runner, 'execute_account', side_effect=AssertionError('FIRE prepare is read-only')), \
         patch.object(runner, 'run_campaign', side_effect=AssertionError('FIRE prepare is read-only')), \
         read_evidence_operation(), Snapshot.reuse_scope():
        for item in q['items']:
            import traceback
            folder = output/item
            folder.mkdir()
            tick = time.perf_counter()
            try:
                original = catalog['items'][item]
                experiment = original['experiment']
                cid = candidate_identity(experiment)
                assert cid == original['candidate_id']
                hist = supplement_admission([experiment], body, ctx.workspace)
                constraints = implementation_constraints(mandate, body, cid, ctx.workspace, experiment=experiment)
                request = dict(lane=mandate['lane'], window=q['window'], execution=mandate['execution'],
                    constraints=constraints, runtime=runtime_identity(), environment=environment_identity(),
                    mandate=mandate, experiment=experiment, candidate_id=cid,
                    historical_admission=hist, implementation_checks=True,
                    require_dependency_modules=True, account_cache=mandate['account_cache'])
                prepared = prepare(provider, request, ctx.workspace, role='deployed')
                adapter = prepared['adapter']
                assert adapter.row['candidate_id'] == cid and adapter.specs[0].to_dict() == experiment
                assert adapter.account_window == q['window'] and adapter.initial_cash == 1_000_000
                assert adapter.account_jobs == [tuple(row) for row in original['account_jobs']]
                assert adapter.target_directions == original['target_directions']
                # The frozen FIRE adapter exposes account_jobs, not the AER
                # role_names convenience attribute. Freeze its actual roles
                # before writing any preparation output; no inferred aliases.
                role_names = [job[0] for job in adapter.account_jobs]
                assert len(role_names) == len(set(role_names)) and 'candidate' in role_names
                assert not getattr(adapter, 'initial_positions', {})
                targets, directions = {}, []
                for role, direction in adapter.target_directions.items():
                    target, details = adapter.targets(adapter.keys[0], direction)
                    preflight = adapter.preflight(target, details)
                    assert preflight['status'] == 'passed'
                    check = prepare_check(adapter, target, details, prepared['sessions'], constraints,
                        historical_admission=hist)
                    assert check['status'] == 'passed'
                    targets[role] = target, details
                    directions.append(dict(role=role, direction=direction,
                        preflight=json_value(preflight), prepare_check=json_value(check)))
                targets['candidate'][1]['_implementation_check'] = prepare_check(
                    adapter, *targets['candidate'], prepared['sessions'], constraints, historical_admission=hist)
                native = {}
                for role, key, cost, delay, withdrawal in adapter.account_jobs:
                    ni = json_value(runner.account_identity(adapter, *targets[key],
                        cost=cost, delay=delay, withdrawal=withdrawal))
                    native[role] = dict(account_id=canonical_hash(ni), identity=ni)
                base_plan = dict(lane=adapter.lane, initial_cash=adapter.initial_cash,
                    account_jobs=adapter.account_jobs, delivery_contract=contract_binding(ledger, adapter))
                bases, work, aliases = prepare_base(ledger, adapter, base_plan, adapter.specs[0], native)
                assert set(bases).isdisjoint(native)
                assert set(bases) == {'base:'+r for r, key, *_ in adapter.account_jobs if key == 'candidate'}
                for row in [*native.values(), *bases.values()]:
                    assert canonical_hash(row['identity']) == row['account_id']
                for entry in directions:
                    role = entry['role']
                    target, details = targets[role]
                    target.to_parquet(folder/(role+'-targets.parquet'), index=True)
                    details['receipt'].to_parquet(folder/(role+'-receipt.parquet'), index=False)
                    frame_refs = {}
                    for name, value in details.items():
                        if isinstance(value, pd.DataFrame):
                            path = folder/(role+'-details-'+name+'.parquet')
                            value.to_parquet(path, index=True)
                            frame_refs[name] = reference(path)
                    entry.update(targets_ref=reference(folder/(role+'-targets.parquet')),
                        receipt_ref=reference(folder/(role+'-receipt.parquet')),
                        targets_identity=runner.frame_identity(target),
                        receipt_identity=runner.frame_identity(details['receipt']),
                        complete_details=dict(metadata=json_value({k:v for k,v in details.items()
                            if not isinstance(v, pd.DataFrame)}), frame_refs=frame_refs))
                    entry.update(source_targets_identity=numeric.source_fp(target),
                        source_receipt_identity=numeric.source_fp(details['receipt']),
                        decisions=[str(pd.Timestamp(day).date()) for day in details['decisions']])
                base_target, base_details = prepared['targets'], prepared['details']
                base_target.to_parquet(folder/'Base-targets.parquet', index=True)
                base_details['receipt'].to_parquet(folder/'Base-receipt.parquet', index=False)
                base_source = dict(targets=numeric.source_fp(base_target),
                    receipt=numeric.source_fp(base_details['receipt']),
                    cropped_targets_ref=reference(folder/'Base-targets.parquet'),
                    cropped_receipt_ref=reference(folder/'Base-receipt.parquet'))
                # Exact original Source producer definition. These are target
                # interventions, never independent publications, fills or power.
                cw = targets['candidate'][0].pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0)
                bw = targets['control'][0].pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0)
                deltas = cw.sub(bw, fill_value=0).abs().sum(axis=1)
                events = dict(unit='formation target difference vs necessarycontrol; not source publication/fill/activity/power',
                    threshold=1e-8, count=int(deltas.gt(1e-8).sum()),
                    formation_L1_deltas={str(d.date()):float(v) for d,v in deltas.items()},
                    scientific_qualification_granted=False)
                write_json(folder/'request.json', request)
                rows.append(dict(item=item, execution_item_id=experiment['item_id'], candidate_id=cid, cohort=q['cohort'], window=q['window'],
                    sessions=len(prepared['sessions']), native_full_NI=native,
                    actual_Base_full_NI=json_value(bases), Base_compute_work_required=list(work),
                    actual_Base_alias_metadata=json_value(aliases), directions=directions,
                    account_jobs=json_value(adapter.account_jobs), role_names=role_names,
                    target_directions=adapter.target_directions, sources=json_value(adapter.sources),
                    session=json_value(adapter.session), historical_admission=hist,
                    constraints=constraints, Base_source_proof=base_source, source_only_target_events=events,
                    request_ref=reference(folder/'request.json'),
                    original_dependency_receipt=json_value(prepared['_dependency_receipt']),
                    preparation_seconds=time.perf_counter()-tick))
            except Exception:
                failure = dict(item=item, stage='FIRE_original_contract', error=traceback.format_exc(),
                    financial_calls=0, automatic_retry=False, production_writes=0)
                write_json(folder/'STOP.json', failure)
                failures.append(dict(item=item, failure_ref=reference(folder/'STOP.json')))
    after = ledger.status()
    current, _, current_revision = session.load_session(ledger, state=after['state'], materialize_accounts=False)
    assert after == status and current == body and current_revision == revision
    result = dict(schema='Root_original_FIRE_readonly_contract_result_v1', author='/root',
        status='prepared_readonly_contract_pending_full_runner_admission', rows=rows, failures=failures,
        provider=provider, request_ref=ctx.stage['request_ref'], Source_version=q['Source_version'],
        body_revision=revision, financial_calls=0, research_ledger_writes=0, PUBLIC_calls=0,
        production_adopted=False, normal_samples_added=0, wall_seconds=time.perf_counter()-began,
        UTC=datetime.now(timezone.utc).isoformat())
    write_json(output/'result.json', result)
    return result


def technical_continue(ctx, q):
    """Original FIRE cached representative and same-mandate continuation.

    The original retained-state/body validators arrive as a frozen dependency.
    Account replay is forbidden. A successful revision alone never authorizes
    a new batch; its actual pool binding and complete fixture are separate gates.
    """
    from copy import deepcopy
    import json
    import os
    from pathlib import Path
    import sys
    import time
    import traceback

    import pandas as pd

    from quant_research import runner
    from quant_research.adapters.central import CentralStore, read_evidence_operation
    from quant_research.adapters.storage import RunStore, Snapshot, json_value, write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.cell_spec import pinned, nas_output
    from quant_research.continuity.contracts import runtime_identity, environment_identity, verify_ref
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.implementation import prepare_check
    from quant_research.continuity.period_coverage import implementation_constraints, supplement_admission
    from quant_research.continuity.representative import validate_delivery, compare_account_tables
    from quant_research.core.experiment import canonical_hash

    assert __debug__ and not sys.flags.optimize
    assert q == json.loads(pinned(ctx.stage['request_ref']).read_bytes())
    assert q['author'] == '/root' and q['actual_owner_PID'] == os.getpid()
    assert q['schema'] == 'Root_FIRE_cached_same_mandate_technical_request_v1'
    assert q['Root_same_mandate_technical_revision_authorized'] is True
    assert q['financial_replay_authorized'] is q['automatic_retry'] is False
    assert q['new_Source_Pure_M_N_PUBLIC_authorized'] is False
    read = lambda ref: json.loads(verify_ref(ref, ctx.workspace).read_bytes())
    legacy = ctx.module('legacy_technical')
    archive = ctx.function('technical_archive')
    code, runtime, environment = runner.code_identity(), runtime_identity(), environment_identity()
    identity = read(q['identity_ref'])
    assert identity == dict(code_identity=code, runtime_identity=runtime, environment_identity=environment)
    financial = read(q['financial_source_check_ref'])
    assert len(financial['files']) == 38
    for row in financial['files']:
        assert reference(row['path'])['sha256'] == row['baseline_sha256']
    qa = read(q['qualification_ref'])
    assert qa['status'] == 'passed' and qa['runtime_identity'] == runtime
    assert qa['financial_replays'] == qa['production_writes'] == 0
    for row in qa['required_evidence_refs']:
        verify_ref(row, ctx.workspace)
    before = read(q['before_snapshot_ref'])
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ctx.workspace, store=CentralStore())
    status = ledger.status()
    assert status == before['status']
    state = status['state']
    source = state['active_version']
    assert source == q['before_Source'] and not state.get('lease') and not state.get('pending')
    assert not any(t['status'] in ('planned', 'retryable', 'running') for t in state['trials'].values())
    store = ledger.store
    stored, revision = store.get('research_session', 'bank_fire_cashflow/'+q['run_id'])
    assert stored == read(before['compact_body_ref']) and revision == before['session_revision']
    assert stored['scope'] == 'historical_supplement' and stored['status'] == 'active'
    assert stored['run_id'] == q['run_id'] and stored['started_at'] == q['started_at']
    assert not stored.get('pending')
    body = session.materialize_session_body(stored, ctx.workspace)
    mandate = ledger.mandate(state)
    assert mandate['execution']['initial_cash'] == 1_000_000
    assert mandate['account_cache'] == ctx.parameters['account_cache']
    old = state['versions'][source]
    assert old['environment'] == environment and old['runtime'] != runtime
    delta = sorted(k for k in set(old['runtime'])|set(runtime) if old['runtime'].get(k) != runtime.get(k))
    assert delta == qa['changed_runtime_files']
    prep = read(q['original_preparation_ref'])
    assert prep['table_count'] == 10 and prep['financial_replays'] == 0
    request = read(q['old_runtime_request_ref'])
    assert request['runtime'] == old['runtime'] and request['mandate'] == mandate
    provider, expected_ni = read(prep['provider_ref']), read(prep['identity_ref'])
    assert provider == mandate['benchmarks'][mandate['target']]
    assert all(code[k] == v for k,v in expected_ni['computation_files'].items())
    # Identity separation may add an unchanged financial definition (for
    # example the capital JSON) previously present only in the frozen NI.
    # Existing financial identity keys still cannot change or disappear.
    assert all(k not in old['runtime'] and runtime[k] == expected_ni['computation_files'][k] == code[k]
               for k in set(delta).intersection(expected_ni['computation_files']))
    updated = {**deepcopy(request), 'runtime':runtime}
    output = nas_output(q['output_root'])
    if ctx.spec['purpose'] == 'engineering_fixture':
        fixture_root = nas_output(ctx.parameters['fixture_root']).resolve()
        assert output.resolve().is_relative_to(fixture_root)
        assert Path(body['timing_path']).resolve().is_relative_to(fixture_root)
    assert not output.exists()
    output.mkdir(parents=True)
    timing = Path(body['timing_path'])
    before_bytes = timing.stat().st_size
    before_prefix = legacy.hash_prefix(timing, before_bytes)
    phase, began = 'cached_representative', time.perf_counter()
    write_json(output/'before-compact-body.json', stored, compact=True)
    write_json(output/'current-runtime-request.json', updated)
    gate = dict(schema='Root_FIRE_same_mandate_technical_gate_v1', author='/root',
        request_ref=ctx.stage['request_ref'], before_Source=source, after_Source=source+1,
        old_head=status['sha256'], old_sequence=status['sequence'], same_mandate_sha256=canonical_hash(mandate),
        original_full_NI=prep['account_id'], changed_runtime_files=delta,
        financial_source_check_ref=q['financial_source_check_ref'], qualification_ref=q['qualification_ref'],
        financial_replay_forbidden=True, new_economic_samples=0, reason=q['reason'])
    write_json(output/'gate.json', gate)
    def fresh():
        assert ledger.status() == status
        assert store.get('research_session', 'bank_fire_cashflow/'+q['run_id']) == (stored, revision)
        assert (runner.code_identity(), runtime_identity(), environment_identity()) == (code, runtime, environment)
    def forbidden(*args, **kwargs):
        raise AssertionError('FIRE_CURRENT_RUNTIME_CACHED_REPRESENTATIVE_REPLAY_FORBIDDEN')
    try:
        with session.session_scope(ledger), read_evidence_operation(), Snapshot.reuse_scope():
            prepared = prepare(provider, updated, ctx.workspace, role='deployed')
            adapter = prepared['adapter']
            adapter.replay = forbidden
            cid = candidate_identity(updated['experiment'])
            constraints = implementation_constraints(mandate, body, cid, ctx.workspace, experiment=updated['experiment'])
            hist = supplement_admission([updated['experiment']], body, ctx.workspace)
            assert constraints == updated['constraints'] and hist == updated['historical_admission']
            targets, details = adapter.targets(adapter.keys[0], adapter.target_directions['candidate'])
            details['_implementation_check'] = prepare_check(adapter, targets, details,
                prepared['sessions'], constraints, historical_admission=hist)
            assert details['_implementation_check']['status'] == 'passed'
            prepared = {**prepared, 'targets':targets, 'details':details}
            dependency = read(prep['current_dependency_receipt_ref'])
            assert prepared['_dependency_receipt']['economic_modules'] == dependency['economic_modules']
            assert prepared['_dependency_receipt']['shared_runtime'] == runtime
            ni = json_value(runner.account_identity(adapter, targets, details, cost=1., delay=1, withdrawal=False))
            assert ni == expected_ni and canonical_hash(ni) == prep['account_id']
            aid = prep['account_id']
            books, manifest = RunStore(prep['current_saved_account_root']).load_account(aid, ni, required=True)
            assert manifest == read(prep['current_saved_account_manifest_ref'])
            reference_manifest = read(prep['reference_manifest_ref'])
            reference_books, other = RunStore(prep['reference_root']).load_account(
                prep['reference_account_id'], reference_manifest['identity'], required=True)
            assert other == reference_manifest and set(books) == set(adapter.account_tables) and len(books) == 10
            compare_account_tables(books, reference_books, account_id=aid, identity=ni,
                reference_id=prep['reference_account_id'], reference_identity=reference_manifest['identity'])
            signatures = {name:runner.frame_identity(frame) for name,frame in books.items()}
            audit = adapter.audit(books, targets, cost=1.)
            assert audit['status'] == 'passed'
            # The preparation receipt can predate the actual production
            # continuation. Compare every field with that production audit,
            # retaining the older preparation audit as historical evidence.
            assert audit == read(q['current_production_audit_ref']), 'current production representative audit fields changed'
            assert signatures == {name:runner.frame_identity(frame) for name,frame in books.items()}
            seeded = RunStore(output/'delivery/accounts')
            seeded.save_account(aid, books, ni, audit)
            after_books, _ = seeded.load_account(aid, ni, required=True)
            for name in books:
                pd.testing.assert_frame_equal(books[name], after_books[name], check_exact=True)
            write_json(output/'cached-all-fields.json', dict(original_full_NI=ni, audit=audit,
                original_manifest=manifest, independent_manifest=other,
                all_ten_tables_typed_exact=True, all_audit_fields_exact=True,
                account_frame_signatures=signatures, financial_replays=0))
            def callback():
                fresh()
                assert json_value(runner.account_identity(adapter, targets, details,
                    cost=1., delay=1, withdrawal=False)) == ni
                return prepared
            rr = validate_delivery(callback, root=output/'delivery', reference_root=prep['reference_root'],
                reference_account=dict(account_id=prep['reference_account_id'], identity=reference_manifest['identity'],
                    manifest_sha256=prep['reference_manifest_ref']['sha256']), cost=1., delay=1, store=store,
                bindings=dict(gate_ref=reference(output/'gate.json'), financial_replay_forbidden=True,
                    same_complete_mandate=True, original_saved_full_NI=aid))
            rep = session.validate_representative(rr, ctx.workspace, adapter=adapter)
            assert len(rep['account_refs']) == 1 and rep['account_refs'][0]['reused'] is True
            assert rep['account_refs'][0]['cache_origin'] == 'run'
        fresh()
        write_json(output/'seven-steps-before-revision.json', dict(status='passed', representative_ref=rr,
            original_full_NI=aid, all_ten_tables_exact=True, financial_replays=0, central_revisions=0))
        archive(store, [ctx.stage['request_ref'], ctx.stage_ref, reference(output/'gate.json'), rr,
            reference(output/'seven-steps-before-revision.json')], output/'gate-readback',
            output/'gate-archive.json', dict(financial_calls=0, Source_changes=0), workspace=ctx.workspace)
        fresh()
        phase = 'same_mandate_revision'
        changed = ledger.revise(dict(mandate=deepcopy(mandate), authorization_ref=reference(output/'gate.json'), reason=q['reason']))
        legacy.retained_state(state, changed['state'], mandate, runtime, environment, q['reason'])
        session.prepare_session(ledger, run_id=q['run_id'], resume=True)
        session.record_validation(ledger, rr)
        final = ledger.status()
        after, after_revision = store.get('research_session', 'bank_fire_cashflow/'+q['run_id'])
        legacy.retained_state(state, final['state'], mandate, runtime, environment, q['reason'])
        legacy.retained_body(stored, after, rr, canonical_hash(mandate), session.verify_workspace_runtime(ledger.workspace))
        assert after['timing_path'] == stored['timing_path']
        assert timing.stat().st_size >= before_bytes and legacy.hash_prefix(timing, before_bytes) == before_prefix
        assert ledger._preflight(final['state'])['status'] == 'passed'
        write_json(output/'after-state.json', final['state'])
        write_json(output/'after-compact-body.json', after, compact=True)
        result = dict(status='passed_original_FIRE_same_mandate_cached_technical_continuation',
            before_Source=source, after_Source=source+1, before_head=status['sha256'], before_sequence=status['sequence'],
            after_head=final['sha256'], after_sequence=final['sequence'], after_stored_revision=after_revision,
            after_state_ref=reference(output/'after-state.json'), after_body_ref=reference(output/'after-compact-body.json'),
            representative_ref=rr, original_full_NI=aid, all_ten_original_tables_exact=True,
            current_runtime=runtime, financial_replays=0, new_Source_Pure_M_N_PUBLIC=0,
            mandate_unchanged=True, original_timing_prefix_exact=True, binding_admission_pending=True)
        write_json(output/'result.json', result)
        return result
    except BaseException:
        write_json(output/'failure.json', dict(phase=phase, traceback=traceback.format_exc(), automatic_retry=False))
        raise
    finally:
        write_json(output/'clock.json', dict(wall_seconds=time.perf_counter()-began, financial_replays=0))
