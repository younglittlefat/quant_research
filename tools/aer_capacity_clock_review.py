"""Independent Source168 catalog, same-report cells and original clock audit."""
from copy import deepcopy
from decimal import Decimal
from html import unescape
from pathlib import Path
from urllib.parse import urljoin
import ast
import json
import re
import subprocess
import sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_capacity_clock_source import ROOT, OUT as SOURCE, PREP, DISCOVERY, TRIAL, PARENT, CAP, SECONDS, EXTRA_CALLS, ref, TITLE, CATALOG, DETAIL

OUT = ROOT/'artifacts/aer-capacity-clock-review-v1'; POST = ROOT/'artifacts/aer-capacity-clock-post-v1'
REPORT = 'reports/aer-capacity-clock-review.json'; KEY = 'adaptive_etf_rotation/industrial-capacity-clock-source-168'
PROJECT = ['tools/aer_capacity_clock_source.py', 'tools/aer_capacity_clock_review.py', 'docs/adaptive-etf-capacity-clock-source.md',
    'reports/aer-capacity-clock-source.json', 'reports/aer-capacity-clock-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']
EXPLANATION = ('Two fixed GETs verify the actual catalog56 anchor and the 2022Q2 same-report alias: all 102 original cells, 76 numeric values and survey wording agree. '
    'Own-page July 15 2022 10:00 supplies the sole remaining release-clock gap; all 22 period originals and page clocks are present. '
    'Survey scope, literal labels, nonseasonality and historical first-vintage limits remain; full actual Base input preparation and A216 design have not occurred.')
