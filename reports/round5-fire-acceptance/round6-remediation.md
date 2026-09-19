# FIRE Round6 最小整改：先解决 Base 实施合同，再验收真实研究

状态：建议，未授权提高资本或放宽必需资产要求。本次Round5结果为N=0/5、M=0、R=0，无完整候选比较、无新回测、无正式research session。详细证据和当前边界见[验收报告](README.md)。

父任务更正：后续存在误初始化的未完成session，已追加waiting_data；恢复应先核对并修订该中央合同，保留旧失败，不再重复init。v3已裁决两组股票权益，优先复用原件与SHA，不重复采集；桥仍遗漏518880黄金载体、2019cohort及原Base每日drift/期初carry。provider.prepare不得替代真实execution.prepare/preflight和代表账户审计。以下初次建议中的“重新裁决权益”“尚未建立mandate”仅描述较早探针，最终整合方案以[Round6](../../docs/research-efficiency-round6-requirements.md)为准。

## 必须先裁决的经济合同

本次实测5万元、8%储备和原Base目标不能买入必需国债ETF一手。保持旧权重，仅按原preflight首日必要条件，2019 cohort 的约153,892.87元、2022 cohort 的约168,799.07元才分别覆盖瓶颈511260；这些是**单个首日的必要资本计算，不是推荐资本，不是全程可行性证明，也没有计算该资本收益**。不能为了通过验收自行改为这些金额。

需要用户明确选择一条适用合同：给定真实更高本金，或保留5万元并接受有真实执行数据、符合国债角色的替代工具方案。若希望修改权重或撤销某个必需资产要求，也必须明确另立经济假设与合同，不能作为修bug隐含处理。先交付无收益的单位、报价、费用、容量、储备和提款可行性；未通过不进入候选比较。新本金须同cohort独立空仓起账，旧资金结果保留且不可缩放。当前没有已核验的替代工具，不编造可用数据。

## 具体文件与最小改法

| 文件 / 入口 | 已证实问题 | 最小修改与验收 |
| --- | --- | --- |
| `tools/research/round5-onboarding/provider.py::_fire_targets` | 请求不存在的`base_targets` | 改为manifest真实键`base_targets.parquet`；保持原目标字节及来源身份。检查目标日期、行数、资产集。 |
| 同文件 `prepare`、`src/quant_research/adapters/market_inputs.py::load_fire_market` | FIRE Base误先依赖全股票未裁决权益 | 直接用已冻结FIRE原生market构造Base桥；保留全部适用source/cash审计和必需资产门。广股票候选仍必须单独裁决原重复权益，不能静默去重或过滤以制造通过。 |
| `src/quant_research/lanes/adapters.py::StockResearch` / 专用冻结FIRE provider | 起点写死2022且generic TargetPolicy不是完整原Base政策 | 独立Base桥冻结请求cohort；沿用 `tools/verify_legacy_parity.py::DeployedBasePolicy` 的每日最近目标/drift、初始目标carry、执行时点。只给FIRE明确需要的差异，不重写全部lane。 |
| `src/quant_research/core/admission.py::allocation_feasibility` 与 `StockResearch.audit` | 原Base首日两只不足整手，旧提款账户全程均不持有 | **保留检查。** 在用户裁决后的新执行合同下重新做最小preflight，再检查代表账户真实持仓；不得删除要求或只把失败挪入文字qualification。 |
| FIRE mandate / qualification（尚未建立） | 不能在Base尚未准入时初始化成可运行状态 | 冻结真实Base `strategy_id/reference_refs`、资本、费用、提款、角色、原生评价和未来确认限制；资源上限保持null，已曝光历史及15项F40决策承接；只在有效provider存在后`research init/import-history/task`。 |
| `continuity.representative.validate_delivery`、`runner.run_campaign`、`continuity/campaign_delivery.py` | 尚无本轮FIRE完整代表交付 | 完整代表需准备/回放或合法复用/持久读回/全部账表/报告/NAS恢复；另覆盖提款的储备、固定支出、缺口、被迫卖出。保留原生11角色并匹配5条实际Base路径。工程代表不计新候选。 |
| `continuity.session.prepare_session` | empty lane时task在总钟之前失败 | 记录这一现有限制即可；不要为本次造第二套任务状态机。本次前置时间未知，新轮从真正task成功时继续记时，并显式保留接入前工作缺口。 |

## 恢复与完成标准

工程修复可先保留原版字节并写针对性验证，不能冒充经济合同已经获准。新的Base桥要以四个继承账户进行实际账表比对并分列“资金/来源审计”和“必需资产执行资格”；继承账户执行资格失败保留，不能被旧审计passed覆盖。公共源码修复由父任务协调，验收子任务本次没有改公共src。

合同和代表交付就绪后，刷新中心handoff及最新相关历史，冻结一轮范围，在看新目标/收益前预注册至少5个不同候选；所有必要场景和cohort同本金空仓起账，逐候选相对真实Base给收益、波动、回撤、费用、现金来源与提款解释，达到N≥5、M>0、R=M并成功归档回读后才允许研究closeout。五个不同名称、五个账户、五种压力场景或历史账户恢复都不能代替五候选。
