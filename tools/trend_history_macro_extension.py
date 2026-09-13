"""Extend original I21 macro factors and targets from frozen source snapshots."""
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


def main(out, capture=None, scores_from=None):
    require(not out.exists(), 'macro extension output already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    try:
        sys.path.insert(0, str(OUT / 'input-preparation/extended-inputs-v2/native_runtime'))
        from scripts.research.trend_following import trend_iter21_macro_rate_curve_features as native
        contract = native._contract()
        snapshot_ref = ref(PREP / 'macro-source-snapshot-v1/snapshot.json')
        snapshot = read_json(verify_ref(snapshot_ref, ROOT))
        sources = {r['source']: pd.read_parquet(verify_ref(r['source_ref'], ROOT)) for r in snapshot['sources']}
        capture_refs, china_tail_complete = [], False
        if capture:
            require(read_json(capture / 'summary.json')['status'] == 'raw_source_acquisition_finished_not_admitted', 'capture not finished')
            leaves = read_json(capture / 'leaf-coverage.json')
            receipts = read_json(capture / 'receipts.json')
            complete = [r for r in leaves if r['endpoint'] == 'yc_cb' and r['coverage'] == 'complete_uncapped_query']
            for term in [1, 5, 10]:
                selected = [r for r in complete if r['params']['curve_term'] == term]
                days = []
                for row in selected:
                    days.extend(pd.date_range(row['params']['start_date'], row['params']['end_date']))
                expected = pd.date_range('2026-06-10', '2026-09-08')
                require(len(days) == len(set(days)) and pd.DatetimeIndex(sorted(days)).equals(expected), 'curve interval lacks complete disjoint query coverage')
            frames = []
            for row in complete:
                frame = pd.read_parquet(verify_ref(row['data_ref'], ROOT))
                require(set(frame.curve_type.astype(str)) <= {'0', '0.0'}, 'curve type changed')
                frames.append(frame.rename(columns={'trade_date': 'source_date', 'yield': 'yield_rate'})[['source_date', 'curve_term', 'yield_rate']])
                capture_refs.append(row['data_ref'])
            additions = pd.concat(frames, ignore_index=True).drop_duplicates()
            require(not additions.duplicated(['source_date', 'curve_term']).any(), 'conflicting curve observations')
            sources['china'] = pd.concat([sources['china'], additions], ignore_index=True)
            china_tail_complete = True
            capture_refs.extend([ref(capture / 'summary.json'), ref(capture / 'leaf-coverage.json')])
        input_extension = read_json(verify_ref(snapshot['extension_ref'], ROOT))
        inputs = pd.read_pickle(verify_ref(input_extension['new_input_ref'], ROOT))
        original = pd.read_csv(verify_ref(snapshot['original_factor_ref'], ROOT), parse_dates=['trade_date'])
        for column in [c for c in original if c.endswith('_source_date')]:
            original[column] = pd.to_datetime(original[column])
        factors, pit = native.build_macro_factor_panel(inputs, sources)
        factors.to_parquet(out / 'rebuilt-macro-factors.parquet', index=False)
        pit.to_parquet(out / 'pit-audit.parquet', index=False)
        left = factors.set_index('trade_date').reindex(original.trade_date)
        right = original.set_index('trade_date')
        differences = {}
        for column in right:
            a, b = left[column], right[column]
            require(a.isna().equals(b.isna()), 'macro historical missing-value mask changed: ' + column)
            if pd.api.types.is_numeric_dtype(b):
                value = (pd.to_numeric(a) - b).abs()
                differences[column] = float(value.max()) if value.notna().any() else 0.
                require(differences[column] <= 1e-10, 'macro original factor differs: ' + column)
            else:
                require(a.fillna(pd.Timestamp('1900-01-01')).equals(b.fillna(pd.Timestamp('1900-01-01'))), 'macro original source dates differ: ' + column)
        write_json(out / 'factor-prefix-differences.json', differences)
        # Retain the actual published feature prefix after comparing its source
        # rebuild, then append new dates. No historical estimator inputs change.
        factors = pd.concat([original, factors.loc[factors.trade_date > original.trade_date.max()]], ignore_index=True)
        factors.to_parquet(out / 'consumed-macro-factors.parquet', index=False)
        prefix_ref = ref(PREP / 'macro-event-option-formula-prefix-v1/I21/prefix.json')
        prefix = read_json(verify_ref(prefix_ref, ROOT))
        original_targets = {r['definition_id']: r for r in prefix['targets']}
        parent = target_frame(ref(PREP / 'extended-learning-targets-v2/consumed-parent-targets.parquet'))
        old_parent = target_frame(ref(PREP / 'macro-event-option-formula-prefix-v1/I21/original-parent.parquet'))
        require(old_parent.index.difference(parent.index).empty, 'macro parent dates missing')
        parent.loc[old_parent.index, old_parent.columns] = old_parent
        parent.rename_axis('formation_date').reset_index().to_parquet(out / 'consumed-parent.parquet', index=False)
        if scores_from:
            prior_extension = read_json(scores_from / 'extension.json')
            require(capture is None and prior_extension['snapshot_ref'] == snapshot_ref and not prior_extension['capture_refs'], 'cached macro source identity differs')
            require(ref(out / 'consumed-macro-factors.parquet')['sha256'] == ref(scores_from / 'consumed-macro-factors.parquet')['sha256'] and
                ref(out / 'consumed-parent.parquet')['sha256'] == ref(scores_from / 'consumed-parent.parquet')['sha256'], 'cached macro actual consumed inputs differ')
            scores = pd.read_parquet(scores_from / 'candidate-scores.parquet')
            capture_refs.extend([ref(scores_from / 'extension.json'), ref(scores_from / 'candidate-scores.parquet')])
        else:
            scores = native.build_candidate_score_panel(inputs, parent.index, factors)
        scores.to_parquet(out / 'candidate-scores.parquet', index=False)
        old_scores = pd.read_csv(PREP / 'macro-event-option-formula-prefix-v1/I21/original-candidate-scores.csv', parse_dates=['formation_date'])
        old_index = old_scores.set_index(['formation_date', 'etf_code'])
        score_index = scores.set_index(['formation_date', 'etf_code'])
        score_differences = {}
        for column in old_index:
            # The within-year date placebo intentionally changes with the new
            # year grid. Preserve that distinct diagnostic, not its old values.
            if column.startswith('DATECTRL-'):
                continue
            before = old_index[column].to_numpy(dtype=float)
            after = score_index[column].reindex(old_index.index).to_numpy(dtype=float)
            require(np.array_equal(np.isnan(before), np.isnan(after)) and
                np.allclose(before, after, rtol=0., atol=1e-10, equal_nan=True), 'macro original score did not reproduce: ' + column)
            score_differences[column] = float(np.nanmax(np.abs(before - after), initial=0.))
            score_index.loc[old_index.index, column] = old_index[column]
        scores = score_index.reset_index()
        scores.to_parquet(out / 'consumed-candidate-scores.parquet', index=False)
        write_json(out / 'score-prefix-boundary.json', dict(differences=score_differences,
            original_scores_ref=ref(PREP / 'macro-event-option-formula-prefix-v1/I21/original-candidate-scores.csv'),
            rule='After original scores reproduce within the fixed1e-10 tolerance, retain the actual original score doubles before strict allocation comparisons and append new rows. DATECTRL remains on its explicitly expanded year grid. No formula, parameter or tolerance change.'))
        weights, allocation = native.build_candidate_weights(scores, parent, inputs)
        allocation.to_parquet(out / 'allocation.parquet', index=False)
        records, controls = [], []
        selected = set(prefix['candidate_differences'])
        for item, frame in weights.items():
            previous = target_frame(original_targets[item]['targets_ref'])
            require(previous.index.difference(frame.index).empty, 'macro original target grid missing')
            delta = np.abs(frame.reindex(index=previous.index, columns=previous.columns).to_numpy() - previous.to_numpy())
            require(np.isfinite(delta).all(), 'macro target differences nonfinite')
            maximum = float(delta.max())
            path = out / (item + '.parquet')
            frame.rename_axis('formation_date').reset_index().to_parquet(path, index=False)
            record = dict(definition_id=item, targets_ref=ref(path), original_targets_ref=original_targets[item]['targets_ref'], historical_max_difference=maximum,
                status='prepared_not_admitted' if maximum <= 1e-10 else 'historical_target_difference_requires_review')
            if item in selected:
                record['china_curve_tail_complete'] = china_tail_complete
                record['depends_on_china_curve'] = not item.startswith('I21-A')
                records.append(record)
            elif item in contract.CONTROLS:
                controls.append(record)
        write_json(out / 'extension.json', dict(status='macro_formula_preparation_not_source_or_account_admission', records=records, controls=controls,
            snapshot_ref=snapshot_ref, prefix_ref=prefix_ref, capture_refs=capture_refs, china_curve_tail_complete=china_tail_complete,
            source_refs=[snapshot['extension_ref'], ref(out / 'consumed-macro-factors.parquet'), ref(out / 'consumed-parent.parquet'),
                ref(out / 'consumed-candidate-scores.parquet'), ref(out / 'score-prefix-boundary.json')],
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__), ref(contract.__file__)],
            mysql_queries=0, provider_calls=0, candidate_returns_computed=0, seconds=time.perf_counter() - started,
            boundary='Original strict-prior source mapping, robust shocks, prediction betas and native controls. A historical profile pass is not recent source coverage. Annual date-shift placebo changes require separate original/extended control identity review; no new NAV or future evidence.'))
        print(dict(selected=len(records), prefix_passes=sum(r['historical_max_difference'] <= 1e-10 for r in records), china_tail_complete=china_tail_complete), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--capture')
    parser.add_argument('--scores-from')
    args = parser.parse_args()
    main(Path(args.out), Path(args.capture) if args.capture else None, Path(args.scores_from) if args.scores_from else None)
