"""Write six evidence-tied economic explanations, one finished comparison at a time."""
from pathlib import Path
import sys
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN="research-0df4abb9548a4e4192b90a07c4f0f467"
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
 return "、".join(f"{k} {v:+.2f}元" for k,v in sorted(vals.items(),key=lambda z:-abs(z[1])) if abs(v)>1e-8) or "各实际资产净贡献差均为零"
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
  f"三情景对控制年化差依次{pp(normal_delta)}、{pp(cost_delta)}、{pp(delay_delta)}；目标事件、成交事件、活动日和统计功效各守原义，各项原资格门结果见原评价表。PIT首发、精确开盘容量和未来独立确认仍未认证。",
 "decision":f"{verdict}；候选对控制普通/成本/延迟差分别{pp(normal_delta)}、{pp(cost_delta)}、{pp(delay_delta)}。"+
  f"原门未通过且历史窗口已暴露，不能认证研究Base或替代每日部署。当前判断只限这一冻结定义；未排除现金、持仓、载体机会成本与费用差。最小改变判断的检查是新合法独立观察按同公式核实际成交、费用、风险及原1pp/80%功效，并同时完成PIT/容量/未来确认；失败边界为该冻结机制在本窗口的组合价值，不能扩展否定整个家族。"
}
if d['kind'] == 'healthcare_sovereign_mix':
 analysis['hypothesis'] += ' 医疗与国债混合不同于前期医疗/消费双权益；一手约束使收益盲配比由50/50修订为10/90，原值和失败证据均保留。'
 analysis['decision'] += ' 本结果只回答该10/90异类资产配置，不能从收益推断主权债对医疗行业亏损的因果对冲。'
elif d['kind'] == 'metal_duration_drawdown':
 analysis['hypothesis'] += ' 159980确认为有色金属期货ETF，仅作为可交易工业金属期货价格代理；债券ETF价格下跌也不直接等于利率冲击。'
 analysis['decision'] += ' 本结果不识别通胀、煤价或实体金属需求的因果来源；还需对固定十年国债历史机会成本作解释。'
elif d['kind'] == 'duration_ladder':
 analysis['decision'] += ' 五年与十年都是国债ETF价格暴露；期限分散与风险封顶、整手现金共同改变收益，不能归因于真实利率曲线变动。'
elif d['kind'] == 'equity_cushion':
 analysis['cost_and_exposure'] = analysis['cost_and_exposure'].replace('相同目标总仓与事前协方差上限不保证事后现金、风险、整数手或费用相同', '两角色共用真实Base当日仓位尺度与同一事前风险上限，但候选权益比例随回撤在0到1之间变化，控制固定0.5，现金为各自余量；风险封顶和整数手又会改变实际现金、风险与费用')
 analysis['hypothesis'] += ' 收益盲整手检查否定股债余额方案后，保留原始失败记录，把余额修订为现金；15%预算与对照固定半仓未按回报调参。'
 analysis['decision'] += ' 本结果只能评估股票价格回撤控制与现金机会成本；按每日价格变动交易产生的净值差并非风险预算因果识别。'
elif d['kind'] == 'defense_stress_substitution':
 analysis['hypothesis'] += ' 512660是军工股票ETF，沪深宽基下跌仅代表价格压力，不是国防采购、财政拨款或政策现金流的观测。'
 analysis['decision'] += ' 与同压力日期国债控制比较，只约束军工权益替代主权债这一配置，不能把行业价格收益归因为公共采购。'
write_json(rp/'analysis.json',analysis)
print({'item':item,'judgment':verdict,'normal_control_gap_pp':round(normal_delta*100,3),
       'cost_control_gap_pp':round(cost_delta*100,3),'delay_control_gap_pp':round(delay_delta*100,3),
       'normal_base_gap_pp':round(base_delta*100,3),'analysis_ref':session.reference(rp/'analysis.json')})