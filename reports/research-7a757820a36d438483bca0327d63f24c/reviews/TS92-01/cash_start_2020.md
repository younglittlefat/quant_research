# TS92-01 · cash_start_2020

Service run `546724b06601437da2962aa408d072a3`, archive `e2a55e9ee6c080422e212d7da5e704fe34754642f8a6c848c9b46d6dc3714bba`.

**公式**　每 40 会话，在 E(t) 且 M(220)>0 的完整截面，按 M(220)−M(skip) 降序取两席。

Net return 37.1782%. Instrument PnL in CNY {'159928.SZ': 1946.4323928000067, '159949.SZ': 16359.966141925011, '510630.SH': 2881.894860000006, '512290.SH': 12403.150088950006, '512330.SH': 4911.066680000009, '512690.SH': 2723.095753125, '512760.SH': -10467.233575749988, '513100.SH': 6419.814496199997}.

Maximum drawdown -22.1396%. Calendar-year PnL in CNY {2020: 37178.18683725004}.

Mean exposure 99.3266%, filled orders 18, fees 298.36 CNY, slippage 2426.45 CNY.

Direct control TS92-01-control net return 38.3768%. Double-cost return 34.7272%. Delayed return 42.0610%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. 直接对照按 M(220) 取两席。共有的正长涨幅门保持相同的可选资产，不对跳月得分另加门。冻结 skip=20 的经济含义为剔除最近一个近月的涨幅贡献。U16 为长动量家族变体。早期固定小池曾以 20 日前的 126 日强度并要求近期上涨，本项移除具名分组与近期确认，测试剔除近月对当期截面顺序的影响。若异选格新席随后毛利不及对照、普通净差未越 C3，短期反转提升净复利的解释失败。[旧段与近期双确认原函数](../../../../src/quant_research_signals/trend_listed_industries.py)
