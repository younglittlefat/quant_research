# TS92-01 · cash_start_2025

Service run `ca3cb6cb99c4478193719dab00309ade`, archive `0c14274d23c101e716a188bf67e4e64668c80126fb2b2d35684b851fe175dd6a`.

**公式**　每 40 会话，在 E(t) 且 M(220)>0 的完整截面，按 M(220)−M(skip) 降序取两席。

Net return 22.5824%. Instrument PnL in CNY {'159570.SZ': 5283.603246600011, '159851.SZ': 7525.239949500003, '513090.SH': -4412.903555024989, '513560.SH': -5066.486845349988, '515880.SH': 7229.140576875005, '516860.SH': 13836.541118125006, '520700.SH': -8692.391991174996, '588290.SH': 9178.908073300001, '588890.SH': -2299.2135074999987}.

Maximum drawdown -23.5990%. Calendar-year PnL in CNY {2025: 22582.437065350055}.

Mean exposure 99.4380%, filled orders 17, fees 283.48 CNY, slippage 2331.18 CNY.

Direct control TS92-01-control net return 53.3036%. Double-cost return 20.1979%. Delayed return 33.9930%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. 直接对照按 M(220) 取两席。共有的正长涨幅门保持相同的可选资产，不对跳月得分另加门。冻结 skip=20 的经济含义为剔除最近一个近月的涨幅贡献。U16 为长动量家族变体。早期固定小池曾以 20 日前的 126 日强度并要求近期上涨，本项移除具名分组与近期确认，测试剔除近月对当期截面顺序的影响。若异选格新席随后毛利不及对照、普通净差未越 C3，短期反转提升净复利的解释失败。[旧段与近期双确认原函数](../../../../src/quant_research_signals/trend_listed_industries.py)
