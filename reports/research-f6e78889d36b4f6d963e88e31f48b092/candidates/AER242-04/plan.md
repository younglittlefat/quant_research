# 低相关时才分配恒生风险的内地港股地域袖：收益前冻结计划

恒生与沪深300承受不同地域和汇率风险，只有历史联动足够低时加入恒生才可能改善地域分散；联动估计不稳定且港股拖累、汇率与交易费用会抵消预测风险收益。

公式及必要控制：形成日T收盘从159919沪深300与159920恒生各最近63日十进制总收益计算Pearson相关；严格低于0.5时当日Base总目标等额投两只，否则全投159919。matched始终全部投159919。两个角色按完整44列同窗口协方差与实际Base预测方差只向下封顶，原生100股与执行成本不变。0.5是事前分散相关界，不根据本窗口候选收益调参。

历史原文应用：AER240-05固定沪深300/恒生70/30问地域常设分散，但三情景均输Base；早期地区领先/传染问题使用相对价格方向，不检验相关条件何时使地域分散有风险价值。这里用联动强弱选择是否承担恒生，不重命名固定比例为新机制；必要控制为不加港股的固定沪深300，旧固定分散账户作为已曝光强参照另按SHA读取。

可证伪与边界：若低相关状态无恒生整手新买，或账户实持后对固定沪深300及Base的收益、风险和压力情景无稳定改善，不能把预测相关低当作已实现分散收益。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Nine actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
