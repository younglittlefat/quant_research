"""Fresh cash-demand aliases after source144 readiness; no formula or returns."""
from datetime import datetime, timezone
from pathlib import Path
import argparse, json, shutil, subprocess, sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError
from aer_dividend_history import occurrences

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-history-v54'
PREP = ROOT/'artifacts/aer-history-v54-preparation'
BEFORE = 'd1acad922a66d17b9833bd0d70e5d220f6543dc319b5e85e4857150c9d1a8665'
PARENT = '18e7b0d47b361217068a3741a7e36e2d968952aa'
QUERIES = ['dividend capture', 'cash yield', '分红偏好', '登记前', '派息需求', '收益偏好']


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); handoff = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and before['state']['lease'] is None
    assert not handoff['pending_trials'] and handoff['next_round'] == 211
    assert not OUT.exists() and not PREP.exists()
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    PREP.mkdir(); OUT.mkdir()
    write_json(PREP/'plan.json', {'queries': QUERIES, 'limit_per_query': 50,
        'max_exact_documents': 100, 'max_exact_raw_bytes': 64*1024**2,
        'before_sha256': BEFORE, 'git_parent': PARENT,
        'purpose': 'Search additional announced-cash demand aliases after source144 clears the exact required units and clocks, before selecting an economic hypothesis. Reopen exact hits and distinguish inherited failure-memory prose from actual definitions.',
        'limits': 'Lexical absence is not global novelty. No candidate formula, targets, returns, new provider requests, event-completeness or historical-first-vintage claim. Existing I84/I112 clean-return ranking and blackout definitions remain prior mechanisms, including failed I84 outcomes and missing I112 raw evidence.',
        'source144_ref': read_json(ROOT/'reports/aer-fund-div-early-review.json')['source_ref'],
        'source144_review_ref': read_json(ROOT/'reports/aer-fund-div-early-review.json')['review_ref'],
        'history53_ref': read_json(ROOT/'reports/aer-development-scenario-review.json')['central_body']['history_ref'],
        'history52_ref': read_json(ROOT/'reports/aer-dividend-history-review.json')['central_body']['history_ref'],
        'code_ref': {'path': str(Path(__file__)), 'sha256': file_hash(__file__)}})
    shutil.copyfile(__file__, PREP/Path(__file__).name)
    shutil.copyfile(ROOT/'tools/aer_dividend_history.py', PREP/'aer_dividend_history.py')
    write_json(OUT/'preparation-ref.json', s.freeze_tree(PREP))
    write_json(OUT/'lane-before.json', before); write_json(OUT/'handoff-before.json', handoff)
    summary = []
    for i, query in enumerate(QUERIES):
        assert l.status() == before
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search',
               '--lane', 'adaptive_etf_rotation', '--query', query, '--limit', '50']
        started = datetime.now(timezone.utc).isoformat()
        process = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (OUT/f'{i:02}-stdout.txt').write_bytes(process.stdout)
        (OUT/f'{i:02}-stderr.txt').write_bytes(process.stderr)
        write_json(OUT/f'{i:02}-process.json', {'query': query, 'command': cmd,
            'started_at': started, 'finished_at': datetime.now(timezone.utc).isoformat(),
            'returncode': process.returncode})
        assert process.returncode == 0
        body = json.loads(process.stdout.decode('utf-8-sig'))
        assert body['continuous']['ledger_sha256'] == BEFORE
        write_json(OUT/f'{i:02}-search.json', {'query': query, 'result': body})
        item = {'query': query, 'legacy_matches': len(body['legacy']['matches']),
            'continuous_matches': len(body['continuous']['matches']),
            'truncated': body['legacy']['results_truncated'],
            'external_scan': body['legacy']['external_scan']}
        summary.append(item)
        print(json.dumps({k: v for k, v in item.items() if k != 'external_scan'}, ensure_ascii=False), flush=True)
    assert l.status() == before
    write_json(OUT/'search-summary.json', {'queries': summary, 'central_unchanged': True, 'candidate_designed': False})


def exact():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = read_json(OUT/'lane-before.json')
    assert l.status() == before and not (OUT/'exact-review.json').exists()
    specs = {}; continuous = {}
    for path in sorted(OUT.glob('*-search.json')):
        data = read_json(path); query = data['query']; result = data['result']
        assert result['continuous']['ledger_sha256'] == BEFORE
        for match in result['legacy']['matches']:
            for evidence in match['evidence']:
                key = (match['run_id'], evidence['logical_name'], evidence['sha256'])
                specs.setdefault(key, set()).add(query)
        for match in result['continuous']['matches']:
            trial = before['state']['trials'][match['trial_id']]
            direction = before['state']['directions'][trial['direction_id']]
            assert trial['plan_hash'] == match['plan_hash']
            entry = continuous.setdefault(match['trial_id'], {'trial_id': match['trial_id'],
                'direction_id': trial['direction_id'], 'mechanism': direction['mechanism'],
                'experiment': trial.get('experiment'), 'queries': {}})
            entry['queries'][query] = occurrences({'mechanism': direction['mechanism'],
                'experiment': trial.get('experiment'), 'memory_application': trial.get('memory_application'),
                'finding': trial.get('outcome', {}).get('finding')}, query)
    assert len(specs) <= 100
    docs = []; size = 0
    for i, ((run, logical, expected_sha), queries) in enumerate(specs.items()):
        with s.connection() as connection, connection.cursor() as cursor:
            cursor.execute('SELECT content_json,content_text,object_uri,sha256 FROM research_artifact_document WHERE run_id=%s AND logical_name=%s', (run, logical))
            row = cursor.fetchone(); assert row is not None; connection.rollback()
        content, text, uri, sha = row; assert sha == expected_sha
        body = json.loads(content) if content else text
        metadata = {'run_id': run, 'logical_name': logical, 'sha256': sha, 'object_uri': uri,
                    'body': body, 'source': 'backtesting_mysql_exact_metadata'}
        write_json(OUT/f'exact-{i:03}-metadata.json', metadata)
        raw = None; gap = None
        try:
            path = s.resolve(sha)
            assert size + path.stat().st_size <= 64*1024**2
            raw = path.read_bytes(); size += len(raw)
            destination = OUT/f'exact-{i:03}-original.bin'; destination.write_bytes(raw)
            assert file_hash(destination) == sha
        except EvidenceError as exc:
            assert 'object is not registered' in str(exc); gap = str(exc)
        if body is None and raw is not None:
            decoded = raw.decode('utf-8-sig')
            try: body = json.loads(decoded)
            except json.JSONDecodeError: body = decoded
        docs.append({'index': i, 'run_id': run, 'logical_name': logical, 'sha256': sha,
            'raw_verified': raw is not None, 'raw_gap': gap, 'body_available': body is not None,
            'occurrences': {q: occurrences(body, q) for q in sorted(queries)}})
        print(json.dumps({'index': i, 'run_id': run, 'logical_name': logical,
            'raw_verified': raw is not None, 'body_available': body is not None}), flush=True)
    write_json(OUT/'exact-review.json', {'documents': docs, 'continuous': list(continuous.values()),
        'exact_documents': len(docs), 'raw_verified': sum(r['raw_verified'] for r in docs),
        'raw_bytes': size, 'global_novelty_proven': False, 'new_formula_or_returns': False})
    assert l.status() == before
    print(json.dumps({'exact_documents': len(docs), 'continuous_trials': len(continuous), 'central_unchanged': True}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['collect', 'exact'])
    {'collect': collect, 'exact': exact}[parser.parse_args().action]()
