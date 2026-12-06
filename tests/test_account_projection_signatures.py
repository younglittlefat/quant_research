"""Readback signatures retain filesystem boundaries while sharing account projections."""

import os
from pathlib import Path
from stat import FILE_ATTRIBUTE_REPARSE_POINT
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity import delivery, session
from quant_research.core.experiment import EvidenceError, canonical_hash


def frozen_account(tmp_path):
    identity = {'initial_cash': 100000., 'delay': 1}
    aid = canonical_hash(identity)
    dates = ['2024-01-02', '2024-01-03']
    table = pd.DataFrame({'trade_date': dates, 'daily_return': [0., .002], 'nav': [1., 1.002]})
    RunStore(tmp_path).save_account(aid, {'daily_equity': table}, identity, {'status': 'passed'})
    spec = {'candidate_role': 'candidate', 'initial_cash': 100000.,
            'window': {'start': dates[0], 'end': dates[-1]},
            'pairs': {}, 'accounts': {'candidate:normal': {'account_id': aid, 'identity': identity}},
            'sessions': dates, 'required_tables': ['daily_equity'], 'account_root': str(tmp_path)}
    return spec, tmp_path / 'accounts' / aid / 'manifest.json'


@pytest.mark.parametrize('state', ['completed', 'partial', 'conflicting_reviews'])
def test_comparison_only_resolves_review_members_for_recovery_or_conflicts(tmp_path, monkeypatch, state):
    spec, manifest = frozen_account(tmp_path)
    result_path = tmp_path/'result.json'
    spec.update(kind='campaign', campaign_id='plan', comparison_id='comparison', item_id='item',
                candidate_role='candidate:normal', candidate_accounts=['candidate:normal'],
                result_path=str(result_path), plan_ref={}, workload_ref={})
    role = 'candidate:normal'
    account = {**spec['accounts'][role], 'manifest_sha256': file_hash(manifest)}
    write_json(result_path, dict(plan_id='plan', item_id='item', delivery_comparison_id='comparison',
                                status='completed', accounts={role: account}, base_accounts={}))
    table = manifest.with_name('daily_equity.parquet')
    account_refs = [session.reference(manifest), session.reference(table)]
    review_path = tmp_path/'review.json'
    review = {'comparison_sha256': canonical_hash(spec), 'report_ref': {}, 'evidence_refs': [],
              'account_refs': account_refs}
    write_json(review_path, review)
    row = {'comparison_id': 'comparison', 'status': 'blocked' if state == 'partial' else 'completed',
           'economic_review_ref': session.reference(review_path), 'result_ref': session.reference(result_path)}
    rows = [row]
    if state == 'conflicting_reviews':
        second = tmp_path/'earlier-review.json'
        write_json(second, {**review, 'account_refs': [{**account_refs[0], 'sha256': 'f' * 64}, account_refs[1]]})
        rows.append({**row, 'status': 'blocked', 'economic_review_ref': session.reference(second)})
    original = Path.resolve
    resolutions = []

    def resolve(path, *args, **kwargs):
        if path == table:
            resolutions.append(path)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'resolve', resolve)
    observed_refs = []

    def inspect_accounts(spec, *, frozen_refs, **kwargs):
        observed_refs.append(frozen_refs)
        return {'complete': True}

    monkeypatch.setattr(delivery, 'inspect_accounts', inspect_accounts)
    body = {'lane': 'trend_following', 'run_id': 'fixture', 'deliveries': rows}
    if state == 'conflicting_reviews':
        with pytest.raises(EvidenceError, match='partial account changed across frozen reviews'):
            delivery.inspect_comparison(spec, body, {'versions': []}, tmp_path)
        assert len(resolutions) == 2
        return
    observed, eligible, evidence = delivery.inspect_comparison(spec, body, {'versions': []}, tmp_path)
    assert observed == {'complete': True} and eligible is (state == 'completed')
    assert all(ref in evidence for ref in account_refs)
    assert observed_refs[0][role]['manifest_sha256'] == account['manifest_sha256']
    assert len(resolutions) == (0 if state == 'completed' else 1)


def test_central_trend_progress_reuses_read_scope_only_within_one_progress(tmp_path, monkeypatch):
    from quant_research.adapters import central
    scopes = []
    proof_reads = []

    def observe(body, state, workspace, *, store):
        # The existing service proof consumer uses this operation memo for the
        # cohort's approved plan and immutable original receipt.
        memo = session._operation_workloads.get()
        assert memo is not None and 'cohort' not in memo
        scopes.append(memo)
        for _ in range(6):
            if 'cohort' not in memo:
                proof_reads.append('cohort')
                memo['cohort'] = True
        return {'N': 6, 'M': 6, 'R': 6}

    monkeypatch.setattr(central, '_evidence_read_store', lambda: None)
    monkeypatch.setattr(delivery, '_progress', observe)
    body = {'lane': 'trend_following', 'scope': 'research', 'comparisons': []}
    assert delivery.progress(body, {}, tmp_path, store=object()) == {'N': 6, 'M': 6, 'R': 6}
    assert delivery.progress(body, {}, tmp_path, store=object()) == {'N': 6, 'M': 6, 'R': 6}
    assert len(scopes) == 2 and scopes[0] is not scopes[1] and scopes == [{}, {}]
    assert proof_reads == ['cohort', 'cohort']


