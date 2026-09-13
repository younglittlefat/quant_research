"""Recover the registered trend history without generating new strategy returns."""
from pathlib import Path
import json
import subprocess
import sys
import time

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
TRIAL = 'TREND-HISTORY-INVENTORY-23'
DIRECTION = 'trend-historical-capital-coverage-inventory'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def records(cursor, sql, values=()):
    cursor.execute(sql, values)
    columns = [item[0] for item in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    require(state['lease'] is None and TRIAL not in state['trials'], 'inspect existing inventory; no duplicate attempt')
    mandate = ledger.mandate(state)
    history = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search',
        '--lane', 'trend_following', '--query', 'capital', '--limit', '5'],
        capture_output=True, text=True, encoding='utf-8', check=True, cwd=ROOT)
    write_json(OUT / 'inventory-history-search.json', json.loads(history.stdout))
    ledger.direction({'direction_id': DIRECTION,
        'mechanism': 'Historical definition and capital comparability coverage audit',
        'difference': 'Read all registered trend run identities, original capital and preserved failure evidence before selecting historical replay definitions.',
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available',
        'first_falsifier': 'Missing historical identity, source or body is recorded as unresolved, never as an unpromising strategy or new return.',
        'priority_reason': 'The user requested all promising historical strategies; bounded keyword results cannot establish inventory coverage.',
        'memory_query': 'capital', 'memory_application': 'Preserve iter1-42, old capital, accounting corrections and unknown history. Repeated references and engineering runs are not distinct strategies.',
        'history_refs': [ref(OUT / 'inventory-history-search.json')]})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Recover the whole registered historical catalog before freezing replay coverage.',
        'next_action': 'Read authoritative catalog and candidate facts, archive the exact inventory, then review eligibility and definition recovery.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2020-08-13', 'end': '2026-09-08'},
        'diagnostic_code_ref': ref(__file__),
        'diagnostic_question': 'Which registered historical definitions, original execution contracts and failure documents exist for the user-requested100000-CNY campaign?',
        'data_refs': [mandate['requirements_ref'], ref(OUT / 'inventory-history-search.json')],
        'resources': {'seconds': 900., 'data_calls': 0, 'storage_bytes': 134217728},
        'expected': 'The historical registry contains preparation, duplicate references and recoverable candidate definitions with heterogeneous native capital.',
        'falsifier': 'Catalog or content recovery errors prevent a complete registered-history claim; no candidate return is computed in this step.',
        'memory_application': 'No history reset, no new alpha experiment and no inference that a partial normalization is a comparable ranking.'})
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=1200)
    root = OUT / TRIAL / lease['token']
    root.mkdir(parents=True)
    started = time.perf_counter()
    try:
        with ledger.store.connection() as con, con.cursor() as c:
            c.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
            runs = records(c, "SELECT r.run_id,r.run_type,r.title,r.status,r.source_path,r.code_commit,r.metadata_json,"
                "k.normalization_status,k.comparability_cohort_id,k.contract_json FROM research_artifact_run r "
                "LEFT JOIN research_result_run_contract k ON k.run_id=r.run_id WHERE r.strategy_family=%s ORDER BY r.run_id", ('trend_following',))
            documents = records(c, "SELECT d.run_id,d.logical_name,d.content_format,d.sha256,d.byte_size,d.row_count "
                "FROM research_artifact_document d JOIN research_artifact_run r ON r.run_id=d.run_id "
                "WHERE r.strategy_family=%s ORDER BY d.run_id,d.logical_name", ('trend_following',))
            items = records(c, "SELECT i.run_id,i.item_id,i.method_id,i.role,i.display_name,i.params_json,i.source_document,i.metadata_json "
                "FROM research_result_item i JOIN research_artifact_run r ON r.run_id=i.run_id "
                "WHERE r.strategy_family=%s ORDER BY i.run_id,i.item_id", ('trend_following',))
            metrics = records(c, "SELECT m.run_id,m.item_id,m.window_id,m.metric_name,m.metric_value,m.metric_text,m.metric_unit,"
                "m.source_document,m.source_metric_name,m.normalization_status FROM research_result_metric m "
                "JOIN research_artifact_run r ON r.run_id=m.run_id WHERE r.strategy_family=%s "
                "AND m.window_id IN ('_full','full_supported') ORDER BY m.run_id,m.item_id,m.window_id,m.metric_name", ('trend_following',))
            names = ['summary.json', 'research_item_contracts.json', 'corrected_reference_contract.json',
                     'execution_contract.json', 'research_retrospective_memo.md', 'agent_review.md', 'self_evolution_summary.json']
            texts = records(c, "SELECT d.run_id,d.logical_name,d.content_json,d.content_text,d.object_uri,d.sha256 "
                "FROM research_artifact_document d JOIN research_artifact_run r ON r.run_id=d.run_id WHERE r.strategy_family=%s "
                "AND d.logical_name IN (" + ','.join(['%s'] * len(names)) + ") ORDER BY d.run_id,d.logical_name", ('trend_following', *names))
        for name, value in [('registered-runs', runs), ('document-catalog', documents), ('items', items), ('full-metrics', metrics)]:
            write_json(root / (name + '.json'), value)
        recovered = []
        for row in texts:
            filename = root / 'documents' / row['run_id'] / row['logical_name']
            envelope = {'run_id': row['run_id'], 'logical_name': row['logical_name'], 'source_sha256': row['sha256'], 'source': 'backtesting_mysql'}
            if row['content_json'] is not None:
                envelope['body'] = json.loads(row['content_json'])
            elif row['content_text'] is not None:
                envelope['body'] = row['content_text']
            else:
                path = ledger.store.resolve(row['sha256'])
                envelope['source'] = 'central_archive'
                envelope['body'] = path.read_text(encoding='utf-8-sig')
                if row['logical_name'].endswith('.json'):
                    envelope['body'] = json.loads(envelope['body'])
            write_json(filename.with_name(filename.name + '.envelope.json'), envelope)
            recovered.append({'run_id': row['run_id'], 'logical_name': row['logical_name'], 'source_sha256': row['sha256']})
        memory, revision = ledger.store.get('memory', 'published')
        write_json(root / 'published-trend-memory.json', {'revision': revision, 'decisions': [d for d in memory['decisions'] if d['lane'] == 'trend_following']})
        finding = {'registered_runs': len(runs), 'document_identities': len(documents), 'normalized_items': len(items),
            'historical_full_metric_rows': len(metrics), 'documents_recovered': len(recovered),
            'candidate_role_rows': sum(i['role'] == 'candidate' for i in items),
            'coverage': 'All currently registered trend runs and selected original decision/contract texts; unregistered history remains unknown. Candidate role rows include repeats and require definition review.',
            'new_candidate_returns_computed': 0}
        write_json(root / 'summary.json', finding)
        bundle = ledger.store.freeze_tree(root)
        ledger.finish(lease['token'], outcome={'finding': finding, 'evidence_refs': [bundle, ref(root / 'summary.json')]},
            usage={'seconds': time.perf_counter() - started, 'data_calls': 0, 'storage_bytes': sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'observed': f"Recovered {len(runs)} registered runs and {len(recovered)} original decision/contract documents without new returns.",
                'explanation': 'Native capital, source horizons, return engines and reference roles differ. The recovered catalog enables explicit eligibility and deduplication rather than assuming all older work used10000CNY.',
                'next_action': 'Review each historical family, freeze potential/duplicate/inapplicable decisions, and admit sources plus execution for selected100000-CNY definitions.',
                'memory_application': 'Retain every old identity and correction. Registry coverage is not proof of complete unknown legacy attempts or of current source readiness.',
                'failure_boundary': 'No strategy effectiveness or executable100000-CNY ranking is established by this inventory.',
                'learning_refs': [ref(root / 'summary.json')]})
        write_json(OUT / 'inventory-latest.json', {'root': str(root), 'finding': finding, 'bundle': bundle})
        print(json.dumps(finding), flush=True)
    except BaseException as exc:
        write_json(root / 'failure.json', {'type': type(exc).__name__, 'reason': str(exc)})
        ledger.store.freeze_tree(root)
        if ledger.status()['state']['lease']:
            ledger.fail(lease['token'], kind='implementation', reason=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    main()
