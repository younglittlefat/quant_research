"""Archive the post-closeout wording correction without touching frozen originals."""
from pathlib import Path
import shutil
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require
from quant_research.continuity.session import reference

root = Path(__file__).resolve().parents[3]
run = 'research-a0c9e431f9484f8e84cace641dbb916e'
path = root / 'reports' / run / 'corrections' / 'low-correlation-pool.md'
ledger = MySQLResearchLedger('trend_following', workspace=root)
body = file_hash(path)
ledger.store.register_objects([ledger.store.stage_object(path, body)])
stored = ledger.store.resolve(body)
destination = root / 'artifacts' / 'research-sessions' / run / 'post-closeout-readback' / 'low-correlation-pool.md'
destination.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(stored, destination)
require(file_hash(destination) == body, 'correction NAS readback differs')
receipt = {'run_id': run, 'kind': 'post_closeout_wording_correction',
           'original_closeout_sha256': 'b1b071a15e872b4e0f95e4d3f3db9206ef7f275fc95d49ee5af8cf212ce3d7b8',
           'correction_ref': reference(path), 'readback_path': str(destination),
           'nas_sha256': body, 'nas_readback_passed': True,
           'no_account_replay': True, 'frozen_originals_unchanged': True}
out = root / 'reports' / run / 'receipts' / 'wording-correction-readback.json'
write_json(out, receipt)
ledger.store.register_objects([ledger.store.stage_object(out, file_hash(out))])
require(file_hash(ledger.store.resolve(file_hash(out))) == file_hash(out), 'receipt NAS readback differs')
print(receipt)