# 宽中盘隔夜与日间价格再定价差：收益前冻结计划

同一ETF隔夜跳空若被当日收盘回吐，持有全天的可交易收益未必和跳空方向一致。两只宽基在过去20日的日间减隔夜价格变化差，或能区分交易时段内真正获得承接的风格；也可能只是原始报价的除权噪声与反转。

公式及必要控制：T收盘对159919、510500各取最近20个已核报价日，逐日计算log(raw_close/raw_open)-log(raw_open/raw_pre_close)，取均值；选择较高者承载真实Base当日总目标，相等选159919。matched固定159919承载相同总目标，不用时段差。两者均受完整44列63日Base协方差向下封顶；T+1/T+2才成交，绝非日内回转交易。

历史原文应用：A198检验跨资产日内与隔夜趋势共振并未获开发资格；这里检验同两只宽基的日间相对跳空吸收，既不选两段都正的资产，也不声称旧失败被推翻。AER242-02的风格逆向取总收益与连续状态，不是时段分解。历史检索有界，分类为本轮独立探索但不称学术首创。

可证伪与边界：原始报价前收盘未能反映拆分/分红将阻断PIT认证；若无真实双载体买持，或三情景未胜固定宽基和Base且风险过高，则该时段再定价规则不支持晋级。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Eight actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
