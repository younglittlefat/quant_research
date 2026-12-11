"""Preserve Round11 documents and verify final workspace housekeeping; no deletion or move."""
import argparse
from pathlib import Path
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import REGISTRY

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-efficiency-round11'
REPORT = ROOT / 'reports' / RUN
DEV = Path('D:/git/quant-research-worktrees/round11-dev')
DEST = Path('D:/quant-research-cleanup/20260923') / RUN / 'round11-dev'
DOCUMENTS = ('AGENTS.md', 'docs/README.md', 'docs/research-efficiency-round11-requirements.md',
             'reports/research-efficiency-round11/README.md')


def main(phase):
    store = CentralStore()
    if phase == 'preserve-documents':
        target = REPORT / 'receipts/pre-final-documents.json'
        assert not target.exists()
        refs = [reference(ROOT / p) for p in DOCUMENTS]
        counts = store.archive_evidence(refs, ROOT)
        store.resolve_many(r['sha256'] for r in refs)
        write_json(target, {'files': refs, 'archive': counts, 'NAS_readback': True})
        store.archive_evidence([reference(target)], ROOT)
        print('Pre-final document versions preserved', flush=True)
        return
    assert ROOT.resolve() == Path('D:/git/quant-research').resolve()
    if phase == 'main-projections':
        for lane in ('trend_following', 'bank_fire_cashflow', 'adaptive_etf_rotation'):
            accepted = read_json(REPORT / 'receipts' / (lane + '-acceptance.json'))
            body, revision = store.get('research_session', lane + '/' + accepted['run_id'])
            assert body['status'] == 'completed' and revision == accepted['session_revision']
            path = ROOT / 'artifacts/research-sessions' / body['run_id'] / 'session.json'
            write_json(path, {'record': body, 'revision': revision})
            write_json(path.parent.parent / ('active-' + lane + '.json'),
                       {'path': str(path), 'run_id': body['run_id']})
        print('Completed session projections synchronized from central records', flush=True)
        return
    completed = read_json(REPORT / 'completion.json')
    target = REPORT / 'receipts/development-retirement.json'
    if phase == 'prepare-development':
        assert DEV.is_dir() and not DEST.exists() and not target.exists()
        assert not subprocess.check_output(['git', '-C', str(DEV), 'status', '--porcelain',
                                            '--untracked-files=no'], text=True).strip()
        subprocess.check_call(['git', '-C', str(ROOT), 'merge-base', '--is-ancestor',
                               'codex/efficiency-round11', 'HEAD'])
        assert file_hash(DEV / 'artifacts' / RUN / 'timing.jsonl') == completed['final_clock_ref']['sha256']
        sources = [p for folder in (DEV / 'artifacts' / RUN, DEV / 'tools/tmp')
                   for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        payload = ROOT / 'artifacts' / RUN / 'development-payload'
        assert not payload.exists()
        refs = []
        for source in sources:
            dest = payload / source.relative_to(DEV)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
            refs.append(reference(source))
            assert file_hash(dest) == refs[-1]['sha256']
        bundle = store.freeze_tree(payload)
        restored = store.restore_tree(bundle['sha256'], Path('D:/bt_shared_data/quant_research') /
                                      (RUN + '-development-readback') / bundle['sha256'][:16])
        write_json(target, {'status': 'verified_for_preserving_move', 'source': str(DEV),
                   'preserved_destination': str(DEST), 'files': refs, 'bundle': bundle, 'readback': restored,
                   'tracked_clean': True, 'committed_code_in_main': True, 'clock_matches_completion': True,
                   'temporary_scripts_deleted': 0, 'prior_deletion_rejection_preserved': True})
        store.archive_evidence([reference(target)], ROOT)
        print('Development evidence preserved and restored:', len(refs), 'files', flush=True)
        return
    assert phase == 'finish' and not DEV.exists() and DEST.is_dir()
    retired = read_json(target)
    for ref in retired['files']:
        assert file_hash(DEST / Path(ref['path']).relative_to(DEV)) == ref['sha256']
    store.resolve(retired['bundle']['sha256'])
    store.resolve_many(ref['sha256'] for ref in retired['files'])
    for ref in retired['files']:
        assert file_hash(Path(retired['readback']['path']) / Path(ref['path']).relative_to(DEV)) == ref['sha256']
    retired.update(status='preserved_and_pruned', post_move_NAS_readback=True)
    write_json(target, retired)
    rows = {}
    for lane in REGISTRY:
        ledger = MySQLResearchLedger(lane, workspace=ROOT)
        state = ledger.status()['state']
        assert not state['lease'] and not any(t['status'] in ('planned', 'running', 'retryable')
                                              for t in state['trials'].values())
        check = ledger.preflight()
        assert check['status'] == 'passed'
        rows[lane] = {'preflight': check, 'next_round': ledger.handoff(compact=True)['next_round'],
                      'no_lease_or_pending': True}
    assert runtime_identity() == completed['runtime_identity']
    assert file_hash(Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml')) == completed['production_scheduler_sha256']
    worktrees = subprocess.check_output(['git', '-C', str(ROOT), 'worktree', 'list', '--porcelain'], text=True)
    assert 'round11-' not in worktrees and 'quant-research-r3-acceptance' in worktrees
    check_path = REPORT / 'receipts/final-main-check.json'
    write_json(check_path, {'status': 'passed', 'lanes': rows, 'runtime_same_as_completion': True,
                           'production_scheduler_unchanged': True, 'worktrees': worktrees,
                           'development_retirement_ref': reference(target)})
    refs = [reference(ROOT / p) for p in DOCUMENTS] + [reference(target), reference(check_path),
             reference(REPORT / 'completion.json')]
    store.archive_evidence(refs, ROOT)
    store.resolve_many(r['sha256'] for r in refs)
    result = {'status': 'completed', 'files': refs, 'NAS_readback': True,
              'temporary_scripts_deleted': 0, 'temporary_scripts_preserved': True,
              'note': 'All four Round11 worktrees moved intact to cleanup storage and pruned. Prior automatic deletion rejection remains respected. Original research clocks and qualifications unchanged.'}
    revision = store.put('operational_review', 'cross_lane/' + RUN + '-housekeeping', result)
    assert store.get('operational_review', 'cross_lane/' + RUN + '-housekeeping') == (result, revision)
    write_json(REPORT / 'housekeeping.json', {**result, 'mysql_revision': revision, 'mysql_readback': True})
    store.archive_evidence([reference(REPORT / 'housekeeping.json')], ROOT)
    print('Five-lane preflight and preserving workspace retirement passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['preserve-documents', 'main-projections', 'prepare-development', 'finish'])
    main(parser.parse_args().phase)
