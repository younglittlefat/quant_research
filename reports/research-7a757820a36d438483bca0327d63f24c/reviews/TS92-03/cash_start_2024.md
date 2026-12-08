# TS92-03 · cash_start_2024

Service run `5d4497094b4548c1a1b75ccacf30fe4e`, archive `733bb49661e2c092dc0ef627f252bdd373e15688d71540d0504cd088d4125f09`.

**公式**　每 40 会话，在 E(t) 的 W 个完整收盘中，按二元键 (P(t)/max P[t−W+1:t], M(W−1)) 字典序降序取两席。

Net return -3.8602%. Instrument PnL in CNY {'159655.SZ': -1497.1463576999922, '159660.SZ': -4157.968998399998, '159691.SZ': 2542.094591400014, '159934.SZ': 3680.825964375009, '513000.SH': -6439.262696999993, '513030.SH': -526.3431585999945, '513090.SH': -457.8337417499982, '513630.SH': -135.08017249999708, '513880.SH': -6249.981514349997, '515020.SH': 1758.493162125003, '515220.SH': 6192.813827200014, '515560.SH': 567.6962712750124, '516310.SH': -766.0195969500003, '518800.SH': 1627.5571137000013}.

Maximum drawdown -20.3669%. Calendar-year PnL in CNY {2024: -3860.1553071749177}.

Mean exposure 99.4582%, filled orders 26, fees 383.58 CNY, slippage 3195.88 CNY.

Direct control TS92-03-control net return -6.9174%. Double-cost return -6.9641%. Delayed return -13.4040%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照仅按同一段 M(W−1) 排。两臂无额外正趋势门。使用 200 个收盘的长窗近似，窗口包含当前日；创新高者第一键恰为 1，以同窗动量拆同分，同键同分再按共同匿名规则。实现先对不同数值键作有序分组，向 ranked_seats 提供同组同值的序位。U16 为高点/回撤深度家族变体。TS90-05 要求突破过去高点并按低点通道续持；旧研究亦用过距高点跌幅作对照。本项按整个截面连续排序，无突破触发或 prior 续留。记录新高并列率、次键实际拆分数、两臂重合率及异选格收益。异选稀少则功效不足；若异选仅增加换手或未越 C3，否定邻近度带来可交易增量。[R90 突破原函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py) · [回撤深度旧对照](../../../research-29693e0b47e345f1996b9d23d489f48f/README.md)
