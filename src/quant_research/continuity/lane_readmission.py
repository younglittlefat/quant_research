"""Technical re-admission of a lane's active version after a financial-identity change (EP-7).

The research contract stays the same. A lane is re-admitted only after its saved
representative is shown to be unchanged on the current committed code:

- ``cached``: the representative's account identity does not depend on changed code. It is
  re-prepared with replay forbidden, its identity and every table are checked exactly against
  the independent reference copy, the seven-step representative runs, and the same mandate is
  revised.
- ``replay``: the Base provider is re-frozen from its own frozen batch input under the current
  committed code (only runtime, environment, release and code bindings may differ), the Base
  account is replayed through the seven-step representative and compared table by table with
  the previous representative, and the mandate changes only its Base provider binding.
- ``rerun``: same mandate and the same frozen provider (one that cannot be re-frozen); the
  previous representative's account is replayed on the current code. Its identity may differ
  from the saved one only in changed code files, and every table must equal the saved books.

``verify`` writes evidence and archives it but never revises; ``revise`` re-checks that nothing
moved since the gate, revises, and requires the preflight to pass. A lease, a pending trial,
uncommitted ``src``, a changed environment or an unchanged runtime refuse before any work.
This replaces the per-lane re-admission scripts of convergence record 3.1.
"""
import subprocess
import time
from contextlib import nullcontext
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .contracts import environment_identity, require, runtime_identity, verify_ref
from ..adapters.storage import RunStore, Snapshot, file_hash, json_value, read_json, write_json
from ..core.experiment import canonical_hash

SPEC = 'lane_readmission_spec_v1'


def _ref(path):
    path = Path(path)
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def _git(workspace, *args):
    return subprocess.check_output(['git', *args], cwd=workspace, text=True).strip()


def _gate_state(ledger):
    status = ledger.status()
    state = status['state']
    require(state.get('lease') is None and not state.get('pending'), 'resolve the lane lease before re-admission')
    require(not any(t['status'] in ('planned', 'retryable', 'running') for t in state['trials'].values()),
            'resolve pending trials before re-admission')
    return status, state, state['versions'][state['active_version']]


def runtime_delta(old_runtime, runtime):
    return sorted(k for k in set(old_runtime) | set(runtime) if old_runtime.get(k) != runtime.get(k))


def _environment_ok(spec, recorded, environment):
    """The recorded environment, or one recorded before the ``process`` field existed (explicit in the spec)."""
    if spec.get('environment_transition') == 'process_field_added':
        return recorded.get('process') is None and \
            {k: v for k, v in recorded.items() if k != 'process'} == {k: v for k, v in environment.items() if k != 'process'}
    return recorded == environment


def _prepared_request(spec, request):
    """The saved request on the current runtime."""
    return {**request, 'runtime': runtime_identity()}


def _provider_bootstrap(spec, provider, workspace):
    """Mount an explicitly ordered subset of the original frozen provider's mapped modules."""
    if 'bootstrap_modules' not in spec:
        return nullcontext()
    from .contracts import verify_provider
    from .execution import provider_dependencies
    names = spec['bootstrap_modules']
    declared = provider.get('dependency_modules', {})
    require(isinstance(names, list) and all(isinstance(name, str) and name for name in names)
            and len(names) == len(set(names)), 'bootstrap_modules must be a list of distinct module names')
    require(provider.get('dependency_mode') == 'frozen' and isinstance(declared, dict)
            and set(names) <= set(declared), 'bootstrap modules must be declared by the original frozen provider')
    verify_provider(provider, workspace)
    bootstrap = {**provider, 'dependency_modules': {name: declared[name] for name in names}, 'dependencies': []}
    return provider_dependencies(bootstrap, workspace)


def _restore_account(store, manifest_ref, account_id, root):
    """Copy one saved account from CAS by its manifest SHA; every table SHA is checked when it is loaded."""
    import shutil
    target = Path(root)/'accounts'/account_id
    require(not target.exists(), 'restored account directory already exists')
    target.mkdir(parents=True)
    shutil.copyfile(store.resolve(manifest_ref['sha256']), target/'manifest.json')
    require(file_hash(target/'manifest.json') == manifest_ref['sha256'], 'restored manifest differs')
    for table in read_json(target/'manifest.json')['tables'].values():
        shutil.copyfile(store.resolve(table['sha256']), target/table['file'])
    return str(Path(root))


