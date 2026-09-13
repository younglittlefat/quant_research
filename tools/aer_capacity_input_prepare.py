"""Actual Source169 restoration, raw field/version views and unchanged Base prepare."""
from decimal import Decimal
from email.utils import parsedate_to_datetime
import json
import re
import shutil
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, file_hash
from aer_capacity_source import inspect, ref
from aer_capacity_input_source import ROOT, OUT, PREP, PERIODS, FIELDS, ADMITTED_FIELDS

CUMULATIVE_FIELDS = [f'row_{i:02}_{s}' for i in range(1, 20) for s in ['cumulative_pct', 'cumulative_yoy_pp']]
NUMBER = r'[+-]?\d+(?:\.\d+)?'


def restore(s, pf):
    proofs = []
    for group, selection in pf['selections'].items():
        for name, obj in selection.items():
            source = s.resolve(obj['sha256']); assert source.stat().st_size == obj['byte_size'] and file_hash(source) == obj['sha256']
            relative = name.removeprefix('inputs/market150/') if group == 'market150' else name
            dest = OUT/'inputs'/group/relative; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, dest); assert file_hash(dest) == obj['sha256']
            proofs.append({'source': group, 'member': name, 'ref': obj, 'destination': dest.relative_to(OUT).as_posix()})
    write_json(OUT/'input-proofs.json', {'references': proofs, 'all_NAS_hashes_equal': True})
    return proofs


def load_original(folder):
    receipt = read_json(folder/'receipt.json'); assert receipt['status'] == 'received' and receipt['http_status'] == 200 and receipt['redirects'] == 0
    assert file_hash(folder/'response.body') == receipt['body_ref']['sha256'] and file_hash(folder/'headers.txt') == receipt['headers_ref']['sha256']
    decoded, projection = inspect((folder/'response.body').read_bytes(), receipt['content_type'])
    assert decoded == (folder/'decoded.html').read_text(encoding='utf-8') and projection == read_json(folder/'inspection.json') and projection['two_table_parsers_equal']
    unique = []
    for table in projection['regex_tables']:
        if table not in unique: unique.append(table)
    numbers = [r for t in unique for r in t if len(r) in [3, 5] and all(re.fullmatch(NUMBER, c) for c in r[1:])]
    assert len(unique) == 1 and len(numbers) == 19
    return receipt, projection, numbers, unique[0]


def own_clock(projection):
    text = []
    for m in projection['metadata']:
        if m.get('name', '').lower() == 'pubdate': text.append(m['content'])
    for h in projection['headings']:
        text.extend(re.findall(r'20\d{2}[/\-]\d{2}[/\-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?', h['text']))
    assert text and all(re.fullmatch(r'20\d{2}[/\-]\d{2}[/\-]\d{2}\s+\d{2}:\d{2}(?::\d{2})?', t) for t in text)
    values = {pd.Timestamp(t).tz_localize('Asia/Shanghai').tz_convert('UTC') for t in text}; assert len(values) == 1
    return values.pop()


def byte_clocks(folder, receipt):
    captured = pd.Timestamp(receipt['finished_at']).tz_convert('UTC'); assert pd.Timestamp(receipt['started_at']) <= captured
    texts = re.findall(r'(?im)^Last-Modified:\s*([^\r\n]+)', (folder/'headers.txt').read_text(encoding='utf-8')); modified = []
    for value in texts:
        stamp = pd.Timestamp(parsedate_to_datetime(value)); assert stamp.tzinfo is not None; modified.append(stamp.tz_convert('UTC'))
    return [captured, *modified], {'captured_at': captured.isoformat(), 'http_last_modified': texts, 'parsed_http_last_modified': [v.isoformat() for v in modified]}