NEXT = (EXPLANATION+' Reuse Source167 all original reports and Source168 clock alias, with their exact NAS references and preserved old date-only page. '
    'Freeze the complete original field/units/period/depth/survey/version contract, then restore all 565 market members and actually prepare the 44-carrier 1222-day Base on 2021-07-01 through 2026-07-16 before any economic design. '
    'Keep quarter utilization and reported year-over-year percentage points distinct from half-year/first-three-quarter/annual fields; do not average or subtract utilization rates to reconstruct unobserved quantities. '
    'Literal total labels change in 2024Q2-Q4 and sample/above-designated-size wording varies: prove any normalization or restrict admission explicitly, never silently merge. '
    'Specify both page-publication-conditional and actual-capture version views, preserve first-vintage uncertainty and original non-seasonally-adjusted scope. '
    'Any extra lag or year-over-year level depth must be complete before proposal; existing 22 periods only qualify their original released fields after actual daily preparation. '
    'Preserve H67 I158/Iter04 and Source34/A200/A212/A215 failures and all source errors, charges, historical exposures and gates; no new economic quota for data preparation. '
    'At most two future confirmations each require at least 252 unoccurred trading days. Same central ledger only; no qualified replacement, new account or production change.')


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()
def clean(markup): return re.sub(r'\s+', '', unescape(re.sub(r'<[^>]*>', '', markup)))


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status(); report = read_json(ROOT/'reports/aer-capacity-clock-source.json')
    assert before['sha256'] == report['handoff']['ledger_sha256'] and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse', 'HEAD') == PARENT and not OUT.exists(); OUT.mkdir(); objects = {}; references = []
    def check(p, obj):
        raw = s.resolve(obj['sha256']); assert file_hash(raw) == obj['sha256'] and raw.read_bytes() == p.read_bytes()
        if 'byte_size' in obj: assert raw.stat().st_size == obj['byte_size']
        references.append(obj); objects[obj['sha256']] = raw.stat().st_size
    def bundle(folder, obj):
        m = read_json(s.resolve(obj['sha256']))['files']
        for name, item in m.items(): check(folder/name, item)
        return m
    source_members = bundle(SOURCE, report['evidence_ref']); bundle(PREP, report['preparation_ref']); bundle(DISCOVERY, report['discovery_ref'])
    pf = read_json(PREP/'preflight.json'); prior = pf['source167_record']
    assert s.get('history_review', prior['history_review_key']) == (prior['central_body'], prior['history_review_revision'])
    assert pf['source167_post']['git_head'] == PARENT and pf['source167_post']['ledger_sha256'] == prior['ledger_sha256']
    sm = read_json(s.resolve(report['source167_ref']['sha256']))['files']; rm = read_json(s.resolve(report['review167_ref']['sha256']))['files']
    for c in read_json(SOURCE/'input-provenance.json')['copies']:
        assert c['original_ref'] == (sm if c['group'] == 'source167' else rm)[c['name']]
        check(SOURCE/'inputs'/c['group']/c['name'], c['original_ref'])
    for name, obj in pf['code_refs'].items(): assert file_hash(ROOT/name) == obj['sha256']
    for name, digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == digest
    old = read_json(PREP/'lane-before.json')['state']; state = before['state']; trial = state['trials'][TRIAL]
    assert trial['status'] == 'completed' and trial['outcome']['finding'] == report['result'] and trial['outcome']['evidence_refs'] == [report['evidence_ref']]
    for key, value in old['trials'].items(): assert state['trials'][key] == value
    expected_directions = deepcopy(old['directions'])
    for d in expected_directions.values():
        if d['status'] in ['active', 'proposed', 'converged_positive']: d['status'] = 'prior_mandate'
    for key, value in expected_directions.items(): assert state['directions'][key] == value
    assert len(state['trials']) == len(old['trials'])+1 and len(state['directions']) == len(old['directions'])+1
    assert state['rounds'] == old['rounds'] and state['confirmations'] == old['confirmations']
    assert state['exposures'] == old['exposures']+[{**trial['window'], 'reason': 'planned diagnostic', 'trial_id': TRIAL}]
    assert trial['window'] == {'start': '2021-07-01', 'end': '2026-07-16'}
    expected = deepcopy(l.mandate(old)); expected['budget']['trials'] += 1; expected['budget']['attempts'] += 1; expected['plan_allocation']['engineering'] += 1
    expected['budget']['data_calls'] += EXTRA_CALLS; expected['requirements_ref'] = read_json(PREP/'mandate.json')['requirements_ref']
    assert l.mandate(state) == expected and state['versions'][:-1] == old['versions'] and expected['plan_allocation'] == {'engineering': 143, 'research': 25}
    delta = {k: state['used'][k]-old['used'][k] for k in old['used']}
    assert delta['trials'] == delta['attempts'] == 1 and delta['data_calls'] == 2 and 0 < delta['seconds'] <= SECONDS
    assert abs(delta['seconds']-report['usage']['seconds']) < 1e-8
    assert delta['storage_bytes'] == report['usage']['storage_bytes'] == sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file()) <= CAP
    calls = read_json(SOURCE/'capture.json'); assert calls['complete'] and calls['calls'] == 2
    assert [r['url'] for r in calls['sources']] == [CATALOG, DETAIL]
    old_folder = SOURCE/'inputs/source167/raw/003'; old_call = read_json(old_folder/'receipt.json')
    assert old_call['period'] == '2022Q2' and old_call['url'] != DETAIL
    pages = [(SOURCE/'raw'/f'{i:03}', r) for i, r in enumerate(calls['sources'])]+[(old_folder, old_call)]
    records = []; total_cells = 0
    for folder, call in pages:
        raw = (folder/'response.body').read_bytes(); decoded = (folder/'decoded.html').read_text(encoding='utf-8'); inspection = read_json(folder/'inspection.json')
        assert call['status'] == 'received' and call['http_status'] == 200 and call['returncode'] == 0 and call['redirects'] == 0
        assert file_hash(folder/'response.body') == call['body_ref']['sha256'] and len(raw) == call['bytes'] and decoded == raw.decode(inspection['encoding'])
        curl = read_json(folder/'curl-stdout.json'); assert curl['http_code'] == 200 and curl['num_redirects'] == 0 and curl['ssl_verify_result'] == 0
        tables = []
        for table in re.findall(r'<table\b[^>]*>(.*?)</table\s*>', decoded, re.I|re.S):
            rows = []
            for row in re.findall(r'<tr\b[^>]*>(.*?)</tr\s*>', table, re.I|re.S):
                cells = [clean(c) for c in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]\s*>', row, re.I|re.S)]
                if cells: rows.append(cells)
            if rows: tables.append(rows)
        assert tables == inspection['regex_tables'] == [[[c['text'] for c in row] for row in t] for t in inspection['tables']]
        assert inspection['two_table_parsers_equal'] and inspection['nested_tables'] == 0
        unique = []
        for t in tables:
            if t not in unique: unique.append(t)
        cells = sum(len(r) for t in tables for r in t); assert cells == inspection['cell_count']; total_cells += cells
        numbers = [r for t in unique for r in t if len(r) == 5 and all(re.fullmatch(r'[+-]?\d+(?:\.\d+)?', c) for c in r[1:])]
        meta = {x['name']: x.get('content', '') for x in inspection['metadata'] if 'name' in x}; text = clean(decoded)
        clock_pattern = r'20\d{2}[/\-]\d{2}[/\-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?'
        heading_clocks = sorted(set(c for h in re.findall(r'<h[12]\b[^>]*>(.*?)</h[12]\s*>', decoded, re.I|re.S) for c in re.findall(clock_pattern, unescape(re.sub(r'<[^>]*>', '', h)))))
        assert heading_clocks == [x for x in inspection['visible_date_strings'] if re.fullmatch(clock_pattern, x)]
        survey = sorted(set(re.findall(r'调查方法及范围(.*?)3[、.]行业分类标准', text)))
        document_dates = sorted(set(re.findall(r'成文日期(20\d{2}年\d{2}月\d{2}日)', text)))
        for row in numbers:
            values = [Decimal(c) for c in row[1:]]; assert all(v.is_finite() for v in values) and all(0 <= values[i] <= 100 for i in [0, 2])
        headers = (folder/'headers.txt').read_text(encoding='utf-8'); versions = {name: re.findall(r'^'+re.escape(name)+r':\s*(.+)$', headers, re.I|re.M) for name in ['Date', 'Last-Modified', 'ETag']}
        records.append({'source': str(folder.relative_to(SOURCE)), 'url': call['url'], 'role': call.get('role'), 'body_ref': call['body_ref'], 'raw_bytes': len(raw),
            'table_occurrences': len(tables), 'DOM_cells': cells, 'unique_tables': unique, 'numeric_rows': numbers, 'heading_clocks': heading_clocks, 'PubDate': meta.get('PubDate'),
            'document_dates': document_dates, 'survey': survey, 'URL_dates': re.findall(r'\d{8}', call['url']), 'HTTP_versions': versions,
            'capture_started_at': call['started_at'], 'capture_finished_at': call['finished_at'], 'first_vintage_qualified': False})
    catalog, alias, original = records
    assert not catalog['unique_tables'] and alias['unique_tables'] == original['unique_tables']
    assert alias['numeric_rows'] == original['numeric_rows'] and len(alias['numeric_rows']) == 19 and sum(len(r)-1 for r in alias['numeric_rows']) == 76
    assert sum(len(r) for r in alias['unique_tables'][0]) == 102 and total_cells == 306
    assert alias['survey'] == original['survey'] and len(alias['survey']) == 1 and '11万家左右' in alias['survey'][0]
    assert alias['heading_clocks'] == ['2022/07/15 10:00'] and not original['heading_clocks'] and original['PubDate'] is None
    assert original['document_dates'] == ['2022年07月15日'] and '20230203' in alias['URL_dates']
    catalog_html = (SOURCE/'raw/000/decoded.html').read_text(encoding='utf-8'); links = []
    for attrs, body in re.findall(r'<a\b([^>]*)>(.*?)</a\s*>', catalog_html, re.I|re.S):
        attributes = {k.lower(): unescape(v) for k, quote, v in re.findall(r'([\w:-]+)\s*=\s*([\"\x27])(.*?)\2', attrs, re.S)}
        if clean(body) == TITLE or clean(attributes.get('title', '')) == TITLE:
            links.append({'title': clean(body), 'title_attr': attributes.get('title'), 'href': attributes.get('href'), 'resolved_url': urljoin(CATALOG, attributes.get('href', ''))})
    assert links and set(x['resolved_url'] for x in links) == {DETAIL}
    panel = read_json(SOURCE/'inputs/review167/period-panel.json')['periods']; assert len(panel) == 22
    assert panel['2022Q2']['numbers'] == original['numeric_rows'] and not panel['2022Q2']['clocks']
    clocks = []
    for period, p in sorted(panel.items()):
        values = alias['heading_clocks'] if period == '2022Q2' else p['clocks']; assert len(values) == 1
        clocks.append({'period': period, 'own_page_clock': values[0], 'source_bundle': report['evidence_ref'] if period == '2022Q2' else report['source167_ref'],
            'source_folder': 'raw/001' if period == '2022Q2' else p['source'], 'fields_from_original_source167': p['source'], 'first_vintage_qualified': False})
    route = read_json(DISCOVERY/'browser-discovery.json'); assert route['temporary_tab_closed'] and not route['final_browser_tabs']
    assert not any(n.startswith('run/accounts/') for n in source_members) and report['result']['new_accounts'] == 0 and not report['result']['candidate_designed']
    proof = {'source_ref': report['evidence_ref'], 'preparation_ref': report['preparation_ref'], 'discovery_ref': report['discovery_ref'], 'history_ref': report['history_ref'],
        'source167_ref': report['source167_ref'], 'review167_ref': report['review167_ref'], 'NAS_references_verified': len(references), 'unique_NAS_objects': len(objects), 'NAS_unique_bytes': sum(objects.values()),
        'new_GETs': 2, 'new_raw_bytes': sum(r['bytes'] for r in calls['sources']), 'actual_catalog_anchor_verified': True, 'DOM_cells_verified': total_cells,
        'same_report_cells_equal': 102, 'same_report_numeric_rows_equal': 19, 'same_report_numeric_values_equal': 76, 'same_report_survey_text_equal': True,
        'source2022Q2_own_page_clock': alias['heading_clocks'][0], 'old_document_date_preserved': original['document_dates'][0],
        'all_original_periods': 22, 'all_period_clocks': len(clocks), 'remaining_clock_gaps': [], 'original_fields_changed': 0,
        'full_actual_Base_prepare_completed_for_new_source': False, 'scope_continuity_qualified': False, 'first_vintage_qualified': False, 'candidate_designed': False, 'candidate_full_return': None, 'new_accounts': 0,
        'budget_delta': delta, 'old_trials_preserved': len(old['trials']), 'economic_rounds_and_confirmations_unchanged': True,
        'temporary_browser_tabs_created': 1, 'temporary_browser_tabs_closed': 1, 'temporary_directories_created': 0, 'next_action': NEXT}
    write_json(OUT/'original-review.json', {'sources': records, 'catalog_target_anchors': links}); write_json(OUT/'clock-inventory.json', {'periods': clocks})
    write_json(OUT/'readback.json', proof); write_json(OUT/'lane-before-audit.json', before); write_json(OUT/'NAS-objects.json', {'references': references, 'objects': objects})
    assert l.status() == before
    print(json.dumps({k: v for k, v in proof.items() if k != 'next_action'}, ensure_ascii=False), flush=True)