def _missing_reference(error):
    """The ``{path, sha256}`` reference whose file was missing, from the frames that were reading it."""
    missing = str(Path(error.filename)).lower()

    def search(value, depth):
        if isinstance(value, dict):
            if isinstance(value.get('path'), str) and isinstance(value.get('sha256'), str) and \
                    str(Path(value['path'])).lower() == missing:
                return value
            items = value.values()
        elif isinstance(value, (list, tuple)):
            items = value
        else:
            return None
        if depth:
            for item in items:
                found = search(item, depth-1)
                if found is not None:
                    return found
        return None

    trace = error.__traceback__
    while trace is not None:
        for value in trace.tb_frame.f_locals.values():
            found = search(value, 4)
            if found is not None:
                return found
        trace = trace.tb_next
    return None


def _byte_identical_source(ledger, ref, workspace):
    """CAS by SHA, or the main checkout's byte-identical copy of a file from a removed worktree of this repository."""
    from ..core.experiment import EvidenceError
    try:
        return Path(ledger.store.resolve(ref['sha256'])), 'cas'
    except EvidenceError:
        pass
    parts = Path(ref['path']).parts
    for index, part in enumerate(parts[:-1]):
        if part.lower().startswith('quant-research'):
            copy = Path(workspace).joinpath(*parts[index+1:])
            if copy.is_file() and file_hash(copy) == ref['sha256']:
                return copy, 'main-checkout'
    require(False, 'no byte-identical source for a missing file', path=ref['path'], sha256=ref['sha256'])


def restore_pinned(ledger, *, spec_ref, output, limit=64):
    """Put back files a frozen provider reads by absolute path, byte for byte from CAS (EP-7).

    Prepares the saved representative with replay forbidden; on each missing file, the reference
    the provider was checking (path and SHA) is restored at its original path and verified. Stops
    at a missing file without a SHA-bound reference. Every restored file is recorded."""
    import shutil
    from .execution import prepare
    workspace = Path(ledger.workspace)
    spec = read_json(verify_ref(spec_ref, workspace))
    status, state, old = _gate_state(ledger)
    require(spec.get('schema') == SPEC and spec.get('lane') == state['lane'], 'unknown or foreign re-admission spec')
    require(_environment_ok(spec, old['environment'], environment_identity()), 'run under the environment of the active version')
    output = Path(output)
    require(not output.exists(), 'use a new restore directory')
    output.mkdir(parents=True)
    if spec.get('preload'):
        __import__(spec['preload'])
    prep = read_json(verify_ref(spec['preparation_ref'], workspace))
    provider = read_json(verify_ref(prep['provider_ref'], workspace))
    request = _prepared_request(spec, read_json(verify_ref(spec['request_ref'], workspace)))
    restored = []
    for _ in range(limit):
        try:
            with _provider_bootstrap(spec, provider, workspace), Snapshot.reuse_scope():
                prepared = prepare(provider, request, workspace, role=spec['role'])
            break
        except FileNotFoundError as error:
            ref = _missing_reference(error)
            require(ref is not None, 'a missing file has no SHA-bound reference to restore', path=str(error.filename))
            target = Path(ref['path'])
            require(not target.exists(), 'restore target already exists', path=str(target))
            source, origin = _byte_identical_source(ledger, ref, workspace)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            require(file_hash(target) == ref['sha256'] and ('bytes' not in ref or target.stat().st_size == ref['bytes']),
                    'restored file differs from its reference', path=str(target))
            restored.append({'path': str(target), 'sha256': ref['sha256'], 'bytes': target.stat().st_size,
                             'source': origin, 'source_path': str(source)})
            write_json(output/'restored-files.json', {'lane': state['lane'], 'files': restored})
    else:
        require(False, 'restore limit reached', restored=len(restored))
    del prepared
    write_json(output/'restored-files.json', {'lane': state['lane'], 'files': restored, 'prepare': 'passed'})
    return {'lane': state['lane'], 'status': 'restored', 'files': len(restored), 'output': str(output)}


