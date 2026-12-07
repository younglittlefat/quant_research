"""Build one formation panel from already frozen corporate, price and disclosure records."""
from collections import Counter
from pathlib import Path
import json

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.core.asof import asof
from quant_research.core.experiment import EvidenceError
from quant_research_signals.dividend_income import (covered_income, fund_income, mixed_income,
    persistent_income, same_sector_control, stock_slots)
from .dividend_market import capture_shares
from .dividend_sources import digest, eligible_funds, persist


ISSUER_REVISION_SHA = "e5cc13ac78c9c2679ce0751eb3162ac896750454695de6e6b9a841b7d72103d4"
LEADER_ISSUER_REVISION_SHA = "66205c759b9991547f19a7e34e90dfeaab4cdcc4dbabcea117d64f4036107bd3"


def issuer_revision(root):
    folder = root / "issuer_revision"
    if not folder.exists():
        return None
    rule = folder / "revision.json"
    if digest(rule) != ISSUER_REVISION_SHA:
        raise ValueError("unknown dividend issuer revision")
    revision = json.loads(rule.read_bytes())
    for evidence in (revision["issuer_notice"], revision["negative_control"]):
        if digest(folder / evidence["file"]) != evidence["sha256"]:
            raise ValueError("dividend issuer PDF differs from the frozen rule")
    return revision


def adjudicate_total_distribution(stock, revision):
    """Remove the documented 2022 included component from the economic view only."""
    common = revision["common_provider_fields"]
    same_event = stock.ts_code.eq(common["ts_code"]) & stock.ex_date.eq(common["ex_date"])
    rows = stock.loc[same_event]
    if len(rows) != 2:
        raise ValueError("expected exactly two provider implementation rows for the issuer ruling")
    for kind in ("retain_total_row", "exclude_included_component"):
        fields = common | revision[kind]
        matches = pd.Series(True, index=rows.index)
        for column, expected in fields.items():
            matches &= rows[column].isna() if expected is None else rows[column].eq(expected)
        if matches.sum() != 1:
            raise ValueError("issuer ruling does not match the frozen provider fields: " + kind)
        if kind == "exclude_included_component":
            excluded = matches.index[matches][0]
    return stock.drop(index=excluded)


def leader_issuer_revision(folder):
    if not folder.exists():
        return None
    rule = folder / "revision.json"
    if digest(rule) != LEADER_ISSUER_REVISION_SHA:
        raise ValueError("unknown dividend leader issuer revision")
    revision = json.loads(rule.read_bytes())
    for event in revision["events"]:
        path = folder / event["file"]
        if path.stat().st_size != event["bytes"] or digest(path) != event["sha256"]:
            raise ValueError("leader dividend issuer PDF differs from the frozen rule")
    return revision


def adjudicate_leader_distributions(stock, revision):
    """Retain one shareholder entitlement per reviewed issuer implementation."""
    aliases = ["end_date", "ann_date", "cash_div_tax"]
    replacements = []
    for event in revision["events"]:
        match = stock.ts_code.eq(event["ts_code"]) & stock.ex_date.eq(event["ex_date"])
        rows = stock.loc[match]
        if (rows.loc[:, aliases].sort_values(aliases).to_dict("records") != event["vendor_rows"]
                or not rows.record_date.eq(event["record_date"]).all()
                or not rows.pay_date.eq(event["pay_date"]).all()
                or not rows.imp_ann_date.eq(event["publication"]).all()
                or not rows[["stk_div", "stk_bo_rate", "stk_co_rate"]].fillna(0).eq(0).all().all()):
            raise ValueError(f"leader issuer rule differs from the retained rows: {event['ts_code']}")
        retained = rows.loc[rows.end_date.eq(event["retained_end_date"]) & rows.ann_date.eq(event["retained_ann_date"])].copy()
        if len(retained) != 1:
            raise ValueError(f"ambiguous retained leader issuer row: {event['ts_code']}")
        retained["cash_div_tax"] = float(event["cash_per_share"])
        retained["base_share"] = float(event["base_share_10k"])
        replacements.append(retained)
        stock = stock.loc[~match]
    return pd.concat([stock, *replacements], ignore_index=True)


