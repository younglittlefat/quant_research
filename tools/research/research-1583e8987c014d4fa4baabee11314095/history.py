"""Restore selected exact historical originals from the central SHA archive."""
from pathlib import Path
import json
import shutil

from quant_research.adapters.storage import write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-1583e8987c014d4fa4baabee11314095'
ART = ROOT / 'artifacts/research-sessions' / RUN
PREVIOUS = (
    (234, 'research-83106ab18190477b91e5c172c35b33a3'),
    (233, 'research-159ec417706143a3af219664fa9a9c41'),
    (232, 'research-725ec2dc664145598be516f7f71d94b5'),
    (231, 'research-b6236fd1897e41b797c8c23148980d9f'),
    (230, 'research-0df4abb9548a4e4192b90a07c4f0f467'),
    (227, 'research-c2994209c37f41c9a99f1aba3e47c66f'),
    (225, 'research-33a4760ad59d4a6aae66a38d947b3687'),
)
KEEP = {
    'AER234-03', 'AER234-04', 'AER234-05', 'AER233-05',
    'AER232-02', 'AER232-04', 'AER231-05', 'AER230-03',
    'AER227-04', 'AER225-02',
}
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
with session.session_scope(ledger) as timer, timer.stage('central_history_original_readback'):
    rows = []
    for number, run_id in PREVIOUS:
        record, _ = ledger.store.get('research_session', ledger.central_lane + '/' + run_id)
        assert record['status'] == 'completed' and record['round_number'] == number
        original = record['closeout_ref']
        close = json.loads(ledger.store.resolve(original['sha256']).read_text(encoding='utf-8'))
        refs = [('closeout.json', original)]
        for document in close['documents']:
            name = document['path'].replace('\\', '/')
            if not name.endswith(('/README.md', '/plan.md', '/review.md')):
                continue
            if '/candidates/' in name and not any('/' + item + '/' in name for item in KEEP):
                continue
            refs.append((name.replace('/', '__'), {'path': name, 'sha256': document['sha256']}))
        for name, source in refs:
            destination = ART / 'history-originals' / f'AER{number}' / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ledger.store.resolve(source['sha256']), destination)
            assert file_hash(destination) == source['sha256']
            rows.append({'round': number, 'name': name, 'original': source,
                         'restored': session.reference(destination)})
    searches = [
        {'query': query, 'ref': session.reference(ART / f'search-{index:02d}.json')}
        for index, query in enumerate(
            ('AER234-04', 'AER232-04', 'equity bond correlation',
             'cross sector dispersion', 'gold bond hedge'), 1)
    ]
    write_json(ART / 'history-readback.json', {
        'searches': searches, 'rows': rows,
        'note': 'Selected completed originals recovered by central SHA; lexical search bounded, never proof of novelty.',
    })
    print(json.dumps({'restored': len(rows), 'rounds': [x[0] for x in PREVIOUS]}, ensure_ascii=False))