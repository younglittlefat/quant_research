# AER240：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. Actual deployed daily 44-carrier Base is independently replayed in each normal/cost/delay scenario. All target rules see only retained formation T-close prefix and a trailing 63-session 44-column risk window; candidate and necessary control independently obey a down-only actual-Base covariance ceiling, no ex-post matching of cash or realised risk. Native execution is T+1 raw open normal 5bps, T+1 raw open 20bps pressure, and T+2 raw open delay 5bps, 100-share lots, 3bps proportional commission with CNY5 minimum, and 2/17bps adverse slippage. 20bps is the quoted proportional commission-plus-slippage rate; minimum commission can raise actual costs. Twelve actually used mechanism carriers are source checked for all609 dates; 44 return columns include 36 quoted carriers, fourteen were prechecked, and full44 covariance columns remain required. Retained current-vintage source is not first-publication PIT certification or exact opening depth. Original12 target and effective filled interventions,42 active returns days,1pp/80% planning power, net return, risk, stress, PIT, capacity and future-confirmation gates are unchanged. Target states, event_blocks_v2 events, filled trades, active returns days and power have separate units. Descriptive full nine-account comparison continues after scientific-gate failure when legal and implementable. Five different complete candidates and economic review of every backtested attempt are the minimum delivery. The 609 days are fully exposed development evidence, never independent OOS.

## 保留实际长债核心的股金负协方差黄金叠加

AER239-04仅在股金历史协方差为负时持黄金，普通相对固定70/30仅+0.092个百分点且新规则段现金逾64%。它把实际Base以长债为主的核心全部改为宽基/黄金，资金闲置与保护收益混杂。保留Base十年债目标，只从其余风险袖抽出30%叠加黄金，可能维持久期收益并使负协方差对风险袖真正发挥分散；也可能保留过多债券，黄金机会成本仍高。

T收盘取已观察63日159919与518880总收益样本协方差。严格负时保留Base的511260原目标，对所有其他Base目标乘0.7，并将原其他目标总和的0.3加到518880；非负时原Base目标不变。整笔向量再以完整44列同63日协方差对原Base预测方差只向下封顶。必要matched精确重放AER239-04收益前最终provider：负协方差时总目标70%宽基/30%黄金，否则总目标全宽基，并各自封顶。

历史应用：AER239-04黄金腿真实新买20次/持有342日，但新规则段候选/固定70/30现金64.422%/63.192%、三情景仅普通微胜；其检验的是全组合改成宽基与黄金。AER236-02半仓黄金胜红利父却输固定黄金。此处保留部署Base的长债核心，只改变剩余风险袖，新增问题是核心机会成本与分散叠加是否比直接父有净价值；同时改变实际仓位和现金，不能把差额单独归因黄金信号。

## 按自身成交活跃扩张分散同指数双载体

AER239-02按两ETF各自成交额扩张率二选一，相对振幅父三情景改善但27次主导切换，仍三情景输固定159919。若两个同指数载体按各自扩张率分仓，可保留二级活跃度信息而减少赢家通吃的跟踪与切换损失；连续配权也可能产生更多整手微调费。成交额不是真实价差、净流入或开盘深度。

T收盘分别算159919与510300过去20个报价日raw_amount均值除以前43日均值，正比归一为两只ETF权重，乘当日Base总目标；44列63日协方差下仅向下封顶。matched精确重放AER239-02收益前更正后的各自成交额扩张率二选一规则，同值选159919，风险封顶相同。raw_amount单位千元人民币，执行费率不因历史活跃度改变。

历史应用：AER239-02早期绝对成交额方案收益前被源规模支配拒绝、零账户；有效更正版的双载体买入分别32/19次，普通相对AER238-04+0.631pp而相对历史固定宽基-0.748pp。此次改变的是二选一的仓位结构而非邻近阈值，直接父必须用AER239-02最终provider重放；固定宽基已曝光强参照另列，不能重写父胜振幅但输固定宽基的事实。

## 实际长债核心的五年与十年债逆方差风险预算

实际Base长期重仓十年债，单一久期的价格波动可能使回撤集中。用两债各自已观察的63日日收益方差逆比拆分Base十年债目标，可在不择涨跌方向下分散久期风险；较短久期也可能丧失十年债收益且增加最低佣金。

T收盘算511010与511260过去63日总收益样本方差v5、v10；将实际Base的511260目标按五年占比v10/(v5+v10)、十年占比v5/(v5+v10)分配，Base其余非两债列原目标保持，原有五年债目标若存在则叠加；完整44列同63日协方差只向下封顶。matched为同源同日完整实际Base目标，体现不改债核的最简单必要控制；旧固定全十年债只是已曝光强参照，资金与其他资产暴露不同。

历史应用：AER236-05的两债63日相对总收益择久期发生58次切换，却三情景输固定十年债；AER237-05的十年债双负缩久期只5个目标事件并输固定十年债。它们问趋势/负收益是否择时，本项不用收益方向，而问在部署Base其他资产不变时，按风险预算分散久期是否值回费用与十年债机会成本。不能称ETF价格直接观测可得国债收益率。

## 保留长债核心的六行业最小方差分散配置

单一行业价格共振可能令行业篮子承受不必要的协方差风险。保留Base十年债目标，把其余风险袖投入六行业，按当时63日协方差求有界长仓最小方差权重，可能比同袖等权更稳；优化噪声、行业重叠和费用也可能抵消分散。

T收盘取六行业63日总收益样本协方差，SLSQP求min w'Σw，六只各5%至35%、权重和1，固定起点各1/6；将Base除511260外目标总和按解分至六行业，原511260目标保留，再以完整44列协方差对Base原预测方差只向下封顶。matched同样保留Base十年债核心、将风险袖六行业各1/6并封顶；实际Base单列。

历史应用：AER236-03用行业横截面离散度决定是否进入等权行业篮子，负结论限制那个二态信号；AER235-04用六行业共同相关性在红利和宽基间切换且成本压力反转。这里不选择行业进入日或改相邻阈值，只检验同一六行业风险袖的协方差配置相对等权的组合价值；旧行业源并非六份独立消息，优化权重和实际现金会混杂归因。

## 长债核心外固定内地与恒生区域分散

历史港股时点规则在已曝光窗口多次输固定内地宽基，但这不能排除不择时的区域共持可能降低单一市场冲击。保留Base长债核心后，把其余风险袖固定70%沪深300、30%恒生ETF，检验区域分散的长期组合价值；汇率、市场联动和100份整手成本仍可能使组合变差。

每个形成日保留实际Base的511260目标；Base其余目标总和的70%分至159919、30%分至159920，完整44列63日协方差仅向下封顶。必要matched同一长债核心和风险袖但100%投159919并封顶，真实Base另列；无价格择时或状态阈值。

历史应用：AER238-05在港股上涨/内地下跌双向背离时全额切港股，只有11目标与11有效事件且三情景输固定沪深300；AER227-04领先切换及AER233-03传染预警也未认证。本项不重新包装背离信号，而明确检验固定区域共持与保留长债核心的结构配置，归灵活变体，不把旧输赢推断为此配置的先验收益。
