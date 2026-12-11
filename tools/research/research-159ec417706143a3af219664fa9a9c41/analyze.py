"""Write six evidence-tied economic explanations, one finished comparison at a time."""
from pathlib import Path
import sys
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN="research-159ec417706143a3af219664fa9a9c41"
ART=ROOT/"artifacts/research-sessions"/RUN;REPORT=ROOT/"reports"/RUN
d=read_json(ART/"active-designs.json")["definitions"][int(sys.argv[1])-1]
item=d["item_id"];folder=ART/"candidates"/item;out=folder/"evaluation";rp=REPORT/"candidates"/item
review=read_json(out/"development-review.json");result=read_json(out/"result.json")
audit=read_json(rp/"mechanism-audit.json");roles=review["roles"];summary=review["account_summary"]["roles"]
CODES={
 'style_risk_budget': {'159915.SZ','510880.SH'},
 'downside_gold_reserve': {'159919.SZ','518880.SH'},
 'regional_spillover': {'159919.SZ'},
 'liquidity_drought': {'159919.SZ'},
 'failed_open_gap': {'159919.SZ'},
}
def pct(x):return f"{x*100:.3f}%"
def pp(x):return f"{x*100:+.3f}pp"
def ret(role,variant):return roles[role+":"+variant]["metrics"]["annual_return"]
def metrics(role):return roles[role+":normal"]["metrics"]
def gap(ref,variant):return review["comparisons"][ref+":"+variant]["annual_return_gap"]
def pnl(role):
 x=summary[role+":normal"]["periods"]["new_rule"]["asset_pnl_cny"]
 x={k:v for k,v in x.items() if k in CODES[d['kind']]}
 return "、".join(f"{k} {v:+.2f}元" for k,v in sorted(x.items(),key=lambda z:-abs(z[1]))[:6])