def capacity(pf):
    old = read_json(OUT/'inputs/review167/period-panel.json')['periods']; records = []; proofs = []; statistics = []; raw_values = 0
    for item in pf['originals']:
        period = item['period']; primary = OUT/'inputs'/item['primary_group']/item['primary_folder']; clockdir = OUT/'inputs'/item['clock_group']/item['clock_folder']
        receipt, projection, numbers, table = load_original(primary); cr, cp, cn, ct = load_original(clockdir)
        assert numbers == cn == old[period]['numbers'] and table == ct == old[period]['unique_table']
        own = own_clock(cp); assert own == pd.Timestamp(item['own_page_clock']).tz_localize('Asia/Shanghai').tz_convert('UTC')
        text = re.sub(r'\s+', '', projection['visible_text']); assert '本调查按季进行，数据未经季节调整。' in text
        assert '产能利用率：是指实际产出与生产能力（均以价值量计量）的比率。' in text
        pc, pp = byte_clocks(primary, receipt); cc, cq = byte_clocks(clockdir, cr); version = max([own, *pc, *cc])
        values = {}; cumulative = {}; cumulative_basis = {'1': None, '2': 'YTD_H1', '3': 'YTD_first_three_quarters', '4': 'annual'}[period[-1]]
        for i, (cells, registry) in enumerate(zip(numbers, pf['field_registry']), 1):
            assert registry['numeric_row'] == i and cells[0] in registry['label_variants']
            if i > 1: assert cells[0] == registry['stable_literal_label'] and registry['conditionally_admitted']
            else: assert not registry['conditionally_admitted'] and registry['stable_literal_label'] is None
            original_values = [Decimal(c) for c in cells[1:]]; assert len(original_values) == (2 if period.endswith('Q1') else 4)
            assert all(v.is_finite() for v in original_values) and all(0 <= original_values[j] <= 100 for j in range(0, len(original_values), 2))
            values[f'row_{i:02}_quarter_pct'] = float(original_values[0]); values[f'row_{i:02}_quarter_yoy_pp'] = float(original_values[1])
            cumulative[f'row_{i:02}_cumulative_pct'] = float(original_values[2]) if len(original_values) == 4 else np.nan
            cumulative[f'row_{i:02}_cumulative_yoy_pp'] = float(original_values[3]) if len(original_values) == 4 else np.nan
            statistics.append({'period': period, 'numeric_row': i, 'literal_label': cells[0], 'original_tokens': cells[1:], 'quarter_unit': 'percent', 'change_unit': 'percentage_point', 'cumulative_basis': cumulative_basis,
                'quarter_conditionally_admitted': i > 1, 'cumulative_economic_input_admitted': False}); raw_values += len(original_values)
        assert list(values) == FIELDS and list(cumulative) == CUMULATIVE_FIELDS
        records.append({'period': period, 'period_basis': 'quarter_original', 'cumulative_basis': cumulative_basis, 'total_literal_label': numbers[0][0],
            'release_at': own, 'available_at': own, 'captured_at': pc[0], 'version_available_at': version,
            'primary_sha256': file_hash(primary/'response.body'), 'clock_sha256': file_hash(clockdir/'response.body'), 'url': receipt['url'], **values, **cumulative})
        proofs.append({'period': period, 'primary_path': primary.relative_to(OUT).as_posix(), 'clock_path': clockdir.relative_to(OUT).as_posix(),
            'primary_ref': ref(primary/'response.body'), 'clock_ref': ref(clockdir/'response.body'), 'own_publication': own.isoformat(), 'primary_byte_clocks': pp,
            'clock_byte_clocks': cq, 'version_available_at': version.isoformat(), 'survey_text': old[period]['survey'], 'total_literal_label': numbers[0][0],
            'cumulative_basis': cumulative_basis, 'raw_values': sum(len(r)-1 for r in numbers), 'first_vintage_certified': False})
    reports = pd.DataFrame(records); assert reports.period.tolist() == PERIODS and reports.available_at.is_monotonic_increasing and np.isfinite(reports[FIELDS].to_numpy()).all()
    assert raw_values == 1444 and len(statistics) == 418 and reports[FIELDS+CUMULATIVE_FIELDS].notna().sum().sum() == 1444
    reports.to_parquet(OUT/'original-report-input.parquet', index=False)
    write_json(OUT/'source-validation.json', {'reports': proofs, 'report_count': 22, 'all_original_values': raw_values, 'quarter_fields': FIELDS, 'admitted_quarter_fields': ADMITTED_FIELDS,
        'field_registry': pf['field_registry'], 'excluded_total_fields': FIELDS[:2], 'cumulative_fields_not_admitted': CUMULATIVE_FIELDS, 'first_vintage_certified': False})
    write_json(OUT/'original-statistics.json', {'rows': statistics})
    return reports


