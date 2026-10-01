# FIRE65 结案后补充证据与措辞澄清

此文件在中央任务真实`completed`、原有`README.md`、五份经济复盘及`closeout.json`冻结之后追加，不改写那些已登记的原字节。它随报告树后续NAS保全与异目录回读，不能倒称为收益前假设或原closeout证据。

1. FIRE65-04复盘中的“全期候选普通年化4.281%显著低于深度control11.470%”仅为**金额/点估计差距较大**的描述，不代表统计显著性；独立功效评价未运行，旧窗口已暴露。其`active-window.json`里提款角色的`full_peak/trough/full_max_drawdown`直接按**已经扣除提款的原始NAV**计算，仅为提款现金抽离后的净值路径诊断；原生`daily_return`口径的提款回撤另行调整外部提款，不应把原始NAV曲线称为“含已付提款的NAV”，也不应将两种回撤混作同一统计量。此处澄清不改变第04项关闭结论。
2. `finalize.py`在首次运行三包`archive`之前，已将代表验证账户目录的分类从仅`representative`改为所有`representative*`目录，以涵盖本轮`representative-v3`。这是归档前的代码修正；没有发生过归档失败，130个角色路径与105个唯一campaign账户身份按原账分别计数。冻结策略`policy_v3.py`和原生比较账户均未因此改变。
3. 首次中央`close`命令直接运行于终端会话，未在启动前将完整stdout/stderr重定向到文件；不能声称保有完整首跑命令原始日志，也不为了补日志重跑账户或再次close。工具会话中可见并在此转记的**摘录**依次为：`closeout: checking candidate and reference accounts`；`closeout: evidence verify 0/20005`至`20005/20005`；`closeout: evidence stage 0/13970`至`13970/13970`；`closeout: evidence register 0/13970`、`13970/13970`；`closeout: evidence readback 0/13970`、`13970/13970`；`closed completed`。中间批次输出未全量转记。真实中心`closeout.json`、任务阶段/最终时钟、NAS对象登记与回读可独立核验完成状态；此日志缺口仍如实保留。
