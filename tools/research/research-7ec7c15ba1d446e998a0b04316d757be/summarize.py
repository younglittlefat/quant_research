"""Readable cross-candidate index; original native reviews remain unchanged."""
from pathlib import Path
from quant_research.adapters.storage import read_json, write_json, file_hash

ROOT=Path.cwd();RUN='research-7ec7c15ba1d446e998a0b04316d757be'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
definitions=read_json(ART/'frozen-designs.json')['definitions']
rows=[]
for d in definitions:
    out=ART/'candidates'/d['item_id']/'evaluation'
    native=read_json(out/'development-review.json');result=read_json(out/'result.json')
    rows.append({'item_id':d['item_id'],'name':d['name'],'trial_id':d['trial_id'],'classification':'variant',
      'hypothesis':d['hypothesis'],'formula':d['formula'],'history':d['history'],
      'cohort':{'start':'2021-07-01','end':'2023-12-29','sessions':609,'initial_cash':50000,'type':'exposed development'},
      'roles':native['roles'],'comparisons':native['comparisons'],'gates':result['gates'],
      'target_activity':result['target_activity'],'original_status':result['status'],'original_stop_stage':result['stop_stage'],
      'deployment_qualified':result['deployment_qualified'],
      'analysis':read_json(REPORT/'candidates'/d['item_id']/'analysis.json'),
      'evidence':read_json(REPORT/'candidates'/d['item_id']/'result-reference.json')})
write_json(REPORT/'metrics-index.json',{'run_id':RUN,'N':5,'M':5,'R':5,'review_rate':1.,'candidates':rows})
pct=lambda x:f'{x*100:.3f}%'
lines=['# Round8：AER 独立实机研究验收（AER219）','',
'已完成5个不同候选的完整同cohort比较，N/M/R=5/5/5、经济复盘100%。5项均为明确分类的已知家族变体，均未获得替代每日部署Base或认证最佳研究Base的资格；生产不变。',
'', '## Cohort、比较对象和真实账户','',
'2021-07-01至2023-12-29，共609个正式交易日，5万元空仓起账。包含2021下半年、2022与2023；这是已暴露开发期，不能称未来样本外。中心 target=deployed 的真实每日Base为 adaptive_etf_rotation_top1/current_rule_daily_prefix，保留44个原载体，中心没有认证研究冠军。',
'', '每候选采用其事前冻结信息公式与必要消融控制，在159915、159919、511260、518880四个可选ETF中选择；63日滚动输入、首个就绪日及每20个cohort交易日选择，原始组合为50%当日Base加50%Base总仓位的所选载体。候选与控制共同事前方差上限只下调、不加杠杆；部署Base不缩放。实际现金、100股整手、最低佣金和原容量审计完整保留。同事前风险限制不保证同实际现金或波动。',
'', '每项候选/部署Base/信息控制三角色×普通5bps/T+1、高费用20bps/T+1、延迟5bps/T+2，合计45个角色账户路径；不同账户身份的实数见NAS回读回执。所有订单、持仓、现金、NAV和收益归因保存。情景、控制、重复账户、代表验证不增加5个候选计数。',
'', '来源设计前核验565个市场原件SHA，1222日输入仅切取已冻结开发cohort；四载体该cohort无非正成交额，元数据/上市身份已读。新增Tushare调用0，原权限均在8000积分内。首次发布时间版本、精确开盘深度与未来确认仍未认证。',
'', '## 收益与风险','',
'收益和风险为百分比；差额为百分点（pp）；最大回撤越接近0越浅。费用是原生ETF账本实际commission_cny，不包含虚构的单列税费。',
'', '|候选|候选年化|Base年化|控制年化|候选−Base(pp)|候选−控制(pp)|候选/Base/控制波动|候选/Base/控制回撤|',
'|---|---:|---:|---:|---:|---:|---|---|']
for r in rows:
 roles=r['roles'];c,b,m=[roles[x+':normal']['metrics'] for x in ['information','deployed','matched']]
 lines.append(f"|{r['item_id']} {r['name']}|{pct(c['annual_return'])}|{pct(b['annual_return'])}|{pct(m['annual_return'])}|{(c['annual_return']-b['annual_return'])*100:.3f}|{(c['annual_return']-m['annual_return'])*100:.3f}|"+'/'.join(pct(x['annual_volatility']) for x in [c,b,m])+'|'+'/'.join(pct(x['max_drawdown']) for x in [c,b,m])+'|')
