"""Extend recoverable original price formulas, without executing an account."""
from pathlib import Path
import argparse
import json
import time

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref, read_reference


def frozen_bocpd(inputs, old_diagnostics, engine):
    formations = engine.formation_dates(inputs['calendar'])
    scores = pd.DataFrame(0., index=formations, columns=inputs['symbols'])
    entropy = pd.DataFrame(np.nan, index=formations, columns=inputs['symbols'])
    for symbol in inputs['symbols']:
        result = engine.bocpd_series(inputs['log_returns'][symbol])
        scores[symbol] = result.score.reindex(formations).fillna(0.)
        entropy[symbol] = result.entropy.reindex(formations)
    thresholds = {}
    for key in ['mean_entropy_q33', 'mean_entropy_q67']:
        assert old_diagnostics[key].nunique() == 1
        thresholds[key] = float(old_diagnostics[key].iloc[0])
    mean_entropy = entropy.mean(axis=1, skipna=True)
    budget = pd.Series(0., index=formations)
    budget.loc[mean_entropy.le(thresholds['mean_entropy_q67'])] = .5
    budget.loc[mean_entropy.le(thresholds['mean_entropy_q33'])] = 1.
    available = inputs['open_prices'].shift(-1).notna().reindex(formations)
    targets = {
        'I03-B01': engine.normalize_scores(scores, available_next_open=available),
        'I03-B03': engine.normalize_scores(scores, budgets=budget, available_next_open=available),
    }
    diagnostics = pd.DataFrame(dict(formation_date=formations,
        mean_symbol_entropy=mean_entropy.to_numpy(), entropy_budget=budget.to_numpy(),
        **thresholds))
    return targets, diagnostics


def frame_from_ref(reference):
    assert file_ref(reference['path']) == reference
    result = pd.read_parquet(reference['path']).set_index('formation_date')
    result.index = pd.to_datetime(result.index)
    return result


def main():
    from scripts.research.trend_following import trend_iter03_cleanroom_base_candidate_replay as i03
    from scripts.research.trend_following import trend_iter04_negative_window_breadth_replacement as i04
    parser = argparse.ArgumentParser()
    parser.add_argument('--extension', required=True)
    parser.add_argument('--recovery', required=True)
    parser.add_argument('--policy-manifest', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args(); started = time.perf_counter()
    root = Path(args.out); assert not root.exists(); root.mkdir(parents=True)
    extension = json.loads(Path(args.extension).read_text(encoding='utf-8'))
    recovery = json.loads(Path(args.recovery).read_text(encoding='utf-8'))
    assert file_ref(extension['new_input_ref']['path']) == extension['new_input_ref']
    inputs = pd.read_pickle(extension['new_input_ref']['path'])
    old_refs = {r['definition_id']: r['targets_ref'] for r in recovery['records']}
    manifest = json.loads(Path(args.policy_manifest).read_text(encoding='utf-8'))
    old_refs.update({r['definition_id']: r['targets_ref'] for r in manifest['records']})
    diagnostic_source = Path(args.recovery).parent / 'bocpd_diagnostics.parquet'
    print('Recomputing BOCPD with frozen original calibration', flush=True)
    targets, diagnostics = frozen_bocpd(inputs, pd.read_parquet(diagnostic_source), i03)
    diagnostics.to_parquet(root / 'bocpd_diagnostics.parquet', index=False)
    print('Recomputing original graph formulas', flush=True)
    graphs, graph_diagnostics = i03.build_graph_weights(inputs)
    targets.update({k: graphs[k] for k in ['I03-C02', 'I03-C03']})
    graph_diagnostics.to_parquet(root / 'graph_diagnostics.parquet', index=False)
    print('Recomputing original price/volume formulas', flush=True)
    price_targets, price_diagnostics = i04.build_price_volume_weights(inputs)
    targets.update({k: v for k, v in price_targets.items() if k in old_refs})
    price_diagnostics.to_parquet(root / 'price_volume_diagnostics.parquet', index=False)
    formations = i03.formation_dates(inputs['calendar'])
    available = inputs['open_prices'].shift(-1).notna().reindex(formations)
    base = i03.normalize_scores(inputs['base_score'].reindex(formations), available_next_open=available)
    targets['CleanRoomBaseV1-comparable-score-replay'] = base
    targets['I03-C03-frozen-reference'] = graphs['I03-C03']
    for name, parent in [('I04-E02', 'I04-C01'), ('I04-E03', 'I04-D01')]:
        score = .5*i04.positive_rank01(graphs['I03-C03']) + .5*i04.positive_rank01(targets[parent])
        targets[name] = i04.normalize_with_base_budget(score, base_weights=base, available_next=available)
    records = []
    for name, frame in targets.items():
        assert np.isfinite(frame.to_numpy()).all() and frame.ge(0).all().all()
        assert frame.sum(axis=1).le(1+1e-9).all()
        prior = frame_from_ref(old_refs[name])
        assert prior.index.difference(frame.index).empty
        aligned = frame.reindex(index=prior.index, columns=prior.columns)
        differences = np.abs(aligned.to_numpy()-prior.to_numpy())
        maximum = float(differences.max())
        path = root / (name + '.parquet')
        frame.rename_axis('formation_date').reset_index().to_parquet(path, index=False)
        records.append(dict(definition_id=name, targets_ref=file_ref(path), original_targets_ref=old_refs[name],
            historical_max_difference=maximum, historical_cells_above_1e_10=int((differences>1e-10).sum()),
            original_formations=len(prior), extended_formations=len(frame),
            added_formations=frame.index.difference(prior.index).strftime('%Y-%m-%d').tolist(),
            status='prepared_not_admitted' if maximum<=1e-10 else 'needs_original_formula_or_input_recovery'))
        print(f'{name}: historical maximum target difference {maximum:.3g}', flush=True)
    report = dict(schema='original_price_target_extension.v1', records=records,
        source_refs=[file_ref(args.extension), file_ref(args.recovery), file_ref(args.policy_manifest),
            extension['new_input_ref'], file_ref(diagnostic_source)],
        code_refs=[file_ref(__file__), file_ref(i03.__file__), file_ref(i04.__file__)],
        candidate_returns_computed=0, market_data_calls=0, source_admitted=False,
        source_end=extension['new_end'], seconds=time.perf_counter()-started,
        boundary='Only recent cohorts may use these extended intentions after separate admission. Original historical account cohorts keep their frozen grids. The old next-open availability mask, old calibration exposure and unverified first-vintage remain unqualified. Original entropy thresholds are fixed, not recalibrated on the extension.')
    (root/'extension.json').write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(dict(records=len(records), parity_passed=sum(r['status']=='prepared_not_admitted' for r in records),
        seconds=report['seconds'], candidate_returns_computed=0), indent=2))


if __name__ == '__main__':
    main()