def verify(ledger, *, spec_ref, output, authorization_ref):
    workspace = Path(ledger.workspace)
    spec = read_json(verify_ref(spec_ref, workspace))
    status, state, old = _gate_state(ledger)
    lane = state['lane']
    require(spec.get('schema') == SPEC and spec.get('lane') == lane and spec.get('method') in ('cached', 'replay', 'rerun'),
            'unknown or foreign re-admission spec')
    verify_ref(authorization_ref, workspace)
    require(_git(workspace, 'status', '--porcelain', '--', 'src') == '', 'commit src before re-admission')
    runtime, environment = runtime_identity(), environment_identity()
    require(_environment_ok(spec, old['environment'], environment), 'run under the environment recorded by the active version',
            recorded=old['environment'])
    delta = runtime_delta(old['runtime'], runtime)
    require(delta, 'nothing to re-admit: the runtime identity is unchanged')
    output = Path(output)
    require(not output.exists(), 'use a new re-admission directory; earlier attempts are kept')
    output.mkdir(parents=True)
    head = _git(workspace, 'rev-parse', 'HEAD')
    mandate = deepcopy(ledger.mandate(state))
    write_json(output/'runtime-delta.json', {'entries': delta, 'old_runtime': old['runtime'], 'new_runtime': runtime,
                                             'environment': environment, 'main_commit': head})
    gate = {'schema': 'lane_readmission_gate_v1', 'lane': lane, 'method': spec['method'], 'main_commit': head,
            'before_version': state['active_version'], 'before_head': status['sha256'],
            'before_sequence': status['sequence'], 'active_mandate_sha256': canonical_hash(mandate),
            'changed_runtime_entries': len(delta), 'runtime_delta_ref': _ref(output/'runtime-delta.json'),
            'spec_ref': spec_ref, 'authorization_ref': authorization_ref}
    write_json(output/'gate.json', gate)
    started, cpu = time.perf_counter(), time.process_time()
    if spec['method'] == 'cached':
        candidate, steps = mandate, _cached(ledger, spec, mandate, old, delta, output, workspace)
    elif spec['method'] == 'rerun':
        candidate, steps = mandate, _rerun(ledger, spec, mandate, old, delta, output, workspace)
    else:
        candidate, steps = _replay(ledger, spec, mandate, output, workspace)
    changed = sorted(k for k in set(mandate) | set(candidate) if mandate.get(k) != candidate.get(k))
    require(changed in ([], ['benchmarks']), 'a re-admission may change only the Base provider binding', fields=changed)
    if changed:
        roles = sorted(k for k in set(mandate['benchmarks']) | set(candidate['benchmarks'])
                       if mandate['benchmarks'].get(k) != candidate['benchmarks'].get(k))
        require(roles == [mandate['target']], 'only the target Base provider may be re-frozen', roles=roles)
    write_json(output/'candidate-mandate.json', candidate)
    steps.update(status='passed', seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu,
                 central_revisions=0, changed_mandate_fields=changed)
    write_json(output/'seven-steps.json', steps)
    require(ledger.status() == status, 'lane changed during verification')
    refs = [_ref(output/name) for name in ('runtime-delta.json', 'gate.json', 'candidate-mandate.json', 'seven-steps.json')]
    refs += [steps['representative_ref'], spec_ref, authorization_ref]
    with ledger.store.batch_connections():
        archived = ledger.store.archive_evidence(refs, workspace)
    write_json(output/'verify-archive.json', {'refs': refs, 'archive': archived})
    return {'lane': lane, 'status': 'verified', 'method': spec['method'], 'changed_runtime_entries': len(delta),
            'changed_mandate_fields': changed, 'seconds': round(steps['seconds'], 1)}


