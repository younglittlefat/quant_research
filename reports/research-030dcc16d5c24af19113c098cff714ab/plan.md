# AER238：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and 3bps commission minimum CNY5 plus 2/17bps adverse slippage. 20bps total comprises proportional 3bps commission or CNY5 minimum, plus 17bps adverse slippage; actual account fees respect order notional and lots. All 44 return-library columns must be finite in the actual 63-session risk window, with twelve actually used mechanism source carriers and active Base instruments observed; otherwise Base fallback. Retained current-vintage daily ETF returns/quotes are available at T close, but first-publication PIT and exact opening order-book depth remain uncertified. ETF dispersion, return rank and volatility are observed proxies rather than independent sector cash flows, executable spreads or macro yields. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts differ from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. Five different full comparisons with every backtested attempt economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.

## 行业分化中上涨广度不足时退出行业风险

AER237-01只买六行业中20日涨幅前二，三情景均输同状态六行业父策略；217个分化日可能仍有少数赢家但行业整体宽度不足。若分化伴随至少四行业20日上涨，等权行业参与；否则以十年债保留资本，可能避免少数赢家的集中回撤。债券机会成本和频繁切换也可能抵消保护。

T收盘计算六行业日收益横截面总体标准差；最近20日均值严格高于此前43日为分化。分化且六行业中至少四只过去20日累计总收益严格为正，则六行业各1/6；分化而不足四只时全持511260；不分化时全持159919。matched精确直接父为AER237-01：相同分化状态时仅持20日收益前二行业各半，否则全持159919。两角色乘真实Base当日总目标，并分别经完整44资产63日协方差上限仅向下封顶。行业正向买入、持有与切换须核普通/成本/T+2三原生账；行业组不预设每只必买。

历史应用：AER237-01相对精确六行业父普通/成本/T+2为-1.281/-1.711/-0.062pp，普通现金63.164%、费用2242.45元，后续追加原生行业组核验和AER236-03固定六行业强参照。这里从价格赢家排序改为上涨广度决定行业风险承担，分化仅作共同进入条件；直接父matched用冻结旧公式重放，固定六行业历史原账SHA a233e3b5ae05b39a140732eba7530c5f11bd000b3a32d7d8fcec811ef6df7f8e只作事前机会成本参考。不能将行业上涨数称独立事件或现金差称因果收益。

## 宽基和红利共同下行加剧时转国债

AER237-02在宽基/红利下行RMS分离时调75/25，仅小幅胜连续父却未持续胜固定各半或Base。若两权益腿的下行损失同时加剧，相对配权无法提供真正风险分散；仅此状态转十年债，平时守各半，可能改善资本保护，但久期风险和切换费可更差。

T收盘分别计算159919、510880近20日日收益负值RMS和此前43日负值RMS；两腿最近20日都严格高于各自此前43日时全持511260，否则宽基/红利各半。matched精确直接父为AER237-02：完整63日两腿下行RMS大/小严格超过1.5时低风险腿75%、高风险腿25%，否则各半。两角色乘Base总目标，完整44资产63日协方差各自仅向下封顶。原生100份整手、最低5元佣金。

历史应用：AER237-02相对AER236-04连续父三情景+0.199/+0.478/+0.204pp，但普通年化-0.560%仍低于Base0.624%，也不持续胜AER236-04固定各半原生账户（bundle SHA 082c3b644f7c2b995a30d85e6fef3ae3bebf63197e339deb5969817be95）。本项不再只在权益内部挪权重，而识别共同下行再切换债券；直接父在matched重放，固定各半及AER237-05固定十年债原账SHA作为事前强机会成本。不能把状态日当功效。 固定十年债AER237-05原生bundle SHA256 9bb0b12bca81c995bca60e36b1161caf4b2b1b98a2d8df37b008c4d6f7184871，结果SHA256 40ad2f41122eeff4366cdb805ebe8aa4e7999b6fa26cb163d42705053be9afe4，事前声明为额外机会成本。

