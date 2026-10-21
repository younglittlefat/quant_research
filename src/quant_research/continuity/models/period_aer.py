"""Original AER stages; immutable code dependencies are injected by cell spec.

Only technical continuation is migrated in the R13-1 prerequisite. Financial
M/N/review/PUBLIC migration follows the two measured normal cells.
"""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import sys
import time
import traceback
STAGE_VERSION = 1

def prepare_spec(ctx, request):
    """Freeze one M request with current injected identities; never signs it."""
    import re
    import subprocess
    from ..cell_spec import nas_output, pinned
    from ..cell_pipeline import reference
    u = ctx.module('utility')
    read, ref = u.read, u.ref
    assert request['phase'] == 'M' and re.fullmatch(r'AER\d{3}-\d{2}', request['item'])
    owner = request['actual_owner_PID']
    assert type(owner) is int and owner > 0
    command = ("Get-CimInstance Win32_Process -Filter 'ProcessId=" + str(owner) +
               "' | Select-Object ProcessId,ExecutablePath,CommandLine | ConvertTo-Json -Compress")
    actual = json.loads(subprocess.check_output(
        ['powershell.exe', '-NoProfile', '-Command', command], text=True))
    assert actual['ProcessId'] == owner
    assert actual['ExecutablePath'] == ctx.parameters['python_executable']
    assert 'tools/run_frozen_cells_owner.py' in actual['CommandLine']
    binding = read(request['binding_result_ref'])
    assert binding['status'] == 'passed' and binding['financial_calls'] == 0
    selected = [c for c in binding['cells'] if c['item'] == request['item']]
    assert len(selected) == 1
    pure = read(binding['Pure_ref'])
    first_ref = request['first_family_closure_ref']
    assert (pure['rows'][0]['item'] == request['item']) == (first_ref is None)
    if first_ref is not None:
        read(first_ref)
    spec = read(request['template_spec_ref'])
    q = deepcopy(read(spec['cells'][0]['stages'][0]['request_ref']))
    identity_ref = request['identity_ref']
    identity = read(identity_ref)
    q.update(actual_owner_PID=owner, binding_result_ref=request['binding_result_ref'],
             identity_ref=identity_ref, helper_ref=ctx.ref('legacy_m'), utility_ref=ctx.ref('utility'),
             guard_receipt_ref=request['guard_receipt_ref'], Pure_ref=binding['Pure_ref'],
             Root_Pure_adoption_ref=binding['Root_Pure_adoption_ref'], item=request['item'],
             registered_zero_account_repair_ref=None, first_family_closure_ref=first_ref,
             saved_stage_profile_refs=request['saved_stage_profile_refs'])
    receipt = read(q['guard_receipt_ref'])
    assert receipt['author'] == '/root' and receipt['Root_actual_CIM_full_tuples_and_parent_read'] is True
    assert receipt['future_process_authorized'] is False
    version = binding['checkpoint_after']['Source_version']
    for profile_ref in q['saved_stage_profile_refs'].values():
        profile = read(profile_ref)
        assert profile['Source_version'] == version
        assert profile['runtime_identity'] == identity['runtime_identity']
        assert profile['environment_identity'] == identity['environment_identity']
    slug = request['item'].replace('-', '')
    leaf = f'Root-{slug}-original2024-Pool-M-current{version}-solo-Round13-owner{owner}-attempt01'
    q['output_root'] = str(nas_output(ctx.parameters['working_root']) / leaf)
    assert not Path(q['output_root']).exists()
    root = nas_output(request['output_root'])
    root.mkdir(exist_ok=False)

    def save(name, value):
        path = root/name
        with path.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
        return reference(path)

    qref = save('request.json', q)
    cell = deepcopy(spec['cells'][0])
    cell.update(cell_id=f'{slug}_original2024_current{version}_M', definition_ref=binding['Pure_ref'],
                base_lineage_ref=binding['Root_Pure_adoption_ref'],
                roles={**selected[0]['native'], **selected[0]['true_Base']})
    stage = dict(name='M', call_style='reference', function='main', entrypoint_ref=q['helper_ref'],
                 request_ref=qref, request_required_fields=['actual_owner_PID', 'Root_current_context_read_authorized'],
                 request_non_null_fields=['binding_result_ref', 'Pure_ref', 'Root_Pure_adoption_ref', 'saved_stage_profile_refs'],
                 result_path=str(Path(q['output_root'])/'result.json'),
                 accepted_status='passed_STOP_before_saved_N_Root_six_independent_review_and_PUBLIC')
    if request.get('timing') is not None:
        stage['timing'] = deepcopy(request['timing'])
        for rule in stage['timing']['rules']:
            pinned(rule['module_ref'])
    cell['stages'] = [stage]
    # The financial stage remains the original frozen v1 entry during R13-1.
    spec.update(schema='research_cell_batch_v1', cells=[cell])
    for name in ('dependencies', 'parameters'):
        spec.pop(name, None)
    spec_ref = save('spec.json', spec)
    return dict(status='passed', spec_ref=spec_ref, request_ref=qref, M_output=q['output_root'],
                funds_authorized=False, new_subagents=0, migrated_scope='spec preparation only')

