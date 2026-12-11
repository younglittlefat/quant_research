from pathlib import Path
from quant_research.adapters.storage import read_json
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
rows=read_json(REPORT/'summary.json')['descriptive_comparisons'];progress=read_json(REPORT/'acceptance-progress.json');consumption=read_json(REPORT/'receipts/account-consumption.json')
assert progress['N']==5 and progress['M']==progress['R']==5 and progress['ready']
def pct(x):return f'{x*100:.3f}%'
def pp(x):return f'{x*100:+.3f}'
lines=['# AER224：五项真实比较与经济复盘','',f'中央任务 `{RUN}`，lane轮号224，分支 `codex/research-20260926-aer224`。本轮完成五个不同机制、每项九个真实账户及全部六项经济复盘；中央 **N/M/R=5/5/5、ready=true**。无正式替代、无新增认证研究Base、无生产变更。01预筛没有目标差异，未登记试验、未计算账户、未计入五项；追加06补足历史改进名额。','',
'同cohort为2021-07-01—2023-12-29共609交易日，5万元空仓独立起账，100份整手、最低5元佣金；普通5bps/T+1、成本20bps/T+1、延迟5bps/T+2。每个候选及必要控制使用真实每日Base当期总仓位和各自63日协方差向下风险封顶，不强行匹配事后现金/波动。历史全已暴露；只能作开发描述性比较，不能叫样本外。','',
'真实普通Base为年化收益0.624%／年化波动6.698%／最大回撤-12.301%；成本Base年化-5.155%，T+2为1.518%。下表收益、波动为年化百分数，回撤为负百分数，差为年化百分点。','',
'|候选与复盘|普通收益／波动／回撤|必要控制普通收益|普通对控制差|成本收益／对控制差|T+2收益／对控制差|对控制目标／有效／功效|','|---|---:|---:|---:|---:|---:|---:|']
for x in rows:
 m=x['metrics'];i=m['information:normal'];g=x['gates']['matched:normal'];a=x['comparisons']
 lines.append(f"|[{x['item_id']} {x['name']}](candidates/{x['item_id']}/review.md)|{pct(i['annual_return'])}／{pct(i['annual_volatility'])}／{pct(i['max_drawdown'])}|{pct(m['matched:normal']['annual_return'])}|{pp(a['matched:normal']['annual_return_gap'])}|{pct(m['information:cost']['annual_return'])}／{pp(a['matched:cost']['annual_return_gap'])}|{pct(m['information:delay']['annual_return'])}／{pp(a['matched:delay']['annual_return_gap'])}|{g['interventions']}／{g['effective_interventions']}／{pct(g['power_for_1pp'])}|")
lines+=['','两项历史改进使用真正的强父：06对AER223-06 quiet切换、02对AER223-08无死区领先者；[逐格目标核验](receipts/direct-parent-target-identity.json)证明两个必要控制的609×44目标与旧冻结生成函数完全相同，零旧账户重放。06普通/成本增加收益但T+2劣化；02有真实减少切换与成本的证据，但绝对收益负且部分风险变差。两者都未通过真实Base及原资格门。独立03序列状态、04尾部损失集中度及灵活05协方差配置按各自机制移除/同池强对照分析，不从单一正差推断alpha。','',
'以下为普通情景原生account_summary v2，两段分母含零持仓日。新规则T+1段自2021-10-08起545日；T+2自2021-10-11起544日，都是原账户切片，没有重新起账。类别来源缺失保留unknown，持仓按明确代码解释。原生commission_cny含最低佣金与不利滑点，不重复扣费。','',
'|候选|全期现金候选／控制|新规则现金候选／控制|普通费用候选／控制（元）|新规则候选最大绝对净贡献占比|','|---|---:|---:|---:|---:|']
for x in rows:
 v=read_json(ART/'candidates'/x['item_id']/'evaluation/development-review.json');ss=v['account_summary']['roles'];i=ss['information:normal']['periods'];c=ss['matched:normal']['periods']
 lines.append(f"|{x['item_id']}|{pct(i['full_cohort']['mean_cash_weight'])}／{pct(c['full_cohort']['mean_cash_weight'])}|{pct(i['new_rule']['mean_cash_weight'])}／{pct(c['new_rule']['mean_cash_weight'])}|{v['roles']['information:normal']['fees_cny']:.2f}／{v['roles']['matched:normal']['fees_cny']:.2f}|{pct(i['new_rule']['largest_absolute_contribution_share'])}|")
lines+=['','最大贡献占比分母是实际资产净损益绝对值和，不是组合净利润。每项review列出全期和新规则期的持仓、现金、成本、贡献与年度坏阶段；mechanism-audit.json另核实际持仓切换。实际切换次数、交易笔数、源日期数都不替代event_blocks_v2事件和统计功效。','',
'本轮选题为2历史改进、2独立探索、1灵活配置。已精确检索中央历史并逐SHA恢复AER223原件，读取I29自相关/下行风险与I38损失/协方差家族原公式，以及AER222固定债现金[独立勘误](../three-lane-research-20260925/historical-correction.md)。五项均如实列known-family variant，独立探索指经济构造独立于部署Base，不表示学术首创或完整历史覆盖。565个源文件SHA核验，四个机制载体加历史相关511010共五只源收益/报价609日无缺值；收益为小数总收益，原始报价为元/份。按T收盘前缀形成，首发版本与精确开盘深度仍未认证。','',
'原12目标及有效事件、42活动日、1pp MDE的80%设计功效、净收益/风险/费用压力、PIT/容量和未来确认门全部保持。四项普通/成本功效门逐候选实际计算，延迟描述性比较完成；没有运行新的独立确认，也没有取得其资格。资产池和现金差未排除时只作组合解释，不声称纯信号增量。逐项decision说明哪些旧判断增强、削弱或否定、未排除解释以及最小下一证伪条件。','',
'真实预筛及文字问题保留：[原计划](plan.md)、[追加计划](plan-extension.md)、[预筛说明](pre-return-clarification.md)、[追加标题勘误](title-clarification.md)。原01的最大目标差0导致原probe断言停止，随后保存无差异原件并另冻06，无候选账户被丢弃。I38旧JSON最初NAS blob查找未命中，后从中央内联原字段读出并分别记录原document SHA与提取件SHA；没有冒充字节相同。追加计划标题误沿用“五项”，真实追加仅06一项，原冻结字节不改。','',
f"研究实际[消费事件](receipts/account-consumption.json)：{consumption['research']['events']}角色路径、**{consumption['research']['new']} new／{consumption['research']['reused']} reused**、{consumption['research']['unique_account_ids']}唯一账户身份；代表验证另{consumption['representative']['new']} new／{consumption['representative']['reused']} reused。相同Base身份重复出现不表示复用了计算；NAS回读不计回测。代表七步验证通过，38项初始定向测试和12项扩展provider测试均通过，最终编译/交付回归见[最终验证](receipts/validation-final.json)。",'',
'五份账户bundle均经[NAS异目录SHA与原生账户全表回读](receipts/account-readback.json)。代码、冻结输入、历史原件、代表回执、失败与人读报告另有[支持包归档](receipts/support-archive.json)。中央[结案回执](receipts/closeout.json)关联最终任务时钟和归档回读；启动前阅读时间缺口不补造。只提交本run报告和一次性研究代码，未改公共src、AGENTS、生产或历史冻结原件。']
(REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
