"""Extend original I22 scores/weights from reconciled event feature stages."""
from pathlib import Path
import argparse
import shutil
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


def main(preparations, out):
    require(not out.exists(), 'index extension already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    try:
        from scripts.research.trend_following import trend_iter22_index_reconstitution_features as native
        contract = native._contract()
        source_prefix_ref = ref(PREP / 'index-reconstitution-source-prefix-v2/preparation.json')
        source_prefix = read_json(verify_ref(source_prefix_ref, ROOT))
        require(source_prefix['original_weight_source_prefix_matches'], 'original index source prefix not verified')
        sources_ref = ref(PREP / 'index-reconstitution-original-sources-v1/sources.json')
        sources = read_json(verify_ref(sources_ref, ROOT))
        event_ref = sources['records']['index_event_score_panel']['copied_ref']
        old_events = pd.read_csv(verify_ref(event_ref, ROOT))
        old_events.event_date = pd.to_datetime(old_events.event_date)
        tails, tail_refs = [], []
        for path in preparations:
            item_ref = ref(path)
            item = read_json(verify_ref(item_ref, ROOT))
            require(item['status'] == 'original_index_event_features_prepared_not_recent_admission', 'event preparation incomplete')
            for reference in item['code_refs']:
                verify_ref(reference, ROOT)
            tail = pd.read_parquet(verify_ref(item['event_scores_ref'], ROOT))
            require(tail.event_date.gt(old_events.event_date.max()).all(), 'tail would replace original event scores')
            tails.append(tail)
            tail_refs.extend([item_ref, item['event_scores_ref']])
        events = pd.concat([old_events, *tails], ignore_index=True)
        require(not events.event_id.duplicated().any(), 'duplicate original/recent index event')
        events.to_parquet(out / 'consumed-event-scores.parquet', index=False)
        input_ref = ref(OUT / 'input-preparation/extended-inputs-v2/extension.json')
        extension = read_json(verify_ref(input_ref, ROOT))
        inputs = pd.read_pickle(verify_ref(extension['new_input_ref'], ROOT))
        prefix_folder = PREP / 'mapped-feature-formula-prefix-v5/I22'
        prefix_ref = ref(prefix_folder / 'prefix.json')
        prefix = read_json(verify_ref(prefix_ref, ROOT))
        mapping_ref = ref(prefix_folder / 'original-mapping.csv')
        mapping = pd.read_csv(verify_ref(mapping_ref, ROOT))
        parent_ref = ref(PREP / 'extended-learning-targets-v2/consumed-parent-targets.parquet')
        parent = target_frame(parent_ref)
        old_parent_ref = ref(prefix_folder / 'original-parent.parquet')
        old_parent = target_frame(old_parent_ref)
        require(old_parent.index.difference(parent.index).empty, 'index parent history missing')
        parent.loc[old_parent.index, old_parent.columns] = old_parent
        parent.rename_axis('formation_date').reset_index().to_parquet(out / 'consumed-parent.parquet', index=False)
        scores = native.build_candidate_score_panel(mapping, events, parent.index, inputs['calendar'])
        scores.to_parquet(out / 'raw-candidate-scores.parquet', index=False)
        original_scores_ref = ref(prefix_folder / 'original-candidate-scores.csv')
        original = pd.read_csv(verify_ref(original_scores_ref, ROOT), parse_dates=['formation_date']).set_index(['formation_date', 'etf_code'])
        indexed = scores.set_index(['formation_date', 'etf_code'])
        differences = {}
        for column in [c for c in original if 'I22-' in c and not c.startswith('DATECTRL-')]:
            before = original[column].to_numpy(dtype=float)
            after = indexed[column].reindex(original.index).to_numpy(dtype=float)
            require(np.array_equal(np.isnan(before), np.isnan(after)) and np.allclose(before, after, atol=1e-10, rtol=0., equal_nan=True),
                    'original I22 candidate/control score differs: ' + column)
            differences[column] = float(np.nanmax(np.abs(before - after), initial=0.))
            indexed.loc[original.index, column] = original[column]
        scores = indexed.reset_index()
        scores.to_parquet(out / 'consumed-candidate-scores.parquet', index=False)
        weights, allocation = native.build_candidate_weights(scores, parent, inputs, mapping)
        allocation.to_parquet(out / 'allocation.parquet', index=False)
        old_targets = {r['definition_id']: r for r in prefix['targets']}
        records, controls = [], []
        for item, frame in weights.items():
            previous = target_frame(old_targets[item]['targets_ref'])
            difference = np.abs(frame.reindex(index=previous.index, columns=previous.columns).to_numpy() - previous.to_numpy())
            require(np.isfinite(difference).all(), 'index target grid incomplete')
            maximum = float(difference.max())
            target_path = out / (item + '.parquet')
            frame.rename_axis('formation_date').reset_index().to_parquet(target_path, index=False)
            record = dict(definition_id=item, targets_ref=ref(target_path), original_targets_ref=old_targets[item]['targets_ref'],
                historical_max_difference=maximum, status='prepared_not_admitted' if maximum <= 1e-10 else 'historical_control_difference_requires_review')
            (records if item in prefix['candidate_differences'] else controls).append(record)
        require(len(records) == 15 and len(controls) == 75, 'original index policy count differs')
        write_json(out / 'extension.json', dict(status='index_formula_preparation_not_recent_source_or_account_admission', records=records, controls=controls,
            source_refs=[source_prefix_ref, sources_ref, input_ref, mapping_ref, parent_ref, old_parent_ref, original_scores_ref, event_ref, *tail_refs],
            prefix_ref=prefix_ref, original_score_differences=differences, last_event_date=str(events.event_date.max()),
            complete_monthly_source_scope=False, code_refs=[ref(out / Path(__file__).name), ref(native.__file__), ref(contract.__file__)],
            candidate_returns_computed=0, provider_calls=0, mysql_queries=0, seconds=time.perf_counter() - started,
            boundary='Original event-feature functions and target rules retained. Verified original score doubles are retained at original formations; annual DATECTRL uses its separately expanded calendar. Old daily-calendar boundaries remain, and15 historical cohorts continue their frozen original accounts. Supplied event preparations alone do not prove complete August/September source coverage; recent account admission remains pending.'))
        print(dict(candidates=len(records), original_candidate_prefix_passes=sum(r['historical_max_difference'] <= 1e-10 for r in records),
            changed_original_controls=sum(r['historical_max_difference'] > 1e-10 for r in controls), seconds=time.perf_counter() - started), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--event-preparations', nargs='+', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    main([Path(path) for path in args.event_preparations], Path(args.out))
