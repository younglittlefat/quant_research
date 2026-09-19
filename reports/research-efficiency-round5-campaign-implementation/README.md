# Round5 原生 campaign 交付接线开发记录

本记录只包含离线工程实现与合成账户验证，不是任何 lane 的经济研究结论，没有写入 NAS MySQL 的经济状态。开发分支 `codex/round5-campaign`，基线 `44f381d`；主实现提交 `ef9a6ed`。父任务的 FSTA 满仓浮点修复 `134eb36` 在本分支对应 `9f0fc3a`。

## 问题和实现边界

原生 campaign 已有冻结的 plan、account_jobs、workload、真实账表和 result，但新交付核验只理解正式 trial；要求每个原生 item 再注册一遍 trial 会导致重复身份，空 trial_ids 又使合法 campaign 永远无法交付。本次直接把既有计划和账户接入同一 research session 的 comparisons、deliveries、N/M/R 与 economic-review。没有新增账本、数据库、状态机或新颖性评分。

N 是完整同条件比较的独立候选数量，M 是已有候选账户的独立候选数量，R 是全部所需经济复盘齐全的候选数量。费用、延迟、提款情景、控制、Base 和额外 cohort 不增加候选数量。资格仍由原评价决定：低于 12 次目标干预可以完成描述回测，但不能因此获得替代资格。

## 修改位置

| 文件 | 本次作用 |
| --- | --- |
| `src/quant_research/continuity/campaign_delivery.py` | 从实际中心合同版本绑定 Base，验证原生计划/workload/角色，形成已有公共比较记录；准备 Base 自身的 adapter 和账户，或证明原控制与其完全等价。 |
| `src/quant_research/runner.py` | 执行前冻结计划和全部角色身份并登记；保留 ETF 7、FIRE 11、FSTA 14 原生角色；执行并审计必要的真实 Base；自动登记完成结果或中断失败；恢复已完成检查点时同样核验 Base。 |
| `src/quant_research/continuity/session.py` | 原生 campaign 注册/交付接线；economic-review 接受 comparison_id；冻结 origin_workspace；把新增验证代码纳入 flow_identity，使旧代表性验证正确失效。 |
| `src/quant_research/continuity/delivery.py` | 同一计数和复盘核验支持原生角色、完整日历、native 表集及 Base；旧 worktree 消失时通过原 manifest SHA 和 NAS 内容对象恢复只读投影，冻结声明路径不变。 |
| `src/quant_research/lanes/adapters.py`、`lanes/fsta.py` | 公开既有 evaluation_sessions 和 account_tables；Stock 的现有 start/end 值共用，未更改 cohort。 |
| `tests/test_campaign_delivery.py` | 使用真实 SQLite 账本结构、ETF/现金/FSTA 原执行及审计、合成行情和内容哈希恢复 fixture 验证接线；没有网络或中心权威替代。 |

Base 取自冻结 mandate.target，不硬编码 deployed/champion，兼容正式认证的 research_base。原控制角色名称不构成 Base 证明。只有来源、完整日期、资金、执行引擎、目标、决策日、formation receipt、状态化会话和对应费用/延迟/提款条件一致，才引用已有控制账户；否则用 Base 自己的 adapter 实际执行并审计。真实 Base 无法准备时，保存原错误并保持未完成，后续来源恢复后可沿用计划重试。

归档恢复仅在原 workspace 已消失时启用，使用正式 evaluation 的 accounts.json SHA、AER finding 固定 refs 或原生 completed result 的 manifest SHA。当前 workspace 下读回投影，返回原声明路径及经验证 SHA，旧经济复盘仍绑定相同证据。原 workspace 仍在但表、manifest 或整个账户目录丢失/变化时保留错误，不能静默读 NAS 掩盖损坏；已知账户仍留在 M。冻结计划和原始结果不改写。

## 现有命令输入

原生 runner 自动登记结果及失败，研究者仍须针对真实结果写人读经济复盘。使用既有 `research economic-review --lane LANE --input INPUT.json`，把原来的 trial_id 换为 comparison_id，二者必须且只能提供一个。

