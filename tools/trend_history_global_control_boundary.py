"""Verify I33's horizon-dependent placebo without rewriting old controls."""
from pathlib import Path
import argparse
import shutil
import sys
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_extended_event_targets import target_frame

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'


def difference(left, right):
    require(left.index.equals(right.index), 'control comparison grid changed')
    a, b = left.to_numpy(dtype=float), right.to_numpy(dtype=float)
    require(np.array_equal(np.isnan(a), np.isnan(b)), 'control missing-value mask changed')
    return float(np.nanmax(np.abs(a - b), initial=0.))


def main(out):
    require(not out.exists(), 'control boundary output already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    try:
        sys.path.insert(0, str(OUT / 'input-preparation/extended-inputs-v2/native_runtime'))
        from scripts.research.trend_following import trend_iter33_global_absorption_features as native
        prepared = PREP / 'extended-global-absorption-targets-v3'
        extension_ref = ref(prepared / 'extension.json')
        extension = read_json(verify_ref(extension_ref, ROOT))
        require(all(r['historical_max_difference'] <= 1e-10 for r in extension['records']), 'I33 candidate prefix not reproduced')
        original_ref = CentralStore().legacy_document(native._contract().RUN_ID, 'artifact_paths/raw_candidate_score_panel')
        shutil.copyfile(verify_ref(original_ref, ROOT), out / 'original-raw-scores.csv')
        original = pd.read_csv(out / 'original-raw-scores.csv', parse_dates=['formation_date']).set_index(['formation_date', 'etf_code']).sort_index()
        current = pd.read_parquet(prepared / 'raw-scores.parquet').set_index(['formation_date', 'etf_code']).sort_index()
        records = []
        for item in native._contract().ALL_CANDIDATES:
            raw, control = 'raw_' + item, 'raw_CTRL-' + item + '-SOURCEPERM'
            require(difference(current[raw].reindex(original.index), original[raw]) <= 1e-10, 'original raw candidate source changed')
            expected_old = native._permute_source_scores(original[raw], item)
            expected_new = native._permute_source_scores(current[raw], item)
            old_diff = difference(expected_old, original[control])
            new_diff = difference(expected_new, current[control])
            require(max(old_diff, new_diff) <= 1e-10, 'native source permutation formula differs')
            old_counts = original[raw].groupby([original.index.get_level_values('etf_code'), original.index.get_level_values('formation_date').year]).size()
            new_counts = current[raw].groupby([current.index.get_level_values('etf_code'), current.index.get_level_values('formation_date').year]).size()
            changed_groups = [list(k) for k in old_counts.index if old_counts.loc[k] != new_counts.loc[k]]
            require({year for _, year in changed_groups} == {2025}, 'unexpected original year-grid change')
            delta = (current[control].reindex(original.index) - original[control]).abs()
            changed_dates = original.index.get_level_values('formation_date')[delta.fillna(0.).gt(1e-10)]
            require(set(changed_dates.year) <= {2025}, 'control raw change outside the expanded original year')
            records.append(dict(definition_id=item, original_formula_max_difference=old_diff,
                extended_formula_max_difference=new_diff, changed_original_years=[2025],
                first_changed_original_date=str(changed_dates.min()), changed_original_cells=len(changed_dates),
                original_year_sessions=int(old_counts.xs(2025, level=1).iloc[0]),
                extended_year_sessions=int(new_counts.xs(2025, level=1).iloc[0])))
        input_extension = read_json(OUT / 'input-preparation/extended-inputs-v2/extension.json')
        old_inputs = pd.read_pickle(verify_ref(input_extension['old_input_ref'], ROOT))
        old_scores = pd.read_csv(prepared / 'original-candidate-scores.csv', parse_dates=['formation_date'])
        old_parent = target_frame(ref(prepared / 'consumed-parent-targets.parquet'))
        old_parent = old_parent.loc[old_parent.index <= old_inputs['calendar'][-1]]
        weights, allocation = native.build_candidate_weights(old_scores, old_parent, old_inputs)
        allocation.to_parquet(out / 'original-allocation.parquet', index=False)
        targets = []
        for item, frame in weights.items():
            path = out / (item + '.parquet')
            frame.rename_axis('formation_date').reset_index().to_parquet(path, index=False)
            targets.append(dict(definition_id=item, targets_ref=ref(path)))
        write_json(out / 'boundary.json', dict(status='original_and_extended_control_formula_identities_verified_not_account_admission',
            extension_ref=extension_ref, original_raw_source_ref=original_ref, records=records, original_targets=targets,
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__)], seconds=time.perf_counter() - started,
            source_queries=0, provider_calls=0, candidate_returns_computed=0,
            execution_policy='Use original reconstructed controls for the15 original cohorts. Use the unchanged native algorithm on the explicitly expanded source grid for the2 recent cohorts. Keep both identities; do not splice new placebo values into the old evidence.',
            interpretation='Circular within-year permutation depends on that year group length. Appending December2025 changes its historical placebo assignment and subsequent rolling standardization. The15 candidate and60 other control targets retain their original prefix. The placebo is a retrospective diagnostic with deliberate source-time randomization, not a deployable or new out-of-sample strategy.'))
        print('I33 original and extended source permutation verified; original90 target paths saved', flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))
