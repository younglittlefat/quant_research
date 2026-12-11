"""Readable cross-candidate index; original native reviews remain unchanged."""
from pathlib import Path
from quant_research.adapters.storage import read_json, write_json, file_hash

ROOT=Path.cwd();RUN='research-29693e0b47e345f1996b9d23d489f48f'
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
lines=['# Round5：AER 独立真实研究验收（AER218）','',
 '已完成 **5 个不同候选、5 个完整可比回测、5 份经济复盘（100%）**。公共 task-progress 为 N/M/R=5/5/5、ready=true。5 个候选均未获得替代每日部署 Base 或认证最佳研究 Base 的资格；生产策略未改。',
 '', '本轮目标是寻找可替代策略，并交付足够的可审查研究。没有赢家不等于没有完成研究；数量、复盘、归档和科学资格分别核验。第2与第5项在原目标干预门槛失败后仍依法完成全部描述性账户，是此次验收的关键实证。',
 '', '## 背景、独立性与计数', '',
 '从当前 AGENTS、公共 continuous-lane-research skill、中心 handoff 和历史原文自主选题。主任务没有提供经济答案；已有开发 fixture 只用于工程验收，未作为新策略来源。5 项都是已知家族的明确变体，不声称是5个全新 alpha 机制，也不是同公式参数扫描。',
 '', '使用正式 trial 冻结 descriptive_comparison_v1；每项在产生目标或收益前冻结公式、来源、Base、信息控制、609日 cohort、资金、费用、延迟及停止条件。五项计划的本地字节在首项执行前一并固定，SHA见 frozen-designs.json；正式中心逐项在各自执行前登记，没有宣称五项同时中心登记。',
 '', '每个候选含候选/真实部署Base/信息控制三角色×普通/高成本/延迟三情景，共45个角色账户路径、33个不同账户身份；共同Base只有3个不同身份。Base、控制、压力情景、代表验证与重复运行均不充候选数。没有失败账户被从经济复盘分母抹去。',
 '', '## Cohort 与数据', '',
 '同一已暴露开发窗口2021-07-01—2023-12-29，609个正式交易日，5万元空仓起账；包含2021下半年、2022和2023。按中心原生ETF引擎执行100股整手、最低费用、真实订单/持仓/现金/NAV与容量审计。普通5bps/T+1，成本20bps/T+1，延迟5bps/T+2；延迟属于描述性压力，不增加原4项功效比较数。',
 '', '比较对象是中心 target=deployed 对应的 adaptive_etf_rotation_top1/current_rule_daily_prefix，保留44个Base载体；中心不存在认证 research champion。前四候选在159915、159919、511260、518880四个已上市可选载体中选择，第五仅替换经核对同指数的159919/510300合计配置。没有把控制冒充真正Base。',
 '', '形成时只用截至当天收盘已观察的数据，至少63日滚动信息；20交易日固定选择节奏，非每天追选最优参数。共同事前协方差风险上限只下调、不加杠杆，实际现金与整手后风险另外复盘。5项未来数据扰动测试通过（provider-test-results.xml）；它们是计算验证，不计研究回测数。',
 '', '设计前实查565个保留市场文件SHA，原来源包 da402e7c75201527b1153605d34c8f7c4b0c0ca4de55d885f904086071b1d12e；共1222日的现有面板只使用冻结609日cohort。新增Tushare调用为0，未获取超出8000积分权限的数据。历史首发版本、精确开盘深度、未来确认仍未证明；不称未来样本外或具备部署权限。',
 '', '## 普通情景：收益与风险', '',
 '收益、波动与最大回撤列为百分数；收益差为百分点（pp）。负的最大回撤越接近0越浅。', '',
 '|策略|候选年化|Base年化|控制年化|候选−Base(pp)|候选−控制(pp)|候选/Base/控制波动|候选/Base/控制最大回撤|',
 '|---|---:|---:|---:|---:|---:|---|---|']
for r in rows:
    role=r['roles']; c,b,m=[role[x+':normal']['metrics'] for x in ['information','deployed','matched']]
    lines.append(f"|{r['item_id']} {r['name']}|{pct(c['annual_return'])}|{pct(b['annual_return'])}|{pct(m['annual_return'])}|{(c['annual_return']-b['annual_return'])*100:.3f}|{(c['annual_return']-m['annual_return'])*100:.3f}|"+'/'.join(pct(x['annual_volatility']) for x in [c,b,m])+'|'+'/'.join(pct(x['max_drawdown']) for x in [c,b,m])+'|')
lines+=['','## 压力与资金占用','','下表每个三元组均为候选/Base/控制；费用为普通账户CNY，现金为普通平均现金权重。完整9账户的累计收益、波动、回撤、Sharpe、订单和费用在各候选 review.md。','','|策略|20bps年化|T+2年化|普通费用CNY|普通平均现金|','|---|---|---|---|---|']
for r in rows:
    roles=r['roles']; groups=[]
    for variant in ['cost','delay']:groups.append('/'.join(pct(roles[x+':'+variant]['metrics']['annual_return']) for x in ['information','deployed','matched']))
    groups.append('/'.join(f"{roles[x+':normal']['fees_cny']:.2f}" for x in ['information','deployed','matched']))
    groups.append('/'.join(pct(roles[x+':normal']['mean_cash_weight']) for x in ['information','deployed','matched']))
    lines.append('|'+r['name']+'|'+'|'.join(groups)+'|')
