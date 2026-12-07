"""Prepare and replay frozen dividend-income research accounts on the engineering path."""
from collections import defaultdict
from decimal import Decimal
from hashlib import sha256
import argparse
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.market_inputs import stock_actions
from quant_research.core.audit import audit_cash_account
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.dividend_income import DividendIncomeResearch, INITIAL_CASH, LANE, MECHANISMS
from quant_research.markets.book import CashMarket
from quant_research.markets.trading_units import BOARD
from .dividend_features import build, normalize_events, fund_registry, issuer_revision, leader_issuer_revision, stack
from .dividend_market import capture_quotes, capture_verified_quotes, load_market
from .dividend_sources import REFERENCES, digest, persist


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".pending")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str, allow_nan=False), encoding="utf-8")
    temp.replace(path)


def action_tables(root, stock, fund, codes, calendar):
    events, issues = [], []
    revision = issuer_revision(root)
    official = fund_registry()["cash_actions"]
    official = {(r["ts_code"], pd.Timestamp(r["ex_date"]).strftime("%Y%m%d")): r for r in official
                if r.get("cash_per_record_share") is not None and r.get("pay_date")}
    for code, rows in stock[stock.ledger_version & stock.ts_code.isin(codes)].groupby("ts_code"):
        bad = rows[rows.conflict]
        for r in bad.itertuples():
            issues.append(dict(event_id=f"conflict:{code}:{r.ex_date}", ts_code=code, record_date=r.record_date,
                               ex_date=r.ex_date, error="conflicting implementation rows"))
        try:
            data, gaps = stock_actions(rows[~rows.conflict], calendar, {code})
        except EvidenceError as exc:
            if exc.reason != "same holder entitlement repeated across fiscal identities; adjudicate source first":
                raise
            duplicates = exc.context["events"]
            bad_keys = {(r["ts_code"], pd.Timestamp(r["ex_date"])) for r in duplicates}
            mask = [(r.ts_code, pd.Timestamp(r.ex_date)) in bad_keys for r in rows.itertuples()]
            data, gaps = stock_actions(rows[~np.array(mask) & ~rows.conflict], calendar, {code})
            gaps.extend({**r, "error": exc.reason} for r in duplicates)
        events.extend({**r, "source_ref": "tushare.dividend:" + r["event_id"],
                       "distribution_type": "stock_cash_or_bonus"} for r in data)
        issues.extend(gaps)
    rows = {(r.ts_code, r.ex_date): r for r in fund[fund.ts_code.isin(codes)].itertuples()}
    for key in sorted(set(rows) | {k for k in official if k[0] in codes}):
        code, date = key
        if not date:
            continue
        oracle, r = official.get(key), rows.get(key)
        ex = pd.Timestamp(date)
        if ex < calendar.min() or ex > calendar.max():
            continue
        record = pd.to_datetime(oracle["record_date"] if oracle else r.record_date, errors="coerce")
        pay = pd.to_datetime(oracle["pay_date"] if oracle else r.pay_date, errors="coerce")
        cash = float(oracle["cash_per_record_share"] if oracle else r.cash_per_share)
        i = calendar.searchsorted(pay) if pd.notna(pay) else len(calendar)
        source = oracle["source_ref"] if oracle else "tushare.fund_div:" + code + ":" + date
        event = dict(event_id="fund:"+code+":"+date, ts_code=code, record_date=record, ex_date=ex,
                     pay_date=pay, pay_session=calendar[i] if i < len(calendar) else pay,
                     share_available_date=ex, cash_per_share=cash, share_ratio=float(r.share_ratio if r else 0.),
                     taxable_bonus_per_share=0., source_ref=source,
                     distribution_type="fund_notice" if oracle else "fund_vendor_schedule")
        if r and r.conflict and not oracle:
            issues.append({**event, "error": "conflicting on-exchange event rows"})
        else:
            events.append(event)
    if revision:
        rule = revision["common_provider_fields"]
        for event in events:
            if event["ts_code"] == rule["ts_code"] and event["ex_date"] == pd.Timestamp(rule["ex_date"]):
                if event["cash_per_share"] != revision["issuer_notice"]["total_cash"] or event["share_ratio"] != 0:
                    raise ValueError("account entitlement differs from the issuer ruling")
                event["source_ref"] = revision["issuer_notice"]["url"] + "#sha256=" + revision["issuer_notice"]["sha256"]
    leader_revision = leader_issuer_revision(root / "leader_issuer_revision")
    if leader_revision:
        fixes = {(e["ts_code"], pd.Timestamp(e["ex_date"])): e for e in leader_revision["events"] if e["ts_code"] in codes}
        for event in events:
            rule = fixes.pop((event["ts_code"], event["ex_date"]), None)
            if rule is not None:
                if event["cash_per_share"] != float(rule["cash_per_share"]) or event["share_ratio"] != 0:
                    raise ValueError("leader account entitlement differs from the issuer ruling")
                event["source_ref"] = rule["source_ref"] + "#sha256=" + rule["sha256"]
        if fixes:
            raise ValueError("missing leader issuer entitlement")
    return events, issues


