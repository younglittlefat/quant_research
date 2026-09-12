"""Compare current raw-source reconstruction against original I34-I36 ETF features."""
from pathlib import Path
import argparse
import importlib
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_constituent_prefix import MODULES
from trend_history_constituent_score_prefix import RAW
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT / 'artifacts/trend-history-capital-v1/input-preparation-final'


def compare(original, rebuilt):
    keys = ['formation_date', 'etf_code']
    left, right = original.set_index(keys).sort_index(), rebuilt.set_index(keys).sort_index()
    require(left.index.is_unique and right.index.is_unique, 'ETF feature/score key duplicates')
    grid_equal = left.index.equals(right.index)
    right = right.reindex(left.index)
    columns = {}
    for column in left:
        require(column in right, 'original output column missing: ' + column)
        a, b = left[column], right[column]
        mask_difference = int((a.isna() != b.isna()).sum())
        if pd.api.types.is_numeric_dtype(a.dtype) or pd.api.types.is_numeric_dtype(b.dtype):
            av, bv = pd.to_numeric(a, errors='raise').to_numpy(dtype=float), pd.to_numeric(b, errors='raise').to_numpy(dtype=float)
            difference = np.abs(av - bv)
            finite = np.isfinite(av) & np.isfinite(bv)
            changed = ~np.isclose(av, bv, atol=1e-10, rtol=0., equal_nan=True)
            columns[column] = dict(different_rows=int(changed.sum()), null_mask_differences=mask_difference,
                maximum_absolute_difference=float(np.max(difference[finite], initial=0.)))
        else:
            if 'date' in column:
                a, b = pd.to_datetime(a, errors='raise'), pd.to_datetime(b, errors='raise')
            changed = ~((a == b) | (a.isna() & b.isna()))
            columns[column] = dict(different_rows=int(changed.sum()), null_mask_differences=mask_difference)
    return dict(passed=grid_equal and not any(r['different_rows'] for r in columns.values()), same_grid=grid_equal,
        original_rows=len(left), rebuilt_rows=len(rebuilt), missing_keys=len(left.index.difference(rebuilt.set_index(keys).index)),
        extra_keys=len(rebuilt.set_index(keys).index.difference(left.index)), columns=columns)


