# TS92-03 · cash_start_2020

Service run `546724b06601437da2962aa408d072a3`, archive `e2a55e9ee6c080422e212d7da5e704fe34754642f8a6c848c9b46d6dc3714bba`.

**公式**　每 40 会话，在 E(t) 的 W 个完整收盘中，按二元键 (P(t)/max P[t−W+1:t], M(W−1)) 字典序降序取两席。

Net return 34.0895%. Instrument PnL in CNY {'159905.SZ': -2451.6813152999866, '159928.SZ': 10266.424247799998, '159938.SZ': 1383.2968481500088, '159949.SZ': 4615.0309170000055, '159975.SZ': 3428.96322825002, '510630.SH': -3804.1506877499924, '512010.SH': 8922.19451725001, '512260.SH': -2247.0774812499885, '512690.SH': 1885.8991105500154, '513100.SH': 1733.7730347000006, '515000.SH': -1298.5927289999909, '515350.SH': 1831.6802058750222, '515650.SH': 9823.71416815}.

Maximum drawdown -19.6796%. Calendar-year PnL in CNY {2020: 34089.47406442512}.

Mean exposure 99.4460%, filled orders 25, fees 405.82 CNY, slippage 3344.51 CNY.

Direct control TS92-03-control net return 48.9468%. Double-cost return 30.0689%. Delayed return 37.0318%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照仅按同一段 M(W−1) 排。两臂无额外正趋势门。使用 200 个收盘的长窗近似，窗口包含当前日；创新高者第一键恰为 1，以同窗动量拆同分，同键同分再按共同匿名规则。实现先对不同数值键作有序分组，向 ranked_seats 提供同组同值的序位。U16 为高点/回撤深度家族变体。TS90-05 要求突破过去高点并按低点通道续持；旧研究亦用过距高点跌幅作对照。本项按整个截面连续排序，无突破触发或 prior 续留。记录新高并列率、次键实际拆分数、两臂重合率及异选格收益。异选稀少则功效不足；若异选仅增加换手或未越 C3，否定邻近度带来可交易增量。[R90 突破原函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py) · [回撤深度旧对照](../../../research-29693e0b47e345f1996b9d23d489f48f/README.md)