def _cached(ledger, spec, mandate, old, delta, output, workspace):
    """Same mandate; the saved representative is re-prepared with replay forbidden."""
    from .. import runner
    from .execution import prepare
    from .representative import validate_delivery
    from .session import validate_representative
    if spec.get('preload'):
        __import__(spec['preload'])
    request = read_json(verify_ref(spec['request_ref'], workspace))
    require(request['runtime'] == old['runtime'] and request['mandate'] == mandate,
            'saved representative request differs from the active version')
    prep = read_json(verify_ref(spec['preparation_ref'], workspace))
    provider = read_json(verify_ref(prep['provider_ref'], workspace))
    expected = read_json(verify_ref(prep['identity_ref'], workspace))
    code = runner.code_identity()
    economic = expected['computation_files']
    require(all(code.get(name) == sha for name, sha in economic.items()) and not set(delta) & set(economic),
            'the saved account identity depends on changed code; use the replay method')
    account_id = prep['account_id']
    reference_id = prep.get('reference_account_id', account_id)
    saved_root, reference_root = prep['current_saved_account_root'], prep['reference_root']
    if spec.get('restore_accounts'):
        # Both saved books sit in removed local folders: restore them from CAS by manifest SHA.
        saved_root = _restore_account(ledger.store, prep['current_saved_account_manifest_ref'], account_id,
                                      output/'restored'/'saved')
        reference_root = _restore_account(ledger.store, prep['reference_manifest_ref'], reference_id,
                                          output/'restored'/'reference')
        reference_manifest = read_json(Path(reference_root)/'accounts'/reference_id/'manifest.json')
    else:
        reference_manifest = read_json(verify_ref(prep['reference_manifest_ref'], workspace))
    updated = _prepared_request(spec, deepcopy(request))
    write_json(output/'current-runtime-request.json', updated)

    def forbidden(*args, **kwargs):
        raise AssertionError('READMISSION_REPLAY_FORBIDDEN')

    with _provider_bootstrap(spec, provider, workspace), Snapshot.reuse_scope():
        prepared = prepare(provider, updated, workspace, role=spec['role'])
        adapter = prepared['adapter']
        adapter.replay = forbidden
        check = 'recomputed' if prepared['details'].get('_implementation_check') is not None else 'none'
        if spec.get('carry_implementation_check') and check == 'none' and expected.get('implementation_check'):
            # The original campaign plan formed this check. Carry it; every other identity field must still be
            # equal, and the participation inspection re-runs it on the saved books below.
            prepared['details']['_implementation_check'] = expected['implementation_check']
            check = 'carried_from_saved_identity'
        identity = json_value(runner.account_identity(adapter, prepared['targets'], prepared['details'],
                                                      cost=1.0, delay=1, withdrawal=False))
        require(identity == expected and canonical_hash(identity) == account_id, 'saved representative identity changed')
        books, manifest = RunStore(saved_root).load_account(account_id, identity, required=True)
        independent, other = RunStore(reference_root).load_account(
            reference_id, reference_manifest['identity'], required=True)
        require(set(books) == set(independent) == set(adapter.account_tables) and len(books) == spec['tables'],
                'saved representative table set differs')
        for name in books:
            pd.testing.assert_frame_equal(books[name], independent[name], check_exact=True)
        audit = adapter.audit(books, prepared['targets'], 1.0)
        require(audit['status'] == 'passed', 'saved representative audit failed')
        RunStore(output/'delivery'/'accounts').save_account(account_id, books, identity, audit)
        receipt_ref = validate_delivery(lambda: prepared, root=output/'delivery', reference_root=reference_root,
            reference_account={'account_id': reference_id, 'identity': reference_manifest['identity'],
                               'manifest_sha256': prep['reference_manifest_ref']['sha256']},
            cost=1.0, delay=1, store=ledger.store,
            bindings={'gate_ref': _ref(output/'gate.json'), 'financial_replay_forbidden': True,
                      'original_full_NI': account_id})
        receipt = validate_representative(receipt_ref, workspace, adapter=adapter)
        require(len(receipt['account_refs']) == 1 and receipt['account_refs'][0]['cache_origin'] == 'run',
                'cached re-admission must reuse the saved representative')
    return {'representative_ref': receipt_ref, 'original_full_NI': account_id, 'tables': len(books), 'implementation_check': check,
            'tables_exact': True, 'audit': audit['status'], 'financial_replays': 0,
            'original_manifest': manifest, 'independent_manifest': other}


