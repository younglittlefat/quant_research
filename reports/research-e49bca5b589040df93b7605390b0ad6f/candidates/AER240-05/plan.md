# 长债核心外固定内地与恒生区域分散：收益前冻结计划

历史港股时点规则在已曝光窗口多次输固定内地宽基，但这不能排除不择时的区域共持可能降低单一市场冲击。保留Base长债核心后，把其余风险袖固定70%沪深300、30%恒生ETF，检验区域分散的长期组合价值；汇率、市场联动和100份整手成本仍可能使组合变差。

公式及必要控制：每个形成日保留实际Base的511260目标；Base其余目标总和的70%分至159919、30%分至159920，完整44列63日协方差仅向下封顶。必要matched同一长债核心和风险袖但100%投159919并封顶，真实Base另列；无价格择时或状态阈值。

历史原文应用：AER238-05在港股上涨/内地下跌双向背离时全额切港股，只有11目标与11有效事件且三情景输固定沪深300；AER227-04领先切换及AER233-03传染预警也未认证。本项不重新包装背离信号，而明确检验固定区域共持与保留长债核心的结构配置，归灵活变体，不把旧输赢推断为此配置的先验收益。

可证伪与边界：若恒生ETF未在三情景实际持有，或固定区域配置相对同核心固定宽基和真实Base没有持续净收益风险优势，尤其币值、回撤或成本恶化，则本固定区域配比不支持。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Twelve actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
