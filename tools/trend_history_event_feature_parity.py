"""Replay original event features from frozen rows, without candidate accounts."""
from pathlib import Path
import argparse
import json
import shutil
import time

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref, read_reference


def main():
    from scripts.research.trend_following import trend_iter09_constituent_event_absorption_state_transition as i09
    parser = argparse.ArgumentParser()
    parser.add_argument('--snapshot', required=True)
    parser.add_argument('--original', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--all-formations', action='store_true')
    parser.add_argument('--freeze-original-benchmarks', action='store_true')
    args = parser.parse_args()
    out = Path(args.out)
    assert not out.exists()
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    snapshot_ref, original_ref = file_ref(args.snapshot), file_ref(args.original)
    snapshot = read_reference(snapshot_ref)
    original = pd.read_csv(args.original, parse_dates=['formation_date'])
    assert not original.duplicated(['ts_code', 'formation_date']).any()
    def frame(reference):
        assert file_ref(reference['path'])['sha256'] == reference['sha256']
        return pd.read_parquet(reference['path'])
    mapping = frame(snapshot['mapping_ref'])
    panels = {key: frame(reference) for key, reference in snapshot['market_panel_refs'].items()}
    sources = {key: frame(reference) for key, reference in snapshot['source_refs'].items()}
    formations = pd.DatetimeIndex(snapshot['formations'])
    if not args.all_formations:
        formations = formations[formations <= original.formation_date.max()]
    calendar = pd.DatetimeIndex(snapshot['calendar'])
    benchmark_choices = original.groupby('ts_code').return_benchmark.unique().apply(list).to_dict()
    dropped_indices = []
    if args.freeze_original_benchmarks:
        assert all(len(values)==1 for values in benchmark_choices.values())
        used_indices = {values[0] for symbol,values in benchmark_choices.items() if values[0]!=symbol}
        for symbol,values in benchmark_choices.items():
            if values[0]==symbol:
                index_code=snapshot['index_by_etf'][symbol]
                assert index_code not in used_indices
                if index_code in panels['index_close'].columns:
                    dropped_indices.append(index_code)
        panels['index_close']=panels['index_close'].drop(columns=sorted(set(dropped_indices)))
        panels['index_close'].to_parquet(out/'original-benchmark-market-panel.parquet')
        # Original raw index observations remain in the parent snapshot. This
        # projection freezes the original reference-series choice, not returns.
    pieces = []
    for symbol, index_code in snapshot['index_by_etf'].items():
        piece = i09.build_constituent_event_feature_panel(mapping, formations, calendar,
            {symbol: index_code}, panels, sources['block'], sources['unlock'], sources['holder'])
        pieces.append(piece)
        print(json.dumps(dict(symbol=symbol, rows=len(piece), seconds=time.perf_counter()-started)), flush=True)
    raw_panel = pd.concat(pieces, ignore_index=True).sort_values(['ts_code', 'formation_date'])
    _, rebuilt = i09.build_candidate_signals(raw_panel, formations, snapshot['symbols'])
    rebuilt.to_parquet(out / 'rebuilt-features.parquet', index=False)
    keys = ['ts_code', 'formation_date']
    old = original.set_index(keys).sort_index()
    new = rebuilt.set_index(keys).sort_index()
    assert old.index.is_unique and new.index.is_unique
    missing, extra = old.index.difference(new.index), new.index.difference(old.index)
    overlap = old.index.intersection(new.index)
    assert len(overlap)
    comparisons = []
    for column in old:
        assert column in new
        a, b = old.loc[overlap, column], new.loc[overlap, column]
        if pd.api.types.is_numeric_dtype(a):
            av, bv = a.to_numpy(dtype=float), pd.to_numeric(b, errors='raise').to_numpy(dtype=float)
            same = np.isclose(av, bv, rtol=1e-10, atol=1e-10, equal_nan=True)
            finite = np.isfinite(av) & np.isfinite(bv)
            maximum = float(np.max(np.abs(av[finite]-bv[finite]))) if finite.any() else None
            nan_differences = int((np.isnan(av) != np.isnan(bv)).sum())
        else:
            same = (a.fillna('<NULL>').astype(str) == b.fillna('<NULL>').astype(str)).to_numpy()
            maximum, nan_differences = None, 0
        examples = [dict(ts_code=str(key[0]), formation_date=str(key[1].date()),
                         original=None if pd.isna(a.iloc[n]) else str(a.iloc[n]),
                         rebuilt=None if pd.isna(b.iloc[n]) else str(b.iloc[n]))
                    for n, key in enumerate(overlap) if not same[n]][:8]
        comparisons.append(dict(column=column, changed_rows=int((~same).sum()), max_absolute_difference=maximum,
            nan_differences=nan_differences, examples=examples))
    unexpected_extra=[key for key in extra if key[1]<=original.formation_date.max()]
    body = dict(status='passed_original_feature_overlap' if not len(missing) and not unexpected_extra and
                all(r['changed_rows']==0 for r in comparisons) else 'original_feature_overlap_differs',
        original_ref=original_ref, snapshot_ref=snapshot_ref, rebuilt_ref=file_ref(out/'rebuilt-features.parquet'),
        original_rows=len(old), rebuilt_rows=len(new), compared_rows=len(overlap),
        missing_rows=[(str(a), str(b.date())) for a,b in missing], extra_rows=[(str(a), str(b.date())) for a,b in extra],
        comparisons=comparisons, seconds=time.perf_counter()-started,
        original_benchmark_choices=benchmark_choices,original_benchmarks_frozen=args.freeze_original_benchmarks,
        newly_available_indices_excluded_from_original_projection=sorted(set(dropped_indices)),
        candidate_returns_computed=0, network_requests=0,
        code_refs=[file_ref(__file__), file_ref(i09.__file__)],
        boundary='Original formulas and original observed-calendar convention; differences must be explained before recent source admission. No historical targets replaced.')
    (out/'parity.json').write_text(json.dumps(body,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:body[k] for k in ['status','original_rows','rebuilt_rows','compared_rows','seconds']}),flush=True)


if __name__ == '__main__':
    main()
