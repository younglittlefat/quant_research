"""Explicit read-only legacy bridge to self-contained new-project snapshots.

Invoke with the legacy Python from the legacy checkout. No old result is written.
Snapshots are copied with original references; strategy returns are never computed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parents[1]
ROOT = PROJECT / "artifacts/snapshots"
AER = Path("D:/bt_shared_data/agent_reviews/aer194-broad/20260909/backtest_ready_v1")
EMN = Path("D:/bt_shared_data/research_cache/equity_market_neutral/emn52_data_native_v2")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for part in iter(lambda: stream.read(1024*1024), b""):
            h.update(part)
    return h.hexdigest()


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def load_frame(path):
    path = Path(path)
    return pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_pickle(path)


def copy_ref(name, frame_path, source_ref, entries, folder):
    source = Path(frame_path)
    frame = load_frame(source)
    target = folder / (name + ".parquet")
    frame.to_parquet(target, index=False)
    entries[name] = {"file": target.name, "sha256": sha(target), "rows": len(frame), "columns": list(frame),
                     "source_file": str(source), "source_sha256": sha(source), "source_reference": source_ref}
    pd.testing.assert_frame_equal(frame.reset_index(drop=True), pd.read_parquet(target).reset_index(drop=True))
    print(json.dumps({"exported": name, "rows": len(frame), "columns": len(frame.columns)}), flush=True)
    return frame


def aer():
    folder = ROOT / "etf"
    folder.mkdir(parents=True, exist_ok=True)
    entries = {}
    for name in ("etf_quotes", "base_quotes", "base_targets", "shares", "shibor", "treasury", "margin", "valuation", "global_index", "fx", "pmi_initial"):
        ref = read(AER / "panels" / (name+".json"))
        copy_ref(name, ref["cache_info"]["data_path"], ref, entries, folder)
    for sub in ("actions", "base"):
        for name in ("cash_events.json", "share_actions.json"):
            source = AER / sub / name
            target = folder / (sub + "_" + name)
            shutil.copy2(source, target)
            entries[target.stem] = {"file": target.name, "sha256": sha(target), "source_file": str(source), "source_sha256": sha(source)}
    for source, name in ((AER/"actions/post_split_dividend_basis.json", "post_split_dividend_basis.json"),
                         (AER/"universe/selection.json", "universe_selection.json"),
                         (AER/"audit/panel_readback.json", "legacy_panel_readback.json")):
        shutil.copy2(source, folder/name)
        entries[Path(name).stem] = {"file": name, "sha256": sha(folder/name), "source_file": str(source), "source_sha256": sha(source)}
    save(folder/"manifest.json", {"schema": "quant_snapshot.v1", "domain": "etf", "entries": entries,
         "limitations": ["current provider historical vintage; archived issuer corrections retained", "PIT universe and availability fields must be applied by consumers"]})


def emn():
    folder = ROOT / "stocks"
    folder.mkdir(parents=True, exist_ok=True)
    entries = {}
    ref = read(EMN/"features_ref.json")
    features = copy_ref("formation_features", ref["cache_info"]["data_path"], ref, entries, folder)
    refs = read(EMN/"execution_source_snapshots.json")
    ranked = []
    for key, ref in refs.items():
        info = ref.get("cache_info", {})
        p = Path(info.get("data_path", ""))
        if not p.is_file():
            continue
        scope = ref.get("scope", ref.get("request_payload", {}))
        ranked.append((int(info.get("row_count", ref.get("rows", 0))), key, ref))
    _, _, best = max(ranked)
    quotes = copy_ref("quotes", best["cache_info"]["data_path"], best, entries, folder)
    sources = read(EMN/"source_snapshots.json")
    for name in ("dividend", "income", "income_versions", "income_supplement", "balance", "cashflow", "margin", "industry", "basic", "namechange"):
        if name not in sources:
            continue
        ref = sources[name]
        copy_ref(name, ref["cache_info"]["data_path"], ref, entries, folder)
    save(folder/"manifest.json", {"schema": "quant_snapshot.v1", "domain": "stocks", "entries": entries,
         "formation_instruments": features.ts_code.nunique(), "quote_instruments": quotes.ts_code.nunique(),
         "limitations": ["legacy EMN PIT mainboard upper70pct float-cap formation membership", "financial provider vintage is not a first-disclosure archive", "quote coverage must be checked against new target scope"]})


def fire():
    from scripts.research.bank_fire_cashflow import fire_iter39_market as old
    folder = ROOT / "fire"
    folder.mkdir(parents=True, exist_ok=True)
    # Market initialization emits diagnostic records: redirect them into this
    # project before invoking it, keeping the old published pack immutable.
    old.save = lambda name, value: save(folder/"legacy_export_receipts"/name, value)
    market = old.Market()
    np.savez_compressed(folder/"quotes.npz", **market.arrays)
    market.base.to_parquet(folder/"base_targets.parquet", index=False)
    actions = [{k: v for k, v in e.items()} for e in market.actions]
    save(folder/"market.json", {"calendar": [str(d.date()) for d in market.calendar], "codes": market.codes,
         "stocks": sorted(market.stocks), "funds": sorted(market.funds), "actions": actions,
         "action_issues": market.action_issues,
         "suspensions": [[str(d.date()), c] for d, c in sorted(market.suspensions)],
         "pauses": market.pauses, "delisted": market.delisted,
         "legacy_input_catalog_sha256": market.input_catalog_sha256})
    entries = {p.name: {"file": p.name, "sha256": sha(p)} for p in folder.iterdir() if p.is_file()}
    save(folder/"manifest.json", {"schema": "quant_snapshot.v1", "domain": "fire", "entries": entries,
         "source_run": "20260909_fire_iter39_seven_formal", "limitations": ["current-vintage raw quotes, native dividend events and issuer adjudications", "personal expenses are not included; standardized research withdrawal scenarios only"]})
    print(json.dumps({"exported": "fire_market", "sessions": len(market.calendar), "codes": len(market.codes), "actions": len(actions)}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("domain", choices=["etf", "stocks", "fire"])
    args = parser.parse_args()
    started = time.perf_counter()
    {"etf": aer, "stocks": emn, "fire": fire}[args.domain]()
    print(json.dumps({"finished": args.domain, "elapsed_seconds": time.perf_counter()-started}), flush=True)
