# 持续研究：接手与操作（0.6存储更新）

本层服务一个外部agent、一条lane，在CLI外围保存长期决策；五个核心研究概念保持不变。没有内置模型、唤醒服务或实盘权限。[需求与验收](continuous-research-requirement.md)为范围依据。

2026-09-11 框架复盘改进已增加工作阶段、预算分配、复盘门禁、来源回执及发布恢复；实际验证和限制见[实施记录](framework-hardening.md)。以下新入口不增加真实研究预算。

2026-09-11 后续：`storage search --lane LANE --query TEXT` 增加 `continuous` 结果，搜索同一 MySQL lane 全部历史试验的方向、实验、结果与复盘，保留失败／修复关系、证据引用及该搜索快照的账本哈希。它补充旧工程和已发布记忆，避免开发失败离开最近五条摘要后难以召回；不将 diagnostic 变成已发布完整结论。词法命中只提供线索，未命中不证明新颖性。无 lane 时该部分为空，需指定 lane 查询连续历史。

## 工作阶段、检查与恢复

- 新真实计划必须提供 `stage`：`source_check`、`base_reconciliation`、`recovery_acceptance` 属工程；`development`、`candidate_evaluation`、`historical_validation`、`confirmation` 属研究。候选／控制 provider 不能放入工程计划。开发研究同样冻结 Experiment、provider、数据与选题卡，不能利用 diagnostic 绕开历史查重。
- `historical_validation` 只允许 diagnostic：必须引用已完成固定评价的父 trial／plan_hash，候选、控制和 Experiment 完全相同，Base、来源证据、风险收益标准、统计计划和执行规则不变。逐窗口边界及初始化规则先冻结；窗口必须是父样本的真子区间，重复窗口仅可显式修复基础设施失败。消耗研究计划和实际资源，继承原经济轮次，不成为新机制或未来确认，也不自动晋级。它用于独立起账的历史 cohort 验证；禁止把净值切片冒充重新起账。

- 新真实计划必须提供 `stage`：`source_check`、`base_reconciliation`、`recovery_acceptance` 属工程；`development`、`candidate_evaluation`、`confirmation` 属研究。候选／控制 provider 不能放入工程计划。开发研究同样冻结 Experiment、provider、数据与选题卡，不能利用 diagnostic 绕开历史查重。
- `used` 记录全部资源用量。`budget` 的五个必填字段（trials、attempts、seconds、data_calls、storage_bytes）可显式设为 `null`，表示该资源不设硬上限；handoff对应余额也为 `null`。数值上限仍按原规则执行，单次资源预留／实际用量仍须填写。可选 `plan_allocation` 单独限制工程／研究计划数；移除总计划上限时若也不需要子额度，应删除该字段。统计确认限制由 `statistics.max_confirmations` 独立管理，不随资源上限取消。版本修订保留旧消耗和历史，不重置总数。两lane本次授权见[资源限制调整](resource-limits-removed.md)。
- 真实研究的 `selection_card` 包含 `history_refs/history_application/mechanism_difference/data_availability/matched_controls/observations/active_risk_assumptions/effect_threshold/power_method/falsifier/stop_condition`；`effect_threshold` 必须等于 mandate 的最低年化改善门槛，匹配控制以 `controls` provider 字典冻结。经济新颖性仍需读原文判断。
- `research preflight --lane LANE` 只读核对运行环境、代码和 Base。`research source-preflight --lane LANE --input request.json` 接受冻结 provider 与准备请求，返回来源回执；它只读取已有输入。真实 provider 有未解释的执行输入缺口时，通用执行入口在账户计算前拒绝。需要网络的数据补录必须另行预注册。
- `research run-sources --lane LANE --input trial.json` 执行已登记的 `source_check`。计划的 `source_requests` 每项声明 `id/url/expected`（pdf 或 html）；费用来自该计划预留。每个响应单独留回执，一个失败不丢失已取得对象，但依赖它的回测仍阻塞。接口授权不能由下载成功或 8000 积分数值替代。
- CLI `finish` 与通用评价均先封存回执，再正式提交。`research resume-publish --lane LANE --input retry.json` 接受 `trial_id/owner` 和可选的新恢复 `destination`；只恢复中心已锚定的回执，验证账户哈希、版本、lease 与预算，再发布原结果。无有效回执不能跳过固定评价。费用和失败保留，已发布返回原状态。
- 工程故障复盘说明原因和恢复；真实候选复盘另需 `asset_attribution/regime_attribution/bad_windows/concentration/information_clock/control_findings/failure_boundary`。待复盘不能启动新计划；补复盘不覆盖预算暂停原因。修复前先写故障认识，修复后可用 `related_trial/learning_refs` 关联原计划。
- `research annotate-work --lane LANE --input annotation.json` 给已结束的旧计划追加分类投影，要求理由、证据引用、精确 trial/plan_hash/stage/parent_mechanism；不修改旧 trial。diagnostic 不能补记成完整候选评价。
- `research handoff --lane LANE --compact` 输出同一中心快照的一页摘要；保留完整 handoff 供恢复。工作计数区分执行、已复盘开发母方向、固定完整评价、已复盘候选及缺失项，不能只看 completed 总数。

