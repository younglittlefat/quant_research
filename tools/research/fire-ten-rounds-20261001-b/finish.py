"""Seal ten accepted FIRE rounds using existing central archive and operational review."""
from datetime import datetime
from pathlib import Path
import json
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
NAME = 'fire-ten-rounds-20261001-b'
LANE = 'bank_fire_cashflow'
REPORT = ROOT / 'reports' / NAME
CLEANUP = Path('D:/quant-research-cleanup/20261001/fire-ten-rounds-b')


def main():
    assert not (REPORT / 'completion.json').exists()
    store = CentralStore()
    setup = read_json(REPORT / 'receipts/setup.json')
    previous = setup['previous_completed_run_id']
    rows = []
    for sequence in range(1, 11):
        folder = REPORT / 'receipts' / ('round-%02d' % sequence)
        accepted = read_json(folder / (LANE + '-acceptance.json'))
        current = read_json(folder / 'current-check.json')
        retired = read_json(folder / 'retirement.json')
        merged = read_json(folder / 'merge.json')
        body, revision = store.get('research_session', LANE + '/' + accepted['run_id'])
        assert body['status'] == 'completed'
        assert revision == accepted['session_revision'] == current['session_revision']
        assert accepted['ready'] and accepted['N'] >= 5 and accepted['M'] == accepted['R'] > 0
        assert current['previous_completed_run_id'] == previous
        assert retired['status'] == 'preserved_and_pruned' and retired['post_move_NAS_readback']
        assert not Path(retired['source']).exists() and Path(retired['preserved_destination']).is_dir()
        assert merged['run_id'] == body['run_id'] and merged['sequence'] == sequence
        assert merged['model'] == 'gpt-6-sol' and merged['reasoning_effort'] == 'xhigh'
        subprocess.run(['git', '-C', str(ROOT), 'merge-base', '--is-ancestor', merged['child_commit'], 'main'], check=True)
        store.resolve_many(r['sha256'] for r in accepted['checked_refs'])
        closeout = read_json(store.resolve(body['closeout_ref']['sha256']))
        timing = closeout['final_timing']
        timing_rows = [r for r in timing['overview'] if r['run_id'] == body['run_id']]
        assert len(timing_rows) == 1 and timing_rows[0]['task_clock_valid']
        events = [json.loads(line) for line in store.resolve(closeout['final_clock']['sha256']).read_text(encoding='utf-8').splitlines() if line.strip()]
        finished = max(e['at'] for e in events if e['event'] == 'task_finished' and e['run_id'] == body['run_id'])
        rows.append({'sequence': sequence, 'run_id': body['run_id'], 'round_number': body['round_number'],
                     'N': accepted['N'], 'M': accepted['M'], 'R': accepted['R'],
                     'registered_comparisons': len(current['checks']),
                     'native_summary_roles': sum(r['native_summary_roles'] for r in current['checks']),
                     'started_at': body['started_at'], 'finished_at': finished,
                     'timing_overview': timing_rows[0],
                     'unclosed_or_invalid_timing_records': timing['incomplete'],
                     'closeout_ref': body['closeout_ref'], 'child_commit': merged['child_commit'],
                     'agent_name': merged['agent_name'], 'worktree': retired['source'],
                     'preserved_destination': retired['preserved_destination'],
                     'acceptance_ref': reference(folder / (LANE + '-acceptance.json')),
                     'current_check_ref': reference(folder / 'current-check.json'),
                     'retirement_ref': reference(folder / 'retirement.json'),
                     'merge_ref': reference(folder / 'merge.json')})
        previous = body['run_id']
    assert len({r['run_id'] for r in rows}) == len({r['agent_name'] for r in rows}) == len({r['worktree'] for r in rows}) == 10
    for first, second in zip(rows, rows[1:]):
        assert datetime.fromisoformat(first['finished_at']) <= datetime.fromisoformat(second['started_at'])
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    state = ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values())
    preflight = ledger.preflight()
    assert preflight['status'] == 'passed'
    scheduler = file_hash(Path('D:/git/backtesting/config/local/daily_signal_scheduler.yaml'))
    assert scheduler == setup['production_scheduler_sha256']
    worktrees = subprocess.check_output(['git', '-C', str(ROOT), 'worktree', 'list', '--porcelain'], text=True)
    assert all('quant-research-fire-ten-20261001-b-%02d' % n not in worktrees for n in range(1, 11))
    assert 'quant-research-r3-acceptance' in worktrees
    verified = {'status': 'passed', 'accepted_research': rows, 'serial_research': True,
                'preflight': preflight, 'handoff': ledger.handoff(compact=True),
                'production_scheduler_sha256': scheduler, 'worktrees': worktrees,
                'main_before_final_receipt': subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'main'], text=True).strip()}
    write_json(REPORT / 'receipts/final-parent-verification.json', verified)
    files = [ROOT / 'AGENTS.md', ROOT / 'docs/README.md']
    files += [p for folder in (REPORT, ROOT / 'tools/research' / NAME) for p in folder.rglob('*')
              if p.is_file() and '__pycache__' not in p.parts]
    payload = CLEANUP / 'parent-payload'
    assert not payload.exists()
    for source in files:
        destination = payload / source.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        assert file_hash(source) == file_hash(destination)
    bundle = store.freeze_tree(payload)
    restored = store.restore_tree(bundle['sha256'], CLEANUP / 'parent-readback' / bundle['sha256'][:16])
    document_paths = [REPORT / name for name in ('README.md', 'comparison-overview.md', 'comparison-overview.csv')]
    document_paths += [ROOT / 'reports' / row['run_id'] / 'README.md' for row in rows]
    document_refs = [reference(path) for path in document_paths]
    store.archive_evidence(document_refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in document_refs)
    documents = [{'lane': LANE, 'path': path.relative_to(ROOT).as_posix(),
                  'run_id': NAME if path.parent == REPORT else path.parent.name,
                  'related_run_ids': [row['run_id'] for row in rows] if path.parent == REPORT else [],
                  'title': path.parent.name + '/' + path.name, 'sha256': ref['sha256'],
                  'status': 'completed',
                  'purpose': 'Ten serial FIRE research rounds, original economic reviews, limitations and preservation receipts.'}
                 for path, ref in zip(document_paths, document_refs)]
    clock_path = ROOT / 'artifacts' / NAME / 'timing.jsonl'
    timer = ResearchTiming(clock_path, run_id=NAME, lane=LANE)
    timer.finish_stage(setup['span_id'])
    timer.finish_task()
    clock_ref = reference(clock_path)
    store.archive_evidence([clock_ref], ROOT)
    clock_copy = Path(restored['path']).parent / (bundle['sha256'][:16] + '-final-timing.jsonl')
    shutil.copyfile(store.resolve(clock_ref['sha256']), clock_copy)
    assert file_hash(clock_copy) == clock_ref['sha256']
    result = {**verified, 'status': 'completed', 'bundle': bundle, 'readback': restored,
              'run_id': NAME, 'documents': documents,
              'final_clock_ref': clock_ref, 'clock_readback': str(clock_copy), 'files_deleted': 0,
              'cleanup_directory': str(CLEANUP), 'comparison_attempts': sum(r['registered_comparisons'] for r in rows),
              'counting_note': 'N/M/R count distinct candidates; all registered attempts retain evidence and economic reviews.',
              'clock_note': 'Unmeasured setup and final receipt commit are outside the parent coordination span.'}
    revision = store.put('operational_review', LANE + '/' + NAME, result)
    assert store.get('operational_review', LANE + '/' + NAME) == (result, revision)
    found = store.search_documents(lane=LANE, run_id=NAME, limit=50)
    assert all(any(hit['path'] == doc['path'] and hit['sha256'] == doc['sha256']
                   for hit in found['matches']) for doc in documents[:3])
    write_json(REPORT / 'completion.json', {**result, 'mysql_revision': revision, 'mysql_readback': True})
    store.archive_evidence([reference(REPORT / 'completion.json'), clock_ref], ROOT)
    print('Completed ten rounds:', sum(r['N'] for r in rows), 'candidates;', result['comparison_attempts'], 'reviewed comparisons', flush=True)


if __name__ == '__main__':
    main()
