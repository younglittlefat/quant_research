"""Source166: five observed industrial-capacity originals, no strategy design."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
import json
import shutil
import subprocess
import sys
import time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_survey_source import inspect as inspect_tables

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-capacity-source-v1'; PREP = ROOT/'artifacts/aer-capacity-source-preparation-v1'; HISTORY = ROOT/'artifacts/aer-history-v67'
BEFORE = '33aa0266897c77024d8534f556f769f7390a97c634f4db0c2a9372d2c79daa49'
PARENT = '43aa2ac6e5cc36840126cae07be78c7db494c5ac'
TRIAL = 'AER-INDUSTRIAL-CAPACITY-SOURCE-166'; DIRECTION = 'nbs-industrial-capacity-original-source'
SECONDS = 360; CAP = 96*1024**2; MAX_CALLS = 5; RESPONSE_CAP = 4*1024**2
CURL = Path('C:/Windows/System32/curl.exe')
CODE = ['tools/aer_capacity_source.py', 'docs/adaptive-etf-capacity-source.md', 'tools/aer_household_survey_source.py',
    'tools/aer_energy_output_source.py', 'tools/aer_treasury_calendar_source.py']


def ref(p): return {'path': str(Path(p).resolve()), 'sha256': file_hash(p)}
def now(): return datetime.now(timezone.utc).isoformat()


def inspect(raw, content_type):
    decoded, body = inspect_tables(raw, content_type)
    terms = ['产能利用率', '生产能力', '实际产出', '规模以上', '大中型', '小微', '万家', '季节', '行业', '权重', '产值', '季度', '全年', '上半年', '百分点']
    body['source_notes'] = {term: [p for p in body['paragraphs'] if term in p] for term in terms}
    body['source_kind'] = 'industrial_capacity_original'; body['candidate_designed'] = False
    return decoded, body


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status(); state = before['state']; h = l.handoff(compact=True)
    old = deepcopy(l.mandate(state))
    assert before['sha256'] == BEFORE and h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 216
    assert state['used']['trials'] == old['budget']['trials'] == 165 and state['used']['attempts'] == old['budget']['attempts'] == 164
    assert old['plan_allocation'] == {'engineering': 140, 'research': 25}
    assert h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['data_calls'] >= MAX_CALLS and h['budget_remaining']['storage_bytes'] >= CAP
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT and not OUT.exists() and not PREP.exists()
    record = read_json(ROOT/'reports/aer-capacity-history-review.json'); assert record['ledger_sha256'] == BEFORE
    assert s.get('history_review', record['history_review_key']) == (record['central_body'], record['history_review_revision'])
    post = read_json(s.resolve('eb1a398b112f1e2bcb627f11befa4e750672d6b94e93e8729afd2f015223c6c6'))['files']
    accepted = read_json(s.resolve(post['validation.json']['sha256'])); assert accepted['git_head'] == PARENT and accepted['ledger_sha256'] == BEFORE and accepted['git_clean']
    history = record['history_ref']
    for name, obj in read_json(s.resolve(history['sha256']))['files'].items(): assert file_hash(HISTORY/name) == obj['sha256'] and s.resolve(obj['sha256']).stat().st_size == obj['byte_size']
    app = read_json(HISTORY/'history-application.json'); pages = read_json(HISTORY/'web-discovery.json')['observed_urls_for_source_only_followup']; assert len(pages) == MAX_CALLS
    for page in pages:
        part = urlsplit(page['url']); assert part.scheme == 'https' and part.hostname == 'www.stats.gov.cn' and part.port in [None, 443]
        assert not part.username and not part.password and not part.query and not part.fragment
    market = read_json(HISTORY/'source-recall/Source164/market-validation.json'); q = read_json(HISTORY/'source-recall/Source164/input-qualification.json')
    assert q['actual_formation_dates'] == 1222 and q['base_target_cells_equal'] == 53768 and len(market['permission_receipts']) == 9
    assert all(x['points'] <= 8000 and x['status'] == 'verified' for x in market['permission_receipts'])
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['plan_allocation']['engineering'] += 1
    mandate['requirements_ref'] = ref(ROOT/CODE[1]); PREP.mkdir()
    write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h); write_json(PREP/'mandate.json', mandate)
    pf = {'history_ref': history, 'history_review_ref': record['review_ref'], 'history_post': accepted, 'pages': pages, 'market': market,
        'source164_qualification': q, 'code_refs': {n: ref(ROOT/n) for n in CODE}, 'curl_ref': ref(CURL), 'git_parent': PARENT,
        'tracked_source_hashes': {n: file_hash(ROOT/n) for n in subprocess.check_output(['git', 'ls-files', 'src'], cwd=ROOT, text=True).splitlines()},
        'scope': 'Five raw page probes only; actual market preparation is inherited qualification and is not rerun or newly admitted for any A216 provider.'}
    write_json(PREP/'preflight.json', pf)
    for name in CODE:
        dest = PREP/'code'/name; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, dest)
    prep = s.freeze_tree(PREP)
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check', 'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'resources': {'seconds': float(SECONDS), 'data_calls': MAX_CALLS, 'storage_bytes': CAP},
        'expected': 'Observed NBS industrial capacity originals expose original quarter/YTD percentages, survey definitions and publication/version distinctions sufficient to scope a complete-source followup.',
        'falsifier': 'Missing or inconsistent raw tables, unresolved value units, population changes, seasonality or publication/version ambiguity prevent admission. Five samples never establish complete history.',
        'diagnostic_question': 'Which original fields, population/aggregation definitions and own-page time evidence exist in the five observed pages?',
        'memory_application': app['memory_application'], 'diagnostic_code_ref': ref(__file__), 'data_refs': [history, record['review_ref'], prep, mandate['requirements_ref']],
        'source_contract': {'pages': pages, 'max_GETs': MAX_CALLS, 'automatic_retries': 0, 'automatic_redirects': False, 'max_response_bytes': RESPONSE_CAP,
            'transport': 'One normal TLS HTTPS HTTP1.1 GET per observed URL; preserve body, headers, curl metadata and failures. No attachment, guessed URL or redirect followup.',
            'fields': 'Original industrial/sector labels, quarterly/YTD/annual utilization percentages and percentage-point changes, survey and method text. No trading ratio or candidate target.',
            'clock': 'Own visible/metadata, document date, URL migration, HTTP and capture clocks separately retained. No first-vintage assertion.',
            'source_ready_for_development': False, 'candidate_designed': False}}
    assert l.status() == before
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Accepted H67 exact history and five observed official original routes justify one source-only plan/attempt. Existing time, request and storage limits, old charges and science remain unchanged.'})
    changed = l.status()['state']; directions = deepcopy(state['directions'])
    for d in directions.values():
        if d['status'] in ['active', 'proposed', 'converged_positive']: d['status'] = 'prior_mandate'
    assert changed['directions'] == directions and changed['versions'][:-1] == state['versions']
    for key in ['used', 'trials', 'exposures', 'rounds', 'confirmations']: assert changed[key] == state[key]
    l.direction({'direction_id': DIRECTION, 'mechanism': '统计局工业产能利用率原表与调查口径核验',
        'difference': 'Survey source inspection only, distinct measured quantity from financial PPE turnover and ETF trading capacity. Economic novelty remains unproven.',
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000}, 'data_status': 'backfillable',
        'first_falsifier': plan['falsifier'], 'priority_reason': plan['expected'], 'memory_query': 'capacity utilization',
        'memory_application': app['memory_application'], 'history_refs': plan['data_refs']})
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'], 'next_action': 'Capture five frozen industrial-capacity pages and inspect source definitions before any economic design.'}); l.plan(plan)
    token = l.claim(TRIAL, owner='primary-agent-industrial-capacity-source', lease_seconds=600)['token']; started = time.perf_counter(); OUT.mkdir()
    write_json(OUT/'plan.json', plan); write_json(OUT/'execution.json', {'token': token, 'started_at': now()})
    shutil.copytree(PREP, OUT/'provenance/preparation'); shutil.copytree(HISTORY, OUT/'provenance/history'); rows = []
    for i, page in enumerate(pages):
        d = OUT/'raw'/f'{i:03}'; d.mkdir(parents=True); body = d/'response.body'; header = d/'headers.txt'; row = {**page, 'request_performed': True, 'started_at': now()}
        cmd = [str(CURL), '--disable', '--silent', '--show-error', '--proto', '=https', '--http1.1', '--retry', '0', '--connect-timeout', '10',
            '--max-time', '30', '--max-redirs', '0', '--max-filesize', str(RESPONSE_CAP), '--user-agent', 'Mozilla/5.0', '--dump-header', str(header),
            '--output', str(body), '--write-out', '%{json}', page['url']]
        try:
            p = subprocess.run(cmd, capture_output=True, timeout=40); (d/'curl-stdout.json').write_bytes(p.stdout); (d/'curl-stderr.txt').write_bytes(p.stderr)
            meta = json.loads(p.stdout.decode('utf-8')); row.update(returncode=p.returncode, http_status=meta['http_code'], redirects=meta['num_redirects'], content_type=meta['content_type'], normal_TLS_verification=True)
            assert p.returncode == 0 and meta['http_code'] == 200 and meta['num_redirects'] == 0 and 0 < body.stat().st_size <= RESPONSE_CAP
            decoded, inspection = inspect(body.read_bytes(), meta['content_type']); (d/'decoded.html').write_bytes(decoded.encode('utf-8')); write_json(d/'inspection.json', inspection)
            row.update(status='received', inspection_ref=ref(d/'inspection.json'), table_count=inspection['table_count'], cell_count=inspection['cell_count'], two_table_parsers_equal=inspection['two_table_parsers_equal'])
        except Exception as exc:
            if isinstance(exc, subprocess.TimeoutExpired): (d/'timeout-stdout.bin').write_bytes(exc.stdout or b''); (d/'timeout-stderr.bin').write_bytes(exc.stderr or b'')
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:400])
        if body.exists(): row.update(body_ref=ref(body), bytes=body.stat().st_size)
        if header.exists(): row['headers_ref'] = ref(header)
        row['finished_at'] = now(); write_json(d/'receipt.json', row); rows.append(row); write_json(OUT/'capture.json', {'calls': len(rows), 'sources': rows, 'complete': len(rows) == MAX_CALLS})
        print(json.dumps({k: row.get(k) for k in ['role', 'status', 'http_status', 'bytes', 'table_count', 'cell_count', 'two_table_parsers_equal', 'error_type']}), flush=True)
    received = sum(r['status'] == 'received' for r in rows)
    result = {'status': 'blocked_qualification', 'execution_completed': True, 'received_originals': received, 'requested_originals': MAX_CALLS,
        'table_cells_observed': sum(r.get('cell_count', 0) for r in rows), 'source_ready_for_development': False, 'candidate_designed': False,
        'new_accounts': 0, 'candidate_full_return': None, 'deployment_qualified': False,
        'observed': f'Five frozen GETs completed; {received} originals received with raw response, table and clock projections.',
        'explanation': 'Five sample originals establish only source inspection evidence. Complete required periods, field semantics, own clocks, preserved versions and actual full 44-carrier provider preparation remain necessary.',
        'memory_application': app['memory_application'], 'failure_boundary': 'No A216 hypothesis, targets, returns or power. Survey scope wording is not proof of a population break or continuity; seasonal and industry level differences remain.',
        'reopen_condition': 'Independently read retained raw pages and exact field/method/clock evidence, then register only the specific missing-history or failed-source recovery. Do not repeat successful URLs.',
        'next_action': 'Independently verify actual raw tables, original survey and aggregation language, quarterly versus YTD columns and own clocks. Preserve all failures; freeze bounded complete-source followup only if justified by those bytes. Full actual inputs before economic design.'}
    write_json(OUT/'review.json', result)
    for name, obj in pf['code_refs'].items(): assert file_hash(ROOT/name) == obj['sha256']
    for name, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == sha
    bundle = s.freeze_tree(OUT); usage = {'seconds': time.perf_counter()-started, 'data_calls': MAX_CALLS, 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]}, usage=usage,
        reflection={k: result[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    l.decide({'mode': 'waiting_data', 'reason': result['explanation'], 'next_action': result['next_action'], 'resume_condition': result['reopen_condition'], 'evidence_refs': [bundle]})
    report = {'result': result, 'evidence_ref': bundle, 'preparation_ref': prep, 'history_ref': history, 'usage': usage, 'handoff': l.handoff(compact=True)}
    path = ROOT/'reports/aer-capacity-source.json'; write_json(path, report); obj = s.stage_object(path); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': report['handoff']['ledger_sha256']}), flush=True)


if __name__ == '__main__': run()
