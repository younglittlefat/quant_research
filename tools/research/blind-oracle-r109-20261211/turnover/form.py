"""Reproduce both real controls, then form the five predeclared R109 C4 target grids."""
import argparse
from itertools import combinations
from pathlib import Path
import time

import numpy as np
import pandas as pd

from buffer import RULES, counterexamples, select
from freeze import BASE, C03, HERE, OLD, PARENT, REPORT, ROOT, WORK, identity, load, now
from freeze import file_reference, reader_for, store_for_archive, write
from combination_v1 import check_input, frame_for, validate_tables
from prepare_combination import AERETF, VaultSpec, market_gated_grid, real_scores, run_signal


def replay(records, rule):
    grid, log = {}, []
    previous, pair = {}, None
    for row in records:
        target, audit = select(rule, row["immediate"], previous, pair, row["ranked"], row["weights"],
                               row["tradable"], row["prior_rank"])
        assert len(target) == len(row["immediate"]) and all(0 < w <= .5 for w in target.values())
        assert sum(target.values()) <= 1.
        assert not audit["pair"] or (audit["pair"][0] in previous and audit["pair"][1] not in previous)
        grid[row["date"]] = target
        log.append(dict(date=row["date"], previous=previous, prior_pair=pair, emitted=target, **audit))
        previous, pair = target, audit["pair"]
    return grid, log


def construct(control, score_array, vol, features, params):
    scores = pd.DataFrame(score_array, index=vol.index, columns=vol.columns)
    valid = features["can_buy"] & vol.gt(0).to_numpy()
    ranks = scores.where(valid).rank(axis=1, ascending=False, method="max")
    weights = ((params["volatility_target"] / (vol * np.sqrt(252))).clip(upper=1.)
               / params["top_k"]).clip(upper=params["weight_cap"])
    tradable = features["can_sell"] & valid
    records = []
    for i in range(0, len(vol)-1, params["rebalance_step"]):
        day = vol.index[i]
        row, score = ranks.iloc[i].dropna(), scores.iloc[i]
        ranked = {s: (int(r), float(score[s])) for s, r in row.items()}
        prior = {}
        if i:
            prior = {s: int(r) for s, r in ranks.iloc[i-1].dropna().items() if scores.iloc[i-1][s] != -999}
        for s, w in control[day].items():
            assert row[s] <= 2 and weights.at[day, s] == w
        records.append(dict(date=day, immediate=control[day], ranked=ranked,
                            weights={s:float(weights.at[day,s]) for s in row.index},
                            tradable=list(vol.columns[tradable[i]]), prior_rank=prior))
    assert list(control) == [r["date"] for r in records]
    return records


