"""EP-7 technical re-admission: refusals before any work and the only allowed mandate change."""
import json
from copy import deepcopy

import pytest

from quant_research.continuity import lane_readmission as readmission
from quant_research.continuity.contracts import environment_identity, runtime_identity
from quant_research.core.experiment import EvidenceError

LANE = 'financial_sector_tactical_allocation'


class Ledger:
    """Like the central ledger, it exposes the lane only through its state."""

    def __init__(self, workspace, state):
        self.workspace, self.state = workspace, state

    def status(self):
        return {'state': self.state, 'sha256': 'head', 'sequence': 7}

    def mandate(self, state):
        return state['versions'][state['active_version']]['mandate']


def _state(*, runtime=None, environment=None, lease=None, trials=None):
    mandate = {'lane': LANE, 'target': 'research_base', 'objective': 'same',
               'benchmarks': {'research_base': {'config': {'packet_ref': 'old'}}, 'mechanism_control': {'config': {}}}}
    return {'lane': LANE, 'lease': lease, 'trials': trials or {}, 'active_version': 0,
            'versions': [{'mandate': mandate, 'runtime': runtime if runtime is not None else {'runner.py': 'old'},
                          'environment': environment if environment is not None else environment_identity()}]}


def _files(tmp_path, method='replay'):
    spec, authorization = tmp_path/'spec.json', tmp_path/'authorization.json'
    spec.write_text(json.dumps({'schema': readmission.SPEC, 'lane': LANE, 'method': method}), encoding='utf-8')
    authorization.write_text('{"text": "re-admit"}', encoding='utf-8')
    return readmission._ref(spec), readmission._ref(authorization)


@pytest.fixture
def committed(monkeypatch):
    monkeypatch.setattr(readmission, '_git', lambda workspace, *args: '' if args[0] == 'status' else 'abc')


@pytest.mark.parametrize('state,match', [
    (lambda: _state(lease={'owner': 'x'}), 'lease'),
    (lambda: _state(trials={'t': {'status': 'running'}}), 'pending trials'),
    (lambda: _state(runtime=runtime_identity()), 'nothing to re-admit'),
    (lambda: _state(environment={'python': 'other'}), 'environment'),
])
def test_gate_refuses_before_any_work(tmp_path, committed, state, match):
    spec, authorization = _files(tmp_path)
    with pytest.raises(EvidenceError, match=match):
        readmission.verify(Ledger(tmp_path, state()), spec_ref=spec, output=tmp_path/'out', authorization_ref=authorization)
    assert not (tmp_path/'out').exists()


def test_uncommitted_src_refuses(tmp_path, monkeypatch):
    monkeypatch.setattr(readmission, '_git', lambda workspace, *args: ' M src/x.py' if args[0] == 'status' else 'abc')
    spec, authorization = _files(tmp_path)
    with pytest.raises(EvidenceError, match='commit src'):
        readmission.verify(Ledger(tmp_path, _state()), spec_ref=spec, output=tmp_path/'out', authorization_ref=authorization)


@pytest.mark.parametrize('change,match', [
    (lambda m: m.update(objective='other'), 'only the Base provider binding'),
    (lambda m: m['benchmarks']['mechanism_control'].update(config={'x': 1}), 'only the target Base provider'),
])
def test_only_the_target_base_binding_may_change(tmp_path, committed, monkeypatch, change, match):
    spec, authorization = _files(tmp_path)

    def replay(ledger, spec, mandate, output, workspace):
        candidate = deepcopy(mandate)
        change(candidate)
        return candidate, {'representative_ref': spec}
    monkeypatch.setattr(readmission, '_replay', replay)
    with pytest.raises(EvidenceError, match=match):
        readmission.verify(Ledger(tmp_path, _state()), spec_ref=spec, output=tmp_path/'out', authorization_ref=authorization)
    assert not (tmp_path/'out'/'candidate-mandate.json').exists()


def test_environment_transition_only_adds_the_missing_process_field():
    current = environment_identity()
    older = {k: v for k, v in current.items() if k != 'process'}
    spec = {'environment_transition': 'process_field_added'}
    assert readmission._environment_ok(spec, older, current)
    assert not readmission._environment_ok({}, older, current)
    assert not readmission._environment_ok(spec, {**older, 'python': 'other'}, current)
    assert not readmission._environment_ok(spec, current, {**current, 'process': {'python_hash_seed': 'x'}})


