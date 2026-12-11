"""Stream close observations into the five predeclared C3 event and matched target grids."""
from collections import Counter, deque
from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import warnings
from zipfile import ZipFile

import numpy as np
import pandas as pd

from audit_source import OUTPUT, REPORT, archive, artifact_file_identity, now, save
from quant_research_blind_oracle.adapters.trend_mainboard import HALTS, STOCK, main_directory


IDS = ("E1", "E2", "E3", "E4", "E5")
COLS = ["trade_date", "entity_id", "listed", "ordinary_share", "open", "high", "low", "close",
        "vol", "amount", "limit_state", "limit_evidence", "up_limit", "down_limit", "suspend_state"]


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def checked(path, sha):
    assert artifact_file_identity(path)["sha256"] == sha, path
    return path


def observations(packet, sessions, codes, rulings, *, members=None, extra_columns=()):
    axis = pd.Index(codes)
    for month, dates in pd.Series(sessions, index=[s[:7].replace("-", "") for s in sessions]).groupby(level=0):
        raw = pd.read_parquet(BytesIO(packet.read("market/" + month + ".parquet")), columns=[*COLS, *extra_columns])
        raw = raw.loc[raw.entity_id.isin(axis if members is None else members)].copy()
        raw.trade_date = pd.to_datetime(raw.trade_date).dt.strftime("%Y-%m-%d")
        for item in rulings:
            if item["end_date"] >= dates.iloc[0] and item["start_date"] <= dates.iloc[-1]:
                mask = raw.entity_id.eq(item["entity_id"]) & raw.trade_date.between(item["start_date"], item["end_date"])
                raw.loc[mask, "suspend_state"] = "full_day"
        raw = raw.set_index(["trade_date", "entity_id"])
        for day in dates:
            frame = raw.loc[day].reindex(axis)
            yield day, frame


def unique_best(valid, score, *, maximize=False):
    idx = np.flatnonzero(valid & np.isfinite(score))
    if not len(idx):
        return None
    scores = score[idx]
    winners = idx[scores == (scores.max() if maximize else scores.min())]
    return int(winners[0]) if len(winners) == 1 else None


def generate(days, codes, funded, *, roles=IDS):
    n = len(codes)
    exchange = np.array([c[-2:] for c in codes])
    last_hit = np.full(n, -100)
    streak = np.zeros(n, dtype=int)
    buy_run = np.zeros(n, dtype=int)
    locked = np.zeros(n, dtype=bool)
    hit_amount = np.full(n, np.nan)
    recent_amounts = deque(maxlen=20)
    tranches = {e: deque() for e in roles}
    grids = {e: {} for e in (*roles, *("M" + e[1:] for e in roles))}
    counters = Counter()
    examples, selections, calendar = {}, [], []
    for i, (day, row) in enumerate(days):
        calendar.append(day)
        o, h, low, c, qty, amount, up, down = (row[s].to_numpy(float) for s in
            ("open", "high", "low", "close", "vol", "amount", "up_limit", "down_limit"))
        listed = (row.listed.eq(True) & row.ordinary_share.eq(True)).to_numpy(bool)
        session = row.suspend_state
        quoted = listed & session.isin(["no_event", "resumption"]).to_numpy() & (c > 0) & (qty > 0)
        band = row.limit_state.eq("native").to_numpy() & (down > 0) & (up >= down)
        unlimited = (row.limit_state.eq("unrestricted") & row.limit_evidence.isin(["ipo_first_five", "winddown_first"])).to_numpy()
        sealed = quoted & band & (c >= up)
        buy = quoted & ((band & (c < up)) | unlimited)
        halt = listed & session.eq("full_day").to_numpy()
        release = buy & (i - last_hit <= 5)
        buy_run = np.where(buy, buy_run + 1, 0)
        recent_amounts.append(np.where(listed & (amount > 0), amount, np.nan))
        amounts = np.stack(recent_amounts)
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="All-NaN slice encountered")
            liquidity = np.nanmedian(amounts, axis=0)
        liquidity[np.isfinite(amounts).sum(axis=0) < 15] = np.nan
        if day in funded:
            conditions = (streak == 1, streak >= 2, locked, (h > low) & (c > o) & (c >= low + .75 * (h-low)),
                          (amount > 0) & (amount < hit_amount))
            counters.update(seals=int(sealed.sum()), consecutive_seals=int((sealed & (last_hit == i-1)).sum()),
                            released=int(release.sum()), halted_after_seal=int((halt & (i-last_hit<=5)).sum()),
                            unknown_after_seal=int((~(sealed | buy | halt) & (i-last_hit<=5)).sum()))
            for label, mask in (("consecutive_seal", sealed & (last_hit == i-1)), ("release", release),
                                ("full_halt_after_seal", halt & (i-last_hit<=5)),
                                ("unknown_after_seal", ~(sealed | buy | halt) & (i-last_hit<=5))):
                ids = np.flatnonzero(mask)
                if len(ids) and label not in examples:
                    j = ids[0]
                    examples[label] = dict(day=day, code=codes[j], anchor=calendar[last_hit[j]],
                        close=row.close.iloc[j] if np.isfinite(c[j]) else None, upper=up[j] if np.isfinite(up[j]) else None,
                        suspend_state=str(session.iloc[j]), native=str(row.limit_state.iloc[j]))
            for e, rule in zip(IDS, conditions, strict=True):
                if e not in tranches:
                    continue
                active = tranches[e]
                while active and active[0][0] <= i - 5:
                    active.popleft()
                legal = release & rule & np.isfinite(liquidity)
                counters[e + "_raw_events"] += int(legal.sum())
                legal[[a for _, a, _ in active]] = False
                pick = unique_best(legal, liquidity, maximize=True)
                if pick is not None:
                    peers = (buy_run >= 6) & (exchange == exchange[pick])
                    peers[[m for _, _, m in active]] = False
                    match = unique_best(peers, abs(np.log(liquidity) - np.log(liquidity[pick])))
                    if match is not None:
                        active.append((i, pick, match))
                        selections.append(dict(day=day, definition=e, event=codes[pick], control=codes[match],
                            anchor=calendar[last_hit[pick]], streak=int(streak[pick]), one_price=bool(locked[pick]),
                            close=c[pick], upper=up[pick] if np.isfinite(up[pick]) else None,
                            event_liquidity=liquidity[pick], control_liquidity=liquidity[match]))
                grids[e][day] = {codes[a]: .2 for _, a, _ in active}
                grids["M" + e[1:]][day] = {codes[m]: .2 for _, _, m in active}
        adjacent = last_hit == i - 1
        streak[sealed] = np.where(adjacent[sealed], streak[sealed]+1, 1)
        locked[sealed] = low[sealed] == up[sealed]
        hit_amount[sealed] = amount[sealed]
        last_hit[sealed] = i
        last_hit[~(sealed | halt)] = -100
    return grids, selections, dict(counts=counters, examples=examples)


