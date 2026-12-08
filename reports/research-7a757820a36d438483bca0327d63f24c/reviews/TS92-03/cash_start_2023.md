# TS92-03 · cash_start_2023

Service run `e11a7049a3554850a91c91a63fdd0723`, archive `4595c5e29f6d4c9b8168be4767a3d319b774d09e7d66ddfeb16aafbc12e7dabd`.

**公式**　每 40 会话，在 E(t) 的 W 个完整收盘中，按二元键 (P(t)/max P[t−W+1:t], M(W−1)) 字典序降序取两席。

Net return -5.6515%. Instrument PnL in CNY {'159612.SZ': 811.3172140500171, '159981.SZ': -2654.759869650004, '159985.SZ': -3541.7950532999967, '512890.SH': 6601.813809149991, '513200.SH': -1435.6314293999912, '513290.SH': -173.816099099987, '513300.SH': 597.6142943750087, '513530.SH': 3953.682019175002, '517090.SH': -5725.939078124992, '517180.SH': -5043.871967749999, '518680.SH': -8.923004999993282, '518800.SH': -28.98267524999592, '518880.SH': 997.7825964750132}.

Maximum drawdown -14.7264%. Calendar-year PnL in CNY {2023: -5651.509244349929}.

Mean exposure 99.2628%, filled orders 26, fees 384.93 CNY, slippage 3207.18 CNY.

Direct control TS92-03-control net return -17.0666%. Double-cost return -8.6631%. Delayed return -6.2749%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照仅按同一段 M(W−1) 排。两臂无额外正趋势门。使用 200 个收盘的长窗近似，窗口包含当前日；创新高者第一键恰为 1，以同窗动量拆同分，同键同分再按共同匿名规则。实现先对不同数值键作有序分组，向 ranked_seats 提供同组同值的序位。U16 为高点/回撤深度家族变体。TS90-05 要求突破过去高点并按低点通道续持；旧研究亦用过距高点跌幅作对照。本项按整个截面连续排序，无突破触发或 prior 续留。记录新高并列率、次键实际拆分数、两臂重合率及异选格收益。异选稀少则功效不足；若异选仅增加换手或未越 C3，否定邻近度带来可交易增量。[R90 突破原函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py) · [回撤深度旧对照](../../../research-29693e0b47e345f1996b9d23d489f48f/README.md)
