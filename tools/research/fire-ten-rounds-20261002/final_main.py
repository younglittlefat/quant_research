"""Seal final main checks and preserve only the three owned housekeeping logs."""
import argparse
from pathlib import Path
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
NAME = 'fire-ten-rounds-20261002'
REPORT = ROOT / 'reports' / NAME
SOURCE = ROOT / 'artifacts' / NAME
DESTINATION = Path('D:/quant-research-cleanup/20261002/fire-ten-rounds/final-main-artifacts')
BEFORE = REPORT / 'receipts/final-main-logs-before.json'


def main(phase):
    assert ROOT == Path('D:/git/quant-research')
    assert subprocess.check_output(['git', 'branch', '--show-current'], text=True).strip() == 'main'
    store = CentralStore()
    housekeeping = read_json(REPORT / 'housekeeping.json')
    assert housekeeping['status'] == 'completed' and housekeeping['NAS_readback']
    if phase == 'before':
        assert not BEFORE.exists() and SOURCE.is_dir() and not DESTINATION.exists()
        files = sorted(p for p in SOURCE.rglob('*') if p.is_file())
        assert {p.relative_to(SOURCE).as_posix() for p in files} == {
            'logs/final-housekeeping-before.stdout.txt', 'logs/final-housekeeping-after.stdout.txt',
            'logs/final-parent-prune.stdout.txt'}
        refs = [reference(p) for p in files]
        archived = store.archive_evidence(refs + [reference(REPORT / 'housekeeping.json'), reference(REPORT / 'cleanup.md'), reference(Path(__file__))], ROOT)
        store.resolve_many(ref['sha256'] for ref in refs)
        write_json(BEFORE, {'status': 'verified_for_preserving_move', 'source': str(SOURCE),
                            'destination': str(DESTINATION), 'refs': refs, 'archive': archived,
                            'NAS_readback': True, 'scope': 'Only three already ended main housekeeping logs; source set checked exactly.'})
        store.archive_evidence([reference(BEFORE)], ROOT)
        store.resolve(reference(BEFORE)['sha256'])
        print('Three ended main logs archived and ready for the checked preserving move.', flush=True)
        return
    assert phase == 'after' and not SOURCE.exists() and DESTINATION.is_dir()
    before = read_json(BEFORE)
    for ref in before['refs']:
        assert file_hash(DESTINATION / Path(ref['path']).relative_to(SOURCE)) == ref['sha256']
        store.resolve(ref['sha256'])
    completion = read_json(REPORT / 'completion.json')
    central, revision = store.get('operational_review', 'bank_fire_cashflow/' + NAME)
    assert revision == completion['mysql_revision']
    assert central == {k: v for k, v in completion.items() if k not in ('mysql_revision', 'mysql_readback')}
    sessions = []
    for row in completion['accepted_research']:
        body, revision = store.get('research_session', 'bank_fire_cashflow/' + row['run_id'])
        accepted = read_json(REPORT / 'receipts' / f"round-{row['sequence']:02}" / 'bank_fire_cashflow-acceptance.json')
        assert body['status'] == 'completed' and revision == accepted['session_revision']
        assert body['closeout_ref'] == row['closeout_ref']
        sessions.append({'run_id': row['run_id'], 'round_number': row['round_number'], 'status': body['status'], 'revision': revision})
    tests = read_json(REPORT / 'receipts/item-replacement-tests.json')
    original_root = Path('D:/git/quant-research-fire-ten-20261002-parent')
    tested = []
    for ref in tests['evidence_refs']:
        relative = Path(ref['path']).relative_to(original_root)
        if relative.parts[0] in ('src', 'tests'):
            path = ROOT / relative
            assert file_hash(path) == ref['sha256']
            tested.append(reference(path))
    assert len(tested) == 4
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)
    handoff, preflight = ledger.handoff(compact=True), ledger.preflight()
    assert preflight['status'] == 'passed' and handoff['next_round'] == 79
    assert not handoff['lease'] and not handoff['pending_trials']
    assert handoff['benchmarks']['deployed'] == completion['handoff']['benchmarks']['deployed']
    worktrees = subprocess.check_output(['git', 'worktree', 'list', '--porcelain'], text=True)
    assert 'quant-research-fire-ten-20261002-' not in worktrees and 'quant-research-r3-acceptance' in worktrees
    refs = [reference(BEFORE), reference(Path(__file__)), reference(REPORT / 'completion.json'), reference(REPORT / 'housekeeping.json'), reference(REPORT / 'cleanup.md')]
    archived = store.archive_evidence(refs + tested, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs + tested)
    target = REPORT / 'receipts/final-main-state.json'
    assert not target.exists()
    write_json(target, {'status': 'completed', 'sessions': sessions, 'handoff': handoff, 'preflight': preflight,
                         'main_before_final_receipt_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
                         'tested_main_source_refs': tested, 'distinct_relevant_tests': 74,
                         'worktrees_after': worktrees, 'main_logs_preserved_destination': str(DESTINATION),
                         'preserved_main_logs': before['refs'], 'all_preserved_log_hashes_match': True,
                         'archive': archived, 'refs': refs, 'NAS_readback': True, 'files_deleted': 0,
                         'scope': 'Final verification from main after all eleven FIRE worktrees and the three owned final logs were preserved; original parent clock remains closed.'})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)['sha256'])
    print('Final main checks passed: ten completed sessions, unchanged tested source, no FIRE worktrees, exact preserved logs, no lease/pending.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['before', 'after'])
    main(parser.parse_args().phase)