def _without_code(identity):
    return {k: v for k, v in identity.items() if k != 'computation_files'}


def _rerun(ledger, spec, mandate, old, delta, output, workspace):
    """Same mandate and provider; the previous representative is replayed on the current code."""
    from .. import runner
    from .execution import prepare
    from .representative import validate_delivery
    from .session import validate_representative
    if spec.get('preload'):
        __import__(spec['preload'])
    request = read_json(verify_ref(spec['request_ref'], workspace))
    require(request['runtime'] == old['runtime'] and request['mandate'] == mandate,
            'saved representative request differs from the active version')
    prep = read_json(verify_ref(spec['preparation_ref'], workspace))
    provider = read_json(verify_ref(prep['provider_ref'], workspace))
    expected = read_json(verify_ref(prep['identity_ref'], workspace))
    previous = read_json(verify_ref(spec['representative_ref'], workspace))
    require(len(previous.get('account_refs', [])) == 1, 'previous representative must hold exactly one account')
    account = previous['account_refs'][0]
    if spec.get('previous_readmission') is None:
        require(provider == mandate['benchmarks'][mandate['target']], 'the saved preparation holds another Base provider')
        require(account['identity'] == expected and account['account_id'] == prep['account_id'] == canonical_hash(expected),
                'the previous representative holds another account')
    else:
        # The active representative came from an earlier re-admission of this lane from this same
        # preparation (cached, or a rerun whose identity already names its changed code).
        _require_earlier_readmission(spec, ('cached', 'rerun'), 'preparation_ref', workspace)
        require(account['account_id'] == canonical_hash(account['identity']) and
                _without_code(account['identity']) == _without_code(expected),
                'the previous representative holds another account')
    economic = account['identity']['computation_files']
    updated = _prepared_request(spec, deepcopy(request))
    write_json(output/'current-runtime-request.json', updated)
    formed = {}

    def prepared():
        result = prepare(provider, updated, workspace, role=spec['role'])
        adapter = result['adapter']
        if spec.get('target_direction'):
            # The provider's saved representative used this direction of its own adapter.
            targets, details = adapter.targets(adapter.keys[0], adapter.target_directions[spec['target_direction']])
            result = {**result, 'targets': targets, 'details': details}
        if spec.get('implementation_check') == 'recompute_from_request':
            from .implementation import prepare_check
            check = prepare_check(adapter, result['targets'], result['details'], result['sessions'],
                                  updated['constraints'], historical_admission=updated.get('historical_admission'))
            require(check.get('status') == 'passed', 'implementation check failed on the current code')
            result['details']['_implementation_check'] = check
        elif (spec.get('implementation_check') == 'carry_from_previous' and
              result['details'].get('_implementation_check') is None and account['identity'].get('implementation_check')):
            # As the cached option: the original campaign plan formed this check and the saved request no
            # longer forms it. Every other identity field must still be equal, and the participation
            # inspection re-runs it on the replayed books.
            result['details']['_implementation_check'] = account['identity']['implementation_check']
        identity = json_value(runner.account_identity(adapter, result['targets'], result['details'],
                                                      cost=1.0, delay=1, withdrawal=False))
        moved = sorted(k for k in set(identity['computation_files']) | set(economic)
                       if identity['computation_files'].get(k) != economic.get(k))
        require(_without_code(identity) == _without_code(account['identity']) and set(moved) <= set(delta),
                'the replayed account differs from the saved one beyond changed code', moved=moved)
        formed.update(account_id=canonical_hash(identity), changed_computation_files=moved)
        return result

    with _provider_bootstrap(spec, provider, workspace), Snapshot.reuse_scope():
        receipt_ref = validate_delivery(prepared, root=output/'delivery', reference_root=account['root'],
            reference_account={k: v for k, v in account.items() if k != 'root'}, cost=1.0, delay=1, store=ledger.store,
            bindings={'gate_ref': _ref(output/'gate.json'), 'request': _ref(output/'current-runtime-request.json'),
                      'previous_representative_ref': spec['representative_ref'], 'same_complete_mandate': True})
    receipt = validate_representative(receipt_ref, workspace)
    replayed = receipt['account_refs'][0]
    require(len(receipt['account_refs']) == 1 and replayed['cache_origin'] == 'computed' and
            replayed['account_id'] == formed.get('account_id'), 'a rerun must replay the previous representative')
    return {'representative_ref': receipt_ref, 'previous_representative_ref': spec['representative_ref'],
            'original_full_NI': account['account_id'], 'replayed_account': replayed['account_id'],
            'changed_computation_files': formed['changed_computation_files'], 'tables_exact': True,
            'financial_replays': 1}


