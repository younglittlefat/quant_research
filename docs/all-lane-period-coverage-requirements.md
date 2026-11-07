# 原生历史周期覆盖：当前需求

> **已退役（2026-11-07）**：用户关闭原生480定义／3840格补录。本文只作历史，不授权、也不约束任何新研究或历史策略的重新回测、复盘；这些工作按[AGENTS](../AGENTS.md)走普通 research 或 historical_diagnostic 任务。四个补录任务已在中央标记为 retired，见[收敛记录](research-framework/mainline-convergence-20261106.md)第3.2节。文中仍被现行代码采用的机制（如金融核心与管道身份分离、NAS直存）以现行代码和AGENTS为准。

用户已授权按 [Round12流程优化与同输入A/B](research-efficiency-round12-requirements.md) 继续全部剩余原生任务。先完成当前版本必要技术续接、原Gate接入与中断核查；未通过验收的模型不扩量。进度唯一可检索投影为 [native-period-status.json](../reports/native-period-status.json)；中央合同、原账户和实际PUBLIC仍为权威，投影不证明全局fresh。

## 范围与正确性

本阶段仅quant_research原生480定义、3840原格。成功、失败、弃选、未执行路径保留；Backtesting恢复及imported75继续延后，不自动开始，不把混合来源格挪入分子。

保持原2020至2026-09-30连续期间、独立年度、切片、滚动和市场阶段要求；每个cohort按中央规定资本空仓起账，不能缩放旧结果。真实部署Base、研究Base和必要matched/control/reverse等角色按原计划区分，全量完整NI核对后才复用账户。原1872参考边界、Source、PIT、来源资格、行情/权益、现金/费用/税、提款/储备、成交/整手/停牌、目标与实仓和NULL语义保持。

股票whole dailyBase、18权益子集、36来源缺口、趋势20/prelisting/Gap及所有原零事件/资金/周期/科学STOP继续保留，缺口不得从分母删除。来源准备、Pure、工程fixture、保存M/N或行政修复不单独算完整研究闭合。原研究完成、统计资格和生产替代分别判断；负收益和低功效不豁免已经回测候选的经济复盘。

每格需真实Source/Pure/账户/原审计与数字、Root六字段经济判断及完整typed对账、原PUBLIC、NAS归档回读和最终采用，成功阶段不得重放。用户已取消新增独立subagent步骤；如实标记root_solo_user_authorized、independent_reviewer=false，历史独立材料不改。

## 流程与性能

Root唯一writer，一个main，最多3个Python计算worker。固定spec/公共入口承担预检、阶段接续、复盘包与归档；逐格经济结论和原全部门不因批处理而省略。CP、hour、绑定、进程及性能门仍按原语义执行，不能跨Root等待或外部变更借用旧验证。

原可比组前五正常完整闭合固定median为基准；后续每五正常样本形成窗口，连续两个不重叠窗口median>1.2倍即阻断。失败、未知、修复、工程回放不凑首五，原失败/恢复/基准/日志前缀不重置。新代码按原版本漂移STOP、有限正确性/耗时验证、recover和必要技术续接接入，不能用新key规避。

整格起钟在本格准备前，至完整PUBLIC/NAS/Root最终采用后结束；全部Root等待、错误与修复计入，CPU/人工未知保持NULL。组件、机器闭合链与正式整格分别报告，不把不同格耗时差当同输入A/B。

## 存储与历史

用户已明确选择全部直存NAS，仅优化NAS读写：大状态、原账、数字、完整日志和全文复盘直NAS，不启用C/D盘磁盘scratch，无本地回退；NAS归档及回读通过仍是闭合条件。本地仅必要代码/摘要/三键引用，NAS不可达STOP。旧大文件先校验NAS原件及SHA，再将确无运行/历史引用依赖的重复件移D盘cleanup；同D移动不算释放空间，永久删除须有授权。

当前提速方法和A/B结论统一维护在 [Round12](research-efficiency-round12-requirements.md)；暂停前试点记录在 [试点报告](../reports/native-solo-fullflow-pilot-20261021/README.md)。本次精简前完整原文、旧时点和所有更早要求均可由 [历史引用](history/pre-round12.references.json) 的Git提交/NAS原字节核回；没有删除或覆盖中央历史证据。
