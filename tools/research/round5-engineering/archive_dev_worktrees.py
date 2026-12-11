"""Preserve both completed development checkouts before their retirement."""
from pathlib import Path
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json


root = Path(__file__).resolve().parents[3]
store = CentralStore()
results = []
for label, name in [('aer-campaign', 'quant-research-r5-aer-code'),
                    ('onboarding', 'quant-research-r5-onboarding')]:
    workspace = Path('D:/git') / name
    assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=workspace, text=True).strip()
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=workspace, text=True).strip()
    names = subprocess.check_output(['git', 'diff', '--name-only', '--diff-filter=ACMR', '23dfd4f', 'HEAD'],
                                    cwd=workspace, text=True).splitlines()
    payload = root / 'artifacts/research-efficiency-round5/dev-worktree-preservation' / label
    payload.mkdir(parents=True, exist_ok=True)
    for name in names:
        destination = payload / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(workspace / name, destination)
    assert not (workspace / 'artifacts').exists(), 'Unexpected ignored products require separate inspection.'
    bundle = store.freeze_tree(payload)
    manifest = read_json(store.resolve(bundle['sha256']))
    readback = payload.parent / (label + '-readback')
    restored = store.restore_tree(bundle['sha256'], readback)
    assert all(file_hash(readback / name) == item['sha256'] for name, item in manifest['files'].items())
    run = 'round5-development-' + label + '-20260919'
    body = {'run_id': run, 'lane': 'cross_lane', 'status': 'preserved_development_snapshot',
            'workspace': str(workspace), 'commit': commit, 'archive': bundle,
            'all_sha_equal': True, 'files_verified': restored['files'],
            'main_implementation': '8d32021',
            'note': 'Historical development source and drafts, including corrected mistakes, are retained. Final shared implementation and amendments are on main. No ignored artifacts or uncommitted files in these development checkouts.'}
    key = 'cross_lane/' + run
    revision = store.put('operational_review', key, body)
    assert store.get('operational_review', key, revision) == (body, revision)
    results.append({**body, 'record_key': key, 'revision': revision})
write_json(root / 'reports/research-efficiency-round5/receipts/dev-worktree-archives.json', {'worktrees': results})
print([{k: row[k] for k in ('workspace', 'commit', 'files_verified')} for row in results])
