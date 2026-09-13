"""Source147 exact primary cells and actual conditional daily power inputs."""
from decimal import Decimal
from pathlib import Path
import json
import re
import shutil

import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_power_products_source import ROOT, OUT, PREP, TRIAL, ref

TYPES = ['火电', '水电', '核电', '风电', '太阳能发电']
CN = ['发电量（亿千瓦时）', '火力发电量（亿千瓦时）', '水力发电量（亿千瓦时）',
      '核能发电量（亿千瓦时）', '风力发电量（亿千瓦时）', '太阳能发电量（亿千瓦时）']
EN = ['Electricity (100 million kWh)', 'Thermal power (100 million kWh)',
      'Hydro-electric power (100 million kWh)', 'Nuclear power (100 million kWh)',
      'Wind power (100 million kWh)', 'Solar power (100 million kWh)']
VALUES = [['7399','2.8','41680','3.8'], ['5228','14.2','29457','7.5'],
          ['982','-33.9','4504','-22.9'], ['372','13.8','2119','6.5'],
          ['557','-1.8','4246','16.0'], ['259','8.8','1353','7.4']]


def compact(text):
    return re.sub(r'\s+', '', text)


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert not (OUT/'input-qualification.json').exists()
    old_fields = read_json(OUT/'provenance/source130/fields-v3.json')['records']
    old_clocks = read_json(OUT/'provenance/source131/clock-inventory.json')['records']
    old_daily = read_json(OUT/'provenance/source131/daily-input.json')['records']
    assert len(old_fields) == len(old_clocks) == 68 and len(old_daily) == 1222
    cell_checks = []
    primary_rows = []
    for code, labels, indices, first_header in [('000', CN, [0, 2], ['指标','6月','6月','1—6月','1—6月']),
                                                ('001', EN, [0], ['Indicators','June','June','Jan-Jun','Jan-Jun'])]:
        data = read_json(OUT/'raw'/code/'tables.json')
        for index in indices:
            a = data['pandas_tables'][index]['rows']; b = data['standard_library_tables'][index]
            assert len(a) == len(b) == 72 and a[0] == first_header
            assert b[0][0]['attrs']['rowspan'] == '2'
            assert [c['attrs']['colspan'] for c in b[0][1:]] == ['2','2']
            for label, expected in zip(labels, VALUES):
                left = [r for r in a if compact(r[0]) == compact(label)]
                right = [r for r in b if len(r) == 5 and compact(r[0]['text']) == compact(label)]
                assert len(left) == len(right) == 1
                for col in range(4):
                    v1 = Decimal(left[0][col+1]); v2 = Decimal(right[0][col+1]['text'])
                    assert v1 == v2 == Decimal(expected[col])
                    cell_checks.append({'document': code, 'table': index, 'label': label,
                                        'numeric_column': col+1, 'value': str(v1), 'two_parsers_equal': True})
                if code == '000' and index == 0:
                    primary_rows.append({'label': label, 'values': left[0][1:]})
        parsed = read_json(OUT/'raw'/code/'inspection.json')
        expected_date = '2023/07/17 10:00' if code == '000' else '2023-07-18 10:00'
        assert parsed['visible_datetime_strings'] == [expected_date]
        assert 'Last-Modified:' not in (OUT/'raw'/code/'headers.txt').read_text(encoding='utf-8')
        if code == '000':
            assert any('年主营业务收入2000万元及以上' in p['text'] for p in parsed['paragraphs'])
            assert any('和上年公布的数据存在口径差异' in p['text'] for p in parsed['paragraphs'])
    assert len(cell_checks) == 72
    primary_ref = ref(OUT/'raw/000/response.body')
    english_ref = ref(OUT/'raw/001/response.body')
    old_june = next(x for x in old_fields if x['period'] == '2023-06')
    for i, name in enumerate(TYPES):
        row = next(x for x in old_june['all_explicit_power_growth'] if x['type'] == name)
        assert row['scope']['months'] == [1,6] and Decimal(row['reported_yoy_percent']) == Decimal(VALUES[i+1][3])
    residuals = {}
    for label, column in [('June', 0), ('Jan-Jun', 2)]:
        residual = sum(Decimal(x[column]) for x in VALUES[1:])-Decimal(VALUES[0][column])
        assert residual == -1
        residuals[label] = {'sum_subtypes_minus_total_100million_kWh': str(residual),
                            'within_combined_integer_rounding_intervals': True, 'values_adjusted': False}
    write_json(OUT/'primary-cell-review.json', {'Chinese_original': primary_ref, 'English_original': english_ref,
        'actual_table_rows': primary_rows, 'cell_checks': cell_checks, 'bilingual_numeric_cells_equal': 24,
        'halfyear_values_equal_prior_original': 5, 'monthly_yoy_values_recovered': 5,
        'rounding_residuals': residuals, 'Chinese_available_at': '2023-07-17T10:00:00+08:00',
        'English_available_at': '2023-07-18T10:00:00+08:00',
        'Chinese_URL_date': '2023-07-15', 'English_URL_date': '2023-07-26',
        'current_HTTP_Last_Modified': [None, None], 'first_vintage_certified': False,
        'alias_correction': 'Initial raw-string search for火电/水电/核电/风电 missed火力发电量/水力发电量/核能发电量/风力发电量. Both languages have all five fields; the initial claim of Chinese omission was wrong and is retained here. No original or previously published result changed.',
        'inspection_failures': ['f6ec9a: analysis pandas runtime missing lxml, bundled runtime used without installation.',
                                '87ce08: zero abbreviated-string matches do not establish absence of full-name table rows.']})
    pf = read_json(PREP/'preflight.json')
    manifest = read_json(s.resolve(pf['sources']['130']['sha256']))['files']
    clock_by = {x['period']: x for x in old_clocks}
    monthly = []; copies = []; old_checks = []
    for record in old_fields:
        period = record['period']; clock = clock_by[period]
        growth = {}
        if period == '2023-06':
            source = primary_ref; available = '2023-07-17T10:00:00+08:00'
            assert available == clock['conditional_publication_at']
            for i, name in enumerate(TYPES): growth[name] = VALUES[i+1][1]
            bound = available
        else:
            for filename in ['response.body', 'inspection.json', 'headers.txt']:
                key = f'raw/{period}/{filename}'; obj = manifest[key]
                raw = s.resolve(obj['sha256']).read_bytes(); assert len(raw) == obj['byte_size']
                target = OUT/'inputs/legacy'/period/filename
                target.parent.mkdir(parents=True, exist_ok=True)
                assert not target.exists(); target.write_bytes(raw); assert file_hash(target) == obj['sha256']
                copies.append({'period': period, 'name': filename, **obj})
            parsed = read_json(OUT/'inputs/legacy'/period/'inspection.json')
            paragraphs = {x['index']: x['text'] for x in parsed['paragraphs']}
            assert file_hash(OUT/'inputs/legacy'/period/'response.body') == record['source_ref']['sha256'] == clock['source_ref']['sha256']
            for name in TYPES:
                item = next(x for x in record['current_power_growth'] if x['type'] == name)
                assert item['status'] == 'explicit_unique' and len(item['matches']) == 1
                m = item['matches'][0]
                assert m['scope']['months'] == record['current_months']
                assert m['source_paragraph'] in paragraphs.values()
                literal = m['normalized_literal']
                match = re.search(r'(增长|下降)(\d+(?:\.\d+)?)%', literal)
                if match:
                    value = Decimal(match[2]) * (-1 if match[1] == '下降' else 1)
                else:
                    assert '持平' in literal; value = Decimal(0)
                assert value == Decimal(m['reported_yoy_percent'])
                growth[name] = str(value)
                old_checks.append({'period': period, 'type': name, 'value': str(value),
                                   'source_ref': record['source_ref'], 'independent_literal_value_equal': True})
            source = ref(OUT/'inputs/legacy'/period/'response.body')
            available = clock['conditional_publication_at']; bound = clock['conservative_recorded_version_bound']
        assert set(growth) == set(TYPES)
        monthly.append({'period': period, 'available_at': available, 'current_version_bound': bound,
                        'growth_percent': growth, 'source_ref': source,
                        'combined_January_February': record['combined_January_February']})
    assert len(old_checks) == 335 and len(copies) == 201
    monthly.sort(key=lambda x: x['period'])
    by_period = {x['period']: x for x in monthly}
    assert len(by_period) == 68
    days = []; prefixes = []; conservative_missing = []
    for old in old_daily:
        cutoff = pd.Timestamp(old['formation_cutoff'])
        visible = [x for x in monthly if pd.Timestamp(x['available_at']) <= cutoff]
        current = visible[-1]; prefix = visible[-12:]
        year = str(int(current['period'][:4])-1)+current['period'][4:]
        assert current['period'] == old['conditional_latest_period']
        assert current['available_at'] == old['conditional_available_at']
        assert len(prefix) == 12 and [x['period'] for x in prefix] == [x['period'] for x in old['twelve_report_prefix']]
        assert year == old['prior_calendar_year_period'] and year in by_period
        previous = by_period[year]; assert pd.Timestamp(previous['available_at']) <= cutoff
        for x in prefix:
            assert pd.Timestamp(x['available_at']) <= cutoff and set(x['growth_percent']) == set(TYPES)
        conservative = pd.Timestamp(current['current_version_bound']) <= cutoff
        assert conservative == old['conservative_latest_report_available']
        if not conservative: conservative_missing.append(old['formation_date'])
        row = {'formation_date': old['formation_date'], 'formation_cutoff': old['formation_cutoff'],
               'latest_period': current['period'], 'available_at': current['available_at'],
               'prior_year_period': year, 'source_sha256': current['source_ref']['sha256'],
               'conditional_complete': True, 'conservative_latest_complete': conservative}
        for name in TYPES:
            row[name] = float(Decimal(current['growth_percent'][name]))
            row[name+'_prior_year'] = float(Decimal(previous['growth_percent'][name]))
        days.append(row)
        prefixes.append({'formation_date': old['formation_date'], 'periods': [x['period'] for x in prefix]})
    frame = pd.DataFrame(days)
    assert frame.formation_date.is_unique and len(frame) == 1222
    # Different selection implementation: vector as-of joins at actual cutoffs and release boundaries.
    right = pd.DataFrame([{'available': pd.Timestamp(x['available_at']).tz_convert('UTC'),
                           'period': x['period'], **{k: float(Decimal(v)) for k,v in x['growth_percent'].items()}} for x in monthly])
    assert right.available.is_monotonic_increasing and right.available.is_unique
    left = pd.DataFrame({'cutoff': pd.to_datetime(frame.formation_cutoff, utc=True)})
    joined = pd.merge_asof(left, right, left_on='cutoff', right_on='available')
    assert joined.period.tolist() == frame.latest_period.tolist()
    assert (joined[TYPES].to_numpy() == frame[TYPES].to_numpy()).all()
    probes = []
    for i, row in right.iterrows():
        probes += [{'cutoff': row.available-pd.Timedelta(nanoseconds=1), 'expected': None if i == 0 else right.iloc[i-1].period},
                   {'cutoff': row.available, 'expected': row.period}]
    probes = pd.DataFrame(probes).sort_values('cutoff')
    edges = pd.merge_asof(probes, right[['available','period']], left_on='cutoff', right_on='available')
    assert all((pd.isna(a) and pd.isna(b)) or a == b for a,b in zip(edges.expected, edges.period))
    write_json(OUT/'monthly-power-input.json', {'records': monthly, 'source_ready_for_development': True,
                                              'scope': 'Retained own-publication conditional monthly power-type growth only.'})
    frame.to_parquet(OUT/'daily-power-input.parquet', index=False)
    pd.testing.assert_frame_equal(pd.read_parquet(OUT/'daily-power-input.parquet'), frame)
    write_json(OUT/'daily-power-prefixes.json', {'records': prefixes})
    write_json(OUT/'old-field-readback.json', {'copied_NAS_members': copies, 'old_fields': old_checks})
    write_json(OUT/'daily-input-review.json', {'formation_dates': 1222, 'latest_values': 6110,
        'prior_year_values': 6110, 'prefix_values': 73320, 'vector_selection_values_equal': 6110,
        'publication_boundary_checks': len(edges), 'latest_period_differences_from131': 0,
        'latest_clock_differences_from131': 0, 'conditional_gaps': 0,
        'conservative_latest_missing_dates': conservative_missing,
        'historical_independent_sample': False, 'new_targets_or_accounts': 0})
    qualification = {'source_ready_for_development': True, 'conditional_power_input_ready': True,
        'qualified_scope': 'Five monthly power-type official comparable growth fields, latest released record,12report prefix and prior-calendar-year same period, using retained own-publication clocks at1222actual formation cutoffs.',
        'periods': 68, 'monthly_values': 340, 'prior_values_unchanged': 335, 'new_primary_monthly_values': 5,
        'actual_formation_dates': 1222, 'all_conditional_inputs_complete': True,
        'conservative_latest_report_complete_days': 1222-len(conservative_missing),
        'conservative_latest_report_missing_days': len(conservative_missing),
        'market_preparation_in_this_run': False, 'new_strategy_designed': False,
        'immutable_first_vintage_certified': False, 'deployment_allowed': False,
        'limits': 'Five energy-core quantities and44-carrier market readiness remain source131scope; full565member actual market restore/reconciliation remains required before candidate design/execution. Thermal generation is not pure coal burn; hydropower growth is not measured inflow or causal weather. Current-vintage bounds are incomplete and no stale fill is used to repair them.'}
    write_json(OUT/'input-qualification.json', qualification)
    shutil.copyfile(__file__, OUT/'input-validation-code.py')
    print(json.dumps({'monthly_values': 340, 'old_values_unchanged': 335, 'actual_dates': len(frame),
                      'conditional_gaps': 0, 'conservative_missing_days': len(conservative_missing),
                      'boundary_checks': len(edges), 'NAS_members_copied': len(copies)}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
