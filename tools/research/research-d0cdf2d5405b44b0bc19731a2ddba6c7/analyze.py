"""Write six evidence-tied economic explanations, one finished comparison at a time."""
from pathlib import Path
import sys
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN="research-d0cdf2d5405b44b0bc19731a2ddba6c7"
ART=ROOT/"artifacts/research-sessions"/RUN;REPORT=ROOT/"reports"/RUN
d=read_json(ART/"active-designs.json")["definitions"][int(sys.argv[1])-1]
item=d["item_id"];folder=ART/"candidates"/item;out=folder/"evaluation";rp=REPORT/"candidates"/item
review=read_json(out/"development-review.json");result=read_json(out/"result.json")
audit=read_json(rp/"mechanism-audit.json");roles=review["roles"];summary=review["account_summary"]["roles"]
def pct(x):return f"{x*100:.3f}%"
def pp(x):return f"{x*100:+.3f}pp"
def ret(role,variant):return roles[role+":"+variant]["metrics"]["annual_return"]
def metrics(role):return roles[role+":normal"]["metrics"]
def gap(ref,variant):return review["comparisons"][ref+":"+variant]["annual_return_gap"]
def pnl(role):
 x=summary[role+":normal"]["periods"]["full_cohort"]["asset_pnl_cny"]
 return "、".join(f"{k} {v:+.2f}元" for k,v in sorted(x.items(),key=lambda z:-abs(z[1]))[:6])
def asset_delta():
 a=summary["information:normal"]["periods"]["full_cohort"]["asset_pnl_cny"]
 b=summary["matched:normal"]["periods"]["full_cohort"]["asset_pnl_cny"]
 vals={k:a.get(k,0)-b.get(k,0) for k in set(a)|set(b)}
 return "、".join(f"{k} {v:+.2f}元" for k,v in sorted(vals.items(),key=lambda z:-abs(z[1]))[:5])
def weights(role,period):
 x=summary[role+":normal"]["periods"][period]
 return "、".join(f"{k} {pct(v)}" for k,v in sorted(x["mean_asset_weights"].items(),key=lambda z:-z[1])[:4])
def gate(ref,variant):
 e=result["gates"][ref+":"+variant]["evidence"]
 power=e["power_planning"]["power_for_1pp"]
 return f"目标{e['interventions']}、对应实际有效成交{e['effective_interventions']}、活动收益日{e['active_days']}、1pp设计功效{pct(power) if power is not None else '不可估'}"
participation=result["required_sleeve_participation"]["information:normal"]["required_instruments"]
fills="、".join(f"{k} {v['mode']}：新信号买入{v['new_signal_buys']}次、持有{v['holding_days']}日" for k,v in participation.items())
control_participation=result["required_sleeve_participation"]["matched:normal"]["required_instruments"]
control_fills="、".join(f"{k} {v['mode']}：新信号买入{v['new_signal_buys']}次、持有{v['holding_days']}日" for k,v in control_participation.items())
bw=review["bad_windows"]["matched:normal"]
normal=metrics("information");control=metrics("matched");base=metrics("deployed")
p1=summary["information:normal"]["periods"]["new_rule"]
p2=summary["matched:normal"]["periods"]["new_rule"]
normal_delta=gap("matched","normal");cost_delta=gap("matched","cost");delay_delta=gap("matched","delay")
base_delta=gap("deployed","normal")
all_parent=all(gap("matched",v)>0 for v in ("normal","cost","delay"))
all_base=all(gap("deployed",v)>0 for v in ("normal","cost","delay"))
if all_parent and all_base:
 verdict="本窗口三情景同时优于必要控制与真实Base，留下组合线索"
elif all_parent:
 verdict="本窗口三情景虽优于必要控制，但未同时超越真实Base"
else:
 verdict="本窗口未能在三情景持续超越必要控制"
