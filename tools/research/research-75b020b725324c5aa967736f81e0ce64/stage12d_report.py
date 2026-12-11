"""Render R95 from authenticated service accounts and the frozen formation evidence."""
import json
from fractions import Fraction

from quant_research.core.experiment import canonical_hash
from ops.backtest_service.dynamic_round_report import table
from ops.backtest_service.publish_trend_round import _archive_files

from .stage12c import BUILD, ROOT, REPORT, TASK, read, stock
from .stage12d_ledger import collect


def p(x):
    return f"{x:.3%}" if x is not None else "—"


def mechanism_summary(trace, accounts):
    features={}
    for r, rows in trace["events"].items():
        a,b=rows["candidate"],rows["control"]
        def total(field,events=a):
            return sum(v[field] for v in events.values())
        places=sum(len(v["seats"]) for v in a.values())
        changes=sum(len(set(a[d]["seats"])-set(b[d]["seats"])) for d in a)
        if r.endswith("02"):
            features[r]=dict(priority_seat_observations=total("priority"),seat_observations=places,
                dates_with_priority_in_target=sum(v["priority"]>0 for v in a.values()),formation_dates=len(a),seats_different_from_control=changes)
        if r.endswith("03"):
            features[r]=dict(F_below_one=total("below_one"),seat_observations=places,share=total("below_one")/places)
        if r.endswith("04"):
            features[r]=dict(mean_shape_rank=total("shape_rank_sum")/places,mean_drift_rank=total("drift_rank_sum")/places,
                exposure_difference=accounts[r]["normal"]["exposure"]-accounts[r+"-control"]["normal"]["exposure"],
                mean_cash_difference_cny=accounts[r]["normal"]["mean_cash_cny"]-accounts[r+"-control"]["normal"]["mean_cash_cny"])
        if r.endswith("05"):
            n=sum(len(v["new"]) for v in a.values())
            features[r]=dict(breakout_entries=total("breakout_entries"),new_target_entries=n,true_breakout_share=total("breakout_entries")/n,
                fewer_exits=total("exits",b)-total("exits"),saved_annual_turnover=accounts[r+"-control"]["normal"]["turnover"]-accounts[r]["normal"]["turnover"],
                incremental_net_pnl_cny=100000*(accounts[r]["normal"]["total_return"]-accounts[r+"-control"]["normal"]["total_return"]))
    return features


