"""NAS and fresh central acceptance of H67 exact capacity history."""
from copy import deepcopy
from pathlib import Path
import ast
import csv
import io
import json
import subprocess
import sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.adapters.storage_cli import search_continuous_trials
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError
from aer_capacity_history import ROOT, OUT as HISTORY, PREP, BEFORE, PARENT, QUERIES
from aer_capacity_history_application import NEXT, URLS

OUT = ROOT/'artifacts/aer-capacity-history-review-v1'; POST = ROOT/'artifacts/aer-capacity-history-post-v1'
KEY = 'adaptive_etf_rotation/industrial-capacity-history-v67'; REPORT = 'reports/aer-capacity-history-review.json'
PROJECT = ['tools/aer_capacity_history.py', 'tools/aer_capacity_history_application.py', 'tools/aer_capacity_history_review.py',
    'reports/aer-capacity-history-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status()
    assert before == read_json(HISTORY/'lane-before.json') and before['sha256'] == BEFORE and git('rev-parse', 'HEAD') == PARENT
    h = l.handoff(compact=True); assert h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 216
    assert not OUT.exists() and not (HISTORY/'artifact_bundle.json').exists()
    history = s.freeze_tree(HISTORY); objects = {}; references = []
    def check(p, obj):
        assert file_hash(p) == obj['sha256']
        if 'byte_size' in obj: assert p.stat().st_size == obj['byte_size']
        raw = s.resolve(obj['sha256']); assert raw.read_bytes() == p.read_bytes()
        objects[obj['sha256']] = p.stat().st_size; references.append(obj['sha256'])
    for folder, obj in [(HISTORY, history), (PREP, read_json(HISTORY/'preparation-ref.json'))]:
        for name, item in read_json(s.resolve(obj['sha256']))['files'].items(): check(folder/name, item)
    app = read_json(HISTORY/'history-application.json'); full = read_json(HISTORY/'full-continuous-recall.json')
    assert app['ledger_sha256_before'] == BEFORE and app['next_action'] == NEXT and not app['source_ready_for_development'] and not app['candidate_designed']
    assert app['new_plans'] == app['new_attempts'] == app['new_accounts'] == app['new_formal_source_GETs'] == 0
    assert file_hash(ROOT/'tools/aer_capacity_history.py') == read_json(PREP/'plan.json')['driver_ref']['sha256']
    assert file_hash(ROOT/'tools/aer_capacity_history_application.py') == file_hash(HISTORY/'application-driver.py')
    assert len(before['state']['trials']) == full['all_trials_scanned'] == 165 and full['rows'] == []
    legacy_runs = set(); legacy_pairs = set()
    for i, query in enumerate(QUERIES):
        data = read_json(HISTORY/f'{i:02}-search.json'); result = data['result']; process = read_json(HISTORY/f'{i:02}-process.json')
        assert process['returncode'] == 0 and process['query'] == data['query'] == query
        assert json.loads((HISTORY/f'{i:02}-stdout.txt').read_text(encoding='utf-8-sig')) == result
        assert not result['current'] and not result['legacy']['results_truncated'] and len(result['legacy']['external_scan']['skipped_documents']) == 10
        assert search_continuous_trials(before, query=query, limit=50) == result['continuous'] and not result['continuous']['matches']
        for tid, trial in before['state']['trials'].items():
            fields = {k: trial.get(k) for k in ['experiment', 'expected', 'falsifier', 'memory_application', 'outcome']}
            fields.update(trial_id=tid, direction=before['state']['directions'][trial['direction_id']], reflection=trial.get('reflection') or {}, reflections=trial.get('reflections', []))
            assert query.casefold() not in json.dumps(fields, ensure_ascii=False).casefold()
        for hit in result['legacy']['matches']: legacy_runs.add(hit['run_id']); legacy_pairs.add((query, hit['run_id']))
    assert len(legacy_runs) == 7 and len(legacy_pairs) == 11
    exact = read_json(HISTORY/'exact-review.json'); assert exact['exact_documents'] == 12 and exact['raw_verified'] == 1
    hashes = set(); missing = set()
    with s.connection() as connection, connection.cursor() as cursor:
        for item in exact['documents']:
            meta = read_json(HISTORY/f"exact-{item['index']:03}-metadata.json")
            cursor.execute('SELECT content_json,content_text,object_uri,sha256 FROM research_artifact_document WHERE run_id=%s AND logical_name=%s', (item['run_id'], item['logical_name']))
            row = cursor.fetchone(); assert row and row[3] == item['sha256'] == meta['sha256'] and row[2] == meta['object_uri']
            assert (json.loads(row[0]) if row[0] else row[1]) == meta['body']; hashes.add(item['sha256'])
            if item['raw_verified']: check(HISTORY/f"exact-{item['index']:03}-original.bin", {'sha256': item['sha256']})
            else: missing.add(item['sha256']); assert item['raw_gap'] and item['body_available']
        connection.rollback()
    assert len(hashes) == 8 and len(missing) == 7
    for sha in missing:
        try: s.resolve(sha)
        except EvidenceError as exc: assert 'object is not registered' in str(exc)
        else: raise AssertionError('Original registration changed; reassess the gap before publishing')
    legacy = read_json(HISTORY/'legacy-application.json')
    for row in legacy['contracts']:
        meta = read_json(HISTORY/f"exact-{row['index']:03}-metadata.json")
        assert row['items'] == [r for r in meta['body']['items'] if r['item_id'] in ['I158-B02', 'I158-B03']]
        assert row['stage'] == meta['body']['stage'] and row['sha256'] == meta['sha256']
    cards = list(csv.DictReader(io.StringIO((HISTORY/'exact-002-original.bin').read_text(encoding='utf-8-sig'))))
    assert legacy['cards'] == [r for r in cards if r['item_id'] in ['I158-B02', 'I158-B03']]
    assert legacy['cards'][0]['expert_economic_label'] == 'return_for_risk_tradeoff' and legacy['cards'][1]['expert_economic_label'] == 'negative_or_no_payoff'
    for row in legacy['microstructure']:
        body = read_json(HISTORY/f"exact-{row['index']:03}-metadata.json")['body']
        assert row['definition'] == {k: body.get(k) for k in row['definition']}
    assert legacy['microstructure'][2]['definition']['primary_5bps_scenario']['same_risk_candidate_count'] == 0
    copied = read_json(HISTORY/'source-recall/copy-receipt.json'); assert copied['members'] == 11
    for row in copied['rows']:
        parent = read_json(s.resolve(row['source_bundle']['sha256']))['files']; assert parent[row['member']] == row['ref']
        check(HISTORY/row['destination'], row['ref'])
    assert copied['bytes'] == app['source_recall_bytes'] == sum(r['ref']['byte_size'] for r in copied['rows']) == 117637
    source = HISTORY/'source-recall'
    for label, tid in [('A212', 'AER-HYDRO-THERMAL-DEVELOPMENT-149'), ('A215', 'AER-HOUSEHOLD-BUDGET-DEVELOPMENT-165')]:
        assert read_json(source/label/'experiment.json') == before['state']['trials'][tid]['experiment']
        assert read_json(source/label/'result.json') == before['state']['trials'][tid]['outcome']['finding']
    assert read_json(source/'A212/result.json')['target_activity']['thermal_only']['interventions'] == 6
    assert read_json(source/'A200/result.json')['target_activity']['raw_delivery']['interventions'] == 2
    assert all(not g['passed'] for g in read_json(source/'A215/result.json')['gates'].values())
    q = read_json(source/'Source164/input-qualification.json'); m = read_json(source/'Source164/market-validation.json')
    assert q['actual_formation_dates'] == 1222 and q['base_target_cells_equal'] == 53768 and q['captured_version_usable_days'] == 0
    assert len(m['permission_receipts']) == 9 and all(r['status'] == 'verified' and r['points'] <= 8000 for r in m['permission_receipts'])
    f = read_json(source/'Source34/result.json')['legacy_source_conflict']; assert f['rnd_formation_coverage'] == 0.1877551020408163 and f['required_rnd_coverage'] == .75 and len(f['item_blocked']) == 10
    web = read_json(HISTORY/'web-discovery.json'); assert web['observed_urls_for_source_only_followup'] == URLS and len(web['search_queries']) == 6
    text = '\n'.join((HISTORY/name).read_text(encoding='utf-8') for name in ['web-search-01.json', 'web-search-02.json', 'web-open-01.json', 'web-open-02.json'])
    for row in URLS: assert row['url'] in text
    for phrase in ['未经季节调整', '不宜将不同行业', '2025/03/20', '规模以上工业企业11万家左右']: assert phrase in text
    assert web['not_a_source_byte_capture'] and not web['source_ready_for_development']
    assert l.status() == before; OUT.mkdir()
    proof = {'history_ref': history, 'preparation_ref': read_json(HISTORY/'preparation-ref.json'), 'NAS_references_verified': len(references),
        'unique_NAS_objects': len(objects), 'NAS_unique_bytes': sum(objects.values()), 'queries': 8, 'current_memory_matches': 0,
        'exact_metadata_documents': 12, 'unique_legacy_runs': 7, 'legacy_query_run_pairs': 11, 'unique_document_hashes': 8,
        'raw_originals_verified': 1, 'raw_originals_unregistered_references': 11, 'raw_originals_unregistered_unique': 7,
        'full_current_trials_scanned': 165, 'full_current_matches': 0, 'source_recall_members': 11, 'source_recall_bytes': 117637,
        'web_search_queries': 6, 'observed_source_followup_URLs': 5, 'web_is_not_formal_source_capture': True,
        'source_ready_for_development': False, 'candidate_designed': False, 'new_accounts': 0, 'new_plans': 0, 'new_attempts': 0,
        'new_formal_source_GETs': 0, 'budget_unchanged': True, 'exact_I158_and_trading_capacity_failures_preserved': True,
        'CSV_readonly_inspection_mistake_and_correction_preserved': True, 'next_action': NEXT}
    write_json(OUT/'readback.json', proof); write_json(OUT/'lane-before-audit.json', before); write_json(OUT/'NAS-objects.json', {'references': references, 'objects': objects})
    print(json.dumps({k: v for k, v in proof.items() if k != 'next_action'}, ensure_ascii=False), flush=True)


def publish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = read_json(OUT/'lane-before-audit.json')
    assert l.status() == before; proof = read_json(OUT/'readback.json'); app = read_json(HISTORY/'history-application.json')
    for name in PROJECT:
        data = (ROOT/name).read_bytes(); text = data.decode('utf-8-sig'); assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
        dest = OUT/'project'/name; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(data)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True); bundle = s.freeze_tree(OUT)
    for name, obj in read_json(s.resolve(bundle['sha256']))['files'].items(): assert (OUT/name).read_bytes() == s.resolve(obj['sha256']).read_bytes()
    body = {**app, 'category': 'administrative_history_review', 'history_ref': proof['history_ref'], 'review_ref': bundle, 'readback': proof, 'git_parent': PARENT}
    revision = s.seed('history_review', KEY, body); assert s.get('history_review', KEY) == (body, revision)
    l.decide({'mode': 'broad_search', 'reason': app['finding'], 'next_action': NEXT, 'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle, proof['history_ref']]})
    after = l.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    for x in (a, b):
        for k in ['mode', 'next_reason', 'next_action', 'resume_condition', 'notifications']: x.pop(k, None)
    assert a == b
    report = {'central_body': body, 'history_review_key': KEY, 'history_review_revision': revision, 'history_ref': proof['history_ref'],
        'review_ref': bundle, 'ledger_sha256': after['sha256'], 'readback': proof, 'handoff': l.handoff(compact=True)}
    write_json(ROOT/REPORT, report); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'history_ref': proof['history_ref'], 'review_ref': bundle, 'ledger_sha256': after['sha256']}), flush=True)


def post():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); report = read_json(ROOT/REPORT)
    assert l.status()['sha256'] == report['ledger_sha256'] and s.get('history_review', KEY) == (report['central_body'], report['history_review_revision'])
    assert not git('status', '--porcelain') and git('rev-parse', 'HEAD^') == PARENT
    assert set(git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()) == set(PROJECT+[REPORT])
    members = read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name) == members['project/'+name]['sha256']
    h = l.handoff(compact=True); assert h['next_round'] == 216 and h['lease'] is None and not h['pending_trials'] and h['plan_allocation'] == {'engineering': 140, 'research': 25}
    assert not POST.exists(); POST.mkdir(); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    proof = {'git_head': git('rev-parse', 'HEAD'), 'parent': PARENT, 'ledger_sha256': report['ledger_sha256'],
        'git_clean': True, 'project_hashes_match': True, 'report_ref': obj, 'handoff': h}
    write_json(POST/'validation.json', proof); bundle = s.freeze_tree(POST)
    print(json.dumps({'post_ref': bundle, 'git_head': proof['git_head'], 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'audit': audit, 'publish': publish, 'post': post}[sys.argv[1]]()