def _require_earlier_readmission(spec, methods, input_name, workspace):
    """The earlier re-admission named by the spec: same lane and input, revised, and it registered
    the representative this spec starts from. Returns its spec and result."""
    previous = spec.get('previous_readmission')
    require(previous is not None, 'the spec names no earlier re-admission')
    earlier = read_json(verify_ref(previous['spec_ref'], workspace))
    result = read_json(verify_ref(previous['result_ref'], workspace))
    require(earlier.get('method') in methods and earlier.get('lane') == spec.get('lane') and
            earlier[input_name]['sha256'] == spec[input_name]['sha256'] and
            result.get('status') == 'readmitted' and result.get('lane') == spec.get('lane') and
            ('representative_ref' not in spec or result['representative_ref']['sha256'] == spec['representative_ref']['sha256']),
            'the named earlier re-admission does not lead to this representative')
    return earlier, result


def _require_earlier_refreeze(spec, active_provider, workspace):
    """A lane re-admitted by replay before runs a re-frozen Base provider that no freeze plan holds.

    ``previous_readmission`` names that earlier re-admission (its spec, candidate mandate and
    result); it must have re-frozen this same plan, been revised, and hold the active provider."""
    previous = spec.get('previous_readmission')
    require(previous is not None, 'the freeze plan does not hold the active Base provider')
    earlier = read_json(verify_ref(previous['spec_ref'], workspace))
    candidate = read_json(verify_ref(previous['candidate_mandate_ref'], workspace))
    result = read_json(verify_ref(previous['result_ref'], workspace))
    require(earlier.get('method') == 'replay' and earlier.get('lane') == spec.get('lane') and
            earlier['freeze_plan_ref']['sha256'] == spec['freeze_plan_ref']['sha256'] and
            result.get('status') == 'readmitted' and result.get('lane') == spec.get('lane') and
            candidate['benchmarks'][candidate['target']] == active_provider,
            'the active Base provider is not an earlier re-freeze of this freeze plan')


def _replay(ledger, spec, mandate, output, workspace):
    """Re-freeze the Base provider, replay the representative and compare it exactly with the previous one."""
    from .execution import prepare
    from .representative import validate_delivery
    from .session import validate_representative
    from quant_research_signal_runtime.observation import Guard
    from quant_research_signal_runtime.workflow import refreeze_batch_provider
    plan = read_json(verify_ref(spec['freeze_plan_ref'], workspace))
    old_provider = mandate['benchmarks'][mandate['target']]
    if read_json(verify_ref(plan['provider_ref'], workspace)) != old_provider:
        _require_earlier_refreeze(spec, old_provider, workspace)
    provider, differing = refreeze_batch_provider(workspace, plan_ref=spec['freeze_plan_ref'], destination=output/'base')
    candidate = deepcopy(mandate)
    candidate['benchmarks'][candidate['target']] = provider
    request = read_json(verify_ref(spec['base_request_ref'], workspace))
    require(request['mandate']['benchmarks'][mandate['target']]['config'] == old_provider['config'] or
            request['mandate']['benchmarks'][mandate['target']] == old_provider,
            'the saved Base request belongs to another Base provider')
    request = {**request, 'mandate': candidate, 'runtime': runtime_identity()}
    write_json(output/'base-request.json', request)
    previous = read_json(verify_ref(spec['representative_ref'], workspace))
    require(len(previous.get('account_refs', [])) == 1, 'previous representative must hold exactly one account')
    account = previous['account_refs'][0]
    reference_account = {key: value for key, value in account.items() if key != 'root'}
    Guard(provider).install()
    receipt_ref = validate_delivery(lambda: prepare(provider, request, workspace, role='base'), root=output/'delivery',
        reference_root=account['root'], reference_account=reference_account, cost=1.0, delay=1, store=ledger.store,
        computation_files={**runtime_identity(), 'provider': canonical_hash(provider)},
        bindings={'provider': _ref(output/'base'/'provider.json'), 'request': _ref(output/'base-request.json')})
    receipt = validate_representative(receipt_ref, workspace)
    return candidate, {'representative_ref': receipt_ref, 'previous_representative_ref': spec['representative_ref'],
                       'replayed_account': receipt['account_refs'][0]['account_id'],
                       'reference_account': account['account_id'], 'refrozen_packet_fields': differing,
                       'financial_replays': 1}


