# AER236：五项收益前冻结机制

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and 3bps commission minimum CNY5 plus 2/17bps adverse slippage. 20bps total comprises proportional 3bps commission or CNY5 minimum, plus 17bps adverse slippage; actual account fees respect order notional and lots. All 44 return-library columns must be finite in the actual 63-session risk window, with eleven actually used mechanism source carriers and active Base instruments observed; otherwise Base fallback. Retained current-vintage daily ETF returns/quotes are available at T close, but first-publication PIT and exact opening order-book depth remain uncertified. ETF correlation, dispersion and quote range are observed proxies rather than independent sector cash flows, executable spreads or macro yields. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts differ from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. Five different full comparisons with every backtested attempt economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.

## 行业共振时以五年国债承接风险

AER235-04以六行业共振选择红利仍在20bps压力下输固定红利，且回撤未降低。若共振代表股票资产间分散失效，五年国债可提供不同风险来源；其久期价格与整手约束也可能吞掉防御收益。

保留AER235-04的六行业20日与63日15对日收益平均相关性；20日严格高于63日时，候选原始全持511010五年国债，否则全持159919沪深300。精确直接父在相同状态下改持510880红利，否则同持159919。两者乘真实Base当日目标总仓，再各以44资产近63日协方差上限仅向下缩放，T收盘知悉、T+1/T+2原始开盘执行。债券与宽基为实际动态new_trade。

历史应用：AER235-04普通/成本/延迟相对固定红利+1.174/-0.531/+3.154pp，普通费用1735元对控制828.73元，回撤-10.143%略深于固定红利-10.058%。本项保留风险信号、改变风险共振期的防御资产类别，并与精确父及固定五年债简单强参照解释净组合价值；不把行业重叠相关性当独立宏观资金流。

## 振幅冲击时黄金对红利的防御资产选择

AER235-01振幅冲击时把撤出的半仓放红利，只使新规则现金下降0.474pp且红利贡献为负。若冲击同时打击股票现金流，黄金的不同价格驱动可能优于红利；黄金也可能跌且带来交易费用。

沿AER235-01同一159919当日raw_high/raw_low-1严格高于前20日该比值中位数两倍的冲击定义；冲击时候选原始159919=0.5、518880黄金=0.5，否则全159919。直接父冲击时159919=0.5、510880红利=0.5，否则全159919。双方按真实Base总目标和44资产63日协方差仅向下封顶；黄金、红利、宽基均按真实动态new_trade。

历史应用：AER235-01对精确现金父三情景均负，红利新规则平均权重仅1.059%，负贡献与较高费用削弱红利桥接假设。AER234-01已测试港股早警时黄金代现金，本项不是黄金桥接全新家族：它直接回答上轮同振幅事件里黄金能否比红利保存购买力，并另与固定黄金强参照核机会成本；不称全历史新颖。

## 行业收益分化时参与等权行业再平衡

六行业同涨共振不等于行业间相对价格分化。短期跨行业日收益离散升高可能让固定等权行业篮子通过定期回归获得不同于单一宽基的暴露，也可能只是持有输家且成本更高。

每日对512480、512880、512800、512660、159928、512170六只ETF的日总收益算横截面总体标准差；近20日该值均值严格高于此前43日均值时，候选原始六行业各1/6，否则全持159919。必要简单强参照始终六行业各1/6。双方乘Base当日总目标，并按完整44资产63日协方差仅向下封顶。六行业篮子与宽基是真实T收盘动态决定、T+1/T+2开盘交易；ETF成分重叠，不把离散度称六条独立消息。

历史应用：AER235-04观测六行业两段相关系数，并在红利与宽基间切换以防共振；本项用行业横截面日收益离散，且高分化时承接等权行业篮子，检验再平衡与风格暴露，不是改相关性阈值。AER231-05计上涨数并转债券，也不同于横截面离散。中央有界检索未找到此精确规则，不证明全历史首次。

## 宽基与红利按下行损失分配权益风险

固定宽基/红利各半把相同资本放入不同下行损失资产；用已知63日负收益均方根的倒数决定两腿资本，可降低尾部风险，却可能在上涨阶段错失收益，并让每日调整费吞掉改善。

T收盘对159919和510880近63日日总收益，各求sqrt(mean(min(r,0)^2))，以1/max(该值,1e-6)归一化为两腿原始权重；必要去机制控制固定各半。双方以Base总目标乘权重，按44资产63日协方差仅向下封顶。仅一项下行风险预算规则，非从本窗口收益拟合权重；两腿均真实持有，候选动态new_trade，固定控制holding。

历史应用：AER233-01固定红利在本窗口强于多项动态股风格策略，AER235-04相关性择时又受成本压力；本项检验连续资本预算是否比固定各半在同两资产下改善回撤/净收益，不沿用行业相关性状态或股金/债券宏观切换。逆下行波动是已知风险预算家族，中央有界检索未证明全历史未试。

## 五年与十年国债相对价格趋势选择久期

AER235-02摩擦迟滞从十年债只切五年债一次，不能证明双向久期择时。已知63日债券总回报相对领先可能反映利率趋势继续而产生真实双向久期调整，也可能只追逐过去涨幅并输静态长债。

T收盘分别计算511010五年与511260十年国债ETF最近63日日总收益累乘减1；十年严格大于五年时全持十年，否则全持五年。必要简单强参照始终全持十年债。两角色按Base当日总目标和44资产63日协方差只向下封顶，T+1/T+2原始开盘按100份整手/最低费执行；两债均声明动态new_trade，复盘核实际双向/单向切换。

历史应用：AER235-02-R2对频繁AER232-02有正差但只单向切换，且三情景输固定十年债。本项从相对回撤差加摩擦门改为相对价格趋势方向，经济驱动是久期价格延续而非风险回撤容忍或费用门，仅以固定十年债与真实Base为正式必要对照，跨轮迟滞原账作已曝光强参照；不把ETF价格直接称可得国债收益率。
