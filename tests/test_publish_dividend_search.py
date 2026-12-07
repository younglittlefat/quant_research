from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from ops.backtest_service import publish_dividend_search as admin
from quant_research_signal_runtime.dividend_search_review import ACTIVE_REFERENCE_SHA


@pytest.mark.parametrize(('active_role', 'explicit', 'dual'), [
    (None, False, False), ('control_DSF01', False, False), ('control_DSX01', True, False),
    ('control_DSX01', True, True),
])
def test_freeze_retry_uses_original_session_revision_and_refuses_late_registration(tmp_path, monkeypatch, active_role, explicit, dual):
    folder = tmp_path / 'round'
    folder.mkdir()
    source = tmp_path / 'delivery.json'
    source.write_bytes(admin.encode({'engineering_storage': {'prefix': 'engine_', 'archive_root': str(tmp_path)}}))
    session = {'dividend_service_result': admin.ref(source, source.read_bytes())}
    document = b'frozen study\n'
    if active_role:
        document += f'- 主动基准复现角色：`{active_role}`\n'.encode()
    certificate_key = 'a_share_dividend_income/historical-research-reference/example'
    certificate_sha = 'b' * 64
    if explicit:
        document += f'- 主动基准证书：`{certificate_key}` `{certificate_sha}`\n'.encode()
    if dual:
        document += '- 研究判据：DSV03 双路径 v1\n'.encode()
    blobs = {'round/definition.json': admin.encode(dict(study_id='case-a', schema=admin.SCHEMA,
             freeze_sha256=admin.sha256(document).hexdigest(), controls=[active_role] if active_role else [])),
             'round/freeze.md': document, 'criteria.md': b'rule\n'}
    args = SimpleNamespace(commit='a'*40, workspace=tmp_path, folder=folder, round_path='round',
                           session=admin.LANE+'/research', criteria_from=None, criteria_path='criteria.md', apply=True)
    store = Mock()
    store.resolve.return_value = source
    records = {}

    def seed(kind, record_key, body):
        assert records.setdefault(record_key, body) == body

    def get(kind, record_key):
        if record_key not in records:
            raise admin.EvidenceError('central_storage', f'central record not registered: {kind}/{record_key}')
        return records[record_key], admin.canonical_hash(records[record_key])

    store.seed.side_effect = seed
    store.get.side_effect = get
    store.stage_object.side_effect = lambda p, digest: {'sha256': digest, 'byte_size': p.stat().st_size}
    engineering = Mock()
    verified = Mock(return_value=({}, {'role': 'DSV03'}))
    monkeypatch.setattr(admin, 'CentralStore', lambda **kwargs: engineering)
    monkeypatch.setattr(admin, 'active_reference_books', verified)
    monkeypatch.setattr(admin.subprocess, 'check_output', lambda args: b'commit\n')
    monkeypatch.setattr(admin, 'git_bytes', lambda args, path: blobs[path])
    publications = Mock(return_value=[{'run_id': 'X'}, {'run_id': 'Y'}])
    monkeypatch.setattr(admin, 'installed_publications', publications)
    result = admin.freeze(args, store, session, 'revision-at-freeze')
    assert (folder/'criteria-at-freeze.md').read_bytes() == blobs['criteria.md']
    reference = records[admin.key(args.session, 'case-a', 'freeze')].get('active_reference')
    expected = {'batch_role': active_role, 'reference_sha256': ACTIVE_REFERENCE_SHA} if active_role else None
    if explicit:
        expected.update(reference_key=certificate_key, reference_sha256=certificate_sha)
        verified.assert_called_once_with(engineering, expected, central=store)
    else:
        verified.assert_not_called()
    assert reference == expected
    assert records[admin.key(args.session, 'case-a', 'freeze')].get('research_criteria') == (
        'DSV03 双路径 v1' if dual else None)
    (folder/'submission.json').touch()
    assert admin.freeze(args, store, session, 'later-revision') == result
    frozen = records[admin.key(args.session, 'case-a', 'freeze')]
    assert frozen['prior_results_visible'] == publications.return_value
    publications.assert_called_once_with(admin.LANE, frozen['freeze_ts'])
    blobs['criteria.md'] = b'different criteria\n'
    with pytest.raises(ValueError, match='conflicting_dividend_freeze'):
        admin.freeze(args, store, session, 'later-revision')
    records.clear()
    with pytest.raises(ValueError, match='late_dividend_freeze'):
        admin.freeze(args, store, session, 'later-revision')


