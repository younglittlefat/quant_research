# 价格尚未跟随的金融ETF成交注意力：收益前冻结计划

AER242-03以券商相对银行ETF成交额加速偏配券商，普通/成本胜固定各半、T+2微负。若成交注意力对应尚未体现在券商相对价格中的需求，偏配应主要发生在券商近期价格仍落后银行时；若是卖盘或迟滞，反而会损失。

公式及必要控制：保持AER242-03的63日券商/银行成交额比率：最近20日均值比除以前43日均值比>1。候选只在该状态且券商20日总收益严格低于银行时券商配70%、银行30%，其余日券商30%、银行70%；matched直接复用旧information成交额加速即券商70%、否则30%。两者用Base当日总目标及全44列63日协方差向下封顶。

历史原文应用：AER242-03的ETF二级市场成交额并非券商收入。原信号只问相对成交注意力，本项另问注意力是否尚未计入相对价格，强直接父为旧information而非旧固定各半；价格条件可能变成无依据逆势买入，必须三情景核实。

可证伪与边界：若券商与银行未真实轮动，或在普通、20bps及T+2未持续胜直接父和真实Base，或费用与风险超过改善，此价量错位实现不能晋级。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Eight actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
