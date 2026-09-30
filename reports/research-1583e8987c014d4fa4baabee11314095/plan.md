# AER235：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and 3bps commission minimum CNY5 plus 2/17bps adverse slippage. All 44 return-library columns must be finite in the actual 63-session risk window, with eleven selected source carriers and active Base instruments observed; otherwise Base fallback. ETF prices, raw high/low range and sector correlation are observable proxies, not live spread, order-book depth, independent sector cash flows, or first-publication PIT. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. Five different full comparisons with every backtested attempt economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.

## 盘中振幅冲击时以红利替代闲置现金

AER234-04盘中振幅减半沪深300在普通和高成本情景胜收盘幅度控制，却在T+2反转且长期现金超过60%。若冲击主要损害高贝塔宽基而非所有股票现金流，把撤出部分换成红利ETF可能降低闲置资本机会成本；红利也可能同步下跌。

T收盘对159919沪深300ETF计算当日原始raw_high/raw_low-1；严格高于此前20日同指标中位数2倍时，候选原始配置159919=0.5、510880红利=0.5，否则159919=1。必要直接父精确AER234-04原振幅信号：冲击时159919=0.5、余额现金，否则159919=1。两者以真实Base同日目标总仓放大，并各自受完整44资产近63日协方差风险上限仅向下缩放。收盘后才观测信号，执行T+1/T+2开盘。

AER234-04原生普通/高成本/T+2年化-2.049/-4.536/-3.575%，相对收盘幅度控制+1.635/+2.141/-0.504pp；普通现金61.898%，费用1066.32元。此次不重选振幅阈值，而改变被撤出宽基仓位的经济去向，与精确旧信号现金父比，另用已曝光固定红利历史强参照判断红利本身的机会成本。风险封顶、仓位和费用混淆必须通过原账披露。

## 国债久期切换须跨过双边交易摩擦

AER232-02按五年与十年债相对水下损失每日切换，87次主导切换令20bps年化大幅落后静态债券。若只有足以补偿双边交易摩擦的回撤差才换久期，可以保留资本保护意图而减少噪声交易；过高迟滞也可能错过真正利率转折。

从近63个T收盘已知总收益以窗口起点1累乘，计算511010五年和511260十年国债ETF当前回撤。必要直接父精确AER232-02：十年回撤严格比五年深时全五年，否则全十年。候选在新规则开始持十年并记住上次选择；仅当另一债券当前回撤比所持债券浅超过h=2×[0.0017+max(0.0003,5/(50000×当日Base目标总仓))]时切换，否则继续持有原债。17bps为20bps压力情景每笔不利滑点，3bps比例佣金与每笔最低5元取较高者；当前Base总仓为1，故按5万元名义额的事前门槛为双边40bps。实际风险封顶、成交名义额和整手费用仍以原生账为准，门槛只作事前近似。两角色按真实Base当日总目标和44资产近63日协方差分别只向下封顶，原生账户仍精算全部整手、佣金、费用。

AER232-02相对静态五/十年各半三情景年化-3.262/-11.884/-3.426pp，191笔普通成交、3874.77元费用，20bps费用13917.91元；长债机会成本也不能被费用单独解释。此次不改63日损失观察或债券池，而在决策层加入事前可解释的双边摩擦迟滞，与原频繁切换父及真实Base比较，补看固定十年债强参照。

## 同指数ETF按近期报价振幅选择交易载体

两只沪深300ETF跟踪同类指数，但二级市场交易过程可不同；较窄的近期原始日内报价范围可能对应较少执行不确定性。频繁换载体的费用或跟踪差可能超过这种潜在好处；高低价范围不是买卖价差或开盘深度。

T收盘分别计算159919及510300过去20个交易日原始raw_high/raw_low-1的中位数；候选原始全持较小者，平局持159919。必要去机制控制始终原始全持159919并按holding声明。双方使用真实Base同日目标总仓及完整44资产近63日协方差只向下封顶。指标在T收盘已知，仅T+1/T+2原始开盘执行，原生费用模型不会随报价振幅自动改变。

AER234-03研究同指数20日相对收益弱势时削减159919仓位，三情景对自身价格控制为负；这不回答在保持沪深300方向敞口时选择哪只ETF。AER231-04比较不同指数ETF成交额与价格趋势，不是同指数报价范围路线。本项检验载体执行选择的组合价值，不能由价格代理声称真实价差改善；有界中央检索未证明全历史首次。

## 行业ETF共振上升时改持红利风格

六个行业ETF的短期共同波动若高于较长背景，股票内部风险可能集中，宽基分散效果降低；用红利风格承接权益风险或减少回撤。行业ETF成分会重叠，相关性不是六份独立经济消息；红利可能同样受冲击。

对512480半导体、512880券商、512800银行、512660军工、159928消费、512170医疗的T收盘总收益，分别计算近20日及近63日六乘六相关矩阵的15个非对角独特相关系数均值。20日均值严格高于63日均值时，候选原始全持510880红利，否则全持159919沪深300。必要强控制原始固定全持510880红利并按holding声明。双方按真实Base同日目标总仓、完整44资产近63日协方差分别只向下封顶。

AER231-05按七只重叠ETF价格同时上涨数选择宽基或债券，普通/高成本局部正差但T+2反转；它观测价格方向扩散。本项用行业日收益的共同波动变化度量分散损失，选择宽基或红利而非债券，必要固定红利强控制用于检验状态选择是否超过已知防御风格。不能把相关性解释为产业传导或资金流；有界检索未证明首次。

## 低开日内收复后的宽基参与

沪深300ETF低开后收盘高于当日开盘，可能表示卖压被日内需求吸收；相比只看收盘是否高于昨收，这种路径或可更早辨识权益参与。原始报价可受除息和微结构影响，日内反弹也可能是假突破。

T收盘若159919原始raw_open/raw_pre_close<1且raw_close/raw_open>1，则候选原始全持159919，否则全持510880红利。必要价格控制若同日raw_close/raw_pre_close>1则原始全持159919，否则全持510880。双方按真实Base同日总目标及完整44资产近63日协方差分别仅向下封顶，在T+1/T+2原始开盘执行；不把raw价格形态冒充复权总收益或独立新闻。

AER233-05高开回落时减半宽基现金，三情景胜收盘上涨减半控制但仍弱于Base；本项检验相反的低开吸收路径，并以红利承接非参与期而非半仓现金。它不是AER233-05阈值微调或旧结果重开，权益参与、作用方向和必要对照都改变；AER232-04说明红利配置本身可能强，故必须解释静态红利机会成本。作为灵活变体，不主张全历史新颖。
