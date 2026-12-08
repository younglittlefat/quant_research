# TS92-03 · cash_start_2022

Service run `ab95bf4f63e640d79f36dbc674bdbf25`, archive `65c1928683c3467ec4c58fe7f39839cc472e41f14a545792545f00553a8adcd7`.

**公式**　每 40 会话，在 E(t) 的 W 个完整收盘中，按二元键 (P(t)/max P[t−W+1:t], M(W−1)) 字典序降序取两席。

Net return -35.6246%. Instrument PnL in CNY {'159825.SZ': -1731.9750449749954, '159855.SZ': -12900.376213199992, '159980.SZ': -4920.012505099997, '159985.SZ': 523.8512551000031, '512890.SH': -2432.608100999994, '513200.SH': -434.68104272499414, '513360.SH': 5209.5905182999995, '515050.SH': -11859.367149524993, '515100.SH': -477.2558164500032, '515890.SH': -2105.978615699998, '516550.SH': -2632.7264827500007, '518880.SH': -1863.092339324996}.

Maximum drawdown -44.2930%. Calendar-year PnL in CNY {2022: -35624.63153734996}.

Mean exposure 99.3316%, filled orders 25, fees 250.04 CNY, slippage 2044.89 CNY.

Direct control TS92-03-control net return -14.6002%. Double-cost return -37.5116%. Delayed return -29.3630%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照仅按同一段 M(W−1) 排。两臂无额外正趋势门。使用 200 个收盘的长窗近似，窗口包含当前日；创新高者第一键恰为 1，以同窗动量拆同分，同键同分再按共同匿名规则。实现先对不同数值键作有序分组，向 ranked_seats 提供同组同值的序位。U16 为高点/回撤深度家族变体。TS90-05 要求突破过去高点并按低点通道续持；旧研究亦用过距高点跌幅作对照。本项按整个截面连续排序，无突破触发或 prior 续留。记录新高并列率、次键实际拆分数、两臂重合率及异选格收益。异选稀少则功效不足；若异选仅增加换手或未越 C3，否定邻近度带来可交易增量。[R90 突破原函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py) · [回撤深度旧对照](../../../research-29693e0b47e345f1996b9d23d489f48f/README.md)
