# 固定权益袖的国债期限对冲质量：收益前冻结计划

已持沪深300风险袖时，五年和十年国债对该权益收益的历史协动可能不同；用协方差较低的一只债券承担固定债袖，可能在股市坏期改善实际保护，也可能只是追逐利率行情、增加换仓和最低费。

公式及必要控制：形成日T收盘对159919沪深300、511010五年债、511260十年债取最近63个同日小数总收益；分别算沪深300与五年、十年的样本协方差，候选选协方差较低的债券，平手选五年。候选始终将真实Base当日总目标原始50%给159919、50%给所选债；matched始终原始50%给159919、50%给五年债，去掉期限对冲质量排名。两角色都用完整44列63日协方差按真实Base原预测风险只向下封顶；T+1/T+2才原始开盘执行，不用未来股债相关性、收益或账户结果。

历史原文应用：AER223-03/07以近20日股债相关符号增减股票参与或全股/全债切换；AER228-05以金债协方差符号增减黄金；AER239-04及AER240-01门控股金保护，AER228-04和本轮04以权益20日亏损状态改变纯债期限。本项不决定是否参加股票、不门控黄金、也不以股市涨跌选债；固定股票原始份额后比较两债与已持股票的相对协方差，直接控制为同份额固定五年债。两债自身久期、收益和费用可同时变化，若改良来自长债单边收益而非坏期保护须如实归因。历史检索有界且外部旧文档覆盖不全，不称学术首创。

可证伪与边界：若两债目标无真实差异/整手成交，或候选相对固定股+五债及真实Base三情景净收益、波动、回撤与坏期保护未改善，或仅是长期债券机会成本/费差，则这一定义的期限对冲质量规则不支持晋级。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual daily deployed 44-carrier Base, candidate and fixed five-year necessary control use independent native accounts under normal T+1/5bps, cost T+1/20bps and delay T+2/5bps, 100-share lots, 3bps proportional commission minimum CNY5 and 2/17bps adverse slippage. Both target roles use retained T-close 63-session 44-column covariance to cap predicted variance at actual Base only downward, with no ex-post equalization of realized cash, risk or fees. Original 12 target/effective events, 42 active return days, 1pp/80% planning power, net return/risk/stress/PIT/capacity/future confirmation gates unchanged. Source dates, target changes, filled events, active days and design power are distinct units. The fully exposed cohort is development evidence, never independent validation; first-publication PIT and exact opening depth remain unproven. AER243-04 original failed seven-path comparison and linked repair are not a new independent candidate; this additional distinct definition is frozen before its own target and account returns.
