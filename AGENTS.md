# Quant Research 工作契约

本文件只存稳定约束，不追加进度前缀。持续完成原生480定义/3840格；有证据的阻塞格保留分母且不算完成。当前按 [Round13](docs/research-efficiency-round13-requirements.md) 执行 R13-1、R13-2、R13-3，第7节全部不做。用户2026-10-22常设授权允许先合并桥修复、N/PUBLIC迁移并一次技术续接，保留成功M；该恢复格不计正常样本。工程测试不构成正式PUBLIC或完成格。当前进度只读 [状态投影](reports/native-period-status.json)，历史见 [归档索引](docs/history/pre-round12.references.json)。

用户明确：不开subagent；Root执行、经济分析及对账，最多3个Python worker，一个main工作区。不要伪造独立审阅，历史Agent材料按原事实保留。Backtesting/imported75延后；原生480定义/3840格及全部原STOP不缩范围。

本工程的当前规则在此维护；中心合同与账本决定实际状态，历史报告不构成新授权。收到一轮或持续lane研究目标时，自动读取 `.agents/skills/continuous-lane-research/SKILL.md`，使用现有research task/continue，无需用户提供命令或候选。

## 接手

1. 读 `docs/README.md`、公共skill及 `docs/research-efficiency-usage.md`，从REGISTRY确认lane。
2. 在当前仓库根目录设置 `PYTHONPATH=<当前工作区>/src`，使用已有Python环境执行 `python -m quant_research.cli`。不要让editable安装悄悄导入另一worktree；命令会核对来源。
3. 读取中心 `research handoff --lane LANE --compact` 和相关历史。未完成任务用continue；已结案后的新一轮用task。用户新目标决定本轮范围，某旧方向的重开条件只约束该方向。真实pending/lease先按原机制处理，不能竞争恢复。
4. 趋势另读 `.agents/skills/trend-following-research/SKILL.md`；标准回测本金从 `src/quant_research/data/trend_backtest.json` 读取，当前为10万元。AER使用中心合同资金，当前为5万元。部署Base与研究最佳Base按合同角色区分，不自行挑弱比较对象。

## 科学与执行约束

- 每轮先精确 `storage search` 并读取相关原文；覆盖不全或未命中不证明新颖性。新机制、继承、变体、重开、重复、未知分别说明，参数或控制不充当独立机制。
- 数据在Tushare 8000积分范围及原合同要求下实际可用后才设计新策略；来源、时点、真实载体及执行单位须有证据。凭据仅经既有安全机制读取，不写日志或产物。
- 在目标或收益检查前冻结适用假设、输入、公式、对照、cohort、费用和停止规则。同cohort按规定资金空仓起账，保存真实订单/持仓/现金/NAV；旧资金结果不能缩放冒充新账户。
- 门槛通过或失败须对应原评价函数和实际回执。来源发布数、目标干预、成交干预、活动日、功效不能互换；未执行如实标明。发现错误保留旧证据、关联更正，只补受影响路径。
- 研究完成、历史领先和正式替代资格分别判断；不放宽功效、风险收益、时点、容量及未来确认要求。已暴露窗口不得改称新样本外；等待不能自动赋予确认资格。
- 已取消的内部资源硬上限不恢复；累计消耗、失败、曝光及统计确认保留，不能换目录/账本重置。全部注册lane的新研究每轮至少交付5个不同候选的完整同cohort比较，所有已回测候选经济复盘100%。这是交付下限，不是最多尝试5个；不足就继续找方向，不能自行缩小范围结案。控制组、情景、多cohort和重试不凑数。
- 当前用户明确禁止subagent；Root本人完成执行、经济复核和对账，最多3个Python计算worker、一个main工作区。内核保持纯计算，不导入旧工程、数据库、调度、Web API或Agent SDK。

## 存储与交付

正式状态和记忆使用NAS MySQL，原件/账户/代码/失败使用NAS内容哈希。Git及本地JSON是可检索投影，SQLite仅限工程fixture；中心不可达不能降级为本地权威。操作见 `docs/unified-storage-usage.md`。

