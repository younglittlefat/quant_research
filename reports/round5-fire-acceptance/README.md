# Round5 FIRE 独立实机验收：共同 Base 执行阻塞，研究未完成

2026-09-19，工作区 `D:/git/quant-research-r5-acceptance-fire`，起点 `8d32021`。本轮目标是继续 `bank_fire_cashflow` 研究，寻找替代每日部署策略或最佳 Base，至少交付5个不同候选的完整同 cohort 比较，并复盘所有本轮已回测候选。**本 lane 未通过 Round5 真实研究验收。N=0/5，M=0，R=0；R/M 不适用，不能称100%。** 未运行新候选、代表账户或收益比较；没有候选收益、波动、回撤或费用数字可报。以下是实际输入和执行准入诊断，不是5候选研究交付。

## 实际接手与范围

**父任务整合更正（原始诊断与报告字节另包保留）**：下段空账本与未初始化描述属于独立探针结束时的事实。另一嵌套agent随后基于只完成prepare的草案误执行init/import-history，建立`research-45483c7bfbbf429a84db1d2fe63ee8b1`；没有trial、候选账户或收益。父任务保留该失败链，追加`waiting_data`并结束未关闭的history_reading阶段，任务仍未完成、没有成功closeout，见[中央最终处理](../research-efficiency-round5/receipts/fire-onboarding-block.json)。不能再用较早event_count=0作为末态。

按公共 skill 执行 `research handoff`、`research task`、`research preflight` 和 `research task-progress`，四个入口都因中央 `empty lane ledger` 拒绝。NAS MySQL 可达；末次直接核验 `lane:bank_fire_cashflow` 的事件数为0，因此没有可恢复的 mandate、trial、lease 或 pending。没有降级到本地账本，也没有建立空壳 mandate 来绕过 Base 准入。`task` 未成功，故没有正式 research session/run_id；本目录是本次验收证据包的名字，不冒充 session 编号或成功 closeout。

中心 `storage search` 分别查询 `Base`、`511260`、`国债`，保留全部返回和覆盖限制。Base 查询登记334个旧 run，最新为2026-09-09；中心 published memory 仍有15项 F40 决策。已重读6份指定原件，包括部署身份、目标一致性、lane研究合同、执行合同和窗口合同；未命中或返回截断不用于宣称新颖。没有给旧控制组升级 Base。

真实部署 Base 是 `bank_fire_i9a3_exdiv_reentry_margin_veto`，本金50,000元。原合同有两只国债ETF、整数手、正常10bps、最低佣金5元、历史税费与1% ADV容量；提款路径保留4,000元初始储备、首年2,000元并年增2%的固定支出。父任务在本次实查后明确保持5万元及原必需资产可行性要求，不授权隐含豁免、提高资本或放宽资格。

## 无收益的准入结果

这次直接把**已核验的原生 FIRE market 和冻结 Base targets**交给现有 `StockResearch.preflight`，没有修改评价函数。这样在保留原执行检查的情况下，独立测出后续 Base 可行性问题，不让更早的桥接异常掩盖它。表中预算已扣8%储备；一手金额含原函数估计费用。

| cohort 首形成日 | 必需资产 | 实际 Base 目标权重 | 可用预算（元） | 100份及费用（元） | 实际评价回执 |
| --- | --- | ---: | ---: | ---: | --- |
| 2019-01-02 | 511010.SH | 17.5% | 8,050.00 | 11,638.33 | `required sleeve cannot be implemented at declared capital` |
| 2019-01-02 | 511260.SH | 7.5% | 3,450.00 | 10,618.61 | 同上 |
| 2022-01-04 | 511010.SH | 19.5% | 8,970.00 | 12,654.44 | 同上 |
| 2022-01-04 | 511260.SH | 7.5% | 3,450.00 | 11,647.14 | 同上 |

首日不可能实施是必要条件失败；不是对未来收益或所有时点成交的推测。本次没有把该数字包装成某个策略的功效失败，也没有把资格失败用来免除已有本轮候选经济复盘。所有合法新候选在标准 campaign 中都要先准备同一真实 Base，`continuity.execution.prepare` 强制调用其 `adapter.preflight`；所以这是共用 Base 入口的阻塞，换候选不能解决。本轮没有因单个经济候选失败而停止。

原 NAS ZIP `1f3c2b048da96d4996f71c45b556ca84ca37421b00eb09f151b4ca8490204362` 的四个历史 Base 账户重新回读，共28张账表逐表核 SHA；现版本资金审计及来源审计均通过，但现版本必需资产审计均失败：

| 继承账户 | sessions | 511010 非零成交 / 有持仓行数 | 511260 非零成交 / 有持仓行数 | 本次实际必需资产审计 |
| --- | ---: | ---: | ---: | --- |
| study investment，2022—2025 | 969 | 3 / 134 | 0 / 0 | 未持有511260 |
| study withdrawal，2022—2025 | 969 | 0 / 0 | 0 / 0 | 两只均未持有 |
| full investment，2019—2025 | 1699 | 7 / 191 | 0 / 0 | 未持有511260 |
| full withdrawal，2019—2025 | 1699 | 0 / 0 | 0 / 0 | 两只均未持有 |

