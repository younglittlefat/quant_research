"""Summarize bounded central searches and verify frozen historical provider bytes."""
from pathlib import Path
import json

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-e49bca5b589040df93b7605390b0ad6f'
ART = ROOT / 'artifacts/research-sessions' / RUN
history = read_json(ART / 'history-readback.json')
queries = ('AER239-04', 'AER239-02', 'AER236-05', 'AER236-03', 'AER235-04', 'AER238-05')
rows = []
for query in queries:
    path = ART / ('history-search-' + query + '.json')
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
path = ROOT / 'tools/research/research-d7b0812e5f544f8b8b2f8082bfcf3264/provider_v2.py'
sha = '5937fdd12c972467ff64eb11020441837db031014416bb373ae451c2e104c471'
assert file_hash(path) == sha
assert file_hash(CentralStore().resolve(sha)) == sha
history['central_searches'] = rows
history['frozen_AER239_parent_provider'] = {'path': str(path), 'sha256': sha,
    'use': 'AER239-04 and corrected AER239-02 controls, reexecuted on current retained source.'}
history['limitations'] = 'Central searches are bounded lexical queries with incomplete external legacy scope; exact plan/review/correction bytes were restored from NAS. No full-history novelty assertion.'
write_json(ART / 'history-readback.json', history)
print(json.dumps({'queries': len(rows), 'originals': len(history['originals']),
                  'exact_parent_provider_nas_verified': True,
                  'truncated': [r['query'] for r in rows if r['results_truncated']]}, ensure_ascii=False))