def asset_delta():
 a=summary["information:normal"]["periods"]["new_rule"]["asset_pnl_cny"]
 b=summary["matched:normal"]["periods"]["new_rule"]["asset_pnl_cny"]
 vals={k:a.get(k,0)-b.get(k,0) for k in CODES[d['kind']]}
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
  f"新规则段实际策略载体原生净贡献：{pnl('information')}。对控制新规则段策略载体净贡献差：{asset_delta()}。这些是组合路径贡献，受持仓、现金与费用共同影响，不能单独归为信息信号因果效应。",
 "risk_and_regimes":f"普通候选年化波动{pct(normal['annual_volatility'])}、最大回撤{pct(normal['max_drawdown'])}；必要控制{pct(control['annual_volatility'])}/{pct(control['max_drawdown'])}，Base{pct(base['annual_volatility'])}/{pct(base['max_drawdown'])}。"+
  f"成本候选收益{pct(ret('information','cost'))}、延迟候选{pct(ret('information','delay'))}。对控制普通最差20日为{bad['start']}至{bad['end']}，主动日收益和{pct(bad['sum_daily_active_returns'])}，仅是已暴露路径诊断。",
 "cost_and_exposure":f"普通候选{roles['information:normal']['filled_orders']}笔、原生费用{roles['information:normal']['fees_cny']:.2f}元；控制{roles['matched:normal']['filled_orders']}笔/{roles['matched:normal']['fees_cny']:.2f}元。"+
  f"20bps候选费用{roles['information:cost']['fees_cny']:.2f}元，对控制{roles['matched:cost']['fees_cny']:.2f}元；费用已在净收益内，不重复扣除。"+
  f"全期平均现金候选{pct(roles['information:normal']['mean_cash_weight'])}、控制{pct(roles['matched:normal']['mean_cash_weight'])}；新规则同账切片{p1['sessions']}日候选/控制现金{pct(p1['mean_cash_weight'])}/{pct(p2['mean_cash_weight'])}，候选主要持仓{weights('information','new_rule')}，控制{weights('matched','new_rule')}。"+
  "同日真实Base仓位尺度与共同事前协方差上限不保证两角色原生现金、风险、整数手或费用相同，故净差包含资产池和敞口效应。",
 "controls_and_qualification":f"候选、强控制、真实每日部署Base三角色在同609日、5万元空仓分别完成普通/20bps/T+2共九个原生账户；候选必要载体实施检查通过（{fills}）；必要控制按事前声明的参与方式核验（{control_fills}）。"+
  f"对控制普通{gate('matched','normal')}，成本{gate('matched','cost')}；对Base普通{gate('deployed','normal')}，成本{gate('deployed','cost')}。"+
  f"三情景对控制年化差依次{pp(normal_delta)}、{pp(cost_delta)}、{pp(delay_delta)}；目标事件、成交事件、活动日和统计功效各守原义，各项原资格门结果见原评价表。PIT首发、精确开盘容量和未来独立确认仍未认证。",
 "decision":f"{verdict}；候选对控制普通/成本/延迟差分别{pp(normal_delta)}、{pp(cost_delta)}、{pp(delay_delta)}。"+
  f"原门未通过且历史窗口已暴露，不能认证研究Base或替代每日部署。当前判断只限这一冻结定义；未排除现金、持仓、载体机会成本与费用差。最小改变判断的检查是新合法独立观察按同公式核实际成交、费用、风险及原1pp/80%功效，并同时完成PIT/容量/未来确认；失败边界为该冻结机制在本窗口的组合价值，不能扩展否定整个家族。"
}
raw=audit['raw_formation']
notes = {
 'style_risk_budget': ('固定全红利是本项必要控制而非AER232-04精确父；新规则从单腿低波选择变成两腿协方差连续风险预算。',
                      '本冻结候选三情景输固定红利；动态成长份额的组合亏损与增加的费用、较低现金及红利机会成本共同限制机制主张。'),
 'downside_gold_reserve': ('同股票回撤预算的无条件黄金控制与AER231-01冻结代码26,796目标格逐一相同；左尾13日黄金均值不是已证明的未来保险。',
                           '左尾保险若留现金节费，同时可能损失黄金上涨；需同看两端。'),
 'regional_spillover': ('159920只为港股价格信息源，交易资产仍为159919；原始早期预警、风险封顶后目标和真实成交必须分开。',
                        '港股先跌可能是地域特有冲击，不能仅凭原始触发日归因于传染。'),
 'liquidity_drought': ('159919原始成交额是ETF二级市场成交额千元，不能当净流出、成分股换手或精确T+1开盘深度。',
                       '原始收缩状态与风险封顶后目标/成交不同，需同看现金、价格波动控制和费用。'),
 'failed_open_gap': ('raw_open/raw_pre_close与raw_close/raw_open仅为T收盘后可观察的原始报价形态；除权分红/复权口径未独立排除，不是纯隔夜总收益、新闻或资金流。',
                     '日内高开回落原始次数不能代替封顶后仓位差与实际成交。'),
}
analysis['hypothesis'] += ' ' + notes[d['kind']][0]
analysis['decision'] += ' ' + notes[d['kind']][1]
if d['kind'] == 'style_risk_budget':
 w=raw['growth_minvar_weight']
 analysis['controls_and_qualification'] += f" 收益盲连续成长权重均值{pct(w['mean'])}，范围{pct(w['min'])}—{pct(w['max'])}；固定红利控制不交易成长。"
 analysis['pnl_drivers'] += (f" 新规则段成长候选净贡献{p1['asset_pnl_cny'].get('159915.SZ',0):+.2f}元/控制{p2['asset_pnl_cny'].get('159915.SZ',0):+.2f}元，"
  f"红利候选{p1['asset_pnl_cny'].get('510880.SH',0):+.2f}元/控制{p2['asset_pnl_cny'].get('510880.SH',0):+.2f}元；"
  "这与原生现金/费用一起解释负差，不能单独归因于协方差估计。")