旧账户资金守恒和原历史审计不被改写，旧收益也未缩放。上述账户仅作为继承的执行证据回读，本轮新回放账户数为0，不计候选、不计代表交付、不充经济复盘分母。

## 桥接问题与硬阻塞必须分开

**已核实的版本更正**：原下述重复权益异常来自恢复的v2股票快照。仓库已有`reports/second-pass-v1/source_revision.json`及v3发行人裁决，父任务实际加载v3后股票构造通过，不能再要求重复采集/裁决。v3 source identity为`8af9d64…`。但修正表键的桥虽prepare出969日/6854目标行，真实adapter.preflight仍因遗漏黄金ETF`518880.SH`报错，详见[父任务实测](../research-efficiency-round5/receipts/v3-source-and-fire-bridge.json)。完整原生FIRE市场下的国债整手失败已独立实测，既不依赖v2错误，也不会被补黄金行情自动解决。

1. `StockResearch` 先构造广泛股票市场，两个跨财年重复权益仍实际抛错：002307.SZ的2024-08-07、600188.SH的2022-07-13。保留原错误和原始行，不静默去重。**这不是 FIRE 原生数据整体不可得。** 独立 FIRE snapshot 已实查2018-01-02—2025-12-31的1,942个交易日、2,110个载体，Base目标有12,855行且从2018-11-22开始。2019—2021实际有输入。
2. 接入草案 provider 请求 `base_targets`，真实 manifest 键为 `base_targets.parquet`。单独执行错误键得到 `KeyError`，使用原键即可读取，不需要重补行情。
3. 现 `StockResearch` 固定回放起点2022-01-04；原部署 Base 完整窗口从2019-01-02开始。应使用原生快照和显式冻结 cohort，不能将桥的起点限制写成2019年数据缺失。
4. 原 `tools/verify_legacy_parity.py::DeployedBasePolicy` 每日延续最近已冻结目标，并按实际持仓漂移交易。普通 `TargetPolicy` 只在明确形成日提交请求。桥接修复需保留该语义及期初以前的最近目标；不能仅改表名就宣称 Base parity。这一点是代码语义核对，本次**未重放验证行为差异**。

以上桥问题可工程修复，但修好不会使5万元下的一手预算自动达标。Round5公共campaign现在已保存FIRE原生11角色，不能沿用旧草案“公共运行只支持三路径”作为当前阻塞；本次停止依据是实际执行准入和原件，不是过期开发报告。

## 失败、计时与后续

本次自有诊断脚本最初命名 `inspect.py`，遮蔽Python标准库并在pandas导入时失败；已更名 `diagnose_fire.py` 后完整运行。该错误发生在中央读取和建钟前，未产生账户、lane事件或经济结论。早先交互探针请求错误表键也保留为桥缺陷回执，不掩盖执行者错误。

正式 task 建钟被拒；建钟前阅读和准备时间保持未知。诊断进程单独记录实际起止及阶段，只表示无收益验收工作，不假称完整研究总时钟。归档回读也单独记录实际时间，不估算此前缺口。

具体整改及需裁决的合同边界见 [Round6最小整改建议](round6-remediation.md)。恢复顺序是先解决真实资本/工具的经济合同，再修原生 Base 桥、做代表交付、初始化并承接历史，最后启动至少5个不同候选的新研究。没有更改生产、科学门槛、旧失败、曝光或资源累计。

## 原件与复现入口

- [只读诊断代码](../../tools/research/round5-fire-acceptance/diagnose_fire.py)：显式传工作区、已恢复snapshot根和新的证据输出目录；不调用账户 replay，不变更 lane。
- [精简证据摘要](receipts/diagnostic-summary.json)、[实际Base preflight](receipts/base-preflight.json)、[中央最终状态](receipts/central-final.json)、[脚本错误说明](receipts/failure-and-repair.json)。完整搜索、原件、逐账户审计和28张账表在NAS验收包中。
- [NAS/MySQL归档及异目录回读](receipts/archive-readback.json)：包含本报告、整改建议、脚本、实际运行源码、全部有效与失败诊断证据。它是**未完成研究的验收归档**，不是research closeout成功回执。

原输入恢复：上述历史ZIP的 `artifacts/snapshots-v2/fire/` 与 `artifacts/snapshots-v2/stocks/`，及 `artifacts/verification/native_parity/accounts/fire_base_*`。原manifest和成员SHA在本包回执中，所有被检查字节可从NAS恢复；本工作区不自行清理。

## 尚未成为候选的代码草案

嵌套agent在Base正式准入前新增了5项财务特征：现金盈利转化、现金偿债覆盖、营运资本融资、自由现金流利润率、经营资产现金回报。它们只有未合入的`stocks.py`代码，尚未形成合法登记/账户；逐项回测、收益风险、经济复盘均未执行，不能记为5个研究候选。原diff、草案provider、资格/合同和错误初始化材料全部保留于归档；公共src未合入这些特征。

本报告的诊断脚本含历史入口探针，其中`research task`在原空账本条件下失败；中央已改变后不得盲目整段重跑。原回执按原时点读取，最新状态按父任务纠错回执和实时handoff读取。
