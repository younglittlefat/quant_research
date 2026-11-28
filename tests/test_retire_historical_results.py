from copy import deepcopy
import json
from pathlib import Path

import pytest

from ops.backtest_service import retire_results as retire
from quant_research.continuity.session import ACCOUNT_STORAGE, stored_session_body
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service import historical_replacement
from quant_research_backtest_service.historical_replay import _document
from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope
from quant_research_backtest_service.protocol import PLAN_SCHEMA, canonical_bytes, plan_filename


class Production:
    prefix = 'qr_'

    def __init__(self, root):
        self.archive_root = root
        root.mkdir()

    def object_path(self, digest):
        return self.archive_root / 'quant_research/objects/sha256' / digest[:2] / digest[2:4] / digest

    def put_bytes(self, path, body):
        raw = canonical_bytes(body)
        ref = {'path': str(path), **retire.identity(raw)}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        cas = self.object_path(ref['sha256'])
        cas.parent.mkdir(parents=True, exist_ok=True)
        cas.write_bytes(raw)
        return ref

    def resolve_many(self, digests, *, expected_sizes):
        return {key: self.resolve(key, expected_sizes[key]) for key in digests}

    def resolve(self, digest, size=None):
        path = self.object_path(digest)
        retire.verified_bytes(path, {'sha256': digest, 'bytes': size if size is not None else path.stat().st_size})
        return path

    def get(self, kind, key, revision=None):
        assert kind == 'research_session' and key == 'lane/task'
        body = self.before if revision else self.current
        assert revision in (None, canonical_hash(self.before))
        return body, canonical_hash(body)


def register(release, plan):
    path = release / 'plans' / plan_filename(plan['trial_id'], plan['definition_sha256'])
    path.write_bytes(canonical_bytes(plan))
    return path


@pytest.fixture(params=('research', 'factored_supplement'))
def fixture(tmp_path, monkeypatch, request):
    store = Production(tmp_path / 'production')
    release = tmp_path / 'releases/release'
    (release / 'plans').mkdir(parents=True)
    (release / 'installation.json').write_bytes(canonical_bytes({'environment': 'engineering', 'build_sha256': '2' * 64}))
    trial, run = 'campaign:' + '1' * 64 + ':one', '3' * 32
    source = store.archive_root / 'quant_research/research/task/annual/lane/items/one/result.json'
    result_ref = store.put_bytes(source, {'status': 'completed', 'delivery_comparison_id': trial})
    account_identity = {'initial_cash': 100}
    accounts = {'candidate': {'account_id': canonical_hash(account_identity), 'identity': account_identity}}
    workload_ref = store.put_bytes(tmp_path / 'workload.json', {'plan_id': '1' * 64, 'item_id': 'one',
                                  'native_accounts': accounts, 'base_accounts': {}})
    spec = {'comparison_id': trial, 'kind': 'campaign', 'campaign_id': '1' * 64, 'item_id': 'one',
            'result_path': str(source), 'workload_ref': workload_ref, 'accounts': accounts}
    review_ref = store.put_bytes(tmp_path / 'review.json', {'complete': True, 'comparison_id': trial,
                                  'comparison_sha256': canonical_hash(spec)})
    plan = {'schema': PLAN_SCHEMA, 'trial_id': trial, 'definition_sha256': '4' * 64, 'plan_revision': '5' * 64,
            'task_id': 'task', 'lane': 'lane', 'build_sha256': '2' * 64, 'principals': ['research'],
            'runner': 'historical', 'disclosure': 'owner',
            'execution': {'workspace': str(tmp_path), 'cohort': 'annual', 'result_ref': result_ref,
                          'plan_ref': {'path': 'plan.json', 'sha256': '5' * 64}, 'economic_review_ref': review_ref},
            'accounts': [{'role': 'candidate', 'scenario': 'normal', 'cohort': 'annual'}]}
    original_plan_path = register(release, plan)
    selection = {'counts': {'verified': 1}, 'periods': [
        {'census_state': 'verified', 'comparison_id': trial, 'candidate_id': plan['definition_sha256'],
         'lane': 'lane', 'cohort': 'annual', 'item_id': 'one', 'run_id': run}]}
    snapshot = retire.source_snapshot(release, selection, store)
    legacy_ref = {key: val for key, val in result_ref.items() if key != 'bytes'}
    original = {'lane': 'lane', 'run_id': 'task', 'scope': 'research', 'status': 'completed', 'comparisons': [spec],
                'deliveries': [{'status': 'completed', 'comparison_id': trial, 'item_id': 'one', 'result_ref': legacy_ref}]}
    if request.param == 'factored_supplement':
        original.update(scope='historical_supplement', account_inventory_storage=ACCOUNT_STORAGE)
    store.before = stored_session_body(original, tmp_path)
    assert (canonical_hash(store.before['comparisons'][0]) != canonical_hash(spec)) == (request.param == 'factored_supplement')
    target = store.archive_root / 'quant_research/research/service-results/task' / canonical_hash(trial) / run / 'result.json'
    successor_ref = store.put_bytes(target, {'service_supersession': {'original_comparison_sha256': canonical_hash(spec)}})
    active = {'result_ref': successor_ref, 'original_result_ref': result_ref, 'service_run_id': run,
              'source_revision': canonical_hash(store.before), 'replaced_delivery_refs': [{'item_id': 'one', 'result_ref': legacy_ref}]}
    store.current = deepcopy(store.before)
    store.current['deliveries'][0]['result_ref'] = successor_ref
    store.current[retire.FIELD] = {trial: active}
    called = []

    def verify_successor(result, **bindings):
        called.append(result)
        assert bindings['comparison_id'] == trial and bindings['original_plan_ref'] == plan['execution']['plan_ref']
        return {'manifest': {'run_id': run}, 'original_result_ref': result_ref}

    monkeypatch.setattr(historical_replacement, 'read_replacement', verify_successor)
    next_release = release.parent / 'next'
    (next_release / 'plans').mkdir(parents=True)
    (next_release / 'installation.json').write_bytes((release / 'installation.json').read_bytes())
    bound = {**plan, 'execution': retire.Bindings(snapshot, store).augment(plan)}
    register(next_release, bound)
    cleanup = tmp_path / 'cleanup'
    cleanup.mkdir()
    return store, snapshot, plan, original_plan_path, next_release, source, cleanup, trial, called


