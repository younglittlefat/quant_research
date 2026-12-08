# TS92-01 · cash_start_2024

Service run `5d4497094b4548c1a1b75ccacf30fe4e`, archive `733bb49661e2c092dc0ef627f252bdd373e15688d71540d0504cd088d4125f09`.

**公式**　每 40 会话，在 E(t) 且 M(220)>0 的完整截面，按 M(220)−M(skip) 降序取两席。

Net return -12.5419%. Instrument PnL in CNY {'159509.SZ': 2408.3420025000073, '159632.SZ': 4764.510670500005, '159655.SZ': 594.81966757501, '159851.SZ': -2725.7656280000065, '159930.SZ': -4074.7973058749994, '513220.SH': -1754.0023266499918, '513290.SH': -2213.2782267749863, '513300.SH': -4986.332275749986, '515220.SH': -2541.609852600008, '516770.SH': 11.252218249998805, '588200.SH': -2025.0300320249976}.

Maximum drawdown -19.4909%. Calendar-year PnL in CNY {2024: -12541.891088849956}.

Mean exposure 91.0274%, filled orders 23, fees 328.56 CNY, slippage 2699.93 CNY.

Direct control TS92-01-control net return -3.1402%. Double-cost return -14.9132%. Delayed return -11.4271%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. 直接对照按 M(220) 取两席。共有的正长涨幅门保持相同的可选资产，不对跳月得分另加门。冻结 skip=20 的经济含义为剔除最近一个近月的涨幅贡献。U16 为长动量家族变体。早期固定小池曾以 20 日前的 126 日强度并要求近期上涨，本项移除具名分组与近期确认，测试剔除近月对当期截面顺序的影响。若异选格新席随后毛利不及对照、普通净差未越 C3，短期反转提升净复利的解释失败。[旧段与近期双确认原函数](../../../../src/quant_research_signals/trend_listed_industries.py)
