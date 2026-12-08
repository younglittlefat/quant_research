# TS92-01 · cash_start_2026

Service run `7aff3f52390d49e6a4d97ec22b736247`, archive `ed1c8e6b92c7cc2c9469d3092f85330b797a3b37b0c8d9196a1171ad4a29e4bc`.

**公式**　每 40 会话，在 E(t) 且 M(220)>0 的完整截面，按 M(220)−M(skip) 降序取两席。

Net return -2.1038%. Instrument PnL in CNY {'159381.SZ': 11372.001004350011, '513310.SH': -12814.606323200001, '515880.SH': 12332.881246325, '520700.SH': -2125.128347649993, '588710.SH': -10868.939971875}.

Maximum drawdown -44.6513%. Calendar-year PnL in CNY {2026: -2103.7923920499816}.

Mean exposure 81.1508%, filled orders 10, fees 140.93 CNY, slippage 1104.66 CNY.

Direct control TS92-01-control net return -11.3526%. Double-cost return -3.2398%. Delayed return -5.1606%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. 直接对照按 M(220) 取两席。共有的正长涨幅门保持相同的可选资产，不对跳月得分另加门。冻结 skip=20 的经济含义为剔除最近一个近月的涨幅贡献。U16 为长动量家族变体。早期固定小池曾以 20 日前的 126 日强度并要求近期上涨，本项移除具名分组与近期确认，测试剔除近月对当期截面顺序的影响。若异选格新席随后毛利不及对照、普通净差未越 C3，短期反转提升净复利的解释失败。[旧段与近期双确认原函数](../../../../src/quant_research_signals/trend_listed_industries.py)