def main(out, family):
    require(not out.exists(), 'raw constituent prefix already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started, loaded = time.perf_counter(), []
    try:
        native = importlib.import_module('scripts.research.trend_following.' + MODULES[family])
        scope_ref = ref(PREP / 'constituent-scopes-v1/preparation.json')
        snapshot_ref = ref(PREP / 'constituent-source-snapshot-v1/snapshot.json')
        original_ref = ref(PREP / 'constituent-original-sources-v1/sources.json')
        scopes = read_json(verify_ref(scope_ref, ROOT))
        snapshot = read_json(verify_ref(snapshot_ref, ROOT))
        original = read_json(verify_ref(original_ref, ROOT))
        scope = scopes['records'][family + '-original']
        context = pd.read_pickle(verify_ref(scope['context_ref'], ROOT))
        formations = pd.DatetimeIndex(scope['official_formations'])
        calendar = pd.DatetimeIndex(scope['source_calendar'])
        codes = set(scope['required_codes'])
        if family != 'I36':
            universe_ref = scopes['universe_refs'][family]['copied_ref']
            universe = sorted(pd.read_parquet(verify_ref(universe_ref, ROOT)).ts_code.astype(str))
        if family == 'I34':
            codes = set(universe)
        records = snapshot['records'] + scopes['supplement_records']
        def load(label, columns=None, dates=None):
            rows = []
            for record in records:
                if record['label'] != label:
                    continue
                reference = record['source_ref']
                frame = pd.read_parquet(verify_ref(reference, ROOT), columns=columns)
                frame = frame.loc[frame.ts_code.isin(codes)]
                if 'trade_date' in frame:
                    source_dates = pd.to_datetime(frame.trade_date.astype(str), format='%Y%m%d')
                    if dates is None:
                        frame = frame.loc[source_dates.between(native.SOURCE_START if family != 'I36' else '2018-01-01', '2025-12-01')]
                    else:
                        frame = frame.loc[source_dates.isin(dates)]
                rows.append(frame)
                loaded.append(dict(label=label, reference=reference, consumed_rows=len(frame)))
            require(rows, 'source not captured: ' + label)
            result = pd.concat(rows, ignore_index=True)
            if 'trade_date' in result:
                result = result.sort_values(['ts_code', 'trade_date'], kind='stable')
                require(not result.duplicated(['ts_code', 'trade_date']).any(), 'conflicting source key: ' + label)
            print(dict(family=family, loaded=label, rows=len(result)), flush=True)
            return result
        def save(frame, name):
            path = out / (name + '.pkl')
            frame.to_pickle(path)
            return ref(path)
        intermediates = {}
        if family == 'I34':
            market = load('market', ['ts_code', 'trade_date', 'adjusted_close', 'close_price', 'volume', 'circ_mv', 'ret_20'])
            pivots = native._prepare_market(market)
            context_source_ref = ref(PREP / 'constituent-context-v1/context.json')
            calendar_source = read_json(verify_ref(context_source_ref, ROOT))
            observed = pd.read_parquet(verify_ref(calendar_source['observed_etf_calendar_ref'], ROOT)).trade_date
            observed = pd.DatetimeIndex(pd.to_datetime(observed.astype(str), format='%Y%m%d'))
            observed = observed[observed <= calendar_source['calendar_query']['original_end']]
            contracts = native._prepare_contracts(load('pledge'), pivots['adjusted_close'], pivots['close_price'], pivots['circ_mv'], observed)
            intermediates['contracts_ref'] = save(contracts, 'contracts')
            stock = native.build_stock_feature_panel(contracts, pivots, formations, universe, observed)
            intermediates['stock_feature_ref'] = save(stock, 'stock-features')
            raw = native.aggregate_etf_scores(stock, context, pivots['residual_return'])
            scores = native.build_candidate_score_panel(raw)
        elif family == 'I35':
            cyq = load('cyq')
            market = load('market', ['ts_code', 'trade_date', 'adjusted_close', 'turnover_ma20'])
            daily = native._prepare_daily_features(cyq, market)
            stock = native.build_stock_feature_panel(daily, context['formations'], universe)
            intermediates['stock_feature_ref'] = save(stock, 'stock-features')
            raw, feature_coverage = native.aggregate_etf_raw_scores(stock, context, formations)
            intermediates['coverage_ref'] = save(feature_coverage, 'feature-coverage')
            scores = native.build_candidate_score_panel(raw, calendar, formations)
        else:
            positions = calendar.get_indexer(formations)
            require((positions > 0).all(), 'missing strict prior session')
            source_dates = calendar[positions - 1]
            formation_to_source = dict(zip(formations, source_dates))
            managers, manager_audit = native.build_manager_snapshots(load('managers'), formations, calendar)
            intermediates['manager_snapshots_ref'] = save(managers, 'manager-snapshots')
            write_json(out / 'manager-audit.json', manager_audit)
            rewards, reward_audit = native.build_reward_snapshots(load('rewards'), formations, calendar)
            intermediates['reward_snapshots_ref'] = save(rewards, 'reward-snapshots')
            write_json(out / 'reward-audit.json', reward_audit)
            stock = native.build_stock_feature_panel(managers, rewards, load('daily_basic', dates=source_dates),
                load('market', ['ts_code', 'trade_date', 'ret_20', 'ret_60', 'volatility_20'], source_dates), load('industry'), formation_to_source)
            intermediates['stock_feature_ref'] = save(stock, 'stock-features')
            raw, feature_coverage = native.aggregate_etf_scores(stock, context, formations)
            intermediates['coverage_ref'] = save(feature_coverage, 'feature-coverage')
            scores = native.build_candidate_score_panel(raw, calendar, formations)
        raw.to_parquet(out / 'rebuilt-etf-features.parquet', index=False)
        scores.to_parquet(out / 'rebuilt-candidate-scores.parquet', index=False)
        old_raw_ref = original['families'][family]['records'][RAW[family]]['copied_ref']
        old_raw = pd.read_csv(verify_ref(old_raw_ref, ROOT), parse_dates=['formation_date'])
        old_scores_ref = ref(PREP / ('constituent-formula-prefix-v1' if family == 'I34' else 'constituent-formula-prefix-v2') / family / 'original-candidate-scores.csv')
        old_scores = pd.read_csv(verify_ref(old_scores_ref, ROOT), parse_dates=['formation_date'])
        feature_comparison, score_comparison = compare(old_raw, raw), compare(old_scores, scores)
        result = dict(status='passed_original_raw_to_score_prefix' if feature_comparison['passed'] and score_comparison['passed'] else 'current_raw_source_differs_from_original',
            family=family, feature_comparison=feature_comparison, score_comparison=score_comparison,
            preparation_refs=[scope_ref, snapshot_ref, original_ref], original_raw_ref=old_raw_ref, original_scores_ref=old_scores_ref,
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__), ref(native._contract().__file__)], consumed_sources=loaded,
            intermediates=intermediates, rebuilt_feature_ref=ref(out / 'rebuilt-etf-features.parquet'), rebuilt_score_ref=ref(out / 'rebuilt-candidate-scores.parquet'),
            candidate_returns_computed=0, mysql_queries=0, provider_calls=0, seconds=time.perf_counter() - started,
            boundary='Reconstruct original scopes and fixed grids from actual current SQL snapshots without provider41 overlays. Full original stock intermediates were absent from the registered inventory. Any difference remains a source-vintage boundary; original features/scores are not overwritten and no recent account is admitted.')
        write_json(out / 'prefix.json', result)
        print(dict(family=family, status=result['status'], feature_pass=feature_comparison['passed'], score_pass=score_comparison['passed'], seconds=result['seconds']), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(family=family, type=type(exc).__name__, reason=str(exc), consumed_sources=loaded,
            mysql_queries=0, provider_calls=0, candidate_returns_computed=0, seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--family', choices=['I34', 'I35', 'I36'], required=True)
    args = parser.parse_args()
    main(Path(args.out), args.family)
