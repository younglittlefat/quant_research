"""Restore retained source and bounded historical originals by exact NAS SHA."""
from pathlib import Path
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-dbb40c97f2bd47c9bcc902bb4f8ed928'
ART = ROOT / 'artifacts/research-sessions' / RUN
OUT = ART / 'restored-originals'
OUT.mkdir(parents=True, exist_ok=True)
STORE = CentralStore()
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
mandate = ledger.mandate(ledger.status()['state'])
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
old_runs = {
    'AER243-01': 'research-d3d9395c5cd140eb8cfba68941b49a0e',
    'AER243-02': 'research-d3d9395c5cd140eb8cfba68941b49a0e',
    'AER243-03': 'research-d3d9395c5cd140eb8cfba68941b49a0e',
    'AER243-04': 'research-d3d9395c5cd140eb8cfba68941b49a0e',
    'AER243-05': 'research-d3d9395c5cd140eb8cfba68941b49a0e',
    'AER243-07': 'research-d3d9395c5cd140eb8cfba68941b49a0e',
    'AER242-03': 'research-f6e78889d36b4f6d963e88e31f48b092',
    'AER241-01': 'research-a0fb832845a44cfcad8f14e8856aaf9e',
    'AER228-04': 'research-d0cdf2d5405b44b0bc19731a2ddba6c7',
    'AER218-03': 'research-29693e0b47e345f1996b9d23d489f48f',
    'AER233-05': 'research-159ec417706143a3af219664fa9a9c41',
    'AER234-03': 'research-83106ab18190477b91e5c172c35b33a3',
}
rows = []
for item, run in old_runs.items():
    for name in ('plan.md', 'review.md', 'result-reference.json'):
        path = ROOT / 'reports' / run / 'candidates' / item / name
        if not path.is_file():
            if item == 'AER243-04':
                continue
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
    assert file_hash(ROOT / row['git_ref']['path']) == row['sha256']
# A distinct lane's gap-risk result is a methodological near neighbor, not a commensurate AER account.
trend_path = ROOT / 'reports/research-c18881ebb6604d86b3753ae5305f2f46/candidates/gap_risk/review.md'
trend_digest = file_hash(trend_path)
trend_dest = OUT / 'TREND61-gap_risk' / 'review.md'
trend_dest.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(STORE.resolve(trend_digest), trend_dest)
assert file_hash(trend_dest) == trend_digest
rows.append({'item': 'TREND61-gap_risk', 'name': 'review.md', 'sha256': trend_digest,
             'git_ref': session.reference(trend_path), 'restored_path': str(trend_dest)})
searches = []
for path in sorted(ART.glob('search-*.json')):
    value = json.loads(path.read_text(encoding='utf-8-sig'))
    searches.append({'query': path.stem[7:], 'raw_ref': session.reference(path),
                     'coverage': value['legacy']['coverage'],
                     'results_truncated': value['legacy']['results_truncated'],
                     'eligible_scope_complete': value['legacy']['external_scan']['eligible_scope_complete']})
write_json(ART / 'history-readback.json', {
    'previous_completed': 'research-d3d9395c5cd140eb8cfba68941b49a0e',
    'central_searches': searches, 'originals': rows,
    'source_objects': {name: {'sha256': digest, 'path': str(OUT / name)} for name, digest in source_objects.items()},
    'frozen_AER243_parent_provider': session.reference(ROOT / 'tools/research/research-d3d9395c5cd140eb8cfba68941b49a0e/provider.py'),
    'frozen_AER243_07_provider': session.reference(ROOT / 'tools/research/research-d3d9395c5cd140eb8cfba68941b49a0e/provider_07.py'),
    'all_nas_verified': True,
    'limitation': 'Bounded lexical search and selected originals, not academic or full historical novelty proof.'})
print(json.dumps({'source_objects': len(source_objects), 'originals': len(rows),
                  'searches': len(searches), 'nas_verified': True}, ensure_ascii=False))