def stack(folder):
    files = sorted(folder.glob("*.parquet"))
    if not files:
        raise FileNotFoundError(folder)
    frames = [pd.read_parquet(p) for p in files]
    return pd.concat([f for f in frames if len(f)], ignore_index=True)


def fund_registry():
    path = Path(__file__).parents[1] / "quant_research/data/dividend_income_etf_actions.json"
    return json.loads(path.read_text("utf-8"))


def apply_fund_notices(fund):
    registry = fund_registry()
    for correction in registry.get("provider_ex_date_corrections", []):
        obsolete = fund.ts_code.eq(correction["ts_code"]) & fund.ex_date.eq(correction["provider_ex_date"])
        fund = fund.loc[~obsolete]
    rows = []
    for notice in registry["cash_actions"] + registry["unresolved_cash_actions"]:
        row = {"ts_code": notice["ts_code"], "conflict": False, "share_ratio": 0.,
               "source_ref": notice["source_ref"], "cash_per_share": float(notice["cash_per_record_share"])}
        for key, source in (("record_date","record_date"), ("ex_date","ex_date"),
                            ("publication","announcement_date"), ("pay_date","pay_date")):
            row[key] = notice[source].replace("-", "") if notice[source] else None
        if notice.get("record_share_unit") == "post_split":
            split = [s for s in registry["share_actions"] if s["ts_code"] == row["ts_code"] and
                     s["record_date"] == notice["record_date"]]
            if len(split) != 1:
                raise ValueError("post-split cash lacks a matching conversion")
            row["cash_per_share"] *= float(split[0]["post_split_shares_per_old_share"])
        rows.append(row)
    notices = pd.DataFrame(rows)
    keys = ["ts_code", "ex_date"]
    if notices.duplicated(keys).any():
        raise ValueError("ambiguous fund notice identity")
    fund = fund.loc[~pd.MultiIndex.from_frame(fund[keys]).isin(pd.MultiIndex.from_frame(notices[keys]))]
    result = pd.concat([fund, notices], ignore_index=True)
    for split in registry["share_actions"]:
        ex = split["effective_date"].replace("-", "")
        mask = result.ts_code.eq(split["ts_code"]) & result.ex_date.eq(ex)
        ratio = float(split["post_split_shares_per_old_share"]) - 1.
        if mask.any():
            result.loc[mask, "share_ratio"] = ratio
        else:
            row = dict(ts_code=split["ts_code"], record_date=split["record_date"].replace("-", ""),
                       ex_date=ex, pay_date=ex, publication=split["announcement_date"].replace("-", ""),
                       cash_per_share=0., share_ratio=ratio, source_ref=split["source_ref"], conflict=False)
            result = pd.concat([result, pd.DataFrame([row])], ignore_index=True)
    return result


