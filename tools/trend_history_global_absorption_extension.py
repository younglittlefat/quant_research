"""Rebuild the original daily I33 source mapping and target formula without NAV."""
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


def maximum_difference(current, previous):
    require(previous.index.difference(current.index).empty, 'original target dates missing')
    values = np.abs(current.reindex(index=previous.index, columns=previous.columns).to_numpy() - previous.to_numpy())
    require(np.isfinite(values).all(), 'nonfinite target difference')
    return float(values.max())


def main(out, snapshot=None, original_global_snapshot=None):
    require(not out.exists(), 'preparation output already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    sys.path.insert(0, str(OUT / 'input-preparation/extended-inputs-v2/native_runtime'))
    from common.mysql_manager import MySQLManager
    from scripts.research.trend_following import trend_iter33_global_absorption_features as native
    contract = native._contract()
    started, receipts = time.perf_counter(), []
    def say(stage, **kwargs):
        write_json(out / 'progress.json', dict(stage=stage, seconds=time.perf_counter() - started, **kwargs))
        print(stage, kwargs, flush=True)
    try:
        extension_ref = ref(OUT / 'input-preparation/extended-inputs-v2/extension.json')
        extension = read_json(verify_ref(extension_ref, ROOT))
        inputs = pd.read_pickle(verify_ref(extension['new_input_ref'], ROOT))
        old_inputs = pd.read_pickle(verify_ref(extension['old_input_ref'], ROOT))
        parent_ref = ref(PREP / 'extended-learning-targets-v2/consumed-parent-targets.parquet')
        parent = target_frame(parent_ref)
        store = CentralStore()
        score = store.legacy_document(contract.RUN_ID, 'artifact_paths/candidate_score_panel')
        fingerprint = store.legacy_document(contract.RUN_ID, 'input_fingerprint.json')
        write_json(out / 'original-source-retrieval.json', dict(score=score, fingerprint=fingerprint))
        shutil.copyfile(verify_ref(score, ROOT), out / 'original-candidate-scores.csv')
        old_scores = pd.read_csv(out / 'original-candidate-scores.csv', parse_dates=['formation_date'])
        for key in ['price_panel_hash', 'calendar_hash', 'base_score_hash', 'component_state_hashes']:
            require(old_inputs['input_fingerprint'][key] == fingerprint['body'][key], 'original I33 input differs: ' + key)
        admission = read_json(read_json(OUT / 'corrected-admission37-latest.json')['admission_ref']['path'])
        originals = {r['definition_id']: r for r in read_json(verify_ref(admission['policy_manifest_ref'], ROOT))['records']}
        original_target_ref = next(r for name, item in originals.items() if name.startswith('I33-')
                                   for r in item['source_refs'] if r['path'].endswith('target_positions.csv'))
        original_target_rows = pd.read_csv(verify_ref(original_target_ref, ROOT), parse_dates=['formation_date'])
        original_parent_rows = original_target_rows.loc[original_target_rows.item_id.eq('I09-A01-frozen-reference')]
        old_parent = original_parent_rows.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0.).sort_index()
        old_parent = old_parent.reindex(columns=parent.columns)
        require(maximum_difference(parent, old_parent) == 0., 'original consumed parent values changed')
        # Extending the weekly parent calendar newly creates2025-11-26, inside
        # I33's old daily horizon but absent from its original256 parent rows.
        # Its historical daily continuation must retain the original last row.
        newly_enabled_old_horizon = parent.loc[:old_inputs['calendar'][-1]].index.difference(old_parent.index)
        parent = pd.concat([old_parent, parent.loc[parent.index > old_inputs['calendar'][-1]]]).sort_index()
        parent.rename_axis('formation_date').reset_index().to_parquet(out / 'consumed-parent-targets.parquet', index=False)
        write_json(out / 'parent-continuation-boundary.json', dict(original_target_ref=original_target_ref,
            original_parent_rows=len(old_parent), original_horizon_end=str(old_inputs['calendar'][-1]),
            newly_enabled_dates_retained_only_in_other_preparation=list(newly_enabled_old_horizon),
            rule='Freeze the original parent path through the original daily horizon; append only later formation dates. No new historical parent decisions.'))
        old_weights, old_allocation = native.build_candidate_weights(old_scores, old_parent, old_inputs)
        old_allocation.to_parquet(out / 'original-allocation.parquet', index=False)
        selected = {name for name in originals if name.startswith('I33-')}
        prefix = {name: maximum_difference(old_weights[name], target_frame(originals[name]['targets_ref'])) for name in selected}
        write_json(out / 'prefix-check.json', prefix)
        require(prefix and max(prefix.values()) <= 1e-10, 'original selected score-to-target formula did not reproduce')
        say('original_prefix_verified', selected_definitions=len(prefix), maximum=max(prefix.values()))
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
                    receipts.append(dict(sql=sql, params=list(params), rows=len(frame), result_ref=ref(path), seconds=time.perf_counter() - begin))
                    write_json(out / 'query-receipts.json', receipts)
                    say('source_snapshot', query=len(receipts), rows=len(frame))
                    return frame
                native._mysql_frame = query
                sources, local, identity, load_audit = native.load_sources(tuple(inputs['symbols']))
                connection.rollback()
        else:
            expected = read_json(snapshot / 'query-receipts.json')
            def query(unused, sql, params=()):
                record = expected[len(receipts)]
                require(sql == record['sql'] and list(params) == record['params'], 'frozen source query differs')
                receipts.append(record)
                return pd.read_parquet(verify_ref(record['result_ref'], ROOT))
            native._mysql_frame = query
            sources, local, identity, load_audit = native.load_sources(tuple(inputs['symbols']))
            require(len(receipts) == len(expected), 'frozen source query count differs')
            write_json(out / 'query-receipts.json', receipts)
        write_json(out / 'source-load-audit.json', load_audit)
        global_prefix_refs = []
        if original_global_snapshot is not None:
            original_global_ref = ref(original_global_snapshot)
            prior = pd.read_csv(original_global_snapshot, parse_dates=['trade_date'], float_precision='round_trip')
            registered = store.legacy_document(contract.RUN_ID, 'artifact_paths/global_source_snapshot')
            require(original_global_ref['sha256'] == registered['sha256'], 'original global source hash differs from NAS')
            old_keys = pd.MultiIndex.from_frame(prior[['ts_code', 'trade_date']])
            current_keys = pd.MultiIndex.from_frame(sources.loc[sources.trade_date <= old_inputs['calendar'][-1], ['ts_code', 'trade_date']])
            require(old_keys.is_unique and current_keys.is_unique and old_keys.difference(current_keys).empty, 'original global dates are not recoverable')
            differences = current_keys.difference(old_keys)
            sources = pd.concat([prior[list(sources.columns)], sources.loc[sources.trade_date > old_inputs['calendar'][-1]]], ignore_index=True)
            sources = sources.sort_values(['ts_code', 'trade_date'], kind='stable').reset_index(drop=True)
            sources.to_parquet(out / 'consumed-global-source.parquet', index=False)
            write_json(out / 'global-source-prefix-boundary.json', dict(original_source_ref=original_global_ref,
                registered_original=registered, extra_current_historical_rows=[list(v) for v in differences],
                rule='Original raw source values and observation dates through the original horizon remain exact; append later observations only. Current extra historical rows remain in the raw query snapshot but do not rewrite the original estimator history.'))
            global_prefix_refs = [original_global_ref, ref(out / 'consumed-global-source.parquet'), ref(out / 'global-source-prefix-boundary.json')]
        shocks = native.build_source_shocks(sources)
        china_dates = pd.DatetimeIndex(local.trade_date.dropna().unique()).sort_values()
        mapping = native.build_event_mapping(shocks, china_dates)
        shock_panel, residual = native.build_shock_panel(mapping)
        signal_dates = pd.DatetimeIndex(inputs['calendar'][:-1])
        beta, absorption, local_returns = native.build_beta_and_absorption_panels(shock_panel, local, signal_dates, tuple(inputs['symbols']))
        semantic = native.build_semantic_source_map(identity, tuple(inputs['symbols']))
        raw, bare = native.build_candidate_raw_scores(absorption, semantic)
        scores, raw_panel = native.build_candidate_score_panel(raw, bare)
        for name, frame in [('global-source-shocks', shocks), ('event-mapping', mapping), ('residual-shocks', residual),
            ('beta', beta), ('absorption', absorption), ('local-returns', local_returns), ('semantic-map', semantic),
            ('raw-scores', raw_panel), ('candidate-scores', scores)]:
            frame.to_parquet(out / (name + '.parquet'), index=False)
        say('features_computed', score_rows=len(scores))
        weights, allocation = native.build_candidate_weights(scores, parent, inputs)
        allocation.to_parquet(out / 'allocation.parquet', index=False)
        differences = {name: maximum_difference(frame, old_weights[name]) for name, frame in weights.items()}
        write_json(out / 'current-source-prefix-differences.json', differences)
        source_audit = native._source_coverage_audit(load_audit, mapping, semantic, signal_dates)
        write_json(out / 'source-coverage-audit.json', source_audit)
        records, controls = [], []
        for name, frame in weights.items():
            require(np.isfinite(frame.to_numpy()).all() and frame.ge(-1e-12).all().all() and frame.sum(axis=1).le(1. + 1e-9).all(), 'invalid target weights')
            path = out / (name + '.parquet')
            frame.rename_axis('formation_date').reset_index().to_parquet(path, index=False)
            record = dict(definition_id=name, targets_ref=ref(path), historical_max_difference=differences[name],
                status='prepared_not_admitted' if differences[name] <= 1e-10 else 'current_source_does_not_reproduce_original_prefix')
            if name in selected:
                record['original_targets_ref'] = originals[name]['targets_ref']
                records.append(record)
            else:
                controls.append(record)
        body = dict(status='original_daily_formula_preparation_not_admitted', records=records, controls=controls,
            source_refs=[extension_ref, parent_ref, original_target_ref, ref(out / 'parent-continuation-boundary.json'),
                ref(out / 'consumed-parent-targets.parquet'), *global_prefix_refs, admission['policy_manifest_ref'], ref(out / 'original-source-retrieval.json'), ref(out / 'query-receipts.json')],
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__), ref(contract.__file__)],
            mysql_queries=0 if snapshot else len(receipts), provider_calls=0, candidate_returns_computed=0,
            seconds=time.perf_counter() - started,
            boundary='Original foreign-close/China-session mapping, prior rolling estimates, semantic asset selection and5 controls per original candidate preserved. Current revisions and historical prefix discrepancies require explicit qualification. No NAV, promotion or new OOS.')
        write_json(out / 'extension.json', body)
        say('finished', selected_definitions=len(records), prefix_passes=sum(r['status'] == 'prepared_not_admitted' for r in records))
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), queries=len(receipts), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--snapshot')
    parser.add_argument('--original-global-snapshot')
    args = parser.parse_args()
    main(Path(args.out), Path(args.snapshot) if args.snapshot else None,
         Path(args.original_global_snapshot) if args.original_global_snapshot else None)
