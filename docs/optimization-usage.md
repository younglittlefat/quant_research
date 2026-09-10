# 0.4.0：计算复用、机制记忆与预测验证

事前合同见[优化需求](optimization-requirement.md)，结果见[实测报告](../reports/optimization-v1/README.md)。研究侧仍使用Experiment、Snapshot、Targets、Account、Evidence五个概念；以下是可选操作能力。

## 同条件账户跨轮复用

新研究先通过旧结论准入，再显式指定缓存：

```powershell
./.venv/Scripts/quant-research.exe run --lane financial_sector_tactical_allocation --snapshots artifacts/snapshots-fsta-v4 --initial-cash 100000000 --out artifacts/runs/NEW --reopening reopening.json --account-cache artifacts/shared-accounts
```

NEW只表示新输出路径，不会放行已关闭公式。账户身份包含完整来源、计算依赖、目标、形成回执、决策日、引擎、资金、成本、延迟和提款设置。原0.3.0键不含形成回执，0.4.0不会静默把旧键当成新缓存命中。

缓存命中仍复制到本run、校验字节/表结构并做当前审计。每份run自足；共享缓存离线不影响已复制证据。缓存损坏报错，不能静默重算掩盖污染。同一共享地址只允许一个发布者，锁冲突会报错；本版本没有调度、等待重试或多进程runner。正常写入结束移除锁；异常进程退出留下锁时，应确认原进程已结束、保留诊断后再人工处理，不能盲删活跃锁。

共享行情准备只用于FSTA连续份额引擎，账户状态不共享。持久化后runner仅保留日级评价数据，逐笔账簿仍完整落盘。events记录lookup、replay_and_audit、write、readback、cache_publish及命中后audit；replay与其内部审计尚未进一步拆开。progress在每项完成后更新。

## 查询旧机制和失败原因

```powershell
./.venv/Scripts/quant-research.exe memory --query receivables_quality
./.venv/Scripts/quant-research.exe memory --mechanism risk_diversification --failure-layer execution
./.venv/Scripts/quant-research.exe memory --query 分红 --limit 8
./.venv/Scripts/quant-research.exe memory --formula-key financial_sector_tactical_allocation:residual_variance:v1
```

返回原始判断、下一次检验、原文路径及决策哈希。同一机制可以跨lane查询；相似命中仅供参考，不会自动关闭另一资产上的假设。已观察的同lane同key/同公式仍须重开合同。标签从原公式key和失败检查确定性生成，属于索引，不是自动识别的经济因果，也没有新造策略胜率。

原75项decision对象原样保存；`tools/publish_research.py`生成发布登记的包内投影及知识注释。未来agent可先看本页，或直接使用安装包的memory命令，不必加载全账簿。

## 来源变化如何成为重开证据

`verified_source_correction`或`prospective_data`合同除已有说明、人工机制审查和文件哈希外，需提供`previous_snapshot_roots`，按被匹配的历史item_id指定旧快照集合目录。旧/新集合中的各来源manifest都须列入`evidence_refs`。

程序校验完整来源字节及旧决策中的快照身份，用同一当前adapter分别读取旧/新来源，比较该机制的目标、形成回执和有效样本/标的内的执行输入。五条lane均有输入投影；无关字段、研究期外改动或只改manifest说明，不会自动取得重开资格。变化路径和两侧投影哈希写入新计划。

这是保守的必要条件：有意义的原始字段修复若未改变实际消费投影，也不会自动放行，需进一步裁决。`prospective_data`还要求实际新决策日期；日期增加本身不证明未曾看过，不会自动获得独立样本外资格。旧/新来源无法同时重建、未知lane未定义投影时，数据重开会拒绝。经济机制变更仍需人工审查，未宣称语义去重完全自动化。

## 预测—观察—修订

```powershell
./.venv/Scripts/quant-research.exe learning status --journal reports/optimization-v1/learning
./.venv/Scripts/quant-research.exe learning register --journal reports/my-study/learning --input prediction.json
./.venv/Scripts/quant-research.exe learning evaluate --journal reports/my-study/learning --input observation-bindings.json
```

预测须含claim_id、prediction、falsifier、scope、dependencies、criteria、evidence_refs。criterion由metric、operator（`>=`/`<=`/`==`）和固定threshold组成；学习日志内OPT-P01提供真实例子。evidence_refs为path/sha256，路径相对`--evidence-root`，默认当前目录。

验证文件用bindings把每个metric映射到某一证据JSON的字段路径：`{"gain":{"evidence":0,"path":"metrics.gain"}}`。观察JSON须有带时区的observed_at，晚于登记且不在未来；实际指标从哈希匹配文件读取，不能仅提交“已通过”。未给足指标为inconclusive，有任一反例为refuted，全部达到条件才为supported；无验证为pending。

修订使用新claim_id、supersedes和revision_reason追加登记，不改原阈值或失败观察。日志有链式哈希、单写锁和fsync；提交/归档提供外部身份。它不能证明观察JSON的经济事实真实，不能阻止掌握全部文件的人重造整条链，事实仍需原始证据、代码和审查。

本版OPT-P01的时间条件达到、峰值内存条件未达到，整体refuted；OPT-P02是待验证的下一次内存定位实验。FSTA06-CAPACITY-P01继承旧后续合同，仍为pending。没有以工程验证代替策略收益研究，也没有自动调整生产参数或分配实盘预算。
