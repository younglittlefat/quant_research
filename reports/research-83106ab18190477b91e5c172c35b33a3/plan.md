# AER234：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum CNY5 commission. All 44 return-library columns must be finite in the actual 63-session risk window, with eight selected source carriers and active Base instruments observed; otherwise Base fallback. Relative ETF prices are proxies, not observed capital flow, credit, opening depth or live fund NAV premium. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.

## 港股早期预警的黄金桥接

AER233-03港股先跌时减半沪深300，相对本地价格压力控制改善，但普通收益仍低于Base且现金机会成本未排除。若风险不是所有资产同步下跌，早期预警时把撤出的半仓置于黄金可能保存防御并减少纯现金拖累；黄金也可能在同一冲击中下跌。

T收盘以159920恒生ETF和159919沪深300ETF过去20日复利收益判断：港股<0且内地>=0时，候选原始权重159919=0.5、518880黄金=0.5，否则159919=1；必要直接父为AER233-03原规则同一预警下159919=0.5且余量现金，其他日159919=1。两者按真实Base当日总目标乘权重，并各自以完整44资产63日协方差仅向下封顶。黄金是可交易避险资产，不保证危机收益；信息T收盘后才用于T+1/T+2。

直接父AER233-03出现普通+2.004pp对本地风险控制但-1.722pp对Base，并有约64%全期现金。本项保持预警和沪深300权重不变，改动资金去向为黄金桥接，检验现金机会成本与黄金避险贡献；不是把原始400个状态日当成有效事件，也不扫减仓比例。黄金暴露、费用及风险封顶使纯信号因果仍有限。

## 成长风格相对趋势参与

AER233-01连续最小方差把成长持续纳入并三情景输固定红利，成长亏损抵消红利贡献。若成长只在自身上涨且超过红利时参与，或可保留成长强势段，同时避免低方差权重机械持有弱势成长；相对趋势可能反转或频繁换仓。

T收盘以159915创业板成长与510880红利过去63日复利收益判断：成长收益>0且>红利时各50%，否则100%红利。必要直接父为AER233-01连续两资产最小方差：成长份额clip((红利方差-协方差)/(成长方差+红利方差-2协方差),0.1,0.9)，分母近零为0.5。双方乘真实Base当日总目标，各自按44资产63日协方差向下封顶，无杠杆或事后风险配平。

直接父AER233-01的成长真实平均仓位10.152%，普通年化-3.329%，相对固定红利-3.953pp。风险协方差不能识别成长持续下行。本项改变决策驱动为相对正趋势的条件参与，同时保留红利防御锚，不靠邻近方差窗口或阈值优化；以精确直接父检验改进。

## 同指数ETF相对弱势风险信号

159919和510300都跟踪沪深300，同一标的的ETF收益短时分歧可能包含载体特有交易压力；若自身基金相对同指数基金落后，降低159919仓位可能回避暂时冲击。分歧也可能来自分红、跟踪误差和持有人结构，不能称实时折溢价或套利。

T收盘计算159919与510300各自过去20日公司行动处理后的小数收益复利。当159919累计收益低于510300时，候选次日原始159919半仓，否则全仓；必要去机制控制仅按159919自身20日累计收益<0时半仓，否则全仓。两者交易资产均仅159919，同Base当日总目标及44资产63日协方差向下封顶；510300只为同指数参照，不交易。

有界中心关键词same index ETF divergence未命中登记文档，不能证明全历史新颖。AER227-04是跨地域领先与资产选择，AER233-03是港股先跌的内地压力；本项是同指数两个交易载体间的相对价格弱势，比较对象为自身绝对走势，经济问题是载体特有压力是否有增量。

## 盘中振幅冲击的次日风控

当沪深300ETF日内最高与最低报价差突然扩张，收盘涨跌未必充分反映当日风险与次日执行不确定性；减半风险仓位可能减少左尾。盘中振幅只是ETF报价范围，不直接观测订单簿深度或资金流。

T收盘159919原始raw_high/raw_low-1超过此前20个交易日相同比率中位数的2倍，则候选次日原始159919半仓，否则全仓。必要控制以同日|raw_close/raw_pre_close-1|超过此前20日同指标中位数2倍时半仓，否则全仓；保持同载体、同半仓动作，隔离盘中振幅对收盘幅度的增量。两者同Base总目标及44资产63日协方差下封顶。原始同日高低价只在收盘后观察，不代表独立复权总收益。

中心关键词intraday range未命中登记文档，检索有界。AER233-05高开回落检验开盘与收盘方向的拒绝，本项只看盘中极值范围相对近期常态的扩张，可能在收盘近零时触发；驱动是报价波动冲击而非涨跌方向或相邻高开阈值。

## 券商相对银行弱势的宽基风险信号

券商业务更受资本市场交易和融资活跃度影响；若券商ETF相对银行ETF持续落后，可能提示宽基风险偏好收缩，提前降低沪深300暴露。银行和券商ETF价格只是行业股票价格代理，不直接观测银行信用、券商融资、资金流或监管行为。

T收盘计算512880券商与512800银行过去20日公司行动处理后复利收益。券商减银行差<-2个百分点时，候选次日原始159919半仓，否则全仓；必要去机制控制按159919自身20日收益<0半仓，否则全仓。信息ETF不交易，双方仅交易159919；同真实Base目标总仓及44资产63日协方差下封顶，阈值事前固定以避免把微小报价噪声当压力，不扫描。

AER227-03在银行/券商之间选持仓，回答金融内部资产选择；本项用行业相对弱势作为宽基风险预算预警，不买卖银行或券商。AER233-03跨地域预警是市场传染，本项是行业结构风险，仍需以价格控制检验增量；历史有界不能证明首次。