## 中盘相对下跌作为整体权益融资压力信号

中证500规模较小公司对融资环境和风险偏好可能更敏感。若其20日已跌且弱于沪深300，可能先显示广谱权益承压，下一期从沪深300退出到十年债；但中盘相对弱势也可能只是风格差、与未来大盘无关。

T收盘用510500中证500和159919沪深300已知近20日累计总收益；中证500严格为负且低于沪深300时全持511260十年债，否则全持159919。matched固定159919；双方乘Base当日总目标、44资产63日协方差仅向下封顶。信号不使用成交额，也不买中盘：AER231-04由中盘ETF成交额扩张增加中盘参与，AER237-02在两权益间调配下行RMS，本项观测规模相对价格脆弱性并整体退出权益。

历史应用：AER231-04中盘成交额扩张参与普通年化-4.501%且输其控制-1.395pp；AER233-04沪深300自身成交收缩风险仓位也未持续胜。此项不复用它们的成交额或同价差配权，只探索规模脆弱性作为广谱退避前兆；固定宽基直接入本次matched，旧固定长债原生账作为额外机会成本参考。中央词法检索与已阅原文不足以证明全历史新颖性。 固定十年债同一AER237-05 bundle SHA256 9bb0b12bca81c995bca60e36b1161caf4b2b1b98a2d8df37b008c4d6f7184871，结果SHA256 40ad2f41122eeff4366cdb805ebe8aa4e7999b6fa26cb163d42705053be9afe4。

## 同沪深300指数ETF按历史盘中振幅选择载体

159919与510300跟踪同指数，但二级市场历史盘中高低振幅可反映不同报价稳定性；在相同指数风险预算下选择过去20日平均原始日振幅较窄的载体，可能减少交易价格波动暴露。实际成交价差、盘口深度与追踪误差均未从振幅直接得到；不同基金回报及换手也可吞噬任何改善。

T收盘分别观察159919与510300过去20个实际报价交易日的(raw_high-raw_low)/raw_pre_close均值，严格较小者作为下一期唯一沪深300载体，同值选159919；matched固定159919。双方乘Base总目标并各自受完整44资产63日协方差向下封顶。盘中高低价均截至T收盘已知，绝不以T+1高低做信号；普通/20bps/T+2原生执行费用仍按统一模型，不能称振幅为实际买卖价差或估计价差节省。

历史应用：AER234-03同指数ETF相对弱势用价格偏离决定整体风险仓位，普通输其控制-0.938pp；本项不择时退出同指数权益，而在相同指数暴露下替换具体执行载体，直接控制为固定159919。AER233-05和AER234-04的单ETF高开回落/振幅冲击用于次日风险仓位，与本项跨载体实施选择不同。历史检索有界，未证明未试。

## 港股上涨而内地下跌时短期跨市场持有

若恒生ETF已经连续一段窗口上涨而沪深300同期下跌，境外中国权益可能暂时独立于内地压力；只在这种双向分歧出现时转持恒生，否则留沪深300。可能只是噪声/滞后，汇率与交易成本也可加重风险。

T收盘计算159920恒生ETF与159919沪深300近20日累计总收益；前者严格为正且后者严格为负时全持159920，否则全持159919。matched固定159919；两角色乘真实Base总目标、完整44资产63日协方差各自仅向下封顶。只把两只ETF报价总回报当可见价格，不声称资金流或汇率因果。

历史应用：AER227-04按港股与沪深300价格领先选择，三情景普通年化-3.885%；AER233-03把港股先跌当内地传染预警；AER234-01将该预警桥接黄金仍未晋级。本项改为双向分歧时持相对独立的港股而非按任意领先切换或以港股下跌减风险，故归灵活变体，不冒充全新家族。固定沪深300为必要控制，历史旧收益只是已暴露参考。