def publish():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = read_json(OUT/'lane-before-audit.json'); assert l.status() == before
    proof = read_json(OUT/'readback.json')
    for name in PROJECT:
        data = (ROOT/name).read_bytes(); text = data.decode('utf-8-sig'); assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
        p = OUT/'project'/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True); bundle = s.freeze_tree(OUT)
    for name, obj in read_json(s.resolve(bundle['sha256']))['files'].items(): assert (OUT/name).read_bytes() == s.resolve(obj['sha256']).read_bytes()
    body = {'category': 'administrative_source_review', 'source_ref': proof['source_ref'], 'review_ref': bundle, 'readback': proof, 'next_action': NEXT}
    revision = s.seed('history_review', KEY, body); assert s.get('history_review', KEY) == (body, revision)
    reflection = deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update(trial_id=TRIAL, pending=False, observed=EXPLANATION, explanation=EXPLANATION, next_action=NEXT,
        learning_refs=[bundle, proof['history_ref']], independent_source_readback=ref(OUT/'readback.json'))
    l.reflect(reflection); reflected = l.status(); a = deepcopy(before['state']); b = deepcopy(reflected['state'])
    assert b['trials'][TRIAL]['reflections'][:-1] == a['trials'][TRIAL].get('reflections', []) and b['trials'][TRIAL]['reflections'][-1] == reflection
    for x in (a, b):
        x['trials'][TRIAL].pop('reflection', None); x['trials'][TRIAL].pop('reflections', None); x.pop('next_action', None); x.pop('next_reason', None)
    assert a == b
    l.decide({'mode': 'waiting_data', 'reason': EXPLANATION, 'next_action': NEXT,
        'resume_condition': 'All 22 original page clocks are verified; freeze complete field/version/depth qualification and actual 44-carrier Base input preparation before any A216.',
        'history_review': {'kind': 'history_review', 'key': KEY, 'revision': revision}, 'evidence_refs': [bundle, proof['source_ref']]})
    after = l.status(); a = deepcopy(reflected['state']); b = deepcopy(after['state'])
    for x in (a, b):
        for k in ['mode', 'next_action', 'next_reason', 'resume_condition', 'notifications']: x.pop(k, None)
    assert a == b
    report = {'source_ref': proof['source_ref'], 'review_ref': bundle, 'history_ref': proof['history_ref'], 'central_body': body,
        'history_review_key': KEY, 'history_review_revision': revision, 'ledger_sha256': after['sha256'], 'readback': proof, 'handoff': l.handoff(compact=True)}
    write_json(ROOT/REPORT, report); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'review_ref': bundle, 'ledger_sha256': report['ledger_sha256']}), flush=True)


def post():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); report = read_json(ROOT/REPORT)
    assert l.status()['sha256'] == report['ledger_sha256'] and s.get('history_review', KEY) == (report['central_body'], report['history_review_revision'])
    assert not git('status', '--porcelain') and git('rev-parse', 'HEAD^') == PARENT
    assert set(git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()) == set(PROJECT+[REPORT])
    members = read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name) == members['project/'+name]['sha256']
    h = l.handoff(compact=True); assert h['next_round'] == 216 and h['lease'] is None and not h['pending_trials'] and h['plan_allocation'] == {'engineering': 143, 'research': 25}
    assert not POST.exists(); POST.mkdir(); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    proof = {'git_head': git('rev-parse', 'HEAD'), 'parent': PARENT, 'ledger_sha256': report['ledger_sha256'], 'git_clean': True, 'project_hashes_match': True, 'report_ref': obj, 'handoff': h}
    write_json(POST/'validation.json', proof); bundle = s.freeze_tree(POST)
    print(json.dumps({'post_ref': bundle, 'git_head': proof['git_head'], 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'audit': audit, 'publish': publish, 'post': post}[sys.argv[1]]()
