# AER241：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Eleven actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.

## 六行业下行共损风险配权

AER240-04在同一六行业风险袖上用对称协方差优化，三情景胜等权却均输真实Base。对称波动将上涨与下跌同权，可能削弱危机共损识别。保留其同一资产、债券核心和5%至35%边界，改最小化已观察下行收益的共同平方损失，检验下行共损信息能否改善净值和回撤；尾部样本噪声也可能造成追涨或额外交易。

T收盘取六行业各自最近63日十进制总收益，对每个收益取min(r,0)，构造半二阶矩M=R负转置乘R负/63。按AER240-04相同初始各1/6、每只5%至35%、和1的SLSQP求min w'Mw，将实际Base十年债目标保留，其余风险袖按w投六行业。matched按AER240-04冻结的普通全协方差最小方差公式在同一保留来源重放目标，两角色均按完整44列预测方差只向下封顶；真实Base另列。

历史应用：精确AER240-04相对同核心六行业等权三情景净年化+2.109/+1.927/+1.381pp，却相对真实Base均负且目标仅10事件。AER236-03的行业离散度二态择入与本项始终分配不同。本次改变风险函数的经济含义，不改窗口或边界；下行共同损失与无成本分散利益、现金/最低佣金必须分开解释。

## 成交扩张经日内振幅惩罚的同指数双载体配置

AER240-02以自身成交额扩张比连续分仓同指数ETF，三情景胜其二选一父但仅成本情景胜Base，普通与成本仍落后固定159919，T+2略高。若扩张伴随较窄已观察日内价格区间代表较稳定的二级市场参与，按扩张率除以平均日内振幅配置可能减少噪声暴露；振幅既非买卖价差也非开盘容量，错误代理会恶化收益。

T收盘每只159919/510300取最近20日报价成交额均值与此前43日之比E；取最近20日(high-low)/close均值V，防零底线1e-6；候选按E/V相对和配两只，matched按精确AER240-02冻结E相对和配两只。均乘实际Base总目标并以完整44列63日协方差对Base预测方差只向下封顶。成交额单位千元人民币，振幅无量纲；账上费用保持原固定bps，不把代理当真实价差或深度。

历史应用：精确AER240-02相比AER239-02二选一父三情景+0.379/+0.979/+0.298pp，但相对旧固定159919为-0.369/-0.410/+0.124pp。AER238-04用日振幅二选一并输固定宽基；这里检验振幅作为成交活跃质量的连续惩罚，不复用其赢家通吃或把低振幅解释为执行价差。固定159919已曝光强参照逐情景复核。

## 保留十年债核心的股金下行风险平价

实际Base十年债核心外的风险袖可同时承受股票与黄金各自下跌。用两者最近63日负收益平方均值开根号的倒数配宽基和黄金，可能降低风险袖的共同左尾损失；黄金与股市时变联动、低本金整手及额外最低佣金可能吞噬保护。这个规则不以股金协方差正负做进退时点。

T收盘保留实际Base的511260目标。余下Base目标总和作为风险袖，候选对159919/518880按各自63日负收益RMS倒数分配，匹配控制为同债核心、同袖两资产固定各半；完整44列协方差只向下封顶。两只风险资产和债券均须在真实账存在，63日来源日数不是目标或有效交易事件。

历史应用：AER240-01股金负协方差条件黄金叠加只在黄金负协方差形成状态注入风险袖30%，相对精确父普通/延迟为正而成本转负，三情景仍输Base；AER236-04对宽基/红利按下行RMS配权三情景均输固定各半。本项问不同经济资产与保留债核下的持续下行风险预算，不沿用旧门槛或状态。两旧负结论分别限定其冻结载体和配置。

## 沪深300与中证500相对涨跌的短期逆向配置

同宽基与中盘ETF在短期表现背离后可能有风格均值回归；此前20日跑输的一侧下一持有期或获得补涨。AER239-05以领先者顺势持中盘三情景输固定宽基，本项事前检验相反的逆向风险来源；下跌可能是持续基本面恶化，逆向会持续亏损。

T收盘从最近20日十进制总收益连乘计算159919与510500相对回报；若沪深300严格领先则全Base当日总目标投中证500，否则全投沪深300；同值投沪深300。matched同日同总目标固定沪深300，并分别按44列63日协方差对真实Base预测方差只向下封顶。普通、高成本及延迟原生执行不变，旧AER239-05领先择中盘账作为独立强参照而非新增候选。

历史应用：AER239-05以中盘相对宽基20日正向领先择中盘，三情景相对固定宽基-2.146/-3.881/-1.928pp；AER238-03中盘承压时全退债亦未持续胜固定宽基。此处没有换相邻窗口或门槛，而反向检验风格回归与顺势的经济方向。旧赢家的失败不自动证明输家有效。

## 用固定黄金替换部分十年债核心

AER240-01只把非债风险袖的30%条件叠加黄金，保留长债核心，真实Base三情景仍强于候选。若长债自身是通胀冲击时的脆弱点，固定把其原目标30%替为黄金，可能在不动其他Base资产的情况下分散久期风险；债券收益损失、黄金波动与佣金也可能更大。

每个形成日保留实际Base除511260外的全部目标；候选将原511260目标乘0.7，另把原债目标的0.3加至518880；matched为完整实际Base目标。两角色以完整44列63日协方差对Base预测方差只向下封顶。黄金是固定债核替代，不依赖股金协方差状态，不声称直接观测通胀预期。

历史应用：AER240-01黄金来源取非债风险袖，黄金新买11次、正持有50日，相对Base三情景-0.410/-0.397/-0.338pp；AER240-03两债逆方差分仓又三情景输Base。本项替换的是债券风险来源而非风险袖或五年债久期，属于灵活结构变体；AER240-01历史账户作为已曝光强参照逐情景说明，资产/现金不同限制因果。
