"""Render R94's gate-2 handoff from the verified service receipts and frozen scorecard."""
from pathlib import Path

import numpy as np
import pandas as pd

from ops.backtest_service.dynamic_round_report import account, book, read, table


def write_handoff(root, report):
    spec = read(root / "protocol-freeze.json")
    build = read(root / "execution-environment.json")["build_sha256"]
    score = read(report / "scorecard.json")
    grades = read(report / "diagnostics.json")
    studies = read(root / "studies/studies.json")
    receipts = {c: read(root / "service" / c / "verified.json") for c in studies}
    for cohort, receipt in receipts.items():
        expected = {(r, s) for r in spec["roles"] for s in ("normal", "cost", "delay")}
        actual = [(a["role"], a["scenario"]) for a in receipt["accounts"]]
        plan = read(root / "service" / cohort / "service-plan.json")
        if (len(actual) != len(expected) or set(actual) != expected
                or receipt["formation_authenticated"] is not True or plan["task_id"] != spec["task_id"]
                or receipt["trial_id"] != plan["trial_id"] or receipt["build_sha256"] != build):
            raise ValueError(f"Incomplete funded account receipt for {cohort}")
    blind = read(root / "service/cash_start_2024/formation/formation.json")["details"]["blind_ledger_check"]
    worlds = blind["worlds"]
    if (worlds["normal"] != worlds["u6"] or worlds["normal"] != worlds["u7"]
            or set(worlds["normal"]) != set(spec["candidate_roles"])
            or any(v["cash_rows"] != 42 for v in worlds["normal"].values())):
        raise ValueError("Missing full blind ledger comparison")
    continuous = receipts["continuous_2020"]
    evidence = {(a["cohort"], a["role"], a["scenario"]): a for a in score["accounts"]}
    early = {v["role"]: v for v in score["passives"] if v["cohort"] == "early_2015_2019"}
    summaries, references, diagnostic_rows = [], [], []
    for role in spec["candidate_roles"]:
        normal, cost, delay = (evidence["continuous_2020", role, s] for s in ("normal", "cost", "delay"))
        metrics = normal["metrics"]
        annual = score["annual"][role]["session_weighted_annual"]
        flags = grades[role]["flags"]
        c1, c2, c3 = (flags[k] for k in ("C1", "C2", "C3"))
        a = account(continuous, role)
        orders, ledger = book(a, "orders"), book(a, "accounting")
        fills = orders[orders.fill_quantity.ne(0)]
        amounts = (fills.fill_quantity.abs() * fills.execution_price).groupby(fills.trade_date).sum()
        dates = pd.DatetimeIndex(ledger.trade_date)
        years = (dates[-1] - dates[0]).days / 365.25
        turnover = (amounts.reindex(ledger.trade_date, fill_value=0).to_numpy()
                    / np.r_[100000., ledger.reported_nav.to_numpy()[:-1]]).sum() / years
        passive = early[role]
        before = evidence["early_2015_2019", role, "normal"]["metrics"]
        neighbors = c1.get("neighbor_mean")
        loo = c1.get("loo", {}).get("net_excess")
        excluded = c2.get("exclusion")
        checks = {
            "连续": metrics["calendar_cagr"] >= .30, "七年度": annual >= .30,
            "50 bps": cost["metrics"]["calendar_cagr"] >= .25,
            "延迟": delay["metrics"]["calendar_cagr"] >= .25,
            "压力相对直对": all(s["metrics"]["total_return"] >= s["control_return"] for s in (cost, delay)),
            "普通净差": c3["unrounded_return_margin"] > c3["bootstrap_se"],
            "早段": passive["early_gate"], "邻域": neighbors is not None and neighbors >= .25,
            "LOO": loo is not None and loo > 0,
            "集中度剔除": (c2["top_asset_share"] or 0) <= .5 or (
                excluded and excluded["calendar_cagr"] > 0 and excluded["net_excess"] > excluded["bootstrap_se"]),
        }
        decision = "待关口 2 核实硬门，暂停前瞻登记" if all(checks.values()) else (
            "未通过或缺证：" + "、".join(k for k, v in checks.items() if not v))
        summaries.append([role, metrics["calendar_cagr"], annual, cost["metrics"]["calendar_cagr"],
                          delay["metrics"]["calendar_cagr"], c3["unrounded_return_margin"],
                          c3["bootstrap_se"], metrics["max_drawdown"], float(turnover), decision])
        references.append([role, before["total_return"], before["calendar_cagr"],
                           passive["theory"]["total_return"], passive["theory"]["calendar_cagr"],
                           passive["funded_full"]["total_return"], passive["funded_top20"]["total_return"],
                           passive["theory"]["limitation"] or "已估值", neighbors, loo,
                           c2.get("top_asset_share"), excluded and excluded["net_excess"]])
        for row in score["incumbents"]:
            if row["role"] == role and row["cohort"] == "continuous_2020":
                diagnostic_rows.append([role, row["incumbent"], row["candidate_normal"], row["incumbent_normal"],
                                        row["C3"]["bootstrap_se"], row["decision"]["qualified"],
                                        *(row["C3"]["status"] if i == 3 else flags[f"C{i}"]["status"]
                                          for i in range(1, 11))])
    sections = ["# R94 关口 2 核账交接",
                f"中央任务 `{spec['task_id']}`。默认 Rust 构建 `{build}`。"
                f"连续户 `{continuous['run_id']}`，归档 `{continuous['artifact']['sha256']}`。",
                "## 方案 B 同期实账",
                table(["候选", "连续日历 CAGR", "七年加权净年化", "50 bps CAGR", "延迟 CAGR",
                       "直对累计净差", "C3 SE", "连续最大回撤", "年双边换手倍数", "判断"], summaries),
                "## 早段参照与补测",
                table(["候选", "早段累计", "早段 CAGR", "理论全池累计", "理论全池 CAGR",
                       "10 万全池累计", "10 万前 20 累计", "理论估值", "邻域平均 CAGR", "LOO 净差",
                       "最大单股正利润份额", "剔除后净差"], references),
                "## 实盘 A+C",
                table(["候选", "实盘", "候选累计", "实盘累计", "C3 SE", "可点名",
                       *(f"C{i}" for i in range(1, 11))], diagnostic_rows),
                "全部收益、回撤与 C3 按小数披露。年双边换手按逐日买卖成交额绝对值之和除以前日净值，再按日历年折算。"]
    (report / "gate2-handoff.md").write_text("\n\n".join(sections) + "\n", encoding="utf8")


if __name__ == "__main__":
    task = Path(__file__).resolve().parent.name
    write_handoff(Path("artifacts/research-sessions") / task / "revisions/opening-valuation",
                  Path("reports") / task)
