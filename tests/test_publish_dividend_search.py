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