def detect_reference_breaks(root, codes, events):
    """Find cash/share-reference resets that could conceal an omitted investor right."""
    planned = defaultdict(list)
    for event in events:
        planned[event["ts_code"], pd.Timestamp(event["ex_date"]).strftime("%Y%m%d")].append(event)
    issues = []
    for code in sorted(codes):
        q = pd.read_parquet(root / "quotes_verified" / (code+".parquet")).sort_values("trade_date")
        prev = q.close.astype(float).shift()
        raw = q.pre_close.astype(float)
        # A full pricing tick plus rounding margin; a price jump alone does not establish a right.
        tick = .01 if code[:1] in "036" else .001
        breaks = (prev-raw).abs().gt(tick*1.01)
        previous_dates = q.trade_date.shift()
        for idx in q.index[breaks]:
            d = q.at[idx,"trade_date"]
            if (code, d) in planned:
                continue
            issues.append(dict(event_id=f"reference:{code}:{d}", ts_code=code,
                          record_date=previous_dates[idx], ex_date=d,
                          error="unexplained exchange reference reset; check rights, conversion or missing event",
                          source_ref=f"raw_close={prev[idx]};exchange_reference={raw[idx]}"))
    return issues


def prepare(root, *, token_file=None):
    raw, out = root/"input", root/"prepared"
    out.mkdir(parents=True, exist_ok=True)
    if (out/"manifest.json").exists():
        raise ValueError("prepared packet is already frozen")
    stock, fund = normalize_events(raw)
    targets, feature, coverage = build(raw, stock, fund)
    persist(out/"targets.parquet", targets)
    persist(out/"features.parquet", feature)
    persist(out/"coverage.parquet", coverage)
    stocks = set(stack(raw/"stock_list").ts_code)
    codes = set(targets.ts_code) | REFERENCES
    with CentralStore().connection() as con:
        capture_quotes(raw, codes, stocks, con)
    from quant_research_observatory.refresh_evidence import _provider_query
    capture_verified_quotes(raw, codes, stocks, _provider_query(token_file))
    calendar = pd.DatetimeIndex(pd.to_datetime(pd.read_parquet(raw/"calendar.parquet").cal_date))
    events, issues = action_tables(raw, stock, fund, codes, calendar[calendar >= pd.Timestamp("2019-11-01")])
    issues += detect_reference_breaks(raw, codes, events)
    write(out/"actions.json", events)
    write(out/"issues.json", issues)
    write(out/"fund-notices.json", fund_registry())
    writes = Path(__file__).parents[1]/"quant_research/data/dividend_income_stock_notices.json"
    write(out/"stock-notices.json", json.loads(writes.read_text("utf-8")))
    files = {p.relative_to(root).as_posix(): digest(p) for folder in (raw,out)
             for p in sorted(folder.rglob("*")) if p.is_file()}
    write(out/"manifest.json", dict(schema="dividend-income-packet-v1", files=files,
        codes=sorted(codes), stocks=sorted(codes & stocks), cutoff=calendar[-1].strftime("%Y-%m-%d"),
        roles=sorted(targets.role.unique()), initial_cash=INITIAL_CASH))


def bind_share_conversions(events, notices):
    """Interpret frozen ETF share notices without changing targets or cash distributions."""
    certified = {(n["ts_code"], pd.Timestamp(n["effective_date"])): n for n in notices["share_actions"]
                 if n.get("investor_rounding") == "ceil_funded_by_manager" and n.get("confirmation")
                 and Decimal(n["post_split_shares_per_old_share"]) < 1}
    result = []
    for event in events:
        notice = certified.get((event["ts_code"], pd.Timestamp(event["ex_date"])))
        if notice and event["share_ratio"] < 0:
            ratio = Decimal(notice["post_split_shares_per_old_share"])
            if (abs(1 + Decimal(str(event["share_ratio"])) - ratio) > Decimal("0.0000000001") or
                    pd.Timestamp(event["record_date"]) != pd.Timestamp(notice["record_date"]) or
                    event["cash_per_share"] != 0 or event["taxable_bonus_per_share"] != 0):
                raise ValueError("frozen noncash conversion and issuer terms differ " + notice["event_id"])
            event = {**event, "action_type": "etf_reverse_split", "pay_date": None, "pay_session": None,
                     "share_ratio": 0, "distribution_type": "fund_share_conversion",
                     "conversion_ratio": str(ratio), "conversion_rounding": notice["investor_rounding"],
                     "source_ref": notice["source_ref"], "source_sha256": notice["source_sha256"],
                     "conversion_confirmation_sha256": notice["confirmation"]["source_sha256"]}
        result.append(event)
    return result