def technical_continue(ctx, request):
    P = ctx.workspace
    assert __debug__ and (not sys.flags.optimize) and (Path.cwd().resolve() == P)
    assert Path(sys.executable).resolve() == Path(ctx.parameters['python_executable']).resolve()
    u = ctx.module('utility')
    (read, ref) = (u.read, u.ref)
    qref = ctx.stage['request_ref']
    q = request
    assert q == read(qref)
    assert set(q) == {'schema', 'author', 'actual_owner_PID', 'helper_ref', 'utility_ref', 'guard_receipt_ref', 'before_snapshot_ref', 'old_runtime_request_ref', 'preparation_ref', 'identity_ref', 'QA_ref', 'output_root', 'reason', 'Root_adopted_exact_runtime_changes', 'Root_same_mandate_technical_revision_authorized', 'financial_replay_authorized', 'new_research_Source_Pure_M_N_PUBLIC_authorized', 'automatic_retry'}
    assert q['schema'] == 'Root_AER_cached_runtime_continuation_v1'
    assert q['author'] == '/root' and q['actual_owner_PID'] == os.getpid()
    assert q['helper_ref'] == ctx.stage_ref and q['utility_ref'] == ref(ctx.ref('utility')['path'])
    assert q['Root_adopted_exact_runtime_changes'] is q['Root_same_mandate_technical_revision_authorized'] is True
    assert q['financial_replay_authorized'] is q['new_research_Source_Pure_M_N_PUBLIC_authorized'] is q['automatic_retry'] is False
    assert ctx.ref('guard')['sha256'] == u.GUARD_SHA
    guard_module = ctx.module('guard')
    guard_module.configure_inspected_receipt(q['guard_receipt_ref'])
    guard = guard_module.no_financial_process
    guard()
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import RunStore, Snapshot, json_value, write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.representative import validate_delivery
    from quant_research.core.nas_paths import resolved_nas_unc
    import pandas as pd
    identity = read(q['identity_ref'])
    (code, runtime, environment) = (runner.code_identity(), runtime_identity(), environment_identity())
    assert identity['code_identity'] == code and identity['runtime_identity'] == runtime
    assert identity['environment_identity'] == environment
    qa = read(q['QA_ref'])
    assert qa['status'] == 'passed' and qa['runtime_identity'] == runtime
    assert qa['code_identity'] == code and qa['new_financial_calls'] == 0
    previous = read(q['before_snapshot_ref'])
    store = CentralStore()
    ledger = MySQLResearchLedger(u.LANE, workspace=P, store=store)
    (status, body, before) = u.point(ledger)
    assert before == previous['checkpoint']
    source_before = previous['expected_active_Source']
    assert type(source_before) is int and before['Source_version'] == source_before
    assert body == read(previous['compact_body_ref'])
    state = status['state']
    old_version = state['versions'][source_before]
    mandate = deepcopy(ledger.mandate(state))
    assert not state.get('lease') and (not state.get('pending')) and (not body.get('pending'))
    assert not any((t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values()))
    assert mandate['account_cache'] == str(u.CACHE) and resolved_nas_unc(u.CACHE) is not None
    assert old_version['environment'] == environment and old_version['runtime'] != runtime
    delta = {name: {'before': old_version['runtime'].get(name), 'after': runtime.get(name)} for name in sorted(set(old_version['runtime']) | set(runtime)) if old_version['runtime'].get(name) != runtime.get(name)}
    assert delta and set(delta) == set(qa['changed_runtime_files'])
    assert q['reason'] and body['provider_execution_ref'] is not None
    prep = read(q['preparation_ref'])
    original = read(q['old_runtime_request_ref'])
    assert original['runtime'] == old_version['runtime'] and original['mandate'] == mandate
    request = {**deepcopy(original), 'runtime': runtime}
    assert request['window'] == {'start': '2021-01-04', 'end': '2021-12-31'}
    provider = json.loads(Path(prep['provider_ref']['path']).read_text('utf-8-sig'))
    assert ref(prep['provider_ref']['path'])['sha256'] == prep['provider_ref']['sha256']
    expected_ni = json.loads(Path(prep['identity_ref']['path']).read_text('utf-8-sig'))
    assert ref(prep['identity_ref']['path'])['sha256'] == prep['identity_ref']['sha256']
    economic = expected_ni['computation_files']
    assert all((code[name] == sha for (name, sha) in economic.items()))
    assert qa['economic_code_identity'] == economic and (not set(delta).intersection(economic))
    aid = ctx.parameters['representative_account_id']
    assert prep['account_id'] == aid and prep['table_count'] == 7
    output = Path(q['output_root'])
    assert output.parent == u.W and (not output.exists()) and (resolved_nas_unc(output) is not None)
    timing = Path(body['timing_path'])
    assert resolved_nas_unc(timing) is not None
    before_clock = ref(timing)
    output.mkdir()
    (tick, cpu) = (time.perf_counter(), time.process_time())
    write_json(output / 'before-stored-body.json', body, compact=True)
    write_json(output / 'explicit-runtime-only-delta.json', dict(runtime_differences=delta, old_runtime=old_version['runtime'], new_runtime=runtime, mandate_unchanged=True, code_identity=code, economic_code_identity=economic, environment_unchanged=True, before_checkpoint=before, old_timing_ref=before_clock, original_failure_ref=previous['old_failure_ref'], old_performance_blocks_unchanged=True, new_financial_calls=0))
    write_json(output / 'current-runtime-request.json', request)
    gate = dict(schema='Root_AER_cached_same_mandate_runtime_only_gate_v1', author='/root', request_ref=qref, original_run_id=u.RUN, original_started_at=u.START, original_full_NI=aid, runtime_delta_ref=ref(output / 'explicit-runtime-only-delta.json'), financial_replay_forbidden=True, changed_mandate_fields=[], reason=q['reason'])
    write_json(output / 'gate.json', gate)
    archiver = ctx.module('technical_archive')
    gate_members = [qref, ctx.stage_ref, q['utility_ref'], q['guard_receipt_ref'], q['before_snapshot_ref'], q['old_runtime_request_ref'], q['preparation_ref'], q['identity_ref'], q['QA_ref'], ref(output / 'gate.json'), ref(output / 'explicit-runtime-only-delta.json'), ref(output / 'current-runtime-request.json')]
    closeout = read(qa['before_Source_closeout_manifest_ref'])
    assert closeout['status'] == 'passed_frozen_original_failure_clocks_Git_and_QA'
    for item in closeout['references']:
        assert ref(item['path']) == item
        gate_members.append(item)
    archiver.archive(store, gate_members, output / 'gate-readback', output / 'gate-archive.json', dict(proof_ref=ref(output / 'gate.json'), financial_calls=0, Source_changes=0))
    phase = 'cached_seven_steps'
    try:

        def forbidden(*args, **kwargs):
            raise AssertionError('AER_RUNTIME_FINANCIAL_REPLAY_FORBIDDEN')
        with Snapshot.reuse_scope(), session._session_timing_scope(body, P / 'artifacts/research-sessions' / u.RUN / 'session.json'):
            prepared = prepare(provider, request, P, role='benchmark')
            adapter = prepared['adapter']
            adapter.replay = forbidden
            ni = json_value(runner.account_identity(adapter, prepared['targets'], prepared['details'], cost=1.0, delay=1, withdrawal=False))
            assert ni == expected_ni and runner.canonical_hash(ni) == aid
            (books, manifest) = RunStore(prep['current_saved_account_root']).load_account(aid, ni, required=True)
            (independent, other) = RunStore(prep['reference_root']).load_account(aid, ni, required=True)
            assert set(books) == set(independent) == set(adapter.account_tables) and len(books) == 7
            for name in books:
                pd.testing.assert_frame_equal(books[name], independent[name], check_exact=True)
            audit = adapter.audit(books, prepared['targets'], 1.0)
            assert audit['status'] == 'passed'
            seed = RunStore(output / 'delivery/accounts')
            seed.save_account(aid, books, ni, audit)

            def callback():
                assert (runner.code_identity(), runtime_identity(), environment_identity()) == (code, runtime, environment)
                return prepared
            rr = validate_delivery(callback, root=output / 'delivery', reference_root=prep['reference_root'], reference_account={'account_id': aid, 'identity': ni, 'manifest_sha256': prep['reference_manifest_ref']['sha256']}, cost=1.0, delay=1, store=store, bindings={'gate_ref': ref(output / 'gate.json'), 'gate_archive_ref': ref(output / 'gate-archive.json'), 'financial_replay_forbidden': True, 'original_full_NI': aid, 'same_original_seven_books': True})
            receipt = session.validate_representative(rr, P, adapter=adapter)
            assert len(receipt['account_refs']) == 1 and receipt['account_refs'][0]['reused'] is True
            assert receipt['account_refs'][0]['cache_origin'] == 'run'
        write_json(output / 'seven-steps-before-revision.json', dict(status='passed', representative_ref=rr, full_original_NI_exact=True, seven_tables_exact=True, financial_replays=0, original_manifest=manifest, independent_manifest=other))
        guard()
        assert u.point(ledger) == (status, body, before)
        assert (runner.code_identity(), runtime_identity(), environment_identity()) == (code, runtime, environment)
        phase = 'same_mandate_technical_revision'
        changed = ledger.revise({'mandate': mandate, 'reason': q['reason'], 'authorization_ref': ref(output / 'gate.json')})
        expected = deepcopy(state)
        assert changed['state']['versions'][:-1] == state['versions']
        expected['versions'] = changed['state']['versions']
        new = expected['versions'][-1]
        assert new['mandate'] == mandate and new['runtime'] == runtime and (new['environment'] == environment)
        expected.update(active_version=source_before + 1, mode='broad_search', next_reason=q['reason'])
        for row in expected['directions'].values():
            if row['status'] in ('active', 'proposed', 'converged_positive'):
                row['status'] = 'prior_mandate'
        assert changed['state'] == expected
        session.prepare_session(ledger, run_id=u.RUN, resume=True)
        session.record_validation(ledger, rr)
        (final_status, final_body, final) = u.point(ledger)
        assert final_status['state'] == changed['state'] and final_status['sha256'] == changed['sha256']
        assert final_status['sequence'] == changed['sequence'] and final['Source_version'] == source_before + 1
        differences = [key for key in set(body) | set(final_body) if body.get(key) != final_body.get(key)]
        assert set(differences) <= {'history_ref', 'runtime_location', 'mandate_sha256', 'validation_ref'}
        assert final_body['run_id'] == u.RUN and final_body['started_at'] == u.START
        assert final_body['timing_path'] == body['timing_path']
        with timing.open('rb') as stream:
            import hashlib
            digest = hashlib.sha256()
            left = before_clock['bytes']
            while left:
                chunk = stream.read(min(left, 1048576))
                assert chunk
                digest.update(chunk)
                left -= len(chunk)
        assert digest.hexdigest() == before_clock['sha256']
        assert ledger._preflight(final_status['state'])['status'] == 'passed'
        write_json(output / 'after-stored-body.json', final_body, compact=True)
        result = dict(status='passed_original_AER_same_mandate_cached_runtime_only', author='/root', before_checkpoint=before, after_checkpoint=final, old_runtime=old_version['runtime'], current_runtime=runtime, runtime_delta_ref=ref(output / 'explicit-runtime-only-delta.json'), representative_ref=rr, original_full_NI=aid, all_seven_original_tables_exact=True, current_runtime_request_ref=ref(output / 'current-runtime-request.json'), same_run_id=u.RUN, same_started_at=u.START, changed_mandate_fields=[], changed_session_fields=differences, original_timing_prefix_exact=True, financial_replays=0, new_research_Source_values=0, new_Pure=0, new_M_N_PUBLIC=0, gate_recoveries=0, provider_binding_repairs=0, automatic_retry=False, future_financial_authorized=False, after_head=final_status['sha256'], after_sequence=final_status['sequence'], after_body_ref=ref(output / 'after-stored-body.json'))
        write_json(output / 'result.json', result)
        archiver.archive(store, [*gate_members, ref(output / 'result.json'), ref(output / 'after-stored-body.json'), ref(output / 'seven-steps-before-revision.json'), rr], output / 'archive-readback', output / 'archive/archive.json', dict(proof_ref=ref(output / 'result.json'), financial_calls=0, Source_changes=1))
    except BaseException:
        write_json(output / 'failure.json', dict(phase=phase, traceback=traceback.format_exc(), automatic_retry=False))
        raise
    finally:
        write_json(output / 'clock.json', dict(wall_seconds_before_outer_close=time.perf_counter() - tick, CPU_seconds=time.process_time() - cpu, human_seconds=None, financial_replays=0, automatic_retry=False, finished_UTC=datetime.now(timezone.utc).isoformat()))
    return result