def test_candidate_registration_separates_service_trial_and_marks_partial_evidence(tmp_path):
    accounts = {'normal': {'continuous': {'status': 'verified'}}, 'capital_500k': {'2020': {'status': 'unavailable'}}}
    full = dict(study_id='a', trial_id='a:batch', run_id='run', artifact_ref={}, release_sha256='a'*64,
                candidates={'strategy': {'mechanism_control': 'control_strategy'}}, accounts={'strategy': accounts})
    analyses = {'strategy': {'classification': 'variant', **{k: k for k in admin.ANALYSIS_FIELDS}}}
    refs = {k: {} for k in ('review.json', 'envelope.json', 'definition.json')}
    files, entries = admin.candidate_deliveries(full, analyses, tmp_path, refs, 'freeze',
                                               SimpleNamespace(archive_root='archive', prefix='engineering'))
    receipt = entries[0]
    detail = admin.parse_json(files[Path(receipt['result_ref']['path'])])
    assert receipt['status'] == 'blocked' and len(entries) == 1
    assert detail['service_trial_id'] == 'a:batch' and 'trial_id' not in detail and 'trial_id' not in receipt
    assert detail['verified_candidate_accounts'] == detail['unavailable_candidate_accounts'] == 1
    assert admin.sha256(files[Path(detail['human_economic_review']['path'])]).hexdigest() == detail['human_economic_review']['sha256']
    del analyses['strategy']['pnl_drivers']
    with pytest.raises(ValueError, match='candidate_analysis_missing'):
        admin.candidate_deliveries(full, analyses, tmp_path, refs, 'freeze', None)


def test_dsv03_candidate_delivery_exposes_new_gate_separately_from_legacy_result(tmp_path):
    gate = {'historical_gate_passed': False, 'mechanism_control': 'control_DSX01',
            'research_gate': {'passed': True, 'annual_return_gap': 0.02,
                              'drawdown_improvement': -0.005,
                              'routes': {'drawdown_first': False, 'return_first': True}}}
    full = dict(study_id='a', trial_id='a:batch', run_id='run', artifact_ref={}, release_sha256='a'*64,
                research_criteria='DSV03 双路径 v1', candidates={'DSX01': gate},
                accounts={'DSX01': {'normal': {'continuous': {'status': 'verified'}}}})
    analyses = {'DSX01': {'classification': 'variant', **{k: k for k in admin.ANALYSIS_FIELDS}}}
    refs = {k: {} for k in ('review.json', 'envelope.json', 'definition.json')}
    files, entries = admin.candidate_deliveries(full, analyses, tmp_path, refs, 'freeze',
                                               SimpleNamespace(archive_root='archive', prefix='engineering'))
    detail = admin.parse_json(files[Path(entries[0]['result_ref']['path'])])
    assert detail['research_criteria'] == full['research_criteria']
    assert detail['research_gate'] == gate['research_gate']
    assert detail['result']['historical_gate_passed'] is False
    assert detail['environment'] == 'engineering' and detail['research_scope'] == 'observed_history'


def test_retained_review_rechecks_evidence_and_rejects_edits(tmp_path, monkeypatch):
    args = SimpleNamespace(folder=tmp_path, session='session', release_sha256='release')
    frozen = {'study': 'study', 'inputs': {'definition.json': {'sha256': 'definition'}}}
    original = SimpleNamespace(store=Mock(), release={'sources': {'packet': 'packet'}})
    full = {'artifact_ref': {'sha256': 'artifact'}, 'build_sha256': 'build', 'base_books_matched': 32,
            'attribution_sources': {'source': 'packet'}, 'accounts': {'base': {'normal': {'2020': {}}}}}
    proof = {'run_id': 'run', 'trial_id': 'study:batch', 'scope': 'engineering',
             'artifact': full['artifact_ref'], 'build_sha256': 'build', 'verified_accounts': 1}
    envelope = {'manifest': {'evaluation': {}, 'artifact_ref': full['artifact_ref']}}
    evidence = {'verification.json': admin.encode(proof), 'envelope.json': admin.encode(envelope),
                'submission.json': admin.encode(dict(run_id='run', trial_id='study:batch', definition_sha256='definition'))}
    store = Mock()
    records = {}
    store.seed.side_effect = lambda kind, key, body: records.setdefault(key, body)
    store.get.side_effect = lambda kind, key: (records[key], 'revision')
    monkeypatch.setattr(admin, 'existing_freeze', lambda store, key: records.get(key))
    monkeypatch.setattr(admin, 'persist', lambda store, mapping: [p.write_bytes(data) for p, data in mapping.items()])
    blobs = {}
    def read_ref(store, ref):
        return blobs[ref['sha256']]
    monkeypatch.setattr(admin, 'read_ref', read_ref)
    runtime = Mock(return_value='build-1')
    compute = Mock(return_value=full)
    signature = Mock(return_value=(envelope['manifest'], {}, b'plain freeze', {}))
    monkeypatch.setattr(admin, 'review_identity', runtime)
    monkeypatch.setattr(admin, 'review', compute)
    monkeypatch.setattr(admin, 'markdown', lambda report: 'review')
    monkeypatch.setattr(admin, 'signed_evidence', signature)
    monkeypatch.setattr(admin, 'attribution_sources', lambda *args: (None, None, full['attribution_sources']))
    def verify(retain=False):
        return admin.checked_report(args, store, frozen, 'freeze', original, tmp_path, evidence, retain=retain)[1]
    assert verify(True) == 'recalculated'
    for file in tmp_path.iterdir():
        raw = file.read_bytes()
        blobs[admin.sha256(raw).hexdigest()] = raw
    assert verify() == 'reused'
    assert compute.call_count == signature.call_count == 1
    signature.side_effect = ValueError('bad signed evidence')
    with pytest.raises(ValueError, match='bad signed evidence'):
        verify()
    signature.side_effect = None
    (tmp_path/'review.md').write_bytes(b'changed')
    with pytest.raises(ValueError, match='independent_review_output_conflict'):
        verify()
    (tmp_path/'review.md').unlink()
    assert verify(True) == 'reused' and (tmp_path/'review.md').read_bytes() == b'review'
    runtime.return_value = 'build-2'
    assert verify() == 'recalculated'
    assert compute.call_count == 2
    evidence['verification.json'] = admin.encode({**proof, 'stress_reference': {'invented': True}})
    with pytest.raises(ValueError, match='verification_summary_differs'):
        verify()