bad=review["bad_windows"]["matched:normal"]
analysis={
 "hypothesis":d["hypothesis"]+" 直接检验："+d["formula"]+" 历史判断："+d["history"]+
  f" 收益盲目标差见目标审计，原生执行{fills}。形成/持有变化是描述性路径数，不能替代event_blocks_v2或独立功效。",
 "pnl_drivers":f"普通年化候选{pct(ret('information','normal'))}、必要控制{pct(ret('matched','normal'))}、真实Base{pct(ret('deployed','normal'))}；候选对控制{pp(normal_delta)}、对Base{pp(base_delta)}。"+
  f"全期候选原生载体净贡献：{pnl('information')}。对控制原生载体贡献差：{asset_delta()}。这些是组合路径贡献，受持仓、现金与费用共同影响，不能单独归为信息信号因果效应。",
 "risk_and_regimes":f"普通候选年化波动{pct(normal['annual_volatility'])}、最大回撤{pct(normal['max_drawdown'])}；必要控制{pct(control['annual_volatility'])}/{pct(control['max_drawdown'])}，Base{pct(base['annual_volatility'])}/{pct(base['max_drawdown'])}。"+
  f"成本候选收益{pct(ret('information','cost'))}、延迟候选{pct(ret('information','delay'))}。对控制普通最差20日为{bad['start']}至{bad['end']}，主动日收益和{pct(bad['sum_daily_active_returns'])}，仅是已暴露路径诊断。",
 "cost_and_exposure":f"普通候选{roles['information:normal']['filled_orders']}笔、原生费用{roles['information:normal']['fees_cny']:.2f}元；控制{roles['matched:normal']['filled_orders']}笔/{roles['matched:normal']['fees_cny']:.2f}元。"+
  f"20bps候选费用{roles['information:cost']['fees_cny']:.2f}元，对控制{roles['matched:cost']['fees_cny']:.2f}元；费用已在净收益内，不重复扣除。"+
  f"全期平均现金候选{pct(roles['information:normal']['mean_cash_weight'])}、控制{pct(roles['matched:normal']['mean_cash_weight'])}；新规则同账切片{p1['sessions']}日候选/控制现金{pct(p1['mean_cash_weight'])}/{pct(p2['mean_cash_weight'])}，候选主要持仓{weights('information','new_rule')}，控制{weights('matched','new_rule')}。"+
  "相同目标总仓与事前协方差上限不保证事后现金、风险、整数手或费用相同，故净差包含资产池和敞口效应。",
 "controls_and_qualification":f"候选、强控制、真实每日部署Base三角色在同609日、5万元空仓分别完成普通/20bps/T+2共九个原生账户；候选必要载体实施检查通过（{fills}）；必要控制按事前声明的参与方式核验（{control_fills}）。"+
  f"对控制普通{gate('matched','normal')}，成本{gate('matched','cost')}；对Base普通{gate('deployed','normal')}，成本{gate('deployed','cost')}。"+
  f"三情景对控制年化差依次{pp(normal_delta)}、{pp(cost_delta)}、{pp(delay_delta)}；目标事件、成交事件、活动日和统计功效各守原义，四项原资格门均未通过。PIT首发、精确开盘容量和未来独立确认仍未认证。",
 "decision":f"{verdict}；候选对控制普通/成本/延迟差分别{pp(normal_delta)}、{pp(cost_delta)}、{pp(delay_delta)}。"+
  f"原门未通过且历史窗口已暴露，不能认证研究Base或替代每日部署。当前判断只限这一冻结定义；未排除现金、持仓、载体机会成本与费用差。最小改变判断的检查是新合法独立观察按同公式核实际成交、费用、风险及原1pp/80%功效，并同时完成PIT/容量/未来确认；失败边界为该冻结机制在本窗口的组合价值，不能扩展否定整个家族。"
}
if d["kind"] == "commodity_direct_exposure":
 analysis["pnl_drivers"] += (" 同一商品强势进入状态有292个原始交易目标日；直接买工业商品全期原生净贡献-5424.03元，"
  "旧父金属股-3163.09元。商品替代减少了收益，而候选普通现金41.169%低于父46.132%，"
  "且费用2207.28元高于父2089.87元，不能把差额单独归给商品信号预测失败。")
 analysis["decision"] += (" 仅延迟情景对直接父+2.669pp，但对真实Base仍-1.766pp；"
  "普通/20bps对父分别-1.907/-2.629pp，历史局部优势不构成晋级。")
