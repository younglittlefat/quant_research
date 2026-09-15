"""Source167: complete observed capacity originals and one bounded clock route."""
from copy import deepcopy
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urljoin
import json
import re
import shutil
import subprocess
import sys
import time
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_capacity_source import inspect, now, ref, CURL, RESPONSE_CAP

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-capacity-full-source-v1'
PREP = ROOT/'artifacts/aer-capacity-full-preparation-v1'
DISCOVERY = ROOT/'artifacts/aer-capacity-full-discovery-v1'
OLD = ROOT/'artifacts/aer-capacity-source-v1'
BEFORE = '0218457aea929b7dbbf4c29c45bc07f27f43d9107c6b0bc107e287b5532f9cbf'
PARENT = 'ec18058f4a922909bbaaf125579940c4d080295c'
TRIAL = 'AER-INDUSTRIAL-CAPACITY-FULL-SOURCE-167'
DIRECTION = 'nbs-industrial-capacity-complete-original-source'
SECONDS = 900; CAP = 96*1024**2; MAX_CALLS = 21
EXTRA_SECONDS = 300; EXTRA_CALLS = 10
CODE = ['tools/aer_capacity_full_source.py', 'docs/adaptive-etf-capacity-full-source.md', 'tools/aer_capacity_source.py',
    'tools/aer_household_survey_source.py', 'tools/aer_energy_output_source.py', 'tools/aer_treasury_calendar_source.py']
ROUTES = [
 ('2021Q2', 'sj/zxfb/202302/t20230203_1901161.html'),
 ('2021Q3', 'sj/zxfb/202302/t20230203_1901247.html'),
 ('2022Q1', 'sj/zxfb/202302/t20230203_1901434.html'),
 ('2022Q2', 'xxgk/sjfb/zxfb2020/202207/t20220715_1886451.html'),
 ('2022Q3', 'sj/zxfb/202302/t20230203_1901622.html'),
 ('2022Q4', 'sj/zxfb/202302/t20230203_1901716.html'),
 ('2023Q1', 'sj/zxfb/202304/t20230418_1938713.html'),
 ('2023Q2', 'sj/zxfb/202307/t20230715_1941275.html'),
 ('2023Q3', 'sj/zxfb/202310/t20231018_1943652.html'),
 ('2024Q1', 'sj/zxfb/202404/t20240416_1948583.html'),
 ('2024Q2', 'sj/zxfb/202407/t20240715_1955616.html'),
 ('2024Q3', 'sj/zxfb/202410/t20241018_1957036.html'),
 ('2024Q4', 'sj/zxfb/202501/t20250117_1958324.html'),
 ('2025Q1', 'sj/zxfb/202504/t20250416_1959314.html'),
 ('2025Q2', 'sj/zxfb/202507/t20250715_1960404.html'),
 ('2025Q3', 'sj/zxfb/202510/t20251020_1961598.html'),
 ('2025Q4', 'sj/zxfb/202601/t20260119_1962320.html'),
 ('2026Q1', 'xxgk/sjfb/zxfb2020/202604/t20260416_1963322.html'),
 ('2023Q4', 'sj/zxfb/202401/t20240116_1946617.html')]
DIRECTORY = 'https://www.stats.gov.cn/sj/zxfb/index_52.html'
CLOCK_TITLE = '2022年二季度全国工业产能利用率为75.1%'


def valid_url(url):
    u = urlsplit(url)
    assert u.scheme == 'https' and u.hostname == 'www.stats.gov.cn' and u.port in [None, 443]
    assert not u.username and not u.password and not u.query and not u.fragment
    return url


class Links(HTMLParser):
    def __init__(self): super().__init__(); self.links = []; self.current = None
    def handle_starttag(self, tag, attrs):
        if tag == 'a': self.current = {'attrs': dict(attrs), 'text': ''}
    def handle_data(self, data):
        if self.current is not None: self.current['text'] += data
    def handle_endtag(self, tag):
        if tag == 'a' and self.current is not None: self.links.append(self.current); self.current = None