def load_packet(root):
    raw, out = root/"input", root/"prepared"
    manifest = json.loads((out/"manifest.json").read_text("utf-8"))
    for name, expected in manifest["files"].items():
        if digest(root/name) != expected:
            raise ValueError("changed frozen input: "+name)
    events = bind_share_conversions(json.loads((out/"actions.json").read_text("utf-8")),
                                    json.loads((out/"fund-notices.json").read_text("utf-8")))
    issues = json.loads((out/"issues.json").read_text("utf-8"))
    market = load_market(raw, manifest["codes"], set(manifest["stocks"]), events, issues)
    targets = pd.read_parquet(out/"targets.parquet")
    targets["formation_date"] = pd.to_datetime(targets.formation_date)
    features = pd.read_parquet(out/"features.parquet", columns=["formation_date", "ts_code", "yield_ttm"])
    yields = {pd.Timestamp(d): f.set_index("ts_code").yield_ttm.dropna().to_dict()
              for d, f in features.groupby("formation_date")}
    return dict(market=market, targets=targets, yields=yields, sources={"packet":digest(out/"manifest.json")})


def role_market(full, wanted):
    # A role can hold only names from its frozen target history, including retained tax lots.
    codes = sorted(wanted)
    idx = [full.code_index[c] for c in codes]
    return CashMarket(full.calendar, codes, full.stocks.intersection(wanted),
        {name: values[:,idx] for name, values in full.arrays.items()},
        [e for e in full.actions if e["ts_code"] in wanted],
        [e for e in full.action_issues if e["ts_code"] in wanted],
        {(d,c) for d,c in full.suspensions if c in wanted},
        {c:d for c,d in full.delisted.items() if c in wanted}, {}, full.opening_clock,
        None if full.opening_halts is None else {(d,c) for d,c in full.opening_halts if c in wanted},
        {(d,c) for d,c in full.valuation_halts if c in wanted})


def summarize(tables, initial):
    daily = tables["daily_equity"]
    m = metrics(daily.daily_return)
    actions = tables["corporate_actions"]
    paid = (actions[actions.phase.isin(["pay_close", "weekend_pay_open"])] if len(actions) else actions)
    gross = float(paid.cash.sum()) if len(paid) else 0.
    etf = float(paid.loc[paid.distribution_type.str.startswith("fund"), "cash"].sum()) if len(paid) else 0.
    taxes = float(daily.dividend_tax_paid_cny.sum())
    supplier = int(paid.loc[paid.distribution_type.eq("fund_vendor_schedule"), "event_id"].nunique()) if len(paid) else 0
    return dict(**m, start=str(daily.trade_date.iloc[0].date()), end=str(daily.trade_date.iloc[-1].date()),
        initial_cash=initial, gross_cash=gross, stock_gross=gross-etf, etf_gross=etf, tax_paid=taxes,
        net_cash=gross-taxes, potential_tax=float(daily.potential_dividend_tax_cny.iloc[-1]),
        pending_tax=float(daily.dividend_tax_payable_cny.iloc[-1]), receivable=float(daily.receivable_cny.iloc[-1]),
        cash_yield=(gross-taxes)/float(daily.nav_cny.mean()), funding_exposure=float(daily.exposure.mean()),
        turnover=float(daily.traded_cny.sum()/daily.nav_cny.mean()), vendor_only_etf_payments=supplier)


def source_version():
    src = Path(__file__).parents[1]
    code = [*(src/"quant_research_signal_runtime"/n for n in ("dividend_sources.py","dividend_features.py","dividend_market.py","dividend_research.py")),
            *src.glob("quant_research_signals/dividend_income.py"),
            *src.glob("quant_research/lanes/dividend_income.py"), *src.glob("quant_research/markets/*.py"),
            src/"quant_research/core/audit.py", src/"quant_research/core/evaluation.py",
            src/"quant_research/core/asof.py"]
    return {p.relative_to(src).as_posix():digest(p) for p in code}


