# 研究效率记录与复用操作

2026-09-16，第一轮实现。适用于注册表中的五条 lane，也覆盖真实 AER 持续研究与历史趋势 worker。金融公式、资金、费用和资格门槛保持原合同。前后实测结果另见执行计划链接的最终报告。

## 1. 每批从开始研究到完成归档使用一个任务编号

整个任务第一次查资料前启动计时，完成研究、复盘和归档后结束。不要每次恢复都重开起点。命令行 `run` 自动记录的是该次程序运行范围；它不能代替包含研究者设计、沟通和等待的完整任务时间。

```powershell
quant-research timing start --path D:/research/task/timing.jsonl --run-id aer-round-example --lane adaptive_etf_rotation
# 工作期间，子进程沿用这个任务编号；各进程写自己的文件。
$env:QR_RESEARCH_CONTEXT = '{"run_id":"aer-round-example","lane":"adaptive_etf_rotation"}'
# 完成研究、复盘、NAS冻结及MySQL回读后：
quant-research timing finish --path D:/research/task/timing.jsonl --run-id aer-round-example --lane adaptive_etf_rotation --status completed
```

例子路径须替换成实际任务目录。首次进程启动前的工作如果没有计时，保留缺口，不补造时间。同一记录已开始或已完成会拒绝重置；失败重试用独立尝试目录，仍归入原任务。完成整个任务后再冻结完整耗时包，回执放在包外，避免归档后继续修改冻结文件。

Python 入口使用 `adapters.storage.ResearchTiming` 的 `activate()` / `stage()`。研究设计、来源、信号、账户、核对、报告、归档分别包一层阶段；已知等待显式记录为 `waiting`。可附 `expected_seconds`、新/继承思路数、`code_ref`、`input_ref`、`trial_id`、`parent_mechanism` 和 `rework_reason`。这些字段记录实情，不推测模型内部思考时间。试验资源结算与这些实测秒数是两套不同用途的记录，不能混加。

## 2. 先做一份有依据的可行性判断

先使用 `storage search --lane ... --query ...` 取中心历史；保存查询结果及哈希。在大量补录之前，记录思路、历史引用、来源状态、覆盖年份、更新频率、真实信息次数、发布时间可靠程度、这次能回答的问题、处理结论和下一步。

`quant-research feasibility --input CARD.json --out CHECKED.json --workspace WORKSPACE` 只检查说明与证据完整性，不计算候选收益。`proceed_historical` 要求来源完整且存在真实事件；`bounded_probe` 用于有限补查；`stop` 表示暂不继续。季度数据展开成日频不会增加季度事件数。没有设置所有 lane 通用的最低事件数，原功效及晋级检查仍执行。

新持续研究 mandate 设置 `efficiency_policy.require_feasibility=true`，`direction` 和 `plan` 读取同一份 `feasibility`。新账户计划需要 `proceed_historical`；来源补查可以使用 `bounded_probe`。旧 mandate 不强行补写，历史记录继续可读。普通 `run --feasibility FILE` 接受以 item_id 为键的判断表，并在市场数据加载前检查。

## 3. 冻结交付范围，复用有效账户

普通批次和持续研究在账户计算前写 `workload.json`，记录角色、场景、实际账户地址和不同账户数。普通批次还有逐项 `delivery.json` 及整体 `delivery-summary.json`；中断或 limit 停止不会删除未交付行。持续研究仍逐试验执行，失败从中心失败记录追溯，不能将缺价当成策略负结果。独立思路数与参数、cohort、场景和重试数分开。

普通入口沿用 `--account-cache`；持续研究在新 mandate 明确填写绝对路径 `account_cache`，请求会核对与冻结合同一致。只有身份一致才复用；仍复制到本次 run 并执行资金审计。复制阶段改用文件哈希、Parquet 行数及字段核验，避免仅为复制而反复解码整套账表。实际消费与最终核对仍读取完整账表。Windows读者短暂占用输出文件时，只有限重试原子替换，最多额外等待0.175秒；不重做账户，持续失败保留错误。

数据准备使用一次 `Snapshot.reuse_scope()`。作用域首次完整验哈希，后续确认同一清单及文件元数据未变；不跨任务跳过验证，不共享可变 DataFrame。普通多 lane Context 继续复用已有共同准备，持续研究中的候选与 Base 使用同一验证作用域。

旧历史脚本及冻结运行包仍按其原始哈希保留。当前历史 AER 入口取消全局替换 Snapshot 类，改用局部作用域；趋势 worker 自动传递 lane 和思路编号。新脚本版本需要新登记合同，不能拿旧 driver_ref 直接运行。历史趋势按整个批次记录起止，子 worker 只记录阶段，不能把多个子任务时间加成父任务总历时。

## 4. 一份日志生成摘要和明细

```powershell
$logs = Get-ChildItem -LiteralPath D:/research/task -Filter *.jsonl -Recurse | Select-Object -ExpandProperty FullName
quant-research efficiency --logs $logs --out D:/research/task-efficiency
```

只传计时/事件日志，不要混入其他 JSONL 数据。输出 `efficiency.json`、`overview.csv`、`phases.csv`、`attempts.csv` 和中文摘要。仅生成报告不会调用账户计算。

总历时使用有效任务起止；覆盖时间按阶段区间取并集，父子和并行阶段不重复计数。阶段工作量保留包含子阶段的原值，不能相加当成总历时。无时间、无账户量、无 CPU 记录均显示未知；没有观测的 lane 也不推断为暂停或零消耗。暂停状态以中心 handoff 为准。首份可比较证据由完成核验后的 `evidence_available` 事件记录，不把第一张账户表当成完整比较。

工具提供来源工作超过30分钟、超过同口径估计两倍，以及已有至少三个同类账户后超过其中位数三倍的提醒。同类账户由明确的 `comparison_key` 标识，不能把不同窗口、缓存状态或市场混在一起。连续三次没有可执行思路、连续一小时没有新证据仍由研究者在阶段结束时检查并记录处理理由；当前工具不自动推断研究进展，也没有常驻服务。同一问题合并说明，提醒不恢复已取消的内部资源上限。

## 5. 验证范围与尚不能声称的结果

公共账户层、普通五 lane 入口、持续研究、真实 AER 历史入口和趋势历史 worker 已接入。账户保存/复用、旧记录兼容、失败、时间重叠、可变输入隔离等用工程测试验证；真实 AER 前后对照由独立同模型 agent 执行。股票/FIRE/FSTA 与趋势沿用各自的经济与现金流测试，不为计时重跑全部历史。

旧任务的缺失设计/等待时间无法恢复；新入口接入不等于每条 lane 已有完整真实整轮计时样本。批次早停后继续无关思路仍由现有逐试验流程和研究者负责，不新增调度器。真实批次需要同时交付原计划中的受阻项、准确性检查、NAS/MySQL回执和限制说明。第一轮实测不支持长期平均或P95承诺。
