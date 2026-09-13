"""Execute the frozen Source155 actual-market and two-clock input checks."""
from copy import deepcopy
from decimal import Decimal
from email import message_from_string
from email.utils import parsedate_to_datetime
from pathlib import Path
import json
import re
import shutil

import numpy as np
import pandas as pd
from aer_safe_input_source import ROOT, OUT, PREP, TRIAL, MONTHS, FIELDS, CODE, ledger, ref
from aer_safe_monthly_verify import Visible
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.lanes import aer_actual


def restore(s, pf):
    proofs = []
    for label, selection in [('source154', pf['source154_selection']), ('market150', pf['market_selection'])]:
        for name, obj in selection.items():
            relative = name.removeprefix('inputs/market148/') if label == 'market150' else name
            src = s.resolve(obj['sha256']); assert src.stat().st_size == obj['byte_size']
            dest = OUT/'inputs'/label/relative; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src, dest)
            assert file_hash(dest) == obj['sha256']
            proofs.append({'source': label, 'member': name, 'ref': obj, 'destination': dest.relative_to(OUT).as_posix()})
    write_json(OUT/'input-proofs.json', {'references': proofs, 'all_NAS_hashes_equal': True})
    return proofs


def source(pf):
    folder = OUT/'inputs/source154'; inventory = read_json(folder/'full-monthly-inventory.json')
    common = read_json(folder/'common-field-inventory.json'); articles = inventory['articles']; rows = common['records']
    assert [a['month'] for a in articles] == [a['month'] for a in rows] == MONTHS
    assert not inventory['acquisition_gaps'] and not inventory['field_gaps']
    printed = []; proofs = []
    labels = {'conversion': {'receipts': '结汇', 'payments': '售汇'},
              'cross_border': {'receipts': '涉外收入', 'payments': '对外付款'}}
    for a, row, original in zip(articles, rows, pf['originals']):
        assert row['month'] == original['month'] and sorted(row['fields']) == FIELDS
        rawfile = folder/original['members']['body']; digest = file_hash(rawfile)
        assert digest == a['original_ref']['sha256'] == row['original_ref']['sha256'] == original['call']['body_ref']['sha256']
        raw = rawfile.read_bytes().decode('utf-8'); reader = Visible(); reader.feed(raw)
        visible = re.sub(r'\s+', '', ''.join(reader.parts)); assert a['body'] in visible and a['title'] in visible
        release = re.findall(r'var\s+RELEASETIME\s*=\s*"([^"]*)"', raw)
        displayed = re.findall(r'发布日期[：:]([0-9-]{10})', visible)
        assert release == [a['release_time_field']] and set(displayed) == {row['display_publication_date']}
        assert release[0][:10] == row['display_publication_date'] and release[0] == row['reported_publication_time']
        own = pd.Timestamp(release[0]).tz_localize('Asia/Shanghai')
        available = max(own, own.normalize()+pd.Timedelta(hours=20)).tz_convert('UTC')
        call = original['call']; captured = pd.Timestamp(call['finished_at']).tz_convert('UTC')
        assert pd.Timestamp(call['started_at']) <= captured and a['captured_at'] == call['started_at']
        headerfile = folder/original['members']['headers']; assert file_hash(headerfile) == call['headers_ref']['sha256']
        headers = message_from_string(headerfile.read_text(encoding='utf-8'))
        modified_text = headers.get('Last-Modified')
        assert modified_text == a['http_last_modified'] == call['http_last_modified']
        modified = pd.Timestamp(parsedate_to_datetime(modified_text)).tz_convert('UTC') if modified_text else pd.NaT
        version = max([available, captured]+([] if pd.isna(modified) else [modified]))
        values = {}
        for field in FIELDS:
            v = row['fields'][field]; table, currency, side = field.rsplit('_', 2)
            assert v['original_ref']['sha256'] == digest and v['original_span'] in a['body'] and v['original_span'] in visible
            expected_unit = '亿元人民币' if currency == 'CNY' else '亿美元'; assert v['unit'] == expected_unit
            matched = re.findall(labels[table][side]+r'([0-9]+(?:\.[0-9]+)?)'+expected_unit, v['original_span'])
            assert matched == [v['printed_value']] and Decimal(matched[0]) > 0 and '累计' not in v['original_span']
            values[field] = float(Decimal(matched[0]))
        assert not a['first_vintage_certified'] and a['monthly_available_at'] is None and row['available_at'] is None
        assert a['domestic_nonresident_receipts_included_in_definition'] and '发生的境内收付款' in visible
        printed.append({'month': row['month'], 'release_at': own.tz_convert('UTC'), 'available_at': available,
            'captured_at': captured, 'http_last_modified': modified, 'version_available_at': version,
            'original_sha256': digest, 'url': a['url'], **values})
        proofs.append({'month': row['month'], 'original_ref': ref(rawfile), 'header_ref': ref(headerfile),
            'common_fields_equal': 8, 'release_at': own.isoformat(), 'available_at': available.isoformat(),
            'captured_at': captured.isoformat(), 'http_last_modified': None if pd.isna(modified) else modified.isoformat(),
            'version_available_at': version.isoformat(), 'url_path_date': row['url_path_date'],
            'display_publication_date': row['display_publication_date'], 'all_original_spans_and_units_equal': True,
            'first_vintage_certified': False})
    monthly = pd.DataFrame(printed); assert np.isfinite(monthly[FIELDS].to_numpy()).all() and len(monthly) == 67
    assert monthly.available_at.is_monotonic_increasing and monthly.month.is_unique
    monthly.to_parquet(OUT/'common-monthly-input.parquet', index=False)
    write_json(OUT/'source-validation.json', {'originals': 67, 'printed_common_values_equal': 536, 'records': proofs,
        'meaning': common['meaning'], 'old_common_inventory_unchanged': True, 'first_vintage_certified': False,
        'version_policy': read_json(OUT/'plan.json')['source_contract']})
    return monthly


