"""Extend the original accounting formulas after their raw sources are captured.

The original build method is unchanged except that its approval-hash assertion
checks the frozen historical rectangle, whose bytes must still match exactly.
"""
from hashlib import sha256
from pathlib import Path
import argparse
import inspect
import json
import shutil
import sys
import textwrap
import time

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref, read_reference
from trend_history_extended_event_targets import target_frame


def verified_frame(reference):
    assert file_ref(reference['path']) == reference
    return pd.read_parquet(reference['path'])


def captured_period(capture_root, endpoint, period):
    receipts = read_reference(file_ref(capture_root / 'receipts.json'))
    leaves = read_reference(file_ref(capture_root / 'leaf-coverage.json'))
    selected = [r for r in leaves if r['endpoint'] == endpoint and r['params'].get('period') == period
                and r['coverage'] == 'complete_pagination']
    if len(selected) != 1:
        return None, []
    numbers = selected[0]['completed_page_numbers']
    records = [r for r in receipts if r['number'] in numbers]
    assert len(records) == len(numbers)
    frames = [verified_frame(r['data_ref']) for r in records]
    return pd.concat(frames, ignore_index=True), [r['data_ref'] for r in records]


def merge_financial(raw, additions, fields):
    """Use current captured versions for their exact original ingestion keys."""
    keys = ['ts_code', 'ann_date', 'f_ann_date', 'end_date', 'report_type', 'update_flag']
    assert set(keys + fields) <= set(raw) and set(keys + fields) <= set(additions)
    first, later = raw.copy(), additions.copy()
    for frame in [first, later]:
        for key in keys:
            frame[key] = frame[key].fillna('').astype(str).str.strip()
    later = later.drop_duplicates(keys + fields)
    assert not later.duplicated(keys).any(), 'captured financial keys contain conflicting numeric versions'
    current = pd.MultiIndex.from_frame(later[keys])
    replaced = pd.MultiIndex.from_frame(first[keys]).isin(current)
    merged = pd.concat([first.loc[~replaced], later], ignore_index=True, sort=False)
    return merged, dict(old_rows=len(raw), captured_rows=len(additions), old_key_rows_replaced=int(replaced.sum()),
                        retained_captured_versions=len(later), output_rows=len(merged))


def pit_tail(raw, days, codes):
    """The original planning selector, preserving strict publication timing."""
    raw = raw[raw.ts_code.isin(codes)].copy()
    for col in ['ann_date', 'f_ann_date', 'end_date', 'visible_date']:
        if col in raw:
            raw[col] = pd.to_datetime(raw[col].astype(str).str.replace('-', '', regex=False).str[:8],
                                       format='%Y%m%d', errors='coerce')
    raw['visible'] = raw[['ann_date', 'f_ann_date']].max(axis=1) if 'f_ann_date' in raw else raw.ann_date
    if 'report_type' in raw:
        raw = raw[raw.report_type.astype(str).eq('1')]
    raw = raw[raw.visible.notna() & raw.end_date.notna()]
    rows = []
    for day in days:
        eligible = raw[raw.visible.lt(day) & raw.end_date.ge(day - pd.Timedelta(days=550))]
        eligible = eligible.sort_values(['ts_code', 'end_date', 'visible']).drop_duplicates('ts_code', keep='last').copy()
        eligible['formation_date'] = day
        rows.append(eligible)
    return pd.concat(rows, ignore_index=True)


def mapping_tail(original, weights, days):
    weights = weights.copy()
    weights.trade_date = pd.to_datetime(weights.trade_date.astype(str).str.replace('-', '', regex=False).str[:8],
                                        format='%Y%m%d', errors='raise')
    weights.weight = pd.to_numeric(weights.weight, errors='coerce')
    assert not weights.duplicated(['index_code', 'trade_date', 'con_code']).any()
    assert original.groupby('etf_code').index_code.nunique().eq(1).all()
    rows = []
    for etf, index in original[['etf_code', 'index_code']].drop_duplicates().itertuples(index=False, name=None):
        history = weights[weights.index_code.eq(index)]
        dates = pd.DatetimeIndex(sorted(history.trade_date.unique()))
        for day in days:
            pos = dates.searchsorted(day, side='left') - 1
            if pos < 0 or (day - dates[pos]).days > 120:
                continue
            selected = history[history.trade_date.eq(dates[pos])].copy()
            total = selected.weight.clip(lower=0).sum()
            if total <= 0:
                continue
            selected['constituent_weight'] = selected.weight.clip(lower=0) / total
            selected['formation_date'], selected['etf_code'], selected['snapshot_date'] = day, etf, dates[pos]
            rows.append(selected[['formation_date', 'etf_code', 'index_code', 'snapshot_date', 'con_code', 'constituent_weight']])
    result = pd.concat(rows, ignore_index=True)
    result = result[result.con_code.str.match(r'^\d{6}\.(SH|SZ|BJ)$')]
    return result[result.groupby(['formation_date', 'etf_code']).constituent_weight.transform('sum') > .85]