@pytest.mark.parametrize('failure', [None, 'verification_failed'])
def test_collect_resumes_one_service_job_and_does_not_commit_failed_evidence(tmp_path, monkeypatch, failure):
    from zipfile import ZipFile
    from quant_research_backtest_service.protocol import plan_filename
    study, identity, run = 'study', 'b' * 64, 'a' * 32
    trial = study + ':batch'
    plan = dict(trial_id=trial, definition_sha256=identity, runner='dividend_search',
                execution={'freeze_ref': {'sha256': 'spec'}}, accounts=[{}], build_sha256='build')
    archive = tmp_path/'release.zip'
    with ZipFile(archive, 'w') as bundle:
        bundle.writestr('plans/'+plan_filename(trial, identity), admin.encode(plan))
        bundle.writestr('release-manifest.json', admin.encode({'environment': 'engineering', 'build_sha256': 'build'}))
    original = Mock()
    original.store.resolve.return_value = archive
    frozen = {'study': study, 'inputs': {'definition.json': {'sha256': identity}, 'freeze.md': {'sha256': 'spec'}}}
    monkeypatch.setattr(admin, 'frozen_inputs', lambda *a: (frozen, 'revision', {}))
    monkeypatch.setattr(admin, 'original_base', lambda *a: (original, tmp_path))
    job = dict(run_id=run, trial_id=trial, definition_sha256=identity)
    proof = dict(run_id=run, trial_id=trial, verified_accounts=1, build_sha256='build', scope='engineering', artifact={})
    env = {'manifest': {**job, 'artifact_ref': {}, 'build_sha256': 'build'}}
    states = iter(['replaying', failure or 'succeeded', 'succeeded'])
    calls = []
    def service(instance, action, *args, build):
        assert instance == 'reserves' and build == 'build'
        calls.append(action)
        if action == 'status':
            return admin.encode({**job, 'state': next(states)})
        if action == 'submit':
            assert args[-1] == 'dividend-study-' + identity[:16]
        return admin.encode({'submit': job, 'verify': proof, 'result': env}[action])
    monkeypatch.setattr(admin, 'service_json', service)
    monkeypatch.setattr(admin.time, 'sleep', lambda _: None)
    monkeypatch.setattr(admin, 'persist', lambda store, files: [p.write_bytes(raw) for p, raw in files.items()])
    def checked(args, store, frozen, revision, original, root, inputs, **kw):
        assert kw['retain'] and admin.parse_json(inputs['envelope.json']) == env
        for name in ('envelope.json', 'verification.json'):
            (tmp_path/name).write_bytes(inputs[name])
        return {'candidates': {'candidate': {}}}, 'recalculated'
    monkeypatch.setattr(admin, 'checked_report', checked)
    args = SimpleNamespace(folder=tmp_path, instance='reserves', apply=False, release_sha256='release')
    assert admin.collect(args, None, {}, 'revision')['planned_accounts'] == 1 and not calls
    args.apply = True
    if failure:
        with pytest.raises(ValueError, match=failure):
            admin.collect(args, None, {}, 'revision')
        assert (tmp_path/'submission.json').is_file() and not (tmp_path/'envelope.json').exists()
    assert admin.collect(args, None, {}, 'revision')['run'] == run
    before = list(calls)
    assert admin.collect(args, None, {}, 'revision')['run'] == run
    assert calls == before and calls.count('submit') == calls.count('result') == calls.count('verify') == 1
    (tmp_path/'submission.json').write_bytes(admin.encode({**job, 'trial_id': 'another:batch'}))
    with pytest.raises(ValueError, match='collection_submission_differs'):
        admin.collect(args, None, {}, 'revision')