def daily_view(reports, dates, clock_field, name):
    events = reports[[clock_field]].rename(columns={clock_field: 'event_clock'}).copy(); events['period_index'] = np.arange(len(reports))
    events = events.sort_values(['event_clock', 'period_index']); events['selected_index'] = events.period_index.cummax()
    left = pd.DataFrame({'formation_date': dates.strftime('%Y-%m-%d')}); left['cutoff'] = pd.to_datetime(left.formation_date+'T23:59:00+08:00', utc=True)
    selected = pd.merge_asof(left, events[['event_clock', 'selected_index']], left_on='cutoff', right_on='event_clock', direction='backward')
    records = []; boundaries = []
    for _, day in selected.iterrows():
        visible = reports.loc[reports[clock_field].le(day.cutoff)]; index = -1 if visible.empty else int(visible.index.max())
        assert (pd.isna(day.selected_index) and index == -1) or day.selected_index == index
        record = {'formation_date': day.formation_date, 'cutoff': day.cutoff, 'period': None, 'total_literal_label': None,
            'primary_sha256': None, 'clock_sha256': None, 'selected_available_at': pd.NaT, 'publication_age_days': None,
            'usable': False, 'unavailable_reason': 'no_visible_report', **{f: np.nan for f in FIELDS}}
        if index >= 0:
            r = reports.iloc[index]; age = (day.cutoff.tz_convert('Asia/Shanghai').normalize()-r.release_at.tz_convert('Asia/Shanghai').normalize()).days; usable = 0 <= age <= 120
            record.update(period=r.period, total_literal_label=r.total_literal_label, primary_sha256=r.primary_sha256, clock_sha256=r.clock_sha256,
                selected_available_at=r[clock_field], publication_age_days=age, usable=usable, unavailable_reason=None if usable else 'stale_publication')
            if usable: record.update({f: float(r[f]) for f in FIELDS})
        records.append(record)
    for event in events.event_clock:
        for offset in [-1, 0]:
            cutoff = event+pd.Timedelta(offset, unit='ns'); visible = reports.index[reports[clock_field].le(cutoff)]
            expected = None if visible.empty else int(visible.max()); prior = events.loc[events.event_clock.le(cutoff)]
            actual = None if prior.empty else int(prior.iloc[-1].selected_index); assert actual == expected
            boundaries.append({'cutoff': cutoff.isoformat(), 'offset_nanoseconds': offset, 'selected_index': actual, 'independent_index': expected})
    daily = pd.DataFrame(records); daily.to_parquet(OUT/f'daily-{name}-input.parquet', index=False); events.to_parquet(OUT/f'{name}-source-events.parquet', index=False)
    write_json(OUT/f'{name}-boundary-checks.json', {'checks': boundaries}); ages = daily.publication_age_days.dropna(); dev = daily.loc[daily.formation_date.le('2023-12-29')]
    return {'view': name, 'clock_field': clock_field, 'actual_dates_checked': len(daily), 'independent_selector_rows_equal': len(daily), 'source_event_checks': len(boundaries),
        'all_raw_quarter_values_equal': int(daily[FIELDS].notna().sum().sum()), 'admitted_values_equal': int(daily[ADMITTED_FIELDS].notna().sum().sum()),
        'usable_days': int(daily.usable.sum()), 'unavailable_days': int((~daily.usable).sum()), 'unavailable_reasons': daily.unavailable_reason.dropna().value_counts().to_dict(),
        'minimum_publication_age_days': None if ages.empty else int(ages.min()), 'maximum_publication_age_days': None if ages.empty else int(ages.max()),
        'first_period': daily.iloc[0].period, 'last_period': daily.iloc[-1].period, 'exposed_development_days': len(dev), 'exposed_development_distinct_reports': int(dev.period.nunique()),
        'transitions': daily.loc[daily.period.ne(daily.period.shift()) & daily.period.notna(), ['formation_date', 'period']].to_dict('records'),
        'report_count_is_not_effective_sample_size_or_power': True}


