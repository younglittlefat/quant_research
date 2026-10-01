# 保留长债核心的六行业最小方差分散配置：收益前冻结计划

单一行业价格共振可能令行业篮子承受不必要的协方差风险。保留Base十年债目标，把其余风险袖投入六行业，按当时63日协方差求有界长仓最小方差权重，可能比同袖等权更稳；优化噪声、行业重叠和费用也可能抵消分散。

公式及必要控制：T收盘取六行业63日总收益样本协方差，SLSQP求min w'Σw，六只各5%至35%、权重和1，固定起点各1/6；将Base除511260外目标总和按解分至六行业，原511260目标保留，再以完整44列协方差对Base原预测方差只向下封顶。matched同样保留Base十年债核心、将风险袖六行业各1/6并封顶；实际Base单列。

历史原文应用：AER236-03用行业横截面离散度决定是否进入等权行业篮子，负结论限制那个二态信号；AER235-04用六行业共同相关性在红利和宽基间切换且成本压力反转。这里不选择行业进入日或改相邻阈值，只检验同一六行业风险袖的协方差配置相对等权的组合价值；旧行业源并非六份独立消息，优化权重和实际现金会混杂归因。

可证伪与边界：若优化权重与等权目标无实差或六行业不实际持有，或三情景净收益风险相对同袖等权和真实Base不支持，尤其费用/集中度变坏，则本有界最小方差配置不支持。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Twelve actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
