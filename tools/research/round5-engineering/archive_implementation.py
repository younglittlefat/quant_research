"""Freeze the final Round5 engineering snapshot; no economic lane mutation."""
from pathlib import Path
import shutil
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json


def main():
    root = Path(__file__).resolve().parents[3]
    run = 'research-efficiency-round5-implementation-20260919'
    scratch = root / 'artifacts/research-efficiency-round5/implementation-publication'
    receipt = root / 'reports/research-efficiency-round5/receipts/implementation-archive.json'
    if receipt.exists():
        raise SystemExit('Implementation already archived; preserve the existing receipt.')
    names = subprocess.check_output(
        ['git', 'diff', '--name-only', '--diff-filter=ACMR', '23dfd4f', 'HEAD'],
        cwd=root, text=True).splitlines()
    sources = [root / name for name in names]
    sources += [Path(__file__).resolve(), root / 'artifacts/research-efficiency-round5/implementation-timing.jsonl']
    scratch.mkdir(parents=True, exist_ok=True)
    for source in sources:
        if not source.is_file():
            raise FileNotFoundError(source)
        target = scratch / source.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    store = CentralStore()
    archive = store.freeze_tree(scratch)
    manifest = read_json(store.resolve(archive['sha256']))
    readback = root / 'artifacts/research-efficiency-round5/implementation-readback'
    restored = store.restore_tree(archive['sha256'], readback)
    assert all(file_hash(readback / name) == row['sha256'] for name, row in manifest['files'].items())
    doc_paths = [root / 'docs/research-efficiency-round5-requirements.md',
                 root / 'reports/research-efficiency-round5/implementation-validation.md']
    documents = [{'title': p.read_text(encoding='utf-8').splitlines()[0].removeprefix('# '),
                  'purpose': 'Round5 implemented shared delivery rules and actual engineering validation; real lane acceptance remains separately judged.',
                  'lane': None, 'run_id': run, 'path': p.relative_to(root).as_posix(),
                  'sha256': file_hash(p), 'status': 'historical',
                  'retention_reason': 'Freeze implementation evidence before final acceptance integration.'} for p in doc_paths]
    body = {'run_id': run, 'lane': 'cross_lane', 'status': 'implementation_verified_acceptance_in_progress',
            'code_commit': '8d32021', 'snapshot_commit': commit, 'archive': archive,
            'tests': {'passed': 105, 'seconds': 96.63, 'scope': '14 affected test files'},
            'files_verified': restored['files'], 'documents': documents,
            'economic_acceptance_complete': False, 'production_changed': False,
            'clock': 'Still running; archived log is an intermediate snapshot.'}
    key = 'cross_lane/' + run
    revision = store.put('operational_review', key, body)
    assert store.get('operational_review', key, revision) == (body, revision)
    found = store.search_documents(run_id=run, limit=20)
    assert not found['truncated'] and all(any(row['sha256'] == d['sha256'] for row in found['matches']) for d in documents)
    write_json(receipt, {'record_key': key, 'revision': revision, 'archive': archive,
                        'snapshot_commit': commit, 'code_commit': '8d32021',
                        'files_verified': restored['files'], 'all_sha_equal': True,
                        'document_lookup': 'passed', 'economic_acceptance_complete': False})
    print({'files_verified': restored['files'], 'revision': revision, 'archive_sha256': archive['sha256']})


if __name__ == '__main__':
    main()
