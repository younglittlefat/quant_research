"""Independent Source167 raw cells, original labels, clock and ledger audit."""
from copy import deepcopy
from decimal import Decimal
from html import unescape
from pathlib import Path
import ast
import json
import re
import subprocess
import sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_capacity_full_source import ROOT, OUT as SOURCE, PREP, DISCOVERY, OLD, TRIAL, PARENT, CAP, SECONDS, EXTRA_SECONDS, EXTRA_CALLS, ref, CLOCK_TITLE, DIRECTORY

OUT = ROOT/'artifacts/aer-capacity-full-review-v1'; POST = ROOT/'artifacts/aer-capacity-full-post-v1'
REPORT = 'reports/aer-capacity-full-review.json'; KEY = 'adaptive_etf_rotation/industrial-capacity-full-source-167'
PROJECT = ['tools/aer_capacity_full_source.py', 'tools/aer_capacity_full_review.py', 'docs/adaptive-etf-capacity-full-source.md',
    'reports/aer-capacity-full-source.json', 'reports/aer-capacity-full-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']
EXPLANATION = ('All 22 original capacity periods are present after 20 fixed GETs and five restored Source166 pages. '
    'The 2023Q4 alias agrees with all original cells and supplies January 17 2024 10:00, while 2022Q2 still has only a document date. '
    'Actual directory52 covers October 2022, has no matching title and triggered no 21st GET. Labels and survey scope wording vary; complete actual Base input preparation and strict first-vintage qualification remain absent.')
