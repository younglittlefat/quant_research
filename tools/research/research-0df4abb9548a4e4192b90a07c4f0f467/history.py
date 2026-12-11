"""Restore selected completed AER originals by central SHA before freezing AER230."""
from pathlib import Path
import json
import shutil
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-0df4abb9548a4e4192b90a07c4f0f467'
ART = ROOT / 'artifacts/research-sessions' / RUN
LANE = 'adaptive_etf_rotation'
PREVIOUS = [
    (225, 'research-33a4760ad59d4a6aae66a38d947b3687'),
    (226, 'research-3ca2a28961a14363ab020bab0fbc892d'),
    (228, 'research-d0cdf2d5405b44b0bc19731a2ddba6c7'),
    (229, 'research-a106f68803e04539a94e9e67f2021f95'),
]
KEEP = {'AER225-04', 'AER226-05', 'AER228-04', 'AER228-05',
        'AER229-01', 'AER229-02', 'AER229-03', 'AER229-04', 'AER229-05'}
ledger = MySQLResearchLedger(LANE, workspace=ROOT)
with session.session_scope(ledger) as timer, timer.stage('central_history_original_readback'):
    rows = []
    for number, run_id in PREVIOUS:
        record, _ = ledger.store.get('research_session', ledger.central_lane + '/' + run_id)
        assert record['status'] == 'completed' and record['round_number'] == number
        original = record['closeout_ref']
        close = read_json(ledger.store.resolve(original['sha256']))
        refs = [('closeout.json', original)]
        for document in close['documents']:
            source_name = document['path'].replace('\\', '/')
            if not source_name.endswith(('/README.md', '/plan.md', '/review.md')):
                continue
            if '/candidates/' in source_name and not any('/' + item + '/' in source_name for item in KEEP):
                continue
            refs.append((source_name.replace('/', '__'),
                         {'path': source_name, 'sha256': document['sha256']}))
        for name, source in refs:
            destination = ART / 'history-originals' / f'AER{number}' / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ledger.store.resolve(source['sha256']), destination)
            assert file_hash(destination) == source['sha256']
            rows.append({'round': number, 'name': name, 'original': source,
                         'restored': session.reference(destination)})
    searches = [{'query': query, 'ref': session.reference(ART / f'search-{index:02d}.json')}
                for index, query in enumerate(('债券久期', '黄金 现金', '医疗 消费',
                                               '银行 半导体', '511010', '512660', '159980'))]
    write_json(ART / 'history-readback.json', {'searches': searches, 'rows': rows,
               'note': 'Selected exact completed report originals recovered by central SHA; searches are bounded lexical evidence, not proof of historical novelty.'})
    print(json.dumps({'restored': len(rows), 'rounds': [x[0] for x in PREVIOUS]}, ensure_ascii=False))
