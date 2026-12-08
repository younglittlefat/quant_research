# TS92-03 · cash_start_2025

Service run `ca3cb6cb99c4478193719dab00309ade`, archive `0c14274d23c101e716a188bf67e4e64668c80126fb2b2d35684b851fe175dd6a`.

**公式**　每 40 会话，在 E(t) 的 W 个完整收盘中，按二元键 (P(t)/max P[t−W+1:t], M(W−1)) 字典序降序取两席。

Net return -13.6018%. Instrument PnL in CNY {'159638.SZ': 1205.1385164000048, '159655.SZ': -5545.236960375001, '159715.SZ': 152.29216957501103, '511090.SH': -1577.680266225002, '513070.SH': -3609.1786793999963, '513310.SH': 0.0, '513800.SH': 1079.8454667000065, '515050.SH': 2929.326890999995, '515290.SH': 5780.539281825011, '516090.SH': -1683.7363215749783, '516310.SH': -2853.8862371249943, '517800.SH': -5988.409109199985, '517900.SH': -3490.7879165249933}.

Maximum drawdown -29.5821%. Calendar-year PnL in CNY {2025: -13601.773164924922}.

Mean exposure 89.2230%, filled orders 24, fees 310.51 CNY, slippage 2586.96 CNY.

Direct control TS92-03-control net return 74.6105%. Double-cost return -16.1094%. Delayed return -15.9970%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照仅按同一段 M(W−1) 排。两臂无额外正趋势门。使用 200 个收盘的长窗近似，窗口包含当前日；创新高者第一键恰为 1，以同窗动量拆同分，同键同分再按共同匿名规则。实现先对不同数值键作有序分组，向 ranked_seats 提供同组同值的序位。U16 为高点/回撤深度家族变体。TS90-05 要求突破过去高点并按低点通道续持；旧研究亦用过距高点跌幅作对照。本项按整个截面连续排序，无突破触发或 prior 续留。记录新高并列率、次键实际拆分数、两臂重合率及异选格收益。异选稀少则功效不足；若异选仅增加换手或未越 C3，否定邻近度带来可交易增量。[R90 突破原函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py) · [回撤深度旧对照](../../../research-29693e0b47e345f1996b9d23d489f48f/README.md)