def market(pf, proofs):
    marketroot = OUT/'inputs/market150'; config0 = pf['market']['actual_relocated_config']
    oldprefix = str(Path(config0['snapshot_root']).parent); newprefix = str(marketroot); replacements = []
    def relocate(v, key=''):
        if isinstance(v, dict): return {k: relocate(x, key+'.'+k) for k, x in v.items()}
        if isinstance(v, list): return [relocate(x, key+f'[{i}]') for i, x in enumerate(v)]
        if isinstance(v, str) and v.startswith(oldprefix):
            result = newprefix+v[len(oldprefix):]; replacements.append({'key': key, 'old': v, 'new': result}); return result
        return v
    config = relocate(deepcopy(config0)); assert config['snapshot_root'] == str(marketroot/'snapshot44')
    mandate = read_json(PREP/'mandate.json'); plan = read_json(OUT/'plan.json')
    prepared = aer_actual.prepare({'config': config, 'workspace': str(ROOT), 'execution': mandate['execution'],
                                  'constraints': mandate['constraints'], 'window': plan['window']})
    dates = prepared['sessions']; targets = prepared['targets']; codes = list(targets)
    assert len(dates) == 1222 and len(codes) == 44 and prepared['source_preflight']['execution_inputs_ready']
    assert prepared['adapter'].snapshot.identity == pf['market']['snapshot_identity'] == '07a42536d62a31c680994b91c6858b21e3eb229844f607ee8142a729e2f7cedb'
    assert dates.min() == pd.Timestamp(plan['window']['start']) and dates.max() == pd.Timestamp(plan['window']['end'])
    matches = [p for p in proofs if p['source'] == 'market150' and p['ref']['sha256'] == 'ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225']
    assert len(matches) == 1
    expected = pd.read_parquet(OUT/matches[0]['destination']).set_index('formation_date')
    pd.testing.assert_frame_equal(targets.sort_index(axis=1), expected.sort_index(axis=1), check_exact=True, check_names=False)
    library = pd.read_parquet(marketroot/'return-library44.parquet').set_index('trade_date')
    observed = pd.read_parquet(marketroot/'observed-components44.parquet').set_index('trade_date')
    library.index = pd.to_datetime(library.index); observed.index = pd.to_datetime(observed.index)
    assert library.index.equals(dates) and observed.index.equals(dates) and set(library) == set(observed) == set(codes)
    assert np.isfinite(library.iloc[1:].to_numpy()).all()
    quote_checks = []
    for field, frame in prepared['adapter'].quotes.items():
        assert frame.index.equals(dates) and set(frame) == set(codes) and np.isfinite(frame.to_numpy()).all()
        assert (frame.to_numpy() >= 0).all() if field == 'volume' else (frame.to_numpy() > 0).all()
        quote_checks.append({'field': field, 'finite_cells': int(frame.size), 'zero_cells': int(frame.eq(0).to_numpy().sum())})
    reconstructed = prepared['adapter'].quotes['volume'].reindex(columns=codes).gt(0) & library.reindex(columns=codes).notna()
    pd.testing.assert_frame_equal(reconstructed, observed.reindex(columns=codes), check_exact=True, check_names=False)
    permissions = config['permission_receipts']; assert len(permissions) == 9
    for receipt in permissions:
        assert receipt['status'] == 'verified' and receipt['points'] <= 8000
        assert file_hash(Path(receipt['evidence_ref']['path'])) == receipt['evidence_ref']['sha256']
    targets.rename_axis('formation_date').reset_index().to_parquet(OUT/'prepared-base-targets.parquet', index=False)
    write_json(OUT/'market-validation.json', {'actual_relocated_config': config, 'replacements': replacements,
        'source_preflight': prepared['source_preflight'], 'snapshot_identity': prepared['adapter'].snapshot.identity,
        'market_members_copied': 565, 'market_bytes': 193932447, 'carriers': 44, 'formation_dates': 1222,
        'base_target_cells_equal': int(targets.size), 'component_mask_cells_equal': int(observed.size),
        'raw_quote_checks': quote_checks, 'permission_receipts': permissions, 'new_accounts': 0})
    return dates


