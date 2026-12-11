"""Record a completed research Git commit and stable completion originals on NAS."""
from pathlib import Path
from datetime import datetime, timezone
import subprocess
import shutil

from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.session import load_session, reference
from study import ROOT, RUN, OUT, REPORT, ledger


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def main():
    l = ledger()
    body, _, _ = load_session(l)
    assert body['status'] == 'completed'
    assert git('branch', '--show-current') == 'codex/fire-ten-20261002-01'
    assert git('status', '--porcelain') == '', 'Commit the complete research deliverable first'
    commit = git('rev-parse', 'HEAD')
    tracked = git('ls-files', '--', 'reports/' + RUN, 'tools/research/' + RUN).splitlines()
    refs = [reference(ROOT / p) for p in tracked]
    refs += [reference(OUT / p) for p in ('commit-final.stdout.txt', 'stable-completion.stdout.txt')]
    objects = [l.store.stage_object(Path(r['path']), r['sha256']) for r in refs]
    l.store.register_objects(objects)
    for obj in objects:
        assert file_hash(l.store.resolve(obj['sha256'])) == obj['sha256']
    proof = {'run_id': RUN, 'round': 69, 'status': 'completed', 'N': 5, 'M': 5, 'R': 5,
             'branch': git('branch', '--show-current'), 'workspace': str(ROOT),
             'research_commit': commit,
             'runtime_patch_original_commit': 'fe549882cabff8b0ca7b4b9130e4283b52735090',
             'runtime_patch_cherry_pick_commit': '0cbe11f27482229031700c49b6bd0d970c07f8bd',
             'git_status': 'clean', 'tracked_delivery_files': len(tracked),
             'final_original_refs': refs, 'sha_resolve_checks_passed': len(objects),
             'observed_at_utc': datetime.now(timezone.utc).isoformat(),
             'write_authority': 'Subagent stops after final handoff; parent controls acceptance, merge and preservation.'}
    key = 'bank_fire_cashflow/' + RUN + '/git-completion'
    rev = l.store.put('operational_review', key, proof)
    assert l.store.get('operational_review', key) == (proof, rev)
    proof['mysql_revision'] = rev
    p = OUT / 'final-git-receipt.json'
    write_json(p, proof)
    obj = l.store.stage_object(p)
    l.store.register_objects([obj])
    assert file_hash(l.store.resolve(obj['sha256'])) == obj['sha256']
    dst = OUT.with_name(RUN + '-completion-readback') / ('git-' + commit[:16])
    assert not dst.exists()
    dst.mkdir()
    shutil.copyfile(l.store.resolve(obj['sha256']), dst / 'final-git-receipt.json')
    assert file_hash(dst / 'final-git-receipt.json') == obj['sha256']
    print({'research_commit': commit, 'tracked_delivery_files': len(tracked),
           'receipt_sha256': obj['sha256'], 'git_status': 'clean',
           'nas_independent_git_receipt_readback': str(dst)}, flush=True)


if __name__ == '__main__':
    main()
