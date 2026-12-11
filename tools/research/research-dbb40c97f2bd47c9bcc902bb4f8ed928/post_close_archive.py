"""Archive the narrowly scoped post-close correction without mutating frozen evidence."""
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

root = Path.cwd().resolve()
run = 'research-dbb40c97f2bd47c9bcc902bb4f8ed928'
report = root / 'reports' / run
art = root / 'artifacts/research-sessions' / run
code = root / 'tools/research' / run / 'post_close_archive.py'
original = report / 'README.md'
closeout = report / 'receipts/closeout.json'
erratum = report / 'ERRATUM.md'
assert erratum.is_file() and closeout.is_file()
frozen = read_json(closeout)
readme_record = next(x for x in frozen['documents'] if x['path'] == original.relative_to(root).as_posix())
assert file_hash(original) == readme_record['sha256']
original_sha = file_hash(original)
closeout_sha = file_hash(closeout)
source_sha = file_hash(erratum)
source_code_sha = file_hash(code)
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=root)
folder = art / 'post-close-erratum'
assert not folder.exists()
folder.mkdir(parents=True)
shutil.copyfile(erratum, folder / 'ERRATUM.md')
shutil.copyfile(code, folder / 'post_close_archive.py')
bundle = ledger.store.freeze_tree(folder)
restored = ledger.store.restore_tree(bundle['sha256'], art / 'independent-readback/post-close-erratum')
assert file_hash(Path(restored['path']) / 'ERRATUM.md') == source_sha
assert file_hash(Path(restored['path']) / 'post_close_archive.py') == source_code_sha
assert file_hash(original) == original_sha and file_hash(closeout) == closeout_sha
write_json(report / 'receipts/erratum-archive.json', {
    'time_utc': datetime.now(timezone.utc).isoformat(),
    'scope': 'Post-close economic wording correction only; original README, central closeout, accounts and qualification unchanged.',
    'erratum': {'path': str(erratum), 'sha256': source_sha},
    'readme_frozen_sha256': original_sha, 'closeout_frozen_sha256': closeout_sha,
    'bundle': bundle, 'readback': restored,
    'files_verified': {'ERRATUM.md': source_sha, 'post_close_archive.py': source_code_sha},
})
print(json.dumps({'erratum_sha256': source_sha, 'bundle_sha256': bundle['sha256'],
                  'readme_frozen_sha256': original_sha, 'closeout_unchanged': True}, ensure_ascii=False))