"""Independent Source169 full raw input, version and actual Base acceptance."""
from copy import deepcopy
from decimal import Decimal
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
import ast
import json
import re
import subprocess
import sys
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_capacity_input_source import ROOT, OUT as SOURCE, PREP, RECOVERY, TRIAL, DIRECTION, OLD_DIRECTION, PARENT, CAP, SECONDS, EXTRA_STORAGE, CODE, FIELDS, ADMITTED_FIELDS, PERIODS, ref

OUT = ROOT/'artifacts/aer-capacity-input-review-v1'; POST = ROOT/'artifacts/aer-capacity-input-post-v1'
REPORT = 'reports/aer-capacity-input-review.json'; KEY = 'adaptive_etf_rotation/industrial-capacity-actual-input-source-169'
PROJECT = ['tools/aer_capacity_input_source.py', 'tools/aer_capacity_input_prepare.py', 'tools/aer_capacity_input_review.py', 'docs/adaptive-etf-capacity-input-source.md',
    'reports/aer-capacity-input-source.json', 'reports/aer-capacity-input-review.md', 'docs/agent-handoff.md', 'docs/development-plan.md']
EXPLANATION = ('Source169 restored760NAS members with0GET and actually prepared the complete44-carrier1222-day Base through July16 2026. '
    'All53768target and component-mask cells agree, and9permission receipts are verified within8000points. '
    'All22original capacity reports/1444values and own clocks are retained;38quarter fields are projected and36stable-literal industry fields conditionally admitted. '
    'The page-publication view is complete; the actual-capture view has0historically usable days. Total-label changes, cumulative fields and survey/first-vintage limits remain unqualified.')
NEXT = (EXPLANATION+' Use a fresh central storage search and reopen exact old definitions before any A216 proposal. '
    'The prior H67 I158 accounting productivity and gross-margin failures, Iter04 ETF trading-capacity failures, Source34 and A200/A212/A215 stops remain binding; new survey data alone does not repair them or prove economic novelty. '
    'Only the frozen36published quarter fields for18literal-stable industry rows have complete conditional daily input qualification. '
    'The two changing-label total fields and cumulative half-year/first-three-quarter/annual fields remain original evidence without economic-input admission. '
    'Any added lag/difference/history, total normalization, seasonal adjustment, sector mapping or other dependency must first have complete actual input proof before design. '
    'Do not compare industry utilization levels directly or equate reported value-based utilization with physical capacity or a stable enterprise population. '
    'Retain the preflight Windows/POSIX separator failure and NAS-frozen correction evidence: no trial, lease or budget mutation preceded its repair, and the successful source ran once. '
    'All old trials/charges/exposures/economic rounds and original risk/return/activity/power gates remain, with at most2future confirmations each>=252unoccurred trading days. '
    'Quarterly copies are not1222independent innovations; strict historical first-vintage, production identity and deployment remain unqualified. Same central ledger, no candidate or production change.')


def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()
def clean(markup): return re.sub(r'\s+', '', unescape(re.sub(r'<[^>]*>', '', markup)))


def raw_tables(text):
    tables = []
    for body in re.findall(r'<table\b[^>]*>(.*?)</table\s*>', text, re.I|re.S):
        rows = []
        for row in re.findall(r'<tr\b[^>]*>(.*?)</tr\s*>', body, re.I|re.S):
            cells = [clean(c) for c in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]\s*>', row, re.I|re.S)]
            if cells: rows.append(cells)
        if rows: tables.append(rows)
    return tables