def test_no_projection_key_keeps_full_validation_without_unused_signature(tmp_path, monkeypatch):
    spec, manifest = frozen_account(tmp_path)
    def unexpected(_path):
        raise AssertionError('No later consumer can reuse this account')
    monkeypatch.setattr(delivery, '_account_signature', unexpected)
    monkeypatch.setattr(delivery, '_projection_key', lambda *args: None)
    with delivery.account_projections([spec], single_root=True):
        assert delivery.inspect_accounts(spec)['complete']
    table = manifest.with_name('daily_equity.parquet')
    table.write_bytes(table.read_bytes()+b'changed')
    with delivery.account_projections([spec], single_root=True):
        observed = delivery.inspect_accounts(spec)
        assert not observed['complete'] and 'corrupt' in observed['errors'][0]['reason']


def test_same_operation_rejects_changed_book_before_memo_hit(tmp_path):
    spec, manifest = frozen_account(tmp_path)
    with delivery.account_projections([spec, spec], single_root=True):
        assert delivery.inspect_accounts(spec)['complete']
        table = manifest.with_name('daily_equity.parquet')
        table.write_bytes(table.read_bytes()+b'changed')
        result = delivery.inspect_accounts(spec)
        assert not result['complete'] and 'account changed' in result['errors'][0]['reason']


def test_signature_fast_leaf_and_escaped_path(tmp_path):
    _, manifest = frozen_account(tmp_path)
    signature = delivery._account_signature(manifest)
    assert signature is not None
    table = manifest.with_name('daily_equity.parquet').resolve()
    meta = table.stat()
    assert signature[1] == (str(table), meta.st_size, meta.st_mtime_ns, meta.st_ctime_ns,
                            meta.st_dev, meta.st_ino)
    data = read_json(manifest)
    data['tables']['daily_equity']['file'] = '../outside.parquet'
    manifest.parent.parent.joinpath('outside.parquet').write_bytes(table.read_bytes())
    write_json(manifest, data)
    assert delivery._account_signature(manifest) is None


def test_regular_looking_reparse_entry_still_resolves_and_checks_boundary(tmp_path, monkeypatch):
    _, manifest = frozen_account(tmp_path)
    table = manifest.with_name('daily_equity.parquet')
    original_lstat, original_resolve = Path.lstat, Path.resolve
    target = tmp_path / 'outside.parquet'
    target.write_bytes(table.read_bytes())
    def reparse_lstat(path, *args, **kwargs):
        actual = original_lstat(path, *args, **kwargs)
        if path == table:
            return SimpleNamespace(st_mode=actual.st_mode, st_file_attributes=FILE_ATTRIBUTE_REPARSE_POINT)
        return actual
    def redirected_resolve(path, *args, **kwargs):
        return target if path == table else original_resolve(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'lstat', reparse_lstat)
    monkeypatch.setattr(Path, 'resolve', redirected_resolve)
    assert delivery._account_signature(manifest) is None


def test_final_uncached_load_rejects_replacement_during_full_read(tmp_path, monkeypatch):
    spec, manifest = frozen_account(tmp_path)
    table = manifest.with_name('daily_equity.parquet')
    original = RunStore.load_account
    def replaced_during_load(store, *args, **kwargs):
        value = original(store, *args, **kwargs)
        new = table.with_suffix('.new')
        new.write_bytes(table.read_bytes() + b'changed')
        new.replace(table)
        return value
    monkeypatch.setattr(RunStore, 'load_account', replaced_during_load)
    with delivery.account_projections([spec], single_root=True):
        observed = delivery.inspect_accounts(spec)
    assert not observed['complete'] and 'changed while rechecking' in observed['errors'][0]['reason']


def test_parent_redirect_changes_manifest_signature(tmp_path, monkeypatch):
    _, path = frozen_account(tmp_path / 'original')
    _, redirected = frozen_account(tmp_path / 'redirected')
    before = delivery._account_signature(path)
    original_resolve = Path.resolve
    def moved(path_, *args, **kwargs):
        return redirected if path_ == path else original_resolve(path_, *args, **kwargs)
    monkeypatch.setattr(Path, 'resolve', moved)
    after = delivery._account_signature(path)
    assert after is not None and after[0] != before[0] and after[1:] == before[1:]


@pytest.mark.parametrize('name', [
    'D:daily_equity.parquet', 'daily_equity.parquet:stream',
    pytest.param('CON.parquet', marks=pytest.mark.skipif(os.name != 'nt', reason='Windows reserved name')),
])
def test_nonordinary_windows_names_use_original_resolve(tmp_path, monkeypatch, name):
    _, path = frozen_account(tmp_path)
    table = path.with_name('daily_equity.parquet')
    contender = path.parent / name
    content = read_json(path)
    content['tables']['daily_equity']['file'] = name
    write_json(path, content)
    checked = []
    original_resolve = Path.resolve
    def observe(member, *args, **kwargs):
        if member == contender:
            checked.append(str(member))
            return table
        return original_resolve(member, *args, **kwargs)
    monkeypatch.setattr(Path, 'resolve', observe)
    assert delivery._account_signature(path) is not None
    assert checked == [str(contender)]