def render():
    spec = read(ROOT/"protocol-freeze.json")
    score = read(REPORT/"scorecard.json")
    grades = read(REPORT/"diagnostics.json")
    cohorts, supp = collect()
    cont, early = (cohorts[s]["accounts"] for s in (stock.CONT, stock.EARLY))
    years = sorted(c for c in cohorts if c.startswith("cash_start_"))
    assert len(years) == 7
    weighted, annual, lines, early_rows, hurdles, flag_rows, supp_rows = {}, [], [], [], [], [], []
    verdicts, concentration = {}, {}
    for r,scenarios in cont.items():
        vals = [cohorts[y]["accounts"][r]["normal"] for y in years]
        weighted[r]=sum(v["annual_return"]*v["sessions"] for v in vals)/sum(v["sessions"] for v in vals)
        annual.append([r,*[p(v["annual_return"]) for v in vals],p(weighted[r])])
        m=scenarios["normal"]
        flags=grades.get(r,{}).get("flags",{})
        c3=flags.get("C3",{})
        cap=10 if r.startswith("TS95-05") else 12
        lines.append([r,*map(p,(m["calendar_cagr"],m["total_return"],m["max_drawdown"],scenarios["cost"]["calendar_cagr"],scenarios["delay"]["calendar_cagr"])),
            f'{m["turnover"]:.3f}',("≤8 preferred, ≤10" if cap==10 else "≤12") if flags else "—",
            ("fail" if m["turnover"]>cap else "within ceiling, above 8" if cap==10 and m["turnover"]>8 else "pass") if flags else "—",
            m["fills"],m["zero_quantity_seats"],m["zero_quantity_empty_seats"],
            json.dumps(m["unfilled_by_reason"]),p(c3.get("unrounded_return_margin")),p(c3.get("bootstrap_se"))])
        if not flags:
            continue
        peer,=spec["controls"][r]
        e,=[x for x in score["passives"] if x["role"]==r and x["cohort"]==stock.EARLY]
        b=e["theory"]
        early_rows.append([r,spec["roles"][r]["step"],p(early[r]["normal"]["calendar_cagr"]),p(b["calendar_cagr"]),
            p(e["funded_full"]["calendar_cagr"]),p(e["funded_top20"]["calendar_cagr"]),e["early_gate"]])
        c1,c2=flags["C1"],flags["C2"]
        official, = [x["metrics"] for x in score["accounts"] if x["cohort"]==stock.CONT and x["scenario"]=="normal" and x["role"]==r]
        concentration[r] = {}
        for key in ("asset_pnl", "year_pnl"):
            positive = sorted(((asset,pnl) for asset,pnl in official[key].items() if pnl>0),key=lambda item:-item[1])
            denominator = sum(v for _,v in positive)
            concentration[r][key] = [dict(name=k,pnl_cny=v,share=v/denominator) for k,v in positive[:5]]
        ex=c2.get("exclusion")
        checks=dict(continuous=m["calendar_cagr"]>=.30,independent_years=weighted[r]>=.30,
            cost=scenarios["cost"]["calendar_cagr"]>=.25, delay=scenarios["delay"]["calendar_cagr"]>=.25,
            cost_vs_control=scenarios["cost"]["total_return"]>=cont[peer]["cost"]["total_return"],
            delay_vs_control=scenarios["delay"]["total_return"]>=cont[peer]["delay"]["total_return"],
            excess=c3["unrounded_return_margin"]>c3["bootstrap_se"],early=e["early_gate"],
            neighborhood=c1.get("neighbor_mean") is not None and c1["neighbor_mean"]>=.25,
            loo=c1.get("loo",{}).get("net_excess",0)>0,exclusion=(c2.get("top_asset_share") or 0)<=.5 or
            bool(ex and ex["calendar_cagr"]>0 and ex["net_excess"]>ex["bootstrap_se"]))
        lives={v["incumbent"]:v["decision"] for v in score["incumbents"] if v["role"]==r and v["cohort"]==stock.CONT}
        verdicts[r]=dict(checks=checks,passes_economic_hurdles=all(checks.values()),
            option_b="pending_hard_gate_verification" if all(checks.values()) else "miss",live=lives)
        hurdles.append([r,", ".join(k for k,v in checks.items() if not v) or "all passed",lives["family_mix"]["qualified"],lives["t43"]["qualified"]])
        flag_rows.append([r,*[flags[f"C{i}"]["status"] for i in range(1,11)],flags["C5"]["effective_n"],flags["C6"]["patch_depth"]])
        for label, item in [*c1.get("neighbors",{}).items(),("LOO",c1.get("loo")),("C2",ex)]:
            if item:
                supp_rows.append([r,label,item.get("day",item.get("symbol","—")),p(item["calendar_cagr"]),p(item["net_excess"]),p(item["bootstrap_se"]),item["run_id"]])
    blind=read(ROOT/"service/cash_start_2024/formation/formation.json")["details"]["blind_ledger_check"]
    assert blind==read(ROOT/"u7-fee-check/cash_start_2024-blind-ledger.json")
    def floor(rows):
        return dict(count=sum(v["fractional_postings"] for v in rows),shares_exact=str(sum((Fraction(v["fractional_sum_ratio"]) for v in rows),Fraction())))
    formation_evidence, mechanisms = {}, {}
    for cohort in cohorts:
        path = ROOT/("mechanism-readback.json" if cohort == stock.CONT else cohort+"-mechanism-readback.json")
        record = read(path)
        assert record["cohort"] == cohort and record["grid_sha256"] == canonical_hash(read(ROOT/"studies"/(cohort+"-grid.json")))
        mechanisms[cohort] = mechanism_summary(record,cohorts[cohort]["accounts"])
        formation_evidence[cohort] = dict(stock.session.reference(path), **stock.file_reference(path))
    features = mechanisms[stock.CONT]
    boundary=read(ROOT/"u7-fee-check/stage12d-scope.json")
    summary=dict(task_id=TASK,build_sha256=BUILD,cohorts=cohorts,supplements=supp,verdicts=verdicts,annual=weighted,
        main_new=270,main_reused=108,expected_economic_reviews=45,blind_ledger=blind,boundary=boundary,mechanisms=mechanisms,
        concentration=concentration,formation_evidence=formation_evidence,
        main_fractional_floor=floor(cohorts.values()),all_new_fractional_floor=floor([*cohorts.values(),*supp.values()]))
    runs=[[c,v["run_id"],v["trial_id"],v["definition_sha256"],v["artifact"]["sha256"],v["artifact"]["bytes"]] for c,v in cohorts.items()]
    sections=["# R95 沪深 A 股趋势研究","## 方案 B 与实盘 A+C",
        table(["候选","未通过或缺证的方案 B 项目","family_mix 可点名","t43 可点名"],hurdles),
        "按未舍入账户值逐项判断。独立年度户按交易会话数加权。已曝光窗口均为开发历史。","## 连续账户",
        table(["角色","日历 CAGR","累计净收益","最大回撤","50 bps CAGR","+1 日 CAGR","年双边换手","换手预算","预算判定","成交笔数","正权重零请求席位","其中空仓零手席位","有请求未成交原因","对直对累计净差","C3 SE"],lines),
        "## 独立年度户",table(["角色",*[y[-4:] for y in years],"会话加权年化"],annual),
        "## 2015–2019 日历净 CAGR",table(["候选","调仓会话","候选","同频理论全池","资金全池","资金前 20","早段门"],early_rows),
        "## 连续户形成与成交",*[f"- {r}  {json.dumps(v,ensure_ascii=False)}" for r,v in features.items()],
        "## 全段 C1–C10",table(["候选",*[f"C{i}" for i in range(1,11)],"C5 累计 N","C6 深度"],flag_rows),
        "## 已触发补测",table(["候选","补测","日期或证券","CAGR","对照净差","C3 SE","运行 ID"],supp_rows) if supp_rows else "五个候选均未触发补测。",
        "## 形成、费用与账表","九窗四世界目标与物理前缀逐格通过。2024-01-02 至 2024-03-07 的 42 会话五候选正常、U6、U7 原生订单、成交、现金及持仓摘要相同。2022 诊断的 27 行订单经济条款相同。历法平移跨越过户费及印花税调整日，末日现金与净值各差 63.20946760950028 元。诊断原件 SHA-256 为 "+boundary["historical_boundary"]["sha256"]+"。",
        f"主批 270 个新账户加 108 个逐户验证的 R94 被动账户，五候选九窗共 45 项复盘。主批新户零碎股 {summary['main_fractional_floor']}，含补测全部新户 {summary['all_new_fractional_floor']}。",
        "## 服务回执",table(["窗口","运行 ID","Trial","定义 SHA-256","归档 SHA-256","字节"],runs),
        "[逐格账户与实盘压力](scorecard.json) · [逐项诊断](diagnostics.json) · [关口二核验](gate2-handoff.md) · [中央结案与墙钟](closeout.json)"]
    misses = sum(row["option_b"]=="miss" for row in verdicts.values())
    nominees = {name:sum(row["live"][name]["qualified"] for row in verdicts.values()) for name in ("family_mix","t43")}
    verdict = (f"五个候选中 {misses} 个未达到方案 B。相对 family_mix 可点名 {nominees['family_mix']} 个，"
               f"相对 t43 可点名 {nominees['t43']} 个。TS95-05 连续户年双边换手为 {cont['TS95-05']['normal']['turnover']:.2f} 倍，"
               f"直对为 {cont['TS95-05-control']['normal']['turnover']:.2f} 倍。两者日历净 CAGR 分别为 "
               f"{p(cont['TS95-05']['normal']['calendar_cagr'])} 和 {p(cont['TS95-05-control']['normal']['calendar_cagr'])}。")
    sections.insert(1,verdict)
    eq=[r for r in cont if r.startswith("Passive-equal-")]
    if all(cont[r]["normal"]["fills"]==0 for r in eq):
        sections.insert(sections.index("## 独立年度户"),"连续户两个全池等权被动角色均为零成交。10 万元分摊到全池后，正权重目标未买到整手，资金保持现金。早段表另列同频理论收益。")
    snapshot=ROOT/"stage12d-summary.json"
    stock.immutable(snapshot,summary)
    ledger=stock.MySQLResearchLedger("trend_following",workspace=ROOT.parents[2])
    snapshots=[snapshot,REPORT/"scorecard.json",REPORT/"diagnostics.json",ROOT/"stage12d-formation.json"]
    _archive_files(ledger.store,snapshots)
    sections.append("## NAS 核验摘要\n\n"+table(["证据","SHA-256","字节"],[[path.name,stock.file_reference(path)["sha256"],path.stat().st_size] for path in snapshots]))
    (REPORT/"README.md").write_text("\n\n".join(sections)+"\n",encoding="utf8")
    (REPORT/"gate2-handoff.md").write_text("\n\n".join([sections[0]+" · Gate 2",verdict,sections[3],table(["窗口","运行 ID","Trial","定义 SHA-256","归档 SHA-256","字节"],runs),
        "连续账户运行 ID 为 "+cohorts[stock.CONT]["run_id"]+"。\n\n"+sections[sections.index("## 已触发补测")+1]])+"\n",encoding="utf8")
    append_binding_note()
    return summary


def append_binding_note():
    link = ROOT/"central/period-evidence-link.json"
    if not link.exists():
        return
    note = ("\n## 中央发布修复\n\n原周期计划仅登记签字提案和特征审计。原收集器因缺少协议和目标索引直接引用而拒收。"
            "经用户授权，中央发布按派发前目标事件、九窗研究定义、原周期计划与作业创建时间核对追加关联。"
            "本次补登发生在收益已知后。原窗口、目标、账户及 Rust 构建保持原身份。关联凭据 SHA-256 为 "
            +stock.file_reference(link)["sha256"]+"。\n")
    for name in ("README.md","gate2-handoff.md"):
        path = REPORT/name
        body = path.read_text(encoding="utf8")
        if note not in body:
            path.write_text(body+note,encoding="utf8")