def test_missing_reference_is_read_from_the_failing_frame(tmp_path):
    reference = {'path': str(tmp_path/'gone'/'fixed-inputs.json'), 'sha256': 'a'*64, 'bytes': 3}

    def checked(r):
        return open(r['path'], 'rb')
    try:
        checked(reference)
    except FileNotFoundError as error:
        assert readmission._missing_reference(error) == reference
    def bind(protocol):  # the reference sits inside another structure, as in frozen trend code
        return open(protocol['signal_ref']['path'], 'rb')
    try:
        bind({'signal_ref': reference, 'other': [1, 2]})
    except FileNotFoundError as error:
        assert readmission._missing_reference(error) == reference
    try:
        open(tmp_path/'other.json', 'rb')
    except FileNotFoundError as error:
        assert readmission._missing_reference(error) is None


def _rerun_files(tmp_path, *, request_runtime=None, account_identity=None):
    from quant_research.core.experiment import canonical_hash
    state = _state()
    old, mandate = state['versions'][0], state['versions'][0]['mandate']
    expected = {'computation_files': {'core/share_exchange_audit.py': 'old', 'lanes/fire.py': 'same'}, 'targets': 't'}

    def put(name, value):
        (tmp_path/name).write_text(json.dumps(value), encoding='utf-8')
        return readmission._ref(tmp_path/name)
    provider = mandate['benchmarks']['research_base']
    held = account_identity or expected
    prep = put('prep.json', {'provider_ref': put('provider.json', provider), 'identity_ref': put('identity.json', expected),
                             'account_id': canonical_hash(expected)})
    spec = {'role': 'deployed',
            'request_ref': put('request.json', {'runtime': request_runtime or old['runtime'], 'mandate': mandate}),
            'preparation_ref': prep,
            'representative_ref': put('representative.json', {'account_refs': [
                {'account_id': canonical_hash(held), 'identity': held, 'root': str(tmp_path)}]})}
    (tmp_path/'gate.json').write_text('{}', encoding='utf-8')
    return spec, mandate, old, expected


def test_rerun_refuses_a_request_or_account_of_another_version(tmp_path):
    spec, mandate, old, expected = _rerun_files(tmp_path, request_runtime={'runner.py': 'other'})
    with pytest.raises(EvidenceError, match='request differs'):
        readmission._rerun(None, spec, mandate, old, [], tmp_path, tmp_path)
    other = tmp_path/'other'
    other.mkdir()
    spec, mandate, old, expected = _rerun_files(other, account_identity={**expected, 'targets': 'x'})
    with pytest.raises(EvidenceError, match='another account'):
        readmission._rerun(None, spec, mandate, old, [], other, other)


@pytest.mark.parametrize('replayed,delta,match', [
    ({'computation_files': {'core/share_exchange_audit.py': 'new', 'lanes/fire.py': 'same'}, 'targets': 't'},
     ['core/share_exchange_audit.py'], None),
    ({'computation_files': {'core/share_exchange_audit.py': 'new', 'lanes/fire.py': 'same'}, 'targets': 'other'},
     ['core/share_exchange_audit.py'], 'beyond changed code'),
    ({'computation_files': {'core/share_exchange_audit.py': 'new', 'lanes/fire.py': 'moved'}, 'targets': 't'},
     ['core/share_exchange_audit.py'], 'beyond changed code'),
])
def test_rerun_identity_may_differ_only_in_changed_code(tmp_path, monkeypatch, replayed, delta, match):
    from quant_research import runner
    from quant_research.continuity import execution, representative, session
    from quant_research.core.experiment import canonical_hash
    spec, mandate, old, expected = _rerun_files(tmp_path)

    class Adapter:
        keys = ['k']
    monkeypatch.setattr(execution, 'prepare', lambda *a, **k: {'adapter': Adapter(), 'targets': 'T', 'details': {}, 'sessions': []})
    monkeypatch.setattr(runner, 'account_identity', lambda *a, **k: replayed)

    def delivery(prepare, **kwargs):
        prepare()
        return {'path': 'receipt'}
    monkeypatch.setattr(representative, 'validate_delivery', delivery)
    monkeypatch.setattr(session, 'validate_representative', lambda ref, workspace: {
        'account_refs': [{'cache_origin': 'computed', 'account_id': canonical_hash(replayed)}]})
    ledger = type('L', (), {'store': None})()
    if match:
        with pytest.raises(EvidenceError, match=match):
            readmission._rerun(ledger, spec, mandate, old, delta, tmp_path, tmp_path)
    else:
        steps = readmission._rerun(ledger, spec, mandate, old, delta, tmp_path, tmp_path)
        assert steps['changed_computation_files'] == delta and steps['financial_replays'] == 1