def main():
    started = now()
    freeze = json.loads((REPORT / "freeze.json").read_bytes())
    refs = freeze["sources"]
    inputs = {k: json.loads(checked(OUTPUT / ("r106a-" + name + ".json"), refs[k]).read_bytes())
              for k, name in (("strategy", "strategy"), ("market", "market"), ("grids", "grids"))}
    codes = inputs["strategy"]["universe"]
    full = inputs["market"]["sessions"]
    assert len(set(codes)) == len(codes) == 1704 and len(full) == 1699
    halts = json.loads(checked(OUTPUT / HALTS, HALTS).read_bytes())
    assert halts["source_sha256"] == STOCK
    rulings = [r for r in halts["halt_intervals"] if r["adjudication_status"]=="resolved" and r["proven_full_session_halt"]]
    assert all(r["known_at"] <= r["start_date"] <= r["end_date"] for r in rulings)
    with ZipFile(checked(OUTPUT / STOCK, STOCK)) as packet:
        assert set(codes) <= main_directory(packet).keys()
        calendar = pd.to_datetime(pd.read_parquet(BytesIO(packet.read("pool_width.parquet"))).trade_date).dt.strftime("%Y-%m-%d").tolist()
        idx = calendar.index(full[0])
        assert calendar[idx:idx+len(full)] == full
        sessions = calendar[idx-64:idx] + full[:-1]
        funded = set(full[:-1])
        grids, entries, states = generate(observations(packet, sessions, codes, rulings), codes, funded)
        prefix = sessions[:64+116]
        early, _, _ = generate(observations(packet, prefix, codes, rulings), codes, funded)
        assert all(early[k] == {d: g for d,g in grid.items() if d <= prefix[-1]} for k,grid in grids.items())
    base = inputs["grids"]["base"]
    roles = list(grids)
    diffs = {a + "_" + b: sum(grids[a][day] != grids[b][day] for day in full[:-1])
             for i, a in enumerate(roles) for b in roles[i+1:]}
    assert all(diffs.values())
    counts = {e: sum(x["definition"] == e for x in entries) for e in IDS}
    for e in IDS:
        assert all(len(g) == len(grids["M" + e[1:]][d]) and len(g) <= 5 for d,g in grids[e].items())
    result = dict(calendar=full, universe=codes, grids={**grids, "base":base})
    refs = {}
    for name, value in (("v1-targets", result), ("v1-events", entries), ("v1-state-audit", states)):
        path = OUTPUT / (name + ".json")
        save(path, value)
        refs[name] = archive(path)
    metadata = dict(started=started, finished=now(), source_script=archive(Path(__file__)),
        design=freeze["design"], definitions=freeze["definitions"], refs=refs, entry_counts=counts, pairwise=diffs,
        prefix_through=prefix[-1], funded_sessions=len(full), decision_closes=len(full)-1,
        grid_hashes={k:digest(v) for k,v in result["grids"].items()}, **states)
    save(REPORT / "target-ref.json", metadata)
    print(archive(REPORT / "target-ref.json"))


if __name__ == "__main__":
    main()