def publication(text):
    values = []
    for m in re.findall(r'<meta\b[^>]*>', text, re.I):
        attrs = {k.lower(): unescape(v) for k, quote, v in re.findall(r'([\w:-]+)\s*=\s*([\"\x27])(.*?)\2', m, re.S)}
        if attrs.get('name', '').lower() == 'pubdate': values.append(attrs['content'])
    for tag, body in re.findall(r'<(h[1-6])\b[^>]*>(.*?)</\1\s*>', text, re.I|re.S):
        values.extend(re.findall(r'20\d{2}[/\-]\d{2}[/\-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?', unescape(re.sub(r'<[^>]*>', '', body))))
    stamps = {pd.Timestamp(v).tz_localize('Asia/Shanghai').tz_convert('UTC') for v in values}; assert len(stamps) == 1
    return stamps.pop()


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status(); h = l.handoff(compact=True)
    report = read_json(ROOT/'reports/aer-capacity-input-source.json'); pf = read_json(PREP/'preflight.json'); old = read_json(PREP/'lane-before.json')['state']; state = before['state']
    assert before['sha256'] == report['handoff']['ledger_sha256'] and git('rev-parse', 'HEAD') == PARENT and not OUT.exists()
    assert h['mode'] == 'broad_search' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 216
    trial = state['trials'][TRIAL]; assert trial['status'] == 'completed' and len(trial['attempts']) == 1 and trial['attempts'][0]['status'] == 'completed'
    assert trial['outcome']['finding'] == report['result'] and trial['outcome']['evidence_refs'] == [report['evidence_ref']]
    for key, value in old['trials'].items(): assert state['trials'][key] == value
    expected_directions = deepcopy(old['directions'])
    for d in expected_directions.values():
        if d['status'] in ['active', 'proposed', 'converged_positive']: d['status'] = 'prior_mandate'
    assert {k: v for k, v in state['directions'].items() if k != DIRECTION} == expected_directions
    assert state['directions'][DIRECTION]['status'] == 'converged_inconclusive' and state['directions'][DIRECTION]['mechanism'] == old['directions'][OLD_DIRECTION]['mechanism']
    assert len(state['trials']) == len(old['trials'])+1 and state['rounds'] == old['rounds'] and state['confirmations'] == old['confirmations']
    assert state['exposures'] == old['exposures']+[{**trial['window'], 'reason': 'planned diagnostic', 'trial_id': TRIAL}]
    expected = deepcopy(l.mandate(old)); expected['budget']['trials'] += 1; expected['budget']['attempts'] += 1; expected['budget']['storage_bytes'] += EXTRA_STORAGE; expected['plan_allocation']['engineering'] += 1
    expected['requirements_ref'] = read_json(PREP/'mandate.json')['requirements_ref']; assert l.mandate(state) == expected and state['versions'][:-1] == old['versions'] and expected['plan_allocation'] == {'engineering': 144, 'research': 25}
    delta = {k: state['used'][k]-old['used'][k] for k in old['used']}; usage = report['usage']
    assert delta['trials'] == delta['attempts'] == 1 and delta['data_calls'] == usage['data_calls'] == 0 and 0 < usage['seconds'] <= SECONDS
    assert abs(delta['seconds']-usage['seconds']) < 1e-8 and delta['storage_bytes'] == usage['storage_bytes'] <= CAP
    OUT.mkdir(); references = []; objects = {}
    def check(path, obj):
        assert file_hash(path) == obj['sha256']
        if 'byte_size' in obj: assert path.stat().st_size == obj['byte_size']
        if obj['sha256'] not in objects:
            nas = s.resolve(obj['sha256']); assert nas.read_bytes() == path.read_bytes(); objects[obj['sha256']] = path.stat().st_size
        references.append(obj)
    for folder, obj in [(SOURCE, report['evidence_ref']), (PREP, report['preparation_ref']), (RECOVERY, pf['inventory_recovery_ref'])]:
        for name, item in read_json(s.resolve(obj['sha256']))['files'].items(): check(folder/name, item)
    failure = read_json(RECOVERY/'failure.json'); assert failure['no_plan_attempt_lease_or_GET'] and failure['before_ledger_sha256'] == read_json(PREP/'lane-before.json')['sha256']
    assert read_json(RECOVERY/'lane-after-failed-preflight.json') == read_json(PREP/'lane-before.json') and TRIAL not in old['trials']
    assert file_hash(RECOVERY/'failed-code/tools/aer_capacity_input_source.py') == failure['driver_sha256']
    assert "primary = r['fields_from_original_source167']; clock = r['source_folder']" in (RECOVERY/'failed-code/tools/aer_capacity_input_source.py').read_text(encoding='utf-8')
    for item in pf['originals']:
        original = item['original_inventory_entry']; assert item['primary_folder'] == original['fields_from_original_source167'].replace('\\', '/') and item['clock_folder'] == original['source_folder'].replace('\\', '/')
    prior = pf['source168_record']; assert s.get('history_review', prior['history_review_key']) == (prior['central_body'], prior['history_review_revision'])
    manifests = {k: read_json(s.resolve(v['sha256']))['files'] for k, v in pf['sources'].items()}; proofs = read_json(SOURCE/'input-proofs.json')['references']; assert len(proofs) == 760
    for p in proofs:
        key = 'market164' if p['source'] == 'market150' else p['source']; assert manifests[key][p['member']] == p['ref']; check(SOURCE/p['destination'], p['ref'])
    assert sum(p['source'] == 'market150' for p in proofs) == 565 and sum(p['ref']['byte_size'] for p in proofs if p['source'] == 'market150') == 193932447
    for name in CODE: assert file_hash(ROOT/name) == pf['code_refs'][name]['sha256']
    for name, digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == digest
    assert usage['storage_bytes'] == sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())
    market = read_json(SOURCE/'market-validation.json'); config = market['actual_relocated_config']
    def reverse(v):
        if isinstance(v, dict): return {k: reverse(x) for k, x in v.items()}
        if isinstance(v, list): return [reverse(x) for x in v]
        if isinstance(v, str):
            matches = [r['old'] for r in market['replacements'] if v == r['new']]; return matches[0] if matches else v
        return v
    assert reverse(config) == pf['market']['actual_relocated_config'] and market['source_preflight']['execution_inputs_ready']
    assert market['snapshot_identity'] == pf['market']['snapshot_identity'] and market['base_target_cells_equal'] == market['component_mask_cells_equal'] == 53768
    invocation = read_json(SOURCE/'market-invocation.json'); assert invocation['actual_prepare_not_cached'] and invocation['function'] == 'market' and invocation['helper_ref'] == pf['code_refs']['tools/aer_safe_input_prepare.py']
    assert invocation['overrides'] == {'ROOT': str(ROOT), 'OUT': str(SOURCE), 'PREP': str(PREP)}
    targets = pd.read_parquet(SOURCE/'prepared-base-targets.parquet').set_index('formation_date'); dates = pd.to_datetime(targets.index)
    original = next(p for p in proofs if p['ref']['sha256'] == 'ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225')
    pd.testing.assert_frame_equal(targets.sort_index(axis=1), pd.read_parquet(SOURCE/original['destination']).set_index('formation_date').sort_index(axis=1), check_exact=True, check_names=False)
    assert len(dates) == 1222 and len(targets.columns) == 44 and dates.min() == pd.Timestamp('2021-07-01') and dates.max() == pd.Timestamp('2026-07-16')
    assert len(config['permission_receipts']) == 9
    for receipt in config['permission_receipts']:
        assert receipt['status'] == 'verified' and receipt['points'] <= 8000; check(Path(receipt['evidence_ref']['path']), receipt['evidence_ref'])
    assert all(q['finite_cells'] == 53768 for q in market['raw_quote_checks']) and not (SOURCE/'run/accounts').exists()
    copied = {p['destination']: p['ref'] for p in proofs}
    account_files = [p for p in SOURCE.rglob('*') if p.is_file() and 'accounts' in p.relative_to(SOURCE).parts]
    assert account_files
    for path in account_files:
        relative = path.relative_to(SOURCE).as_posix(); assert relative.startswith('inputs/market150/run/accounts/') and relative in copied and file_hash(path) == copied[relative]['sha256']
    records = pd.read_parquet(SOURCE/'original-report-input.parquet'); assert records.period.tolist() == PERIODS and records[FIELDS].shape == (22, 38)
    validations = read_json(SOURCE/'source-validation.json')['reports']; stats = read_json(SOURCE/'original-statistics.json')['rows']; assert len(stats) == 418
    raw_fields = 0; primary_cells = 0; modified_count = 0; comparisons = []
    for record, validation in zip(records.to_dict('records'), validations):
        period = record['period']; assert period == validation['period']; versions = []; primary_rows = None; original_tables = None
        for kind in ['primary', 'clock']:
            folder = SOURCE/validation[kind+'_path']; receipt = read_json(folder/'receipt.json'); projection = read_json(folder/'inspection.json')
            raw = (folder/'response.body').read_bytes(); decoded = raw.decode(projection['encoding']); assert decoded == (folder/'decoded.html').read_text(encoding='utf-8')
            assert file_hash(folder/'response.body') == record[kind+'_sha256'] == receipt['body_ref']['sha256'] == validation[kind+'_ref']['sha256']
            assert file_hash(folder/'headers.txt') == receipt['headers_ref']['sha256'] and receipt['status'] == 'received' and receipt['http_status'] == 200
            curl = read_json(folder/'curl-stdout.json'); assert curl['ssl_verify_result'] == 0 and curl['http_code'] == 200 and curl['num_redirects'] == 0
            tables = raw_tables(decoded); assert tables == projection['regex_tables'] == [[[c['text'] for c in r] for r in t] for t in projection['tables']]
            unique = []
            for t in tables:
                if t not in unique: unique.append(t)
            numeric = [r for t in unique for r in t if len(r) in [3, 5] and all(re.fullmatch(r'[+-]?\d+(?:\.\d+)?', c) for c in r[1:])]
            assert len(unique) == 1 and len(numeric) == 19
            if primary_rows is None:
                primary_rows = numeric; original_tables = unique; primary_cells += sum(len(r) for t in tables for r in t)
            else: assert numeric == primary_rows and unique == original_tables
            text = clean(decoded); assert '本调查按季进行，数据未经季节调整。' in text and '产能利用率：是指实际产出与生产能力（均以价值量计量）的比率。' in text
            survey = sorted(set(re.findall(r'调查方法及范围(.*?)3[、.]行业分类标准', text))); assert survey == [validation['survey_text']]
            if kind == 'clock': assert publication(decoded) == record['release_at'] == record['available_at']
            captured = pd.Timestamp(receipt['finished_at']).tz_convert('UTC'); assert pd.Timestamp(receipt['started_at']) <= captured
            modified = []; texts = []
            for line in (folder/'headers.txt').read_text(encoding='utf-8').splitlines():
                if ':' in line:
                    name, value = line.split(':', 1)
                    if name.lower() == 'last-modified':
                        texts.append(value.strip()); timestamp = pd.Timestamp(parsedate_to_datetime(value.strip())); assert timestamp.tzinfo is not None; modified.append(timestamp.tz_convert('UTC'))
            preserved = validation[kind+'_byte_clocks']; assert preserved['captured_at'] == captured.isoformat() and preserved['http_last_modified'] == texts and preserved['parsed_http_last_modified'] == [v.isoformat() for v in modified]
            versions.extend([captured, *modified]); modified_count += len(modified)
        assert record['version_available_at'] == max([record['release_at'], *versions]) == pd.Timestamp(validation['version_available_at'])
        expected_basis = {'1': None, '2': 'YTD_H1', '3': 'YTD_first_three_quarters', '4': 'annual'}[period[-1]]
        assert record['cumulative_basis'] == validation['cumulative_basis'] == expected_basis and record['period_basis'] == 'quarter_original'
        assert record['total_literal_label'] == validation['total_literal_label'] == primary_rows[0][0]
        assert record['total_literal_label'] == ('规模以上工业' if period in ['2024Q2', '2024Q3', '2024Q4'] else '工业')
        selected_stats = [r for r in stats if r['period'] == period]; assert len(selected_stats) == 19
        for i, (cells, stat, registry) in enumerate(zip(primary_rows, selected_stats, pf['field_registry']), 1):
            assert cells == [stat['literal_label'], *stat['original_tokens']] and stat['numeric_row'] == i and stat['cumulative_basis'] == expected_basis
            assert stat['quarter_conditionally_admitted'] == registry['conditionally_admitted'] == (i > 1) and not stat['cumulative_economic_input_admitted']
            assert cells[0] in registry['label_variants']
            if i > 1: assert registry['label_variants'] == [cells[0]] and registry['stable_literal_label'] == cells[0]
            else: assert registry['stable_literal_label'] is None and registry['label_variants'] == ['工业', '规模以上工业']
            assert record[f'row_{i:02}_quarter_pct'] == float(Decimal(cells[1])) and record[f'row_{i:02}_quarter_yoy_pp'] == float(Decimal(cells[2])); raw_fields += 2
            if period.endswith('Q1'):
                assert len(cells) == 3 and pd.isna(record[f'row_{i:02}_cumulative_pct']) and pd.isna(record[f'row_{i:02}_cumulative_yoy_pp'])
            else:
                assert len(cells) == 5 and record[f'row_{i:02}_cumulative_pct'] == float(Decimal(cells[3])) and record[f'row_{i:02}_cumulative_yoy_pp'] == float(Decimal(cells[4])); raw_fields += 2
        comparisons.append({'period': period, 'original_values_equal': sum(len(r)-1 for r in primary_rows), 'total_literal_label': primary_rows[0][0],
            'own_publication': record['release_at'].isoformat(), 'captured_version': record['version_available_at'].isoformat(), 'cumulative_basis': expected_basis})
    assert raw_fields == 1444 and ADMITTED_FIELDS == FIELDS[2:] and len(ADMITTED_FIELDS) == 36
    daily_proofs = {}; daily_report = read_json(SOURCE/'daily-input-review.json')
    for name, clock in [('page-publication', 'available_at'), ('captured-version', 'version_available_at')]:
        daily = pd.read_parquet(SOURCE/f'daily-{name}-input.parquet'); assert pd.to_datetime(daily.formation_date).tolist() == dates.tolist()
        assert not any('cumulative' in c for c in daily.columns)
        checked = 0; admitted_checked = 0; used = []
        for row in daily.to_dict('records'):
            cutoff = pd.Timestamp(row['formation_date']+'T23:59:00+08:00').tz_convert('UTC'); assert cutoff == row['cutoff']
            visible = records.loc[records[clock].le(cutoff)]
            if visible.empty:
                assert not row['usable'] and row['period'] is None and row['unavailable_reason'] == 'no_visible_report' and all(pd.isna(row[f]) for f in FIELDS)
            else:
                r = visible.sort_values('period').iloc[-1]; age = (cutoff.tz_convert('Asia/Shanghai').date()-r.release_at.tz_convert('Asia/Shanghai').date()).days
                assert row['period'] == r.period and row['total_literal_label'] == r.total_literal_label and row['selected_available_at'] == r[clock] and row['publication_age_days'] == age
                assert row['primary_sha256'] == r.primary_sha256 and row['clock_sha256'] == r.clock_sha256 and row['usable'] == (0 <= age <= 120)
                if row['usable']:
                    assert all(row[f] == float(r[f]) for f in FIELDS); checked += 38; admitted_checked += 36; used.append(r.period)
                else: assert row['unavailable_reason'] == 'stale_publication' and all(pd.isna(row[f]) for f in FIELDS)
        boundaries = read_json(SOURCE/f'{name}-boundary-checks.json')['checks']; assert len(boundaries) == 44
        for b in boundaries:
            cutoff = pd.Timestamp(b['cutoff']); v = records.index[records[clock].le(cutoff)]; expected_index = None if v.empty else int(v.max())
            assert b['selected_index'] == b['independent_index'] == expected_index
        if name == 'page-publication':
            assert checked == 46436 and admitted_checked == 43992 and daily.usable.all() and daily.tail(2).period.tolist() == ['2026Q2', '2026Q2']
            assert daily.tail(2).formation_date.tolist() == ['2026-07-15', '2026-07-16'] and daily.publication_age_days.max() == 98
        else: assert checked == admitted_checked == 0 and not daily.usable.any()
        result = daily_report['page_publication' if name == 'page-publication' else 'captured_version']; assert result['all_raw_quarter_values_equal'] == checked and result['admitted_values_equal'] == admitted_checked and result['independent_selector_rows_equal'] == 1222
        daily_proofs[name] = {'rows_equal': 1222, 'raw_quarter_values_equal': checked, 'admitted_values_equal': admitted_checked, 'boundary_checks': 44,
            'usable_days': int(daily.usable.sum()), 'distinct_selected_reports': len(set(used)), 'exposed_development_days': result['exposed_development_days'],
            'exposed_development_distinct_reports': result['exposed_development_distinct_reports'], 'maximum_publication_age_days': result['maximum_publication_age_days']}
    q = read_json(SOURCE/'input-qualification.json')
    assert q['source_ready_for_development'] and q['admitted_quarter_fields'] == ADMITTED_FIELDS and q['raw_quarter_fields'] == FIELDS and q['excluded_total_fields'] == FIELDS[:2]
    assert not q['scope_continuity_qualified'] and not q['strict_historical_PIT_qualified'] and not q['first_vintage_certified'] and not q['deployment_allowed'] and q['new_accounts'] == 0
    proof = {'source_ref': report['evidence_ref'], 'preparation_ref': report['preparation_ref'], 'inventory_recovery_ref': pf['inventory_recovery_ref'], 'history_ref': prior['history_ref'],
        'NAS_references_verified': len(references), 'unique_NAS_objects': len(objects), 'NAS_unique_bytes': sum(objects.values()), 'restored_members': 760,
        'market_members': 565, 'market_bytes': 193932447, 'base_target_cells_equal': 53768, 'component_mask_cells_equal_at_actual_prepare': 53768,
        'actual_market_window': pf['actual_window'], 'actual_dates': 1222, 'carriers': 44, 'verified_permission_receipts': 9, 'GETs': 0,
        'report_periods': 22, 'original_values_equal': raw_fields, 'numeric_rows': 418, 'primary_DOM_cells': primary_cells, 'HTTP_modified_clock_values_checked': modified_count,
        'raw_quarter_fields': 38, 'admitted_quarter_fields': 36, 'literal_stable_industry_rows': 18, 'excluded_changing_total_fields': 2,
        'cumulative_fields_preserved_not_daily_admitted': 38, 'daily_views': daily_proofs, 'source_ready_for_conditional_development': True,
        'scope_continuity_qualified': False, 'strict_historical_PIT_qualified': False, 'first_vintage_certified': False, 'deployment_allowed': False,
        'candidate_designed': False, 'new_accounts': 0, 'candidate_full_return': None, 'budget_delta': delta, 'old_trials_preserved': len(old['trials']),
        'inventory_separator_failure_preserved': True, 'no_budget_mutation_before_inventory_repair': True, 'actual_prepare_executed_once': True,
        'old_account_files_are_restored_NAS_inputs': len(account_files), 'economic_rounds_and_confirmations_unchanged': True, 'temporary_directory_or_browser_created': False, 'next_action': NEXT}
    write_json(OUT/'readback.json', proof); write_json(OUT/'source-comparison.json', {'periods': comparisons}); write_json(OUT/'daily-comparison.json', daily_proofs)
    write_json(OUT/'lane-before-audit.json', before); write_json(OUT/'NAS-objects.json', {'references': references, 'objects': objects})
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
    l.decide({'mode': 'broad_search', 'reason': EXPLANATION, 'next_action': NEXT,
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
    h = l.handoff(compact=True); assert h['next_round'] == 216 and h['lease'] is None and not h['pending_trials'] and h['plan_allocation'] == {'engineering': 144, 'research': 25}
    assert not POST.exists(); POST.mkdir(); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    proof = {'git_head': git('rev-parse', 'HEAD'), 'parent': PARENT, 'ledger_sha256': report['ledger_sha256'], 'git_clean': True, 'project_hashes_match': True, 'report_ref': obj, 'handoff': h}
    write_json(POST/'validation.json', proof); bundle = s.freeze_tree(POST)
    print(json.dumps({'post_ref': bundle, 'git_head': proof['git_head'], 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__': {'audit': audit, 'publish': publish, 'post': post}[sys.argv[1]]()
