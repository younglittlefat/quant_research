# Round5 EMN：Base 恢复路径与原生执行独立实查

**真实整轮研究未完成：N=0/5，M=0，R=0；0/0 复盘覆盖率未定义。** 本次没有新候选账户、收益或资格结果，没有初始化 EMN mandate，没有调用经济 closeout。此报告补充 Round5 接入与独立验收，不能以证据已归档替代研究完成。

本次从 `8d32021` 的 `D:/git/quant-research-r5-acceptance-emn` 实际导入源码，使用指定 Python 和本工作区 PYTHONPATH。依据公共 continuous-lane-research 流程先接手再查证；`research handoff`、`research task` 和 `research task-progress` 均实际返回 `continuity: empty lane ledger`。研究 session 尚不存在，无法 continue；独立操作计时从 2026-09-19 实际 `timing start` 起记录，此前准备和读取时间未知。

## 当前证据与可执行性

| 核查路径 | 本次实际结果 | 能否进入本轮比较 |
| --- | --- | --- |
| 当前 deployed / champion | 中央持续账本为空；已登记最新 EMN52 原文未认证同合同 deployed/champion；published memory 仍有15条旧决策 | 不能把空账本理解为没有历史，也不能自动选择弱控制作为 Base |
| EMN52 paired controls | 正式窗口2022-01-04至2026-09-08、100万元、long-only residual、10/20bps；15个逐项对照 | 是机制统计控制，未认证替代 Base |
| EMN42-B1 历史 frontier | 本次回读20260713 exact_execution_base 原件及 NAS 冻结持仓；25个形成日、1250行、500只不同股票，每形成日50只、每只2% | 保留 historical frontier / research candidate 身份；尚不能作为当前主板执行合同的可运行 Base |
| EMN42-B1 行情覆盖 | 检查原始 quotes 与 quote_supplement 的并集：287只主板证券均有快照覆盖，另213只创业板/科创板证券全部无覆盖 | 删除213只或重归一改变了策略，不能称原 Base 恢复 |
| 原生股票适配器 | 明确传100万元构造 StockResearch，实际触发两组跨财年重复权益异常 | 尚未到目标生成或账户 replay |
| 代表交付 | prepare 无法取得合规同模型账户 | replay、全表比较、代表归档及 task-validation 未执行 |

EMN42 原件的执行窗口为2024-03-26至2026-04-21，持仓形成日为2024-03-25至2026-03-20。窗口较短本身不是所有未来研究的禁令：若来源、角色和完整执行恢复后，可事前冻结共同短窗作描述性研究；但不能把该旧账户直接充作2022—2026长窗 Base。本次没有用截短窗口规避真实输入和执行模型缺口。

`research_base` 已是当前公共合同支持的角色，因此不能继续声称“框架不允许纯研究 Base”。没有生产权限和旧 `executable_strategy_class=null` 也不足以单独否定历史研究比较。阻塞的实证依据是本次找不到已认证的同合同 Base，以及已取得的 frontier 尚缺213只证券行情和适用执行/目标/账户桥；这需要真实接入工作，而非修改角色标签。

## 真实源阻塞

父任务后续核验更正：下述v2重复权益错误确实发生，但既有`reports/second-pass-v1/source_revision.json`已记录发行人裁决和v3。父任务实测同一v3以100万元构造EMN股票adapter成功，见[回执](../research-efficiency-round5/receipts/v3-source-and-fire-bridge.json)。因此无须再采集这两份公告；恢复路径应绑定v3，继续解决真实Base、213只非主板覆盖、50目标/12槽和适用交易单位问题。原v2异常与原报告字节保留，不改为当时已通过。

股票快照 identity 为 `3407a2115c26cb0640602194a2dd3f5f570483bfeaf172ef810f9b97f555fb2d`，manifest SHA 为 `db7d26b003297567a66585ab93f8e32b60f26dc6b968832db1f181c645a75ca4`。本次未改任何快照字节。

`adapters/market_inputs.py::stock_actions` 报告：

