"""按中央 SHA 恢复所需前驱研究原文，限定使用范围。"""
from pathlib import Path
import json
import shutil
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-83106ab18190477b91e5c172c35b33a3'
ART = ROOT / 'artifacts/research-sessions' / RUN
PREVIOUS = (
    (233, 'research-159ec417706143a3af219664fa9a9c41'),
    (232, 'research-725ec2dc664145598be516f7f71d94b5'),
    (231, 'research-b6236fd1897e41b797c8c23148980d9f'),
    (225, 'research-33a4760ad59d4a6aae66a38d947b3687'),
    (227, 'research-c2994209c37f41c9a99f1aba3e47c66f'),
    (228, 'research-d0cdf2d5405b44b0bc19731a2ddba6c7'),
    (229, 'research-a106f68803e04539a94e9e67f2021f95'),
    (230, 'research-0df4abb9548a4e4192b90a07c4f0f467'),
)
KEEP = {'AER233-01','AER233-03','AER233-05','AER227-03','AER232-01','AER232-02','AER232-04','AER232-05','AER231-01','AER231-03','AER225-01', 'AER225-02', 'AER225-04', 'AER227-04', 'AER228-02', 'AER228-04',
        'AER228-05', 'AER229-02', 'AER229-03', 'AER230-01', 'AER230-02',
        'AER230-03', 'AER230-04', 'AER230-05'}
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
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
                for index, query in enumerate(('AER233-03', 'AER231-01', 'same index ETF divergence', 'intraday range', 'bond duration'), 1)]
    write_json(ART / 'history-readback.json', {'searches': searches, 'rows': rows,
               'note': 'Selected completed originals recovered by central SHA; lexical search is bounded and does not prove novelty.'})
    print(json.dumps({'restored': len(rows), 'rounds': [x[0] for x in PREVIOUS]}, ensure_ascii=False))