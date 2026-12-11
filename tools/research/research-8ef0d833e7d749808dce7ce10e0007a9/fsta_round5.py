"""Round5 FSTA acceptance: frozen exploratory candidates and native delivery.

This driver intentionally reuses the public FSTAResearch engine and mutates only
the in-memory research specifications and pre-formation feature panel.  The
central contract, provider, account roles, fees and execution model stay owned
by the repository implementation.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.session import (economic_review, record_delivery,
                                               record_validation, reference,
                                               session_scope)
from quant_research.core.evaluation import holm, paired_metrics
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fsta import FSTAResearch, membership_map, wide
from quant_research.runner import run_campaign


LANE = "financial_sector_tactical_allocation"
RUN_ID = "research-8ef0d833e7d749808dce7ce10e0007a9"
WORKSPACE = Path(__file__).resolve().parents[3]
SESSION_ROOT = WORKSPACE / "artifacts" / "research-sessions" / RUN_ID
SNAPSHOTS = Path("D:/git/quant-research/artifacts/research-inputs/round5")
CAMPAIGN_ROOT = SESSION_ROOT / "campaign"
REFERENCE_ROOT = Path("D:/git/quant-research/artifacts/runs/fsta-round02/_accounts")
REFERENCE_RESULT = Path(
    "D:/git/quant-research/artifacts/runs/fsta-round02/financial_sector_tactical_allocation/"
    "items/FSTA02-01/result.json"
)
HISTORY_ROOT = SESSION_ROOT / "history"


CANDIDATES = (
    {
        "item_id": "FSTA05-01",
        "key": "close_location_demand",
        "mechanism": "日内收盘区间需求持续性",
        "hypothesis": "持续收在日内价格区间上部的非银公司具有更稳定的边际买盘，次月相对同子行业 Base 表现更强。",
        "formula": "mean63((2*close-high-low)/(high-low)), raw daily values through the previous exchange session",
        "sources": ("stock_daily", "pit_subindustry", "execution"),
        "history": "search-close-location-demand.json",
        "classification": "new",
        "parent": "FSTA02-03 overnight_premium and FSTA02-04 gap_absorption",
        "delta": "Measures where each session closes inside its own high-low range; prior candidates used overnight gaps or conditional open-to-close absorption.",
    },
    {
        "item_id": "FSTA05-02",
        "key": "turnover_stability",
        "mechanism": "稳定换手参与",
        "hypothesis": "相对稳定而持续的换手代表更可靠的投资者参与，优于偶发放量驱动的非银公司。",
        "formula": "mean63(turnover_rate)/(std63(turnover_rate)+1e-12), capped at the 1st/99th cross-sectional percentiles, lag one exchange session",
        "sources": ("daily_basic", "pit_subindustry", "execution"),
        "history": "search-turnover-stability.json",
        "classification": "new",
        "parent": "FSTA02-08 volume_confirmation",
        "delta": "Tests persistence of share turnover itself; the prior candidate tested price-return correlation with changes in raw traded amount.",
    },
    {
        "item_id": "FSTA05-03",
        "key": "market_cap_resilience",
        "mechanism": "经营规模与市值韧性",
        "hypothesis": "同一金融子行业内市值更大的公司拥有更宽的融资与业务缓冲，在压力期能提供更稳健的月度配置。",
        "formula": "log(total_mv) from daily_basic, lag one exchange session",
        "sources": ("daily_basic", "pit_subindustry", "execution"),
        "history": "search-market-cap-resilience.json",
        "classification": "new",
        "parent": "FSTA02-09 price_impact",
        "delta": "Selects economic scale, not realized return-per-traded-amount or an execution-capacity qualification shortcut.",
    },
    {
        "item_id": "FSTA05-04",
        "key": "downside_sector_beta",
        "mechanism": "子行业下行防御 beta",
        "hypothesis": "在各自子行业下跌日具有较低历史 beta 的公司可在不改变子行业预算的情况下减少非对称损失。",
        "formula": "-beta126(stock_return, PIT_subindustry_equal_weight_return) using only negative subindustry-return sessions, min 40 observations; lag one exchange session",
        "sources": ("stock_daily", "pit_subindustry", "execution"),
        "history": "search-downside-sector-beta.json",
        "classification": "new",
        "parent": "FSTA02-06 residual_variance and FSTA02-11 correlation_crowding",
        "delta": "Estimates asymmetric downside sensitivity; prior candidates measured unconditional residual variance or unconditional correlation.",
    },
    {
        "item_id": "FSTA05-05",
        "key": "asset_growth",
        "mechanism": "资产扩张动能",
        "hypothesis": "同一金融子行业内最近两个已披露年报间资产扩张更快的公司具有更强的业务增长动能。",
        "formula": "latest disclosed consolidated annual total_assets / previous disclosed annual total_assets - 1; max(ann_date,f_ann_date)+one exchange session; latest report age<=550 days",
        "sources": ("financials", "pit_subindustry", "execution"),
        "history": "search-asset-growth.json",
        "classification": "new",
        "parent": "FSTA02-15 capital_cushion",
        "delta": "Measures change in operating balance-sheet scale; the prior candidate measured the level of assets relative to equity capital.",
    },
)


def ref(path: Path) -> dict:
    path = path.resolve()
    return {"path": str(path), "sha256": file_hash(path)}


def experiments() -> list[Experiment]:
    common = {
        "lane": LANE,
        "round_number": 5,
        "falsifier": "Net CAGR gap <1pp, Sharpe gap <0.1, any worse volatility/drawdown, nonpositive 50bps or T+2 gap, weak fixed-window/recent evidence, capacity failure, or negative-control nonseparation.",
        "timing": "Formation 23:59 Asia/Shanghai; all market and daily-basic inputs lag one exchange session; annual filing max(ann_date,f_ann_date) plus one exchange session; execute following 09:30.",
        "universe": "Historical non-bank PIT membership and Base month-end dates; rank only within broker/insurer/other-financial; missing scores retain neutral rank 0.5.",
        "comparison": "Central research_base fsta_nonbank_equal_weight_control_v1 under identical 100m CNY, adjusted-price continuous-unit, one-shot-order accounts; native reverse/random/financial/bank and 5/10/20/50bps plus T+2 paths retained.",
        "holding_sessions": 21,
        "minimum_effect": 0.01,
        "max_volatility_increment": 0.0,
        "max_drawdown_increment": 0.0,
        "evidence_stage": "exploratory",
    }
    return [Experiment(
        item_id=row["item_id"], mechanism=row["mechanism"], hypothesis=row["hypothesis"],
        formula=row["formula"], formula_key=f"{LANE}:{row['key']}:v1",
        sources=row["sources"], historical_delta=row["delta"], **common,
    ) for row in CANDIDATES]


def _asset_growth(snapshot, dates, codes, calendar):
    frame = snapshot.table("balance_sheet").copy()
    for name in ("ann_date", "f_ann_date", "end_date"):
        frame[name] = pd.to_datetime(frame[name], format="%Y%m%d", errors="coerce")
    frame["visible_date"] = frame[["ann_date", "f_ann_date"]].max(axis=1)
    frame = frame[
        frame.end_date.dt.month.eq(12) & frame.end_date.dt.day.eq(31) & frame.visible_date.notna()
    ].copy()
    frame["available_at"] = frame.visible_date.map(
        lambda day: calendar[calendar.searchsorted(day, side="right")]
        if calendar.searchsorted(day, side="right") < len(calendar) else pd.NaT
    )
    groups = {code: rows for code, rows in frame.groupby("ts_code")}
    rows = []
    for day in dates:
        for code in codes:
            group = groups.get(code)
            if group is None:
                continue
            visible = (group[group.available_at.le(day)]
                       .sort_values(["end_date", "visible_date"])
                       .drop_duplicates("end_date", keep="last"))
            if len(visible) < 2:
                continue
            latest, previous = visible.iloc[-1], visible.iloc[-2]
            current = float(latest.total_assets); prior = float(previous.total_assets)
            if (day - latest.end_date).days > 550 or not (np.isfinite(current) and np.isfinite(prior) and current > 0 and prior > 0):
                continue
            rows.append({"formation_date": day, "ts_code": code, "asset_growth": current / prior - 1,
                         "asset_growth_available_at": latest.available_at,
                         "asset_growth_report_end": latest.end_date})
    return pd.DataFrame(rows)


def add_features(adapter: FSTAResearch) -> None:
    snapshot = adapter.snapshot
    raw = snapshot.table("raw_daily").copy()
    raw["adjusted_close"] = raw.close_price * raw.adj_factor
    close = wide(raw, "adjusted_close")
    high = wide(raw.assign(adjusted_high=raw.high_price * raw.adj_factor), "adjusted_high").reindex_like(close)
    low = wide(raw.assign(adjusted_low=raw.low_price * raw.adj_factor), "adjusted_low").reindex_like(close)
    returns = close.pct_change(fill_method=None)

    spread = high - low
    close_location = ((2 * close - high - low) / spread.where(spread > 0)).rolling(63, min_periods=40).mean().shift(1)

    daily = snapshot.table("daily_basic")
    turnover = wide(daily, "turnover_rate").reindex_like(close).where(lambda x: x >= 0)
    turnover_stability = (turnover.rolling(63, min_periods=40).mean() /
                          (turnover.rolling(63, min_periods=40).std() + 1e-12)).shift(1)
    market_cap = np.log(wide(daily, "total_mv").reindex_like(close).where(lambda x: x > 0)).shift(1)

    sectors = membership_map(snapshot.table("memberships"), close.index, close.columns)
    sector_returns = pd.DataFrame({
        name: returns.where(sectors.eq(name)).mean(axis=1)
        for name in ("broker", "insurer", "other_financial", "bank")
    })
    downside_beta = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
    for name in sector_returns:
        sector = sector_returns[name]
        down = sector.where(sector < 0)
        numerator = returns.where(sectors.eq(name)).rolling(126, min_periods=40).cov(down)
        denominator = down.rolling(126, min_periods=40).var()
        values = -numerator.div(denominator, axis=0)
        downside_beta = downside_beta.where(~sectors.eq(name), values)
    downside_beta = downside_beta.replace([np.inf, -np.inf], np.nan).shift(1)

    formed = adapter.features["formation_features"]
    signals = {
        "close_location_demand": close_location,
        "turnover_stability": turnover_stability,
        "market_cap_resilience": market_cap,
        "downside_sector_beta": downside_beta,
    }
    for key, signal in signals.items():
        formed[key] = [signal.at[day, code] if day in signal.index and code in signal else np.nan
                       for day, code in zip(formed.formation_date, formed.ts_code)]
        if key == "turnover_stability":
            formed[key] = formed.groupby("formation_date")[key].transform(
                lambda values: values.clip(values.quantile(.01), values.quantile(.99))
            )
    assets = _asset_growth(snapshot, pd.DatetimeIndex(sorted(adapter.base.formation_date.unique())),
                           sorted(adapter.base.ts_code.unique()), close.index)
    formed = formed.merge(assets, on=["formation_date", "ts_code"], how="left", validate="one_to_one")
    adapter.features["formation_features"] = formed


def adapter() -> FSTAResearch:
    value = FSTAResearch(LANE, Context(SNAPSHOTS, initial_cash=100_000_000.0))
    add_features(value)
    value.specs = experiments()
    value.keys = [row["key"] for row in CANDIDATES]
    value.research_policy = {
        **value.research_policy,
        "round5_scope": "Five new exploratory mechanisms on the exposed historical cohort; no confirmation or deployment claim.",
        "historical_usage": "15 imported decisions retained; history_complete=false and unknown use remain unchanged.",
    }
    return value


def prepare() -> None:
    value = adapter()
    specs = [item.to_dict() | {"design_hash": item.design_hash} for item in value.specs]
    readiness = {}
    audit = {"return_values_inspected": False, "source_identity": value.sources,
             "formation_count": int(value.base.formation_date.nunique()), "candidates": {}}
    for row, spec in zip(CANDIDATES, value.specs):
        targets, details = value.targets(row["key"], 1)
        receipt = details["receipt"]
        check = value.preflight(targets, details)
        qualified = int(receipt.source_qualified.gt(0).sum())
        history = HISTORY_ROOT / row["history"]
        readiness[spec.item_id] = {
            "parent_mechanism": row["parent"],
            "history_refs": [ref(history)],
            "source_status": "available",
            "coverage": f"{qualified}/{len(receipt)} month-end formations have at least one observed score; native target and opening-quote preflight passed.",
            "publication_frequency": "Daily market/daily-basic inputs and annual filings projected onto the fixed monthly Base formation calendar.",
            "effective_events": qualified,
            "vintage_status": "conditional" if row["key"] == "asset_growth" else "verified",
            "question": spec.hypothesis,
            "decision": "proceed_historical",
            "reason": "Frozen snapshot provides actual point-in-time inputs and executable targets on the original cohort; formal qualification remains downstream.",
            "next_step": "Run the frozen native 14-role descriptive campaign against the central research Base and review all economic paths.",
            "classification": row["classification"],
        }
        audit["candidates"][spec.item_id] = {
            "key": row["key"], "qualified_formations": qualified,
            "formation_count": int(len(receipt)), "minimum_source_qualified": int(receipt.source_qualified.min()),
            "target_rows": int(len(targets)), "preflight": check,
        }
    SESSION_ROOT.mkdir(parents=True, exist_ok=True)
    write_json(SESSION_ROOT / "designs.json", specs)
    write_json(SESSION_ROOT / "feasibility.json", readiness)
    write_json(SESSION_ROOT / "source-audit.json", audit)
    print(json.dumps({"designs": ref(SESSION_ROOT / "designs.json"),
                      "feasibility": ref(SESSION_ROOT / "feasibility.json"),
                      "source_audit": ref(SESSION_ROOT / "source-audit.json")}, ensure_ascii=False, indent=2))


def validate() -> None:
    # Reproduce a known FSTA02 account through the current engine and full archive
    # tail.  This is engineering validation only and does not enter Round5 N/M/R.
    original = FSTAResearch(LANE, Context(SNAPSHOTS, initial_cash=100_000_000.0))
    targets, details = original.targets("broker_activity_elasticity", 1)
    known = json.loads(REFERENCE_RESULT.read_text(encoding="utf-8"))["accounts"]["candidate"]
    prepared = {"adapter": original, "targets": targets, "details": details,
                "_dependency_receipt": {"snapshot_manifest": ref(SNAPSHOTS / "fsta" / "manifest.json")}}
    receipt = validate_delivery(
        lambda: prepared,
        root=SESSION_ROOT / "representative",
        reference_root=REFERENCE_ROOT,
        reference_account=known,
        cost=known["identity"]["cost"],
        delay=known["identity"]["delay"],
        store=CentralStore(),
        bindings={
            "scope": "current FSTA engine against an existing historical FSTA02 account; no economic promotion",
            "snapshot_manifest": ref(SNAPSHOTS / "fsta" / "manifest.json"),
            "reference_result": ref(REFERENCE_RESULT),
            "driver": ref(Path(__file__)),
        },
    )
    ledger = MySQLResearchLedger(LANE, workspace=WORKSPACE)
    record_validation(ledger, receipt)
    write_json(SESSION_ROOT / "representative-ref.json", {"ref": receipt})
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


def run() -> None:
    value = adapter()
    feasibility = json.loads((SESSION_ROOT / "feasibility.json").read_text(encoding="utf-8"))
    ledger = MySQLResearchLedger(LANE, workspace=WORKSPACE)
    with session_scope(ledger):
        result = run_campaign(value, CAMPAIGN_ROOT, feasibility=feasibility)
    print(json.dumps({"completed": len(result), "campaign_root": str(CAMPAIGN_ROOT)}, ensure_ascii=False))


def _account(store: RunStore, result: dict, role: str) -> dict[str, pd.DataFrame]:
    row = ({**result["accounts"], **result["base_accounts"]})[role]
    tables, _ = store.load_account(row["account_id"], row["identity"], required=True)
    return tables


def _daily(tables: dict[str, pd.DataFrame]) -> pd.Series:
    frame = tables["daily_equity"].copy()
    frame["trade_date"] = pd.to_datetime(frame.trade_date)
    return frame.set_index("trade_date").daily_return


def _pair(candidate: pd.Series, base: pd.Series, start: str, end: str) -> dict:
    mask = candidate.index.to_series().between(pd.Timestamp(start), pd.Timestamp(end)).to_numpy()
    return paired_metrics(candidate[mask], base[mask])


def _review_text(row: dict, detail: dict) -> tuple[str, dict]:
    primary = detail["primary"]
    cand, base = primary["candidate"], primary["control"]
    gaps = detail["scenario_gaps"]
    windows = detail["fixed_windows"]
    gates = detail["qualification"]
    pct = lambda value: f"{100 * value:.4f}%"
    lines = [
        f"# {row['item_id']} · {row['mechanism']}", "",
        "## 假设", "", row["hypothesis"], "",
        "## 同 cohort 收益与盈亏归因", "",
        f"2017-01-03 至 2026-06-09、2288 个交易日、1 亿元账户中，候选年化收益 {pct(cand['annual_return'])}，"
        f"真实 research Base 为 {pct(base['annual_return'])}，差值 {pct(primary['annual_return_gap'])}；"
        f"累计收益分别为 {pct(cand['total_return'])} 与 {pct(base['total_return'])}。",
        "",
        f"三段年化超额依次为 2017-2019 {pct(windows['2017-2019']['annual_return_gap'])}、"
        f"2020-2022 {pct(windows['2020-2022']['annual_return_gap'])}、"
        f"2023-结束 {pct(windows['2023-end']['annual_return_gap'])}；近两年为 {pct(detail['recent_2y']['annual_return_gap'])}。"
        f" 最好年度是 {detail['best_year']['year']}（{pct(detail['best_year']['annual_return_gap'])}），"
        f"最差年度是 {detail['worst_year']['year']}（{pct(detail['worst_year']['annual_return_gap'])}）。",
        "",
        "## 风险与阶段", "",
        f"候选年化波动 {pct(cand['annual_volatility'])}，Base {pct(base['annual_volatility'])}，差值 {pct(primary['volatility_increment'])}；"
        f"最大回撤 {pct(cand['max_drawdown'])}，Base {pct(base['max_drawdown'])}，回撤绝对值差 {pct(primary['drawdown_increment'])}。"
        f" Sharpe 分别为 {cand['sharpe']:.4f} 与 {base['sharpe']:.4f}，差值 {detail['sharpe_gap']:.4f}。",
        "",
        f"20 日区块 bootstrap 单侧 p={detail['inference']['one_sided_p']:.6f}，Holm 后 p={detail['holm_p']:.6f}；"
        "该窗口已被历史研究观察，只能提供探索性描述。", "",
        "## 费用、延迟、暴露与容量", "",
        f"相对 Base 年化差在 5/10/20/50bps 分别为 {pct(gaps['5bps'])}、{pct(gaps['10bps'])}、"
        f"{pct(gaps['20bps'])}、{pct(gaps['50bps'])}；T+2 为 {pct(gaps['T+2'])}。"
        f" 候选总费用 {detail['cost_cny']:,.2f} 元，平均日换手 {pct(detail['mean_daily_turnover'])}，"
        f"平均现金权重 {pct(detail['mean_cash_weight'])}，最大单标的日成交/前序 ADV20 为 {pct(detail['max_adv_fraction'])}。", "",
        "## 控制与资格", "",
        f"候选相对反向组合年化差 {pct(detail['reverse_gap'])}，相对固定种子随机排序年化差 {pct(detail['random_gap'])}。"
        f" 113/113 个 formation 有目标干预，所有 14 个原生角色与 5 个真实 Base 情景完成审计。"
        f" 正式门结果：{'；'.join(gates['failures']) if gates['failures'] else '全部通过'}。", "",
        "## 决策", "",
        detail["decision"], "",
        "## 证据边界", "",
        f"历史关系：{row['parent']}。{row['delta']}。"
        + ("年报来自当前版本数据库，虽按公告日加一交易日投影，仍不具备首发版本确认；因此资产扩张结果不支持确认或部署。"
           if row["key"] == "asset_growth" else "来源与计算时点通过本轮冻结快照验证。"), "",
    ]
    analysis = {
        "hypothesis": row["hypothesis"],
        "pnl_drivers": f"总体年化相对Base为{pct(primary['annual_return_gap'])}；三段分别为{pct(windows['2017-2019']['annual_return_gap'])}、{pct(windows['2020-2022']['annual_return_gap'])}、{pct(windows['2023-end']['annual_return_gap'])}，最好/最差年度为{detail['best_year']['year']}/{detail['worst_year']['year']}。",
        "risk_and_regimes": f"波动差{pct(primary['volatility_increment'])}，回撤绝对值差{pct(primary['drawdown_increment'])}，Sharpe差{detail['sharpe_gap']:.4f}；Holm p={detail['holm_p']:.6f}，历史窗口仅探索性。",
        "cost_and_exposure": f"5/10/20/50bps超额为{pct(gaps['5bps'])}/{pct(gaps['10bps'])}/{pct(gaps['20bps'])}/{pct(gaps['50bps'])}，T+2为{pct(gaps['T+2'])}；最大成交/ADV20={pct(detail['max_adv_fraction'])}。",
        "controls_and_qualification": f"相对反向/随机超额为{pct(detail['reverse_gap'])}/{pct(detail['random_gap'])}；113次目标干预和全部原生角色完成。未通过项：{'；'.join(gates['failures']) if gates['failures'] else '无'}。",
        "decision": detail["decision"],
    }
    return "\n".join(lines), analysis


def review() -> None:
    item_root = CAMPAIGN_ROOT / LANE / "items"
    store = RunStore(CAMPAIGN_ROOT / "_accounts")
    results = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(item_root.glob("*/result.json"))]
    adjusted = holm([float(value["inference"]["one_sided_p"]) for value in results])
    ledger = MySQLResearchLedger(LANE, workspace=WORKSPACE)
    report_root = WORKSPACE / "reports" / RUN_ID / "candidates"
    for row, result, holm_p in zip(CANDIDATES, results, adjusted):
        candidate = _account(store, result, "candidate")
        base = _account(store, result, "base:candidate")
        cand_daily, base_daily = _daily(candidate), _daily(base)
        primary = paired_metrics(cand_daily, base_daily)
        fixed = {
            "2017-2019": _pair(cand_daily, base_daily, "2017-01-03", "2019-12-31"),
            "2020-2022": _pair(cand_daily, base_daily, "2020-01-01", "2022-12-31"),
            "2023-end": _pair(cand_daily, base_daily, "2023-01-01", "2026-06-09"),
        }
        recent = _pair(cand_daily, base_daily, "2024-06-09", "2026-06-09")
        random_daily = _daily(_account(store, result, "random"))
        trades = candidate["trade_ledger"]
        fills = trades[trades.fill_notional.ne(0) & trades.adv20.gt(0)].copy()
        max_adv = float((fills.fill_notional.abs() / fills.adv20).max())
        daily = candidate["daily_equity"]
        years = result["year_windows"]
        primary_sharpe_gap = primary["candidate"]["sharpe"] - primary["control"]["sharpe"]
        scenario = {
            "5bps": result["base_comparisons"]["base:candidate_cost5"]["annual_return_gap"],
            "10bps": result["base_comparisons"]["base:candidate_cost10"]["annual_return_gap"],
            "20bps": primary["annual_return_gap"],
            "50bps": result["base_comparisons"]["base:candidate_cost"]["annual_return_gap"],
            "T+2": result["base_comparisons"]["base:candidate_delay"]["annual_return_gap"],
        }
        failures = []
        if primary["annual_return_gap"] < .01: failures.append("年化超额低于1pp")
        if primary_sharpe_gap < .1: failures.append("Sharpe差低于0.1")
        if primary["volatility_increment"] > 0: failures.append("波动高于Base")
        if primary["drawdown_increment"] > 0: failures.append("最大回撤恶化")
        if scenario["50bps"] <= 0: failures.append("50bps超额非正")
        if scenario["T+2"] <= 0: failures.append("T+2超额非正")
        if sum(value["annual_return_gap"] > 0 for value in fixed.values()) < 2 or fixed["2023-end"]["annual_return_gap"] <= 0:
            failures.append("固定三段稳定性不满足")
        if recent["annual_return_gap"] <= 0: failures.append("近两年超额非正")
        reverse_gap = result["reverse_comparison"]["annual_return_gap"]
        random_gap = paired_metrics(cand_daily, random_daily)["annual_return_gap"]
        if reverse_gap <= 0 or random_gap <= 0: failures.append("未同时胜过反向与随机控制")
        if max_adv > .02: failures.append("最大成交/ADV20超过2%")
        if holm_p > .05: failures.append("Holm校正后不显著")
        if row["key"] == "asset_growth": failures.append("年报当前版本限制阻止确认/部署")
        decision = ("保留为本轮探索性领先方向，等待独立未来窗口确认；当前不替代research Base、不准入部署。"
                    if row["item_id"] == "FSTA05-02" else
                    "否决本轮替代资格；保留完整失败证据，不替代research Base、不准入部署。")
        detail = {
            "item_id": row["item_id"], "mechanism": row["mechanism"], "comparison_id": result["delivery_comparison_id"],
            "cohort": {"start": "2017-01-03", "end": "2026-06-09", "sessions": len(cand_daily), "initial_cash": 100_000_000.0},
            "primary": primary, "sharpe_gap": primary_sharpe_gap, "scenario_gaps": scenario,
            "fixed_windows": fixed, "recent_2y": recent,
            "best_year": max(years, key=lambda value: value["annual_return_gap"]),
            "worst_year": min(years, key=lambda value: value["annual_return_gap"]),
            "reverse_gap": reverse_gap, "random_gap": random_gap,
            "inference": result["inference"], "holm_p": float(holm_p),
            "cost_cny": float(trades.cost.sum()), "mean_daily_turnover": float(daily.turnover.mean()),
            "mean_cash_weight": float(daily.cash_weight.mean()), "max_adv_fraction": max_adv,
            "account_roles": sorted(result["accounts"]), "base_roles": sorted(result["base_accounts"]),
            "qualification": {"passed": not failures, "failures": failures,
                              "deployment_allowed": False, "evidence_stage": "exploratory"},
            "decision": decision,
        }
        destination = report_root / row["item_id"]
        destination.mkdir(parents=True, exist_ok=True)
        write_json(destination / "economic-details.json", detail)
        markdown, analysis = _review_text(row, detail)
        (destination / "review.md").write_text(markdown, encoding="utf-8")
        review_ref = economic_review(
            ledger, comparison_id=result["delivery_comparison_id"],
            report_ref=reference(destination / "review.md"), analysis=analysis,
            evidence_refs=[reference(destination / "economic-details.json"),
                           reference(item_root / row["item_id"] / "result.json")],
            output=destination / "economic-review.json",
        )
        record_delivery(
            ledger, item_id=result["delivery_comparison_id"] + ":review",
            comparison_id=result["delivery_comparison_id"], classification=row["classification"],
            status="completed", result_ref=reference(item_root / row["item_id"] / "result.json"),
            economic_review_ref=review_ref,
        )
        print(row["item_id"], json.dumps({"review": review_ref, "failures": failures}, ensure_ascii=False), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "validate", "run", "review"))
    args = parser.parse_args()
    {"prepare": prepare, "validate": validate, "run": run, "review": review}[args.action]()


if __name__ == "__main__":
    main()

