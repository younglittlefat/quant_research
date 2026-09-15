"""Literal crop-table fields and complete, optional daily source states."""
from datetime import datetime, timedelta
import re
import numpy as np
import pandas as pd

STAGES = {'Soybeans Planted': 'planted', 'Soybeans Emerged': 'emerged', 'Soybean Condition': 'condition',
    'Soybeans Blooming': 'blooming', 'Soybeans Setting Pods': 'setting_pods',
    'Soybeans Dropping Leaves': 'dropping_leaves', 'Soybeans Harvested': 'harvested'}
PROGRESS_COLUMNS = ['prior_year_as_published', 'previous_week', 'current', 'five_year_average_as_published']
CONDITION_COLUMNS = ['very_poor', 'poor', 'fair', 'good', 'excellent']
QUARANTINE = {'2021-04-05', '2022-11-29', '2025-11-17'}
STATUS = {'available': 0, 'table_absent': 1, 'explicit_na': 2, 'source_expired': 3, 'no_admitted_report': 4}


def label(value):
    if value.endswith(' States'): return 'aggregate'
    return value.lower().replace(' ', '_')


def table_periods(table, release):
    if table['condition']:
        current = datetime.fromisoformat(table['condition_reference_sunday']).date()
        assert current.weekday() == 6 and current < datetime.fromisoformat(release).date()
        return {'current': current.isoformat(), 'previous_week': (current-timedelta(days=7)).isoformat(),
            'prior_year_as_published': 'Previous year: no exact observation date printed'}
    lines = [s.strip() for s in table['original_section'].splitlines() if s.strip()]
    headers = [i for i, s in enumerate(lines) if ':' in s and re.search(r'\bState\b', s) and re.search(r'[A-Za-z]+\s+\d+,', s)]
    assert len(headers) == 1, table['heading']
    i = headers[0]; months = [x.strip() for x in lines[i].split(':')[1:]]
    years = [x.strip() for x in lines[i+1].split(':')[1:]]
    assert len(months) == len(years) == 4
    assert years[3] == 'Average' and re.fullmatch(r'\d{4}-\d{4}', months[3])
    dates = [datetime.strptime(months[n]+' '+years[n], '%B %d, %Y').date() for n in range(3)]
    a, b = map(int, months[3].split('-')); current = dates[2]
    assert b-a == 4 and b == current.year-1 and dates[0].year == current.year-1
    assert current.weekday() == 6 and (current-dates[1]).days == 7
    assert 0 < (datetime.fromisoformat(release).date()-current).days <= 8
    return {**{key: value.isoformat() for key, value in zip(PROGRESS_COLUMNS[:3], dates)},
        'five_year_average_as_published': months[3],
        'prior_year_date_is_literal_column_label_not_recovered_survey_timestamp': True}


def original_fields(reports):
    enriched = []; catalogue = {}; raw_cells = 0
    for report in reports:
        release = report['declared_release_date']; fields = {}; tables = []; current_dates = set()
        for table in report['soybean_tables']:
            stage = STAGES[table['heading'].split(' - Selected States')[0]]
            periods = table_periods(table, release); current_dates.add(periods['current'])
            columns = CONDITION_COLUMNS if table['condition'] else PROGRESS_COLUMNS
            for row in table['rows']:
                row_label = label(row['label'])
                for column, value, token in zip(columns, row['values'], row['tokens']):
                    key = f'{stage}.{row_label}.{column}'
                    assert key not in fields
                    fields[key] = {'value': value, 'token': token}
                    definition = {'field': key, 'table': stage, 'row': row['label'], 'column': column, 'unit': 'percent'}
                    assert key not in catalogue or catalogue[key] == definition
                    catalogue[key] = definition; raw_cells += 1
            tables.append({'table': stage, 'heading': table['heading'], 'periods': periods,
                'coverage_percent': table['coverage_percent'], 'coverage_acreage_year': table['coverage_acreage_year'],
                'selected_states': table['selected_states']})
        assert len(current_dates) <= 1, release
        day_end = (pd.Timestamp(release)+pd.Timedelta(days=1)).tz_localize('America/New_York').tz_convert('Asia/Shanghai').tz_localize(None)
        enriched.append({'release': release, 'raw_sha256': report['raw_sha256'], 'url': report['url'],
            'available_at': day_end, 'reference_sunday': next(iter(current_dates), None),
            'quarantined': release in QUARANTINE, 'tables': tables, 'fields': fields})
    assert raw_cells == 33557 and len(catalogue) == 561
    return enriched, [catalogue[key] for key in sorted(catalogue)]


