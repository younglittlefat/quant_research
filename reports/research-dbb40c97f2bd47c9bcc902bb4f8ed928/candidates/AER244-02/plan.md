# 市场下跌日的消费医疗尾损预算：收益前冻结计划

AER243-05双行业自身全日半方差预算仅微胜固定各半且显著输Base；若只用沪深300下跌日估计消费与医疗各自损失负担，是否更贴近组合需要防护的共跌场景？

公式及必要控制：T收盘取最近63日十进制收益；候选只在159919日收益<0的子集（至少10日）计算159928与512170各自负收益平方均值，取倒数平方根归一化分配真实Base当日总目标；matched精确复用AER243-05 information在全部63日计算同式。两角色同44列风险封顶。子集不足10日时不假定零风险而停止源就绪。

历史原文应用：直接父AER243-05 information使用所有63日的两行业半方差，三情景相对固定各半+0.348/+0.274/+0.241pp但对真实Base明显不足；AER241-01六行业下行共损矩阵在T+2反转。这里改变风险测量所针对的经济状态，不改窗口、行业或只调阈值；父原公式在同源重放，旧账户作为历史判断不计本轮。

可证伪与边界：若市场下跌子样本不足、双行业无法实施、或条件尾损预算相对精确全日父与真实Base在净收益、风险、坏期和费用压力中未持续改善，则这个条件风险估计实现不支持晋级。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Eight actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