新单轮报告放 `reports/<run_id>/`，大文件和日志放artifacts/NAS，长期规范才放docs。沿用trial/publication及task-delivery/closeout，不另造账本。计划事项与交付对应，真实归档及回读失败不能结案；计时缺口保持未知。单agent自己整合授权报告；有子任务时父任务核验后合入。清理worktree前确认产物已归档、可异目录取回且后续执行引用有效；临时目录移至D盘cleanup保留，记录路径映射。

一轮多个候选放`reports/<run_id>/candidates/<candidate_id>/`，已有冻结计划/结果直接引用，每个候选提供易读经济复盘；本轮README汇总cohort、收益风险、资格和N/5、R/M。一次性脚本放`tools/research/<run_id>/`，正式账户保留原位置。使用`research task-progress`核查数量和复盘缺口；真实外部阻塞只能报告未完成，不能伪造100%。合法可执行的描述性回测与科学资格分列，资格不足不豁免已有账户的经济复盘。

冻结历史字节/路径不改写。修改当前文档前保全被引用的旧版本；中文显式UTF-8。验证绑定实际代码、配置及输入快照，复用有效账户，不为报告改动重跑全部历史。


## 本轮执行边界

- 从 Round13 基线开始，不新增、复制或修改 `tools/research` 下的 Python/PowerShell，不新建 `_vN` 文件。需要改阶段时先迁入 src，依赖经 spec 注入；不能满足时先问用户。首次全量保全提交中的旧修改在机器差异中如实列出。
- 先读Round12当前实施/验收节；已冻结输入、原NI、审计、账表、NULL及PUBLIC财务内容必须保持exact。机器全量typed核对留证，Root审读经济摘要与异常；每格六字段和科学结论仍各自保留。批签署不得借用过期CP或允许未知进程。
- 原Source、资本、真实Base、全部控制、PIT、周期、功效、统计/科学及生产门保持。股票whole dailyBase、趋势Gap/prelisting及原零事件STOP仍待办，不用普通ETF代表。
- 性能门：原同组首五正常样本固定median，连续两个不重叠五样本窗median>1.2倍阻断。失败/未知/恢复不凑正常样本，不新建key清零；新代码需原版本漂移/有限验证/recover及必要技术续接。
- 用户已明确选择：大状态、账户、数值、完整日志全部直存NAS，仅优化NAS读写；不启用C/D盘磁盘scratch，NAS不可达即STOP，无本地回退。本地只留必要代码/摘要/引用。
- 复用已有成功M/N与真实Base；失败从已验证成功阶段接续，不能自动重放。中断进程退出时间或账户状态未知时如实保留，不编造成功/零资金。
- 新测试和产物绑定代码/输入/环境。A/B按AB/BA/AB交错，报告原始秒数、median/p90、失败及范围；计算、机器闭合链和含Root等待的正式整格时间分开。未经同范围验证，不宣称整格提速或恢复全量。
- 同时满足金融源码SHA不变、门/基准/计数/历史原件不改、保存格全字段exact且A/B通过、不涉及Round13第7节时，顺序调整、兼容修复和效率改动自行推进并事后报告。迁入src的阶段上线前比较全部字段（含非金融字段），并在保存格跑通所有下游到写入前屏障。
- 仅在违反上述条件、需要改经济/科学门、实施第7节或需要用户出钱/权限/改范围时暂停询问；数据/权限等决策集中列出。同类错误第二次出现即纳入预检或src机制，按原STOP、保全、修复、recover继续，不自动重试同错。
- 每个执行模型先满5个正常样本再扩量；FIRE是剩余吞吐重点，先建period_fire再标定；趋势/股票来源修复独立推进。guarded owner运行期间不得同时启动pytest或其他Python进程。
- 每个里程碑提交并保持工作区干净；每闭合10格或每天至少一次，依唯一状态JSON简报lane闭合/剩余、正常整格中位数和阶段占比、分类失败、新增研究脚本数及待用户决策。Round13归因后只用实测数据提出第7节三项建议，不自行实施。