- `002307.SZ`：`end_date=20240630/20240331` 两条记录具有同一2024-08-07登记、08-08除权/支付、每股0.01元权益。
- `600188.SH`：`end_date=20220331/20211231` 两条记录具有同一2022-07-13登记、07-14除权/支付、每股0.4元权益。

当前 `holder_adjudications.json` 的重复财年裁决仅包含600094和600938，未覆盖上述事件。没有发行人原件核对前不能静默去重；本次保存原始四行与异常，不宣称金额正确或已完成源裁决。

EMN42恢复还涉及 `lanes/adapters.py::StockResearch.replay` 的12个槽位和 `markets/cash_account.py::replay` 的固定100股步长。原 frontier 每日目标50只且包含科创板，不能直接调用该模型并宣称同执行合同。固定100股代码与非主板证券的精确差异应在对应冻结交易规则下核验；本次没有为得到数字改变这些实现。

## 已执行与未执行

实际完成：中央精确 `storage search` 两次；8份中央原件/SHA再次回读；published memory 15条旧决策回读；EMN42 NAS原件验SHA；500只证券对当前完整行情集合覆盖核对；StockResearch实际构造并捕获源错误；原始分红行留存。

搜索范围为177个注册历史 run；外置检索79份中77份可验证，iter10/iter11两份原件缺失或大小不符。搜索没有截断命中结果，但历史覆盖不完整，不据此宣称任何新机制从未研究。

首次行情核对仅读取 `quotes`，随后发现并追加 `quote_supplement` 核查，22只主板证券补齐；保留原 `audit.json` 与补充 `frontier-full-quote-coverage.json`，最终缺口为213只，不沿用首次235只的中间数字。

未执行：候选设计/预注册、新target收益检查、账户回放、候选经济复盘、原统计评价器、替代资格判断。不能把历史 EMN42 收益、E53复盘、五种恢复途径或压力情景计为本轮五个候选。

## 候选逐项状态与历史参照

本轮没有合法预登记的候选编号或名称。可以讨论候选想法，但五个名字不能代替五个有可核验账户的比较结果。

| 项目 | 本轮身份 | cohort / Base | 相对 Base 收益风险 | 经济解释 | 计数 |
| --- | --- | --- | --- | --- | ---: |
| 新候选 | 无 | 无合法同 cohort Base | 未执行，不填 0 | 中央任务和 provider 均在收益前阻断 | 0 |
| E53-01…E53-15 | 已关闭历史 | 各自机制 matched control | 见历史报告，不复用为新结果 | 全样本已暴露，精确定义已关闭 | 0 |
| EMN42-B1 | historical frontier / shadow signal | 旧 rank301-1800 research base；2024-03-26…2026-04-21 | 年化 +15.8095pp、波动 +5.0656pp、最大回撤恶化 4.5910pp、Sharpe +0.3462 | 收益提高伴随更高波动和更深回撤；只说明旧短窗研究前沿 | 0 |
| 逐机制 matched controls | 历史统计控制 | 15个不同机制 cohort | 不适用 | 未升级为 deployed 或 research Base | 0 |

旧 exact-execution-base 的 EMN42-B1 / rank301-1800 绝对指标依次为：年化 40.4531% / 24.6436%，年化波动 32.5422% / 27.4766%，最大回撤 -24.3195% / -19.7285%，Sharpe 1.2431 / 0.8969。这些是旧原件回读，不是本轮回测。

具体恢复步骤见 [Round6修改建议](round6-remediation.md)。机器核查见 [实查回执](receipts/audit.json)，归档回读见 [NAS/MySQL回执](receipts/archive.json)。大文件、源原件和完整异常位于本次 artifacts bundle；脚本为 `tools/research/round5-emn-acceptance-20260919/audit.py`。

## 恢复条件

解决 Base 与数据/执行缺口后，通过正式 `research init` 与历史导入建立真实 mandate，再新建研究 task；本次没有可 continue 的中央 session。保留全部旧曝光、失败和原账户，不通过换目录重置。新 task 按本次用户要求完成至少5个不同候选的完整同 cohort 比较，所有产生账户的候选100%经济复盘；归档成功不会降低这一交付门。
