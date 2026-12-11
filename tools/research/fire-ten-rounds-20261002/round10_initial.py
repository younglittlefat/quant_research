"""Preserve preliminary FIRE78 source observations before any target approval."""
from pathlib import Path
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-10')
RUN = 'research-9e612f98ed274f5db0bd9bc6ecc9b501'
OUT = CHILD / 'artifacts/research-sessions' / RUN
DEST = ROOT / 'reports/fire-ten-rounds-20261002/receipts/round-10/initial-source-review.json'
assert not DEST.exists()
store = CentralStore()
body, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
assert body['status'] == 'active' and not body['comparisons']
audit_path = OUT / 'source-audit-v1.json'
audit = read_json(audit_path)
rows = [{k: r[k] for k in ('formation', 'pool', 'industry_capacity', 'warmup')}
        for r in audit['rows'] if r['key'] == 'basket_covariance_selection']
assert any(r['pool'] == 0 and not r['warmup'] for r in rows)
assert any(r['formation'] == '2024-09-24' and r['pool'] == 8 for r in rows)
logs = list((OUT / 'terminal').glob('source_audit*.stdout.txt'))
assert logs and any('market array keys' in p.read_text(encoding='utf-8') for p in logs)
snapshot = ROOT / 'artifacts/fire-ten-rounds-20261002/round10-source-preliminary-snapshot.py'
assert not snapshot.exists()
snapshot.write_bytes((CHILD / 'tools/research' / RUN / 'sources.py').read_bytes())
refs = [reference(audit_path), reference(snapshot), reference(Path(__file__))]
refs += [reference(p) for p in logs]
archived = store.archive_evidence(refs, ROOT)
store.resolve_many(r['sha256'] for r in refs)
write_json(DEST, {
    'run_id': RUN, 'session_revision_at_read': revision, 'status': 'direction_not_approved_yet',
    'registered_comparisons': 0, 'basket_common_pool': rows,
    'observations': [
        'Complete 120-session stock histories fail in initial and later formations; extending only initial warmup does not resolve later capacity. Actual fallback/window/mask and matched controls require a new pretarget definition or withdrawal.',
        'Actual market array keys contain no cash_per_share. The observed initial source function falls back to zeros while a comment claims economic cash on ex date. Cash-event originals or an honestly defined price-only proxy are required before freezing.',
        'Child identified cash/near-maturity obligation annual change as the same core as FIRE65-03 and withdrew it at zero targets/accounts; proposed goodwill replacement remains subject to actual source and history checks.'
    ],
    'read_method_note': 'Snapshot is the then-current mutable source file, not a frozen provider; the original v1 audit and ended stdout identify the preliminary observations. No target or account recomputation.',
    'parent_tool_note': 'An initial rg invocation put a Windows wildcard in the path and failed with OS error 123; corrected to rg -g. This is a transcribed read-only tool error, not preserved original terminal stdout. Lack of matches is not novelty evidence.',
    'refs': refs, 'archive': archived, 'NAS_readback': True,
})
store.archive_evidence([reference(DEST)], ROOT)
store.resolve(reference(DEST)['sha256'])
print('FIRE78 preliminary source observations preserved; direction pending, zero comparisons.', flush=True)
