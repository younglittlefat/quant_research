"""Validate the calendar repair against unchanged, already sealed research accounts."""
from pathlib import Path
import py_compile
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.delivery import inspect_accounts, verify_review
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT/'reports/all-lane-research-20260926/receipts'
output = REPORT/'implementation-calendar-compatibility.json'
assert not output.exists()
paths = [ROOT/'src/quant_research/continuity/implementation.py',
         ROOT/'tests/test_pre_calendar_signal.py', Path(__file__).resolve(),
         Path(__file__).with_name('patch_pre_calendar_signal.py')]
for path in paths:
    assert not [b for b in path.read_bytes() if b < 32 and b not in (9, 10, 13)], path
    py_compile.compile(str(path), doraise=True)
store = CentralStore()
rows = []
for lane in ('adaptive_etf_rotation', 'bank_fire_cashflow', 'trend_following'):
    accepted = read_json(REPORT/(lane+'-current-check.json'))
    body, revision = store.get('research_session', lane+'/'+accepted['run_id'])
    assert body['status'] == 'completed' and revision == accepted['session_revision']
    checks = []
    for row in accepted['checks']:
        comp = next(c for c in body['comparisons'] if c['comparison_id'] == row['comparison_id'])
        sealed = read_json(store.resolve(row['review_ref']['sha256']))
        hashes = {r['path']: r['sha256'] for r in sealed['account_refs']}
        frozen = {role: {'account_id': account['account_id'], 'manifest_sha256': hashes[str(
            Path(comp['account_root'])/'accounts'/account['account_id']/'manifest.json')]}
            for role, account in comp['accounts'].items()}
        observed = inspect_accounts(comp, frozen_refs=frozen, workspace=ROOT,
            recovery_root=Path('D:/quant-research-cleanup/20260926/all-lane-research/implementation-calendar-readback'))
        assert observed['complete'] and not observed['errors'], (observed['missing_roles'], observed['errors'])
        refs = verify_review(row['review_ref'], comp, observed, ROOT)
        store.resolve_many(r['sha256'] for r in refs)
        checks.append({'comparison_id': comp['comparison_id'],
                       'account_summary_roles': len(observed['account_summary']['roles']),
                       'sealed_review_verified_unchanged': True})
    rows.append({'lane': lane, 'run_id': body['run_id'], 'session_revision': revision, 'checks': checks})
result = {'status': 'passed', 'source_scan_and_compile': [reference(p) for p in paths],
          'lanes': rows, 'account_replays': 0,
          'scope': 'Existing frozen implementation receipts and v2 summaries remain verifiable under the calendar repair; no account or closed session rewritten.'}
write_json(output, result)
store.archive_evidence([reference(output)], ROOT)
store.resolve(file_hash(output))
print('Verified unchanged sealed reviews:', sum(len(r['checks']) for r in rows),
      'comparisons,', sum(c['account_summary_roles'] for r in rows for c in r['checks']), 'roles', flush=True)