def test_exact_cross_plan_binding_and_credential_free_read_after_removal(fixture, monkeypatch):
    store, snapshot, plan, old_path, release, source, _, _, _ = fixture
    bound = retire.plans_at(release)[plan['trial_id']]
    assert old_path.read_bytes() == canonical_bytes(plan)
    assert {key: val for key, val in bound['execution'].items() if key != 'restored_source_refs'} == plan['execution']
    bindings = retire.Bindings(snapshot, store)
    other = {**plan, 'trial_id': 'other', 'execution': {**plan['execution'],
             'result_ref': {'path': 'another/result.json', 'sha256': '6' * 64},
             'nested_prior': [{'source': plan['execution']['result_ref']}]}}
    register(release, other)
    with pytest.raises(ValueError, match='Active plan lacks exact result fallback: other'):
        retire.check_active_plans(retire.plans_at(release), bindings)
    register(release, {**other, 'execution': bindings.augment(other)})
    retire.check_active_plans(retire.plans_at(release), bindings)
    monkeypatch.delenv('QR_STORAGE_BACKEND', raising=False)
    monkeypatch.delenv('MYSQL_PASSWORD', raising=False)
    source.unlink()
    execution = bound['execution']
    with historical_catalog_scope(execution):
        assert _document(execution['result_ref'], execution['workspace'])['status'] == 'completed'
    pinned = execution['result_ref']['sha256']
    archived = store.object_path(pinned)
    archived.write_bytes(archived.read_bytes().replace(b'completed', b'corrupted'))
    with historical_catalog_scope(execution), pytest.raises(Exception, match='restored original evidence bytes differ'):
        _document(execution['result_ref'], execution['workspace'])


def test_retirement_requires_current_proof_and_restarts_after_unlink(fixture, monkeypatch):
    store, snapshot, _, _, release, source, cleanup, trial, called = fixture
    sibling = source.with_name('economic-review.json')
    sibling.write_bytes(b'keep')
    manifest = retire.preflight(release, snapshot, store)
    digest = canonical_hash(manifest)
    assert source.is_file() and list(cleanup.iterdir()) == [] and len(called) == 1
    original = source.read_bytes()
    save = retire.save_once

    def crash(path, raw):
        if path.name == 'retirement.json':
            raise OSError('mock power loss after source unlink')
        return save(path, raw)

    monkeypatch.setattr(retire, 'save_once', crash)
    with pytest.raises(OSError, match='power loss'):
        retire.apply(release, manifest, digest, store, cleanup)
    assert not source.exists() and sibling.read_bytes() == b'keep'
    monkeypatch.setattr(retire, 'save_once', save)
    receipt, = retire.apply(release, manifest, digest, store, cleanup)
    backup = Path(receipt['backup']['path'])
    assert backup.is_relative_to(cleanup) and backup.read_bytes() == original
    assert json.loads(backup.with_name('retirement.json').read_bytes()) == receipt
    assert json.loads((backup.parent.parent / 'retirement-plan.json').read_bytes()) == manifest
    assert retire.apply(release, manifest, digest, store, cleanup) == [receipt]
    assert store.resolve(receipt['original_ref']['sha256']).read_bytes() == original
    store.current[retire.FIELD][trial]['service_run_id'] = '9' * 32
    with pytest.raises(ValueError, match='No matching current official supersession'):
        retire.apply(release, manifest, digest, store, cleanup)


def test_retirement_rejects_changed_original_conflicting_backup_and_unapproved_heads(fixture):
    store, snapshot, _, _, release, source, cleanup, trial, _ = fixture
    body = store.current
    store.current = store.before
    with pytest.raises(ValueError, match='No matching current official supersession'):
        retire.preflight(release, snapshot, store)
    store.current = body
    manifest = retire.preflight(release, snapshot, store)
    digest = canonical_hash(manifest)
    original = source.read_bytes()
    source.write_bytes(original.replace(b'completed', b'corrupted'))
    with pytest.raises(ValueError, match='File differs from pinned bytes'):
        retire.apply(release, manifest, digest, store, cleanup)
    source.write_bytes(original)
    conflict = cleanup / 'backtest-service-retired' / digest / canonical_hash(trial) / 'result.json'
    conflict.parent.mkdir(parents=True)
    conflict.write_bytes(b'untouched conflict')
    with pytest.raises(ValueError, match='Backup or journal conflicts'):
        retire.apply(release, manifest, digest, store, cleanup)
    assert source.read_bytes() == original and conflict.read_bytes() == b'untouched conflict'