def test_provider_scope_runs_one_or_two_account_processes():
    from quant_research_signal_runtime.provider import _scope
    base = {'rule': 'signal_limited_adoption_v1', 'lane': LANE, 'capability': 'weights',
            'account_model': 'fsta_adjusted_units', 'initial_cash': 100_000_000, 'budget_basis': 'b',
            'stop_rule': 's', 'limitations': ['l'], 'prepare_seconds': 120, 'task_seconds': 1,
            'process_tree_rss_bytes': 1, 'max_rows': 1, 'max_sessions': 1, 'max_definitions': 1}
    for count in (1, 2):
        assert _scope({**base, 'concurrency': count})['concurrency'] == count
    with pytest.raises(EvidenceError, match='one or two'):
        _scope({**base, 'concurrency': 3})


def test_a_second_replay_needs_the_earlier_refreeze_of_the_same_plan(tmp_path, monkeypatch):
    def put(name, value):
        (tmp_path/name).write_text(json.dumps(value), encoding='utf-8')
        return readmission._ref(tmp_path/name)
    original, refrozen = {'config': {'packet_ref': 'v41'}}, {'config': {'packet_ref': 'v42'}}
    mandate = {'target': 'research_base', 'benchmarks': {'research_base': refrozen}}
    plan = put('plan.json', {'provider_ref': put('provider.json', original)})
    earlier = {'spec_ref': put('earlier-spec.json', {'method': 'replay', 'lane': LANE, 'freeze_plan_ref': plan}),
               'candidate_mandate_ref': put('earlier-mandate.json', mandate),
               'result_ref': put('earlier-result.json', {'status': 'readmitted', 'lane': LANE})}
    spec = {'lane': LANE, 'method': 'replay', 'freeze_plan_ref': plan}
    with pytest.raises(EvidenceError, match='does not hold the active Base provider'):
        readmission._replay(None, spec, mandate, tmp_path/'out', tmp_path)
    stranger = {**earlier, 'candidate_mandate_ref': put('other-mandate.json', {**mandate, 'benchmarks': {'research_base': original}})}
    with pytest.raises(EvidenceError, match='not an earlier re-freeze'):
        readmission._replay(None, {**spec, 'previous_readmission': stranger}, mandate, tmp_path/'out', tmp_path)
    import quant_research_signal_runtime.workflow as workflow
    monkeypatch.setattr(workflow, 'refreeze_batch_provider', lambda *a, **k: (_ for _ in ()).throw(RuntimeError('refreeze reached')))
    with pytest.raises(RuntimeError, match='refreeze reached'):
        readmission._replay(None, {**spec, 'previous_readmission': earlier}, mandate, tmp_path/'out', tmp_path)


