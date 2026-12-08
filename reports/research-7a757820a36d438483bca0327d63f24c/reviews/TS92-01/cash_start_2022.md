# TS92-01 · cash_start_2022

Service run `ab95bf4f63e640d79f36dbc674bdbf25`, archive `65c1928683c3467ec4c58fe7f39839cc472e41f14a545792545f00553a8adcd7`.

**公式**　每 40 会话，在 E(t) 且 M(220)>0 的完整截面，按 M(220)−M(skip) 降序取两席。

Net return 2.7448%. Instrument PnL in CNY {'159824.SZ': -9102.57699592499, '159864.SZ': -845.3513138000035, '159930.SZ': -2941.3106401000045, '159981.SZ': -9534.524888699994, '159985.SZ': 10434.1974062, '513360.SH': -335.97408637500376, '515220.SH': 15070.387053300008}.

Maximum drawdown -17.6601%. Calendar-year PnL in CNY {2022: 2744.846534600012}.

Mean exposure 99.4211%, filled orders 15, fees 188.35 CNY, slippage 1478.51 CNY.

Direct control TS92-01-control net return 22.6892%. Double-cost return 1.2136%. Delayed return 12.4337%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. 直接对照按 M(220) 取两席。共有的正长涨幅门保持相同的可选资产，不对跳月得分另加门。冻结 skip=20 的经济含义为剔除最近一个近月的涨幅贡献。U16 为长动量家族变体。早期固定小池曾以 20 日前的 126 日强度并要求近期上涨，本项移除具名分组与近期确认，测试剔除近月对当期截面顺序的影响。若异选格新席随后毛利不及对照、普通净差未越 C3，短期反转提升净复利的解释失败。[旧段与近期双确认原函数](../../../../src/quant_research_signals/trend_listed_industries.py)