def references(root, token_file):
    from quant_research_observatory.benchmark_evidence import load_benchmark_evidence
    from quant_research_observatory.benchmarks import BenchmarkStore, CATALOG
    from quant_research_observatory.refresh_evidence import _provider_query
    from .dividend_sources import fetch
    query = _provider_query(token_file)
    raw = root/"input"
    calendar = pd.read_parquet(raw/"calendar.parquet").cal_date
    days = pd.DatetimeIndex(pd.to_datetime(calendar[calendar.ge("20200101")]))
    evidence = load_benchmark_evidence()
    rows, sources = [], {}
    for entry in CATALOG:
        code = entry["code"]
        for endpoint, fields in (("fund_daily","trade_date,ts_code,close"), ("fund_adj","trade_date,ts_code,adj_factor")):
            path = raw/"reference"/(code+"-"+endpoint+".parquet")
            if not path.exists():
                f = fetch(query, endpoint, ts_code=code, start_date="20191201", end_date=calendar.iloc[-1], fields=fields)
                if len(f) < 1000 or len(f) >= 2000 or not f.ts_code.eq(code).all() or f.trade_date.duplicated().any():
                    raise ValueError("incomplete reference "+code+" "+endpoint)
                persist(path, f)
            f = pd.read_parquet(path)
            sources[path.name] = digest(path)
            if endpoint == "fund_daily":
                rows.extend((code, r.trade_date, r.close, None) for r in f.itertuples())
            else:
                evidence["factors"][code] = {pd.Timestamp(r.trade_date).date().isoformat():r.adj_factor for r in f.itertuples()}
    evidence["source"]["source_revision"] = canonical_hash([evidence["source"]["source_revision"],sources])
    store = BenchmarkStore()
    store.load_rows(rows, evidence=evidence)
    windows = {"continuous":days, **{str(y):days[days.year==y] for y in set(days.year)}}
    results = {c: {k:v for k,v in store.for_dates(d).items() if k in ("items","method","status")} for c,d in windows.items()}
    write(root/"references.json", results)


def run(root, first_role=None):
    if (root / "final-audit/current-service.json").exists():
        raise ValueError("This first-round study is served by reserves: dividend-income-20261201:first-round")
    started = time.monotonic()
    adapter = DividendIncomeResearch(LANE, Context(root))
    packet = adapter.packet
    full = adapter.market
    release = dict(code=source_version(), sources=adapter.sources, initial_cash=INITIAL_CASH)
    version = canonical_hash(release)
    output = root/"accounts"/version
    write(output/"release.json", release)
    roles = list(dict.fromkeys(["base","ttm",*MECHANISMS,"sector_ttm","same_sector","stable_ex_bank","etf_equal","fixed_mix"]))
    if first_role is not None:
        roles.remove(first_role)
        roles.insert(0, first_role)
    windows = {"continuous": ("2020-01-01", adapter.end), **{str(y):(f"{y}-01-01", min(adapter.end, f"{y}-12-31"))
                                                            for y in range(2020,2027)}}
    scenarios = {"normal": (1.,1,INITIAL_CASH), "high_cost":(2.,1,INITIAL_CASH),
                 "delayed": (1.,2,INITIAL_CASH), "capital_500k":(1.,1,500000.)}
    for role in roles:
        targets = adapter.role_targets(role)
        adapter.market = role_market(full, set(targets.ts_code))
        for scenario, (cost, delay, capital) in scenarios.items():
            for cohort, (start, end) in windows.items():
                path = output/role/scenario/cohort
                receipt_path = path/"receipt.json"
                if receipt_path.exists():
                    saved = json.loads(receipt_path.read_text("utf-8"))
                    if saved["release"] != version or any(digest(path/f) != h for f,h in saved["files"].items()):
                        raise ValueError("saved account has changed " + str(path))
                    continue
                tick = time.monotonic()
                receipt = dict(release=version, role=role, scenario=scenario, cohort=cohort,
                               environment="engineering_diagnostic", files={})
                try:
                    tables = adapter.account(role, targets, start=start, end=end, initial_cash=capital,
                                             multiple=cost, delay=delay)
                    try:
                        audit = audit_cash_account(tables, initial_cash=capital, execution_units=BOARD)
                    except EvidenceError as exc:
                        if exc.layer != "corporate_action":
                            raise
                        audit = dict(status="unresolved_entitlement", reason=str(exc))
                    receipt.update(audit=audit, diagnostic=summarize(tables, capital))
                    for name, table in tables.items():
                        f = path/(name+".parquet")
                        persist(f, table)
                        receipt["files"][f.name] = digest(f)
                except (EvidenceError, RuntimeError, ValueError) as exc:
                    receipt["failure"] = str(exc)
                receipt["machine_seconds"] = round(time.monotonic()-tick, 4)
                write(receipt_path, receipt)
        print("processed", role, flush=True)
    write(output/"timing.json", {"wall_seconds":time.monotonic()-started, "release":version})
    print("engineering release",version, flush=True)
    return output


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "run", "references"])
    p.add_argument("root", type=Path)
    p.add_argument("--token-file", type=Path)
    p.add_argument("--first-role", help="replay a repaired role first, then all remaining accounts")
    a = p.parse_args()
    if a.action == "prepare":
        prepare(a.root, token_file=a.token_file)
    elif a.action == "references":
        references(a.root, a.token_file)
    else:
        run(a.root, first_role=a.first_role)
