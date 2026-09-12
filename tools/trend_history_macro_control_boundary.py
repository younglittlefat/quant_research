"""Verify original and extended I21 annual-date placebo identities."""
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


def difference(left, right):
    require(left.index.equals(right.index), 'date-control comparison index differs')
    a, b = left.to_numpy(dtype=float), right.to_numpy(dtype=float)
    require(np.array_equal(np.isnan(a), np.isnan(b)), 'date-control missing-value mask differs')
    return float(np.nanmax(np.abs(a - b), initial=0.))


def main(prepared, out):
    require(not out.exists(), 'macro control boundary output already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    try:
        sys.path.insert(0, str(OUT / 'input-preparation/extended-inputs-v2/native_runtime'))
        from scripts.research.trend_following import trend_iter21_macro_rate_curve_features as native
        extension_ref = ref(prepared / 'extension.json')
        extension = read_json(verify_ref(extension_ref, ROOT))
        require(all(r['historical_max_difference'] <= 1e-10 for r in extension['records']), 'macro candidate prefix differs')
        inputs_ref = ref(OUT / 'input-preparation/extended-inputs-v2/extension.json')
        input_extension = read_json(verify_ref(inputs_ref, ROOT))
        old_inputs = pd.read_pickle(verify_ref(input_extension['old_input_ref'], ROOT))
        new_inputs = pd.read_pickle(verify_ref(input_extension['new_input_ref'], ROOT))
        snapshot = read_json(verify_ref(extension['snapshot_ref'], ROOT))
        old_factor_ref = snapshot['original_factor_ref']
        original = pd.read_csv(verify_ref(old_factor_ref, ROOT), parse_dates=['trade_date'])
        factor_ref = ref(prepared / 'consumed-macro-factors.parquet')
        require(factor_ref in extension['source_refs'], 'consumed macro factor identity not frozen')
        current = pd.read_parquet(verify_ref(factor_ref, ROOT))
        old_index = original.set_index('trade_date').sort_index()
        new_index = current.set_index('trade_date').sort_index()
        factors = []
        for name in sorted(set(native.ITEM_FACTOR.values())):
            column = 'e_' + name
            require(difference(new_index[column].reindex(old_index.index), old_index[column]) == 0., 'original consumed factor bytes differ')
            before = native._within_year_shift(old_index[column])
            after = native._within_year_shift(new_index[column])
            # Independent direct array assignment verifies the fixed original shift.
            for series, expected in [(old_index[column], before), (new_index[column], after)]:
                for _, group in series.groupby(series.index.year):
                    require(np.array_equal(expected.loc[group.index].to_numpy(), np.roll(group.to_numpy(), native.DATE_SHIFT), equal_nan=True), 'native annual shift differs from the frozen formula')
            a, b = before, after.reindex(before.index)
            changed = (a.isna() != b.isna()) | (a - b).abs().gt(1e-10)
            changed_dates = a.index[changed]
            require(set(changed_dates.year) <= {2025}, 'date-control source difference outside expanded original year')
            factors.append(dict(factor=name, changed_original_cells=int(changed.sum()),
                changed_original_years=sorted(set(int(y) for y in changed_dates.year)),
                original_2025_rows=int((a.index.year == 2025).sum()), extended_2025_rows=int((after.index.year == 2025).sum())))
        old_folder = PREP / 'macro-event-option-formula-prefix-v1/I21'
        old_score_ref = ref(old_folder / 'original-candidate-scores.csv')
        original_scores = pd.read_csv(verify_ref(old_score_ref, ROOT), parse_dates=['formation_date']).set_index(['formation_date', 'etf_code']).sort_index()
        current_score_ref = ref(prepared / 'candidate-scores.parquet')
        current_scores = pd.read_parquet(verify_ref(current_score_ref, ROOT)).set_index(['formation_date', 'etf_code']).sort_index()
        old_parent = target_frame(ref(old_folder / 'original-parent.parquet'))
        new_parent = target_frame(ref(prepared / 'consumed-parent.parquet'))
        before = native.build_candidate_score_panel(old_inputs, old_parent.index, original).set_index(['formation_date', 'etf_code']).sort_index()
        after = native.build_candidate_score_panel(new_inputs, new_parent.index, current).set_index(['formation_date', 'etf_code']).sort_index()
        records = []
        for item in native._contract().ALL_CANDIDATES:
            column = 'DATECTRL-' + item
            old_difference = difference(before[column], original_scores[column])
            new_difference = difference(after[column], current_scores[column])
            require(max(old_difference, new_difference) <= 1e-10, 'original or extended date-control score did not reproduce')
            control = next(r for r in extension['controls'] if r['definition_id'] == column)
            records.append(dict(definition_id=item, original_score_max_difference=old_difference,
                extended_score_max_difference=new_difference, original_targets_ref=control['original_targets_ref'],
                extended_targets_ref=control['targets_ref'], target_prefix_difference=control['historical_max_difference']))
        write_json(out / 'boundary.json', dict(status='original_and_extended_annual_control_identities_verified_not_account_admission',
            extension_ref=extension_ref, source_refs=[inputs_ref, old_factor_ref, factor_ref, old_score_ref, current_score_ref],
            factor_checks=factors, records=records, date_shift=int(native.DATE_SHIFT),
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__), ref(native._contract().__file__)],
            source_queries=0, provider_calls=0, candidate_returns_computed=0, seconds=time.perf_counter() - started,
            execution_policy='Use original reconstructed DATECTRL targets for the15 original cohorts and the unchanged native function on the explicitly expanded source grid for the2 recent cohorts. Retain both source, score and target identities.',
            interpretation='The fixed within-year circular date shift changes historical2025 factor assignments when December is appended. The original rolling beta and shock formulas propagate those assignments. These retrospective date-placebos do not acquire deployable timing or new out-of-sample status. Recent source and account admission remain required.'))
        print(dict(date_controls=len(records), original_and_extended_formula_verified=True), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--extension', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    main(Path(args.extension), Path(args.out))
