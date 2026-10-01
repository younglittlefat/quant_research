# 消费医疗双行业下行损失预算：收益前冻结计划

AER242-05的收盘位置偏配在成本情景反向，说明额外换仓的收益脆弱。若医疗与消费的下行损失规模不同，按已观察半方差分配或有组合保护价值；但交易、风险上限和行业负收益仍可能抵消。

公式及必要控制：形成日用159928消费与512170医疗最近63日收益的负部平方均值作半方差，各取倒数平方根并归一化，配置Base当日总目标到两行业；matched固定各半。两者独立受44列63日Base协方差向下封顶。无负收益样本不能假装零风险，触发数据不可用；不使用当前窗口账户收益调权。

历史原文应用：AER241-01的六行业下行共损矩阵三情景中T+2反向，AER242-05两行业收盘位置普通/T+2微有正差但成本反转。本项只在同两行业风险预算上检验半方差，不把旧六行业或价格位置重命名为新信号；本轮灵活历史变体，固定各半是直接去风险估计对照。

可证伪与边界：若半方差目标不能真实交易，或三情景相对固定各半及Base的净收益、波动和回撤没有同时改善，当前双行业风险预算不能晋级。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Eight actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
