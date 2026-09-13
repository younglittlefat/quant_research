"""Reconcile original I31 score/target evidence, then extend the same formula."""
from pathlib import Path
import argparse
import json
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


def difference(current, prior):
    require(prior.index.difference(current.index).empty, 'original formations missing')
    values = np.abs(current.reindex(index=prior.index, columns=prior.columns).to_numpy() - prior.to_numpy())
    require(np.isfinite(values).all(), 'nonfinite original target difference')
    return float(values.max())


def main(out, snapshot=None):
    require(not out.exists(), 'preparation output already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    sys.path.insert(0, str(OUT / 'input-preparation/extended-inputs-v2/native_runtime'))
    from common.mysql_manager import MySQLManager
    from scripts.research.trend_following import trend_iter31_absolute_utility_features as native
    contract = native._contract()
    started, receipts = time.perf_counter(), []
    try:
        extension_ref = ref(OUT / 'input-preparation/extended-inputs-v2/extension.json')
        extension = read_json(verify_ref(extension_ref, ROOT))
        inputs = pd.read_pickle(verify_ref(extension['new_input_ref'], ROOT))
        original_inputs = pd.read_pickle(verify_ref(extension['old_input_ref'], ROOT))
        retrieval = read_json(PREP / 'broad-utility-source-retrieval-v1/registered-documents.json')
        original_score = next(r for r in retrieval['rows'] if r['logical_name'] == 'artifact_paths/candidate_score_panel')
        score_path = CentralStore().resolve(original_score['sha256'])
        require(ref(score_path)['sha256'] == original_score['sha256'], 'NAS score identity changed')
        shutil.copyfile(score_path, out / 'original-candidate-scores.csv')
        old_scores = pd.read_csv(score_path, parse_dates=['formation_date'])
        original_fingerprint = read_json(PREP / 'broad-utility-source-retrieval-v1/input_fingerprint.json.envelope.json')['body']
        for key in ['price_panel_hash', 'calendar_hash', 'base_score_hash', 'component_state_hashes']:
            require(original_inputs['input_fingerprint'][key] == original_fingerprint[key], 'original I31 input differs: ' + key)
        admission = read_json(read_json(OUT / 'corrected-admission37-latest.json')['admission_ref']['path'])
        originals = {r['definition_id']: r for r in read_json(verify_ref(admission['policy_manifest_ref'], ROOT))['records']}
        parent = target_frame(ref(PREP / 'extended-learning-targets-v2/consumed-parent-targets.parquet'))
        old_dates = pd.DatetimeIndex(sorted(old_scores.formation_date.unique()))
        prefix_weights, prefix_audit = native.build_candidate_weights(old_scores, parent.loc[old_dates], original_inputs)
        prefix_audit.to_parquet(out / 'original-allocation-reconstruction.parquet', index=False)
        prefix = {name: difference(frame, target_frame(originals[name]['targets_ref']))
                  for name, frame in prefix_weights.items() if name in originals and name.startswith('I31-')}
        write_json(out / 'prefix-check.json', dict(definitions=prefix, source_score_ref=ref(out / 'original-candidate-scores.csv'),
            nas_registered_score=original_score, input_ref=extension['old_input_ref'], candidate_returns_computed=0))
        selected_ids = {name for name in originals if name.startswith('I31-')}
        require(set(prefix) == selected_ids and max(prefix.values()) <= 1e-10, 'original selected score-to-target formula did not reproduce')
        print(json.dumps(dict(stage='original_prefix_verified', definitions=len(prefix), max_difference=max(prefix.values()))), flush=True)
        native.SOURCE_END = '2026-09-08'
        manager = MySQLManager(initialize_schema=False)
        native.MySQLManager = lambda: manager
        if snapshot is None:
            with manager.get_connection() as connection, connection.cursor() as cursor:
                cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
                def query(unused, sql, params=()):
                    require(sql.lstrip().upper().startswith('SELECT'), 'source loader attempted mutation')
                    begin = time.perf_counter()
                    cursor.execute(sql, params)
                    frame = pd.DataFrame(list(cursor.fetchall()), columns=[c[0] for c in cursor.description])
                    path = out / f'query-{len(receipts) + 1:03d}.parquet'
                    frame.to_parquet(path, index=False)
                    receipts.append(dict(sql=sql, params=list(params), result_ref=ref(path), rows=len(frame), seconds=time.perf_counter() - begin))
                    write_json(out / 'query-receipts.json', receipts)
                    print(json.dumps(dict(stage='source_snapshot', query=len(receipts), rows=len(frame))), flush=True)
                    return frame
                native._mysql_frame = query
                daily, metadata, source_audit = native._load_source_frames()
                connection.rollback()
        else:
            expected = read_json(snapshot / 'query-receipts.json')
            def query(unused, sql, params=()):
                record = expected[len(receipts)]
                require(record['sql'] == sql and record['params'] == list(params), 'frozen source query differs')
                frame = pd.read_parquet(verify_ref(record['result_ref'], ROOT))
                receipts.append(record)
                return frame
            native._mysql_frame = query
            daily, metadata, source_audit = native._load_source_frames()
            require(len(receipts) == len(expected), 'frozen source query count differs')
            write_json(out / 'query-receipts.json', receipts)
        metadata.to_parquet(out / 'consumed-metadata.parquet', index=False)
        write_json(out / 'source-audit-before-features.json', source_audit)
        native._load_source_frames = lambda: (daily, metadata, source_audit)
        scores, features, visibility, extra = native.build_candidate_score_panel(inputs, parent.index)
        for name, frame in [('candidate-scores', scores), ('features', features), ('label-visibility', visibility), ('fit-audit', extra['fit_audit'])]:
            frame.to_parquet(out / (name + '.parquet'), index=False)
        write_json(out / 'source-audit.json', extra['source_audit'])
        print(json.dumps(dict(stage='source_formula_computed', score_rows=len(scores))), flush=True)
        new_weights, allocation = native.build_candidate_weights(scores, parent, inputs)
        allocation.to_parquet(out / 'allocation.parquet', index=False)
        # First record how current source data reproduces the entire old rectangle.
        current_prefix = {name: difference(frame, prefix_weights[name]) for name, frame in new_weights.items()}
        write_json(out / 'current-source-prefix-differences.json', current_prefix)
        records, controls = [], []
        for name, frame in new_weights.items():
            require(np.isfinite(frame.to_numpy()).all() and frame.ge(-1e-12).all().all() and frame.sum(axis=1).le(1. + 1e-9).all(), 'invalid target weights')
            path = out / (name + '.parquet')
            frame.rename_axis('formation_date').reset_index().to_parquet(path, index=False)
            record = dict(definition_id=name, targets_ref=ref(path), historical_max_difference=current_prefix[name],
                status='prepared_not_admitted' if current_prefix[name] <= 1e-10 else 'current_source_does_not_reproduce_original_prefix')
            if name in originals and name.startswith('I31-'):
                record['original_targets_ref'] = originals[name]['targets_ref']
                records.append(record)
            else:
                controls.append(record)
        body = dict(status='formula_preparation_not_admitted', records=records, controls=controls,
            source_refs=[extension_ref, admission['policy_manifest_ref'], ref(out / 'prefix-check.json'),
                ref(out / 'query-receipts.json'), ref(PREP / 'broad-utility-source-retrieval-v1/registered-documents.json')],
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__), ref(contract.__file__)],
            mysql_queries=0 if snapshot else len(receipts), provider_calls=0, candidate_returns_computed=0,
            seconds=time.perf_counter() - started,
            boundary='Original broad-cohort features, matured labels, liquidity filters and30 permutation controls retained. Current-source/metadata revisions and any prefix discrepancies are explicit. Source qualification and corrected execution admission remain separate; no candidate NAV.')
        write_json(out / 'extension.json', body)
        print(json.dumps(dict(stage='finished', definitions=len(records), prefix_passes=sum(r['status'] == 'prepared_not_admitted' for r in records), seconds=body['seconds'])), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), queries=len(receipts), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--snapshot')
    args = parser.parse_args()
    main(Path(args.out), Path(args.snapshot) if args.snapshot else None)