def daily_view(monthly, dates, clock_field, name):
    # Capture order can differ from report order: select latest known MONTH, not last captured page.
    events = monthly[[clock_field]].rename(columns={clock_field: 'event_clock'}).copy()
    events['month_index'] = np.arange(len(monthly)); events = events.sort_values(['event_clock', 'month_index'])
    events['selected_index'] = events.month_index.cummax()
    left = pd.DataFrame({'formation_date': dates.strftime('%Y-%m-%d')})
    left['cutoff'] = pd.to_datetime(left.formation_date+'T23:59:00+08:00', utc=True)
    selected = pd.merge_asof(left, events[['event_clock', 'selected_index']], left_on='cutoff', right_on='event_clock', direction='backward')
    maxage = read_json(OUT/'plan.json')['source_contract']['max_publication_age_calendar_days']
    records = []; checked = 0
    for _, day in selected.iterrows():
        visible = monthly.loc[monthly[clock_field].le(day.cutoff)]
        index = -1 if visible.empty else int(visible.index.max())
        assert (pd.isna(day.selected_index) and index == -1) or day.selected_index == index
        record = {'formation_date': day.formation_date, 'cutoff': day.cutoff, 'source_view': name,
                  'month': None, 'original_sha256': None, 'publication_age_days': None,
                  'selected_available_at': pd.NaT, 'usable': False, 'unavailable_reason': 'no_visible_report',
                  **{f: np.nan for f in FIELDS}}
        if index >= 0:
            source_row = monthly.iloc[index]
            age = (day.cutoff.tz_convert('Asia/Shanghai').normalize()-source_row.release_at.tz_convert('Asia/Shanghai').normalize()).days
            assert source_row[clock_field] <= day.cutoff
            usable = 0 <= age <= maxage
            record.update(month=source_row.month, original_sha256=source_row.original_sha256,
                selected_available_at=source_row[clock_field], publication_age_days=age,
                usable=usable, unavailable_reason=None if usable else 'stale_publication')
            if usable:
                for field in FIELDS:
                    record[field] = float(source_row[field]); assert record[field] == float(visible.iloc[-1][field]); checked += 1
        records.append(record)
    daily = pd.DataFrame(records); daily.to_parquet(OUT/f'daily-{name}-input.parquet', index=False)
    # All real source event times, including those outside Base, must select the highest visible month.
    for _, event in events.iterrows():
        expected = monthly.index[monthly[clock_field].le(event.event_clock)].max()
        last = events.loc[events.event_clock.eq(event.event_clock)].iloc[-1]
        assert last.selected_index == expected
    events.to_parquet(OUT/f'{name}-source-events.parquet', index=False)
    transitions = daily.loc[daily.month.ne(daily.month.shift()) & daily.month.notna(), ['formation_date', 'month']].to_dict('records')
    ages = daily.publication_age_days.dropna()
    return {'view': name, 'clock_field': clock_field, 'actual_dates_checked': len(daily),
        'independent_selector_rows_equal': len(daily), 'source_event_checks': len(events), 'daily_values_equal': checked,
        'usable_days': int(daily.usable.sum()), 'unavailable_days': int((~daily.usable).sum()),
        'unavailable_reasons': daily.unavailable_reason.dropna().value_counts().to_dict(),
        'minimum_publication_age_days': None if ages.empty else int(ages.min()),
        'maximum_publication_age_days': None if ages.empty else int(ages.max()),
        'transitions': transitions, 'all_dependencies_before_cutoff': True,
        'after_Base_reports_selected': sorted(set(daily.month.dropna()) & {'2026-06', '2026-07'}),
        'first_month': daily.iloc[0]['month'], 'last_month': daily.iloc[-1]['month']}


