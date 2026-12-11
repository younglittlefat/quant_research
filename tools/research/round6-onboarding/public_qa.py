"""Real NAS/MySQL engineering QA; isolated fixture stream, no lane execution."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import uuid

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref


def main():
    workspace = Path.cwd().resolve()
    art = workspace / 'artifacts/round6-onboarding/public-qa'
    art.mkdir(parents=True, exist_ok=True)
    code_sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    search_path = art / 'search-full.json'
    command = [sys.executable, '-m', 'quant_research.cli', 'storage', 'search',
               '--lane', 'adaptive_etf_rotation', '--query', '月末', '--limit', '8',
               '--out', str(search_path)]
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8')
    (art / 'search-stdout.json').write_text(result.stdout, encoding='utf-8')
    (art / 'search-stderr.txt').write_text(result.stderr, encoding='utf-8')
    assert result.returncode == 0, result.stderr
    stdout = json.loads(result.stdout)
    full = read_json(search_path)
    assert stdout['result_ref']['sha256'] == file_hash(search_path)
    assert all(key in full for key in ('legacy', 'continuous', 'documents'))
    assert 'legacy' not in stdout and len(result.stdout) < search_path.stat().st_size

    # Existing deterministic engineering inputs only; SQLite created by the
    # helper is input scaffolding, never the authority used by this QA.
    sys.path.insert(0, str(workspace / 'tests'))
    from test_continuity import setup_case
    fixture_id = 'round6-public-qa-' + uuid.uuid4().hex[:12]
    original = art / fixture_id
    _, mandate, _ = setup_case(original, periods=40)
    store = CentralStore()
    ledger = MySQLResearchLedger('trend_following', workspace=original,
                                store=store, fixture_id=fixture_id)
    ledger.create(mandate)
    state_before = ledger.status()
    body = session.prepare_session(ledger, scope='engineering_fixture', run_id=fixture_id,
                                   goal='Verify engineering closeout restoration only; zero research accounts')
    evidence = original / 'engineering-evidence.json'
    write_json(evidence, {'fixture_id': fixture_id, 'accounts_executed': 0,
                         'purpose': 'durable closeout recovery', 'code_sha': code_sha})
    evidence_ref = session.reference(evidence)
    conclusion = 'Engineering persistence verified; no economic conclusion or lane replacement.'
    first = session.close_session(ledger, evidence_refs=[evidence_ref], conclusion=conclusion)
    completed, revision = store.get('research_session', 'trend_following/' + fixture_id)
    assert completed['status'] == 'completed'
    receipt_bytes = verify_ref(completed['closeout_ref'], original).read_bytes()
    clock_bytes = store.resolve(first['final_clock']['sha256']).read_bytes()
    result_bytes = verify_ref(first['result_ref'], original).read_bytes()
    clock_rows = [json.loads(line) for line in clock_bytes.splitlines()]
    assert sum(row['event'] == 'task_started' for row in clock_rows) == 1
    assert sum(row['event'] == 'task_finished' for row in clock_rows) == 1
    assert ledger.status() == state_before

    retired = art / (fixture_id + '-retired')
    # Verify both absolute targets remain inside the dedicated QA directory.
    assert original.resolve().is_relative_to(art.resolve()) and original != art
    assert retired.resolve().is_relative_to(art.resolve()) and not retired.exists()
    original.rename(retired)
    assert not original.exists()
    fresh = art / (fixture_id + '-restored')
    fresh.mkdir()
    restored = MySQLResearchLedger('trend_following', workspace=fresh,
                                  store=store, fixture_id=fixture_id)
    # Restore the existing session projection directly from central authority.
    # Do not call task/continue: a completed task must never restart its clock.
    projection = fresh / 'artifacts/research-sessions' / fixture_id / 'session.json'
    write_json(projection, {'record': completed, 'revision': revision})
    write_json(fresh / 'artifacts/research-sessions/active-trend_following.json',
               {'path': str(projection.resolve()), 'run_id': fixture_id})
    recovered_receipt = verify_ref(completed['closeout_ref'], fresh)
    recovered_result = verify_ref(first['result_ref'], fresh)
    recovered_clock = store.resolve(first['final_clock']['sha256'])
    assert recovered_receipt.read_bytes() == receipt_bytes
    assert recovered_result.read_bytes() == result_bytes
    assert recovered_clock.read_bytes() == clock_bytes
    second = session.close_session(restored, evidence_refs=[evidence_ref], conclusion=conclusion)
    third = session.close_session(restored, evidence_refs=[evidence_ref], conclusion=conclusion)
    assert second['already_published'] and third == second
    assert {k: v for k, v in second.items() if k != 'already_published'} == first
    assert store.get('research_session', 'trend_following/' + fixture_id) == (completed, revision)
    assert restored.status() == state_before
    assert not original.exists() and not list(fresh.rglob('timing.jsonl'))
    assert store.resolve(first['final_clock']['sha256']).read_bytes() == clock_bytes
    archive = store.restore_tree(first['archive']['sha256'], fresh / 'result-readback')
    report = {
        'scope': 'engineering_fixture; isolated fixture stream; no market research',
        'observed_at_utc': datetime.now(timezone.utc).isoformat(),
        'code_sha': code_sha, 'flow_identity': session.flow_identity(),
        'search': {'command': command, 'result_ref': stdout['result_ref'],
                   'stdout_characters': len(result.stdout), 'full_bytes': search_path.stat().st_size,
                   'stdout_ref': session.reference(art / 'search-stdout.json')},
        'fixture_id': fixture_id, 'stream_key': ledger.stream_key,
        'session_revision': revision, 'session_closeout_ref': completed['closeout_ref'],
        'original_path': str(original), 'retired_path': str(retired), 'fresh_path': str(fresh),
        'first_closeout': first, 'repeated_closeout': second, 'archive_readback': archive,
        'recovered_paths': {'closeout': str(recovered_receipt), 'result': str(recovered_result),
                            'clock': str(recovered_clock)},
        'checks': {'original_directory_absent': True, 'new_clock_files': 0,
                   'start_events': 1, 'finish_events': 1, 'account_replays': 0,
                   'fixture_ledger_unchanged': True, 'session_revision_unchanged': True,
                   'exact_receipt_result_clock_bytes': True, 'idempotent_closeout_twice': True},
    }
    write_json(art / 'central-qa.json', report)
    print(json.dumps({'fixture_id': fixture_id, 'code_sha': code_sha,
                      'report': str(art / 'central-qa.json'), 'checks': report['checks']}, ensure_ascii=False))


def search_recheck():
    """Repeat only failed output validation; never replay successful closeout."""
    workspace = Path.cwd().resolve()
    art = workspace / 'artifacts/round6-onboarding/public-qa/search-recheck'
    art.mkdir(parents=True, exist_ok=False)
    output = art / 'search-full.json'
    command = [sys.executable, '-m', 'quant_research.cli', 'storage', 'search',
               '--lane', 'adaptive_etf_rotation', '--query', '月末', '--limit', '8',
               '--out', str(output)]
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8')
    (art / 'stdout.json').write_text(result.stdout, encoding='utf-8')
    (art / 'stderr.txt').write_text(result.stderr, encoding='utf-8')
    assert result.returncode == 0, result.stderr
    stdout = json.loads(result.stdout)
    full = read_json(output)
    assert stdout['result_ref']['sha256'] == file_hash(output)
    assert len(result.stdout.encode('utf-8')) < 20_000
    assert len(result.stdout.encode('utf-8')) < output.stat().st_size / 10
    assert full['continuity_context']['last_outcomes']
    assert stdout['continuity_context']['mode'] == full['continuity_context']['mode']
    write_json(art / 'receipt.json', {
        'code_sha': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
        'command': command, 'result_ref': stdout['result_ref'],
        'stdout_ref': session.reference(art / 'stdout.json'),
        'stdout_bytes': len(result.stdout.encode('utf-8')), 'full_bytes': output.stat().st_size,
        'full_context_preserved': True, 'compact_output': True})
    print(json.dumps(read_json(art / 'receipt.json'), ensure_ascii=False))


if __name__ == '__main__':
    search_recheck() if sys.argv[1:] == ['--search-recheck'] else main()
