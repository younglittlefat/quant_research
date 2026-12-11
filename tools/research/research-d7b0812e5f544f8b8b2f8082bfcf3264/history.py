"""Bind bounded central history and exact old originals before AER239 freeze."""
from pathlib import Path
import json
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-d7b0812e5f544f8b8b2f8082bfcf3264'
ART = ROOT / 'artifacts/research-sessions' / RUN
PREVIOUS = 'research-030dcc16d5c24af19113c098cff714ab'
RUNS = {
    'AER238-01': PREVIOUS, 'AER238-04': PREVIOUS,
    'AER238-03': PREVIOUS, 'AER238-05': PREVIOUS,
    'AER237-01': 'research-dc6221b552e145bcb3b42565746fb284',
    'AER236-03': 'research-f639779ade4b4ff2b87f42f33ff0b9b3',
    'AER233-02': 'research-159ec417706143a3af219664fa9a9c41',
    'AER233-04': 'research-159ec417706143a3af219664fa9a9c41',
    'AER234-03': 'research-83106ab18190477b91e5c172c35b33a3',
    'AER236-02': 'research-f639779ade4b4ff2b87f42f33ff0b9b3',
    'AER231-04': 'research-b6236fd1897e41b797c8c23148980d9f',
}
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
search_path = ART / 'history-search-aer238-01.json'
search = read_json(search_path)
assert search['continuity_context']['next_round'] >= 240
assert any(x['trial_id'].startswith('AER238-') for x in search['continuous']['matches'])
central_docs = {x['path']: x['sha256'] for x in search['documents']['matches']}
rows = []
readback = []
for item, run in RUNS.items():
    folder = ROOT / 'reports' / run / 'candidates' / item
    for name in ('plan.md', 'review.md', 'result-reference.json'):
        path = folder / name
        assert path.is_file(), path
        reference = session.reference(path)
        rel = path.relative_to(ROOT).as_posix()
        if rel in central_docs:
            assert reference['sha256'] == central_docs[rel]
        resolved = ledger.store.resolve(reference['sha256'])
        assert file_hash(Path(resolved)) == reference['sha256']
        rows.append({'item': item, 'name': name, 'ref': reference})
        readback.append({'item': item, 'name': name, 'sha256': reference['sha256'],
                         'resolved': str(resolved)})
for name in ('README.md', 'plan.md'):
    path = ROOT / 'reports' / PREVIOUS / name
    reference = session.reference(path)
    assert file_hash(Path(ledger.store.resolve(reference['sha256']))) == reference['sha256']
    rows.append({'item': 'AER238-whole', 'name': name, 'ref': reference})
summary_path = ART / 'history-search-summary.json'
write_json(summary_path, {
    'query': 'AER238-01', 'raw_ref': session.reference(search_path),
    'documents': search['documents']['matches'],
    'continuous_trial_ids': [x['trial_id'] for x in search['continuous']['matches']],
    'legacy_coverage': search['legacy']['coverage'],
    'eligible_scope_complete': search['legacy']['external_scan']['eligible_scope_complete'],
    'results_truncated': search['legacy']['results_truncated'],
})
rows.append({'item': 'bounded-central-search', 'name': 'AER238-01',
             'ref': session.reference(summary_path)})
write_json(ART / 'history-readback.json', {
    'rows': rows, 'last_completed': PREVIOUS, 'nas_verified': readback,
    'search_scope': search['legacy']['coverage'],
    'eligible_scope_complete': search['legacy']['external_scan']['eligible_scope_complete'],
    'coverage': 'Bounded lexical AER238-01 central search, exact Git originals and NAS SHA reads; no all-history novelty claim.',
    'timing': 'Historical plans, reviews and NAS originals read before AER239 candidate target or return inspection.',
})
print(json.dumps({'originals': len(rows), 'nas_reads': len(readback),
                  'previous_run': PREVIOUS}, ensure_ascii=False))