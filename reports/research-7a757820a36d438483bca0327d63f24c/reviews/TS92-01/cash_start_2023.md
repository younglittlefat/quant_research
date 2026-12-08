# TS92-01 · cash_start_2023

Service run `e11a7049a3554850a91c91a63fdd0723`, archive `4595c5e29f6d4c9b8168be4767a3d319b774d09e7d66ddfeb16aafbc12e7dabd`.

**公式**　每 40 会话，在 E(t) 且 M(220)>0 的完整截面，按 M(220)−M(skip) 降序取两席。

Net return -22.0369%. Instrument PnL in CNY {'159632.SZ': 3908.0221190000025, '159739.SZ': -7376.919758599998, '159869.SZ': -17927.09986759999, '159890.SZ': -6384.8076138, '159985.SZ': -966.6053207999951, '513310.SH': -171.49822780000093, '513360.SH': 296.95436057500046, '516510.SH': 8668.255213800006, '516770.SH': -2083.202447899988}.

Maximum drawdown -41.0572%. Calendar-year PnL in CNY {2023: -22036.901543124965}.

Mean exposure 99.5300%, filled orders 19, fees 235.58 CNY, slippage 1859.82 CNY.

Direct control TS92-01-control net return -22.3879%. Double-cost return -23.6243%. Delayed return -21.5018%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. 直接对照按 M(220) 取两席。共有的正长涨幅门保持相同的可选资产，不对跳月得分另加门。冻结 skip=20 的经济含义为剔除最近一个近月的涨幅贡献。U16 为长动量家族变体。早期固定小池曾以 20 日前的 126 日强度并要求近期上涨，本项移除具名分组与近期确认，测试剔除近月对当期截面顺序的影响。若异选格新席随后毛利不及对照、普通净差未越 C3，短期反转提升净复利的解释失败。[旧段与近期双确认原函数](../../../../src/quant_research_signals/trend_listed_industries.py)
