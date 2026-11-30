# 历史策略拾遗收尾 · 2026-11-30

从 480 个历史策略定义中，选入重构的 34 个原定义已有 **251 / 272 个标准周期**取得本机独立回测服务的工程签名，26 个跑满八期，8 个部分完成。八期指七个各自空仓起步的年度账户，加一个从 2020 年贯通至 2026-09-30 的连续账户。额外验证的 FSTA08-04 真实整股修订为 0 / 8。此次处理了另外 42 个已决定淘汰的定义，查完剩余 29 个缺格，新增资金回测和签名均为零。329 个保留项和 75 个暂缓项的去向见[原盘点](../../docs/research-framework/historical-strategy-inventory.csv)。

## 拾遗留下的研究成果

| 策略或方向 | 同资金、同窗口的历史结果 | 研究结论 |
| --- | --- | --- |
| T43 跨资产趋势 | 修正开盘读取全天高低价的问题后，实际成交、现金和每日净值相同。连续账户年化 5.73%，同资产池去掉趋势筛选为 5.08%，真实基准为 0.53%。 | 趋势筛选本身贡献约 0.65 个百分点年化。2021、2024 两个独立年度落后真实基准，开盘排队成交能力仍待证实。[逐期对账](../research-t43-salvage-20261129/README.md) |
| TREND58 成交额加权 | 连续累计收益 53.93%，同池不加权为 36.23%，真实基准为 3.52%。 | 加权在连续期贡献了 17.70 个百分点，但七个独立年度中有三个落后不加权组合。[对照与开盘修订](../salvage-trend58-fire68-20261129/README.md) |
| 趋势 R5、R8 风险预算 | 两项连续累计收益为 44.83%、44.23%。它们继承的七资产组合已达到 43.62%。 | 对共同起点的年化增益分别约 0.14 和 0.07 个百分点。把全部领先归给风险预算会高估新规则的贡献。[候补复盘](../salvage-reserves-20261129/README.md) |
| FIRE 分红和现金流 | 16 个候补连续账户全部落后于原基准 I9A3 的 86.09%，最接近的一项为 78.77%。首批 FIRE53 在提款情景被迫卖出 3 次，原基准 0 次。 | 这些变体均缺少替换原基准的证据。FIRE53 的历史表现也不支持“分散分红月份可缓解提款压力”。[16 项对照](../salvage-reserves-fire-20261129/README.md) · [FIRE53 提款账](../salvage-fire53-20261129/README.md) |

这些窗口都已用于研究。这里的领先、落后和修正结果有账可查，实盘采用还受成交条件和数据版本限制。[首批及候补验收口径](../../docs/research-framework/historical-strategy-reconstruction.md)

## 29 个周期为什么仍然缺

| 原策略或修订 | 缺格 | 核查结果 |
| --- | ---: | --- |
| Trend60 两项、Trend61 三项 | 10 | 都缺 2020 年度及连续账户。首次形成信号要求七只 ETF 各有 63 个日收益。Tushare 日线实查三只只有 6、0、19 个，159981 在首次形成日之后才上市。 |
| AER253-04 | 2 | 2020 年五个角色均未形成可用的新信号。2023 年候选只在 12 月 28、29 日选中黄金，延迟两个交易日的情景无法在年内完成合同要求的新买入。 |
| EMN56-01 | 2 | 2023 年度及连续账户遇到同一个春节缺口。原代码每五个交易日重选股票。两版原始快照均显示 1 月 20 日有 1,665 只，下次为 2 月 3 日的 1,742 只。1 月 31 日距上次选股已 11 个自然日，原合同最多允许 10 日。两版各有 80 / 81 次选股与原件逐字段一致。 |
| TREND-RISK-RECENT-54 | 7 | 三个风险系数用到了截至 2024-09-06 的 988 个日收益，2020 至 2024 五个年度及连续账户均无法在期初使用。2026 年度和连续账户另缺 9 月 14、21 日选股所需的原版筹码数据。Tushare 能返回这段数据，但同一股票同一天的获利比例从原件的 87.80% 变为 89.81%，另有三个成本分位变化。NAS 正式筹码表、隔离表和修复日志均无所需尾段。2025 年已签发。 |
| FSTA08-04 真实整股修订 | 8 | 2020–2026 七个年度和连续账户均需真实开盘竞价量。现有账号在 2020、2026 两个实际查询日期调用两个竞价接口，四次均返回未授权码 40203。日线和首分钟成交量无法证明在同一开盘价可成交的股数，部分持仓还缺换股、零股及权益结算依据。原有复权单位版本已签八格，独立保留。 |