def main(capture_root, prefix_path, out):
    root = Path(__file__).resolve().parents[1] / 'artifacts/trend-history-capital-v1'
    sys.path.insert(0, str(root / 'input-preparation/extended-inputs-v2/native_runtime'))
    from scripts.research.trend_following import trend_iter37_41_accounting_campaign as native
    out, capture_root = Path(out), Path(capture_root)
    assert not out.exists()
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    prefix_ref = file_ref(prefix_path)
    prefix = read_reference(prefix_ref)
    assert prefix['status'] == 'original_formula_prefix_verified_not_extended_or_admitted' and len(prefix['records']) == 77
    for reference in prefix['code_refs']:
        assert file_ref(reference['path']) == reference
    capture_summary_ref = file_ref(capture_root / 'summary.json')
    captured = read_reference(capture_summary_ref)
    assert captured['status'] in {'raw_source_acquisition_finished_not_admitted', 'raw_source_subset_frozen_not_admitted'}
    if captured['status'] == 'raw_source_subset_frozen_not_admitted':
        assert {(r['endpoint'], r['period']) for r in captured['completed_subset']} == {
            (endpoint, period) for endpoint in ['balancesheet_vip', 'income_vip'] for period in ['20260331', '20260630']}
    snapshot_ref = captured['accounting_snapshot_ref']
    snapshot = read_reference(snapshot_ref)
    raw_tables = {r['label']: verified_frame(r['result_ref']) for r in snapshot['receipts'] if 'result_ref' in r}
    prefix_cache = Path(prefix['original_cache_refs'][0]['copied_ref']['path']).parent
    for row in prefix['original_cache_refs']:
        assert file_ref(row['copied_ref']['path']) == row['copied_ref']
    old_parent = pd.read_pickle(prefix_cache / 'parent_targets.pkl')
    event_ref = file_ref(root / 'input-preparation-final/extended-event-targets-v2/extension.json')
    event = read_reference(event_ref)
    parent_ref = next(r['targets_ref'] for r in event['records'] if r['definition_id'] == 'I09-A01-frozen-reference')
    parent = target_frame(parent_ref).reindex(columns=old_parent.columns)
    assert old_parent.index.difference(parent.index).empty
    parent.loc[old_parent.index, old_parent.columns] = old_parent
    extra_dates = parent.index.difference(old_parent.index)
    assert len(extra_dates) and extra_dates.min() > old_parent.index.max()
    cache = out / 'cache'
    cache.mkdir()
    parent.to_pickle(cache / 'parent_targets.pkl')
    old_mapping = pd.read_pickle(prefix_cache / 'source_mapping.pkl')
    weight_ref = file_ref(root / 'input-preparation-final/extended-margin-targets-v2/query-001.parquet')
    extra_mapping = mapping_tail(old_mapping, verified_frame(weight_ref), extra_dates)
    pd.concat([old_mapping, extra_mapping], ignore_index=True).to_pickle(cache / 'source_mapping.pkl')
    codes = sorted(extra_mapping.con_code.unique())
    native.CACHE = prefix_cache
    old_features = native.SourceFeatures()
    fields = old_features.fields
    del old_features
    merged, blockers, provider_refs, audits = {}, {}, [], {}
    for label, raw in raw_tables.items():
        consumed = sorted({col for source, col in fields.values() if source == label})
        if label in ['debt', 'interest', 'quality']:
            endpoint = 'balancesheet_vip' if label == 'debt' else 'income_vip'
            additions = []
            for period in ['20260331', '20260630']:
                frame, references = captured_period(capture_root, endpoint, period)
                if frame is None:
                    blockers.setdefault(label, []).append(dict(endpoint=endpoint, period=period, reason='no_complete_pagination_leaf'))
                else:
                    additions.append(frame)
                    provider_refs.extend(references)
            if label not in blockers:
                captured_rows = pd.concat(additions, ignore_index=True)
                keys = ['ts_code', 'ann_date', 'f_ann_date', 'end_date', 'report_type', 'update_flag']
                projection = captured_rows[keys + consumed].copy()
                for key in keys:
                    projection[key] = projection[key].fillna('').astype(str).str.strip()
                projection = projection.drop_duplicates(keys + consumed)
                conflicts = projection[projection.duplicated(keys, keep=False)]
                if not conflicts.empty:
                    conflict_path = out / (label + '-conflicting-captured-versions.parquet')
                    conflicts.to_parquet(conflict_path, index=False)
                    blockers.setdefault(label, []).append(dict(endpoint=endpoint,
                        reason='same_original_ingestion_key_has_conflicting_consumed_values',
                        conflicting_codes=sorted(conflicts.ts_code.unique()),
                        mapped_conflicting_codes=sorted(set(conflicts.ts_code) & set(codes)),
                        evidence_ref=file_ref(conflict_path)))
                else:
                    raw, audits[label] = merge_financial(raw, captured_rows, consumed)
        old = pd.read_pickle(prefix_cache / (label + '_pit.pkl'))
        if label in blockers:
            # Empty tail cannot accidentally become a parent fallback: all
            # definitions consuming this table are explicitly skipped below.
            tail = old.iloc[:0].copy()
        else:
            tail = pit_tail(raw, extra_dates, codes)
        pd.concat([old, tail], ignore_index=True, sort=False).to_pickle(cache / (label + '_pit.pkl'))
        merged[label] = dict(original_rows=len(old), added_rows=len(tail))
    native.CACHE = cache
    feature = native.SourceFeatures()
    original_method = textwrap.dedent(inspect.getsource(native.SourceFeatures.build))
    needle = 'np.round(targets[item["item_id"]].to_numpy(), 12)'
    assert original_method.count(needle) == 1
    changed = original_method.replace(needle,
        'np.round(targets[item["item_id"]].loc[historical_dates, historical_symbols].to_numpy(), 12)')
    method_path = out / 'original-build-with-frozen-prefix-hash.py'
    method_path.write_text(changed, encoding='utf-8')
    namespace = {**vars(native), 'historical_dates': old_parent.index, 'historical_symbols': old_parent.columns}
    exec(compile(changed, str(method_path), 'exec'), namespace)
    extension = read_reference(file_ref(root / 'input-preparation/extended-inputs-v2/extension.json'))
    assert file_ref(extension['new_input_ref']['path']) == extension['new_input_ref']
    inputs = pd.read_pickle(extension['new_input_ref']['path'])
    items = read_reference(prefix['plan_refs']['accepted_research_items.json'])
    records = []
    for item in items:
        name = item['item_id']
        unavailable = sorted(set(item['sources']) & set(blockers))
        if unavailable:
            records.append(dict(definition_id=name, status='recent_source_unresolved', blocked_sources=unavailable,
                                reasons={k: blockers[k] for k in unavailable}, candidate_returns_computed=0))
            continue
        pack = namespace['build'](feature, item, inputs)
        folder = out / 'definitions' / name
        folder.mkdir(parents=True)
        targets = {}
        for key, frame in pack['targets'].items():
            path = folder / (key + '.parquet')
            frame.rename_axis('formation_date').reset_index().to_parquet(path, index=False)
            targets[key] = file_ref(path)
        old = next(r for r in prefix['records'] if r['definition_id'] == name)
        errors = {}
        for key, reference in old['all_targets'].items():
            prior = target_frame(reference)
            delta = pack['targets'][key].reindex_like(prior).to_numpy() - prior.to_numpy()
            assert np.isfinite(delta).all() and np.max(np.abs(delta)) <= 1e-10, ('original control prefix changed', key)
            errors[key] = float(np.max(np.abs(delta)))
        records.append(dict(definition_id=name, status='prepared_not_admitted', targets_ref=targets[name],
            all_targets=targets, original_hash=pack['approved_target_hash'], original_and_control_prefix_differences=errors,
            full_extended_target_hash=sha256(np.round(pack['targets'][name].to_numpy(), 12).tobytes()).hexdigest(),
            formations=len(parent), added_formations=len(extra_dates), candidate_returns_computed=0))
        print(json.dumps(dict(definition=name, maximum_prefix_difference=max(errors.values()), formations=len(parent))), flush=True)
    body = dict(status='original_accounting_formula_extension_prepared_not_admitted', records=records,
        prefix_ref=prefix_ref, capture_summary_ref=capture_summary_ref, snapshot_ref=snapshot_ref,
        parent_ref=parent_ref, mapping_weight_ref=weight_ref, provider_refs=provider_refs, source_table_rows=merged,
        current_revision_merge=audits, code_refs=[file_ref(out / Path(__file__).name), file_ref(native.__file__), file_ref(method_path)],
        source_selector_boundary='Strict original snapshot_date<formation, maximum120days, retained A-share mass>.85; financial visible=max(ann,f_ann)<formation, report_type1, end_date>=formation-550days.',
        hash_boundary='The sole native-method alteration scopes the existing approval hash to its original dates and symbols. Full new-grid hashes are additional identity evidence, never replacements for original approval hashes.',
        seconds=time.perf_counter() - started, provider_calls=0, mysql_queries=0, candidate_returns_computed=0)
    (out / 'extension.json').write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(definitions=len(records), prepared=sum(r['status'] == 'prepared_not_admitted' for r in records),
                         seconds=body['seconds'])), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--capture-root', required=True)
    parser.add_argument('--prefix', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    try:
        main(args.capture_root, args.prefix, args.out)
    except BaseException as exc:
        folder = Path(args.out)
        if folder.is_dir() and not (folder / 'failure.json').exists():
            (folder / 'failure.json').write_text(json.dumps(dict(type=type(exc).__name__, reason=str(exc),
                seconds=time.perf_counter() - started, candidate_returns_computed=0,
                source_queries=0, provider_calls=0), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        raise
