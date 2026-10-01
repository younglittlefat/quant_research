# 沪深300与中证500相对涨跌的短期逆向配置：收益前冻结计划

同宽基与中盘ETF在短期表现背离后可能有风格均值回归；此前20日跑输的一侧下一持有期或获得补涨。AER239-05以领先者顺势持中盘三情景输固定宽基，本项事前检验相反的逆向风险来源；下跌可能是持续基本面恶化，逆向会持续亏损。

公式及必要控制：T收盘从最近20日十进制总收益连乘计算159919与510500相对回报；若沪深300严格领先则全Base当日总目标投中证500，否则全投沪深300；同值投沪深300。matched同日同总目标固定沪深300，并分别按44列63日协方差对真实Base预测方差只向下封顶。普通、高成本及延迟原生执行不变，旧AER239-05领先择中盘账作为独立强参照而非新增候选。

历史原文应用：AER239-05以中盘相对宽基20日正向领先择中盘，三情景相对固定宽基-2.146/-3.881/-1.928pp；AER238-03中盘承压时全退债亦未持续胜固定宽基。此处没有换相邻窗口或门槛，而反向检验风格回归与顺势的经济方向。旧赢家的失败不自动证明输家有效。

可证伪与边界：若目标未在两个宽基间切换或中证500无实际买入，或相对固定沪深300与真实Base三情景净收益/回撤不支持，且已曝光顺势强参照也不弱，则短期逆向实现失败。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Eleven actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
