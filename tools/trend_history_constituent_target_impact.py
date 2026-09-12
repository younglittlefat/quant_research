"""Measure actual target impact of the preserved I34 raw-source discrepancy."""
from pathlib import Path
import argparse
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'


def main(out):
    require(not out.exists(), 'I34 target impact output already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    from scripts.research.trend_following import trend_iter34_pledge_cascade_features as native
    source_ref = ref(PREP / 'constituent-raw-prefix-v1/I34/prefix.json')
    result = read_json(verify_ref(source_ref, ROOT))
    extension_ref = ref(OUT / 'input-preparation/extended-inputs-v2/extension.json')
    inputs = pd.read_pickle(verify_ref(read_json(verify_ref(extension_ref, ROOT))['old_input_ref'], ROOT))
    parent_ref = ref(PREP / 'constituent-formula-prefix-v1/I34/original-parent.parquet')
    parent = pd.read_parquet(verify_ref(parent_ref, ROOT)).set_index('formation_date')
    scores = pd.read_parquet(verify_ref(result['rebuilt_score_ref'], ROOT))
    weights, allocation = native.build_candidate_weights(scores, parent, inputs)
    allocation.to_parquet(out / 'allocation.parquet', index=False)
    prefix_ref = ref(PREP / 'constituent-formula-prefix-v1/I34/prefix.json')
    old_target_ref = next(r for r in read_json(verify_ref(prefix_ref, ROOT))['source_refs'] if r['path'].endswith('artifact_paths__target_positions.csv'))
    original_targets = pd.read_csv(verify_ref(old_target_ref, ROOT), parse_dates=['formation_date'])
    differences = []
    for key, frame in weights.items():
        selected = original_targets.loc[original_targets.item_id.eq(key)]
        require(not selected.empty, 'original target table omits policy: ' + key)
        old = selected.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0.).sort_index()
        require(frame.index.equals(old.index) and set(frame.columns) == set(old.columns), 'I34 original target grid differs')
        delta = (frame - old.reindex(columns=frame.columns)).abs()
        require(np.isfinite(delta.to_numpy()).all(), 'I34 target difference is nonfinite')
        maximum = float(delta.to_numpy().max())
        path = out / (key + '.parquet')
        frame.rename_axis('formation_date').reset_index().to_parquet(path, index=False)
        differences.append(dict(definition_id=key, maximum_difference=maximum, different_formation_count=int(delta.max(axis=1).gt(1e-10).sum()),
            different_formations=[str(d.date()) for d in delta.index[delta.max(axis=1).gt(1e-10)]],
            status='passed_original_target_prefix' if maximum <= 1e-10 else 'original_consumed_target_changed', original_ref=old_target_ref, rebuilt_ref=ref(path)))
    old = pd.read_csv(verify_ref(result['original_raw_ref'], ROOT), parse_dates=['formation_date']).set_index(['formation_date', 'etf_code'])
    current = pd.read_parquet(verify_ref(result['rebuilt_feature_ref'], ROOT)).set_index(['formation_date', 'etf_code'])
    changed = (old['I34-B02'] - current['I34-B02']).abs().gt(1e-10)
    pd.DataFrame(dict(original=old.loc[changed, 'I34-B02'], rebuilt=current.loc[changed, 'I34-B02'])).reset_index().to_parquet(out / 'changed-feature-cells.parquet', index=False)
    write_json(out / 'impact.json', dict(status='actual_target_effect_measured_not_recent_admission', records=differences,
        preparation_refs=[source_ref, extension_ref, parent_ref, prefix_ref, old_target_ref], code_refs=[ref(out / Path(__file__).name), ref(native.__file__), ref(native._contract().__file__)],
        changed_feature_cells_ref=ref(out / 'changed-feature-cells.parquet'), candidate_returns_computed=0, mysql_queries=0, provider_calls=0,
        seconds=time.perf_counter() - started, boundary='Do not overwrite original targets or infer a missing original calendar from the desired numerical result. Other definitions are assessed separately; recent source/universe and monthly coverage still require admission.'))
    print(dict(changed=[(r['definition_id'], r['maximum_difference'], r['different_formation_count']) for r in differences if r['maximum_difference'] > 1e-10], policies=len(differences)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    output = Path(parser.parse_args().out)
    begin = time.perf_counter()
    try:
        main(output)
    except BaseException as exc:
        if output.exists():
            write_json(output / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - begin,
                candidate_returns_computed=0, mysql_queries=0, provider_calls=0))
        raise