def execute(s, pf, plan):
    proofs = restore(s, pf); assert len(proofs) == 760; print(json.dumps({'restored_members': len(proofs), 'market_members': 565, 'GETs': 0}), flush=True)
    reports = capacity(pf)
    import aer_safe_input_prepare as helper
    helper.ROOT = ROOT; helper.OUT = OUT; helper.PREP = PREP
    write_json(OUT/'market-invocation.json', {'helper_ref': ref(ROOT/'tools/aer_safe_input_prepare.py'), 'function': 'market', 'overrides': {'ROOT': str(ROOT), 'OUT': str(OUT), 'PREP': str(PREP)}, 'actual_prepare_not_cached': True})
    dates = helper.market(pf, proofs); print(json.dumps({'actual_market_dates': len(dates), 'original_values': 1444, 'admitted_fields': len(ADMITTED_FIELDS)}), flush=True)
    page = daily_view(reports, dates, 'available_at', 'page-publication'); version = daily_view(reports, dates, 'version_available_at', 'captured-version')
    assert page['usable_days'] == 1222 and page['all_raw_quarter_values_equal'] == 46436 and page['admitted_values_equal'] == 43992 and page['last_period'] == '2026Q2'
    assert version['usable_days'] == 0 and version['all_raw_quarter_values_equal'] == 0 and version['unavailable_reasons'] == {'no_visible_report': 1222}
    write_json(OUT/'daily-input-review.json', {'page_publication': page, 'captured_version': version, 'first_vintage_certified': False})
    limits = ('Only latest36original quarter fields for18stable-literal industry rows under retained-page publication assumptions. All38quarter fields are projected but two total fields with changing literal labels are not economic-input-admitted; all cumulative originals retained without daily admission. '
        'No stable survey population, physical capacity, sector-level ranking, uniform threshold, seasonally adjusted, extra lag/difference/history or total-field normalization claim. '
        'Actual capture view has0historical days; first-vintage, production equivalence, opening depth and deployment are unqualified. Quarterly repeated values are not1222independent innovations. '
        'All I158/Iter04 and A200/A212/A215 failures, old charges/exposures/risk/power and at most2future confirmations each >=252unoccurred tradingdays remain.')
    qualification = {'source_ready_for_development': True, 'qualification_kind': 'conditional_retained_page_version_and_admitted_field_scope_only', 'actual_provider_prepare_completed': True,
        'actual_window': pf['actual_window'], 'market_members_copied': 565, 'carriers': 44, 'actual_formation_dates': 1222, 'base_target_cells_equal': 53768, 'component_mask_cells_equal': 53768,
        'report_periods': 22, 'all_original_values': 1444, 'raw_quarter_fields': FIELDS, 'admitted_quarter_fields': ADMITTED_FIELDS, 'excluded_total_fields': FIELDS[:2],
        'raw_quarter_daily_values': 46436, 'admitted_daily_values': 43992, 'page_clock_usable_days': 1222, 'captured_version_usable_days': 0,
        'scope_continuity_qualified': False, 'strict_historical_PIT_qualified': False, 'first_vintage_certified': False, 'deployment_allowed': False, 'candidate_designed': False, 'new_accounts': 0, 'limits': limits}
    write_json(OUT/'input-qualification.json', qualification)
    write_json(OUT/'review.json', {'status': 'inconclusive', 'execution_completed': True, **qualification,
        'observed': 'ZeroGET restoration and actual fullBase prepare completed:760members,44carriers1222days,53768targets/masks;22reports1444values,38quarter fields projected with36conditionally admitted; captured-version history0days.',
        'explanation': 'Complete declared industry-quarter inputs are computable under explicit retained-page assumptions; changing total and cumulative fields are not admitted. This is source qualification, not economic efficacy or replacement.',
        'memory_application': plan['memory_application'], 'failure_boundary': limits,
        'reopen_condition': 'An evidenced consumed-field/clock/market defect or new vintage proof; any new total/cumulative/depth dependency first requires complete explicit qualification.',
        'next_action': 'Independently verify all raw originals, fields, realBase and both daily views; then fresh central storage search and exact old economic mechanisms before A216 design. No I158/Iter04 retuning or qualified replacement.',
        'candidate_returns': None, 'candidate_full_return': None})
    print(json.dumps({'page_usable': page['usable_days'], 'captured_version_usable': version['usable_days'], 'admitted_daily_values': 43992, 'max_publication_age': page['maximum_publication_age_days']}), flush=True)
