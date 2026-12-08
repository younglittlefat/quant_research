# TS92-01 · cash_start_2021

Service run `41020dd5578240219f5c6526c2a66aaa`, archive `710d3e8bac50999aea1a33f81fb63d0f923d4100dcaed0dff88c1ee557239c12`.

**公式**　每 40 会话，在 E(t) 且 M(220)>0 的完整截面，按 M(220)−M(skip) 降序取两席。

Net return 21.3419%. Instrument PnL in CNY {'159824.SZ': 474.8777257499921, '159981.SZ': -6819.356583374994, '510630.SH': -7894.620447000003, '512400.SH': -12690.888933799979, '512690.SH': -457.9949093999892, '515220.SH': 17720.284280350024, '515700.SH': 31009.613436200005}.

Maximum drawdown -28.0077%. Calendar-year PnL in CNY {2021: 21341.914568725053}.

Mean exposure 99.2060%, filled orders 17, fees 255.31 CNY, slippage 2026.08 CNY.

Direct control TS92-01-control net return 12.0868%. Double-cost return 19.2866%. Delayed return 16.8271%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. 直接对照按 M(220) 取两席。共有的正长涨幅门保持相同的可选资产，不对跳月得分另加门。冻结 skip=20 的经济含义为剔除最近一个近月的涨幅贡献。U16 为长动量家族变体。早期固定小池曾以 20 日前的 126 日强度并要求近期上涨，本项移除具名分组与近期确认，测试剔除近月对当期截面顺序的影响。若异选格新席随后毛利不及对照、普通净差未越 C3，短期反转提升净复利的解释失败。[旧段与近期双确认原函数](../../../../src/quant_research_signals/trend_listed_industries.py)
