"""Source168: one observed catalog/detail pair for the remaining capacity clock."""
from copy import deepcopy
from pathlib import Path
import json
import shutil
import subprocess
import time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_capacity_source import inspect, ref, now, CURL, RESPONSE_CAP
from aer_capacity_full_source import valid_url

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-capacity-clock-source-v1'; PREP = ROOT/'artifacts/aer-capacity-clock-preparation-v1'
DISCOVERY = ROOT/'artifacts/aer-capacity-clock-discovery-v1'
BEFORE = '5da3464253b6daf7267bafc7f47d1715dfb32d241d7b08267a60a616a13ecdaa'
PARENT = '0eccc529423c802d05a1da23a50afa000d189fae'
TRIAL = 'AER-INDUSTRIAL-CAPACITY-CLOCK-SOURCE-168'; DIRECTION = 'nbs-industrial-capacity-clock-alias-source'
OLD_DIRECTION = 'nbs-industrial-capacity-complete-original-source'
SECONDS = 180; CAP = 64*1024**2; MAX_CALLS = 2; EXTRA_CALLS = 1
TITLE = '2022年二季度全国工业产能利用率为75.1%'
CATALOG = 'https://www.stats.gov.cn/sj/zxfb/index_56.html'
DETAIL = 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1901520.html'
CODE = ['tools/aer_capacity_clock_source.py', 'docs/adaptive-etf-capacity-clock-source.md', 'tools/aer_capacity_full_source.py',
    'tools/aer_capacity_source.py', 'tools/aer_household_survey_source.py', 'tools/aer_energy_output_source.py', 'tools/aer_treasury_calendar_source.py']


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status(); state = before['state']; h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['mode'] == 'waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 216
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT and not PREP.exists() and not OUT.exists()
    prior = read_json(ROOT/'reports/aer-capacity-full-review.json')
    assert prior['ledger_sha256'] == BEFORE and s.get('history_review', prior['history_review_key']) == (prior['central_body'], prior['history_review_revision'])
    post_files = read_json(s.resolve('51f6dda87699a4dfd9182b9205d4823bac47cab08232d702001bf746cbc104dd'))['files']
    accepted = read_json(s.resolve(post_files['validation.json']['sha256'])); assert accepted['git_head'] == PARENT and accepted['ledger_sha256'] == BEFORE and accepted['git_clean']
    route = read_json(DISCOVERY/'browser-discovery.json')
    assert route['observed_urls'] == [CATALOG, DETAIL] and route['browser_navigation_count'] == 2 and route['temporary_tab_closed'] and not route['final_browser_tabs']
    assert len(read_json(DISCOVERY/'web-search.json')['args']['search_query']) == 2
    pages = [{'role': role, 'period': '2022Q2', 'title': TITLE, 'url': valid_url(url)} for role, url in [('catalog', CATALOG), ('report_alias', DETAIL)]]
    write_json(DISCOVERY/'routes.json', {'pages': pages, 'formal_GETs': 0, 'source167_review_ref': prior['review_ref'], 'source167_post': accepted,
        'scope': 'Selected browser AX evidence, two navigation loads, no report page browser load; freeze both observed pages for raw verification.'})
    discovery = s.freeze_tree(DISCOVERY)
    sm = read_json(s.resolve(prior['source_ref']['sha256']))['files']; rm = read_json(s.resolve(prior['review_ref']['sha256']))['files']
    proof = read_json(s.resolve(rm['readback.json']['sha256'])); assert proof['clock_missing_periods'] == ['2022Q2'] and proof['periods_complete'] == 22
    source_selection = {n: obj for n, obj in sm.items() if n.startswith('raw/003/')}
    assert len(source_selection) == 7
    review_selection = {n: rm[n] for n in ['readback.json', 'period-panel.json', 'original-review.json']}
    original = read_json(s.resolve(source_selection['raw/003/receipt.json']['sha256'])); assert original['period'] == '2022Q2' and original['status'] == 'received'
    old = deepcopy(l.mandate(state)); assert state['used']['trials'] == old['budget']['trials'] == 167 and state['used']['attempts'] == old['budget']['attempts'] == 166
    assert old['plan_allocation'] == {'engineering': 142, 'research': 25} and h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes'] >= CAP
    assert h['budget_remaining']['data_calls']+EXTRA_CALLS == MAX_CALLS
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['plan_allocation']['engineering'] += 1
    mandate['budget']['data_calls'] += EXTRA_CALLS; mandate['requirements_ref'] = ref(ROOT/CODE[1])
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h); write_json(PREP/'mandate.json', mandate)
    pf = {'pages': pages, 'discovery_ref': discovery, 'source167_ref': prior['source_ref'], 'review167_ref': prior['review_ref'], 'source167_record': prior,
        'history_ref': prior['history_ref'], 'source167_post': accepted, 'source167_selection': source_selection, 'review167_selection': review_selection,
        'code_refs': {n: ref(ROOT/n) for n in CODE}, 'curl_ref': ref(CURL), 'git_parent': PARENT,
        'tracked_source_hashes': {n: file_hash(ROOT/n) for n in subprocess.check_output(['git', 'ls-files', 'src'], cwd=ROOT, text=True).splitlines()}}
    write_json(PREP/'preflight.json', pf)
    for name in CODE:
        p = PREP/'code'/name; p.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, p)
    prep = s.freeze_tree(PREP); memory = state['trials']['AER-INDUSTRIAL-CAPACITY-FULL-SOURCE-167']['reflection']['memory_application']
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check', 'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'resources': {'seconds': float(SECONDS), 'data_calls': MAX_CALLS, 'storage_bytes': CAP},
        'expected': 'One observed same-report official alias supplies the remaining 2022Q2 release clock without changing original capacity fields.',
        'falsifier': 'Catalog route mismatch, missing release time or unequal original cells, values or survey prose prevents clock completion.',
        'diagnostic_question': 'Does the exact observed catalog/detail pair prove the same-report own-page release time for the retained 2022Q2 original?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__), 'data_refs': [discovery, prior['source_ref'], prior['review_ref'], prep, mandate['requirements_ref']],
        'source_contract': {'pages': pages, 'max_GETs': MAX_CALLS, 'automatic_retries': 0, 'automatic_redirects': False, 'max_response_bytes': RESPONSE_CAP,
            'transport': 'Two fixed ordinary TLS HTTPS HTTP1.1 GETs, raw body/headers/capture preserved; no attachment, guessed route or retry.',
            'source_ready_for_development': False, 'candidate_designed': False, 'qualification': 'Own-page clock only after same-report all-cell and method identity. No first-vintage, survey continuity or full actual Base qualification.'}}
    assert l.status() == before
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Accepted Source167 has one exact clock gap and the browser exposed an actual catalog/detail pair. Add one engineering plan/attempt and one GET only; existing time/storage, all old charges and scientific gates unchanged.'})
    changed = l.status()['state']; expected = deepcopy(state['directions'])
    for d in expected.values():
        if d['status'] in ['active', 'proposed', 'converged_positive']: d['status'] = 'prior_mandate'
    assert changed['directions'] == expected and changed['versions'][:-1] == state['versions']
    for key in ['used', 'trials', 'exposures', 'rounds', 'confirmations']: assert changed[key] == state[key]
    direction = {k: deepcopy(state['directions'][OLD_DIRECTION][k]) for k in ['mechanism', 'scope', 'data_status']}
    direction.update(direction_id=DIRECTION, difference='Same-source explicit reopening for one missing clock, not a new economic mechanism.',
        first_falsifier=plan['falsifier'], priority_reason=plan['expected'], memory_query='产能利用率', memory_application=memory, history_refs=plan['data_refs'],
        reopening={'reason': 'Exact original clock gap and newly observed official catalog/detail route; preserve every successful original and prior charge.', 'evidence_refs': [prior['source_ref'], prior['review_ref'], discovery]})
    l.direction(direction); l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'], 'next_action': 'Capture the two fixed clock-source pages and independently compare the same-report fields.'}); l.plan(plan)
    token = l.claim(TRIAL, owner='primary-agent-capacity-clock-source', lease_seconds=420)['token']; started = time.perf_counter(); OUT.mkdir()
    write_json(OUT/'plan.json', plan); write_json(OUT/'execution.json', {'token': token, 'started_at': now()}); shutil.copytree(PREP, OUT/'provenance/preparation'); copies = []
    for group, selection in [('source167', source_selection), ('review167', review_selection)]:
        for name, obj in selection.items():
            p = OUT/'inputs'/group/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(s.resolve(obj['sha256']).read_bytes()); assert file_hash(p) == obj['sha256']
            copies.append({'group': group, 'name': name, 'original_ref': obj, 'copied_ref': ref(p)})
    write_json(OUT/'input-provenance.json', {'copies': copies}); rows = []
    for i, page in enumerate(pages):
        d = OUT/'raw'/f'{i:03}'; d.mkdir(parents=True); body = d/'response.body'; header = d/'headers.txt'; row = {**page, 'request_performed': True, 'started_at': now()}
        cmd = [str(CURL), '--disable', '--silent', '--show-error', '--proto', '=https', '--http1.1', '--retry', '0', '--connect-timeout', '10', '--max-time', '30', '--max-redirs', '0', '--max-filesize', str(RESPONSE_CAP), '--user-agent', 'Mozilla/5.0', '--dump-header', str(header), '--output', str(body), '--write-out', '%{json}', page['url']]
        try:
            p = subprocess.run(cmd, capture_output=True, timeout=40); (d/'curl-stdout.json').write_bytes(p.stdout); (d/'curl-stderr.txt').write_bytes(p.stderr)
            meta = json.loads(p.stdout.decode('utf-8')); row.update(returncode=p.returncode, http_status=meta['http_code'], redirects=meta['num_redirects'], content_type=meta['content_type'], normal_TLS_verification=True)
            assert p.returncode == 0 and meta['http_code'] == 200 and meta['num_redirects'] == 0 and meta['ssl_verify_result'] == 0 and 0 < body.stat().st_size <= RESPONSE_CAP
            decoded, inspection = inspect(body.read_bytes(), meta['content_type']); (d/'decoded.html').write_bytes(decoded.encode('utf-8')); write_json(d/'inspection.json', inspection)
            row.update(status='received', inspection_ref=ref(d/'inspection.json'), table_count=inspection['table_count'], cell_count=inspection['cell_count'], two_table_parsers_equal=inspection['two_table_parsers_equal'])
        except Exception as exc:
            if isinstance(exc, subprocess.TimeoutExpired): (d/'timeout-stdout.bin').write_bytes(exc.stdout or b''); (d/'timeout-stderr.bin').write_bytes(exc.stderr or b'')
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:400])
        if body.exists(): row.update(body_ref=ref(body), bytes=body.stat().st_size)
        if header.exists(): row['headers_ref'] = ref(header)
        row['finished_at'] = now(); write_json(d/'receipt.json', row); rows.append(row); write_json(OUT/'capture.json', {'calls': len(rows), 'sources': rows, 'complete': len(rows) == MAX_CALLS})
        print(json.dumps({k: row.get(k) for k in ['role', 'status', 'http_status', 'bytes', 'table_count', 'cell_count', 'error_type']}), flush=True)
    result = {'status': 'blocked_qualification', 'execution_completed': True, 'received_new_pages': sum(r['status'] == 'received' for r in rows), 'requested_new_pages': MAX_CALLS,
        'source_ready_for_development': False, 'candidate_designed': False, 'new_accounts': 0, 'candidate_full_return': None, 'deployment_qualified': False,
        'observed': 'Two fixed source requests completed; independently verify catalog, same-report fields and actual clock before full input preparation.',
        'explanation': 'Clock retrieval alone is not semantic continuity, first-vintage or complete actual Base qualification.', 'memory_application': memory,
        'failure_boundary': 'No economic design, targets or accounts. Keep original total labels, survey definitions, version/seasonal restrictions and old failures.',
        'reopen_condition': 'Independent actual source comparison, then full field/version/depth contract and actual 565-market/44-carrier/1222-day Base preparation.',
        'next_action': 'Audit exact catalog anchor and all alias table/method cells against retained Source167 2022Q2; if valid complete the clock inventory, then prepare all real inputs before any A216.'}
    write_json(OUT/'review.json', result)
    for name, obj in pf['code_refs'].items(): assert file_hash(ROOT/name) == obj['sha256']
    for name, digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == digest
    bundle = s.freeze_tree(OUT); usage = {'seconds': time.perf_counter()-started, 'data_calls': MAX_CALLS, 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]}, usage=usage, reflection={k: result[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    l.decide({'mode': 'waiting_data', 'reason': result['explanation'], 'next_action': result['next_action'], 'resume_condition': result['reopen_condition'], 'evidence_refs': [bundle]})
    report = {'result': result, 'evidence_ref': bundle, 'preparation_ref': prep, 'discovery_ref': discovery, 'source167_ref': prior['source_ref'], 'review167_ref': prior['review_ref'], 'history_ref': prior['history_ref'], 'usage': usage, 'handoff': l.handoff(compact=True)}
    p = ROOT/'reports/aer-capacity-clock-source.json'; write_json(p, report); obj = s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': report['handoff']['ledger_sha256']}), flush=True)


if __name__ == '__main__': run()
