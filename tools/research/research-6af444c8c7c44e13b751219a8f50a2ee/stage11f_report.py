"""Render R94's main-account and hurdle tables from verified ledgers and frozen diagnostics."""
from decimal import Decimal, localcontext
from fractions import Fraction
import json

from ops.backtest_service.dynamic_round_report import read, table
from resume_stage11d import DEST, REPORT, TASK
from resume_stage11e import BUILD

def percent(x):
    return f"{x:.3%}"

def render():
    spec = read(DEST / "protocol-freeze.json")
    score = read(REPORT / "scorecard.json")
    grades = read(REPORT / "diagnostics.json")
    ledgers = {c:read(DEST.parent / "stage11f" / (c + "-ledger.json")) for c in spec["periods"]}
    main = ledgers["continuous_2020"]["accounts"]
    early = ledgers["early_2015_2019"]["accounts"]
    years = sorted(c for c in ledgers if c.startswith("cash_start_"))
    assert len(years) == 7 and len(ledgers) == 9
    avg = {}
    annual_rows, early_rows, continuous_rows = [], [], []
    for role, accounts in main.items():
        values = [ledgers[y]["accounts"][role]["normal"] for y in years]
        avg[role] = sum(v["annual_return"]*v["sessions"] for v in values)/sum(v["sessions"] for v in values)
        annual_rows.append([role, *[percent(v["annual_return"]) for v in values], percent(avg[role])])
        freq = spec["roles"][role]["step"]
        full, = [r for r in spec["base_roles"] if spec["roles"][r]["signal"] == "equal" and spec["roles"][r]["step"] == freq]
        liq, = [r for r in spec["base_roles"] if spec["roles"][r]["signal"] == "liquidity" and spec["roles"][r]["step"] == freq]
        theory = read(DEST / "studies/early_2015_2019-theory.json")[full]
        assert not theory["limitation"]
        early_rows.append([role, freq, *map(percent, [early[role]["normal"]["calendar_cagr"], theory["calendar_cagr"],
                                                     early[full]["normal"]["calendar_cagr"], early[liq]["normal"]["calendar_cagr"]])])
        m = accounts["normal"]
        continuous_rows.append([role, *map(percent,[m["calendar_cagr"], m["total_return"], m["max_drawdown"],
                                accounts["cost"]["calendar_cagr"], accounts["delay"]["calendar_cagr"]]),
                                round(m["turnover"],3), m["fills"], m["zero_quantity_seats"],
                                json.dumps(m["unfilled_by_reason"], ensure_ascii=False)])
    blind = read(DEST / "service/cash_start_2024/formation/formation.json")["details"]["blind_ledger_check"]
    worlds = blind["worlds"]
    assert worlds["normal"] == worlds["u6"] == worlds["u7"] and set(worlds["normal"]) == set(spec["candidate_roles"])
    assert all(row["cash_rows"] == 42 for row in worlds["normal"].values())
    total = sum((Fraction(x["fractional_sum_ratio"]) for x in ledgers.values()),Fraction())
    with localcontext() as ctx:
        ctx.prec = 100
        shares = str(Decimal(total.numerator)/Decimal(total.denominator))
    count = sum(x["fractional_postings"] for x in ledgers.values())
    verdicts, hurdle_rows, flags_rows = {}, [], []
    for role in spec["candidate_roles"]:
        f = grades[role]["flags"]
        peer, = spec["controls"][role]
        m = main[role]
        c1,c2,c3 = [f[k] for k in ("C1", "C2", "C3")]
        ex = c2.get("exclusion") or {}
        early_gate, = [p["early_gate"] for p in score["passives"] if p["role"]==role and p["cohort"]=="early_2015_2019"]
        checks = dict(continuous=m["normal"]["calendar_cagr"] >= .30, annual=avg[role] >= .30,
                      cost=m["cost"]["calendar_cagr"] >= .25, delay=m["delay"]["calendar_cagr"] >= .25,
                      cost_vs_direct=m["cost"]["total_return"] >= main[peer]["cost"]["total_return"],
                      delay_vs_direct=m["delay"]["total_return"] >= main[peer]["delay"]["total_return"],
                      ordinary_excess=c3["unrounded_return_margin"] > c3["bootstrap_se"], early=early_gate,
                      neighborhood=c1.get("neighbor_mean") is not None and c1["neighbor_mean"] >= .25,
                      loo=c1.get("loo",{}).get("net_excess",0) > 0,
                      exclusion=(c2.get("top_asset_share") or 0) <= .5 or
                                  bool(ex and ex["calendar_cagr"]>0 and ex["net_excess"]>ex["bootstrap_se"]))
        live = {r["incumbent"]:r["decision"] for r in score["incumbents"] if r["role"]==role and r["cohort"]=="continuous_2020"}
        verdicts[role] = dict(checks=checks,option_b="requires_hard_gate_readback" if all(checks.values()) else "miss",live=live)
        hurdle_rows.append([role, percent(c3["unrounded_return_margin"]),percent(c3["bootstrap_se"]),
                            checks["cost_vs_direct"],checks["delay_vs_direct"],", ".join(k for k,v in checks.items() if not v and k not in ("neighborhood","loo")),
                            verdicts[role]["option_b"], live["family_mix"]["qualified"],live["t43"]["qualified"]])
        flags_rows.append([role,*[f["C"+str(i)]["status"] for i in range(1,11)],
                           f["C5"]["effective_n"],f["C6"]["patch_depth"],
                           percent(c2["top_asset_share"]),len(c1.get("neighbors",{})),
                           "已执行" if c1.get("loo") else "未触发","已执行" if ex else "未触发"])
    runs = [[c,x["run_id"],x["trial_id"],x["definition_sha256"],x["artifact"]["sha256"],
             x["fractional_postings"]] for c,x in ledgers.items()]
    summary = dict(task_id=TASK,build_sha256=BUILD, main_accounts=378,cohorts=ledgers,
                   prior_report=read(DEST.parent/"stage11f/superseded-report.json"),
                   annual=avg, blind_ledger=blind,diagnostics=grades,verdicts=verdicts,
                   fractional_postings=count,discarded_shares_exact=shares)
    (REPORT/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf8")
    sections = ["# R94 沪深 A 股趋势研究", "## 方案 B 与实盘 A+C",
        table(["候选","累计净差","C3 SE","50 bps 未倒挂","延迟未倒挂","未通过或未取得证据的门槛","方案 B","family_mix","t43"],hurdle_rows),
        "表中百分数仅用于展示。每项门槛使用未舍入原值。C3 使用 20 会话环形区块及 1,000 次重抽。直对的服务名以 -control 结尾，对应方案中的 01C 至 05C。Passive-liquidity-10/20 是各取流动性前 20 名、每 10/20 会话调仓的实账。",
        "## 2020 起连续户",table(["角色","普通 CAGR","累计净收益","最大回撤","50 bps CAGR","+1 日 CAGR","年双边换手倍数","成交笔数","正权重零请求席位","有请求未成交原因"],continuous_rows),
        "## 独立年度户",table(["角色",*[y[-4:] for y in years],"会话加权年化"],annual_rows),
        "## 2015–2019 独立户日历 CAGR",table(["角色","调仓会话","本户","理论全池","资金全池","资金流动性前 20"],early_rows),
        "## 全段诊断",table(["候选",*["C"+str(i) for i in range(1,11)],"C5 累计 N 下界",
                           "C6 深度","最大单股正利润份额","邻域补测数","LOO","C2 剔除"],flags_rows),
        f"2024 独立户前 42 会话的五候选原世界、U6 与 U7 账表摘要逐户一致。378 份公司行动账表共有 {count} 笔正零碎股余数，按账表所存浮点值精确求和为 {shares} 股。",
        "## 服务回执与中央结案",
        f"中央任务 `{TASK}`，默认服务 `four-lane-rust-3597cc297b69`。每行 42 个实账，各以 10 万元空仓起账。",
        table(["cohort","运行 ID","trial","定义 SHA-256","归档 SHA-256","零碎股笔数"],runs),
        "中央结案状态和最终墙钟见[结案回执](closeout.json)，逐项账表、补测及精确数值见[机器汇总](summary.json)。[实盘逐格比较](scorecard.json) · [补测及实盘判定](gate2-handoff.md)。"]
    (REPORT/"README.md").write_text("\n\n".join(sections)+"\n",encoding="utf8")

if __name__ == "__main__":
    render()

