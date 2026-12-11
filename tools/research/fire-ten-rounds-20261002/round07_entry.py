"""Persist the actual seventh serial dispatch and read-only central entry."""
from pathlib import Path
from datetime import datetime, timezone
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / 'reports/fire-ten-rounds-20261002/receipts/round-07'
RUN = 'research-4f336a16ee924bf885421c11ba8b3b7d'
PREVIOUS = 'research-7afc15b58d80462b8ad047f3257504db'
store = CentralStore()
body, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
assert body['status'] == 'active' and body['round_number'] == 75
assert not body['comparisons']
history = read_json(store.resolve(body['history_ref']['sha256']))
assert history['previous_completed_task']['run_id'] == PREVIOUS
assert body['reference_inheritance']['status'] == 'inherited'
assert body['reference_inheritance']['run_id'] == PREVIOUS
store.resolve(body['reference_inheritance']['frozen_result_ref']['sha256'])
store.resolve(body['reference_inheritance']['closeout_ref']['sha256'])
dispatch = REPORT / 'dispatch.json'
entry = REPORT / 'entry.json'
assert not dispatch.exists() and not entry.exists()
write_json(dispatch, {
    'sequence': 7, 'agent_name': '/root/fire_c_round_07',
    'model': 'gpt-6.1-sol', 'reasoning_effort': 'xhigh',
    'branch': 'codex/fire-ten-20261002-07',
    'worktree': 'D:/git/quant-research-fire-ten-20261002-07',
    'parent_commit': '98de5eae7f5150c1088a6ca3219a4c70d5ba0cb4',
    'previous_completed_run_id': PREVIOUS,
    'brief_ref': reference(ROOT / 'tools/research/fire-ten-rounds-20261002/agent-brief.md'),
    'status': 'Actual fresh agent dispatch; central identity independently checked in entry.json',
})
write_json(entry, {
    'sequence': 7, 'agent_name': '/root/fire_c_round_07',
    'model': 'gpt-6.1-sol', 'reasoning_effort': 'xhigh',
    'run_id': RUN, 'round_number': body['round_number'],
    'status': body['status'], 'started_at': body['started_at'],
    'checked_at': datetime.now(timezone.utc).isoformat(),
    'session_revision': revision, 'history_ref': body['history_ref'],
    'previous_completed_run_id': PREVIOUS,
    'reference_inheritance': body['reference_inheritance'],
    'dispatch_ref': reference(dispatch),
    'scope': 'Read-only central entry; zero registered comparisons at this snapshot, not round acceptance.',
    'child_log_note': 'Child reported initial handoff/task terminal output was not captured live; subsequent transcript will be labelled, original task clock retained.',
})
refs = [reference(dispatch), reference(entry), reference(Path(__file__))]
store.archive_evidence(refs, ROOT)
store.resolve_many(r['sha256'] for r in refs)
print('FIRE75 entry verified: active, correct predecessor, inherited reference, zero comparisons; parent receipts archived.', flush=True)