NEXT = (EXPLANATION+' Reuse every successful original. Find the exact official 2022Q2 same-report release page from observed directory or search evidence, then freeze only that clock repair before full input preparation. '
    'Do not repeat directory52 or guess neighboring page or article IDs; its current contents differ from the search snippet. '
    'Keep all 22 period fields, six Q1 quarter-only reports, other quarter/YTD/annual fields, percentages and change percentage points separate. '
    'Retain the two literal total-row labels and detailed survey-wording timeline, including 2023Q1 110000-plus and the 2024/2025 above-designated-size wording changes. '
    'Exact displayed year-over-year arithmetic matches are not proof of survey-population continuity or first-vintage stability. '
    'Complete actual 565-market/44-carrier/1222-day Base preparation and an explicit field/version/history contract before any A216 design. '
    'I158 accounting productivity and Iter04 trading capacity failures remain closed; a survey label does not establish economic novelty or repair them. '
    'Preserve H67 missing originals and all A200/A212/A215/Source34 failures, old charges/exposures and original scientific gates, with at most two future confirmations each at least 252 unoccurred trading days. No qualified replacement or production change.')


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()
def clean(markup): return re.sub(r'\s+', '', unescape(re.sub(r'<[^>]*>', '', markup)))


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status(); report = read_json(ROOT/'reports/aer-capacity-full-source.json')
    assert before['sha256'] == report['handoff']['ledger_sha256'] and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse', 'HEAD') == PARENT and not OUT.exists(); OUT.mkdir(); objects = {}; references = []
    def bundle(folder, obj):
        manifest = read_json(s.resolve(obj['sha256']))['files']
        for name, item in manifest.items():
            p = s.resolve(item['sha256']); assert file_hash(p) == item['sha256'] and (folder/name).read_bytes() == p.read_bytes()
            assert p.stat().st_size == item['byte_size']; references.append(item); objects[item['sha256']] = p.stat().st_size
        return manifest
    source_members = bundle(SOURCE, report['evidence_ref']); bundle(PREP, report['preparation_ref']); bundle(DISCOVERY, report['discovery_ref'])
    old_members = bundle(OLD, report['source166_ref']); pf = read_json(PREP/'preflight.json')
    for name, obj in pf['code_refs'].items(): assert file_hash(ROOT/name) == obj['sha256']
    for name, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == sha
    source166 = pf['source166_central_record']; assert s.get('history_review', source166['history_review_key']) == (source166['central_body'], source166['history_review_revision'])
    assert pf['source166_post']['git_head'] == PARENT and pf['source166_post']['ledger_sha256'] == read_json(PREP/'lane-before.json')['sha256']
    old = read_json(PREP/'lane-before.json')['state']; state = before['state']; trial = state['trials'][TRIAL]
    assert trial['status'] == 'completed' and trial['outcome']['finding'] == report['result'] and trial['outcome']['evidence_refs'] == [report['evidence_ref']]
    for key, value in old['trials'].items(): assert state['trials'][key] == value
    directions = deepcopy(old['directions'])
    for d in directions.values():
        if d['status'] in ['active', 'proposed', 'converged_positive']: d['status'] = 'prior_mandate'
    for key, value in directions.items(): assert state['directions'][key] == value
    assert len(state['trials']) == len(old['trials'])+1 and len(state['directions']) == len(old['directions'])+1
    assert state['rounds'] == old['rounds'] and state['confirmations'] == old['confirmations']
    assert state['exposures'] == old['exposures']+[{**trial['window'], 'reason': 'planned diagnostic', 'trial_id': TRIAL}]
    assert trial['window'] == {'start': '2021-07-01', 'end': '2026-07-16'}
    expected = deepcopy(l.mandate(old)); expected['budget']['trials'] += 1; expected['budget']['attempts'] += 1; expected['plan_allocation']['engineering'] += 1
    expected['budget']['seconds'] += EXTRA_SECONDS; expected['budget']['data_calls'] += EXTRA_CALLS; expected['requirements_ref'] = read_json(PREP/'mandate.json')['requirements_ref']
    assert l.mandate(state) == expected and state['versions'][:-1] == old['versions'] and expected['plan_allocation'] == {'engineering': 142, 'research': 25}
    delta = {k: state['used'][k]-old['used'][k] for k in old['used']}
    assert delta['trials'] == delta['attempts'] == 1 and delta['data_calls'] == 20 and 0 < delta['seconds'] <= SECONDS
    assert abs(delta['seconds']-report['usage']['seconds']) < 1e-8
    assert delta['storage_bytes'] == report['usage']['storage_bytes'] == sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file()) <= CAP
    reused = read_json(SOURCE/'reused/provenance.json')
    for member in reused['members']:
        assert member['original_ref'] == old_members[member['name']] and file_hash(SOURCE/'reused/source166'/member['name']) == member['original_ref']['sha256']
    searches = []
    for i in range(2):
        result = read_json(DISCOVERY/f'storage-{i:02}.json'); assert result['continuous']['ledger_sha256'] == read_json(PREP/'lane-before.json')['sha256']
        assert not result['legacy']['results_truncated'] and len(result['continuous']['matches']) == 1
        assert result['continuous']['matches'][0]['trial_id'] == 'AER-INDUSTRIAL-CAPACITY-SOURCE-166'
        assert len(result['legacy']['matches']) == (0 if i == 0 else 7)
        searches.append({'query': read_json(DISCOVERY/f'storage-{i:02}-process.json')['query'], 'legacy': len(result['legacy']['matches']), 'continuous': 1,
            'boundary': 'Same Source166 administrative hit; H67 exact history remains controlling, not a new economic result.'})
    calls = read_json(SOURCE/'capture.json'); assert calls['capture_loop_complete'] and calls['calls'] == len(calls['sources']) == 20
    assert [r['url'] for r in calls['sources'][:19]] == [p['url'] for p in pf['pages']]
    originals = read_json(SOURCE/'reused/source166/capture.json')['sources']; assert len(originals) == 5
    assert not set(r['url'] for r in calls['sources']) & set(r['url'] for r in originals)
    pages = [(SOURCE/'raw'/f'{i:03}', r, r['period']) for i, r in enumerate(calls['sources'])]
    pages += [(SOURCE/'reused/source166/raw'/f'{i:03}', r, ['2021Q1', '2021Q4', '2023Q4', '2026Q2', 'method'][i]) for i, r in enumerate(originals)]
    records = []; statistics = []; series = {}; raw_cells = 0; unique_cells = 0; table_occurrences = 0; numeric_values = 0
    for folder, call, period in pages:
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
        nc = sum(len(row) for t in tables for row in t); nu = sum(len(row) for t in unique for row in t)
        assert nc == inspection['cell_count']; raw_cells += nc; unique_cells += nu; table_occurrences += len(tables)
        numbers = [row for t in unique for row in t if len(row) in [3, 5] and all(re.fullmatch(r'[+-]?\d+(?:\.\d+)?', c) for c in row[1:])]
        text = clean(decoded); report_page = period != 'method' and call.get('role') != 'clock_directory'
        meta = {}
        for m in re.findall(r'<meta\b[^>]*>', decoded, re.I):
            attrs = {k.lower(): unescape(v) for k, quote, v in re.findall(r'([\w:-]+)\s*=\s*([\"\x27])(.*?)\2', m, re.S)}
            if 'name' in attrs: meta[attrs['name']] = attrs.get('content', '')
        assert meta == {m['name']: m.get('content', '') for m in inspection['metadata'] if 'name' in m}
        clock_pattern = r'20\d{2}[/\-]\d{2}[/\-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?'
        heading_clocks = sorted(set(c for h in re.findall(r'<h[12]\b[^>]*>(.*?)</h[12]\s*>', decoded, re.I|re.S) for c in re.findall(clock_pattern, unescape(re.sub(r'<[^>]*>', '', h)))))
        visible_clocks = [x for x in inspection['visible_date_strings'] if re.fullmatch(clock_pattern, x)]
        assert heading_clocks == visible_clocks
        clocks = sorted(set(visible_clocks+([meta['PubDate']] if re.fullmatch(clock_pattern, meta.get('PubDate', '')) else [])))
        document_dates = sorted(set(re.findall(r'成文日期(20\d{2}年\d{2}月\d{2}日)', text)))
        definitions = sorted(set(re.findall(r'产能利用率[：:]是指[^。]+。', text)))
        survey = sorted(set(re.findall(r'调查方法及范围(.*?)3[、.]行业分类标准', text)))
        headers = (folder/'headers.txt').read_text(encoding='utf-8'); versions = {name: re.findall(r'^'+re.escape(name)+r':\s*(.+)$', headers, re.I|re.M) for name in ['Date', 'Last-Modified', 'ETag']}
        if report_page:
            assert len(unique) == 1 and len(numbers) == 19 and len(clocks) <= 1
            assert period[:4]+'年'+{'1': '一季度', '2': '二季度', '3': '三季度', '4': '四季度'}[period[-1]] in text
            assert definitions == ['产能利用率：是指实际产出与生产能力（均以价值量计量）的比率。'] and len(survey) == 1
            assert '本调查按季进行，数据未经季节调整。' in survey[0]
            for ordinal, row in enumerate(numbers):
                values = [Decimal(c) for c in row[1:]]; assert all(v.is_finite() for v in values)
                assert len(values) == (2 if period.endswith('Q1') else 4)
                assert all(0 <= values[j] <= 100 for j in range(0, len(values), 2)) and all(-100 <= values[j] <= 100 for j in range(1, len(values), 2))
                statistics.append({'period': period, 'source': str(folder.relative_to(SOURCE)), 'row_ordinal': ordinal, 'literal_label': row[0], 'original_tokens': row[1:],
                    'quarter_utilization_pct': str(values[0]), 'quarter_yoy_change_pp': str(values[1]),
                    'cumulative_utilization_pct': str(values[2]) if len(values) == 4 else None, 'cumulative_yoy_change_pp': str(values[3]) if len(values) == 4 else None,
                    'cumulative_basis': {'1': None, '2': 'YTD_H1', '3': 'YTD_first_three_quarters', '4': 'annual'}[period[-1]]})
                numeric_values += len(values)
            series.setdefault(period, []).append({'source': str(folder.relative_to(SOURCE)), 'numbers': numbers, 'clocks': clocks, 'survey': survey[0], 'unique_table': unique[0]})
        else: assert not tables and not numbers
        records.append({'period': period, 'role': call.get('role'), 'url': call['url'], 'source': str(folder.relative_to(SOURCE)), 'body_ref': call['body_ref'], 'raw_bytes': len(raw),
            'table_occurrences': len(tables), 'raw_cells': nc, 'unique_cells': nu, 'unique_tables': unique, 'numeric_rows': len(numbers),
            'metadata': meta, 'heading_clocks': heading_clocks, 'publication_clocks': clocks, 'visible_dates': inspection['visible_date_strings'], 'document_dates': document_dates,
            'URL_dates': re.findall(r'\d{8}', call['url']), 'HTTP_versions': versions, 'capture_started_at': call['started_at'], 'capture_finished_at': call['finished_at'],
            'definition': definitions, 'survey_text': survey, 'original_source_notes': inspection['source_notes'], 'first_vintage_qualified': False})
    periods = [f'{y}Q{q}' for y in range(2021, 2027) for q in range(1, 5) if y < 2026 or q <= 2]
    assert sorted(series) == periods and len(series['2023Q4']) == 2
    a, b = series['2023Q4']; assert a['numbers'] == b['numbers'] and a['unique_table'] == b['unique_table'] and a['survey'] == b['survey']
    assert a['clocks'] == ['2024/01/17 10:00'] and not b['clocks']
    canonical = {p: v[0] for p, v in sorted(series.items())}; missing = [p for p, v in canonical.items() if not v['clocks']]
    assert missing == ['2022Q2']
    rows_by_period = {p: v['numbers'] for p, v in canonical.items()}; labels = {p: [r[0] for r in rows] for p, rows in rows_by_period.items()}
    assert len(set(tuple(v) for v in labels.values())) == 2 and len(set(tuple(v[1:]) for v in labels.values())) == 1
    assert [p for p, v in labels.items() if v[0] == '规模以上工业'] == ['2024Q2', '2024Q3', '2024Q4']
    arithmetic = []
    for period, rows in rows_by_period.items():
        prior = str(int(period[:4])-1)+period[4:]
        if prior not in rows_by_period: continue
        for ordinal, (current, previous) in enumerate(zip(rows, rows_by_period[prior])):
            for j in range(1, len(current), 2):
                residual = Decimal(current[j])-Decimal(previous[j])-Decimal(current[j+1])
                arithmetic.append({'period': period, 'prior_period': prior, 'row_ordinal': ordinal, 'current_literal_label': current[0], 'prior_literal_label': previous[0],
                    'literal_label_equal': current[0] == previous[0], 'basis': 'quarter' if j == 1 else 'cumulative_same_period',
                    'current_pct': current[j], 'prior_pct': previous[j], 'reported_change_pp': current[j+1], 'residual_pp': str(residual),
                    'semantic_continuity_qualified': False, 'boundary': 'Displayed-value arithmetic only; positional total rows with changed literal labels are separately flagged, never used to certify comparable survey populations.'})
    assert len(arithmetic) == 589 and all(Decimal(r['residual_pp']) == 0 for r in arithmetic)
    assert sum(not r['literal_label_equal'] for r in arithmetic) == 12
    directory = calls['sources'][19]; assert directory['url'] == DIRECTORY and directory['role'] == 'clock_directory'
    decoded = (SOURCE/'raw/019/decoded.html').read_text(encoding='utf-8')
    assert CLOCK_TITLE not in clean(decoded)
    clock_discovery = read_json(SOURCE/'clock-discovery.json'); assert not clock_discovery['matched_links'] and not clock_discovery['distinct_unrequested_official_candidates'] and not clock_discovery['followup_performed']
    assert records[19]['visible_dates'] == ['2022-10-14', '2022-10-24', '2022-10-27', '2022-10-28', '2022-10-30']
    assert canonical['2022Q3']['clocks'] == ['2022/10/24 09:30'] and canonical['2023Q2']['clocks'] == ['2023/07/17 10:00']
    assert canonical['2026Q1']['clocks'] == ['2026/04/16 10:00'] and canonical['2026Q2']['clocks'] == ['2026/07/15 10:00']
    assert '11万余家' in canonical['2023Q1']['survey'] and not records[6]['original_source_notes']['万家']
    assert all('9万家' in canonical[p]['survey'] for p in periods if p.startswith('2021'))
    assert all('11万' in canonical[p]['survey'] for p in periods if not p.startswith('2021'))
    assert not any(n.startswith('run/accounts/') for n in source_members)
    assert not report['result']['source_ready_for_development'] and not report['result']['candidate_designed'] and report['result']['new_accounts'] == 0
    proof = {'source_ref': report['evidence_ref'], 'preparation_ref': report['preparation_ref'], 'discovery_ref': report['discovery_ref'], 'history_ref': report['history_ref'],
        'NAS_references_verified': len(references), 'unique_NAS_objects': len(objects), 'NAS_unique_bytes': sum(objects.values()),
        'new_GETs': 20, 'reused_originals': 5, 'report_original_pages': 23, 'required_periods': 22, 'periods_complete': 22,
        'raw_received_new_bytes': sum(r['bytes'] for r in calls['sources']), 'DOM_table_occurrences': table_occurrences, 'DOM_cells_verified': raw_cells,
        'unique_cells_within_pages': unique_cells, 'all_page_numeric_rows': len(statistics), 'all_page_numeric_values': numeric_values,
        'distinct_period_numeric_rows': sum(len(v) for v in rows_by_period.values()), 'distinct_period_numeric_values': sum(len(r)-1 for rows in rows_by_period.values() for r in rows),
        'Q1_periods_quarter_only': [p for p in periods if p.endswith('Q1')], 'clock_missing_periods': missing,
        'source2023Q4_alias_cells_equal': sum(len(r) for r in a['unique_table']), 'source2023Q4_alias_numeric_values_equal': sum(len(r)-1 for r in a['numbers']),
        'source2023Q4_clock': a['clocks'][0], 'source2022Q2_directory_has_target': False, 'conditional_21st_GET_performed': False,
        'literal_label_sequences': 2, 'total_label_above_designated_periods': ['2024Q2', '2024Q3', '2024Q4'], 'other_industry_labels_stable': 18,
        'year_over_year_original_arithmetic': {'checks': len(arithmetic), 'nonzero_residuals': 0, 'changed_total_labels_checks': 12, 'qualification': 'Arithmetic only; not comparable-population or first-vintage certification.'},
        'source2023Q1_sample_keyword_omission': 'Original source_notes searches 万家 and misses 11万余家; independent full raw survey text retained, not a missing original method.',
        'scope_continuity_qualified': False, 'first_vintage_qualified': False, 'industry_level_ranking_qualified': False, 'full_actual_Base_prepare_completed_for_new_source': False,
        'new_accounts': 0, 'candidate_designed': False, 'candidate_full_return': None, 'budget_delta': delta, 'old_trials_preserved': len(old['trials']),
        'economic_rounds_and_confirmations_unchanged': True, 'temporary_directory_or_browser_created': False, 'next_action': NEXT}
    write_json(OUT/'original-review.json', {'sources': records}); write_json(OUT/'original-statistics.json', {'rows': statistics})
    write_json(OUT/'period-panel.json', {'periods': canonical, 'boundary': 'Original rows and clocks only, no economic provider or continuity qualification.'})
    write_json(OUT/'year-over-year-arithmetic.json', {'checks': arithmetic}); write_json(OUT/'history-readback.json', {'queries': searches})
    write_json(OUT/'readback.json', proof); write_json(OUT/'lane-before-audit.json', before); write_json(OUT/'NAS-objects.json', {'references': references, 'objects': objects})
    assert l.status() == before
    print(json.dumps({k: v for k, v in proof.items() if k not in ['next_action', 'history_ref']}, ensure_ascii=False), flush=True)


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
        'resume_condition': 'One exact 2022Q2 official release-clock gap, then full field/version and actual 44-carrier Base input preparation before any A216.',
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
    h = l.handoff(compact=True); assert h['next_round'] == 216 and h['lease'] is None and not h['pending_trials'] and h['plan_allocation'] == {'engineering': 142, 'research': 25}
    assert not POST.exists(); POST.mkdir(); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    proof = {'git_head': git('rev-parse', 'HEAD'), 'parent': PARENT, 'ledger_sha256': report['ledger_sha256'], 'git_clean': True, 'project_hashes_match': True, 'report_ref': obj, 'handoff': h}
    write_json(POST/'validation.json', proof); bundle = s.freeze_tree(POST)
    print(json.dumps({'post_ref': bundle, 'git_head': proof['git_head'], 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'audit': audit, 'publish': publish, 'post': post}[sys.argv[1]]()
