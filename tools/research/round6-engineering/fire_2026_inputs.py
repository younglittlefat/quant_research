"""Read-only reconstruction of the deployed FIRE signal through the requested cutoff."""
from pathlib import Path
from datetime import datetime, timezone
import json
import sys
import time
import argparse

import pandas as pd

from quant_research.adapters.storage import file_hash, write_json


ROOT = Path(__file__).resolve().parents[3]
LEGACY = Path('D:/git/backtesting')
OUT = ROOT/'artifacts/research-efficiency-round6/fire-2026-inputs'


def save_frames(value, name, refs):
    if isinstance(value, (pd.DataFrame, pd.Series)):
        frame = value.to_frame() if isinstance(value, pd.Series) else value
        path = OUT/(name+'.parquet'); path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(path)
        pd.testing.assert_frame_equal(frame, pd.read_parquet(path), check_exact=True)
        refs.append({'path': str(path), 'sha256': file_hash(path), 'rows': len(frame)})
    elif isinstance(value, dict):
        for key, child in value.items():
            save_frames(child, name+'/'+str(key).replace(':', '-'), refs)
    elif isinstance(value, list):
        for index, child in enumerate(value): save_frames(child, name+'/'+str(index), refs)


def main():
    global OUT
    parser = argparse.ArgumentParser()
    parser.add_argument('--legacy-runtime', action='store_true')
    parser.add_argument('--recover-context', action='store_true')
    args = parser.parse_args()
    if args.legacy_runtime: OUT = OUT/'legacy-runtime'
    context_source = OUT
    if args.recover_context: OUT = OUT/'context-recovery-v2'
    OUT.mkdir(parents=True, exist_ok=True)
    receipt = OUT/'receipt.json'
    if receipt.exists(): raise RuntimeError('Preserve the original receipt; do not repeat this probe.')
    start = time.monotonic()
    observed = datetime.now(timezone.utc).isoformat()
    scheduler = LEGACY/'config/local/daily_signal_scheduler.yaml'
    before = file_hash(scheduler)
    refs = []
    try:
        sys.path.insert(0, str(LEGACY))
        from common.mysql_manager import MySQLManager
        from scripts.research.bank_fire_cashflow.smoke import bank_fire_iter09_same_risk_return_frontier_round as old
        from web_api.services.research_top1_signal_bank_fire import _expand_bank_fire_asset_weights
        if args.recover_context:
            # The previous attempt saved all calculation inputs before a mixed
            # int/string diagnostic profile failed Parquet serialization.
            prior = json.loads((context_source/'receipt.json').read_text(encoding='utf-8'))
            for ref in prior['refs']: assert file_hash(ref['path']) == ref['sha256']
            refs.extend(prior['refs'])
            base = context_source/'context'
            ctx = {p.stem: pd.read_parquet(p) for p in base.glob('*.parquet')}
            ctx['north_z'] = ctx['north_z'].iloc[:, 0]
            ctx['bank_weight_maps'] = {d.name: {pd.Timestamp(p.stem.replace(' 00-00-00', ' 00:00:00')): pd.read_parquet(p).iloc[:, 0]
                for p in d.glob('*.parquet')} for d in (base/'bank_weight_maps').iterdir() if d.is_dir()}
            ctx['target_frames'] = {p.stem: pd.read_parquet(p) for p in (base/'target_frames').glob('*.parquet')}
            ctx['base_index'] = ctx['base_weights'].index
            ctx['rebalance_dates'] = sorted(ctx['bank_weight_maps'][old.CURRENT_ANCHOR_ID])
        else:
            ctx = old.load_current_context(MySQLManager(), start_date='20150101', end_date='20260918')
            save_frames(ctx, 'context', refs)
        maps, frames, actions = old.build_current_iter09_maps(ctx)
        save_frames(frames, 'asset-targets', refs)
        save_frames(actions, 'actions', refs)
        rows = []
        for strategy, frame in frames.items():
            bank_map = maps[strategy]
            dates = sorted(pd.Timestamp(d) for d in bank_map)
            for day, weights in frame.iterrows():
                known = [d for d in dates if d <= day]
                if not known: continue
                bank_weights = bank_map[max(known)]
                targets = _expand_bank_fire_asset_weights(asset_weights=weights.to_dict(),
                    bank_weights=bank_weights.to_dict(), etf_codes=dict(old.iter08.prev.ETF_CODES))
                rows.extend({'strategy_id': strategy, 'formation_date': day, 'ts_code': code,
                             'target_weight': weight} for code, weight in targets.items())
        save_frames(pd.DataFrame(rows), 'expanded-targets', refs)
        save_frames(maps, 'bank-targets', refs)
        calendar = pd.DatetimeIndex(ctx['base_index'])
        body = {'status': 'computed_pending_source_admission', 'requested_end': '2026-09-18',
                'actual_start': str(calendar.min().date()), 'actual_end': str(calendar.max().date()),
                'sessions': len(calendar), 'strategies': sorted(frames), 'target_rows': len(rows),
                'scope': 'Original deployed signal reconstruction only; no candidate return or research quota.',
                'limitation': 'Original loader fill/causality and current-vintage sources need explicit admission; no new-period backtest is authorized by this receipt alone.'}
    except Exception as exc:
        body = {'status': 'blocked', 'error_type': type(exc).__name__, 'reason': str(exc)}
    body.update(observed_at_utc=observed, seconds=time.monotonic()-start, refs=refs,
                executable=sys.executable, python=sys.version,
                scheduler_before=before, scheduler_after=file_hash(scheduler))
    assert body['scheduler_before'] == body['scheduler_after']
    body['code_refs'] = [{'path': str(Path(mod.__file__)), 'sha256': file_hash(mod.__file__)}
        for name, mod in sorted(sys.modules.items()) if name.startswith('scripts.research.bank_fire_cashflow')
        and getattr(mod, '__file__', None) and Path(mod.__file__).is_file()]
    write_json(receipt, body)
    print(json.dumps({k:v for k,v in body.items() if k not in ('refs','code_refs')}, ensure_ascii=False))


if __name__ == '__main__': main()
