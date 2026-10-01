# 低权益预算的国债期限对冲质量：收益前冻结计划

当现金和整手约束要求低权益预算时，保留10%沪深300并把90%原始预算交给与沪深300协方差较低的国债期限，是否比相同10/90预算下固定五年债，在三执行情景改善实际坏期保护与净收益？

公式及必要控制：T收盘用最近63个同日小数总收益比较沪深300与五年/十年债券样本协方差，候选选较低的债券，平手选五年。两角色固定真实Base总目标的原始10%给159919、90%给债券；matched固定五年债，候选可选五年或十年。完整44列63日协方差按真实Base预测风险只向下封顶；T+1/T+2原始开盘执行。10/90为全新预先冻结配置，不复用第06项50/50失败定义。

历史原文应用：AER223-03/07以股债相关符号改动股票参与；AER228-05以金债协方差调黄金；AER239-04/240-01门控股金保护；AER228-04及本轮04按权益跌幅改变纯债期限；本轮06固定50/50在收益前整手探针失败。本项固定原始10%权益、90%债券，问题是相对债券期限协方差选择，matched同份额固定五年债。低权益比例源于第06项公开的整手失败，仍须先冻结再做第07项目标探针；历史覆盖有界，不称学术首创。

可证伪与边界：第07项若两债目标缺真实差异/任一必需头寸不具整手能力、原生账户无必需成交，或相对同10/90固定五年债与真实Base三情景净收益、波动、回撤/坏期保护未改善，或者利润仅由十年债单边行情和费用解释，则不能晋级。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual daily deployed 44-carrier Base, candidate and fixed five-year necessary control use independent native accounts under normal T+1/5bps, cost T+1/20bps and delay T+2/5bps, 100-share lots, 3bps proportional commission minimum CNY5 and 2/17bps adverse slippage. Both target roles use retained T-close 63-session 44-column covariance to cap predicted variance at actual Base only downward, with no ex-post equalization of realized cash, risk or fees. Original 12 target/effective events, 42 active return days, 1pp/80% planning power, net return/risk/stress/PIT/capacity/future confirmation gates unchanged. Source dates, target changes, filled events, active days and design power are distinct units. The fully exposed cohort is development evidence, never independent validation; first-publication PIT and exact opening depth remain unproven. AER243-04 original failed seven-path comparison and linked repair are not a new independent candidate; this additional distinct definition is frozen before its own target and account returns.
