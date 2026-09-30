# 低开日内收复后的宽基参与：收益前冻结计划

沪深300ETF低开后收盘高于当日开盘，可能表示卖压被日内需求吸收；相比只看收盘是否高于昨收，这种路径或可更早辨识权益参与。原始报价可受除息和微结构影响，日内反弹也可能是假突破。

T收盘若159919原始raw_open/raw_pre_close<1且raw_close/raw_open>1，则候选原始全持159919，否则全持510880红利。必要价格控制若同日raw_close/raw_pre_close>1则原始全持159919，否则全持510880。双方按真实Base同日总目标及完整44资产近63日协方差分别仅向下封顶，在T+1/T+2原始开盘执行；不把raw价格形态冒充复权总收益或独立新闻。

历史应用：AER233-05高开回落时减半宽基现金，三情景胜收盘上涨减半控制但仍弱于Base；本项检验相反的低开吸收路径，并以红利承接非参与期而非半仓现金。它不是AER233-05阈值微调或旧结果重开，权益参与、作用方向和必要对照都改变；AER232-04说明红利配置本身可能强，故必须解释静态红利机会成本。作为灵活变体，不主张全历史新颖。

可推翻结果：若原始开收盘报价不齐、一手动态两腿未实现，或与同日收盘正收益控制、固定红利强参照和真实Base三情景比较无净收益风险优势，则这一日内恢复规则失败。

609 exposed official sessions 2021-07-01..2023-12-29; 50000 CNY empty start. Actual deployed daily 44-carrier Base in every normal/cost/delay cohort. Candidate/control use same Base gross target each formation and independently apply down-only trailing 63-session covariance cap over all 44 original assets. No up-scaling or ex-post matching of cash, realised volatility or fees. T-close observed prefix daily decisions; T+1 raw-open normal 5bps and cost 20bps; T+2 delay 5bps, 100-share lots and 3bps commission minimum CNY5 plus 2/17bps adverse slippage. All 44 return-library columns must be finite in the actual 63-session risk window, with eleven selected source carriers and active Base instruments observed; otherwise Base fallback. ETF prices, raw high/low range and sector correlation are observable proxies, not live spread, order-book depth, independent sector cash flows, or first-publication PIT. Original 12 target/filled interventions, 42 active return days, 1pp MDE at 80% planning power and net/risk/stress/PIT/capacity/future-confirmation gates unchanged. event_blocks_v2 target counts are distinct from fills and independent power. Descriptive nine-account comparison continues after scientific gate failure if legal and implementable. Five different full comparisons with every backtested attempt economically reviewed are the minimum stop. The 609-day historical window is exposed development, not independent OOS.
