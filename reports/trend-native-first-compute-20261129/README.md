# 趋势扫描首算与基准回调实测

这次验证两个问题。第一，给定原始行情，重新生成所有趋势信号需要多久。第二，账户从空仓开始，用当日真实现金和持仓调用基准策略，需要多久。扫描可以在候选之间共用，基准订单、成交、持仓和净值都由各账户单独计算。工程结果归档在 [NAS 实验目录](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129>)。

## 首次生成扫描

输入为冻结的部署引擎、标的池、配置和逐标的行情。两臂都按形成日截取相同的 500 个自然日窗口。新版每个进程只解析一次标的行情，直接调用三个组件，保留需要的原撮合状态，省去生成账户目标和统计回测表现的工作。首算目录为空，保存新文件后才打开历史信号作核对。

完整周期从 2020-01-02 到 2026-09-29，覆盖 1,635 个形成日、4,905 个组件扫描结果和 84,855 个标的信号。先跑新版，再在同机以相同的 8 个工作进程重跑旧算法，两次均从零计算。新旧 Parquet 文件逐字节一致。新版进程树峰值内存为 1.28 GB。[完整同机对照](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/scan/matched-full-comparison.json>)

| 实际耗时 | 旧版 | 新版 | 加速倍数 |
| --- | ---: | ---: | ---: |
| 从来源准备到生成并核对 | 546.50 秒 | 75.86 秒 | 7.20 倍 |
| 其中扫描计算和写出 | 541.66 秒 | 70.87 秒 | 7.64 倍 |
| 其中来源暂存 | 4.14 秒 | 4.24 秒 | 0.98 倍 |
| 工作进程扫描 CPU 时间之和 | 4,101.50 秒 | 484.80 秒 | 8.46 倍 |

按本轮同条件实测，完整阶段耗时剩 **13.9%**。压到十分之一需要 54.65 秒，尚差 21.21 秒。前次拾遗记录的 1,021.79 秒与本次新版相除为 13.47 倍；两次旧版自身的墙钟差异已经很大，验收采用本轮同机重跑的 7.20 倍。

两组各 48 日的交叉对照一组先跑旧版，一组先跑新版。使用 4 个工作进程，数值库每进程 1 线程。建进程、算信号并写出结果用时分别为 **36.55 → 7.52 秒**、**36.65 → 7.50 秒**。两组输出文件均逐字节一致。普通扫描命令还用修改过的行情生成了 9 月 28 日和原扫描范围以外的 9 月 30 日，两日都与原引擎一致。[交叉计时与工作量](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/scan/scan-summary.json>) · [普通入口验收](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/scan/ordinary/ordinary-proof.json>)

“首算”指没有已有的计算结果可用。两臂从 NAS 取冻结来源，暂存到本机同一块盘，在各自新建的空目录计算。本机和 NAS 的文件读缓存保持自然状态，没有测量物理冷盘。两组交叉对照的工作进程扫描 CPU 时间分别从 90.78 降到 10.77 秒、104.27 降到 12.36 秒，反映了实际省掉的计算。资金作业与完整扫描串行执行。[测量计划和环境](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/scan/measurement-plan.json>)

## 真实账户的基准回调

新版在内存中向同一部署函数传入账户当天的现金、持仓与成本。账户快照只供该次调用使用。用相同的行情准备方式做无资金的 A/B/B/A 测试，覆盖 24 个日期的空仓和持仓快照，共 48 种输入，每轮产生 46 笔可执行订单。完整有序决策逐字节一致。单看回调，两次旧版为 2.33、2.18 秒，两次新版为 1.09、1.08 秒，约快 **2.08 倍**。[逐例摘要和计时](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/callback/local-callback-ab.json>)

2024 年 T43 原合同在旧版和最终部署版各提交一个新作业。为单独测量资金阶段，两次作业固定同一份扫描证明，所引用的扫描文件与上文全量首算产物逐字节一致。每次 12 个账户从 10 万元空仓起算，涵盖候选、真实基准、现金和去趋势对照的标准、双倍成本和延后执行情景。三本真实基准账回放、保存及审计合计 **44.65 → 25.42 秒**，快 **1.76 倍**。整个作业从提交到独立读回 **102.52 → 83.23 秒**，节省 **18.8%**。其中核验阶段为 22.72 和 22.97 秒。96 张账表逐字节一致，涵盖 2,904 条每日账户记录、2,892 条决策和 1,102 条成交表记录，签名评价一致。开发中间版本的整格用时是 82.07 秒。[最终版本独立核账与阶段计时](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/signed-t43-final.json>) · [中间版本记录](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/funded-comparison.json>)

## 另一项策略能否受益

T45 债券策略走普通历史回放入口。对照版已经使用内存账户快照，但 T45 仍会逐日重复解析行情文件。最终版把行情准备放在同一引擎的共用入口。每个标的首次读取时核对冻结文件，此后只把截至当日、符合窗口的独立副本交给决策函数。无法安全切片的行形态沿用原加载器。

T45 的 2024 年同一格，两次各新算 15 本账。回放阶段 **257.48 → 74.96 秒**，从提交到签名读回 **289.86 → 106.62 秒**，快 **2.72 倍**。两次签名评价一致，120 张账表逐字节一致，覆盖 3,630 条每日账户记录和 1,213 条成交表记录。这一格是跨策略工程验证；T45 的八格拾遗交付另行计数。[T45 核账与阶段计时](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/signed-t45-final.json>)

## 后续 agent 如何使用

本机工程实例 `t43-salvage` 当前运行 `t43-salvage-04`。研究端使用活动指针，服务使用同一 MySQL 队列和 NAS 档案。下列命令列出实际可提交的 17 个计划，包含 T43 两种合同的八个周期及 T45 的一个工程验证周期。

```powershell
$env:QR_BACKTEST_INSTANCE = 't43-salvage'
& ./ops/backtest_service/client.ps1 plans --lane trend_following
```

按返回的试验 ID 和定义摘要走标准提交、状态和验签命令。研究端已从当前版本读回 T43、T45 的最终回执和旧版 T43 回执。服务和 worker 两个计划任务均已核对运行状态。实现适用于本次核验的部署引擎与数据合同，其他引擎走原路径。标准 `trend_deployed_base_v1` 原生 provider 使用独立实现，本次数字对应扫描工具及独立服务的部署版回放。此次工程验证按原合同评价，开盘时点等限制保存在签名结果中。前次 T43 整轮约一小时的流程只在本次复测了上述阶段。[服务使用说明](../../ops/backtest_service/README.md) · [部署及普通客户端验签](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/deployment-readback.json>) · [已安装源码和计划归档](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/t43-salvage-04-snapshot.json>)

相关测试共 50 项通过，其中实时 MySQL 并发队列用例单独启用并运行。[测试记录](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/integration-tests.txt>) · [MySQL 队列测试](<//FNOS/backtesting_archive/quant_research/tests/trend-native-first-compute-20261129/mysql-queue-test.txt>)