def form(dest):
    started, tick = now(), time.perf_counter()
    store = store_for_archive()
    reader = reader_for(store)
    freeze_ref = file_reference(REPORT / "freeze.json")
    frozen = reader.json(freeze_ref)
    assert frozen == load(REPORT / "freeze.json") and frozen["c03_definition"] == C03
    assert all(file_reference(ROOT / p) == ref for p, ref in
               (frozen["code"] | frozen["historical_sources"]).items())
    parent = reader.json(PARENT)
    original = reader.json(frozen["original_targets"])
    market = reader.json(frozen["market_ref"])
    adapter = AERETF()
    vault = VaultSpec("V1", "contaminated_retest")
    campaign, seed = "r108-c-close-only", b"r108-c-close-only-replay"
    codes = tuple(parent["universe"])
    assert tuple(adapter.universe(campaign, vault)) == codes
    features = adapter.features(campaign, vault, codes, seed)
    tensor, order = adapter.blind_panel(features, codes, seed)
    spec = parent["selection"]["N16"]["spec"]
    scores = real_scores(run_signal(spec["signal_code"], tensor, 108), order)
    raw = adapter.target_weights(campaign, vault, codes, scores, spec["construction"], base_policy=BASE)
    vol = adapter._session.last[1]
    dates = vol.index.tolist()
    assert dates == market["sessions"] and len(dates) == 1699
    channel = features[parent["gates"]["D_low"]["channel"]]
    np.testing.assert_array_equal(channel, np.broadcast_to(channel[:, :1], channel.shape))
    gate = pd.Series(channel[:, 0], index=dates)
    controls = dict(C03=market_gated_grid(raw.grid, gate, parent["gates"]["D_low"]["rule"]))
    controls[BASE] = raw.base
    assert raw.grid == original["N16"] and all(grid == original[k] for k, grid in controls.items())
    templates = {r["scenario"]: reader.json(r["input_ref"]) for r in frozen["controls"] if r["stream"]=="C03"}
    for cell in frozen["controls"]:
        grid, role = controls[cell["stream"]], cell["role"]
        assert cell["grid_sha256"] == identity(grid)
        assert reader.json(cell["strategy_ref"])["grids"][role] == grid
        frame = frame_for(grid, dates, codes)
        refs = validate_tables(reader, grid, frame, reader.json(cell["formation_ref"])["roles"][role])
        assert refs == cell["formation_tables"]
        check_input(reader.json(cell["input_ref"]), templates[cell["scenario"]], grid, frame, role, cell["scenario"])
    records = construct(controls["C03"], scores, vol, features, spec["construction"])
    for row in records:
        row["dispersion_percentile"] = float(gate.at[row["date"]])
        if row["dispersion_percentile"] >= .75:
            assert row["immediate"] == {}
    write(dest / "formation-input.json", records)
    grids = dict(controls)
    summary = {}
    examples = counterexamples()
    probes = {}
    for rule, desc in RULES.items():
        assert frozen["candidates"][rule]["spec"]["policy"] == desc
        grid, audit = replay(records, rule)
        changed = [d for d in grid if grid[d] != controls["C03"][d]]
        retained = [r for r in audit if r["pair"]]
        assert changed and changed == [r["date"] for r in retained]
        # Exercise the actual causal function with renamed carriers, relabelled dates, and a truncated stream.
        rename = dict(zip(codes, reversed(codes)))
        transformed = []
        for i, row in enumerate(records):
            clone = dict(row, date=str(i+100))
            for key in ["immediate","ranked","weights","prior_rank"]:
                clone[key] = {rename[s]: w for s,w in row[key].items()}
            clone["tradable"] = [rename[s] for s in row["tradable"]]
            transformed.append(clone)
        renamed, _ = replay(transformed, rule)
        assert list(renamed.values()) == [{rename[s]: w for s,w in tar.items()} for tar in grid.values()]
        mid = len(records)//2
        assert list(replay(records[:mid], rule)[0].items()) == list(grid.items())[:mid]
        # Count entries replacing previous positive target identities separately from target churn at cash exits.
        def switches(sequence):
            prior = set()
            count = 0
            for weights in sequence:
                current = set(weights)
                count += min(len(prior-current), len(current-prior))
                prior = current
            return count
        summary[rule] = dict(target_sha256=identity(grid), retained_formations=len(retained),
                             near_boundary_formations=sum("incumbent" in r for r in audit),
                             replacement_count=switches(grid.values()),
                             parent_replacement_count=switches(controls["C03"].values()),
                             changed_weight_days=sum(not np.array_equal(a,b) for a,b in zip(
                                 frame_for(grid, dates, codes).to_numpy(), frame_for(controls["C03"], dates, codes).to_numpy())),
                             first_retention=retained[0], last_retention=retained[-1])
        probes[rule] = dict(rename_and_calendar_shift_exact=True, prefix_exact=mid)
        grids[rule] = grid
        write(dest / (rule+"-audit.json"), audit)
    distinct = {}
    for a,b in combinations(["C03",*RULES],2):
        diffs = [d for d in grids[a] if grids[a][d] != grids[b][d]]
        assert diffs, (a,b)
        distinct[a+"/"+b] = dict(different_formations=len(diffs),first=diffs[0])
    targets = write(dest / "targets.json",grids)
    write(dest / "verification.json", dict(freeze=freeze_ref, targets=targets,
          source=file_reference(Path(__file__)), original_ref=frozen["original_targets"], control_cells=6,
          verified_formation_counts={k:len(v) for k,v in controls.items()}, sessions=len(dates),
          control_hashes={k:identity(v) for k,v in controls.items()}, parent_gate_cash=sum(not v for v in controls["C03"].values()),
          variants=summary, distinct=distinct, probes=probes, synthetic_examples=examples,
          u4="Original 17 carriers; original listing and tradability filters. Historical universe coverage unknown.",
          outcomes_read=0, jobs_submitted=0))
    write(dest / "formation-clock.json",dict(start=started,end=now(),wall_seconds=time.perf_counter()-tick))
    print(targets, flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination",type=Path, default=WORK / "v1-targets")
    args=parser.parse_args()
    form(args.destination)
