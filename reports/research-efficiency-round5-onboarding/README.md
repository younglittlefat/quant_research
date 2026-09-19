# Round5 三条缺失 lane 的只读接入准备

本任务只核对 `bank_fire_cashflow`、`equity_market_neutral`、`financial_sector_tactical_allocation` 的中央合同入口。没有初始化或修订中央账本，没有设计候选、计算新收益、重跑账户或修改生产。三条中央 ledger 均返回 `empty lane ledger`；同一版 published memory 中各有 15 条旧决策，不能从零计算历史曝光。

权威机器回执见 [readiness.json](audits/readiness.json)，三份逐 lane 草案在 [drafts](audits/drafts/)，恢复后的 provider 检查见 [provider-smoke.json](audits/provider-smoke.json)。16 份中央原件按既有 SHA 回读；两个 NAS ZIP 的外层 SHA、三份快照 manifest、4 个 FIRE Base 账户及 FSTA02-01 的 14 个角色账户均逐成员核验。`central_mutations=0`，账户重放数为 0。

## 接入判断

| lane | 原 Base 角色与合同 | provider / 历史账户检查 | 当前能否安全初始化 |
| --- | --- | --- | --- |
| FIRE | 当前部署 Base 是 `bank_fire_i9a3_exdiv_reentry_margin_veto`，5万元；正常10bps、最低佣金5元、100股、1% ADV；现金流压力为初始储备4000元、首年提款2000元、年增2%。原生 campaign 有11个角色，必须保留提款、缺口、被迫卖出和准备金指标。 | 归档中的 study/full × 投资/提款四个 Base 账户均有7张表且 audit passed。恢复快照后，现有 `StockResearch` 在构造市场时因两组同一持有人权益跨财年重复而阻断，尚未到目标 preflight；未改写来源，也未重跑旧账户。 | **否。** Base 身份充分，但当前 provider 被公司行动裁决阻断；现适配器还把回放起点固定为2022-01-04，早于此日的2019—2021正式 Base 窗口不能由该桥重放。还缺冻结 qualification 和父任务批准的中央预算。 |
| 股票 / EMN | 最新正式合同是100万元、2022-01-04至2026-09-08、10/20bps、主板 long-only residual alpha。原件明确没有同合同部署组合。15个逐项 matched controls 只是机制比较；不能提升为 Base。 | `EMN42-B1` 可保留为历史 frontier anchor：其状态是 `research_candidate`，shadow signal 不是自动交易，冻结 run 的 `executable_strategy_base/class` 均为空、production queue 为0。没有可冻结的当前 Base provider。 | **否。** 既无认证 deployed，也无认证 `research_champion`；不能为满足数量要求伪造 benchmark，更不能从 lane 名称推导做空账户。 |
| FSTA | 原件只认证 `fsta_nonbank_equal_weight_control_v1` 为历史研究 Base：1亿元、2017-01-03至2026-06-09、20bps、复权连续份额。15项候选全部关闭，未认证 deployed 或 `research_champion`。原生合同有14角色和5张账表。 | FSTA02-01 的14个账户 manifest 与5表逐项通过，历史审计均 passed。恢复 `snapshots-fsta-v4` 后，Base target provider 通过：2288 sessions、113 formations、8626 rows、94 instruments、最大gross=1；账户重放0。 | **否，需父任务裁决角色。** 当前 continuity 只接受 `deployed` / `research_champion` 作为 target；原件只支持 `historical_research_base`，不可凭 Base 标签升格。另缺 qualification、中央预算及公共原生14角色接线。 |

## FSTA 后续合同的适用范围

[next-contracts.md](../fsta-round02/next-contracts.md) 把原始股数、交易单位、T+1、分红税和公司行动、2% ADV、订单余量/过期及退市处置写为下一轮前置工程；06/05/13 的重开明确须先通过该前提。因此这三条关闭方向若按该后续合同重开，不能继续用连续份额结果声称胜出。

这个条件不撤销旧历史证据，也不阻止本次恢复和登记原研究 Base。Round5 要求保留现有权重账户及14角色，所以接入草案明确记录 `adjusted-price continuous-unit research; no raw-share/round-lot/dividend-tax deployability claim`。其他经济上真正不同的方向仍需逐项核对历史，不能把06/05/13的重开条件自动扩张成语义裁判；任何实操、容量或部署资格仍需完成原始股数合同。

## 失败、修复和真实阻塞

首次 archive 检查把账户 manifest 的 `tables` 结构误用于快照 manifest，实际快照使用 `entries`，以 `KeyError: tables` 失败。修复只接受已观察到的两种结构，二次运行成功，成员 SHA 检查没有放松。完整记录见 [failure-and-repair.json](audits/failure-and-repair.json)。

FIRE provider 的重复权益事件是未修复的真实阻塞：`002307.SZ` 在 2024-08-07、`600188.SH` 在 2022-07-13 各有同一权益绑定两个财年身份。旧账户及其审计仍有效；新 provider 必须先有来源裁决，不能静默去重。FSTA provider 准备已通过。EMN 没有 provider，因为 Base 角色证据不足。

## 父任务可执行步骤

1. 用新的空恢复目录执行只读检查：

   ```powershell
   $env:PYTHONPATH='D:/git/quant-research-r5-onboarding/src'
   D:/git/quant-research/.venv/Scripts/python.exe tools/research/round5-onboarding/prepare.py `
     --workspace D:/git/quant-research-r5-onboarding `
     --output <explicit-readback-directory> `
     --restore-root <explicit-empty-snapshot-root>
   ```

2. FIRE 先裁决上述四条公司行动，并决定正式 Base 的2019—2021窗口如何由当前 adapter 覆盖；随后补 qualification/预算和原生11角色接线。FSTA 先决定中央合同是否增加/允许 `historical_research_base`，或提供原件证明可映射成 `research_champion`；随后补 qualification/预算和14角色接线。EMN 只有取得冻结、可执行、同合同的 deployed 或 research champion 及账户证据后才可继续。
3. 父任务复核草案后才把完整 mandate 传给 `research init --lane <lane> --workspace <workspace> --input <mandate.json>`，再用独立 history payload 执行 `research import-history`。本脚本没有也不会代执行这两步；已有账本应直接接手或 revise，禁止覆盖重建。

## 验证

- 修改前基线：`tests/test_fsta_migration.py tests/test_lane_publication.py tests/test_continuity.py`，27 passed。
- 修改后：上述三组加 `tests/test_round5_onboarding.py`，33 passed。
- 真实只读检查：3个空 ledger、3×15条 published decisions、16份中央文档、两个 ZIP（1,114,660,440 / 706,542,961 bytes）、4个 FIRE Base 账户、14个 FSTA账户；全部已在机器回执绑定 SHA。
- 恢复目录暂留在 `D:/quant-research-cleanup/20260919/round5-onboarding-snapshots` 供父任务复核，未清理。