其中 20 格已经遇到原规则在该窗口无法满足的条件。另 9 格仍有明确的补资料路径，即找回 RECENT-54 的 2026 同版筹码原件，以及 FSTA08-04 八期所需的竞价和结算记录。Tushare 的历史开盘竞价接口需单独开通，上证所也列有沪市开盘集合竞价历史产品。取得行情后仍须确认时间、成交量单位、沪深覆盖及持仓对应的权益依据。[29 格逐项及重开条件](<//FNOS/backtesting_archive/quant_research/tests/salvage-final-20261130/gap-closeout.json>) · [本轮 11 次接口实查](<//FNOS/backtesting_archive/quant_research/tests/salvage-final-20261130/tushare-observations.json>) · [原件、日历与 NAS 表核查](<//FNOS/backtesting_archive/quant_research/tests/salvage-final-20261130/gap-evidence.json>) · [Tushare 接口](https://tushare.pro/document/2?doc_id=353) · [上证所历史数据](https://www.sseinfo.com/services/assortment/historical/)

## 42 个淘汰定义怎样处理

按唯一策略编号核对了趋势 29 项、FIRE 12 项、金融板块 1 项。开工清单里的 **270 格**只按策略和标准周期去重。同一格可能有多次比较，原研究也有单独的比较窗口。按实际交付编号，在 20 个历史任务中找到 **316 个已完成比较和 3 个受阻比较**。其中 19 个任务有成绩要撤下。中央当前交付现存这批定义的成功比较为零，历史版本保留淘汰依据。[逐定义决定及比较编号](<//FNOS/backtesting_archive/quant_research/tests/salvage-final-20261130/retirement-decision.json>) · [中央变更回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-final-20261130/withdraw-receipt.json>)

直接删除 27 份结果、23 份经济复盘和 7,205 份账户清单或账表，共 **7,255 个文件、386,685,575 字节**。随后清掉 655 个空账户目录，重复的清理计划和已释放的锁文件移至 `D:/cleanup/quant-research/salvage-final-20261130`。删除量按原文件逻辑大小统计。共享 NAS 卷实际净增加的可用空间没有测量，MySQL 表空间未收缩。冻结版本、通过内容摘要引用的归档和签名原件按原编号可查。[文件删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-final-20261130/loose-complete.json>) · [临时产物去向](<//FNOS/backtesting_archive/quant_research/tests/salvage-final-20261130/scratch-cleanup.json>)

通过正常看板入口复查全部 42 项，39 项已无策略详情，3 项各只显示一条阻塞记录。两份退下的历史签名按运行编号重新验证，各 15 个角色账户通过。作为交叉检查保留的 R5 下行风险预算能在看板读回连续 1,636 天净值，五条研究线的 27 个候补当前交付引用也全部读回。正式收尾记录位于 NAS MySQL 的 `operational_review / historical-salvage/final-20261130`，其中列出了逐格证据和删除清单的归档摘要。[看板复查](<//FNOS/backtesting_archive/quant_research/tests/salvage-final-20261130/dashboard-readback.json>) · [两份签名复验](<//FNOS/backtesting_archive/quant_research/tests/salvage-final-20261130/protected-signed-verify.json>) · [中央收尾回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-final-20261130/central-receipt.json>)