def run():
    l = ledger(); s = CentralStore(); assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and not (OUT/'inputs').exists()
    pf = read_json(PREP/'preflight.json'); plan = read_json(OUT/'plan.json')
    for name in CODE: assert file_hash(ROOT/name) == pf['code_refs'][name]['sha256']
    shutil.copyfile(__file__, OUT/Path(__file__).name)
    proofs = restore(s, pf); print(json.dumps({'restored_members': len(proofs), 'market_members': 565}), flush=True)
    l.heartbeat(read_json(OUT/'execution.json')['token'], lease_seconds=1800)
    monthly = source(pf); dates = market(pf, proofs)
    print(json.dumps({'actual_market_prepare': True, 'carriers': 44, 'dates': len(dates), 'monthly_original_values': int(monthly[FIELDS].size)}), flush=True)
    page = daily_view(monthly, dates, 'available_at', 'page-publication')
    version = daily_view(monthly, dates, 'version_available_at', 'captured-version')
    assert page['usable_days'] == 1222 and page['daily_values_equal'] == 9776 and not page['after_Base_reports_selected']
    assert version['usable_days'] == 0 and version['unavailable_reasons'] == {'no_visible_report': 1222}
    assert page['last_month'] == '2026-05'
    review = {'page_publication': page, 'captured_version': version, 'first_vintage_certified': False}
    write_json(OUT/'daily-input-review.json', review)
    limits = ('Only latest8 directly printed monthly totals under explicit retained-page publication assumptions. '
        'Strict captured-version view has no historically visible report and does not certify first-vintage PIT. '
        'No bank-own/client/project breakdown, pre2021 or longer-lookback admission; no current/YTD backfill. '
        'Nonresident receipts include specified domestic transactions; conversion is not FX loan/deposit quantities. '
        'Preserve all original/current/cumulative and Source152 regional/accounting/scope conflicts; '
        'opening depth, production equivalence, economic efficacy and deployment remain uncertified.')
    qualification = {'source_ready_for_development': True, 'qualification_kind': 'conditional_retained_page_version_only',
        'actual_provider_prepare_completed': True, 'market_members_copied': 565, 'carriers': 44,
        'actual_formation_dates': 1222, 'base_target_cells_equal': 53768, 'component_mask_cells_equal': 53768,
        'originals': 67, 'common_monthly_values': 536, 'daily_common_values': 9776,
        'page_clock_usable_days': page['usable_days'], 'captured_version_usable_days': version['usable_days'],
        'strict_historical_PIT_qualified': False, 'first_vintage_certified': False, 'deployment_allowed': False,
        'candidate_designed': False, 'new_accounts': 0, 'limits': limits}
    write_json(OUT/'input-qualification.json', qualification)
    write_json(OUT/'review.json', {'status': 'inconclusive', 'execution_completed': True, **qualification,
        'observed': 'Source155 restored all565 market originals and actual44carrier/1222date Base preparation reproduced53768 target andmask cells. All67 original reports/536 values verified; retained-page view covers1222days/9776 values, captured-version view0days. No new provider request or account.',
        'explanation': 'The full declared inputs are computationally available under the frozen conditional page-publication policy; all actual acquired-byte clocks fall after Base. These separate findings permit conditional development falsification but cannot certify historical first vintage, future confirmation or replacement.',
        'memory_application': plan['memory_application'], 'failure_boundary': limits+' A203fourpowerfailures and all old attempts, failures, history exposure and scientific/future-confirmation gates remain.',
        'reopen_condition': 'Only a specific consumed field/clock/market error or independently obtained historical-vintage evidence reopens this completed input scope. Any new lookback or breakdown must first be separately complete.',
        'next_action': 'After NAS and fresh-process audit, use H61 plus fresh central storage search and exact legacy definitions to evaluate a materially distinct currency-conversion/client-nonresident-payment economic mechanism supported by the latest8 common fields. Freeze formula/carriers/controls and complete any additional required input scope before A214 targets; no A203 loan/deposit sign/window/geography retuning. Preserve conditional version qualification, all old failures and max2future confirmations >=252unoccurred tradingdays; no qualified replacement.',
        'candidate_returns': None, 'candidate_full_return': None})
    print(json.dumps({'page_clock': {k: v for k, v in page.items() if k != 'transitions'},
        'captured_version': {k: v for k, v in version.items() if k != 'transitions'}, 'source_ready_for_conditional_development': True}), flush=True)


if __name__ == '__main__': run()