def test_a_second_rerun_starts_from_the_earlier_readmissions_representative(tmp_path, monkeypatch):
    from quant_research import runner
    from quant_research.continuity import execution, representative, session
    from quant_research.core.experiment import canonical_hash
    rerun = {'computation_files': {'core/share_exchange_audit.py': 'v63', 'lanes/fire.py': 'same'}, 'targets': 't'}
    spec, mandate, old, expected = _rerun_files(tmp_path, account_identity=rerun)
    with pytest.raises(EvidenceError, match='another account'):  # without its earlier re-admission
        readmission._rerun(None, spec, mandate, old, [], tmp_path, tmp_path)

    def put(name, value):
        (tmp_path/name).write_text(json.dumps(value), encoding='utf-8')
        return readmission._ref(tmp_path/name)
    earlier = {'spec_ref': put('earlier-spec.json', {'method': 'rerun', 'lane': LANE, 'preparation_ref': spec['preparation_ref']}),
               'result_ref': put('earlier-result.json', {'status': 'readmitted', 'lane': LANE,
                                                        'representative_ref': spec['representative_ref']})}
    stale = {**earlier, 'result_ref': put('stale-result.json', {'status': 'readmitted', 'lane': LANE,
                                                               'representative_ref': spec['preparation_ref']})}
    with pytest.raises(EvidenceError, match='does not lead to this representative'):
        readmission._rerun(None, {**spec, 'lane': LANE, 'previous_readmission': stale}, mandate, old, [], tmp_path, tmp_path)
    replayed = {**rerun, 'computation_files': {**rerun['computation_files'], 'markets/cash_account.py': 'new'}}

    class Adapter:
        keys = ['k']
    monkeypatch.setattr(execution, 'prepare', lambda *a, **k: {'adapter': Adapter(), 'targets': 'T', 'details': {}, 'sessions': []})
    monkeypatch.setattr(runner, 'account_identity', lambda *a, **k: replayed)
    monkeypatch.setattr(representative, 'validate_delivery', lambda prepare, **kwargs: (prepare(), {'path': 'r'})[1])
    monkeypatch.setattr(session, 'validate_representative', lambda ref, workspace: {
        'account_refs': [{'cache_origin': 'computed', 'account_id': canonical_hash(replayed)}]})
    steps = readmission._rerun(type('L', (), {'store': None})(), {**spec, 'lane': LANE, 'previous_readmission': earlier},
                               mandate, old, ['markets/cash_account.py'], tmp_path, tmp_path)
    assert steps['changed_computation_files'] == ['markets/cash_account.py']


@pytest.mark.parametrize('option,match', [('carry_from_previous', None), (None, 'beyond changed code')])
def test_rerun_may_carry_the_campaign_formed_implementation_check(tmp_path, monkeypatch, option, match):
    from quant_research import runner
    from quant_research.continuity import execution, representative, session
    from quant_research.core.experiment import canonical_hash
    held = {'computation_files': {'core/share_exchange_audit.py': 'old', 'lanes/fire.py': 'same'}, 'targets': 't',
            'implementation_check': {'formed_by': 'campaign plan'}}
    spec, mandate, old, expected = _rerun_files(tmp_path)
    expected_path = json.loads((tmp_path/'prep.json').read_text(encoding='utf-8'))['identity_ref']['path']
    open(expected_path, 'w', encoding='utf-8').write(json.dumps(held))
    (tmp_path/'representative.json').write_text(json.dumps({'account_refs': [
        {'account_id': canonical_hash(held), 'identity': held, 'root': str(tmp_path)}]}), encoding='utf-8')
    prep = json.loads((tmp_path/'prep.json').read_text(encoding='utf-8'))
    prep['identity_ref'] = readmission._ref(expected_path); prep['account_id'] = canonical_hash(held)
    (tmp_path/'prep.json').write_text(json.dumps(prep), encoding='utf-8')
    spec = {**spec, 'preparation_ref': readmission._ref(tmp_path/'prep.json'),
            'representative_ref': readmission._ref(tmp_path/'representative.json'),
            **({'implementation_check': option} if option else {})}

    class Adapter:
        keys = ['k']
    monkeypatch.setattr(execution, 'prepare', lambda *a, **k: {'adapter': Adapter(), 'targets': 'T', 'details': {}, 'sessions': []})
    formed = lambda adapter, targets, details, **k: {
        'computation_files': {'core/share_exchange_audit.py': 'new', 'lanes/fire.py': 'same'}, 'targets': 't',
        **({'implementation_check': details['_implementation_check']} if '_implementation_check' in details else {})}
    monkeypatch.setattr(runner, 'account_identity', formed)
    monkeypatch.setattr(representative, 'validate_delivery', lambda prepare, **kwargs: (prepare(), {'path': 'r'})[1])
    replayed = formed(None, None, {'_implementation_check': held['implementation_check']})
    monkeypatch.setattr(session, 'validate_representative', lambda ref, workspace: {
        'account_refs': [{'cache_origin': 'computed', 'account_id': canonical_hash(replayed)}]})
    run = lambda: readmission._rerun(type('L', (), {'store': None})(), spec, mandate, old, ['core/share_exchange_audit.py'],
                                     tmp_path, tmp_path)
    if match:
        with pytest.raises(EvidenceError, match=match):
            run()
    else:
        assert run()['changed_computation_files'] == ['core/share_exchange_audit.py']


