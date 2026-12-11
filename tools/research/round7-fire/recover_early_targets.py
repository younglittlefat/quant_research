"""Recover historical target definitions without executing old backtests."""
from pathlib import Path
import importlib
import json
import sys
import time
import traceback

import pandas as pd

from quant_research.adapters.storage import file_hash, write_json

ROOT = Path(__file__).resolve().parents[3]
LEGACY = Path('D:/git/backtesting')
SOURCE = Path('D:/git/quant-research/artifacts/research-efficiency-round6/fire-2026-inputs/legacy-runtime/context')
OUT = ROOT/'artifacts/round7-fire/early-target-recovery'
MODULES = {
    10: 'bank_fire_iter10_data_supported_same_risk_frontier_round',
    11: 'bank_fire_iter11_same_risk_return_uplift_round',
    12: 'bank_fire_iter12_execution_carry_state_same_risk_round',
    13: 'bank_fire_iter13_independent_same_risk_frontier_round',
    14: 'bank_fire_iter14_same_risk_return_frontier_round',
    15: 'bank_fire_iter15_same_risk_return_uplift_round',
}


def save(frame, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path)
    pd.testing.assert_frame_equal(frame, pd.read_parquet(path), check_exact=True)
    return {'path': str(path), 'sha256': file_hash(path), 'rows': len(frame)}


def context():
    ctx = {p.stem: pd.read_parquet(p) for p in SOURCE.glob('*.parquet')}
    ctx['north_z'] = ctx['north_z'].iloc[:, 0]
    ctx['bank_weight_maps'] = {d.name: {pd.Timestamp(p.stem.replace(' 00-00-00', ' 00:00:00')):
        pd.read_parquet(p).iloc[:, 0] for p in d.glob('*.parquet')}
        for d in (SOURCE/'bank_weight_maps').iterdir() if d.is_dir()}
    ctx['target_frames'] = {p.stem: pd.read_parquet(p) for p in (SOURCE/'target_frames').glob('*.parquet')}
    ctx['base_index'] = ctx['base_weights'].index
    ctx['rebalance_dates'] = sorted(ctx['bank_weight_maps']['iter06_C1_cost_aware_anchor'])
    ctx['source_profiles'], ctx['data_shapes'] = [], {}
    return ctx


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(LEGACY))
    from common.mysql_manager import MySQLManager
    prefix = 'scripts.research.bank_fire_cashflow.smoke.'
    from web_api.services.research_top1_signal_bank_fire import _expand_bank_fire_asset_weights
    old9 = importlib.import_module(prefix+'bank_fire_iter09_same_risk_return_frontier_round')
    mods = {number: importlib.import_module(prefix+name) for number, name in MODULES.items()}
    ctx = context()
    # Capture every additional read, including unmodified rows and exact SQL.
    original_query = old9.base.query_frame
    queries = []
    def frozen_query(db, sql, params=()):
        key = len(queries)
        path = OUT/'extra-raw'/f'{key:02}.parquet'
        result = pd.read_parquet(path) if path.exists() else original_query(db, sql, params)
        ref = save(result, path)
        queries.append({'sql': sql, 'params': list(params), **ref})
        write_json(OUT/'source-queries.json', queries)
        return result.copy()
    old9.base.query_frame = frozen_query
    start = time.monotonic()
    receipts = []
    try:
        ctx = mods[10].augment_current_context(MySQLManager(), ctx, start_date='20150101', end_date='20260918')
        for key in ('turnover_panel', 'amount_panel', 'margin_by_code'):
            save(ctx[key], OUT/'extra-context'/(key+'.parquet'))
        for number in (8, 9, 10, 11, 12, 13, 14, 15):
            path = OUT/f'iter{number:02}'/'expanded-targets.parquet'
            if path.exists():
                print('reuse', number, flush=True)
                continue
            if number == 8:
                maps, frames = ctx['bank_weight_maps'], ctx['target_frames']
                specs = []
            elif number == 9:
                maps, frames, _ = old9.build_current_iter09_maps(ctx)
                specs = old9.METHOD_SPECS
            else:
                mod = mods[number]
                if number == 15:
                    ctx = mod.augment_iter15_context(MySQLManager(), ctx, codes=mod.CURRENT_BANK_CODES,
                                                     start_date='20150101', end_date='20260918')
                columns = mod.ASSET_COLUMNS
                weights = ctx['base_weights'].reindex(columns=columns).fillna(0.)
                maps, frames, action, tax = getattr(mod, f'build_iter{number:02}_maps')(
                    ctx, cohort='current_precise', codes=mod.CURRENT_BANK_CODES, columns=columns,
                    base_weights=weights, anchor_bank_map=ctx['bank_weight_maps'][mod.CURRENT_ANCHOR_ID],
                    anchor_asset_frame=weights, cost_bps=5.)
                specs = mod.METHOD_SPECS
            rows = []
            for strategy, frame in frames.items():
                dates = sorted(pd.Timestamp(d) for d in maps[strategy])
                for day, asset_weights in frame.iterrows():
                    known = [d for d in dates if d <= day]
                    if not known:
                        continue
                    bank_weights = maps[strategy][max(known)]
                    weights = _expand_bank_fire_asset_weights(asset_weights=asset_weights.to_dict(),
                        bank_weights=bank_weights.to_dict(), etf_codes=dict(old9.iter08.prev.ETF_CODES))
                    # Original satellite sleeves explicitly average constituent ETF returns.
                    extra = {'growth_satellite': ('510500.SH', '159915.SZ'),
                             'bank_etf': ('512880.SH',), 'hangseng': ('159920.SZ',)}
                    for sleeve, codes in extra.items():
                        for code in codes:
                            amount = float(asset_weights.get(sleeve, 0.))/len(codes)
                            if amount:
                                weights[code] = weights.get(code, 0.) + amount
                    rows.extend({'strategy_id': strategy, 'formation_date': day, 'ts_code': code,
                                 'target_weight': weight} for code, weight in weights.items())
            ref = save(pd.DataFrame(rows), path)
            definitions = [vars(spec) for spec in specs]
            write_json(path.parent/'definitions.json', definitions)
            receipts.append({'iteration': number, 'strategies': sorted(frames), 'targets': ref,
                             'status': 'recovered_pending_point_in_time_and_execution_admission'})
            write_json(OUT/'progress.json', receipts)
            print('recovered', number, len(frames), len(rows), flush=True)
    except Exception as exc:
        failure = {'type': type(exc).__name__, 'reason': str(exc), 'traceback': traceback.format_exc()}
        n = len(list(OUT.glob('failure-*.json')))+1
        write_json(OUT/f'failure-{n}.json', failure)
        raise
    finally:
        write_json(OUT/'code-refs.json', [{'path': str(Path(mod.__file__)), 'sha256': file_hash(mod.__file__)}
            for name, mod in sorted(sys.modules.items()) if name.startswith(prefix) and
            getattr(mod, '__file__', None) and Path(mod.__file__).is_file()])
        print('seconds', round(time.monotonic()-start, 2), flush=True)


if __name__ == '__main__': main()
