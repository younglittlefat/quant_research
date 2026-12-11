"""Archive failed FIRE acceptance and its later central correction, with readback."""
from pathlib import Path
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger


root = Path(__file__).resolve().parents[3]
report = root / 'reports/round5-fire-acceptance'
receipts = report / 'receipts'
receipts.mkdir(exist_ok=True)
originals = root / 'artifacts/research-efficiency-round5/fire-originals'
diagnostics = originals / 'artifacts/research-sessions/round5-fire-acceptance/preinit-evidence-v1'
for source, destination in [('summary.json', 'diagnostic-summary.json'),
                            ('base-preflight.json', 'base-preflight.json'),
                            ('central-final.json', 'initial-central.json')]:
    shutil.copyfile(diagnostics / source, receipts / destination)
store = CentralStore()
ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=root, store=store)
status = ledger.status()
state = status['state']
assert state['mode'] == 'waiting_data' and not state['lease'] and not state['trials']
write_json(receipts / 'central-final.json', {
    'lane': 'bank_fire_cashflow', 'mode': state['mode'],
    'stream': {k: v for k, v in status.items() if k != 'state'},
    'session': 'research-45483c7bfbbf429a84db1d2fe63ee8b1',
    'lease': None, 'trials': 0, 'N': 0, 'M': 0, 'R': 0,
    'initialization': 'Earlier init/import-history preserved as failed onboarding; not validated Base.',
    'research_complete': False, 'production_changes': 0})
write_json(receipts / 'failure-and-repair.json', {
    'diagnostic_script': 'First inspect.py filename shadowed stdlib inspect; renamed diagnose_fire.py before successful read-only diagnostics. Earlier error is described by the independent agent report; no raw initial stdout was supplied.',
    'source': 'v2 duplicate-action exception retained; pre-existing v3 issuer adjudication verified by parent.',
    'bridge': 'Unmerged key/window repair still lacks 518880.SH and original policy proof; prepare is not preflight.',
    'coordination': 'Unlisted nested agent and duplicated probe; late init/import-history/task discovered and preserved. No candidate trial/account.',
    'parent_correction': 'waiting_data with explicit resume conditions; no deletion, reset, exemption or successful closeout.'})
payload = root / 'artifacts/research-efficiency-round5/fire-acceptance-publication'
payload.mkdir(parents=True, exist_ok=True)
shutil.copytree(originals, payload / 'originals', dirs_exist_ok=True,
                ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
sources = [*report.rglob('*'), root / 'tools/research/round5-fire-acceptance/diagnose_fire.py',
           Path(__file__).resolve(),
           root / 'tools/research/round5-engineering/record_fire_block.py',
           root / 'tools/research/round5-engineering/verify_fire_v3.py',
           root / 'reports/research-efficiency-round5/receipts/fire-onboarding-block.json',
           root / 'reports/research-efficiency-round5/receipts/v3-source-and-fire-bridge.json',
           root / 'docs/research-efficiency-round6-requirements.md']
for source in sources:
    if source.is_file() and source.name != 'archive-readback.json':
        target = payload / source.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
for name in ('lanes/adapters.py', 'core/admission.py', 'core/audit.py', 'core/source_audit.py',
             'adapters/market_inputs.py', 'markets/cash_account.py'):
    target = payload / 'diagnostic-runtime-8d32021' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(subprocess.check_output(['git', 'show', '8d32021:src/quant_research/' + name], cwd=root))
archive = store.freeze_tree(payload)
manifest = read_json(store.resolve(archive['sha256']))
readback = payload.parent / 'fire-acceptance-readback'
restored = store.restore_tree(archive['sha256'], readback)
assert all(file_hash(readback / name) == item['sha256'] for name, item in manifest['files'].items())
documents = [{'title': p.read_text(encoding='utf-8').splitlines()[0].removeprefix('# '),
              'purpose': 'Round5 failed FIRE acceptance, exact Base blockers and preserved later initialization correction.',
              'lane': 'bank_fire_cashflow', 'run_id': 'round5-fire-acceptance',
              'related_run_ids': ['research-45483c7bfbbf429a84db1d2fe63ee8b1'],
              'path': p.relative_to(root).as_posix(), 'sha256': file_hash(p), 'status': 'historical',
              'retention_reason': 'Keep actual failed acceptance, no fabricated candidate returns or successful closeout.'}
             for p in (report / 'README.md', report / 'round6-remediation.md')]
body = {'run_id': 'round5-fire-acceptance', 'lane': 'bank_fire_cashflow',
        'status': 'incomplete_common_base_execution_blocked', 'archive': archive,
        'N': 0, 'M': 0, 'R': 0, 'review_rate': None, 'new_account_replays': 0,
        'documents': documents, 'files_verified': restored['files'],
        'research_closeout': False, 'preserves_unmerged_drafts_and_failures': True}
key = 'bank_fire_cashflow/round5-fire-acceptance'
revision = store.put('operational_review', key, body)
assert store.get('operational_review', key, revision) == (body, revision)
matches = store.search_documents(run_id='round5-fire-acceptance', lane='bank_fire_cashflow', limit=20)
assert all(any(row['sha256'] == doc['sha256'] for row in matches['matches']) for doc in documents)
write_json(receipts / 'archive-readback.json', {'record_key': key, 'revision': revision,
           'archive': archive, 'files_verified': restored['files'], 'all_sha_equal': True,
           'document_lookup': 'passed', 'research_complete': False, 'N': 0, 'M': 0, 'R': 0})
print({'archive_sha256': archive['sha256'], 'files_verified': restored['files'], 'revision': revision})