if d["kind"] == "broker_market_risk_appetite":
 analysis["pnl_drivers"] += (" 广谱股市代理让券商原生净贡献从旧父+1159.21元变成-2893.69元，"
  "银行从旧父-1115.36元变成+1074.47元；两端贡献反向，合计与换仓/仓位路径均需一起解释。")
 analysis["cost_and_exposure"] += (" 新规则段候选切换59次、父33次，普通费用多432.58元；"
  "两者全期现金67.081%和66.125%接近，但风险封顶后的实际敞口并不逐日相同。")
 analysis["decision"] += (" 延迟对直接父+0.857pp但对真实Base-3.704pp；"
  "普通/20bps对父-1.563/-2.681pp，广谱风险偏好代理在此冻结窗未改善金融选择。")
if d["kind"] == "steel_input_margin":
 analysis["pnl_drivers"] += (" 钢铁载体全期原生净贡献候选+260.79元、对照-1794.59元，"
  "但十年债候选+1415.22元低于对照+3038.72元，现金34.633%高于对照25.451%。"
  "工业期货ETF仅是投入压力代理，不是钢铁企业实际采购价；仓位与国债机会成本未排除。")
 analysis["decision"] += (" 普通/20bps对钢铁自身趋势控制分别+0.356/+0.400pp、"
  "且普通回撤较轻，但T+2反而-2.280pp；对真实Base普通-0.252pp、T+2-2.077pp。"
  "这保留已暴露路径的配置线索，不能因局部成本优势越过1pp/80%及未来确认门。")
if d["kind"] == "equity_stress_duration":
 analysis["pnl_drivers"] += (" 五年券全期原生净贡献-604.40元，而候选十年券+1846.60元、"
  "固定十年券控制+4817.58元；其差包含换出十年券的机会成本及交易费用。")
 analysis["cost_and_exposure"] += (" 新规则段候选五年/十年券占比约28.444%/61.233%、切换59次、费用2582.48元；"
  "固定十年券持有模式同期无切换和新增费用。原生全期普通费用候选2794.48元、控制212.00元。")
 analysis["decision"] += (" 固定511260本轮原生重算普通/20bps/T+2为2.912%/2.437%/3.248%；"
  "候选0.014%/-6.844%/0.554%，三情景全面损失，尤其20bps比固定债低9.281pp。"
  "股市压力可作为待研究信息，但这条久期切换实现和额外费用不值得在旧窗口重扫阈值。")
if d["kind"] == "gold_bond_covariance":
 analysis["pnl_drivers"] += (" 黄金ETF实际持有且全期原生净贡献+492.59元；候选十年债+3723.30元，"
  "固定债控制+4817.58元。增加黄金同时少持国债，现金从7.617%升至19.727%，"
  "所以相对固定债的净差包含持仓与现金机会成本。")
 analysis["cost_and_exposure"] += (" 负协方差原始状态100日、金债篮子切换17次，实际黄金正持有99日；"
  "普通全期原生费用候选742.58元对控制212.00元，新规则段黄金均重仅2.996%、现金20.889%。"
  "两项100份整手与真实新买在原生账户检查通过。")
 analysis["decision"] += (" 候选普通/20bps/T+2为2.432%/0.818%/2.965%，均高于真实Base的对应收益，"
  "但均低于更简单的固定511260 2.912%/2.437%/3.248%；相对固定债普通-0.480pp、"
  "成本-1.620pp、延迟-0.284pp。对控制目标事件6、对应有效成交5，连原12事件门也未到；"
  "分散的组合路径价值和负协方差信息增量须分开判断。")
write_json(rp/"analysis.json",analysis)
print({"item":item,"judgment":verdict,"normal_control_gap_pp":round(normal_delta*100,3),
       "cost_control_gap_pp":round(cost_delta*100,3),"delay_control_gap_pp":round(delay_delta*100,3),
       "normal_base_gap_pp":round(base_delta*100,3),"analysis_ref":session.reference(rp/"analysis.json")})