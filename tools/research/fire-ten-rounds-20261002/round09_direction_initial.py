"""Archive an initial source-only FIRE77 direction review; never run accounts."""
from pathlib import Path
from datetime import datetime, timezone
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-09')
RUN = 'research-8f71cf0e948e4323b0b41952c98a1ba6'
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
TARGET = REPORT / 'receipts/round-09/initial-direction-check.json'
assert not TARGET.exists()
store = CentralStore()
body, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
assert body['status'] == 'active' and body['round_number'] == 77 and not body['comparisons']
previous = 'research-38381bda386d486ba71bc6c91848bf38'
files = [ROOT / 'reports' / previous / 'plan-v3.md',
         ROOT / 'reports' / previous / 'candidates/FIRE65-02/review.md',
         ROOT / 'reports' / previous / 'candidates/FIRE65-05/review.md',
         ROOT / 'tools/research' / previous / 'policy_v3.py']
prior = [reference(path) for path in files]
for ref in prior:
    assert file_hash(store.resolve(ref['sha256'])) == ref['sha256']
draft = [CHILD / 'tools/research' / RUN / name for name in
         ('sources-draft-v1.py', 'source_audit-draft-v1.py')]
refs = prior + [reference(path) for path in draft]
refs += [reference(REPORT / 'round-09-initial-direction-review.md'), reference(Path(__file__)),
         reference(REPORT / 'receipts/round-09/parent-read-path-notes.json')]
archive = store.archive_evidence(refs, ROOT)
store.resolve_many(ref['sha256'] for ref in refs)
write_json(TARGET, {
    'sequence': 9, 'run_id': RUN, 'session_revision': revision,
    'checked_at': datetime.now(timezone.utc).isoformat(),
    'candidate_comparisons_at_read': 0, 'parent_backtests': 0,
    'status': 'initial feedback; sources and complete final definitions pending',
    'FIRE65_originals_NAS_verified': True, 'NAS_readback': True,
    'archive': archive, 'refs': refs,
    'scope': 'No target or account approval; original lease-source withdrawal and field-name error retained.'
})
store.archive_evidence([reference(TARGET)], ROOT)
store.resolve(reference(TARGET)['sha256'])
print('FIRE77 initial direction and four FIRE65 originals archived; zero comparisons.', flush=True)