def test_bootstrap_cold_import_recovers_pinned_input_and_rolls_modules_back(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace
    from quant_research.continuity import execution

    period, previous = 'readmission_z_period', 'readmission_a_previous'
    for name in (period, previous):
        monkeypatch.delitem(sys.modules, name, raising=False)

    def put(name, value):
        path = tmp_path/name
        path.write_text(json.dumps(value), encoding='utf-8')
        return readmission._ref(path)

    period_file = tmp_path/'period.py'
    period_file.write_text("from pathlib import Path\ndef read_pinned(ref):\n    return Path(ref['path']).read_text(encoding='utf-8')\n",
                           encoding='utf-8')
    previous_file = tmp_path/'previous.py'
    previous_file.write_text('from '+period+' import read_pinned\ndef prepare(request):\n'
                             "    return {'value': read_pinned(request['config']['input_ref'])}\n", encoding='utf-8')
    entry = tmp_path/'provider.py'
    entry.write_text('from '+previous+' import prepare\n', encoding='utf-8')
    source = tmp_path/'cas-input.txt'
    source.write_text('pinned source bytes', encoding='utf-8')
    target = tmp_path/'removed'/'input.txt'
    input_ref = {**readmission._ref(source), 'path': str(target)}
    mapped = {previous: readmission._ref(previous_file), period: readmission._ref(period_file)}
    provider = {'entrypoint': readmission._ref(entry), 'function': 'prepare', 'config': {'input_ref': input_ref},
                'dependency_mode': 'frozen', 'dependency_modules': mapped, 'dependencies': list(mapped.values())}
    request = {'require_dependency_modules': True}
    with pytest.raises(ModuleNotFoundError, match=period):
        execution.provider_call(provider, request, tmp_path)
    assert previous not in sys.modules and period not in sys.modules

    state = _state()
    ledger = Ledger(tmp_path, state)
    restored = []

    def resolve(digest):
        assert previous not in sys.modules and period not in sys.modules
        assert digest == input_ref['sha256']
        restored.append(digest)
        return source
    ledger.store = SimpleNamespace(resolve=resolve)
    values = []

    def actual_cold_prepare(provider, request, workspace, **kwargs):
        assert period in sys.modules and previous not in sys.modules
        result = execution.provider_call(provider, request, workspace)
        values.append(result['value'])
        return result
    monkeypatch.setattr(execution, 'prepare', actual_cold_prepare)
    prep = put('preparation.json', {'provider_ref': put('declared-provider.json', provider)})
    spec = put('readmission.json', {'schema': readmission.SPEC, 'lane': LANE, 'role': 'deployed',
        'preparation_ref': prep, 'request_ref': put('request.json', request), 'bootstrap_modules': [period]})
    result = readmission.restore_pinned(ledger, spec_ref=spec, output=tmp_path/'restore')
    assert result['files'] == 1 and result['status'] == 'restored'
    assert restored == [input_ref['sha256']] and values == ['pinned source bytes']
    assert target.read_bytes() == source.read_bytes()
    assert previous not in sys.modules and period not in sys.modules
    assert json.loads((tmp_path/'declared-provider.json').read_bytes()) == provider


@pytest.mark.parametrize('mode,names', [('frozen', ['undeclared_module']), ('verify', ['declared_module'])])
def test_bootstrap_refuses_modules_outside_original_frozen_mapping(tmp_path, mode, names):
    module = tmp_path/'dependency.py'
    module.write_text("raise AssertionError('invalid bootstrap must not execute')\n", encoding='utf-8')
    ref = readmission._ref(module)
    provider = {'entrypoint': ref, 'function': 'prepare', 'config': {}, 'dependencies': [ref],
                'dependency_mode': mode, 'dependency_modules': {'declared_module': ref}}
    with pytest.raises(EvidenceError, match='original frozen provider'):
        with readmission._provider_bootstrap({'bootstrap_modules': names}, provider, tmp_path):
            pytest.fail('invalid bootstrap entered its context')