def normalize_events(root, *, leader_corrections=True):
    dates = set(pd.read_parquet(root / "calendar.parquet").cal_date)
    scanned = {d for path in (root / "stock_events").glob("*.json")
               for d in json.loads(path.read_text("utf-8"))}
    if dates != scanned:
        raise ValueError(f"incomplete historical distribution pages: {len(dates - scanned)}")
    stock = stack(root / "stock_events")
    stock = stock.loc[stock.div_proc.eq("实施")].copy()
    stock = stock[stock.ts_code.str.endswith((".SH", ".SZ"))]
    revision = issuer_revision(root)
    if revision:
        stock = adjudicate_total_distribution(stock, revision)
    leader_revision = leader_issuer_revision(root / "leader_issuer_revision") if leader_corrections else None
    if leader_revision:
        stock = adjudicate_leader_distributions(stock, leader_revision)
    notices_file = Path(__file__).parents[1] / "quant_research/data/dividend_income_stock_notices.json"
    for notice in json.loads(notices_file.read_text("utf-8"))["events"]:
        same = stock.ts_code.eq(notice["ts_code"]) & stock.ex_date.eq(notice["ex_date"]) & stock.end_date.eq(notice["end_date"])
        if not same.any():
            raise ValueError("stock adjudication did not match a retained event")
        for k in ("cash_div_tax","stk_div","stk_bo_rate","stk_co_rate","div_listdate","imp_ann_date"):
            stock.loc[same,k] = notice[k]
    economic_key = ["ts_code", "end_date", "record_date", "ex_date"]
    key = [*economic_key, "imp_ann_date"]
    fields = ["cash_div_tax", "stk_div", "stk_bo_rate", "stk_co_rate", "pay_date",
              "div_listdate", "base_share"]
    g = stock.groupby(key, dropna=False)
    distinct = g[fields].nunique()
    conflicts = distinct.drop(columns="base_share").max(axis=1).gt(1).rename("conflict")
    stock = g[fields].first().join(conflicts).reset_index()
    stock.loc[distinct.base_share.to_numpy() > 1, "base_share"] = np.nan
    stock = stock.sort_values("imp_ann_date")
    stock["ledger_version"] = ~stock.duplicated(economic_key, keep="last")
    # No access to original prior revisions for a conflicted key.
    share_path = root / "record_share_upper_bounds.parquet"
    if not share_path.exists():
        with CentralStore().connection() as con:
            persist(share_path, capture_shares(root, stock, con))
    stock = stock.merge(pd.read_parquet(share_path), on=["ts_code", "record_date"], how="left",
                        validate="many_to_one")
    stock["payout_bound"] = stock.cash_div_tax * stock.base_share.fillna(stock.record_shares_10k) * 10000
    stock["ann_date"] = stock.imp_ann_date
    stock["div_proc"] = "实施"
    fund = stack(root / "fund_events").drop_duplicates()
    fund = fund.loc[fund.div_cash.gt(0)].copy()
    fk = ["ts_code", "record_date", "ex_date"]
    fields = ["div_cash", "pay_date", "imp_anndate", "ann_date"]
    g = fund.groupby(fk, dropna=False)
    fund = g[fields].first().join(g[["div_cash", "pay_date"]].nunique().max(axis=1).gt(1)
                                  .rename("conflict")).reset_index()
    fund["publication"] = fund.imp_anndate.fillna(fund.ann_date)
    fund["cash_per_share"] = fund.div_cash
    fund["share_ratio"] = 0.
    return stock, apply_fund_notices(fund)


def sector_at(industry, day):
    """Original interval-only lookup for frozen four-column reporting inputs."""
    if 'published_at' in industry or 'known_at' in industry:
        return sector_asof(industry, day)
    return _interval_sectors(industry, day)


def _interval_sectors(industry, day):
    part = industry[industry.in_date.le(day) & (industry.out_date.isna() | industry.out_date.gt(day))]
    single = part.groupby("ts_code").l1_name.agg(["first", "nunique"])
    return single.loc[single["nunique"].eq(1), "first"].to_dict()


def sector_asof(industry, day):
    """Use the original exclusive out_date and require a visible taxonomy for each active code."""
    cutoff = pd.Timestamp(day)
    start = pd.to_datetime(industry.in_date.astype('string'), format='mixed')
    end = pd.to_datetime(industry.out_date.astype('string'), format='mixed')
    current = industry.loc[start.le(cutoff) & (end.isna() | end.gt(cutoff))].copy()
    if 'known_at' in current and 'published_at' in current:
        dates = current[['known_at', 'published_at']].apply(pd.to_datetime, format='mixed')
        current['known_at'] = dates.max(axis=1)
        current = current.drop(columns='published_at')
    known = 'known_at' if 'known_at' in current else 'published_at'
    if known not in current or current[known].isna().any():
        raise EvidenceError('source', 'historical_taxonomy_unavailable', day=str(day))
    rows, _ = asof(current, cutoff, valid_from='in_date', valid_to='out_date', known_at=known)
    missing = set(current.ts_code) - set(rows.ts_code)
    if missing:
        raise EvidenceError('source', 'historical_taxonomy_unavailable', day=str(day), instruments=sorted(missing))
    return rows.set_index('ts_code').l1_name.to_dict()