elif d['kind'] == 'downside_gold_reserve':
 analysis['controls_and_qualification'] += f" 左尾条件真/假天数{raw['gold_tail_active']['counts']}；精确旧父目标核同，实际黄金买持见原生参与。"
 analysis['pnl_drivers'] += (f" 新规则段黄金候选{p1['asset_pnl_cny'].get('518880.SH',0):+.2f}元/精确父{p2['asset_pnl_cny'].get('518880.SH',0):+.2f}元，"
  f"股票候选{p1['asset_pnl_cny'].get('159919.SZ',0):+.2f}元/父{p2['asset_pnl_cny'].get('159919.SZ',0):+.2f}元；"
  "少持黄金与风险缩放下的股票暴露变化共同压低净值，普通费用差较小，不能把失败单独归为换手。")
else:
 analysis['controls_and_qualification'] += (f" 原始分支差{raw['candidate_parent_different_raw_days']}日，"
  f"但封顶后对照目标事件{audit['final_target']['target_activity']['matched']['interventions']}次；"
  "原始日数不等于成交事件或设计功效。")
if d['kind'] == 'regional_spillover':
 analysis['controls_and_qualification'] += (f" 原始港股先跌且内地未跌{raw['early_shock_days']}日、内地自身下跌{raw['domestic_stress_days']}日；"
  f"风险封顶后对照目标仅{audit['final_target']['target_activity']['matched']['target_active_days']}活动目标日、7块事件；"
  "实际成交及功效只按原生评价。")
 analysis['pnl_drivers'] += (f" 新规则段沪深300净贡献候选{p1['asset_pnl_cny'].get('159919.SZ',0):+.2f}元/控制{p2['asset_pnl_cny'].get('159919.SZ',0):+.2f}元；"
  "组合差伴随更高现金、稍低费用与不同减仓时点，不能独立识别港股传染预测。")
if d['kind'] == 'liquidity_drought':
 analysis['controls_and_qualification'] += (f" 原始成交额收缩{raw['amount_contraction_days']}日、价格波动压力{raw['price_vol_stress_days']}日，"
  f"两者状态相异{raw['candidate_parent_different_raw_days']}日；封顶后最终差异仅"
  f"{audit['final_target']['target_activity']['matched']['target_active_days']}个目标活动日，原7块目标事件/实际成交见评价器。")
 analysis['pnl_drivers'] += (f" 新规则段沪深300净贡献候选{p1['asset_pnl_cny'].get('159919.SZ',0):+.2f}元/价格波动控制"
  f"{p2['asset_pnl_cny'].get('159919.SZ',0):+.2f}元；候选现金仅略高、普通费用略高，"
  "差异主要落在持仓时点的损益路径，不能把成交额解释为净流出或开盘深度。")
if d['kind'] == 'failed_open_gap':
 analysis['controls_and_qualification'] += (f" 原始高开回落{raw['failed_open_gap_days']}日，普通收盘上涨控制{raw['simple_rally_days']}日；"
  f"封顶后仅{audit['final_target']['target_activity']['matched']['target_active_days']}目标活动日和10块目标事件，"
  "有效成交与功效仍按原评价器，不以原始形态日数替代。")
 analysis['pnl_drivers'] += (f" 新规则段沪深300净贡献候选{p1['asset_pnl_cny'].get('159919.SZ',0):+.2f}元/控制"
  f"{p2['asset_pnl_cny'].get('159919.SZ',0):+.2f}元；候选原始减仓较少、实际股票均重更高，"
  "交易笔数与费用更低，尤其高成本情景的优势有明显节费成分，不能识别为高开失败信息alpha。")
write_json(rp/'analysis.json',analysis)
print({'item':item,'judgment':verdict,'normal_control_gap_pp':round(normal_delta*100,3),
       'cost_control_gap_pp':round(cost_delta*100,3),'delay_control_gap_pp':round(delay_delta*100,3),
       'normal_base_gap_pp':round(base_delta*100,3),'analysis_ref':session.reference(rp/'analysis.json')})