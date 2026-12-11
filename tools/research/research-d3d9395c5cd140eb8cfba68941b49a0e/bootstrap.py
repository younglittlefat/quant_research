"""Restore bounded AER243 historical originals by NAS SHA, without prior worktree paths."""
from pathlib import Path
import hashlib
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-d3d9395c5cd140eb8cfba68941b49a0e'
ART = ROOT / 'artifacts/research-sessions' / RUN
OUT = ART / 'restored-originals'
OUT.mkdir(parents=True, exist_ok=True)
STORE = CentralStore()
L = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
mandate = L.mandate(L.status()['state'])
assert mandate['execution']['initial_cash'] == 50000
assert len(mandate['constraints']['assets']) == 44
write_json(ART / 'contract.json', mandate)

source_objects = {
    'return-library44.parquet': 'cb019d30cf9a8582987b08d3a7ee0308627c4af072757441b9a8cd492b91bfac',
    'observed-components44.parquet': '1ada2502dd0071ae730f3b787c806c43369646c3720de207fd7dc16e583edb9b',
    'quote-panel.parquet': '6d006e646eaf6f6740b8bf6e059a33c1d8c43332e4bcf0dc4e8389438c36d5fc',
    'prior-source-check.json': 'c35b17d5dc557b87a82168ede071f86b97ff0f1b6575a989cc702c4874406785',
    'prior-selected-sources.json': 'd7a21a60c9ed229588efaf97a3618f74236e40fb093c991a01b3bfe6910e896e',
    'prior-source-count-evidence.json': '3911ca13ad8db1bf88e1dca99aaa40402cbeebbf6568e3b18c659a1559b09f97',
}
prior_runs = {
    'AER242-01': 'research-f6e78889d36b4f6d963e88e31f48b092',
    'AER242-02': 'research-f6e78889d36b4f6d963e88e31f48b092',
    'AER242-03': 'research-f6e78889d36b4f6d963e88e31f48b092',
    'AER242-04': 'research-f6e78889d36b4f6d963e88e31f48b092',
    'AER242-05': 'research-f6e78889d36b4f6d963e88e31f48b092',
    'AER227-03': 'research-c2994209c37f41c9a99f1aba3e47c66f',
    'AER228-05': 'research-d0cdf2d5405b44b0bc19731a2ddba6c7',
    'AER241-01': 'research-a0fb832845a44cfcad8f14e8856aaf9e',
    'AER241-02': 'research-a0fb832845a44cfcad8f14e8856aaf9e',
    'AER241-03': 'research-a0fb832845a44cfcad8f14e8856aaf9e',
    'AER241-04': 'research-a0fb832845a44cfcad8f14e8856aaf9e',
    'AER241-05': 'research-a0fb832845a44cfcad8f14e8856aaf9e',
    'AER240-01': 'research-e49bca5b589040df93b7605390b0ad6f',
    'AER240-02': 'research-e49bca5b589040df93b7605390b0ad6f',
    'AER240-03': 'research-e49bca5b589040df93b7605390b0ad6f',
    'AER240-04': 'research-e49bca5b589040df93b7605390b0ad6f',
    'AER240-05': 'research-e49bca5b589040df93b7605390b0ad6f',
    'AER239-05': 'research-d7b0812e5f544f8b8b2f8082bfcf3264',
    'AER236-04': 'research-f639779ade4b4ff2b87f42f33ff0b9b3',
    'AER239-01': 'research-d7b0812e5f544f8b8b2f8082bfcf3264',
    'AER239-02': 'research-d7b0812e5f544f8b8b2f8082bfcf3264',
    'AER239-04': 'research-d7b0812e5f544f8b8b2f8082bfcf3264',
    'AER236-05': 'research-f639779ade4b4ff2b87f42f33ff0b9b3',
    'AER236-02': 'research-f639779ade4b4ff2b87f42f33ff0b9b3',
    'AER237-05': 'research-dc6221b552e145bcb3b42565746fb284',
    'AER236-03': 'research-f639779ade4b4ff2b87f42f33ff0b9b3',
    'AER235-04': 'research-1583e8987c014d4fa4baabee11314095',
    'AER238-03': 'research-030dcc16d5c24af19113c098cff714ab',
    'AER238-05': 'research-030dcc16d5c24af19113c098cff714ab',
    'AER238-01': 'research-030dcc16d5c24af19113c098cff714ab',
    'AER238-04': 'research-030dcc16d5c24af19113c098cff714ab',
    'AER237-01': 'research-dc6221b552e145bcb3b42565746fb284',
}
rows = []
for item, run in prior_runs.items():
    names = ('plan.md', 'review.md', 'result-reference.json')
    if item == 'AER239-02':
        names += ('correction.md',)
    for name in names:
        path = ROOT / 'reports' / run / 'candidates' / item / name
        if not path.is_file():
            raise FileNotFoundError(path)
        digest = file_hash(path)
        dest = OUT / item / name
        rows.append({'item': item, 'name': name, 'sha256': digest,
                     'git_ref': session.reference(path), 'restored_path': str(dest)})
refs = {**source_objects, **{f"{r['item']}/{r['name']}": r['sha256'] for r in rows}}
resolved = STORE.resolve_many(refs.values())
for name, digest in source_objects.items():
    dest = OUT / name
    shutil.copyfile(resolved[digest], dest)
    assert file_hash(dest) == digest
for row in rows:
    dest = Path(row['restored_path'])
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(resolved[row['sha256']], dest)
    assert file_hash(dest) == row['sha256']
    assert file_hash(ROOT / row['git_ref']['path']) == row['sha256'] if not Path(row['git_ref']['path']).is_absolute() else True
search_path = ART / 'history-search-0.json'
search = json.loads(search_path.read_text(encoding='utf-8')) if search_path.is_file() else None
summary = {'previous_completed': 'research-f6e78889d36b4f6d963e88e31f48b092',
           'central_search_query': 'AER242-02',
           'central_search_ref': session.reference(search_path) if search is not None else None,
           'central_search_scope': search['legacy']['coverage'] if search else None,
           'central_results_truncated': search['legacy']['results_truncated'] if search else None,
           'originals': rows,
           'source_objects': {name: {'sha256': digest, 'path': str(OUT / name)}
                              for name, digest in source_objects.items()},
           'source_scope': '44 return columns, 36 quoted carriers, prior 14 prechecked and 11 used in AER239; independent current check follows',
           'all_nas_verified': True,
           'limitations': 'Bounded lexical search and selected exact originals, not full-history novelty proof.'}
write_json(ART / 'history-readback.json', summary)
print(json.dumps({'source_objects': len(source_objects), 'historical_originals': len(rows),
                  'central_search_saved': bool(search), 'all_nas_verified': True}, ensure_ascii=False))
