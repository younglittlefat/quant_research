# TS92-03 · cash_start_2021

Service run `41020dd5578240219f5c6526c2a66aaa`, archive `710d3e8bac50999aea1a33f81fb63d0f923d4100dcaed0dff88c1ee557239c12`.

**公式**　每 40 会话，在 E(t) 的 W 个完整收盘中，按二元键 (P(t)/max P[t−W+1:t], M(W−1)) 字典序降序取两席。

Net return -24.9086%. Instrument PnL in CNY {'159813.SZ': 2280.17491695001, '159941.SZ': 424.32747437499853, '511180.SH': 187.79004254999919, '511380.SH': -34.96634680000079, '512400.SH': -7812.080216324987, '512690.SH': -11442.766877149996, '513500.SH': 729.5065537499971, '515080.SH': 3012.9518727000113, '515210.SH': -4564.972260624997, '515220.SH': -4341.374754499995, '515700.SH': -3347.1897859749797}.

Maximum drawdown -32.2308%. Calendar-year PnL in CNY {2021: -24908.59938104994}.

Mean exposure 99.2468%, filled orders 24, fees 289.48 CNY, slippage 2411.72 CNY.

Direct control TS92-03-control net return -6.6668%. Double-cost return -27.1059%. Delayed return -31.0493%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照仅按同一段 M(W−1) 排。两臂无额外正趋势门。使用 200 个收盘的长窗近似，窗口包含当前日；创新高者第一键恰为 1，以同窗动量拆同分，同键同分再按共同匿名规则。实现先对不同数值键作有序分组，向 ranked_seats 提供同组同值的序位。U16 为高点/回撤深度家族变体。TS90-05 要求突破过去高点并按低点通道续持；旧研究亦用过距高点跌幅作对照。本项按整个截面连续排序，无突破触发或 prior 续留。记录新高并列率、次键实际拆分数、两臂重合率及异选格收益。异选稀少则功效不足；若异选仅增加换手或未越 C3，否定邻近度带来可交易增量。[R90 突破原函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py) · [回撤深度旧对照](../../../research-29693e0b47e345f1996b9d23d489f48f/README.md)
