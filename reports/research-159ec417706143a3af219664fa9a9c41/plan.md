# AER233：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use the same Base gross target each formation and independently apply the down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 native raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and minimum 5 CNY commission. All 44 return-library columns must be finite in the actual 63-session risk window, with all five selected source carriers and active Base instruments observed; otherwise Base fallback. For item04, retained raw_amount is ETF secondary-market trading value (thousand CNY), not constituent volume, fund inflow or size-segment capital transfer; available at T close. Item05 raw open/pre-close and close/open are original quote-shape proxies, not independently adjusted overnight total returns; corporate-action adjustment, news and flow are not inferred. Original 12 substantive target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. No outcome-driven parameter or carrier scan; five different full comparisons with all backtested attempts economically reviewed are the minimum stop. The 609-day historical window was previously exposed and is development, not independent OOS.

## 成长红利连续最小方差风险预算

AER232-04低波二选一胜各半与Base，但新规则481日主导红利、64日主导成长，不能排除固定全红利。若两风格的协方差提供分散而非只押较低单体波动，连续风险预算可保留成长反弹并控制整体方差；股风格相关性失稳或成长拖累会反证。

T收盘用159915成长及510880红利过去63个小数日收益估二元协方差。成长原始份额clip((var(红利)-cov)/(var(成长)+var(红利)-2cov),0.1,0.9)，分母近零则0.5，余量红利。必要控制固定全红利而非旧各半，直接排除上一轮最明显的机会成本混淆；另以AER232-04原文作历史父参照。双方以当日真实Base总目标乘原始份额，完整44资产同63日协方差分别向下封顶，逐日目标和原生整手核实。

AER232-04的优势主要来自多红利少成长，而最低波二选一并未证明比固定红利好。本项把赢家独占改成组合协方差下的连续风格风险分摊，风险与收益驱动是两腿共同方差，不是旧20日波动阈值邻值。若只复制固定红利配置，不应把结果归因于动态权重。

## 股票左尾条件黄金储备

AER231-01无条件黄金替代现金有组合改善，AER232-01总体负协方差门没有改善普通及延迟。平均协方差与股票受损日保护不同；若黄金只在近期股票最差日仍上涨，回撤储备才可能是保险。黄金尾部关系可能不稳定，留现金也有机会成本。

沿AER231-01用159919近63日回撤算权益原始份额clip(1+dd/0.15,0,1)。在同63日股票收益最差13天中，518880黄金收益算术均值>0才把余量投黄金，否则留现金。必要控制精确无条件黄金父：同股票份额且余量始终黄金。双方同真实Base当日目标总仓及完整44资产协方差下封顶；只观测T收盘已知收益，不称未来保险。

AER232-01用全样本线性协方差过滤失败，且AER231-01正金贡献不证明尾险。本项明确换成股票左尾共同收益的条件风险保险，针对前驱未检验的亏损日保护而非相邻协方差阈值；同权益预算和精确父隔离储备角色。

## 港股先跌的内地权益传染预警

港股ETF与内地沪深300虽同属权益，但市场制度及投资者群不同；港股先跌而内地尚未跌可能预示后续传染，减半内地权益可保资本。也可能只是区域特有冲击或错失内地上涨。

T收盘159920港股近20日复利收益<0且159919沪深300同期收益>=0时，候选仅持原始半仓159919，其他状态全仓。必要控制按159919自身近20日收益<0减半，否则全仓，保持同一交易ETF和半仓风险动作，比较外部领先预警与本地价格防御。159920只为信息源不交易。两角色同Base目标总仓及44资产63日协方差向下封顶。

AER227-04按港股相对上涨选择交易港股，问题是地域价格领导的收益；本项从港股下跌读取潜在内地尾部传染，只交易159919并调节总风险。AER225-03的双权益共同冲击不同于港股先跌而内地仍正的时间错位。历史有界检索不能证明全家族未研究。

## 沪深300ETF二级成交额收缩的风险仓位

ETF二级成交额收缩可能意味着交易参与变薄、开盘执行风险或后续价格冲击，提高现金可能保护权益资本；成交额只是日内成交价值，不是净流出或精确开盘容量。价格波动自身也可能解释风险。

T收盘159919原始二级成交额最近20日均值/此前20日均值<1时次日原始沪深300权益半仓，否则全仓。必要控制仅用同ETF已知价格波动：近20日样本波动>近63日样本波动时半仓，否则全仓。两角色同一交易资产、同一半仓动作、真实Base目标总仓及44资产63日协方差下封顶；金额单位千元，比例无单位，非成交净申购。

AER231-04用中证500相对沪深300成交额扩张追参与，AER232-05在宽基跌时扩张成交额保留权益，均未证实信息增量。本项检验相反的流动性枯竭对权益仓位及现金缓冲的作用，并以价格波动压力为对照；不是给旧价格门换相邻阈值或声称成交额就是开盘深度。

## 宽基ETF高开回落的日内价格拒绝

日内高开后收盘低于开盘可能代表开盘乐观需求未持续，次日减半沪深300权益或避开短期回吐；也可能只是噪声，频繁减仓错失正收益。原始开收盘价格是在T收盘后才用于T+1/T+2决策。

T收盘159919原始open/raw_pre_close-1>0.5%且raw_close/raw_open-1<0时，次日原始权益半仓，否则全仓。必要控制同ETF当日raw_close/raw_pre_close-1>0.5%则减半，否则全仓，隔离高开失败形态相对普通上涨反转规则的增量。双方同Base目标总仓及44资产63日协方差下封顶；不用T开盘下单或未来价。原始开盘/前收与收盘/开盘只作报价形态代理；未独立排除除权分红及复权口径，不能解释为纯隔夜总收益、新闻冲击或资金流。

AER227-04检验20日跨地域价格领导，AER232-05检验20日价格加成交额状态；本项从同日高开与收盘反转识别未持续的短时需求，与慢速相对动量和成交参与问题不同。有界关键词未命中不证明全历史首创；原始日价不能证明首发PIT。
