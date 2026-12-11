"""Exact available Git evidence for prespecified AER236 history application."""
from pathlib import Path
import json
from quant_research.continuity import session
from quant_research.adapters.storage import write_json

ROOT = Path.cwd().resolve()
RUN = 'research-f639779ade4b4ff2b87f42f33ff0b9b3'
ART = ROOT / 'artifacts/research-sessions' / RUN
prefix = {
    'AER235-01': 'research-1583e8987c014d4fa4baabee11314095',
    'AER235-02-R2': 'research-1583e8987c014d4fa4baabee11314095',
    'AER235-04': 'research-1583e8987c014d4fa4baabee11314095',
    'AER234-01': 'research-83106ab18190477b91e5c172c35b33a3',
    'AER233-01': 'research-159ec417706143a3af219664fa9a9c41',
    'AER231-05': 'research-b6236fd1897e41b797c8c23148980d9f',
    'AER230-03': 'research-0df4abb9548a4e4192b90a07c4f0f467',
}
rows = []
for item, run in prefix.items():
    folder = ROOT / 'reports' / run / 'candidates' / item
    for name in ('plan.md', 'review.md'):
        path = folder / name
        assert path.is_file(), path
        rows.append({'item': item, 'run': run, 'name': name,
                     'ref': session.reference(path)})
for name in ('README.md', 'plan.md', 'historical-strong-references.md',
             'receipts/closeout-correction.md',
             'candidates/AER235-02/review-initial-failure.md',
             'candidates/AER235-02/partial-order-count-errata.md',
             'candidates/AER235-02-R1/review-zero-account-failure.md',
             'candidates/AER235-01/decision-addendum.md'):
    path = ROOT / 'reports' / prefix['AER235-01'] / name
    assert path.is_file(), path
    rows.append({'item': 'AER235-chain', 'run': prefix['AER235-01'],
                 'name': name, 'ref': session.reference(path)})
for i in range(1, 9):
    path = ART / ('search-%02d.json' % i)
    assert path.is_file(), path
    rows.append({'item': 'bounded-central-search', 'query_index': i,
                 'name': path.name, 'ref': session.reference(path)})
write_json(ART / 'history-readback.json', {
    'rows': rows,
    'coverage': 'Exact Git text and bounded central lexical search; no global novelty claim.',
    'last_completed': prefix['AER235-01'],
    'failure_chain': 'AER235-02 four-account failure, R1 zero-account blocked repair, R2 completed; original clock/corrections preserved.',
})
print(json.dumps({'historical_originals': len(rows), 'last_completed': prefix['AER235-01']},
                 ensure_ascii=False))