def collect():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status(); h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['mode'] == 'waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 216
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT
    assert not (DISCOVERY/'lane-before.json').exists()
    record = read_json(ROOT/'reports/aer-capacity-source-review.json')
    assert s.get('history_review', record['history_review_key']) == (record['central_body'], record['history_review_revision']) and record['ledger_sha256'] == BEFORE
    files = read_json(s.resolve('968a0bf8cdb4bb9081624e746593734cfc0e66741a6e6f32320274df4b618c16'))['files']
    accepted = read_json(s.resolve(files['validation.json']['sha256']))
    assert accepted['git_head'] == PARENT and accepted['ledger_sha256'] == BEFORE and accepted['git_clean']
    write_json(DISCOVERY/'lane-before.json', before); write_json(DISCOVERY/'handoff-before.json', h)
    write_json(DISCOVERY/'accepted-post.json', accepted)
    for i, query in enumerate(['产能利用率', 'capacity utilization']):
        cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', query, '--limit', '50']
        started = now(); p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
        (DISCOVERY/f'storage-{i:02}-stdout.txt').write_bytes(p.stdout); (DISCOVERY/f'storage-{i:02}-stderr.txt').write_bytes(p.stderr)
        write_json(DISCOVERY/f'storage-{i:02}-process.json', {'query': query, 'command': cmd, 'started_at': started, 'finished_at': now(), 'returncode': p.returncode})
        assert p.returncode == 0; result = json.loads(p.stdout.decode('utf-8-sig')); assert result['continuous']['ledger_sha256'] == BEFORE
        write_json(DISCOVERY/f'storage-{i:02}.json', result)
        print(json.dumps({'query': query, 'legacy': len(result['legacy']['matches']), 'continuous': len(result['continuous']['matches']), 'truncated': result['legacy']['results_truncated']}, ensure_ascii=False), flush=True)
    oldhistory = read_json(s.resolve(record['history_ref']['sha256']))['files']; evidence = list(sorted(DISCOVERY.glob('web-*.json')))
    assert len(evidence) == 6 and sum(len(read_json(p)['args'].get('search_query', [])) for p in evidence) == 22
    for name in ['web-search-01.json', 'web-search-02.json']:
        p = DISCOVERY/'h67'/name; p.parent.mkdir(exist_ok=True); p.write_bytes(s.resolve(oldhistory[name]['sha256']).read_bytes()); evidence.append(p)
    pages = []
    for i, (period, route) in enumerate(ROUTES):
        url = valid_url('https://www.stats.gov.cn/'+route)
        proof = [ref(p) for p in evidence if url in p.read_text(encoding='utf-8')]; assert proof, url
        pages.append({'period': period, 'role': 'missing_report_original' if i < 18 else 'same_report_clock_alias', 'url': url, 'observed_route_refs': proof})
    assert set(p['period'] for p in pages[:18]) | {'2021Q1', '2021Q4', '2023Q4', '2026Q2'} == {f'{y}Q{q}' for y in range(2021, 2027) for q in range(1, 5) if y < 2026 or q <= 2}
    assert any(DIRECTORY in p.read_text(encoding='utf-8') for p in evidence)
    write_json(DISCOVERY/'routes.json', {'pages': pages, 'directory': DIRECTORY, 'conditional_title': CLOCK_TITLE,
        'web_search_queries': 22, 'web_open_find_commands': 6, 'formal_GETs': 0,
        'search_timing': 'All six web call outputs are saved retrospectively before the formal source contract; not claimed prospectively registered.',
        'memory_application': read_json(ROOT/'artifacts/aer-history-v67/history-application.json')['memory_application']})
    write_json(DISCOVERY/'inspection-notes.json', {'prior_read_only_errors': [
        'Wrong local filename tools/aer_household_full.py did not exist; rg --files found aer_household_full_source.py. No execution or mutation.',
        'Initial Get-Content -Raw followed by Select-Object -First 1 did not bound lines; combined tool display truncated. Current handoff/doc heads and selected source code were reread explicitly; no truncated excerpt used as full-body proof.',
        'web open 2023Q4 alias returned Internal Error; search still observed exact URL. Formal contract performs its first raw GET, not a retry of a source trial.',
        'Two web directory find operations had no matching text despite search snippets; two line-410 opens showed navigation only. They provide no guessed article route.',
        'Search PDF text has shifted quarter chart labels, excluded from inputs; no PDF downloaded.'],
        'scope': 'Same source continuation; H67 exact economic history remains controlling. Fresh lexical hits do not prove novelty or replace exact old definitions.'})
    assert l.status() == before


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status(); state = before['state']; h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and before == read_json(DISCOVERY/'lane-before.json')
    assert h['mode'] == 'waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 216
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT and not PREP.exists() and not OUT.exists()
    record = read_json(ROOT/'reports/aer-capacity-source-review.json')
    assert s.get('history_review', record['history_review_key']) == (record['central_body'], record['history_review_revision'])
    discovery = s.freeze_tree(DISCOVERY); routes = read_json(DISCOVERY/'routes.json'); pages = routes['pages']; assert len(pages) == 19
    old = deepcopy(l.mandate(state)); assert state['used']['trials'] == old['budget']['trials'] == 166 and state['used']['attempts'] == old['budget']['attempts'] == 165
    assert old['plan_allocation'] == {'engineering': 141, 'research': 25}
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['plan_allocation']['engineering'] += 1
    mandate['budget']['seconds'] += EXTRA_SECONDS; mandate['budget']['data_calls'] += EXTRA_CALLS; mandate['requirements_ref'] = ref(ROOT/CODE[1])
    assert h['budget_remaining']['seconds']+EXTRA_SECONDS >= SECONDS and h['budget_remaining']['data_calls']+EXTRA_CALLS == MAX_CALLS and h['budget_remaining']['storage_bytes'] >= CAP
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h); write_json(PREP/'mandate.json', mandate)
    pf = {'pages': pages, 'discovery_ref': discovery, 'source166_ref': record['source_ref'], 'source166_review_ref': record['review_ref'], 'history_ref': record['history_ref'],
        'source166_central_record': record, 'source166_post': read_json(DISCOVERY/'accepted-post.json'), 'code_refs': {n: ref(ROOT/n) for n in CODE}, 'curl_ref': ref(CURL), 'git_parent': PARENT,
        'tracked_source_hashes': {n: file_hash(ROOT/n) for n in subprocess.check_output(['git', 'ls-files', 'src'], cwd=ROOT, text=True).splitlines()},
        'input_copy_policy': 'Restore only five original raw directories and capture/review metadata. Old ledgers/history remain referenced in NAS; full actual Base prepare has not occurred for this source.'}
    write_json(PREP/'preflight.json', pf)
    for name in CODE:
        p = PREP/'code'/name; p.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, p)
    prep = s.freeze_tree(PREP)
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check', 'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'resources': {'seconds': float(SECONDS), 'data_calls': MAX_CALLS, 'storage_bytes': CAP},
        'expected': 'The 18 missing capacity originals and explicit clock aliases can complete 22 baseline periods with original fields and survey/version limits retained.',
        'falsifier': 'Unavailable or mismatched source, incomplete original fields, unresolved publication clocks or survey scope prevent input qualification.',
        'diagnostic_question': 'Which required original periods and own-page clocks are complete after the frozen official route capture?',
        'memory_application': routes['memory_application'], 'diagnostic_code_ref': ref(__file__), 'data_refs': [discovery, record['source_ref'], record['review_ref'], prep, mandate['requirements_ref']],
        'source_contract': {'pages': pages, 'directory': DIRECTORY, 'conditional_followup_title': CLOCK_TITLE, 'max_GETs': MAX_CALLS,
            'conditional_rule': 'After the fixed directory GET, follow exactly one distinct same-title official HTTPS HTML URL discovered in its actual anchor text/title, only if not previously requested. Otherwise preserve gap without guess or retry.',
            'automatic_retries': 0, 'automatic_redirects': False, 'max_response_bytes': RESPONSE_CAP, 'source_ready_for_development': False, 'candidate_designed': False,
            'fields': 'All original industry labels and quarter/YTD or annual utilization percentages and change percentage points; actual survey and publication/capture prose, no seasonal adjustment, ratio aggregation or economic targets.'}}
    assert l.status() == before
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'), 'reason': 'Source166 accepted four-period originals leave 18 missing periods plus clock gaps. Add one engineering plan/attempt, 300 seconds and 10 GETs for the frozen 19 originals, one directory and at most one exact observed alias. Preserve all old charges and scientific limits.'})
    changed = l.status()['state']; directions = deepcopy(state['directions'])
    for d in directions.values():
        if d['status'] in ['active', 'proposed', 'converged_positive']: d['status'] = 'prior_mandate'
    assert changed['directions'] == directions and changed['versions'][:-1] == state['versions']
    for key in ['used', 'trials', 'exposures', 'rounds', 'confirmations']: assert changed[key] == state[key]
    l.direction({'direction_id': DIRECTION, 'mechanism': '统计局工业产能利用率完整原报与同报告时钟核验',
        'difference': 'Administrative continuation of Source166 only; all five successful originals reused, no new economic mechanism claimed.',
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000}, 'data_status': 'backfillable',
        'first_falsifier': plan['falsifier'], 'priority_reason': plan['expected'], 'memory_query': '产能利用率', 'memory_application': routes['memory_application'], 'history_refs': plan['data_refs'],
        'reopening': {'reason': 'Specific 18-period source and clock completion after accepted Source166; not a repeat of its successful GETs or an economic retune.', 'evidence_refs': [record['source_ref'], record['review_ref'], discovery]}})
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'], 'next_action': 'Capture only the frozen original and bounded clock routes; independently audit fields before full actual Base input preparation.'}); l.plan(plan)
    token = l.claim(TRIAL, owner='primary-agent-capacity-full-source', lease_seconds=1080)['token']; started = time.perf_counter(); OUT.mkdir()
    write_json(OUT/'plan.json', plan); write_json(OUT/'execution.json', {'token': token, 'started_at': now()}); shutil.copytree(PREP, OUT/'provenance/preparation')
    original = read_json(s.resolve(record['source_ref']['sha256']))['files']; reused = []
    for name in ['capture.json', 'review.json']+[n for n in original if n.startswith('raw/')]:
        p = OUT/'reused/source166'/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(s.resolve(original[name]['sha256']).read_bytes())
        reused.append({'name': name, 'original_ref': original[name], 'copied_ref': ref(p)})
    write_json(OUT/'reused/provenance.json', {'source_ref': record['source_ref'], 'members': reused}); rows = []
    def capture(page):
        i = len(rows); d = OUT/'raw'/f'{i:03}'; d.mkdir(parents=True); body = d/'response.body'; header = d/'headers.txt'
        row = {**page, 'request_performed': False, 'started_at': now()}
        try:
            valid_url(page['url']); assert i < MAX_CALLS and page['url'] not in [r['url'] for r in rows]
            assert time.perf_counter()-started < SECONDS-60 and sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file()) < CAP-16*1024**2, 'Bounded resource guard stopped capture'
            row['request_performed'] = True
            cmd = [str(CURL), '--disable', '--silent', '--show-error', '--proto', '=https', '--http1.1', '--retry', '0', '--connect-timeout', '10', '--max-time', '30', '--max-redirs', '0', '--max-filesize', str(RESPONSE_CAP), '--user-agent', 'Mozilla/5.0', '--dump-header', str(header), '--output', str(body), '--write-out', '%{json}', page['url']]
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
        row['finished_at'] = now(); write_json(d/'receipt.json', row); rows.append(row)
        write_json(OUT/'capture.json', {'calls': sum(r['request_performed'] for r in rows), 'sources': rows, 'capture_loop_complete': False})
        print(json.dumps({k: row.get(k) for k in ['period', 'role', 'status', 'http_status', 'bytes', 'table_count', 'cell_count', 'error_type']}), flush=True)
        return row
    for page in pages: capture(page)
    directory = capture({'period': '2022Q2', 'role': 'clock_directory', 'url': DIRECTORY}); links = []; candidates = []
    if directory['status'] == 'received':
        parser = Links(); parser.feed((OUT/'raw/019/decoded.html').read_text(encoding='utf-8')); parser.close()
        for link in parser.links:
            text = re.sub(r'\s+', '', unescape(link['text'])); title = re.sub(r'\s+', '', unescape(link['attrs'].get('title', '')))
            if text == CLOCK_TITLE or title == CLOCK_TITLE:
                url = urljoin(DIRECTORY, link['attrs'].get('href', '')); links.append({**link, 'resolved_url': url})
                try:
                    valid_url(url); assert urlsplit(url).path.endswith('.html') and url not in [r['url'] for r in rows]
                    if url not in candidates: candidates.append(url)
                except (AssertionError, ValueError): pass
    write_json(OUT/'clock-discovery.json', {'directory_ref': directory.get('body_ref'), 'target_title': CLOCK_TITLE, 'matched_links': links, 'distinct_unrequested_official_candidates': candidates,
        'followup_performed': len(candidates) == 1, 'rule': plan['source_contract']['conditional_rule']})
    if len(candidates) == 1: capture({'period': '2022Q2', 'role': 'same_report_clock_alias', 'url': candidates[0], 'observed_directory_ref': directory['body_ref']})
    write_json(OUT/'capture.json', {'calls': sum(r['request_performed'] for r in rows), 'sources': rows, 'capture_loop_complete': True})
    received = sum(r['status'] == 'received' for r in rows)
    result = {'status': 'blocked_qualification', 'execution_completed': True, 'received_new_pages': received, 'requested_new_pages': sum(r['request_performed'] for r in rows), 'reused_originals': 5,
        'source_ready_for_development': False, 'candidate_designed': False, 'new_accounts': 0, 'candidate_full_return': None, 'deployment_qualified': False,
        'observed': f'Bounded capture completed with {received} new pages; five Source166 originals restored from NAS. Original-field and own-clock audit outstanding.',
        'explanation': 'Raw capture alone does not prove complete period fields, valid alias equality, survey continuity, first vintage or full actual Base input preparation.',
        'memory_application': routes['memory_application'], 'failure_boundary': 'No A216 design, targets, accounts, returns or power. Preserve all old economic failures and source/cost/exposure limits.',
        'reopen_condition': 'Independent actual raw/clock/survey audit identifies only precise missing-source recovery or full input preparation; reuse all successful originals.',
        'next_action': 'Independently compare full tables, survey wording and own clocks across all 22 periods and each alias; then freeze full actual input preparation or exact missing-source repair before any economic design.'}
    write_json(OUT/'review.json', result)
    for name, obj in pf['code_refs'].items(): assert file_hash(ROOT/name) == obj['sha256']
    for name, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == sha
    bundle = s.freeze_tree(OUT); usage = {'seconds': time.perf_counter()-started, 'data_calls': sum(r['request_performed'] for r in rows), 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]}, usage=usage, reflection={k: result[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    l.decide({'mode': 'waiting_data', 'reason': result['explanation'], 'next_action': result['next_action'], 'resume_condition': result['reopen_condition'], 'evidence_refs': [bundle]})
    report = {'result': result, 'evidence_ref': bundle, 'preparation_ref': prep, 'discovery_ref': discovery, 'source166_ref': record['source_ref'], 'history_ref': record['history_ref'], 'usage': usage, 'handoff': l.handoff(compact=True)}
    p = ROOT/'reports/aer-capacity-full-source.json'; write_json(p, report); obj = s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': report['handoff']['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'collect': collect, 'run': run}[sys.argv[1]]()
