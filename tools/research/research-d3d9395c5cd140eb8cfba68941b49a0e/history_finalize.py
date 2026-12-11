"""Summarize bounded central searches and verify the exact AER242 parent provider."""
from pathlib import Path
import json

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-d3d9395c5cd140eb8cfba68941b49a0e'
ART = ROOT / 'artifacts/research-sessions' / RUN
history = read_json(ART / 'history-readback.json')
queries = ('AER242-02', 'AER242-03', '风格债券组合', '成交额价量背离',
           '隔夜日内', '行业回撤修复')
rows = []
for index, query in enumerate(queries):
    path = ART / ('history-search-' + str(index) + '.json')
    result = json.loads(path.read_text(encoding='utf-8'))
    matches = result['continuous']['matches']
    rows.append({'query': query, 'raw_ref': session.reference(path),
                 'continuous_trial_ids': [x['trial_id'] for x in matches if query in x['trial_id']],
                 'document_refs': [{'path': x['path'], 'sha256': x['sha256']}
                                   for x in result['documents']['matches']],
                 'legacy_match_count': len(result['legacy']['matches']),
                 'legacy_coverage': result['legacy']['coverage'],
                 'legacy_scope_complete': result['legacy']['external_scan']['eligible_scope_complete'],
                 'results_truncated': result['legacy']['results_truncated']})
path = ROOT / 'tools/research/research-f6e78889d36b4f6d963e88e31f48b092/provider.py'
sha = file_hash(path)
assert file_hash(CentralStore().resolve(sha)) == sha
history['central_searches'] = rows
history['frozen_AER242_parent_provider'] = {'path': str(path), 'sha256': sha,
    'use': 'Exact AER242-02 and AER242-03 controls; same-source targets reexecuted before account returns.'}
history['limitations'] = ('Central searches are bounded lexical queries with incomplete external legacy scope; '
                          'exact plan/review/correction bytes were restored from NAS. No full-history novelty assertion.')
write_json(ART / 'history-readback.json', history)
print(json.dumps({'queries': len(rows), 'originals': len(history['originals']),
                  'exact_parent_provider_nas_verified': True,
                  'truncated': [r['query'] for r in rows if r['results_truncated']]}, ensure_ascii=False))