# 保留十年债核心的股金下行风险平价：收益前冻结计划

实际Base十年债核心外的风险袖可同时承受股票与黄金各自下跌。用两者最近63日负收益平方均值开根号的倒数配宽基和黄金，可能降低风险袖的共同左尾损失；黄金与股市时变联动、低本金整手及额外最低佣金可能吞噬保护。这个规则不以股金协方差正负做进退时点。

公式及必要控制：T收盘保留实际Base的511260目标。余下Base目标总和作为风险袖，候选对159919/518880按各自63日负收益RMS倒数分配，匹配控制为同债核心、同袖两资产固定各半；完整44列协方差只向下封顶。两只风险资产和债券均须在真实账存在，63日来源日数不是目标或有效交易事件。

历史原文应用：AER240-01股金负协方差条件黄金叠加只在黄金负协方差形成状态注入风险袖30%，相对精确父普通/延迟为正而成本转负，三情景仍输Base；AER236-04对宽基/红利按下行RMS配权三情景均输固定各半。本项问不同经济资产与保留债核下的持续下行风险预算，不沿用旧门槛或状态。两旧负结论分别限定其冻结载体和配置。

可证伪与边界：若宽基与黄金在三个原生情景无真实新买和持有，或配权对同核心固定各半及Base净收益、风险无持续支持，尤其费用或现金差占主导，则此跨资产尾部预算不支持晋级。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Eleven actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
