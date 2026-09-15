"""Independent original-table, survey-clock and ledger audit of Source166."""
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
from aer_capacity_source import ROOT, OUT as SOURCE, PREP, HISTORY, TRIAL, PARENT, CAP, SECONDS, ref

OUT = ROOT/'artifacts/aer-capacity-source-review-v1'; POST = ROOT/'artifacts/aer-capacity-source-post-v1'
REPORT = 'reports/aer-capacity-source-review.json'; KEY = 'adaptive_etf_rotation/industrial-capacity-source-166'
PROJECT = ['tools/aer_capacity_source.py', 'tools/aer_capacity_source_review.py', 'docs/adaptive-etf-capacity-source.md',
    'reports/aer-capacity-source.json', 'reports/aer-capacity-source-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']
EXPLANATION = ('Five original NBS pages verified, with 530 table cells, 367 distinct within-page cells and 266 numeric values across four reports. '
    'Only four of 22 required periods are present; 2023Q4 has a document date but no supported release time. Other visible/metadata clocks and survey scope differences are retained. '
    'No complete source history, new actual Base preparation, A216 design or deployment qualification.')
NEXT = (EXPLANATION+' Reuse all five Source166 originals. Freeze a bounded continuation for the missing 18 quarters of 2021Q1 through 2026Q2 and '
    'the specific 2023Q4 publication-clock gap, using exact observed official routes before GET. H67 already observed 2021Q2/Q3 source links; discover other exact routes without guessing. '
    'Keep quarter versus YTD/annual percentages and percentage-point changes separate; source totals cannot be reconstructed by adding industry ratios. '
    'Value-based respondent utilization, annual sample rotation, 90000/110000 sample wording, above-designated-size wording and unknown population continuity need explicit treatment. '
    'Retain unadjusted seasonality and industry noncomparability; no generic 80% threshold or cross-industry level ranking. '
    'Method image equations were not fetched under the five-page contract; prose explains aggregation but does not supply micro weights or physical productive capacity. '
    'The 2025 method page cannot be backdated to its 2023 URL. The Chinese 2026Q2 metadata clock is July 15 10:00, not the English July 16 date. '
    'All actual fields, versions, required history and complete 565-market/44-carrier/1222-day Base inputs must pass before any economic proposal. '
    'I158 accounting-productivity failures are not repaired by substituting a survey label; independently justify economic transmission or an evidenced consumed-source change. '
    'Preserve H67 gaps, Source34, A200/A212/A215 and all old charges, exposures, scientific gates and at most two future confirmations of at least 252 unoccurred trading days. '
    'Same ledger only; source work is engineering, no qualified replacement.')


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()
def clean(markup): return re.sub(r'\s+', '', unescape(re.sub(r'<[^>]*>', '', markup)))


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status(); report = read_json(ROOT/'reports/aer-capacity-source.json')
    assert before['sha256'] == report['handoff']['ledger_sha256'] and before['state']['lease'] is None and not l.handoff(compact=True)['pending_trials']
    assert git('rev-parse', 'HEAD') == PARENT and not OUT.exists(); OUT.mkdir(); objects = {}; references = []
    def check(p, obj):
        original = s.resolve(obj['sha256']); assert file_hash(original) == obj['sha256'] and p.read_bytes() == original.read_bytes()
        if 'byte_size' in obj: assert original.stat().st_size == obj['byte_size']
        objects[obj['sha256']] = original.stat().st_size; references.append(obj)
    manifests = {}
    for folder, obj in [(SOURCE, report['evidence_ref']), (PREP, report['preparation_ref']), (HISTORY, report['history_ref'])]:
        m = read_json(s.resolve(obj['sha256']))['files']; manifests[folder.name] = m
        for name, item in m.items(): check(folder/name, item)
    pf = read_json(PREP/'preflight.json')
    for name, obj in pf['code_refs'].items(): assert file_hash(ROOT/name) == obj['sha256']
    for name, sha in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == sha
    h67 = read_json(ROOT/'reports/aer-capacity-history-review.json')
    assert s.get('history_review', h67['history_review_key']) == (h67['central_body'], h67['history_review_revision'])
    assert pf['history_ref'] == h67['history_ref'] and pf['history_review_ref'] == h67['review_ref'] and pf['history_post']['git_head'] == PARENT
    old = read_json(PREP/'lane-before.json')['state']; state = before['state']; trial = state['trials'][TRIAL]
    assert trial['status'] == 'completed' and trial['outcome']['finding'] == report['result'] and trial['outcome']['evidence_refs'] == [report['evidence_ref']]
    for key, value in old['trials'].items(): assert state['trials'][key] == value
    for key, value in old['directions'].items():
        expected = deepcopy(value)
        if expected['status'] in ['active', 'proposed', 'converged_positive']: expected['status'] = 'prior_mandate'
        assert state['directions'][key] == expected
    assert len(state['trials']) == len(old['trials'])+1 and state['rounds'] == old['rounds'] and state['confirmations'] == old['confirmations']
    assert state['exposures'] == old['exposures']+[{**trial['window'], 'reason': 'planned diagnostic', 'trial_id': TRIAL}]
    assert trial['window'] == {'start': '2021-07-01', 'end': '2026-07-16'}
    expected = deepcopy(l.mandate(old)); expected['budget']['trials'] += 1; expected['budget']['attempts'] += 1; expected['plan_allocation']['engineering'] += 1
    expected['requirements_ref'] = read_json(PREP/'mandate.json')['requirements_ref']; assert l.mandate(state) == expected and state['versions'][:-1] == old['versions']
    assert expected['plan_allocation'] == {'engineering': 141, 'research': 25}
    delta = {k: state['used'][k]-old['used'][k] for k in old['used']}
    assert delta['trials'] == delta['attempts'] == 1 and delta['data_calls'] == 5 and 0 < delta['seconds'] <= SECONDS
    assert abs(delta['seconds']-report['usage']['seconds']) < 1e-8
    assert delta['storage_bytes'] == sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file()) == report['usage']['storage_bytes'] <= CAP
    capture = read_json(SOURCE/'capture.json'); assert capture['complete'] and capture['calls'] == len(capture['sources']) == 5
    records = []; statistics = []; raw_cells = 0; unique_cells = 0; tables_count = 0; number_count = 0; industry_labels = None
    for i, (call, page) in enumerate(zip(capture['sources'], pf['pages'])):
        d = SOURCE/'raw'/f'{i:03}'; raw = (d/'response.body').read_bytes(); decoded = (d/'decoded.html').read_text(encoding='utf-8'); inspection = read_json(d/'inspection.json')
        assert call['url'] == page['url'] and call['role'] == page['role'] and call['status'] == 'received' and call['http_status'] == 200 and call['returncode'] == 0 and call['redirects'] == 0
        assert file_hash(d/'response.body') == call['body_ref']['sha256'] and len(raw) == call['bytes'] and decoded == raw.decode(inspection['encoding'])
        curl = read_json(d/'curl-stdout.json'); assert curl['http_code'] == 200 and curl['num_redirects'] == 0 and curl['ssl_verify_result'] == 0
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
        assert nc == inspection['cell_count']; raw_cells += nc; unique_cells += nu; tables_count += len(tables)
        labels = []; numeric = []
        for ti, table in enumerate(unique):
            for ri, row in enumerate(table):
                if len(row) not in [3, 5] or not all(re.fullmatch(r'[+-]?\d+(?:\.\d+)?', c) for c in row[1:]): continue
                values = [Decimal(c) for c in row[1:]]; assert all(v.is_finite() for v in values)
                assert all(0 <= values[j] <= 100 for j in range(0, len(values), 2))
                assert all(-100 <= values[j] <= 100 for j in range(1, len(values), 2))
                labels.append(row[0]); numeric.append(row[1:]); number_count += len(values)
                statistics.append({'source_index': i, 'period': page['role'], 'unique_table': ti, 'row': ri, 'industry': row[0],
                    'quarter_utilization_pct': str(values[0]), 'quarter_yoy_change_pp': str(values[1]),
                    'cumulative_utilization_pct': str(values[2]) if len(values) == 4 else None, 'cumulative_yoy_change_pp': str(values[3]) if len(values) == 4 else None,
                    'cumulative_basis': 'annual' if page['role'].endswith('Q4') else 'YTD_H1' if len(values) == 4 else None})
        if i < 4:
            assert len(unique) == 1 and len(labels) == 19
            if industry_labels is None: industry_labels = labels
            else: assert labels == industry_labels
            assert all(len(r) == (2 if i == 0 else 4) for r in numeric)
        else: assert not tables and not labels
        meta = {m['name']: m.get('content', '') for m in inspection['metadata'] if 'name' in m}
        visible = inspection['visible_date_strings']; publication = meta.get('PubDate'); text = clean(decoded)
        document_dates = re.findall(r'成文日期(20\d{2}年\d{2}月\d{2}日)', text)
        notes = {k: list(dict.fromkeys(v)) for k, v in inspection['source_notes'].items()}
        if i < 4:
            assert notes['实际产出'][0] == '产能利用率：是指实际产出与生产能力（均以价值量计量）的比率。'
            assert notes['季节'] == ['本调查按季进行，数据未经季节调整。']
        headers = (d/'headers.txt').read_text(encoding='utf-8')
        versions = {name: re.findall(r'^'+re.escape(name)+r':\s*(.+)$', headers, re.I|re.M) for name in ['Date', 'Last-Modified', 'ETag']}
        records.append({'source_index': i, 'period': page['role'], 'url': page['url'], 'body_ref': call['body_ref'], 'raw_bytes': len(raw),
            'table_occurrences': len(tables), 'unique_tables': len(unique), 'raw_cells': nc, 'unique_cells': nu,
            'unique_table_text': unique, 'numeric_rows': len(labels), 'visible_dates': visible, 'PubDate': publication,
            'document_dates': document_dates, 'URL_dates': re.findall(r'\d{8}', page['url']), 'HTTP_versions': versions,
            'capture_started_at': call['started_at'], 'capture_finished_at': call['finished_at'], 'method_notes': notes,
            'publication_time_present': bool(visible or publication), 'first_vintage_qualified': False})
    assert raw_cells == 530 and unique_cells == 367 and tables_count == 6 and len(statistics) == 76 and number_count == 266
    assert records[0]['visible_dates'] == ['2021/04/16 10:00'] and records[1]['visible_dates'] == ['2022/01/17 10:00']
    assert records[2]['visible_dates'] == [] and records[2]['PubDate'] is None and records[2]['document_dates'] == ['2024年01月17日']
    assert records[3]['visible_dates'] == [] and records[3]['PubDate'] == '2026/07/15 10:00' and records[3]['document_dates'] == ['2026年07月15日']
    assert records[4]['visible_dates'] == ['2025/03/20 10:00'] and records[4]['PubDate'] == '2025/03/20 10:00' and '20230101' in records[4]['URL_dates']
    assert all(any('9万家' in p for p in r['method_notes']['万家']) for r in records[:2])
    assert all(any('11万家' in p for p in r['method_notes']['万家']) for r in records[2:4])
    assert '规模以上' not in records[2]['method_notes']['万家'][0] and '规模以上' in records[3]['method_notes']['万家'][0]
    method = records[4]['method_notes']; assert any('60％以上' in p for p in method['万家']) and any('不宜将不同行业' in p for p in method['季节'])
    assert any('企业填写' in p and '权重' in p for p in method['权重'])
    result = report['result']; assert result['received_originals'] == 5 and not result['source_ready_for_development'] and not result['candidate_designed']
    assert not any(n.startswith('run/accounts/') for n in manifests[SOURCE.name])
    proof = {'source_ref': report['evidence_ref'], 'preparation_ref': report['preparation_ref'], 'history_ref': report['history_ref'],
        'NAS_references_verified': len(references), 'unique_NAS_objects': len(objects), 'NAS_unique_bytes': sum(objects.values()),
        'requested_originals': 5, 'received_originals': 5, 'raw_received_bytes': sum(r['raw_bytes'] for r in records), 'DOM_table_occurrences': tables_count,
        'unique_tables_within_pages': 4, 'DOM_cells_verified': raw_cells, 'unique_cells_within_pages': unique_cells, 'numeric_rows': len(statistics), 'numeric_values': number_count,
        'stable_industry_label_rows': 19, 'original_periods': ['2021Q1', '2021Q4', '2023Q4', '2026Q2'], 'required_periods': 22, 'remaining_periods': 18,
        'quarter_vs_annual_YTD_columns_separate': True, 'quarterly_not_seasonally_adjusted': True, 'source2023Q4_missing_publication_time': True,
        'source2026Q2_metadata_clock': '2026/07/15 10:00', 'method_URL_and_publication_difference_preserved': True,
        'scope_continuity_qualified': False, 'industry_level_ranking_qualified': False, 'micro_weights_or_physical_capacity_available': False,
        'method_image_equations_fetched': False, 'aggregate_reconstruction': 'Not computed: original micro weights and capacity/value observations are not supplied; industry percentages are not additive.',
        'first_vintage_qualified': False, 'full_actual_Base_prepare_completed_for_new_source': False, 'new_accounts': 0, 'candidate_designed': False,
        'candidate_full_return': None, 'budget_delta': delta, 'old_trials_preserved': len(old['trials']), 'economic_rounds_and_confirmations_unchanged': True,
        'temporary_directory_or_browser_created': False, 'next_action': NEXT}
    write_json(OUT/'original-review.json', {'sources': records}); write_json(OUT/'original-statistics.json', {'rows': statistics})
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
        'resume_condition': 'Bounded same-ledger completion of missing original quarters, explicit survey scope and the exact 2023Q4 publication-clock gap; complete real inputs before any A216 design.',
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
    h = l.handoff(compact=True); assert h['next_round'] == 216 and h['lease'] is None and not h['pending_trials'] and h['plan_allocation'] == {'engineering': 141, 'research': 25}
    assert not POST.exists(); POST.mkdir(); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    proof = {'git_head': git('rev-parse', 'HEAD'), 'parent': PARENT, 'ledger_sha256': report['ledger_sha256'], 'git_clean': True, 'project_hashes_match': True, 'report_ref': obj, 'handoff': h}
    write_json(POST/'validation.json', proof); bundle = s.freeze_tree(POST)
    print(json.dumps({'post_ref': bundle, 'git_head': proof['git_head'], 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'audit': audit, 'publish': publish, 'post': post}[sys.argv[1]]()
