from copy import deepcopy
import json

import pytest

from ops.backtest_service import reserve_closeout as closeout
from ops.backtest_service import reserve_fallback_release as fallback


def test_serial_adoption_resumes_after_central_ack_loss(tmp_path, monkeypatch):
    release = tmp_path / 'reserves'
    release.mkdir()
    monkeypatch.setattr(closeout, 'releases_root', lambda: tmp_path)
    slot = {'result_ref': {'sha256': 'confirmed'}}
    group = {'expected_revision': 'old', 'proposal': 'new', 'entries': {'trial': {'slot': slot}}}
    old = {'deliveries': [{'comparison_id': 'trial', 'status': 'completed', 'result_ref': {'sha256': 'old'}}]}
    new = deepcopy(old)
    new['deliveries'][0]['result_ref'] = slot['result_ref']
    new[closeout.supersede.FIELD] = {'trial': slot}
    heads = {'lane/a': (old, 'old'), 'lane/b': (old, 'old')}

    class Store:
        def get(self, kind, key):
            return heads[key]

    def apply(release, key, entries, revision, *, proposal):
        calls.append(key)
        heads[key] = (new, proposal)
        if len(calls) == 1:
            raise OSError('lost response after commit')
        return {'observed_revision': proposal}

    calls = []
    monkeypatch.setattr(closeout, 'supersede_call', apply)
    plan = {'release': str(release), 'groups': {'lane/b': group, 'lane/a': group}}
    with pytest.raises(OSError, match='lost response'):
        list(closeout.apply_adoption(Store(), plan))
    receipts = list(closeout.apply_adoption(Store(), plan))
    assert calls == ['lane/a', 'lane/b']
    assert [row['session'] for row in receipts] == calls


def test_dependency_scan_preserves_other_current_accounts_with_shared_roots(tmp_path, monkeypatch):
    account_root = tmp_path / 'original' / '_accounts'
    loose = account_root / 'accounts' / ('a' * 64) / 'manifest.json'
    files = {loose: {'kind': 'account', 'session': 'lane/a', 'trial': 'a'}}
    tasks = [{'record_key': f'lane/{key}', 'workspace': str(tmp_path)} for key in ('a', 'b')]
    source = {'account_root': str(account_root.relative_to(tmp_path))}
    owned = {'record_key': 'lane/a', 'comparison_id': 'a', **source}
    shared = {'record_key': 'lane/b', 'comparison_id': 'b', **source}
    monkeypatch.setattr(closeout, 'dependency_references', lambda store: (tasks, [owned, shared], []))
    assert closeout.dependency_conflicts(None, files, {}, require_reserves=False) == {loose: ['central:lane/b/b']}


def test_stable_readback_keeps_current_results_and_nav_pinned():
    before = {'lane/task': {'revision': 'old', 'comparisons': {'trial': {'dashboard_nav': {'sha256': 'signed'}}}}}
    after = deepcopy(before)
    after['lane/task']['revision'] = 'later'
    assert closeout.stable_readback(before, after)
    after['lane/task']['comparisons']['trial']['dashboard_nav']['sha256'] = 'different'
    assert not closeout.stable_readback(before, after)


def test_default_compatibility_clone_keeps_other_plans_and_runtime(tmp_path, monkeypatch):
    source, target = (tmp_path / name for name in ('census-10', 'census-11-reserves'))
    (source / 'plans').mkdir(parents=True)
    for name in ('host.py', 'hidden_task_runner.py', 'installation.json'):
        (source / name).write_bytes(b'installed-runtime')
    config = {'store_prefix': 'qr_bt_eng_', 'plans': [], 'plan_dir': str(source / 'plans')}
    (source / 'config.json').write_text(json.dumps(config), encoding='utf-8')
    (source / 'plans/older.json').write_bytes(b'{"record":"unchanged"}')
    (source / 'plans/patch.json').write_bytes(b'{"record":"previous-registration"}')
    monkeypatch.setattr(closeout, 'active_releases', lambda: {'active-release': source})
    plan = {'lane': 'lane', 'task_id': 'task', 'trial_id': 'trial',
            'execution': {'restored_source_refs': {'sha': {'path': 'cas'}}}}
    patch = {'patch.json': (plan, 1)}

    changes = fallback.clone(source, target, patch)
    assert changes == fallback.clone(source, target, patch)
    assert changes['unchanged_plans'] == 1
    assert changes['updated_plans'][0]['new_exact_refs'] == 1
    assert (source / 'plans/patch.json').read_bytes() == b'{"record":"previous-registration"}'
    assert (target / 'plans/older.json').read_bytes() == (source / 'plans/older.json').read_bytes()
    assert (target / 'host.py').read_bytes() == b'installed-runtime'


def test_retirement_resumes_after_unlink_without_copying_the_account(tmp_path, monkeypatch):
    cleanup = tmp_path / 'cleanup'
    cleanup.mkdir()
    source = tmp_path / 'original.parquet'
    source.write_bytes(b'preceding account table')
    cas = tmp_path / 'cas'
    cas.write_bytes(source.read_bytes())
    ref = {'path': str(cas), **closeout.retire.identity(cas.read_bytes())}
    member = {**ref, 'path': str(source), 'production_cas': ref, 'session': 'lane/task',
              'trial': 'trial', 'kind': 'account', 'present': True}
    proof = {'lane/task': {'revision': 'revision', 'comparisons': {'trial': {'artifact': 'signed'}}}}
    plan = {'groups': {'lane/task': {'entries': {'trial': {'predecessor': {'path': 'inventory', 'sha256': 'sha'}}}}},
            'readback': proof, 'files': [member], 'deferred': []}

    class Store:
        def get(self, kind, key):
            return {}, 'revision'

    monkeypatch.setattr(closeout.retire, 'CLEANUP', cleanup)
    monkeypatch.setattr(closeout.retire, 'verified_objects', lambda store, refs: {ref['sha256']: ref})
    monkeypatch.setattr(closeout, 'readback', lambda store, groups: proof)
    monkeypatch.setattr(closeout, 'adopted', lambda body, group: True)
    monkeypatch.setattr(closeout, 'active_releases', dict)
    monkeypatch.setattr(closeout, 'dependency_conflicts', lambda store, files, active: {})
    monkeypatch.setattr(closeout, 'read_pinned', lambda path, sha: {'files': [member]})
    monkeypatch.setattr(closeout, 'permitted_path', lambda store, row, member: source)
    save = closeout.retire.save_once
    fail = True

    def interrupted(path, raw):
        nonlocal fail
        if path.name == 'retired.json' and fail:
            fail = False
            raise OSError('interrupted after unlink')
        save(path, raw)

    monkeypatch.setattr(closeout.retire, 'save_once', interrupted)
    with pytest.raises(OSError, match='interrupted after unlink'):
        closeout.apply_retirement(Store(), plan, 'plan-sha')
    assert not source.exists()
    assert closeout.apply_retirement(Store(), plan, 'plan-sha')['files'][0]['cas'] == ref
    assert sorted(path.name for path in cleanup.rglob('*.json')) == ['intent.json', 'retired.json', 'retirement-plan.json']
    assert cas.read_bytes() == b'preceding account table'
