"""FIRE59 candidate table, readable closeout and central conclusion."""
from quant_research.adapters.storage import read_json, write_json
from study import OUT, REPORT, RUN

ITEMS=[f"FIRE59-{i:02}" for i in range(1,6)]


def pct(value):
    return f"{100*value:.3f}%"


def pp(value):
    return f"{100*value:+.3f}"


def main():
    progress=read_json(REPORT/"receipts/task-progress-final.json")
    inventory=read_json(REPORT/"receipts/account-inventory.json")
    assert progress["ready"] and (progress["N"],progress["M"],progress["R"])==(5,5,5)
    assert inventory["role_paths"]==105 and inventory["reference_cells_inherited"]==1872
    data=[read_json(OUT/"analysis"/item/"metrics.json") for item in ITEMS]
    rows=[]
    for m in data:
        by={v["role"]:v for v in m["roles"]}
        cash=m["cash_bridges"]
        rows.append({
            "item_id":m["item_id"],"mechanism":m["name"],
            "candidate_annual_return":by["candidate"]["annual_return"],
            "candidate_volatility":by["candidate"]["annual_volatility"],
            "candidate_drawdown":-by["candidate"]["max_drawdown"],
            "control_annual_return":by["control"]["annual_return"],
            "parent_annual_return":by["parent"]["annual_return"],
            "reverse_annual_return":by["reverse"]["annual_return"],
            "deployed_base_annual_return":by["base:candidate"]["annual_return"],
            "control_gap":m["comparisons"]["control"]["normal"]["annual_return_gap"],
            "parent_gap":m["comparisons"]["parent"]["normal"]["annual_return_gap"],
            "base_gap":m["comparisons"]["base:candidate"]["normal"]["annual_return_gap"],
            "withdrawal_terminal_nav_cny":by["candidate_withdrawal"]["terminal_nav_cny"],
            "withdrawal_total_wealth_cny":by["candidate_withdrawal"]["total_wealth_cny"],
            "double_cost_withdrawal_terminal_nav_cny":by["candidate_withdrawal_cost"]["terminal_nav_cny"],
            "double_cost_withdrawal_total_wealth_cny":by["candidate_withdrawal_cost"]["total_wealth_cny"],
            "withdrawal_net_paid_coverage":cash[0]["net_paid_coverage"],
            "double_cost_net_paid_coverage":cash[1]["net_paid_coverage"],
            "reserve_breach_days":by["candidate_withdrawal"]["reserve_breaches"],
            "double_cost_reserve_breach_days":by["candidate_withdrawal_cost"]["reserve_breaches"],
            "forced_sales":by["candidate_withdrawal"]["forced_sales"],
            "double_cost_forced_sales":by["candidate_withdrawal_cost"]["forced_sales"],
            "qualification_eligible":m["qualification"]["eligible"],
            "review":str(REPORT/"candidates"/m["item_id"]/"review.md"),
        })
    assert all(not r["qualification_eligible"] for r in rows)
    write_json(REPORT/"candidate-summary.json",{
        "run_id":RUN,"round_number":59,"N":5,"M":5,"R":5,
        "reference_cells_inherited":1872,"reference_recomputed":0,"items":rows})
    lines=[
        "# FIRE59：已付现金分配与真实现金流约束",
        "",
        f"中央任务 `{RUN}` 已完成5个不同候选、5次原生同cohort完整比较及5份经济复盘；N/M/R=5/5/5。1872/1872长期参考格继承，旧参考重算0。正式替代与新认证Base均0，生产不变。",
        "",
        "2022-01-04—2025-12-31共969会话、100万元各角色空仓起账，17个每60会话形成日。研究角色50%股票、35%和15%国债ETF；真实部署Base每日carry、资产池不同。下表为已发生费税后的普通情景；所有候选还实际执行双费、T+2、提款及双费提款、反向负控，逐项复盘见链接。",
        "",
        "| 候选 | 净年化 | 波动 | 回撤幅度 | 对control/pp | 对parent/pp | 对真实Base/pp |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(f"| [{r['item_id']} {r['mechanism']}](candidates/{r['item_id']}/review.md) | {pct(r['candidate_annual_return'])} | {pct(r['candidate_volatility'])} | {pct(r['candidate_drawdown'])} | {pp(r['control_gap'])} | {pp(r['parent_gap'])} | {pp(r['base_gap'])} |")
    lines += [
        "",
        "01历史实付强度动态分袖比同名单等权少0.777pp普通年化；虽税后实付现金略多，股票付款与市值集中度均更高、提款财富少26,012元，反向规则更强。02补齐列示经营付款后败给旧局部式及同分母CFO。03混合分配/利息实付覆盖在旧窗财富胜两个同源控制，但实付覆盖仅12.387%，低于FCF/资产parent的20.467%；[因果措辞补注](candidates/FIRE59-03/attribution-correction.md)与原件并存。04双向借款/综合偿债重叠代理、05经营净现金相对投资收回代理均有局部正向财富差，但反向规则更强。五项均败真实Base且未过原资格函数。",
        "",
        "| 候选 | 提款末NAV/元 | NAV+已付提款财富/元 | 双费提款末NAV/财富/元 | 净实付覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(f"| {r['item_id']} | {r['withdrawal_terminal_nav_cny']:,.2f} | {r['withdrawal_total_wealth_cny']:,.2f} | {r['double_cost_withdrawal_terminal_nav_cny']:,.2f} / {r['double_cost_withdrawal_total_wealth_cny']:,.2f} | {pct(r['withdrawal_net_paid_coverage'])} / {pct(r['double_cost_net_paid_coverage'])} | {r['reserve_breach_days']}/{r['double_cost_reserve_breach_days']} | {r['forced_sales']}/{r['double_cost_forced_sales']} |")
    lines += [
        "",
        "净实付覆盖=(已实际到账现金−已发生股息税)/已付提款；卖出本金与应收不计，费税已入NAV。05普通提款复合年化3.042%低于CFO/资产control的3.150%，而固定提款后的终值财富高12,722元；日收益复合年化与提款后财富是不同口径，收益发生的先后路径可使排序不同，不能称各情景全面胜control。",
        "",
        f"{inventory['role_paths']}个角色路径、{inventory['unique_account_identities']}个唯一账户身份及{inventory['physical_manifests']}个物理manifest已从原账回读。五项的目标预检、代表Base七步验证通过；目标差异不是实际成交、来源发布或独立功效。全部新现金流字段是Tushare当前修订版，首发PIT和未来独立样本缺证；不放宽原风险、提款或正式资格门。",
        "",
        "[冻结计划](plan.md)、[五项逐项复盘](candidates/)、[机器摘要](candidate-summary.json)、[执行复盘](process-review.md)、[中央最终进度](receipts/task-progress-final.json)、[归档回读](receipts/archive.json)可核。后续获授权FIRE轮须从中央领取新task60。",
    ]
    (REPORT/"README.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    process=[
        "# FIRE59 执行与证据边界",
        "",
        "前驱FIRE58中央任务completed，领取新task59，继承1872长期参考格、旧参考重算0。先读前驱五份经济复盘及其措辞/辅助分类更正；原首版历史搜索误带本轮--run而documents扫描0，原件留存。收益前补不带--run的16份同lane字段及机制检索，并按命中SHA回读NAS原文；无精确命中只限登记词法，不称新颖性证明。",
        "",
        "复用FIRE58已按SHA核验的2019—2024年报源帧；本轮安全读取cashflow_vip补实际借款、偿债、混合分配利息及收回投资现金，40页分页到终页。首次分页TLS EOF失败manifest保留，续接v2成功；源字段按公司/报告期对齐，在相同可见旧字段逐值无差。当前供应商修订版不是原始首发PIT，缺值排除。源帧194个5会话网格日、真正研究17个60会话形成日；首拟长期经营资产处置现金在首形成日同业池为空，原池审计保留，收益前改为不同经济载体的投资收回总现金，不把它叫同一机制调阈值。",
        "",
        "父收益前审读草案v1—v4及实现框架，01从固定收入仓位改为已付现金强度的动态两袖分配；02同分母CFO控制；03—05经济口径限于真实报表字段。正式plan、设计和study.py在生成任何本轮目标/收益前冻结。原生目标/实施预检及代表Base七步验证通过。首项campaign第一次调用因round_scope漏登记被guard拦在账户前，失败栈留痕；同中央task用continue --input补正式范围后重试成功，冻结经济公式不变。旧执行/失败不抹除。",
        "",
        "五个比较严格顺序：每次完整账户后立即读取21个角色、真实订单/仓位/现金/NAV、费税、来源集中度、提款桥、年度坏期、必要对照与原资格函数，并登记经济复盘，再运行下一项。03初始复盘把负收益单边control说成排除低分母因果，表述过强；原review及原机器对象不改，另用同comparison关联有效补注。05年化与提款终值排序不一致按口径分别写。五项没有正式替代或新认证Base。",
        "",
        "研究历史窗已暴露；真实Base每日carry及不同资产池保留原账，理论国债参考仅为容量例外下机会成本。阶段计时source_audit实际混合来源、历史补检、父审和代码准备，不回填；后续implementation_freeze、representative_validation、candidate_comparison与final_audit_archive按真实边界。中央N/M/R、NAS内容哈希及异目录完整角色回读在最终回执。生产、本金及科学门不变；不宣称零错误、长期alpha或独立确认。",
    ]
    (REPORT/"process-review.md").write_text("\n".join(process)+"\n",encoding="utf-8")
    conclusion=(
        "FIRE59 completed five distinct native 1m-CNY same-cohort comparisons and five registered economic reviews; "
        "1872/1872 long-reference cells inherited without recomputation. Settled-cash sleeve allocation loses same-name "
        "equal weight; listed operating-payment surplus loses old partial and same-denominator CFO controls. Mixed "
        "distribution/interest cash cover leads its two source-pool controls in historical wealth but has much lower "
        "actual paid-cash withdrawal coverage than FCF/assets and fails original risk/PIT/future-sample gates. "
        "Borrow/repayment overlap and operating-vs-investment-recovery proxies fail their reverse controls. All five "
        "trail the true deployed Base and original qualification; the linked FIRE59-03 wording correction preserves "
        "the initial review. No formal replacement or newly certified Base; production unchanged. Next FIRE round "
        "requires new task60."
    )
    write_json(REPORT/"conclusion.json",{"conclusion":conclusion})
    print("FIRE59 summary, process review and conclusion written",flush=True)


if __name__=="__main__":
    main()