```json
{
  "comparison_id": "campaign:<原 plan 的 canonical hash>:<item_id>",
  "report_ref": {"path": "reports/<run>/candidates/<id>/review.md", "sha256": "<SHA256>"},
  "analysis": {
    "hypothesis": "冻结的经济假设及适用条件",
    "pnl_drivers": "收益来源与相对真实 Base 的差异",
    "risk_and_regimes": "波动、回撤、阶段和同 cohort 风险",
    "cost_and_exposure": "费用、延迟、暴露与适用提款情景",
    "controls_and_qualification": "控制是否支持机制、原资格通过或失败原因",
    "decision": "保留、否决、补证及下一步结论"
  },
  "evidence_refs": [{"path": "<原 result 或详细分析文件>", "sha256": "<SHA256>"}],
  "output": "reports/<run>/candidates/<id>/economic-review.json"
}
```

然后由原 `task-delivery` 登记复盘返回 ref；输入包含相同 comparison_id、独立 item_id（例如 `<comparison_id>-review`）、classification、status、result_ref、economic_review_ref。不要把复盘登记覆盖为原 runner 结果 item_id。中断后已有账户也可用 blocked 结果做复盘；后续账户补齐会使旧的部分复盘失效，必须更新经济分析以覆盖新结果。

## 验证与原错误

详细命令、结果及源文件 SHA 见 `validation.json`。组合回归在稳定代码快照通过 **77 项**，覆盖原生 campaign、公共交付、session、AER、admission、FSTA migration 和 FSTA 现金舍入修复。最后仅强化本测试文件的两处损坏路径断言，再单独运行原生套件，最终结果见同一验证记录。

关键差异证据：

- 五个不同原生候选不注册重复 trial，N/M/R 从 5/5/0 变为 5/5/5，才允许关闭；原低活动资格仍失败。
- 真 Base 与控制不同会补跑 Base 自身账户；未经证明的控制不能替代 Base。不存在 Base 数据时保留 base-failure，N 为 0。
- FIRE 保留 11 角色及提款账表，补齐 5 个对应 Base 情景；FSTA 保留 14 角色及 cost5/cost10，补齐 5 个 Base 情景，使用亿元本金及 100% 目标权重。
- 候选首账户落地后中断，N/M/R 为 0/1/0；可先做完整的“当前部分账户”经济复盘，恢复时复用原账户；额外同候选 cohort 不能加候选数量，且全部所需 cohort 完成才计 N。
- 缺一个日历日、缺 native 表、原 audit 失败、已完成 Base 缺失都拒绝完成。原工作区移走后按原 SHA 异目录恢复，N/M/R 和旧复盘证据不变；当前原件损坏不会静默恢复或从 M 消失。

开发中出现的原错误与处置保留如下：

1. 初版把真实 ledger.versions list 当字典读取，已修正并由真实 ResearchLedger fixture 覆盖，未使用伪造字典掩盖。
2. 首个 ETF fixture 使用通用 5×2=10bps，而实际 ETFResearch 的费用压力映射是 20bps，产生不支持费用错误；fixture 对齐生产映射，未放宽审计。
3. FSTA 亿元本金、全额买单在 2024-01-03、价格 10.036856249115854、10bps 时出现现金 -1.4901161193847656e-08；原 tolerance 为 1e-9，正确失败。父任务 134eb36 仅对已失败且差额不超过 4ULP 的浮点边界缩小成交量，未扩大现金容差。曾用 70% 隔离接线，最终恢复 100% 并通过原例，70% 没有被当作最终经济条件通过。
4. 缺日历 fixture 初版保留从 1 开始的 RangeIndex，先触发通用表回读错误；reset_index 后测试命中完整日历检查，未改生产数据要求。
5. 一次组合回归期间合入父任务的核心修复，导致正式 trial 正确拒绝“frozen evaluator/runtime changed”，该次结果为 74 passed / 1 failed。停止改源文件后在固定快照重新运行，77 passed；前次失败不被覆盖称为通过。

## 交付给父任务的明确边界

本次代码测试不代表五 lane 的真实经济验收通过。父任务继续负责实际 lane 研究、中心归档回读及清理 worktree。正式 trial 的新 token/root 合法 retry 与旧失败 attempt 的复盘分母问题已单独交给父任务，在本提交之后修复；本次不声称该路径已闭环。未完成/无最终 manifest 固定引用的遗留账户不能凭空获得归档恢复身份，清理前仍须按现有 task closeout 保存并核验实际原件。
