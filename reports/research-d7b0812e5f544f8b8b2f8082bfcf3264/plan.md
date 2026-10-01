# AER239：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and 3bps commission minimum CNY5 plus 2/17bps adverse slippage. 20bps total comprises proportional 3bps commission or CNY5 minimum, plus 17bps adverse slippage; actual account fees respect order notional and lots. All 44 return-library columns must be finite in the actual 63-session risk window, with eleven actually used mechanism source carriers and active Base instruments observed; otherwise Base fallback. Retained current-vintage daily ETF returns/quotes are available at T close, but first-publication PIT and exact opening order-book depth remain uncertified. ETF turnover breadth, return rank and covariance are observed proxies rather than independent sector cash flows, executable spreads or macro yields. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts differ from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. Five different full comparisons with every backtested attempt economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.

## 行业广度不足时按黄金与长债相对趋势选择防御腿

AER238-01的广度退出改善了集中行业父，但普通仍输真实Base且防御腿单用长债。行业离散、上涨面不足时，黄金若自身上涨且强于长债，可能承接与久期不同的风险；否则继续长债。黄金机会成本、趋势滞后和额外切换也可能抵消保护。

沿用AER238-01完整六行业离散与20日上涨数：近20日横截面总体标准差均值高于此前43日为分化；分化且六行业至少四只20日正收益时六行业等权。分化而不足四只时，518880黄金近20日累计总收益严格为正且严格高于511260十年债同期收益，持黄金；否则持十年债。未分化持159919。matched精确重放冻结AER238-01；两角色乘真实Base总目标并在44列63日协方差约束下独立仅向下封顶。

历史应用：AER238-01相对AER237-01集中父三情景有所改善，但仍普通输Base；其保护支路与行业暴露同时变化，不能归因为债券。AER233-02左尾黄金也未胜无条件黄金父。本次只改变AER238-01广度不足时防御腿，用精确父为必要控制，额外黄金条件检验有色金属/股债分散之外的避险代理，旧负结果只约束旧规则。

## 同指数ETF按历史二级成交额选择载体

AER238-04用历史日内振幅选沪深300载体，未胜固定宽基；振幅不等于真实价差。两只同指数ETF过去成交额较高的一只可能有更活跃的二级市场，但固定bps账户不直接模拟价差改善，基金跟踪、换仓与现金会影响净值。

T收盘观察159919与510300过去20个实际报价日raw_amount均值，单位千元人民币；选择严格较高者，同值选159919。matched精确重放AER238-04的20日(raw_high-raw_low)/raw_pre_close均值较窄者；两角色乘Base总目标，经44资产63日协方差各自仅向下封顶。raw_amount仅作历史二级成交活跃度代理，不称资金净流入、价差或未来开盘容量。

历史应用：AER238-04历史振幅载体选择三情景均输固定159919；AER234-03同指数相对弱价改变整体风险仓位，亦未支持。此次在相同指数载体选择上将价格振幅条件替换为二级交易活跃度，必要控制精确旧振幅定义；保留固定159919旧强参照和真实Base。不能从成交额自动推断滑点变小。

## 行业ETF成交活跃度广泛收缩时退出宽基

六个行业ETF的二级成交活跃度若同时收缩，可能反映风险偏好广泛减弱，从而使下一期宽基更易承压；成交额同时受价格影响，且不能视为净资金流或真实融资状态。长债退出可能减少权益风险，也可能承担久期机会成本。

T收盘对六个已核行业ETF各计算近20日raw_amount日均与此前43日日均；至少四只严格下降时全持511260十年债，否则持159919沪深300。matched固定159919。各自乘Base总目标后用完整44列63日协方差仅向下封顶，仍按原生100股整手/最低佣金执行。

历史应用：AER233-04单只宽基ETF成交额收缩未持续胜价格波动控制；AER238-01观测六行业价格离散与上涨数。本项只用六只ETF自身成交额变化的跨行业广度，不把旧单只成交收缩或价格上涨数改名复算；固定宽基作为去信号控制。现有中央词法检索有界，不能证明全历史首创。

## 黄金与宽基负相关时才持固定防御配比

黄金与宽基历史日收益协方差为负时，持有少量黄金可能提供分散；协方差转正时继续固定配比可能增加同向风险。固定对照可检验条件切换是否优于单纯持有黄金，但样本估计噪声和频繁换手可能压倒分散价值。

T收盘用已观察63日159919与518880日总收益的样本协方差；严格负时159919/518880目标70/30，否则全持159919。matched始终70/30；两角色乘当日Base总目标，并在完整44列63日协方差下分别仅向下封顶。负相关是价格统计代理，不是独立收益预测。

历史应用：AER233-02左尾条件黄金未胜无条件黄金，AER236-02振幅冲击后半仓黄金胜红利父但输固定黄金；它们问条件压力后的避险收益。本项问历史跨资产协方差的条件分散增量，简单固定70/30为必要控制，旧结果只限制已试定义。

## 中盘正向领先时直接承担中盘风格风险

AER238-03把中盘跌且弱于沪深300当整体权益压力并退债，未取得改善。相反，中盘已上涨且相对宽基领先时直接持中盘可能捕捉风格扩散，但小盘风格波动和切换费可能更高。

T收盘计算510500中证500与159919沪深300近20日累计总收益；中证500严格为正且严格高于宽基时全持510500，否则全持159919。matched固定159919，两个角色乘真实Base总目标并受完整44列63日协方差各自仅向下封顶。

历史应用：AER238-03只把510500相对弱价当观测信号、没有买入中盘；AER231-04买中盘基于其成交额扩张且普通年化-4.501%。本项把价格风格领导直接转成实际中盘持仓，属于灵活变体而非新家族，不重判旧成交额逻辑。
