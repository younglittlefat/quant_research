# TS92-03 · cash_start_2026

Service run `7aff3f52390d49e6a4d97ec22b736247`, archive `ed1c8e6b92c7cc2c9469d3092f85330b797a3b37b0c8d9196a1171ad4a29e4bc`.

**公式**　每 40 会话，在 E(t) 的 W 个完整收盘中，按二元键 (P(t)/max P[t−W+1:t], M(W−1)) 字典序降序取两席。

Net return 3.2335%. Instrument PnL in CNY {'159355.SZ': 1413.0186869250124, '159547.SZ': 546.0410267999955, '159985.SZ': -6315.289319499979, '511660.SH': -272.5237943749979, '513140.SH': -1890.9333533999993, '513310.SH': 0.0, '513400.SH': -632.2815253999975, '515880.SH': 4195.772395500007, '560980.SH': -1689.5453578499928, '561330.SH': 8213.069428200002, '561380.SH': -333.8139782249973}.

Maximum drawdown -19.9572%. Calendar-year PnL in CNY {2026: 3233.514208675051}.

Mean exposure 90.0369%, filled orders 20, fees 318.73 CNY, slippage 2655.46 CNY.

Direct control TS92-03-control net return -12.9160%. Double-cost return 0.7102%. Delayed return -0.4485%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照仅按同一段 M(W−1) 排。两臂无额外正趋势门。使用 200 个收盘的长窗近似，窗口包含当前日；创新高者第一键恰为 1，以同窗动量拆同分，同键同分再按共同匿名规则。实现先对不同数值键作有序分组，向 ranked_seats 提供同组同值的序位。U16 为高点/回撤深度家族变体。TS90-05 要求突破过去高点并按低点通道续持；旧研究亦用过距高点跌幅作对照。本项按整个截面连续排序，无突破触发或 prior 续留。记录新高并列率、次键实际拆分数、两臂重合率及异选格收益。异选稀少则功效不足；若异选仅增加换手或未越 C3，否定邻近度带来可交易增量。[R90 突破原函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py) · [回撤深度旧对照](../../../research-29693e0b47e345f1996b9d23d489f48f/README.md)
