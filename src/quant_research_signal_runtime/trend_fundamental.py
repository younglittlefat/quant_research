"""Retain the minimal I24-A03 denominator sources with explicit SQL injection."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research_signals import trend_fundamental as signal


def reference(path):
    path = Path(path).resolve()
    return {"path": str(path), "sha256": file_hash(path), "bytes": path.stat().st_size}


def denominator_matrices(raw, calendar, symbols):
    """Preserve the original inner-join grid and float32 denominator storage."""
    frame = raw.copy()
    frame["trade_date"] = pd.to_datetime(frame.trade_date.astype(str).str.replace("-", "").str[:8],
                                          format="%Y%m%d", errors="coerce")
    frame = frame.dropna(subset=["trade_date", "ts_code"])
    require(not frame.duplicated(["trade_date", "ts_code"]).any(), "duplicate denominator source rows")
    for field in ("total_mv", "total_share", "pe_ttm", "ps_ttm"):
        frame[field] = pd.to_numeric(frame[field], errors="coerce")
    implied = frame.total_mv.div(frame.total_share.where(frame.total_share.gt(0.)))
    frame["earnings"] = implied.div(frame.pe_ttm.where(frame.pe_ttm.gt(0.))).astype(np.float32)
    frame["sales"] = implied.div(frame.ps_ttm.where(frame.ps_ttm.gt(0.))).astype(np.float32)
    return {key: frame.pivot(index="trade_date", columns="ts_code", values=key)
            .reindex(index=calendar, columns=symbols).astype(np.float32)
            for key in ("earnings", "sales")}


def weight_matrices(raw, calendar):
    """Use complete snapshots on trading sessions and the original one-day lag."""
    frame = raw.copy()
    frame["trade_date"] = pd.to_datetime(frame.trade_date.astype(str).str.replace("-", "").str[:8],
                                          format="%Y%m%d", errors="coerce")
    frame["weight"] = pd.to_numeric(frame.weight, errors="coerce")
    frame = frame.dropna(subset=["index_code", "con_code", "trade_date", "weight"])
    snapshots = frame.groupby(["index_code", "trade_date"], as_index=False).agg(
        constituent_count=("con_code", "nunique"), total_weight=("weight", "sum"))
    valid = snapshots.constituent_count.ge(50) & snapshots.total_weight.between(95., 105.)
    complete = frame.merge(snapshots.loc[valid, ["index_code", "trade_date"]],
                           on=["index_code", "trade_date"], validate="many_to_one")
    symbols = sorted(complete.con_code.unique())
    matrices = {}
    for code in signal.INDEX_CODES:
        part = complete.loc[complete.index_code.eq(code)]
        require(not part.empty, "index has no complete weight snapshot", index=code)
        pivot = part.pivot_table(index="trade_date", columns="con_code", values="weight", aggfunc="last").fillna(0.)
        pivot = pivot.reindex(columns=symbols, fill_value=0.)/100.
        matrices[code] = pivot.reindex(calendar).ffill().shift(1).fillna(0.).astype(np.float32)
    return matrices, snapshots, symbols


def retain_sources(query, destination, *, end):
    """Freeze retained DB versions without source-readiness or PIT assertions."""
    root = Path(destination)
    require(not root.exists(), "fundamental source destination already exists")
    start, end = "20170101", pd.Timestamp(end).strftime("%Y%m%d")
    slots = ",".join(["%s"]*len(signal.INDEX_CODES))
    definitions = {
        "calendar": ("SELECT trade_date FROM instrument_daily WHERE ts_code='510300.SH' AND trade_date BETWEEN %s AND %s ORDER BY trade_date", (start, end)),
        "weights": (f"SELECT index_code,con_code,trade_date,weight FROM index_weight WHERE index_code IN ({slots}) AND trade_date BETWEEN %s AND %s ORDER BY index_code,trade_date,con_code", (*signal.INDEX_CODES, start, end)),
        }
    root.mkdir(parents=True)
    manifest = {"schema": "trend_earnings_acceleration_sources_v1", "start": start, "end": end,
                "visibility": "retained_database_versions_not_first_publications", "tables": {}}
    for name, (sql, params) in definitions.items():
        frame = query(sql, params)
        require(isinstance(frame, pd.DataFrame) and not frame.empty, "fundamental source empty", table=name)
        path = root/(name+".parquet")
        frame.to_parquet(path, index=False)
        manifest["tables"][name] = {"ref": reference(path), "rows": len(frame),
                                     "sql": sql, "parameters": list(params)}
        write_json(root/"manifest.partial.json", manifest)
    sql = f"SELECT DISTINCT b.trade_date,b.ts_code,b.total_mv,b.total_share,b.pe_ttm,b.ps_ttm FROM stock_daily_basic b JOIN (SELECT DISTINCT con_code FROM index_weight WHERE index_code IN ({slots})) c ON c.con_code=b.ts_code JOIN instrument_daily d ON d.ts_code=b.ts_code AND d.trade_date=b.trade_date WHERE b.trade_date BETWEEN %s AND %s ORDER BY b.trade_date,b.ts_code"
    parts = []
    for year in range(2017, int(end[:4])+1):
        params = (*signal.INDEX_CODES, f"{year}0101", min(f"{year}1231", end))
        frame = query(sql, params)
        require(isinstance(frame, pd.DataFrame) and not frame.empty, "fundamental denominator year empty", year=year)
        path = root/f"denominators-{year}.parquet"
        frame.to_parquet(path, index=False)
        parts.append({"ref": reference(path), "rows": len(frame), "sql": sql, "parameters": list(params)})
        manifest["tables"]["denominators"] = {"parts": parts, "rows": sum(p["rows"] for p in parts)}
        write_json(root/"manifest.partial.json", manifest)
    write_json(root/"manifest.json", manifest)
    return reference(root/"manifest.json")


def generate_states(source_ref, *, workspace=None):
    """Compute candidate/sign/identity/type/20-session-lag state diagnostics."""
    workspace = Path(workspace or Path.cwd())
    manifest = json.loads(verify_ref(source_ref, workspace).read_bytes())
    require(manifest.get("schema") == "trend_earnings_acceleration_sources_v1", "fundamental source schema differs")
    raw = {name: pd.read_parquet(verify_ref(entry["ref"], workspace))
           for name, entry in manifest["tables"].items() if name != "denominators"}
    calendar = pd.DatetimeIndex(pd.to_datetime(raw["calendar"].trade_date.astype(str), format="%Y%m%d"))
    require(calendar.is_unique and calendar.is_monotonic_increasing, "invalid fundamental calendar")
    weights, snapshots, symbols = weight_matrices(raw["weights"], calendar)
    matrices = {name: pd.DataFrame(np.nan, index=calendar, columns=symbols, dtype=np.float32)
                for name in ("earnings", "sales")}
    entry = manifest["tables"]["denominators"]
    observed_dates = set()
    for part in entry.get("parts", [entry]):
        source = pd.read_parquet(verify_ref(part["ref"], workspace))
        dates = pd.DatetimeIndex(pd.to_datetime(source.trade_date.astype(str), format="%Y%m%d").unique())
        observed_dates.update(dates)
        dates = calendar.intersection(dates)
        prepared = denominator_matrices(source, dates, symbols)
        for name in matrices:
            current = matrices[name].loc[dates].to_numpy(copy=True)
            incoming = prepared[name].to_numpy()
            np.copyto(current, incoming, where=~np.isnan(incoming))
            matrices[name].loc[dates] = current
    require(set(calendar) <= observed_dates, "whole denominator source sessions missing")
    fields = signal.growth_signals(matrices["earnings"], matrices["sales"])
    states = pd.DataFrame(index=calendar)
    panels = {}
    winsor_eligibility = sum(weights.values()).gt(0.)
    for mutation in ("original", "identity", "type"):
        panels[mutation] = signal.acceleration_panel(fields, weights, mutation=mutation,
                                                     winsor_eligibility=winsor_eligibility)
        states[mutation] = signal.acceleration_state(panels[mutation])
    states["sign"] = 1.-states.original
    states["lag20"] = states.original.shift(20)
    return states, {"panels": panels, "snapshots": snapshots, "symbols": symbols,
                    "source_ref": source_ref, "visibility": manifest["visibility"],
                    "winsor_policy": {"rule": "lagged_pit_index_member_union",
                                       "weights_ref": manifest["tables"]["weights"]["ref"]}}


def retain_parent_sources(query, destination, *, end, symbols, event_universe_ref):
    """Retain the original I09-A01 minimal event/price/membership closure."""
    root, workspace = Path(destination), Path.cwd()
    require(not root.exists(), "parent source destination already exists")
    universe = json.loads(verify_ref(event_universe_ref, workspace).read_bytes())["codes"]
    end = pd.Timestamp(end).strftime("%Y%m%d")
    pool_slots = ",".join(["%s"]*len(symbols))
    stock_slots = ",".join(["%s"]*len(universe))
    basic_sql = f"SELECT ts_code,tracking_index,list_date FROM instrument_basic WHERE ts_code IN ({pool_slots})"
    basic = query(basic_sql, tuple(symbols))
    mapping = basic.loc[basic.tracking_index.fillna("").str.endswith((".SH", ".SZ", ".CSI"))
                        & ~basic.tracking_index.fillna("").str.contains("931454|931574", regex=True)]
    index_by_etf = dict(zip(mapping.ts_code, mapping.tracking_index))
    indices = sorted(set(index_by_etf.values()))
    index_slots = ",".join(["%s"]*len(indices))
    benchmarks = sorted(set(indices).union(symbols))
    benchmark_slots = ",".join(["%s"]*len(benchmarks))
    definitions = {
        "calendar": ("SELECT trade_date FROM instrument_daily WHERE ts_code='159901.SZ' AND data_type='etf' AND trade_date BETWEEN '20171213' AND %s ORDER BY trade_date", (end,)),
        "weights": (f"SELECT index_code,con_code,trade_date,weight FROM index_weight WHERE index_code IN ({index_slots}) AND trade_date<%s ORDER BY index_code,trade_date,con_code", (*indices, end)),
        "events": ("SELECT ts_code,trade_date,discount FROM research_adaptive_etf_iter138_block_trade_event WHERE trade_date BETWEEN '20171213' AND %s ORDER BY trade_date,ts_code,event_key", (end,)),
        "stock_prices": (f"SELECT ts_code,trade_date,close_price,adj_factor,pre_close FROM instrument_daily WHERE data_type='stock' AND ts_code IN ({stock_slots}) AND trade_date BETWEEN '20171213' AND %s ORDER BY trade_date,ts_code", (*universe, end)),
        "benchmarks": (f"SELECT ts_code,trade_date,close_price FROM instrument_daily WHERE data_type IN ('index','etf') AND ts_code IN ({benchmark_slots}) AND trade_date BETWEEN '20171213' AND %s ORDER BY trade_date,ts_code", (*benchmarks, end))}
    root.mkdir(parents=True)
    basic.to_parquet(root/"instrument_basic.parquet", index=False)
    manifest = {"schema": "trend_premium_absorption_parent_sources_v1", "end": end,
                "index_by_etf": index_by_etf, "symbols": symbols,
                "event_universe_ref": event_universe_ref, "tables": {
                    "basic": {"ref": reference(root/"instrument_basic.parquet"), "sql": basic_sql, "parameters": symbols}},
                "visibility": "retained_database_versions_not_first_publications"}
    for name, (sql, params) in definitions.items():
        frame = query(sql, params)
        require(isinstance(frame, pd.DataFrame) and not frame.empty, "parent source table empty", table=name)
        path = root/(name+".parquet")
        frame.to_parquet(path, index=False)
        manifest["tables"][name] = {"ref": reference(path), "rows": len(frame), "sql": sql, "parameters": list(params)}
        write_json(root/"manifest.partial.json", manifest)
    write_json(root/"manifest.json", manifest)
    return reference(root/"manifest.json")


def generate_parent_features(source_ref, block_tail_ref, formations, *, workspace=None):
    """Apply the retained original event-universe filter to an explicit new tail."""
    workspace = Path(workspace or Path.cwd())
    manifest = json.loads(verify_ref(source_ref, workspace).read_bytes())
    require(manifest.get("schema") == "trend_premium_absorption_parent_sources_v1", "parent source schema differs")
    raw = {name: pd.read_parquet(verify_ref(entry["ref"], workspace)) for name, entry in manifest["tables"].items()}
    universe = json.loads(verify_ref(manifest["event_universe_ref"], workspace).read_bytes())["codes"]
    tail = json.loads(verify_ref(block_tail_ref, workspace).read_bytes())
    require(tail.get("schema") == "legacy_hs300_event_tail_v1", "parent event tail schema differs")
    require([call["date"] for call in tail["calls"]] == tail["expected_dates"], "parent event tail sessions incomplete")
    parts = []
    for call in tail["calls"]:
        body = json.loads(verify_ref(call["ref"], workspace).read_bytes())
        require(body.get("code") == 0 and len(body["data"]["items"]) < 1000, "parent event response failed/truncated")
        frame = pd.DataFrame(body["data"]["items"], columns=body["data"]["fields"])
        parts.append(frame.loc[frame.ts_code.isin(universe), ["ts_code", "trade_date", "price"]])
    added = pd.concat(parts, ignore_index=True)
    prices = raw["stock_prices"].copy()
    prices["pre_close"] = pd.to_numeric(prices.pre_close, errors="coerce")
    added = added.merge(prices[["ts_code", "trade_date", "pre_close"]], on=["ts_code", "trade_date"], validate="many_to_one", how="left")
    require(added.pre_close.gt(0.).all(), "parent event tail lacks observed pre-close")
    added["discount"] = pd.to_numeric(added.price, errors="coerce")/added.pre_close-1.
    events = pd.concat([raw["events"], added[["ts_code", "trade_date", "discount"]]], ignore_index=True)
    for frame in (events, prices, raw["weights"], raw["benchmarks"], raw["calendar"]):
        frame["trade_date"] = pd.to_datetime(frame.trade_date.astype(str), format="%Y%m%d")
    events["discount"] = pd.to_numeric(events.discount, errors="coerce")
    for field in ("close_price", "adj_factor"):
        prices[field] = pd.to_numeric(prices[field], errors="coerce")
    prices["adjusted"] = prices.close_price*prices.adj_factor.fillna(1.)
    stock = prices.pivot(index="trade_date", columns="ts_code", values="adjusted")
    benchmarks = raw["benchmarks"].copy()
    benchmarks["close_price"] = pd.to_numeric(benchmarks.close_price, errors="coerce")
    require(not benchmarks.duplicated(["trade_date", "ts_code"]).any(), "parent benchmark identity duplicates")
    index_close = benchmarks.pivot(index="trade_date", columns="ts_code", values="close_price")
    raw["weights"]["weight"] = pd.to_numeric(raw["weights"].weight, errors="coerce")
    calendar = pd.DatetimeIndex(raw["calendar"].trade_date)
    result = signal.premium_absorption_features(events, raw["weights"], stock, index_close, calendar,
                                                 formations, manifest["index_by_etf"])
    return result, {"source_ref": source_ref, "block_tail_ref": block_tail_ref,
                    "event_rows": len(events), "added_events": len(added), "calendar_end": str(calendar[-1].date())}


def extend_parent_benchmarks(source_ref, additions, *, source_refs, destination, workspace=None):
    workspace, root = Path(workspace or Path.cwd()), Path(destination)
    require(not root.exists(), "parent benchmark extension destination exists")
    manifest = json.loads(verify_ref(source_ref, workspace).read_bytes())
    original = pd.read_parquet(verify_ref(manifest["tables"]["benchmarks"]["ref"], workspace))
    latest = original.groupby("ts_code").trade_date.max()
    require(not additions.duplicated(["ts_code", "trade_date"]).any(), "duplicate benchmark tail")
    require(additions.ts_code.isin(latest.index).all()
            and additions.trade_date.gt(additions.ts_code.map(latest)).all(),
            "benchmark extension revises history or adds a new benchmark")
    require(pd.to_numeric(additions.close_price, errors="coerce").gt(0.).all(), "invalid benchmark tail close")
    for ref in source_refs:
        verify_ref(ref, workspace)
    original["close_price"] = pd.to_numeric(original.close_price, errors="coerce").astype(float)
    additions = additions.copy()
    additions["close_price"] = pd.to_numeric(additions.close_price, errors="coerce").astype(float)
    root.mkdir(parents=True)
    combined = pd.concat([original, additions[original.columns]], ignore_index=True)
    combined.to_parquet(root/"benchmarks.parquet", index=False)
    manifest["tables"]["benchmarks"] = {"ref": reference(root/"benchmarks.parquet"), "rows": len(combined),
        "parent_ref": manifest["tables"]["benchmarks"]["ref"], "extension_refs": source_refs}
    manifest["parent_source_ref"] = source_ref
    write_json(root/"manifest.json", manifest)
    return reference(root/"manifest.json")


def align_factor_scale(original, incoming, *, code, anchor_date):
    """Align an arbitrary factor scale from an observed same-day overlap only."""
    keys = ["ts_code", "trade_date"]
    old = original.loc[original.ts_code.eq(code), keys+["adj_factor"]].copy()
    new = incoming.loc[incoming.ts_code.eq(code), keys+["adj_factor"]].copy()
    overlap = old.merge(new, on=keys, suffixes=("_old", "_new"), validate="one_to_one")
    anchor = overlap.loc[overlap.trade_date.eq(anchor_date)]
    require(len(anchor) == 1, "factor scale needs one retained same-day anchor")
    old_anchor, fresh_anchor = float(anchor.adj_factor_old.iloc[0]), float(anchor.adj_factor_new.iloc[0])
    require(old_anchor > 0. and fresh_anchor > 0., "invalid factor-scale anchor")
    ratio = old_anchor/fresh_anchor
    require(all(float(row.adj_factor_old)/float(row.adj_factor_new) == ratio for row in overlap.itertuples()),
            "factor source versions have nonconstant overlap scale")
    result = incoming.copy()
    selected = result.ts_code.eq(code) & result.trade_date.gt(anchor_date)
    result.loc[selected, "adj_factor"] = pd.to_numeric(result.loc[selected, "adj_factor"], errors="coerce")*ratio
    return result, {"code": code, "anchor_date": anchor_date, "old_anchor": old_anchor,
                    "incoming_anchor": fresh_anchor, "ratio": ratio,
                    "aligned_anchor": fresh_anchor*ratio, "overlap_rows": len(overlap),
                    "affected_dates": sorted(result.loc[selected, "trade_date"].unique()),
                    "policy": "derived new tail only; retained original values and raw prices preserved"}


def apply_stock_tail(parent_ref, denominator_ref, tail_ref, destination, *, adjustment_scale=None, workspace=None):
    """Fill absent source keys only and retain every already observed DB value."""
    workspace, root = Path(workspace or Path.cwd()), Path(destination)
    require(not root.exists(), "stock-tail application destination exists")
    parent = json.loads(verify_ref(parent_ref, workspace).read_bytes())
    denominator = json.loads(verify_ref(denominator_ref, workspace).read_bytes())
    tail = json.loads(verify_ref(tail_ref, workspace).read_bytes())
    require(tail.get("schema") == "legacy_trend_stock_tail_v1", "stock tail schema differs")
    grouped = {api: [] for api in ("daily", "daily_basic", "adj_factor")}
    for call in tail["calls"]:
        body = json.loads(verify_ref(call["ref"], workspace).read_bytes())
        require(body.get("code") == 0 and 0 < len(body["data"]["items"]) < 6000, "stock response failed/truncated")
        grouped[call["api"]].append(pd.DataFrame(body["data"]["items"], columns=body["data"]["fields"]))
    require(all(len(parts) == len(tail["expected_dates"]) for parts in grouped.values()), "stock tail API/session coverage differs")
    tables = {api: pd.concat(parts, ignore_index=True) for api, parts in grouped.items()}
    keys = ["ts_code", "trade_date"]
    for name, frame in tables.items():
        require(not frame.duplicated(keys).any(), "duplicate stock response keys", table=name)
    observations = tables["daily"].merge(tables["adj_factor"], on=keys, how="left", validate="one_to_one")
    observations = observations.rename(columns={"close": "close_price"})
    universe = json.loads(verify_ref(parent["event_universe_ref"], workspace).read_bytes())["codes"]
    additions = observations.loc[observations.ts_code.isin(universe)].copy()
    require(additions.adj_factor.notna().all(), "parent tail adjustment factor missing")
    original = pd.read_parquet(verify_ref(parent["tables"]["stock_prices"]["ref"], workspace))
    reports = []
    scale_receipt = None
    if adjustment_scale is not None:
        decision = json.loads(verify_ref(adjustment_scale["declaration_ref"], workspace).read_bytes())
        require(decision["code"] == adjustment_scale["code"] and decision["anchor_date"] == adjustment_scale["anchor_date"],
                "factor-scale declaration differs")
        additions, scale_receipt = align_factor_scale(original, additions, code=adjustment_scale["code"],
                                                       anchor_date=adjustment_scale["anchor_date"])

    def absent_only(old, new, label):
        fields = [name for name in old.columns if name not in keys]
        old = old.copy()
        new = new[old.columns].copy()
        for name in fields:
            old[name] = pd.to_numeric(old[name], errors="coerce").astype(float)
            new[name] = pd.to_numeric(new[name], errors="coerce").astype(float)
        overlap = old.merge(new, on=keys, suffixes=("_old", "_new"), validate="one_to_one")
        differences = {name: int((~(overlap[name+"_old"].eq(overlap[name+"_new"])
                         | (overlap[name+"_old"].isna() & overlap[name+"_new"].isna()))).sum()) for name in fields}
        reports.append({"table": label, "overlap_rows": len(overlap), "different_rows": differences,
                        "policy": "existing retained values preserved"})
        existing = pd.MultiIndex.from_frame(old[keys])
        selected = ~pd.MultiIndex.from_frame(new[keys]).isin(existing)
        return old, new.loc[selected]

    old_prices, added_prices = absent_only(original, additions, "parent_stock_prices")
    root.mkdir(parents=True)
    combined = pd.concat([old_prices, added_prices], ignore_index=True)
    pd.testing.assert_frame_equal(combined.iloc[:len(old_prices)].reset_index(drop=True),
                                  old_prices.reset_index(drop=True), check_exact=True)
    combined.to_parquet(root/"parent-stock-prices.parquet", index=False)
    parent["tables"]["stock_prices"] = {"ref": reference(root/"parent-stock-prices.parquet"),
        "rows": len(combined), "parent_ref": parent["tables"]["stock_prices"]["ref"], "extension_ref": tail_ref}
    parent["parent_source_ref"] = parent_ref
    parent["adjustment_scale"] = {"declaration": adjustment_scale, "receipt": scale_receipt}
    write_json(root/"parent-manifest.json", parent)
    weights = pd.read_parquet(verify_ref(denominator["tables"]["weights"]["ref"], workspace))
    required = set(weights.con_code)
    daily_keys = observations[keys].drop_duplicates()
    new_basic = tables["daily_basic"].merge(daily_keys, on=keys, validate="one_to_one")
    new_basic = new_basic.loc[new_basic.ts_code.isin(required)]
    old_parts = denominator["tables"]["denominators"]["parts"]
    new_parts = []
    for part in old_parts:
        year = str(part["parameters"][-2])[:4]
        if year == "2026":
            old = pd.read_parquet(verify_ref(part["ref"], workspace))
            _, added_basic = absent_only(old, new_basic, "denominators")
            added_basic.to_parquet(root/"denominator-tail.parquet", index=False)
            new_parts.append({"ref": reference(root/"denominator-tail.parquet"), "rows": len(added_basic), "extension_ref": tail_ref})
    denominator["tables"]["denominators"]["parts"] = old_parts+new_parts
    denominator["tables"]["denominators"]["rows"] = sum(part["rows"] for part in old_parts+new_parts)
    denominator["parent_source_ref"] = denominator_ref
    write_json(root/"denominator-manifest.json", denominator)
    result = {"parent_ref": reference(root/"parent-manifest.json"),
        "denominator_ref": reference(root/"denominator-manifest.json"), "tail_ref": tail_ref,
        "overlap_checks": reports, "parent_added_rows": len(added_prices),
        "old_prefix_numeric_values_exact": True,
        "adjustment_scale": {"declaration": adjustment_scale, "receipt": scale_receipt},
        "denominator_added_rows": sum(part["rows"] for part in new_parts)}
    write_json(root/"application.json", result)
    return result


def extend_parent_weights(parent_ref, history_ref, destination, *, workspace=None):
    workspace, root = Path(workspace or Path.cwd()), Path(destination)
    require(not root.exists(), "parent weight extension destination exists")
    manifest = json.loads(verify_ref(parent_ref, workspace).read_bytes())
    captures = json.loads(verify_ref(history_ref, workspace).read_bytes())
    require(captures.get("schema") == "legacy_parent_weight_history_v1" and len(captures["calls"]) == 72,
            "parent weight history capture scope differs")
    parts = []
    for call in captures["calls"]:
        body = json.loads(verify_ref(call["ref"], workspace).read_bytes())
        require(body.get("code") == 0 and len(body["data"]["items"]) < 1000, "parent history response failed/truncated")
        parts.append(pd.DataFrame(body["data"]["items"], columns=body["data"]["fields"]))
    incoming = pd.concat(parts, ignore_index=True)
    keys = ["index_code", "con_code", "trade_date"]
    require(not incoming.duplicated(keys).any(), "duplicate incoming parent weight keys")
    old_ref = manifest["tables"]["weights"]["ref"]
    original = pd.read_parquet(verify_ref(old_ref, workspace))
    original["weight"] = pd.to_numeric(original.weight, errors="coerce").astype(float)
    incoming["weight"] = pd.to_numeric(incoming.weight, errors="coerce").astype(float)
    overlap = original.merge(incoming, on=keys, suffixes=("_old", "_new"), validate="one_to_one")
    added = incoming.loc[~pd.MultiIndex.from_frame(incoming[keys]).isin(pd.MultiIndex.from_frame(original[keys]))]
    combined = pd.concat([original, added[original.columns]], ignore_index=True)
    pd.testing.assert_frame_equal(combined.iloc[:len(original)].reset_index(drop=True), original.reset_index(drop=True), check_exact=True)
    before = original.groupby(["index_code", "trade_date"]).weight.sum()
    after = combined.groupby(["index_code", "trade_date"]).weight.sum()
    repaired = after.between(95., 105.) & ~before.reindex(after.index).between(95., 105.)
    root.mkdir(parents=True)
    combined.to_parquet(root/"weights.parquet", index=False)
    manifest["tables"]["weights"] = {"ref": reference(root/"weights.parquet"), "rows": len(combined),
                                       "parent_ref": old_ref, "history_ref": history_ref}
    manifest["parent_source_ref"] = parent_ref
    write_json(root/"manifest.json", manifest)
    receipt = {"parent_ref": reference(root/"manifest.json"), "history_ref": history_ref,
        "overlap_rows": len(overlap), "overlap_weight_differences": int(overlap.weight_old.ne(overlap.weight_new).sum()),
        "added_rows": len(added), "old_prefix_numeric_exact": True,
        "repaired_complete_snapshots": [{"index_code": code, "date": date, "weight_sum": float(after.loc[(code, date)])}
                                        for code, date in after.index[repaired]],
        "first_complete_dates": after.loc[after.between(95., 105.)].reset_index().groupby("index_code").trade_date.min().to_dict()}
    write_json(root/"extension.json", receipt)
    return receipt


def materialize_reconstruction(declaration, destination, *, workspace=None):
    """Prepare audited calculation inputs and the existing cohort execution views."""
    from quant_research_signal_runtime.trend_deployed import prepare_market
    workspace, root = Path(workspace or Path.cwd()), Path(destination)
    require(not root.exists(), "reconstruction destination already exists")
    execution = json.loads(verify_ref(declaration["execution_preparation_ref"], workspace).read_bytes())
    quotes = pd.read_parquet(verify_ref(execution["cohorts"]["continuous"]["references"]["quotes"], workspace))
    symbols = execution["symbols"]
    prepared = prepare_market(quotes, symbols)
    calendar = pd.DatetimeIndex(sorted(set().union(*(set(frame.index) for frame in prepared.frames.values()))))
    calendar = calendar[(calendar >= "2020-01-02") & (calendar <= "2026-11-13")]
    anchor = int(calendar.get_loc(pd.Timestamp("2020-08-14")))
    formations = calendar[(np.arange(len(calendar))-anchor) % 5 == 0][:-1]
    parent_manifest = json.loads(verify_ref(declaration["parent_source_ref"], workspace).read_bytes())
    parent_calendar = pd.read_parquet(verify_ref(parent_manifest["tables"]["calendar"]["ref"], workspace))
    history = pd.DatetimeIndex(pd.to_datetime(parent_calendar.trade_date.astype(str), format="%Y%m%d"))
    history = history[history < formations[0]][::-5][::-1]
    feature_formations = history.union(formations).sort_values()
    features, parent_receipt = generate_parent_features(declaration["parent_source_ref"],
        declaration["block_tail_ref"], feature_formations, workspace=workspace)
    states, state_receipt = generate_states(declaration["denominator_source_ref"], workspace=workspace)
    gaps = []
    require(states.index.max() == pd.Timestamp("2026-11-13"), "acceleration source cutoff differs")
    if not formations.isin(states.index).all():
        gaps.append({"reason": "acceleration formation sessions missing",
                     "dates": formations[~formations.isin(states.index)].strftime("%Y-%m-%d").tolist()})
    if states.reindex(formations).isna().any().any():
        missing = states.reindex(formations).isna().any(axis=1)
        gaps.append({"reason": "acceleration or required-control lookback unavailable",
                     "dates": formations[missing].strftime("%Y-%m-%d").tolist()})
    source_columns = ("open", "high", "low", "close", "volume", "amount", "raw_close")
    component_quotes = pd.concat([frame.loc[:, source_columns].rename_axis("trade_date").reset_index().assign(ts_code=symbol)
                                  for symbol, frame in prepared.frames.items()], ignore_index=True)
    closes = component_quotes.pivot(index="trade_date", columns="ts_code", values="raw_close").reindex(index=formations, columns=symbols)
    for symbol in parent_manifest["index_by_etf"]:
        own = features.loc[features.ts_code.eq(symbol)].set_index("formation_date")
        counts = own.premium_absorption20.rolling(52, min_periods=1).count().shift(1)
        active = closes[symbol].notna()
        missing = active & ~counts.reindex(formations).ge(26)
        if missing.any():
            gaps.append({"reason": "parent threshold/source lookback unavailable", "symbol": symbol,
                         "dates": formations[missing].strftime("%Y-%m-%d").tolist()})
    root.mkdir(parents=True)
    component_quotes.to_parquet(root/"component-quotes.parquet", index=False)
    features.to_parquet(root/"parent-features.parquet", index=False)
    states.rename_axis("trade_date").reset_index().to_parquet(root/"acceleration-states.parquet", index=False)
    config = json.loads(verify_ref(declaration["original_configuration_ref"], workspace).read_bytes())
    write_json(root/"comparable-config.json", config["input_snapshot"]["family_mix_config"])
    calculation_inputs = {name: reference(root/file) for name, file in (
        ("component_quotes", "component-quotes.parquet"), ("parent_features", "parent-features.parquet"),
        ("acceleration_states", "acceleration-states.parquet"), ("comparable_config", "comparable-config.json"))}
    manifest = {"schema": "trend_earnings_acceleration_reconstruction_v1",
        "identity": "I24-A03 causal executable reconstruction", "symbols": symbols,
        "source_gaps": gaps, "lookbacks_passed": not gaps, "lookbacks_checked": True,
        "formations": formations.strftime("%Y-%m-%d").tolist(),
        "phase_anchor": "2020-08-14", "phase_step": 5, "discarded_final_formation": "2026-11-10",
        "original_domain_extension": "2020-01-02 through 2020-08-13 and after 2025-12-01; fixed original phase, same parameters",
        "calculation_inputs": calculation_inputs, "source_declaration": declaration,
        "parent_receipt": parent_receipt, "state_source_ref": state_receipt["source_ref"],
        "winsor_policy": state_receipt["winsor_policy"],
        "limitations": ["retained source versions lack first-publication vintages",
                        "original HS300 event-source universe retained for the inherited parent proxy",
                        "parent event response calendar uses observed 159901.SZ dates",
                        "future next-open eligibility removed; same-day observed closes determine eligibility",
                        "winsor cross-section uses the lagged PIT four-index membership union; old end-window union retained only in the historical oracle",
                        "2020 prefix and post-2025 source domain extended at fixed original phase"],
        "code_refs": {name: reference(path) for name, path in (("runtime", __file__), ("signals", signal.__file__))}}
    write_json(root/"reconstruction.json", manifest)
    inputs = {"source_ref": reference(root/"reconstruction.json"), "source_gaps": gaps, "cohorts": {}}
    for name, cohort in execution["cohorts"].items():
        relevant = [gap for gap in gaps if any(cohort["window"]["start"] <= date <= cohort["window"]["end"]
                                                for date in gap["dates"])]
        inputs["cohorts"][name] = {**cohort, "references": {**cohort["references"], **calculation_inputs,
                                            "reconstruction": reference(root/"reconstruction.json")},
                                    "source_status": "gap" if relevant else "calculation_ready",
                                    "source_gaps": relevant}
    write_json(root/"cohort-inputs.json", inputs)
    return inputs


def provider_cohort_declarations(inputs_ref, definition, *, workspace=None):
    """Bind a Root-reviewed Experiment to the prepared public-provider views."""
    workspace = Path(workspace or Path.cwd())
    packet = json.loads(verify_ref(inputs_ref, workspace).read_bytes())
    manifest = json.loads(verify_ref(packet["source_ref"], workspace).read_bytes())
    require(manifest["winsor_policy"]["rule"] == "lagged_pit_index_member_union", "reconstruction winsor source is not causal")
    arms = {"candidate": "original", "control:direct_parent": "direct_parent", "control:sign": "sign",
            "control:identity": "identity", "control:type": "type", "control:lag20": "lag20"}
    result = {}
    for name, cohort in packet["cohorts"].items():
        if cohort["source_status"] != "calculation_ready":
            continue
        refs = cohort["references"]
        formats = {key: {"format": "parquet" if Path(ref["path"]).suffix == ".parquet" else "json"}
                   for key, ref in refs.items()}
        declarations = {}
        for role, arm in arms.items():
            declarations[role] = {"definition": definition,
                "mechanism": "quant_research_signals.trend_fundamental.allocation", "parameters": {"arm": arm},
                "preparation": "quant_research_signals.trend_fundamental.inputs",
                "preparation_parameters": {"symbols": manifest["symbols"], "assets": cohort["assets"],
                    "window": cohort["window"], "initial_cash": 100000.}, "roles": [arm],
                "clock": {"timezone": "Asia/Shanghai", "information_cutoff": "formation close, denominators and membership strict previous session",
                          "execution": "next raw open; original lane normal/cost/delay"},
                "limitations": manifest["limitations"]}
        result[name] = {"view": {"references": refs, "formats": formats, "limitations": manifest["limitations"]},
                        "specifications": declarations, "base_accounts": {}}
    return result


def adjudicate_parent_warmup(inputs_ref, decision_ref, destination, *, workspace=None):
    """Correct source-readiness classification while preserving calculated inputs."""
    workspace, root = Path(workspace or Path.cwd()), Path(destination)
    require(not root.exists(), "warmup adjudication destination exists")
    packet = json.loads(verify_ref(inputs_ref, workspace).read_bytes())
    source = json.loads(verify_ref(packet["source_ref"], workspace).read_bytes())
    decision = json.loads(verify_ref(decision_ref, workspace).read_bytes())
    approved = {(entry["symbol"], date) for entry in decision["warmups"] for date in entry["dates"]}
    for gap in source["source_gaps"]:
        require(gap["reason"] == "parent threshold/source lookback unavailable"
                and all((gap["symbol"], date) in approved for date in gap["dates"]),
                "warmup decision cannot resolve another source gap")
    source["prior_classification_ref"] = packet["source_ref"]
    source["warmup_decision_ref"] = decision_ref
    source["warmups"] = source["source_gaps"]
    source["source_gaps"] = []
    source["lookbacks_passed"] = True
    source["readiness_code_ref"] = reference(__file__)
    source["limitations"].append("the original NaN premium threshold disables new premium admission during inception warmup and retains the comparable Base rule")
    root.mkdir(parents=True)
    write_json(root/"reconstruction.json", source)
    packet["source_ref"] = reference(root/"reconstruction.json")
    packet["source_gaps"] = []
    for cohort in packet["cohorts"].values():
        cohort["source_status"] = "calculation_ready"
        cohort["source_gaps"] = []
        cohort["references"]["reconstruction"] = packet["source_ref"]
    write_json(root/"cohort-inputs.json", packet)
    return packet
