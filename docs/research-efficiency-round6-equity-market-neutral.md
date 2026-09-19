# Round6 股票lane历史分项草案

**此稿已由父任务纠错并整合，当前审阅请读[统一Round6](research-efficiency-round6-requirements.md)。** 本文原字节已随子任务归档。下列235缺报价、需要再次批准research_base及重新裁决两组权益属于早期建议：完整行情补查应为213，research_base已支持，v3裁决已存在且父任务实测通过。旧短窗本身也不是未来事前冻结共同短窗的禁令。其余原内容保留历史含义。

状态：**待整改，未获生产变更授权。** 本文承接 Round5 独立验收的真实阻塞，不表示 Base 已认证、候选已预登记或未来样本已形成。

## Round5 未达项

| 要求 | Round5 实际 | 缺口 |
| --- | --- | --- |
| 中央任务可创建 | `research task` 返回 `empty lane ledger` | 缺合法 mandate 与历史导入 |
| 至少 5 个不同候选完成同 cohort Base 比较 | N=0 | 缺同合同可执行 Base provider，不能登记 comparison |
| 已回测候选经济复盘 100% | M=0、R=0 | 没有账户；0/0 不算 100% |
| 同一资金、日历、执行与原生账表 | 未执行 | 旧 exact-execution-base 仅覆盖 2024-03-26…2026-04-21，当前合同覆盖 2022-01-04…2026-09-08 |
| 股票 provider 可准备 | 公司行动归一化阻断 | `002307.SZ`、`600188.SH` 各有同一权益跨财政身份重复，须先按原来源裁决 |
| 科学与替代资格 | 未执行 | 缺 qualification provider；旧 shadow 和 controls 均无升级授权 |
| 中央 closeout | 不存在 | 中央研究任务从未开始 |

## 必须按顺序完成的修复

1. **裁决 Base 角色。** 只能在下列两条路径中选择有原件支持的一条：
   - 恢复一个冻结、可执行、同 100 万元/2022-01-04…2026-09-08/10-20bps/long-only residual 合同的 deployed 或 research champion；或
   - 使用当前合同已支持的 `research_base` 纯研究比较角色，并补齐其原件认证、完整同 cohort 目标、账户和 provider。该角色不得写成 deployed、daily strategy 或 production replacement。
2. **实现并验证 provider。** provider 必须返回与候选完全一致的 StockResearch 源身份、完整交易日历、100 万元空仓起点、原始 100 股交易单位、费用、公司行动和九张原生账表。若使用旧 `rank301_1800_midcap_reference_after_cost`，必须先补齐到冻结 Round6 cohort；不得把 2024-03-26…2026-04-21 的旧账户缩放或外推。
3. **裁决公司行动和范围差异。** 对 `002307.SZ`、`600188.SH` 的重复权益逐条保存原版本并冻结采用规则；旧 EMN42-B1 的 500 个标的中 213 个非本轮主板，且它们均无本轮快照报价。首次只查 `quotes` 得到的 235 是中间数；合并 `quote_supplement` 后 22 个主板标的已覆盖。不能通过删股或填零伪造同 cohort；若换 cohort，须重新预登记 Base 与候选。
4. **冻结 qualification。** 保留最大行业权重 15%、paired beta gap 0.1、conditional log-cap gap 0.5、ADV 1.0001%、stress return gap 非负和 long-only residual 边界；描述性结果与未来确认资格分列。
5. **初始化中央 ledger 并导入历史。** mandate 先通过 `validate_mandate` 和代表交付验证，再 `research init`；随后导入 E53-01…E53-15、EMN42-B1/frontier、EMN52 以及相关失败/曝光。历史用量未知保持未知，不从 0 重新起算。
6. **执行新轮。** 精确检索历史后选择至少 5 个经济上不同且非重复的候选；在看收益前冻结候选、cohort、Base、费用、延迟、控制和停止规则。旧 E53 定义、参数邻域、matched controls、成本情景和重试不凑数。
7. **逐项交付。** 每个候选完成普通、成本、延迟及原合同必要控制的真实账户；保存订单、持仓、现金、NAV、审计和 Base 账户。所有产生账户的候选都完成人读六项经济复盘并登记中央引用。
8. **结案门。** 只有 `task-progress` 返回 N≥5、M>0、R=M、无未绑定结果，且 NAS/MySQL 归档与异目录恢复成功，才能调用 `research closeout`。替代每日策略还须另行通过 Base、功效、风险、容量和未来确认要求。

## Round6 最小验证证据

- Base provider 准备、回放、审计、全表比较、报告、NAS 归档和异目录恢复七步代表回执。
- 一个候选与 Base 的账户身份差异只来自冻结目标；资金、源、日历、成本、延迟、提款状态和执行引擎一致。
- 旧短窗账户被拒绝充当新长窗 Base 的反例测试。
- matched control 被拒绝升级为 Base、shadow 被拒绝写成 deployed、空 ledger 被拒绝直接 task 的反例测试。
- 5 个候选计数、所有有账户 attempt 的复盘覆盖和 closeout 硬检查。

Round5 原始证据入口为 [验收报告](../reports/round5-emn-acceptance-20260919/README.md)。