ETF 的 `execution_access_ref` 声明独立估值和成交资格；`scheduled_0930` 必须与 mandate 的 clock 一致。缺成交时点证据默认不可成交；全天停牌估值须有原始来源依据。legacy 首笔成交合同保持原义，完整开盘容量和历史首发资格仍单独检查。

测试临时目录由 `tools/Manage-ResearchTemporary.ps1 -Action Create -Workspace PATH -Owner TASK` 创建并登记；Inspect 先检查归属、边界、正式引用和重解析点，Clean 还要求验证完成。既有未登记目录不被接管；审批拒绝不重试绕过。历史正式材料不设自动过期删除。

## 任务与基准

mandate冻结lane、objective、purpose、target、benchmarks、constraints、execution、criteria、statistics、budget及history_note。target只能为research_champion或deployed，mechanism_control只作额外对照。候选必须同时满足所有提供的冠军/部署参照，不能只挑较弱者。

真实Base需strategy_id、代码/依赖哈希、函数、配置及reference_refs证明角色；缺部署参照不能选部署替代。代码、配置进入计算身份，Python/NumPy/pandas/Arrow/SciPy环境也冻结。任务变更使用同账本revise，需reason与authorization_ref；先解决未完成试验，确认统计计划与总额度不能重置。

0.6.0正式研究使用MySQL中的全局lane事件流，入口为`research ... --lane LANE`，详见[统一存储](unified-storage-usage.md)。SQLite路径只用于工程fixture。不同工作区读取相同预算、历史和租约；绕过协议的外部尝试仍需报告。初始导入已发布决策及已知轮次；真实试点前须核对旧工程是否继续推进，用import-history提供来源哈希更新last_round及外部尝试。历史未知不因集中存储自动消失。

## agent循环

1. handoff读取身份、当前方向、下一步理由、预算和待办；memory召回旧机制与失败层。
2. direction登记广域方向：经济机制、实质差异、范围、数据可得性、最小证伪、优先理由及记忆采纳/不采纳解释。资产、持有周期、总仓位和不超过8000分权限由程序检查，新颖性由研究者负责。
3. decide选择方向，plan冻结实验、预期、证伪、样本及资源预留。不强制15–25项。诊断、失败和放弃也保留试验身份；诊断不占经济轮次。
4. 数值预测先用learn登记，再run一个实验；补数/人工核对用claim、finish登记诊断证据和实际用量。
5. reflect解释实际结果、机制、失败边界、记忆作用及下一步。未补经济复盘会阻止下一次计划。learn把账户指标投影到原learning日志，反例不改写。
6. converge作正/负向收敛：负向回broad_search；正向固定候选进入确认。证据明确为功效/样本不足、资格阻塞或基础设施失败时，可使用 verdict=inconclusive 返回 broad_search，原方向保存 converged_inconclusive、阻塞边界和重开条件；它不表示负收益，也不改变预算或轮次。缺数据、账目错误或执行不合格不能充当负收益证据。

可以先登记多个广域方向，由agent选题。旧发布定义沿用原准入；本账本同key/同公式重复探索保守拒绝，只允许原候选冻结确认或提出实质不同假设。任意外部provider的局部数据修复投影尚未泛化，先作为诊断处理，不能填重开字符串绕过。相关机制命中不自动关闭另一资产或经济条件下的方向。

纯基础设施失败可用repair_of、repair_reason、repair_refs登记修复尝试：保留原失败和经济轮次，新尝试仍消耗预算；不能用它重开已经得到负策略结论的定义。样本不足单列inconclusive，不能混入负结果。

## CLI

写动作统一使用`--input` JSON；status为全状态，handoff为接手摘要。Python的ResearchLedger与CLI共用实现。可运行示例会生成完整输入JSON：

```powershell
./.venv/Scripts/python.exe examples/continuous_research.py --out artifacts/my-continuity-fixture
./.venv/Scripts/quant-research.exe research handoff --ledger artifacts/my-continuity-fixture/ledger.sqlite --workspace artifacts/my-continuity-fixture
```

示例是engineering_fixture：生成价格、provider、任务、两次试验、预测反证、账簿和未来确认计划，不推进真实lane研究。真实任务不能改个purpose就复制示例资格。

| 动作 | 输入字段 |
| --- | --- |
| init / revise | mandate；revise外层另需reason、authorization_ref |
| direction | direction_id、mechanism、difference、scope、data_status、first_falsifier、priority_reason、memory_query、memory_application |
| decide | mode、reason、next_action；focused另需direction_id；等待/暂停/关闭另需resume_condition |
| plan | trial_id、direction_id、kind、window、expected、falsifier、resources、memory_application；回放另需experiment、candidate、data_refs |
| run / claim | trial_id、owner；claim可带lease_seconds（1–3600） |
| heartbeat / recover | token及可选lease_seconds；recover需reason，只回收过期租约 |
| finish / fail | 诊断完成需token、outcome（finding/evidence_refs）、usage、reflection；失败需token、kind、reason |
| reflect | trial_id、observed、explanation、next_action、memory_application、failure_boundary；可附已验证learning_refs |
| converge | direction_id、verdict、reason、failure_boundary、reopen_condition、next_action；正向另需candidate_trial |
| seal-data / expose | 封存需trial_id、data_refs；外部查看登记需window、reason、evidence_refs |
| abandon / learn | 放弃需trial_id、reason、next_action；learn需trial_id，首次必须早于首次执行 |
| import-history | last_round、reason、evidence_refs、attempts；每个外部尝试需attempt_id、observed_at、formula_key、formula、window、outcome、usage |

