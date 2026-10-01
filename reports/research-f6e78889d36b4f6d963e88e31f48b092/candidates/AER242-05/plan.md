# 消费与医疗ETF收盘位置相对需求分配：收益前冻结计划

主要消费与医疗行业的价格需求来源不同；若连续收于日内区间较高位置的一方反映更持续的当日买盘，适度偏配可能优于静态行业分散。日内收盘位置仅是已观察价格形态，不是实际买卖价差或开盘深度，且可能在反转时追涨亏损。

公式及必要控制：形成日T收盘对159928主要消费与512170医疗各取最近20个交易日的(close-low)/(high-low)平均，零价差分母防零1e-8；消费均值严格较高时其原始目标为Base总目标70%、医疗30%，否则消费30%、医疗70%。matched固定消费/医疗各半。双方均按完整44列最近63日协方差对Base预测方差只向下封顶，两个载体各需真实新买及正持有。

历史原文应用：AER228-05以消费/医疗静态各半检验行业需求分担；AER241-01六行业下行共损矩阵相对全协方差父仅两情景微胜而T+2反转。这里问两类需求行业的已观察收盘位置能否改善同篮子固定分散，既不以日内振幅充当执行价差，也不只换静态持有载体；历史仅为有界检索，固定各半是必要控制。

可证伪与边界：若真实目标与各半控制无差、两个行业没有整手买入及正持有，或三情景收益风险对各半控制与Base未持续支持、费用或现金变化占主导，则收盘需求代理失败。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Nine actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
