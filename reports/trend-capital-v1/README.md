# 趋势跟踪：10万元同 cohort 比较

2026-09-11 用户将趋势 lane 的标准回测初始资金统一为100,000元人民币，要求当前每日部署策略和已探索候选按原17个 cohort 重新比较。当前处于新资金的执行验收与重测阶段；正式状态从中心 `research handoff --lane trend_following --compact` 读取。

配置：[trend_backtest.json](../../src/quant_research/data/trend_backtest.json)。本任务：[趋势研究要求](../../docs/trend-continuous-requirement.md)。原1万元结果：[17个cohort复盘](../trend-continuous-v1/cohort-review.md)，其代码、费用、失败和证据继续保留。

新比较保持每日 Base 的20只ETF及原生函数、候选的七只ETF与原公式、原20日形成日历、17个窗口和原评价门槛。全部角色/路径使用100,000元空仓独立起账。基金单位、整手、500元最低订单额及至少5元佣金不变；重新运行账户，不能将原1万元净值线性放大。

数据仍为已验收的当前修订历史版本；本金变化不构成新经济机制、新样本外或实盘切换许可。实际账户、资金审计、同本金对照及NAS证据完成后再更新本页结论。