def daily_inputs(enriched, dates, catalogue):
    keys = [v['field'] for v in catalogue]
    accepted = [r for r in enriched if not r['quarantined']]
    assert len(accepted) == 180
    clock = pd.DataFrame([{'release': r['release'], 'available_at': r['available_at'], 'raw_sha256': r['raw_sha256']} for r in accepted])
    assert clock.available_at.is_monotonic_increasing and clock.available_at.is_unique
    raw_values = []; usable_values = []; statuses = []; selections = []; boundaries = []
    for date in dates:
        cutoff = date+pd.Timedelta(hours=23, minutes=59)
        known = [r for r in accepted if r['available_at'] <= cutoff]
        assert known, date
        selected = known[-1]; age = (cutoff-selected['available_at']).total_seconds()/86400
        assert age >= 0
        expired = age > 21
        raw = []; usable = []; states = []
        for key in keys:
            entry = selected['fields'].get(key)
            value = None if entry is None else entry['value']
            state = STATUS['source_expired'] if expired else STATUS['table_absent'] if entry is None else STATUS['explicit_na'] if value is None else STATUS['available']
            raw.append(np.nan if value is None else value)
            usable.append(value if state == STATUS['available'] else np.nan)
            states.append(state)
        raw_values.append(raw); usable_values.append(usable); statuses.append(states)
        selections.append({'trade_date': date, 'cutoff': cutoff, 'release': selected['release'],
            'available_at': selected['available_at'], 'raw_sha256': selected['raw_sha256'],
            'reference_sunday': selected['reference_sunday'], 'source_age_days': age, 'source_expired': expired,
            'first_vintage_certified': False, 'available_fields': states.count(STATUS['available']),
            'absent_fields': states.count(STATUS['table_absent']), 'na_fields': states.count(STATUS['explicit_na'])})
    selected = pd.DataFrame(selections)
    alternate = pd.merge_asof(selected[['trade_date', 'cutoff']], clock, left_on='cutoff', right_on='available_at', direction='backward')
    for column in ['release', 'available_at', 'raw_sha256']: assert selected[column].equals(alternate[column]), column
    raw = pd.DataFrame(raw_values, columns=keys); usable = pd.DataFrame(usable_values, columns=keys)
    states = pd.DataFrame(statuses, columns=keys, dtype='uint8')
    assert np.array_equal(usable.notna().to_numpy(), states.to_numpy() == STATUS['available'])
    assert np.array_equal(usable.to_numpy()[usable.notna().to_numpy()], raw.to_numpy()[usable.notna().to_numpy()])
    # An independent original-field lookup checks every slot, including each kind of absence.
    by_sha = {r['raw_sha256']: r for r in accepted}
    for i, row in enumerate(selected.itertuples()):
        source = by_sha[row.raw_sha256]
        for k, key in enumerate(keys):
            entry = source['fields'].get(key)
            value = None if entry is None else entry['value']
            observed = raw.iat[i, k]
            assert (value is None and pd.isna(observed)) or observed == value
            code = int(states.iat[i, k])
            if row.source_age_days > 21: assert code == STATUS['source_expired'] and pd.isna(usable.iat[i, k])
            elif entry is None: assert code == STATUS['table_absent']
            elif value is None: assert code == STATUS['explicit_na']
            else: assert code == STATUS['available'] and usable.iat[i, k] == value
    for i, report in enumerate(accepted):
        at = report['available_at']
        assert [r for r in accepted if r['available_at'] <= at-pd.Timedelta(nanoseconds=1)] == accepted[:i]
        assert [r for r in accepted if r['available_at'] <= at][-1]['raw_sha256'] == report['raw_sha256']
        first = dates[dates+pd.Timedelta(hours=23, minutes=59) >= at]
        expiry = at+pd.Timedelta(days=21)
        boundaries.append({'release': report['release'], 'raw_sha256': report['raw_sha256'], 'available_at': at.isoformat(),
            'previous_release_before_timestamp': None if i == 0 else accepted[i-1]['release'],
            'first_Base_formation_date': first[0].date().isoformat() if len(first) else None,
            'expiry_boundary': expiry.isoformat(), 'valid_at_expiry': (expiry-at).total_seconds()/86400 <= 21,
            'expired_after_boundary': (expiry+pd.Timedelta(microseconds=1)-at).total_seconds()/86400 > 21})
    for frame in [raw, usable, states]: frame.insert(0, 'trade_date', dates)
    return selected, raw, usable, states, boundaries