lines+=['','下表三元组为候选/Base/控制；原生逐年收益、资产归因、坏阶段和各情景完整指标见每项复盘。','','|候选|20bps年化|T+2年化|普通佣金CNY|普通平均现金|','|---|---|---|---|---|']
for r in rows:
 roles=r['roles'];groups=[]
 for v in ['cost','delay']:groups.append('/'.join(pct(roles[x+':'+v]['metrics']['annual_return']) for x in ['information','deployed','matched']))
 groups.append('/'.join(f"{roles[x+':normal']['fees_cny']:.2f}" for x in ['information','deployed','matched']))
 groups.append('/'.join(pct(roles[x+':normal']['mean_cash_weight']) for x in ['information','deployed','matched']))
 lines.append('|'+r['name']+'|'+'|'.join(groups)+'|')
lines+=['','## 逐候选经济结论','']
for r in rows:
 a=r['analysis'];lines+=['### '+r['item_id']+' '+r['name'],'',a['hypothesis'],'',a['pnl_drivers'],'',a['controls_and_qualification'],'',a['decision'],'',f"[完整经济复盘](candidates/{r['item_id']}/review.md)；[冻结计划](candidates/{r['item_id']}/plan.md)。"]
lines+=['','## Round8流程验收','',
'R8-1：本lane合同没有长期参考矩阵，新任务deliveries为空且新候选从0计数；未增加FIRE式矩阵要求。旧AER218五候选和历史账户未充当新研究，Base与信息控制未冒充候选。',
'', 'R8-2：先完成AER219-01的9账户、原生经济归因和六项解释，按冻结代码核对成交额加权财富锚、实际目标和费用后，才执行第二项；父任务已实际抽查首份，未发现需更改项。原时钟事件的严格先后见receipts/first-review-order.json。后4项逐项独立复盘，未复制首项经济结论。28次定期选择、24/4目标干预、19/4有效成交和545/506活动收益日分开报告。',
'', 'R8-3：沿用公共closeout批量归档、SHA验证和NAS回读；本任务最终真实连接/数量/耗时见receipts/closeout.json。AER规模与Round7 FIRE不同，不能用总耗时宣称固定提速倍数。',
'', '原12次干预、42活动收益日、1pp效果的80%开发功效等门槛完整保留。资格不足不再导致合法的描述性回测和经济复盘缺交；科学失败不是工程成功的掩盖，全部结果无正式替代资格。',
'', '初始preflight准确拒绝旧运行时与新公共代码不一致，只修订中央运行时身份，经济mandate SHA、历史、使用、曝光和确认均未改。其before/after与runtime-revision留存。代表账户prepare、replay、audit、精确comparison、report、NAS归档和异目录回读七步通过；最终5项未来数据扰动/风险边界测试通过。没有为报告重跑已有效候选。',
'', '首次设计前11个精确中心检索、9份历史原文及完整Round5定义已读；检索仍有2份AER104/105原件缺口且部分关键词截断，未命中不证明新颖性。旧半方差/偏度/普通量价/状态转移等直接定义在冻结前剔除。本轮5项如实标variant，不称5个全新经济来源。',
'', '接手只读阶段的三个小脚本/路径调用错误保存在preparation-errors.json：Windows rg参数、读取不存在的windows字段、storage_cli缺少out参数。均发生在经济计划前；修正调用后继续原准备，没有伪造来源成功或改研究结果。',
'', '## 归档与接续','',
'候选材料在本目录candidates下，研究代码在tools/research/<run_id>，大数据和日志在artifacts/research-sessions/<run_id>及NAS。evaluation五个内容包异目录恢复、所有成员SHA与45处原生账户表回读见receipts/account-readback.json；支持文件/历史/冻结代码归档映射见receipts/support-archive.json。最终中心session与closeout证明见receipts/closeout.json，若该回执尚未生成则本页不代替正式结案状态。',
'', '任务开始之前阅读等待的耗时未知；原任务总时钟完整保留，未标注阶段的间隔不补造为0。全部完成后父任务核验、合并、按SHA保全并清理临时worktree；本agent不自行删除。生产配置、真实账户和每日调度均未修改。',
'', '本轮无需新增代理/评分/表单。下一轮可依据当前原文选择不同的已就绪机制；既有5个精确定义的资格失败与暴露历史保持，不因换目录或经过时间重新取得资格。','']
(REPORT/'README.md').write_text('\n'.join(lines),encoding='utf-8')
print('Wrote Round8 AER report and metrics index from native results, without replay.')
