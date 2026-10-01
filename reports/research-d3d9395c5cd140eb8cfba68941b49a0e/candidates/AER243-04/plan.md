# 权益受损状态下的国债久期需求：收益前冻结计划

股票市场近期受损可能提高长久期国债的避险需求；权益平稳时较短久期可能减少利率风险。若国债收益与股市冲击关系不稳定，条件切换会付交易费而落后固定债券组合。

公式及必要控制：形成日T收盘取159919最近20日复利总收益；严格为负时，将Base当日总目标70%配十年债511260、30%配五年债511010，否则十年30%/五年70%。matched两债各50%固定；两角色各按全44列63日协方差不高于Base预测风险向下封顶。使用已见权益价格作状态，不当成未来国债收益。

历史原文应用：AER236-05按两债相对趋势选久期、AER240-03按两债逆方差分配，均是债自身价格/方差；本项用股票受损带来的跨资产保险需求决定久期，而不是改旧债趋势窗口。AER242-01黄金债跌条件失败不代表股损时国债期限的风险对冲无效。

可证伪与边界：若两债无法各自执行、条件状态只有极少独立事件，或三情景相对固定两债和Base的收益风险未稳定改善，当前股票冲击久期实现不支持晋级。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Eight actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
