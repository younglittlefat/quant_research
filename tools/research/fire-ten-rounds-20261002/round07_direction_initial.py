"""Archive the seventh round's actual early feedback and verify old NAS originals."""
from datetime import datetime, timezone
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference

root = Path(__file__).resolve().parents[3]
folder = root / 'reports/fire-ten-rounds-20261002'
store = CentralStore()
old = [root / 'reports' / run / name for run, name in (
    ('research-7ec7c15ba1d446e998a0b04316d757be', 'candidates/AER219-01/plan.md'),
    ('research-7ec7c15ba1d446e998a0b04316d757be', 'candidates/AER219-01/review.md'),
    ('research-b053e93cc52a436382eaa3b7f227258c', 'plan.md'),
    ('research-b053e93cc52a436382eaa3b7f227258c', 'candidates/return_skew/review.md'),
)]
old_refs = [reference(path) for path in old]
store.resolve_many(ref['sha256'] for ref in old_refs)
refs = [reference(folder / 'round-07-initial-direction-review.md'), reference(Path(__file__))]
archive = store.archive_evidence(refs, root)
store.resolve_many(ref['sha256'] for ref in refs)
target = folder / 'receipts/round-07/initial-direction-review.json'
assert not target.exists()
write_json(target, {
    'sequence': 7, 'run_id': 'research-4f336a16ee924bf885421c11ba8b3b7d',
    'checked_at': datetime.now(timezone.utc).isoformat(), 'refs': refs,
    'old_original_refs_read_in_full_and_NAS_verified': old_refs,
    'archive': archive, 'NAS_readback': True, 'parent_backtests': 0,
    'status': 'Early feedback; original price-anchor and skew drafts withdrawn with no targets or accounts. Replacement concepts and remaining directions await full source/plan review.',
})
store.archive_evidence([reference(target)], root)
store.resolve(reference(target)['sha256'])
print('FIRE75 early direction feedback and four old originals NAS verified', flush=True)
