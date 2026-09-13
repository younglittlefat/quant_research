"""Reconcile original I22 feature stages before requesting recent stock data."""
from pathlib import Path
import argparse
import shutil
import sys
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_extended_event_targets import target_frame

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'


def compare(current, original, columns):
    require(current.index.equals(original.index), 'original I22 feature index differs')
    rows = {}
    for column in columns:
        a, b = current[column].to_numpy(dtype=float), original[column].to_numpy(dtype=float)
        require(np.array_equal(np.isnan(a), np.isnan(b)), 'original I22 missing-value mask differs: ' + column)
        rows[column] = float(np.nanmax(np.abs(a - b), initial=0.))
    return rows


def main(out):
    require(not out.exists(), 'index source prefix output already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    try:
        sys.path.insert(0, str(OUT / 'input-preparation/extended-inputs-v2/native_runtime'))
        from scripts.research.trend_following import trend_iter22_index_reconstitution_features as native
        source_ref = ref(PREP / 'index-reconstitution-original-sources-v1/sources.json')
        sources = read_json(verify_ref(source_ref, ROOT))
        frames = {name: pd.read_csv(verify_ref(record['copied_ref'], ROOT)) for name, record in sources['records'].items()}
        feature, event = frames['component_event_feature_panel'], frames['index_event_score_panel']
        for frame in [feature, event]:
            for column in ['event_date', 'previous_snapshot_date']:
                if column in frame:
                    frame[column] = pd.to_datetime(frame[column])
        reconstructed, event_audit = native.build_event_score_panel(feature)
        reconstructed.to_parquet(out / 'rebuilt-event-scores.parquet', index=False)
        event_audit.to_parquet(out / 'rebuilt-event-audit.parquet', index=False)
        event_columns = [c for c in event if c.startswith('I22-')]
        event_differences = compare(reconstructed.set_index('event_id').sort_index(), event.set_index('event_id').sort_index(), event_columns)
        write_json(out / 'event-score-prefix.json', dict(maximum_difference=max(event_differences.values()), differences=event_differences))
        require(max(event_differences.values()) <= 1e-10, 'original component-feature to event-score stage did not reproduce')
        old_folder = PREP / 'mapped-feature-formula-prefix-v5/I22'
        mapping_ref = ref(old_folder / 'original-mapping.csv')
        mapping = pd.read_csv(verify_ref(mapping_ref, ROOT))
        parent = target_frame(ref(old_folder / 'original-parent.parquet'))
        original_scores = pd.read_csv(old_folder / 'original-candidate-scores.csv', parse_dates=['formation_date'])
        input_ref = ref(OUT / 'input-preparation/extended-inputs-v2/extension.json')
        extension = read_json(verify_ref(input_ref, ROOT))
        inputs = pd.read_pickle(verify_ref(extension['old_input_ref'], ROOT))
        scored = native.build_candidate_score_panel(mapping, event, parent.index, inputs['calendar'])
        scored.to_parquet(out / 'rebuilt-candidate-scores.parquet', index=False)
        columns = [c for c in original_scores if 'I22-' in c]
        score_differences = compare(scored.set_index(['formation_date', 'etf_code']).sort_index(), original_scores.set_index(['formation_date', 'etf_code']).sort_index(), columns)
        write_json(out / 'candidate-score-prefix.json', dict(maximum_difference=max(score_differences.values()), differences=score_differences))
        require(max(score_differences.values()) <= 1e-10, 'original event-score to candidate-score stage did not reproduce')
        weight_ref = ref(PREP / 'extended-margin-targets-v2/query-001.parquet')
        weights = pd.read_parquet(verify_ref(weight_ref, ROOT))
        weights.trade_date = native._parse_dates(weights.trade_date)
        weights.weight = pd.to_numeric(weights.weight, errors='coerce')
        weights = weights.dropna(subset=['index_code', 'con_code', 'trade_date', 'weight']).drop_duplicates(['index_code', 'trade_date', 'con_code'], keep='last')
        expected_indices = set(mapping.loc[mapping.mapped_for_numeric_replay, 'instrument_basic_index'])
        require(set(weights.index_code) == expected_indices, 'prepared index-weight universe differs')
        changes, snapshot_audit = native.build_snapshot_change_panel(weights)
        keys = ['event_id', 'con_code']
        old = feature.set_index(keys).sort_index()
        current = changes[changes.event_date <= feature.event_date.max()].set_index(keys).sort_index()
        missing, added = old.index.difference(current.index), current.index.difference(old.index)
        common = old.index.intersection(current.index)
        weight_columns = ['weight_before', 'weight_after', 'dw', 'q', 'a', 'benchmark_weight', 'turnover', 'delta_neff']
        source_differences = compare(current.loc[common], old.loc[common], weight_columns)
        tail = changes[changes.event_date > feature.event_date.max()].copy()
        tail.to_parquet(out / 'recent-snapshot-changes.parquet', index=False)
        snapshot_audit.to_parquet(out / 'current-snapshot-audit.parquet', index=False)
        old_match = not len(missing) and not len(added) and max(source_differences.values()) <= 1e-10
        write_json(out / 'preparation.json', dict(status='original_index_feature_stages_verified_recent_source_pending',
            original_event_score_differences=event_differences, original_candidate_score_differences=score_differences,
            original_weight_source_prefix_matches=old_match, original_weight_source_differences=source_differences,
            missing_original_component_events=[list(k) for k in missing], added_historical_component_events=[list(k) for k in added],
            original_last_event=str(feature.event_date.max()), current_last_snapshot=str(weights.trade_date.max()),
            recent_event_count=int(tail.event_id.nunique()), recent_constituents=sorted(tail.con_code.unique()),
            recent_changes_ref=ref(out / 'recent-snapshot-changes.parquet'),
            source_refs=[source_ref, mapping_ref, input_ref, weight_ref, ref(old_folder / 'prefix.json')],
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__), ref(native._contract().__file__)],
            candidate_returns_computed=0, source_queries=0, provider_calls=0, seconds=time.perf_counter() - started,
            boundary='The actual original published component features and event scores are verified stage by stage. Preserve their historical consumed values after verification. New events require original stock observations and complete monthly snapshot acquisition through the selected2026-09-08 endpoint; current database maximum2026-07-31 alone does not certify later event absence. Original historical identity/PIT and annual DATECTRL limitations remain.'))
        print(dict(original_feature_stages_verified=True, historical_weight_source_matches=old_match,
            recent_events=int(tail.event_id.nunique()), recent_constituents=int(tail.con_code.nunique())), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))