def revise(ledger, *, output, reason):
    workspace = Path(ledger.workspace)
    output = Path(output)
    gate, steps = read_json(output/'gate.json'), read_json(output/'seven-steps.json')
    candidate = read_json(output/'candidate-mandate.json')
    require(steps.get('status') == 'passed' and not (output/'result.json').exists(), 'verification incomplete or already revised')
    status, state, old = _gate_state(ledger)
    require((status['sha256'], status['sequence'], state['active_version']) ==
            (gate['before_head'], gate['before_sequence'], gate['before_version']), 'lane moved since the gate')
    require(canonical_hash(ledger.mandate(state)) == gate['active_mandate_sha256'], 'active mandate changed since the gate')
    require(_git(workspace, 'rev-parse', 'HEAD') == gate['main_commit'] and
            _git(workspace, 'status', '--porcelain', '--', 'src') == '', 'code changed since the gate')
    require(read_json(output/'runtime-delta.json')['new_runtime'] == runtime_identity(), 'runtime changed since the gate')
    from .session import validate_representative
    validate_representative(steps['representative_ref'], workspace)
    changed = ledger.revise({'mandate': candidate, 'reason': reason, 'authorization_ref': _ref(output/'gate.json')})
    new_state = changed['state']
    require(new_state['versions'][:-1] == state['versions'] and new_state['active_version'] == state['active_version']+1,
            'revision did not append exactly one version')
    new = new_state['versions'][-1]
    require(new['mandate'] == candidate and new['runtime'] == runtime_identity() and
            new['environment'] == environment_identity(), 'revised version differs from the verified candidate')
    preflight = ledger._preflight(ledger.status()['state'])
    require(preflight['status'] == 'passed', 'preflight failed after re-admission')
    result = {'status': 'readmitted', 'lane': state['lane'], 'method': gate['method'],
              'before_version': state['active_version'], 'after_version': new_state['active_version'],
              'after_head': changed['sha256'], 'after_sequence': changed['sequence'], 'preflight': preflight,
              'representative_ref': steps['representative_ref'], 'gate_ref': _ref(output/'gate.json'),
              'reason': reason, 'revised_at': datetime.now(timezone.utc).isoformat()}
    write_json(output/'result.json', result)
    with ledger.store.batch_connections():
        archived = ledger.store.archive_evidence([_ref(output/'result.json')], workspace)
    write_json(output/'result-archive.json', {'archive': archived})
    return {k: result[k] for k in ('status', 'lane', 'method', 'before_version', 'after_version')}


def dispatch(ledger, *, mode, output, spec_ref=None, authorization_ref=None, reason=None):
    require(mode in ('restore', 'verify', 'revise'), 'lane-readmit mode is restore, verify or revise')
    if mode == 'restore':
        return restore_pinned(ledger, spec_ref=spec_ref, output=output)
    if mode == 'verify':
        return verify(ledger, spec_ref=spec_ref, output=output, authorization_ref=authorization_ref)
    require(isinstance(reason, str) and reason.strip(), 'revision needs a reason')
    return revise(ledger, output=output, reason=reason)
