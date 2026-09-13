"""Read source146 precisely, then archive and reconcile its source-only closeout."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import ast
import json
import re
import shutil
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_power_month_source import ROOT, OUT as SOURCE, PREP, TRIAL, PARENT, ref

AUDIT = ROOT/'artifacts/aer-power-month-review-v1'
POST = ROOT/'artifacts/aer-power-month-post-v1'
REPORT = 'reports/aer-power-month-review.json'
PROJECT = ['tools/aer_power_month_source.py', 'tools/aer_power_month_review.py',
           'docs/adaptive-etf-power-month-source.md', 'reports/aer-power-month-review.md',
           'reports/aer-power-month-source.json', 'docs/agent-handoff.md', 'docs/development-plan.md']
NEXT = ('Preserve source146 successful English original and chart; do not recapture either. '
        'Under a new bounded engineering plan in the same ledger, search the exact June2023 Industrial Production '
        'Operation / 规模以上工业增加值 release and its original product table. Search1/2 found a2026June '
        'industrial-production table containing thermal/hydro/nuclear/wind/solar product rows; this is a routing '
        'lead, not evidence that the2023table exists or has the same fields. Verify its actual period, NBS '
        'coverage, complete values and own publication clock before filling any of the five monthly gaps. '
        'Keep source130/131 core qualification, half-year/monthly and retained/current-version timing distinctions. '
        'No A212 formula or full returns until the actual complete required inputs are qualified. Preserve all '
        'old trials, charged failures, exposed history, scientific gates and future confirmations; no qualified replacement.')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def inspect_source():
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert not (SOURCE/'review.json').exists()
    rows = read_json(SOURCE/'provenance/source130/fields-v3.json')['records']
    old_june = next(r for r in rows if r['period'] == '2023-06')
    html = (SOURCE/'raw/000/response.body').read_bytes()
    parsed = read_json(SOURCE/'raw/000/inspection.json')
    p = next(x for x in parsed['paragraphs'] if x['index'] == 27)
    assert parsed['headings'] == [{'tag': 'h1', 'text': 'Energy Production in the First Half Year of 2023'}]
    assert parsed['visible_datetime_strings'] == ['2023-07-18 10:00']
    assert 'In the first half of the year' in p['text'] and 'In June' in p['text']
    assert not re.search(rb'<table\b', html, re.I)
    types = [('火电', 'thermal power', '7.5'), ('水电', 'hydropower', '-22.9'),
             ('核电', 'nuclear power', '6.5'), ('风电', 'wind power', '16.0'),
             ('太阳能发电', 'solar power', '7.4')]
    comparisons = []
    for chinese, english, expected in types:
        pattern = re.escape(english)+r' (increased|decreased) by ([0-9.]+) percent'
        match = re.search(pattern, p['text'])
        assert match
        actual = Decimal(match[2]) * (-1 if match[1] == 'decreased' else 1)
        old = next(x for x in old_june['all_explicit_power_growth'] if x['type'] == chinese)
        assert actual == Decimal(expected) == Decimal(old['reported_yoy_percent'])
        assert old['scope']['months'] == [1, 6]
        assert p['text'].index(match[0]) < p['text'].index('In June')
        comparisons.append({'type': chinese, 'English_literal': match[0], 'yoy_percent': str(actual),
                            'period_scope': '2023-01..2023-06', 'old_halfyear_value_equal': True,
                            'monthly_June_value': None})
    assert '739.9 billion kWh' in p['text'] and '4.168 trillion kWh' in p['text']
    june = next(x for x in old_june['current_products'] if x['field'] == 'electricity')['matches'][0]
    ytd = next(x for x in old_june['all_explicit_quantities'] if x['field'] == 'electricity' and x['scope']['months'] == [1, 6])
    assert Decimal('739.9')*10 == Decimal(june['amount']) == Decimal('7399')
    assert Decimal('4.168')*10000 == Decimal(ytd['amount']) == Decimal('41680')
    assert Decimal(june['reported_yoy_percent']) == Decimal('2.8') and Decimal(ytd['reported_yoy_percent']) == Decimal('3.8')

    # Original image was visually inspected through view_image, bound to this hash.
    image_ref = ref(SOURCE/'raw/001/response.body')
    assert image_ref['sha256'] == '94a9156e8b7fdd5edf842ce1d29e1ee26b91947e3ffef83b08d9541be540fa3b'
    visual = [('2022-06', '236.3', '1.5'), ('2022-07', '260.0', '4.5'),
              ('2022-08', '266.1', '9.9'), ('2022-09', '227.7', '-0.4'),
              ('2022-10', '213.2', '1.3'), ('2022-11', '222.2', '0.1'),
              ('2022-12', '244.5', '3.0'), ('2023-02', '228.8', '0.7'),
              ('2023-03', '231.4', '5.1'), ('2023-04', '219.5', '6.1'),
              ('2023-05', '222.1', '5.6'), ('2023-06', '246.6', '2.8')]
    figure_checks = []
    for period, daily, growth in visual:
        r = next(x for x in rows if x['period'] == period)
        item = next(x for x in r['current_products'] if x['field'] == 'electricity')['matches'][0]
        amount = Decimal(item['amount'])
        assert item['unit'] == '亿千瓦时'
        assert Decimal(growth) == Decimal(item['reported_yoy_percent'])
        # Published total and plotted daily number are rounded independently.
        quantum = Decimal(1).scaleb(amount.as_tuple().exponent)
        lo = (amount-quantum/2)/Decimal(r['period_days'])
        hi = (amount+quantum/2)/Decimal(r['period_days'])
        assert hi >= Decimal(daily)-Decimal('.05') and lo <= Decimal(daily)+Decimal('.05')
        figure_checks.append({'period': period, 'average_daily_100million_kWh': daily,
                              'growth_percent': growth, 'growth_equal': True,
                              'published_total_daily_rounding_intervals_overlap': True})
    write_json(SOURCE/'primary-visual-review.json', {'image_ref': image_ref,
        'title': 'Industrial Power Generation',
        'legends': ['Average Daily Power Generation (100 million kWh)', 'Growth Rate (%)'],
        'date_axis': '2022Jun..2023Jun, January-February2023 combined', 'periods': 12,
        'plotted_values_read': 24, 'actual_old_value_checks': figure_checks,
        'subtype_series_present': False, 'June2023_monthly_subtype_values_recovered': 0,
        'scope': 'The single power-section image was fully viewed; seven images in other energy sections were not downloaded or claimed inspected.'})
    headers_html = (SOURCE/'raw/000/headers.txt').read_text(encoding='utf-8')
    headers_image = (SOURCE/'raw/001/headers.txt').read_text(encoding='utf-8')
    assert 'Last-Modified:' not in headers_html
    assert 'Last-Modified: Sat, 23 Dec 2023 08:42:21 GMT' in headers_image
    clocks = {'HTML_own_visible_publication': '2023-07-18T10:00:00+08:00',
        'HTML_URL_and_image_filename_date': '2023-07-26', 'HTML_HTTP_Last_Modified': None,
        'image_HTTP_Last_Modified': '2023-12-23T08:42:21+00:00',
        'HTML_conservative_URL_bound': '2023-07-27T00:00:00+08:00',
        'image_conservative_current_version_bound': '2023-12-23T16:42:21+08:00',
        'first_vintage_certified': False, 'historical_acquisition_certified': False,
        'application': 'Article display time is later than Chinese July17 original; URL/image-file date and image Last-Modified are later still. These observations are not collapsed into a historical first-publication certificate or backdated monthly values.'}
    write_json(SOURCE/'source-scope-comparisons.json', {'English_paragraph': p,
        'halfyear_type_comparisons': comparisons, 'total_quantity_unit_checks': 2,
        'total_growth_checks': 2, 'clock_review': clocks,
        'HTML_body_ref': ref(SOURCE/'raw/000/response.body'), 'HTML_tables': 0,
        'full_primary_HTML_received': True, 'required_missing_monthly_fields': 5,
        'search_lead_only': {'title': 'Industrial Production Operation in June 2026',
            'url': 'https://www.stats.gov.cn/english/PressRelease/202607/t20260717_1964159.html',
            'result_file': 'web-search-1.json', 'scope': 'Observed search result has monthly product rows. It supplies no2023value and is not a captured original in146.'}})
    shutil.copyfile(__file__, SOURCE/'inspection-code.py')
    calls = read_json(SOURCE/'network-calls.json')['calls']
    assert len(calls) == 4 and sum(c['kind'] == 'search' for c in calls) == 2
    assert [c['status'] for c in calls if c['kind'] == 'GET'] == [200, 200]
    review = {'status': 'blocked_qualification', 'execution_completed': True,
        'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None,
        'candidate_full_return': None, 'new_accounts': 0, 'source131_core_qualification_preserved': True,
        'required_monthly_power_values_recovered': 0, 'monthly_power_values_remaining': 5,
        'observed': 'Two searches and two successful GETs captured a21793byte English NBS original and129914byte power chart. Five values match old half-year scope; twelve chart periods/24values match total-generation history. No June monthly subtype values recovered.',
        'explanation': 'The English electricity paragraph explicitly places all five types in the first-half context; its sole power chart has total daily generation and total growth, not five type series. This independently excludes this exact primary original as the missing monthly table.',
        'memory_application': read_json(SOURCE/'plan.json')['memory_application'],
        'failure_boundary': 'Successful source capture and exact scope/clock audit with incomplete required monthly inputs; not negative alpha or transport failure. ArticleJuly18, URLJuly26 and imageDecember23version observations remain separate. No2023industrial-production table, first vintage, daily subtype input or deployment qualification inferred.',
        'reopen_condition': 'An actual primary June2023 monthly product table or other new monthly-field evidence with correct own timing, under a separately registered bounded plan.',
        'next_action': NEXT}
    write_json(SOURCE/'review.json', review)
    print(json.dumps({'monthly_values_recovered': 0, 'halfyear_checks': 5, 'figure_values': 24,
                      'network_calls': 4, 'source_ready_for_development': False}), flush=True)


def audit():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); h = l.handoff(compact=True)
    assert h['new_trials'] == 146 and h['next_round'] == 212 and h['lease'] is None and not h['pending_trials']
    assert not AUDIT.exists() and git('rev-parse', 'HEAD') == PARENT
    report = read_json(ROOT/'reports/aer-power-month-source.json')
    assert report['result'] == before['state']['trials'][TRIAL]['outcome']['finding']
    assert report['result']['monthly_power_values_remaining'] == 5
    AUDIT.mkdir(); verified = {}; references = 0
    for reference in (report['evidence_ref'], report['preparation_ref']):
        manifest = read_json(s.resolve(reference['sha256']))
        for name, item in manifest['files'].items():
            path = Path(reference['path']).parent/name
            assert file_hash(path) == item['sha256'] and path.stat().st_size == item['byte_size']
            if item['sha256'] not in verified:
                assert s.resolve(item['sha256']).stat().st_size == item['byte_size']
                verified[item['sha256']] = item['byte_size']
            references += 1
    expected = read_json(PREP/'preflight.json')['selection']
    for name, obj in expected.items():
        assert file_hash(SOURCE/'provenance'/name) == obj['sha256']
    for name in PROJECT:
        raw = (ROOT/name).read_bytes(); text = raw.decode('utf-8-sig')
        assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
        p = AUDIT/'project'/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(raw)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    body = {'source_ref': report['evidence_ref'], 'preparation_ref': report['preparation_ref'],
        'verified_references': references, 'unique_NAS_objects': len(verified),
        'verified_unique_bytes': sum(verified.values()), 'prior_source_members_unchanged': len(expected),
        'network_calls': report['usage']['data_calls'], 'missing_monthly_fields': 5,
        'new_candidate_accounts': 0, 'full_candidate_return': None, 'git_parent': PARENT,
        'ledger_before_audit': before['sha256'], 'budget_remaining': h['budget_remaining'],
        'no_temporary_test_directory_created': True, 'next_action': NEXT}
    write_json(AUDIT/'readback.json', body)
    bundle = s.freeze_tree(AUDIT)
    for obj in read_json(s.resolve(bundle['sha256']))['files'].values(): s.resolve(obj['sha256'])
    reflection = deepcopy(before['state']['trials'][TRIAL]['reflection'])
    reflection.update(trial_id=TRIAL, pending=False, learning_refs=[report['evidence_ref'], bundle],
                      next_action=NEXT)
    l.reflect(reflection)
    after = l.status(); a = deepcopy(before['state']); b = deepcopy(after['state'])
    assert b['trials'][TRIAL]['reflections'][:-1] == a['trials'][TRIAL].get('reflections', [])
    assert b['trials'][TRIAL]['reflections'][-1] == reflection
    a['trials'][TRIAL].pop('reflection', None); b['trials'][TRIAL].pop('reflection', None)
    a['trials'][TRIAL].pop('reflections', None); b['trials'][TRIAL].pop('reflections', None)
    assert a == b
    final = {'source_ref': report['evidence_ref'], 'review_ref': bundle, 'readback': body,
             'ledger_sha256': after['sha256'], 'prior_budgets_exposures_and_results_unchanged': True}
    write_json(ROOT/REPORT, final); obj = s.stage_object(ROOT/REPORT); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == final
    print(json.dumps({'review_ref': bundle, 'ledger_sha256': after['sha256'], 'verified_references': references}), flush=True)


def post():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    report = read_json(ROOT/REPORT)
    assert l.status()['sha256'] == report['ledger_sha256'] and not git('status', '--porcelain')
    assert git('rev-parse', 'HEAD^') == PARENT
    assert set(git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()) == set(PROJECT+[REPORT])
    for name, item in read_json(s.resolve(report['review_ref']['sha256']))['files'].items():
        if name.startswith('project/'): assert file_hash(ROOT/name[len('project/'):]) == item['sha256']
    assert not POST.exists(); POST.mkdir()
    obj = s.stage_object(ROOT/REPORT); obj['sources'] = ['quant-research:'+REPORT]; s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    write_json(POST/'post-commit.json', {'git_head': git('rev-parse', 'HEAD'), 'git_parent': PARENT,
        'ledger_sha256': report['ledger_sha256'], 'project_hashes_match': True, 'git_clean': True, 'report_ref': obj})
    bundle = s.freeze_tree(POST)
    print(json.dumps({'git_head': git('rev-parse', 'HEAD'), 'post_ref': bundle, 'ledger_sha256': report['ledger_sha256']}), flush=True)


if __name__ == '__main__':
    {'inspect': inspect_source, 'audit': audit, 'post': post}[sys.argv[1]]()