def finance_at(tables, day, *, period_start=None):
    """Join the latest visible annual statements, optionally from a sorted period slice."""
    out = []
    for table in tables:
        if period_start is None:
            visible = table.loc[table.available.lt(day) & table.end_date.lt(day)].sort_values(
                ["ts_code", "end_date", "available"])
        else:
            # These tables are sorted once by period, code and publication. Concatenated
            # periods already put newer statements last for each issuer.
            lo, hi = table.end_date.searchsorted([period_start, day])
            part = table.iloc[lo:hi]
            visible = part.loc[part.available.lt(day)]
        out.append(visible.drop_duplicates(["ts_code", "end_date"], keep="last").drop(
            columns=["available", "ann_date", "f_ann_date"]))
    # Retain the newest disclosed income period. A missing corresponding statement stays missing.
    latest = out[0].drop_duplicates("ts_code", keep="last")
    if period_start is not None:
        latest = latest.sort_values("ts_code")
    return latest.merge(out[1], how="left", on=["ts_code", "end_date"]).merge(
        out[2], how="left", on=["ts_code", "end_date"])


class PaidPanelIndex:
    """Index one immutable event vintage; each query applies its own publication and cash cutoffs."""
    def __init__(self, events):
        self.events = events.reset_index(drop=True).copy()
        e = self.events
        self.versioned = "ledger_version" in e
        # One ordered date vocabulary supports publication, ex, record and cash payment.
        self.days = pd.Index(pd.unique(pd.concat([e.publication, e.ex_date, e.record_date, e.pay_date],
                                                 ignore_index=True).dropna())).sort_values()
        self.publication = self.days.get_indexer(e.publication)
        self.ex = self.days.get_indexer(e.ex_date)
        self.pay = self.days.get_indexer(e.pay_date)
        self.announced = (self.publication >= 0) & (self.ex >= 0)
        self.bad = (e.conflict | e.record_date.isna() | e.cash_per_share.isna() |
                    (e.cash_per_share.gt(0) & e.pay_date.isna())).to_numpy(dtype=bool)
        self.positive = e.cash_per_share.gt(0).fillna(False).to_numpy(dtype=bool)
        self.split = (~e.conflict & e.share_ratio.fillna(0).ne(0)).to_numpy(dtype=bool)
        self.order = e.groupby(["ts_code", "ex_date", "record_date"], dropna=False, sort=True).ngroup().to_numpy()
        if self.versioned:
            self.business = e.groupby(["ts_code", "end_date", "record_date", "ex_date"],
                                      dropna=False, sort=False).ngroup().to_numpy()
            self.alias = e.groupby(["ts_code", "record_date", "ex_date", "pay_date", "cash_per_share", "share_ratio"],
                                   dropna=False, sort=False).ngroup().to_numpy()
        # Disjoint integer intervals per issuer allow an as-of lookup on (issuer, date).
        issuer = pd.factorize(e.ts_code, sort=True)[0].astype(np.int64)
        self.stride = len(self.days) + 1
        self.end_key = issuer * self.stride + self.stride - 1
        self.record_key = issuer * self.stride + self.days.get_indexer(e.record_date)
        self.split_key = issuer * self.stride + self.ex
        e["year"] = pd.to_numeric(e.pay_date.str[:4], errors="coerce")
        if "payout_bound" in e:
            e["fiscal"] = e.end_date.str[:4] + "1231"

    def panel(self, day, month_prices, *, payout_since=None):
        e = self.events
        before = self.days.searchsorted(day, side="left")
        through = self.days.searchsorted(day, side="right")
        rows = np.flatnonzero(self.announced & (self.publication < before) & (self.ex < through))
        if self.versioned:
            # Match the historical single-column publication sort even for tied aliases.
            rows = rows[np.argsort(e.publication.to_numpy()[rows], kind="quicksort")]
            rows = rows[~pd.Index(self.business[rows]).duplicated(keep="last")]
        bad = self.bad[rows]
        if self.versioned:
            bad |= pd.Index(self.alias[rows]).duplicated(keep=False)
        unknown = e.iloc[rows[bad]]
        paid_rows = rows[~bad & self.positive[rows] & (self.pay[rows] >= 0) & (self.pay[rows] < through)]
        paid_rows = paid_rows[np.argsort(self.order[paid_rows], kind="stable")]
        columns = ["ts_code", "pay_date", "year", "cash_per_share"]
        if "payout_bound" in e:
            columns += ["end_date", "fiscal", "payout_bound"]
        paid = e[columns].iloc[paid_rows].copy()
        values = paid.cash_per_share.to_numpy(dtype=float, copy=True)
        splits = rows[self.split[rows]]
        if len(splits) and len(paid_rows):
            factors = pd.Series(1. + e.share_ratio.to_numpy()[splits], index=self.split_key[splits]).groupby(level=0).prod()
            cumulative = factors.groupby(factors.index // self.stride).cumprod()
            keys = cumulative.index.to_numpy()

            def factor_at(query):
                pos = np.searchsorted(keys, query, side="right") - 1
                matching = (pos >= 0) & (keys[pos] // self.stride == query // self.stride)
                return np.where(matching, cumulative.to_numpy()[pos], 1.)

            values *= factor_at(self.record_key[paid_rows]) / factor_at(self.end_key[paid_rows])
        paid["per_current"] = values
        return _paid_summary(paid, unknown, day, month_prices, payout_since)


def paid_panel(events, day, month_prices, *, payout_since=None):
    return PaidPanelIndex(events).panel(day, month_prices, payout_since=payout_since)


def _paid_summary(paid, unknown, day, month_prices, payout_since):
    cutoff = pd.Timestamp(day)
    ttm = (cutoff - pd.DateOffset(years=1)).strftime("%Y%m%d")
    last_year = (cutoff + pd.Timedelta(days=1)).year - 1
    trailing = paid.loc[paid.pay_date.gt(ttm)].groupby("ts_code").per_current.sum()
    yearly = paid.groupby(["ts_code", "year"]).per_current.sum().unstack().reindex(
        columns=range(last_year-2, last_year+1)).fillna(0)
    panel = month_prices.to_frame("price")
    panel["yield_ttm"] = trailing.reindex(panel.index).fillna(0.).div(panel.price)
    panel.loc[panel.index.isin(unknown.loc[unknown.ex_date.gt(ttm),"ts_code"]), "yield_ttm"] = np.nan
    panel["paid_years"] = yearly.gt(0).sum(axis=1)
    stable = yearly.iloc[:, 0].gt(0) & yearly.iloc[:, 1].ge(.8*yearly.iloc[:, 0]) & yearly.iloc[:, 2].ge(.8*yearly.iloc[:, 1])
    panel["stable_yield"] = yearly.min(axis=1).where(stable).div(panel.price)
    incomplete = set(unknown.loc[unknown.ex_date.between(str(last_year-2)+"0101", str(last_year)+"1231"), "ts_code"])
    panel.loc[panel.index.isin(incomplete), "stable_yield"] = np.nan
    panel.loc[panel.index.isin(incomplete), "paid_years"] = np.nan
    if "payout_bound" in paid:
        source = paid[["ts_code", "end_date", "payout_bound", "fiscal"]]
        if payout_since is not None:
            # Only reports still within the finance window will be joined. Older
            # payments still participate in both cash features above.
            source = source.loc[source.fiscal.ge(payout_since)]
        grouped = source.groupby(["ts_code", "fiscal"])
        bound = grouped.payout_bound.sum(min_count=1).where(grouped.payout_bound.count().eq(grouped.size()))
        annual = source[source.end_date.str.endswith("1231", na=False)].set_index(["ts_code", "fiscal"]).index
        ambiguous = pd.MultiIndex.from_arrays([unknown.ts_code, unknown.end_date.str[:4]+"1231"])
        return panel, bound[bound.index.isin(annual) & ~bound.index.isin(ambiguous)]
    return panel, None


def holdings_at(reports, day):
    data = {}
    for code, frame in reports.items():
        part = frame[frame.ann_date.lt(day)]
        if not len(part):
            continue
        part = part[part.end_date.eq(part.end_date.max())]
        part = part[part.ann_date.eq(part.ann_date.max())]
        part = part[part.symbol.str.endswith((".SZ", ".SH"), na=False) & part.stk_mkv_ratio.gt(0)]
        weights = part.set_index("symbol").stk_mkv_ratio.astype(float).div(100)
        if not weights.index.has_duplicates and weights.sum() <= 1.000001:
            data[code] = weights.to_dict()
    return data


def build(root, stock, fund, *, observe=None, reproduce_legacy_taxonomy=False):
    stocks = stack(root/"stock_list")
    stocks = stocks[stocks.market.isin(["主板","科创板","创业板"]) &
                    ~stocks.ts_code.str.startswith(("200","900","689"))].drop_duplicates("ts_code").set_index("ts_code")
    ETFs = pd.read_parquet(root / "etf_master.parquet").set_index("ts_code")
    funds = eligible_funds(root)
    industry = pd.read_parquet(root / "industry.parquet")
    reports = {p.stem: pd.read_parquet(p) for p in (root / "holdings").glob("*.parquet")}
    statements = [pd.read_parquet(root / (k+".parquet")) for k in ("income", "balance", "cashflow")]
    for i, t in enumerate(statements):
        t["available"] = np.maximum(t.ann_date.fillna(""), t.f_ann_date.fillna(""))
        t.loc[t.available.eq(""), "available"] = "99999999"
        statements[i] = t.loc[t.end_date.notna()].sort_values(["end_date", "ts_code", "available"])
    stock = stock.assign(publication=stock.imp_ann_date, cash_per_share=stock.cash_div_tax, share_ratio=stock.stk_div)
    leader_revision = leader_issuer_revision(root / "leader_issuer_revision")
    parent_stock, amended_stock, amended_codes = stock, None, set()
    if leader_revision:
        # Keep the full parent cash panel's summation order for unaffected issuers.
        # Removing tied vendor aliases can otherwise change rounding in unrelated issuer groups.
        parent_stock, _ = normalize_events(root, leader_corrections=False)
        parent_stock = parent_stock.assign(publication=parent_stock.imp_ann_date,
                                           cash_per_share=parent_stock.cash_div_tax, share_ratio=parent_stock.stk_div)
        amended_codes = {event["ts_code"] for event in leader_revision["events"]}
        amended_stock = stock.loc[stock.ts_code.isin(amended_codes)]
    all_targets, features, cover = [], [], []
    verified = sorted((root / "monthly_verified").glob("*.parquet"))
    if {p.name for p in verified} != {p.name for p in (root/"monthly").glob("*.parquet")}:
        raise ValueError("incomplete market-wide formation snapshot")
    parent_index, fund_index = PaidPanelIndex(parent_stock), PaidPanelIndex(fund)
    amended_index = PaidPanelIndex(amended_stock) if amended_stock is not None else None
    for path in verified:
        day = path.stem
        quotes = pd.read_parquet(path)
        quotes = quotes[quotes.volume.gt(0) & quotes.close_price.gt(0)]
        sectors = (_interval_sectors if reproduce_legacy_taxonomy else sector_asof)(industry, day)
        def prices(master, category):
            active = master.list_date.le(day) & (master.delist_date.isna() | master.delist_date.gt(day))
            q = quotes[quotes.data_type.eq(category)].set_index("ts_code").close_price
            return q[q.index.isin(master.index[active])]
        cutoff = (pd.Timestamp(day) - pd.DateOffset(months=18)).strftime("%Y%m%d")
        stock_prices = prices(stocks, "stock")
        sp, paid = parent_index.panel(day, stock_prices, payout_since=cutoff)
        if amended_index is not None:
            corrected, payout = amended_index.panel(day, stock_prices.loc[stock_prices.index.isin(amended_codes)],
                                           payout_since=cutoff)
            sp.loc[corrected.index, corrected.columns] = corrected
            paid = pd.concat([paid.loc[~paid.index.get_level_values("ts_code").isin(amended_codes)], payout])
        ft, _ = fund_index.panel(day, prices(ETFs.loc[ETFs.index.isin(funds)], "etf"))
        financial = finance_at(statements, day, period_start=cutoff).set_index(["ts_code", "end_date"])
        financial["payout"] = paid
        financial = financial.reset_index().set_index("ts_code")
        is_financial = financial.comp_type.astype(str).isin(["2", "3", "4", "7"])
        valid = (financial.payout.gt(0) & financial.n_income_attr_p.ge(financial.payout) &
                 ((~is_financial & financial.n_cashflow_act.ge(financial.payout)) |
                  (is_financial & financial.total_assets.gt(0) &
                   financial.total_hldr_eqy_exc_min_int.div(financial.total_assets).ge(.06))))
        sp["covered"] = sp.index.isin(valid.index[valid])
        sp["sector"] = sp.index.map(sectors).fillna("未知")
        ft["fee"] = float("inf")  # current master fee alone cannot establish historical fee
        sr = sp.rename_axis("code").reset_index().to_dict("records")
        fr = ft.rename_axis("code").reset_index().to_dict("records")
        stable, guarded, etfs = persistent_income(sr), covered_income(sr), fund_income(fr)
        etf_eligible = [r["code"] for r in fr if r["yield_ttm"] > 0]
        actual_holdings = holdings_at({c: reports[c] for c in etfs if c in reports}, day)
        targets = {"DIV01": stable, "DIV02": guarded, "DIV03": stock_slots(sr), "DIV04": etfs,
                   "DIV05": mixed_income(stable, etfs, actual_holdings, sectors),
                   "ttm": stock_slots(sr), "sector_ttm": stock_slots(sr, sector_slots=4),
                   "same_sector": same_sector_control(sr, guarded), "stable_ex_bank": persistent_income(sr, exclude_bank=True),
                   "etf_equal": {c: 1 / len(etf_eligible) for c in etf_eligible},
                   "fixed_mix": mixed_income(stable, etfs, {}, sectors, cap=False),
                   "base": {"510880.SH": 1.}}
        if observe is not None:
            observe(day, sp, financial, targets)
        for name, weights in targets.items():
            if not weights:
                # A dated zero target liquidates holdings after an empty selection.
                weights = {"510880.SH": 0.}
            for priority, (code, weight) in enumerate(weights.items()):
                all_targets.append((day, name, code, weight, priority))
        sp["formation_date"] = day
        ft["formation_date"] = day
        features.extend([sp.reset_index(), ft.reset_index()])
        cover.append((day, len(sp), int(sp.yield_ttm.gt(0).sum()), len(guarded), len(ft),
                      len(etf_eligible), len(stable), len(actual_holdings)))
    targets = pd.DataFrame(all_targets, columns=["formation_date", "role", "ts_code", "target_weight", "priority"])
    coverage = pd.DataFrame(cover, columns=["day","stock_prices","stock_paid_ttm","covered_slots",
        "fund_prices","fund_paid_ttm","stable_slots","selected_funds_with_report"])
    return targets, pd.concat(features, ignore_index=True), coverage
