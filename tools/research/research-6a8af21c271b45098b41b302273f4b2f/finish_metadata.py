"""Preserve stable close/archive output and final clock after native closeout.

No account, target, task-clock or frozen economic report is changed here.
"""
from pathlib import Path
from datetime import datetime, timezone
import shutil

from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.session import load_session, reference
from study import ROOT, RUN, OUT, REPORT, ledger


def main():
    l = ledger()
    body, session_path, _ = load_session(l)
    assert body['status'] == 'completed'
    close = read_json(REPORT / 'receipts/closeout.json')
    archive = read_json(REPORT / 'receipts/archive.json')
    efficiency = read_json(OUT / 'efficiency-final/efficiency.json')
    assert close['task_status'] == 'completed' and archive['ready']
    assert (archive['N'], archive['M'], archive['R']) == (5, 5, 5)
    assert not efficiency['incomplete']
    row = next(r for r in efficiency['overview'] if r['run_id'] == RUN)
    assert row['task_clock_valid'] and row['task_wall_seconds'] is not None
    assert body['started_at'] == '2026-10-02T06:26:01.779161+00:00'
    state = l.status()['state']
    assert not state['lease']
    assert not [t for t in state['trials'].values() if t['status'] in ('planned', 'retryable', 'running')]

    timing = {
        'run_id': RUN, 'original_started_at': body['started_at'],
        'task_status': body['status'], 'overview': efficiency['overview'],
        'incomplete': efficiency['incomplete'], 'native_final_clock': close['final_clock'],
        'efficiency_ref': reference(OUT / 'efficiency-final/efficiency.json'),
        'interpretation': 'Actual task clock includes source preparation, review, execution, bookkeeping, patch wait and native closeout. Inclusive phases must not be added as elapsed time. CPU gaps remain unknown; uncovered seconds are explicitly reported by the native summarizer. Archive/commit after task_finished are operational completion work, not backfilled research stages.'
    }
    write_json(REPORT / 'receipts/final-timing.json', timing)
    roots = {
        'workspace': str(ROOT), 'branch': 'codex/fire-ten-20261002-01',
        'run_artifacts': str(OUT), 'run_reports': str(REPORT),
        'run_scripts': str(ROOT / 'tools/research' / RUN),
        'entry_originals': str(ROOT / 'artifacts/fire69-entry'),
        'preclose_readback': str(OUT.with_name(RUN + '-preclose-readback')),
        'final_readback': str(OUT.with_name(RUN + '-readback')),
        'stable_completion_source': str(OUT / 'final-operational'),
        'stable_completion_readback': str(OUT.with_name(RUN + '-completion-readback')),
        'cleanup_performed': False,
        'ownership': 'Parent receives lane write authority after the explicit final handoff and controls merge, worktree retirement and D-drive preservation. Shared reference/history/source paths were not moved.'
    }
    write_json(REPORT / 'receipts/final-locations.json', roots)

    # These logs have ended before this process starts. The tree archive captured
    # archive-final.stdout.txt while that command was writing; this supplement
    # deliberately freezes and restores its completed bytes instead.
    src = OUT / 'final-operational'
    assert not src.exists(), 'Do not overwrite an already frozen completion tree'
    src.mkdir()
    originals = [OUT / 'close-final.stdout.txt', OUT / 'archive-final.stdout.txt',
                 OUT / 'timing.jsonl', session_path,
                 REPORT / 'receipts/closeout.json', REPORT / 'receipts/archive.json',
                 REPORT / 'receipts/final-timing.json', REPORT / 'receipts/final-locations.json']
    originals += sorted((OUT / 'efficiency-final').glob('*'))
    original_refs = []
    for p in originals:
        assert p.is_file()
        rel = p.relative_to(ROOT)
        dst = src / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dst)
        assert file_hash(p) == file_hash(dst)
        original_refs.append(reference(p))
    bundle = l.store.freeze_tree(src)
    manifest = read_json(l.store.resolve(bundle['sha256']))
    dst = OUT.with_name(RUN + '-completion-readback') / bundle['sha256'][:16]
    assert not dst.exists()
    l.store.restore_tree(bundle['sha256'], dst)
    assert all(file_hash(dst / name) == item['sha256'] for name, item in manifest['files'].items())
    proof = {'run_id': RUN, 'round': 69, 'status': 'completed',
             'N': 5, 'M': 5, 'R': 5, 'ready': True,
             'bundle': bundle, 'readback_path': str(dst), 'readback_files': len(manifest['files']),
             'stable_original_refs': original_refs, 'final_timing': timing,
             'roles': 130, 'non_base_participation_checks': 105,
             'campaign_manifests': 110, 'unique_campaign_account_ids': 100,
             'reference_inherited': 1872, 'reference_recomputed': 0,
             'formal_replacements': 0, 'new_certified_base': 0,
             'postclose_operational_evidence': True,
             'observed_at_utc': datetime.now(timezone.utc).isoformat()}
    key = 'bank_fire_cashflow/' + RUN + '/stable-completion'
    revision = l.store.put('operational_review', key, proof)
    assert l.store.get('operational_review', key) == (proof, revision)
    proof['mysql_revision'] = revision
    write_json(REPORT / 'receipts/stable-completion-archive.json', proof)
    obj = l.store.stage_object(REPORT / 'receipts/stable-completion-archive.json')
    l.store.register_objects([obj])
    assert file_hash(l.store.resolve(obj['sha256'])) == obj['sha256']
    print({'status': 'completed', 'ready': True, 'stable_stdout_and_clock_readback': True,
           'bundle_sha256': bundle['sha256'], 'receipt_sha256': obj['sha256'],
           'wall_seconds': row['task_wall_seconds'], 'uncovered_seconds': row['uncovered_seconds']}, flush=True)


if __name__ == '__main__':
    main()