lines+=['','## 五项经济结论与原资格','']
for r in rows:
    a=r['analysis'];lines += ['### '+r['item_id']+' '+r['name'],'',a['hypothesis'],'',a['pnl_drivers'],'',a['controls_and_qualification'],'',a['decision'],'',f"详见 [完整经济复盘](candidates/{r['item_id']}/review.md) 和 [冻结计划](candidates/{r['item_id']}/plan.md)。"]
lines+=['','## 流程验收、原错误与改进建议','',
 '原12次目标/有效干预、42个活动收益日、1pp效应所需80%开发功效及晋级条件全部保留。前四项原功效不通过；第2项控制只有9次目标/8次有效干预，第5项相对Base/控制只有3/5次。第5项开发功效数值很高也不能绕过必要干预数，原promotion_power_certified仍为false。',
 '', '初始preflight准确拒绝新Round5运行时代码与中心旧冻结身份不一致。第一次本轮运维封装未捕获这个预期异常，在候选执行前退出；随后只修改新运维封装的异常保存，按授权修订运行时身份（version146→147）。mandate SHA、原试验、累计使用、曝光和确认未改；preflight-before/after及runtime-revision原件随支持包保留。代表性真实账户的prepare→replay→audit→comparison→report→archive→readback全链通过才执行候选。5项正式经济试验没有执行中断/修订参数/换窗口补救。',
 '', 'AER 本次没有暴露需要拦住交付的公共工程缺陷；以下是有证据的小范围Round6建议，不另造研究框架：',
 '', '1. 补齐历史原件缺口：本轮12次精确检索的代表覆盖为243篇选中、233篇实际搜索，有10篇旧原件缺失或尺寸与档案不符；覆盖未完整，未命中不能证明新颖。先按现有NAS索引修复缺失/错误映射，无法恢复则显式标记缺口，继续复用现有search，不建新评分或数据库。path efficiency与Amihud旧精确定义经原文命中后已在目标前排除，未计入5候选。',
 '', '2. 在现有经济复盘中把“收益增量”和“闲置现金带来的风险下降”并列展示即可。前四项共同事前风险上限仍产生明显不同实际现金（例如第4候选63.93%、控制4.08%）；本轮已逐项解释。若要证明纯信息增益，后续应另行冻结有明确经济意义的暴露匹配控制，不把任意现金差自动判为账户无效，也不事后补调本轮控制。',
 '', '3. 继续把低活动结果作为可复盘描述证据，不用缩短窗口、换参数或把日数当事件来凑晋级。本轮已经达到数量要求；下一轮需根据新的可用信息与原文决定方向，不能把本轮5项改名字重开。',
 '', '## 归档、接续与计时','',
 '产物按 reports/<run>/candidates/AER218-01..05 分目录，研究实现按 tools/research/<run>/，账户和大日志在 artifacts/research-sessions/<run>/；未向docs根堆放一次性研究文件。机器摘要 metrics-index.json 可直接被主Round5文档引用。',
 '', '5个原生evaluation内容包已在NAS登记，并真实恢复到 independent-readback/AER218-01..05；逐文件SHA、33个账户身份的45处原生账表manifest、609日行数已回读。回执见 receipts/account-readback.json。代码、冻结方向/计划/provider、检索原文、版本修订和所有报告由 finalize.py support 使用现有freeze_tree/restore_tree归档；映射保留原path/SHA，不改旧引用。其支持包回执为 receipts/support-archive.json。',
 '', '最终 task-delivery/closeout 使用中心MySQL operational_review + NAS对象，正式回执见 receipts/closeout.json（由closeout成功后写入）；结案函数会再次读账户、校验5/5/5及100%复盘，并验证中心回读。清理worktree由父任务在合并后完成，必须先验证主工作区按这些SHA可恢复；本子任务不自行删除目录。',
 '', '操作计时采用现有session_scope和阶段日志；任务建立前的接手阅读时间未观测，不能填0。人工判断与没有阶段标注的间隔按原计时口径保留，最终完整性和阶段汇总以中心closeout回执为准。',
 '', '复现入口：从本工作区根设置PYTHONPATH=<当前worktree>/src，使用既有Python；已完成trial不得再次执行来改报告。study.py用于逐项正式计划与执行，review.py读取原始账表/归因并登记六字段复盘，finalize.py仅归档、回读和中心结案。冻结provider.py、study.py、test_provider.py及已有plan/review原件不改写。','']
(REPORT/'README.md').write_text('\n'.join(lines),encoding='utf-8')
write_json(REPORT/'source-identity.json',{'git_base':'8d320213d4efbb49baef57ac609385b0a2a10f19',
 'mandate_sha256':'03de5608e5347f4c8e859bd1a13206c2be20e4c6dfe4db055f4084b222eb7457',
 'runtime_sha256':'37d440d5e5a031ee5b1256af4e886d7b3454cbfa9e0d312fdf495d9ae0636a87',
 'frozen_designs_sha256':file_hash(ART/'frozen-designs.json'),
 'code':{p.name:file_hash(p) for p in sorted((ROOT/'tools/research'/RUN).glob('*.py'))}})
print('Wrote summary and metrics-index without replaying accounts.')
