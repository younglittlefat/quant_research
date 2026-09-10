# 持续研究：接手与操作（0.6存储更新）

本层服务一个外部agent、一条lane，在CLI外围保存长期决策；五个核心研究概念保持不变。没有内置模型、唤醒服务或实盘权限。[需求与验收](continuous-research-requirement.md)为范围依据。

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

qualify(request)接收账户目录/引用、审计和对比，返回checks及limitations。必需检查为point_in_time、execution、capacity、risk_exposure、negative_controls、switching；确认另需shadow。所有附加lane检查也必须通过，例如FIRE提款/储备。真实确认还需有哈希的handoff_refs.shadow、switching、rollback。缺校验或有失败就不具备替代资格；通用收益曲线不能证明这些经济事实。

示例qualify仅在fixture用途接受模拟时点、控制和影子条件，拒绝真实用途。现有五lane缺口保留：FIRE需处理必需国债和提款账户，FSTA需整手/税/事前容量，中大盘需区分多头与真正市场中性并重建目标Base。选定试点后接真实provider与资格，不能宣称本版已修好全部市场引擎。

## 确认与恢复边界

首版仅允许登记时未发生的日期用于确认。策略实现/配置、假设、Base及门槛继承原候选；先登记data_contract_ref（来源、字段、时点、日历要求）及空data_refs，等待窗口结束后seal-data一次性封存实际不可变数据，再执行。要求实际满足由固定provider/qualify检查；文件存在不证明PIT。expose报告的协议外查看若重叠，会永久污染该确认。

确认名额跨方向和版本累计，放弃也消耗名额。区块bootstrap确认使用alpha/max_confirmations门槛；它只管理有限确认次数，不修复未知历史搜索，不保证金融时间序列独立。没有赢家可换方向，证据不足等待，预算耗尽暂停。完成的确认不能再次领取。

正式MySQL事务统一领取、预算和差异事件，SQLite用于fixture；退出自动回滚，心跳不复制全历史。过期租约可恢复，旧token不能提交，每次尝试使用独立物理目录。失联进程预算不自动退款；时间与输出存储由父进程监测。回放不调用行情接口，data_calls必须0，中心记忆/证据可访问MySQL及NAS；外部补数以诊断申报实际调用，框架不拦截任意Python的网络。数据/核算错误暂停，仅临时错误可在剩余预算内重试。

资源监测存在轮询延迟，不是操作系统资源/网络沙箱；哈希和数据库不能阻止拥有全部管理权限者重造证据，也不隔离恶意provider。Git/归档提供外部身份。公开Python底层接口同样依赖可信研究者遵守协议。

确认产生review_packet.json，真实合格状态最多为review_ready，fixture只能fixture_passed；deployment_allowed始终false。没有自动更新冠军、部署或发送消息。任务版本修改须有所有者已覆盖的授权证据，不能自我降低标准毕业。