路径推荐相对于workspace，绝对外部依赖须在恢复时保留原位置。trial_id限字母、数字、短横线和下划线。mode包含broad_search、focused、confirming、waiting_data、waiting_observation、paused、closed；review_ready/fixture_passed只能由评价产生。

## provider与固定评价器

provider包含entrypoint（path/sha256）、function、config和dependencies引用列表。按已核验源码字节加载，避免过期pyc覆盖身份；外部导入仍必须声明。prepare(request)返回：

```python
{"adapter": lane_adapter, "targets": targets,
 "details": {"decisions": decision_dates, "receipt": formation_receipt},
 "sessions": official_expected_sessions}
```

request含lane、experiment、window、execution、constraints、data_refs、config和workspace。adapter复用sources、initial_cash、is_fire、preflight、replay、audit接口。冻结Base的provider负责完整官方交易日历，候选的来源/日历必须相同。框架检查目标非负与总仓位，执行普通、成本、延迟三组账户并完整读回，用冻结Base的audit重审，再从daily_equity重算指标，不接受调用者提交的收益汇总。

趋势 lane 的新标准本金为 `src/quant_research/data/trend_backtest.json` 中的100,000元。`capital_validation` 是用户明确改变本金后的同公式历史诊断：引用已完成的父候选、授权和已通过的新资金执行验收，继承原轮次及公式，保留来源、资产、风险、费用和统计门槛。它消耗研究计划额度，但不增加经济机制数，不晋级或消耗未来确认。相同资金/父候选/窗口不得重复运行，基础设施失败需显式修复关系；旧资本只能按冻结合同复现。

qualify(request)接收账户目录/引用、审计和对比，返回checks及limitations。必需检查为point_in_time、execution、capacity、risk_exposure、negative_controls、switching；确认另需shadow。所有附加lane检查也必须通过，例如FIRE提款/储备。真实确认还需有哈希的handoff_refs.shadow、switching、rollback。缺校验或有失败就不具备替代资格；通用收益曲线不能证明这些经济事实。

示例qualify仅在fixture用途接受模拟时点、控制和影子条件，拒绝真实用途。现有五lane缺口保留：FIRE需处理必需国债和提款账户，FSTA需整手/税/事前容量，中大盘需区分多头与真正市场中性并重建目标Base。选定试点后接真实provider与资格，不能宣称本版已修好全部市场引擎。

## 确认与恢复边界

首版仅允许登记时未发生的日期用于确认。策略实现/配置、假设、Base及门槛继承原候选；先登记data_contract_ref（来源、字段、时点、日历要求）及空data_refs，等待窗口结束后seal-data一次性封存实际不可变数据，再执行。要求实际满足由固定provider/qualify检查；文件存在不证明PIT。expose报告的协议外查看若重叠，会永久污染该确认。

确认名额跨方向和版本累计，放弃也消耗名额。区块bootstrap确认使用alpha/max_confirmations门槛；它只管理有限确认次数，不修复未知历史搜索，不保证金融时间序列独立。没有赢家可换方向，证据不足等待，预算耗尽暂停。完成的确认不能再次领取。

正式MySQL事务统一领取、预算和差异事件，SQLite用于fixture；退出自动回滚，心跳不复制全历史。过期租约可恢复，旧token不能提交，每次尝试使用独立物理目录。失联进程预算不自动退款；时间与输出存储由父进程监测。回放不调用行情接口，data_calls必须0，中心记忆/证据可访问MySQL及NAS；外部补数以诊断申报实际调用，框架不拦截任意Python的网络。数据/核算错误暂停，仅临时错误可在剩余预算内重试。

资源监测存在轮询延迟，不是操作系统资源/网络沙箱；哈希和数据库不能阻止拥有全部管理权限者重造证据，也不隔离恶意provider。Git/归档提供外部身份。公开Python底层接口同样依赖可信研究者遵守协议。

确认产生review_packet.json，真实合格状态最多为review_ready，fixture只能fixture_passed；deployment_allowed始终false。没有自动更新冠军、部署或发送消息。任务版本修改须有所有者已覆盖的授权证据，不能自我降低标准毕业。


## 2026-09-15 耗时与效率要求

新启动/恢复任务按 [研究效率与耗时记录纪律](research-efficiency-discipline.md) 开始任务总历时和阶段日志。资源硬上限仍取消，失败与旧扣账不重置；计时与预算账分列。历史诊断和新经济机制分列，不用账户/窗口/重试充策略数量。
