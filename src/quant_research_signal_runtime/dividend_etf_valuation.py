"""Post-trade ETF premium diagnostics from unadjusted closes and published unit NAV."""
import argparse
import json
from pathlib import Path

import pandas as pd

from quant_research.core.experiment import canonical_hash
from quant_research_observatory.refresh_evidence import _provider_query
from .dividend_sources import digest, fetch, persist


def premium_summary(positions, valuations):
    matched = positions.merge(valuations, on=["ts_code", "trade_date"], how="left", validate="many_to_one")
    good = matched.unit_nav.gt(0) & matched.close.gt(0) & matched.volume.gt(0)
    complete = good.groupby(matched.trade_date).all()
    sample = matched.loc[good & matched.trade_date.isin(complete.index[complete])].copy()
    sample["weighted"] = (sample.close / sample.unit_nav - 1) * sample.market_value
    days = sample.groupby("trade_date")[["weighted", "market_value"]].sum()
    rates = days.weighted / days.market_value
    return {"held_fund_days": len(matched), "matched_fund_days": int(good.sum()),
            "days_with_funds": len(complete), "fully_matched_days": len(rates),
            **{key: float(rates.quantile(q)) if len(rates) else None
               for key, q in (("p05", .05), ("median", .5), ("p95", .95))}}


def inspect(root, release, token_file, *, signed=None):
    if signed is None and (root / "final-audit/current-service.json").is_file():
        from .dividend_service_results import PREDECESSOR, current_signed
        signed = current_signed(root)
        if release not in (PREDECESSOR, canonical_hash(signed.release)):
            raise ValueError("Unknown dividend account revision")
        release = canonical_hash(signed.release)
    account = root / "accounts" / release
    manifest = root / "prepared/manifest.json"
    identity = signed.release if signed else json.loads((account / "release.json").read_text("utf-8"))
    if canonical_hash(identity) != release or identity["sources"]["packet"] != digest(manifest):
        raise ValueError("ETF diagnostics and frozen account sources differ")
    packet = json.loads(manifest.read_text("utf-8"))
    cutoff = pd.Timestamp(packet["cutoff"]).strftime("%Y%m%d")
    destination = root / "final-audit" / "etf-valuation" / release
    destination.mkdir(parents=True, exist_ok=True)
    nav_root = destination.parent / ("unit-nav-through-" + cutoff)
    nav_root.mkdir(exist_ok=True)
    receipts, books, sources = {}, {}, {}
    for role in ("base", "DIV04", "DIV05"):
        path = account / role / "normal/continuous"
        if signed:
            receipt, get_path, receipt_sha = signed.account(role, "normal", "continuous")
            positions_path = get_path("positions.parquet")
        else:
            receipt = json.loads((path / "receipt.json").read_text("utf-8"))
            positions_path = path / "positions.parquet"
            receipt_sha = digest(path / "receipt.json")
        if (receipt.get("audit", {}).get("status") != "passed" or
                digest(positions_path) != receipt["files"]["positions.parquet"]):
            raise ValueError("ETF diagnostics require verified positions for " + role)
        frame = pd.read_parquet(positions_path)
        books[role] = frame.loc[frame.position_after.gt(0) & ~frame.ts_code.isin(packet["stocks"]),
                                ["trade_date", "ts_code", "market_value"]]
        receipts[role] = receipt_sha
    query = None
    prices = []
    for code in sorted(set(pd.concat(books.values()).ts_code)):
        quote_file = root / "input/quotes_verified" / (code + ".parquet")
        if digest(quote_file) != packet["files"][quote_file.relative_to(root).as_posix()]:
            raise ValueError("quote source differs from frozen account " + code)
        close = pd.read_parquet(quote_file)[["ts_code", "trade_date", "close", "volume"]]
        close["trade_date"] = pd.to_datetime(close.trade_date)
        path = nav_root / (code + ".parquet")
        if not path.exists():
            query = query or _provider_query(token_file)
            parts = [fetch(query, "fund_nav", ts_code=code, market="E", start_date=f"{year}0101",
                           end_date=min(f"{year}1231", cutoff), fields="ts_code,ann_date,nav_date,unit_nav")
                     for year in range(2020, int(cutoff[:4]) + 1)]
            supplied = [part for part in parts if len(part)]
            persist(path, pd.concat(supplied, ignore_index=True) if supplied else parts[0])
        sources[code] = digest(path)
        nav = pd.read_parquet(path)
        if len(nav) and set(nav.ts_code) != {code}:
            raise ValueError("wrong fund in unit NAV source " + code)
        nav = nav.loc[nav.ann_date.le(cutoff)].copy()
        nav["trade_date"] = pd.to_datetime(nav.nav_date)
        grouped = nav.groupby(["ts_code", "trade_date"]).unit_nav
        values = grouped.first().where(grouped.nunique() == 1).rename("unit_nav")
        prices.append(close.join(values, on=["ts_code", "trade_date"]))
    valuations = pd.concat(prices, ignore_index=True)
    summary = {"release": release, "source": "fund_nav, raw market close",
               "receipt_sha256": receipts, "unit_nav_directory": nav_root.name, "unit_nav_files": sources,
               "roles": {role: premium_summary(book, valuations) for role, book in books.items()}}
    (destination / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("release")
    parser.add_argument("--token-file", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.root, args.release, args.token_file)["roles"], ensure_ascii=False))
