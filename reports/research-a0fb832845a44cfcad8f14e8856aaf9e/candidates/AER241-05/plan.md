# 用固定黄金替换部分十年债核心：收益前冻结计划

AER240-01只把非债风险袖的30%条件叠加黄金，保留长债核心，真实Base三情景仍强于候选。若长债自身是通胀冲击时的脆弱点，固定把其原目标30%替为黄金，可能在不动其他Base资产的情况下分散久期风险；债券收益损失、黄金波动与佣金也可能更大。

公式及必要控制：每个形成日保留实际Base除511260外的全部目标；候选将原511260目标乘0.7，另把原债目标的0.3加至518880；matched为完整实际Base目标。两角色以完整44列63日协方差对Base预测方差只向下封顶。黄金是固定债核替代，不依赖股金协方差状态，不声称直接观测通胀预期。

历史原文应用：AER240-01黄金来源取非债风险袖，黄金新买11次、正持有50日，相对Base三情景-0.410/-0.397/-0.338pp；AER240-03两债逆方差分仓又三情景输Base。本项替换的是债券风险来源而非风险袖或五年债久期，属于灵活结构变体；AER240-01历史账户作为已曝光强参照逐情景说明，资产/现金不同限制因果。

可证伪与边界：若518880或511260在原生账未实际持有，或相对Base和已曝光AER240-01三情景净收益/风险无持续支持，特别是十年债机会成本超过黄金贡献，则该固定替代不支持晋级。

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Eleven actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.
