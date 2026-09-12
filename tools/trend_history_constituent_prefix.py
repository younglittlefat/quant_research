"""Recover selected original feature scores and verify native target conversion."""
from pathlib import Path
import argparse
import importlib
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
MODULES = {
    'I21': 'trend_iter21_macro_rate_curve_features',
    'I23': 'trend_iter23_capital_supply_clearing_features',
    'I24': 'trend_iter24_constituent_fundamental_denominator_features',
    'I32': 'trend_iter32_option_oi_topology_features',
    'I34': 'trend_iter34_pledge_cascade_features',
    'I35': 'trend_iter35_cyq_migration_features',
    'I36': 'trend_iter36_organizational_capital_features',
}


def main(out, families):
    require(not out.exists(), 'prefix output already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    sys.path.insert(0, str(OUT / 'input-preparation/extended-inputs-v2/native_runtime'))
    started = time.perf_counter()
    results = []
    try:
        extension_ref = ref(OUT / 'input-preparation/extended-inputs-v2/extension.json')
        extension = read_json(verify_ref(extension_ref, ROOT))
        inputs = pd.read_pickle(verify_ref(extension['old_input_ref'], ROOT))
        admission = read_json(verify_ref(read_json(OUT / 'corrected-admission37-latest.json')['admission_ref'], ROOT))
        originals = read_json(verify_ref(admission['policy_manifest_ref'], ROOT))['records']
        store = CentralStore()
        for prefix in families:
            module_name = MODULES[prefix]
            begin = time.perf_counter()
            folder = out / prefix
            folder.mkdir()
            native = importlib.import_module('scripts.research.trend_following.' + module_name)
            contract = native._contract()
            selected = [r for r in originals if r['definition_id'].startswith(prefix + '-')]
            require(selected, 'no selected definitions for original prefix: ' + prefix)
            score_ref = store.legacy_document(contract.RUN_ID, 'artifact_paths/candidate_score_panel')
            fingerprint = store.legacy_document(contract.RUN_ID, 'input_fingerprint.json')
            write_json(folder / 'original-source-retrieval.json', dict(score=score_ref, fingerprint=fingerprint))
            for key in ['price_panel_hash', 'calendar_hash', 'base_score_hash', 'component_state_hashes']:
                require(inputs['input_fingerprint'][key] == fingerprint['body'][key], prefix + ' original input differs: ' + key)
            shutil.copyfile(verify_ref(score_ref, ROOT), folder / 'original-candidate-scores.csv')
            scores = pd.read_csv(folder / 'original-candidate-scores.csv', parse_dates=['formation_date'])
            target_ref = next(r for r in selected[0]['source_refs'] if r['path'].endswith('target_positions.csv'))
            rows = pd.read_csv(verify_ref(target_ref, ROOT), parse_dates=['formation_date'])
            parent_rows = rows.loc[rows.item_id.eq('I09-A01-frozen-reference')]
            require(not parent_rows.empty, 'original consumed parent is absent')
            parent = parent_rows.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0.).sort_index()
            parent = parent.reindex(columns=inputs['symbols'])
            require(np.isfinite(parent.to_numpy()).all(), 'original parent symbol grid is incomplete')
            parent.rename_axis('formation_date').reset_index().to_parquet(folder / 'original-parent.parquet', index=False)
            weights, allocation = native.build_candidate_weights(scores, parent, inputs)
            allocation.to_parquet(folder / 'original-allocation.parquet', index=False)
            differences, target_records = {}, []
            for item, current in weights.items():
                target_path = folder / (item + '.parquet')
                current.rename_axis('formation_date').reset_index().to_parquet(target_path, index=False)
                prior_rows = rows.loc[rows.item_id.eq(item)]
                record = dict(definition_id=item, targets_ref=ref(target_path),
                    status='original_score_regenerated_target_prior_target_not_present')
                target_records.append(record)
                if prior_rows.empty:
                    continue
                previous = prior_rows.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0.).sort_index()
                require(current.index.equals(previous.index), 'original target date grid changed: ' + item)
                delta = current.reindex(columns=previous.columns).to_numpy() - previous.to_numpy()
                require(np.isfinite(delta).all(), 'nonfinite prefix difference')
                differences[item] = float(np.abs(delta).max())
                record.update(status='compared_with_original_archived_target', maximum_difference=differences[item])
            selected_differences = {}
            for item in selected:
                previous = target_frame(item['targets_ref'])
                current = weights[item['definition_id']].reindex(index=previous.index, columns=previous.columns)
                delta = np.abs(current.to_numpy() - previous.to_numpy())
                require(np.isfinite(delta).all(), 'selected target prefix is incomplete')
                selected_differences[item['definition_id']] = float(delta.max())
            body = dict(status='original_score_to_target_prefix_verified_not_source_admission', run_id=contract.RUN_ID,
                candidate_differences=selected_differences, all_candidate_control_differences=differences,
                targets=target_records,
                maximum_difference=max([*differences.values(), *selected_differences.values()]),
                source_refs=[extension_ref, admission['policy_manifest_ref'], target_ref, ref(folder / 'original-source-retrieval.json')],
                code_refs=[ref(native.__file__), ref(contract.__file__), ref(out / Path(__file__).name)],
                candidate_returns_computed=0, source_queries=0, provider_calls=0, seconds=time.perf_counter() - begin)
            write_json(folder / 'prefix.json', body)
            require(body['maximum_difference'] <= 1e-10, 'original constituent target formula did not reproduce: ' + prefix)
            results.append(dict(family=prefix, prefix_ref=ref(folder / 'prefix.json'), selected_definitions=len(selected),
                controls=len(weights) - len(selected), maximum_difference=body['maximum_difference']))
            write_json(out / 'progress.json', dict(results=results, seconds=time.perf_counter() - started))
            print(prefix, body['maximum_difference'], flush=True)
        write_json(out / 'prefix.json', dict(status='original_prefixes_verified_not_recent_admission', results=results,
            seconds=time.perf_counter() - started, source_queries=0, provider_calls=0, candidate_returns_computed=0,
            boundary='Original registered scores, parent targets and input identities only. Recent raw-source coverage and full source-to-score formula reproduction remain required.'))
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), results=results,
            seconds=time.perf_counter() - started, source_queries=0, candidate_returns_computed=0))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--families', nargs='+', choices=list(MODULES), default=list(MODULES))
    args = parser.parse_args()
    main(Path(args.out), args.families)
