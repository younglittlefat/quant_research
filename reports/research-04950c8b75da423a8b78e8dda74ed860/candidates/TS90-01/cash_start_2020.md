# TS90-01 · cash_start_2020

Service run `9cdf292f54cd40279ebae6dd7614c81a`, archive `bf6b1eda0d8d2260603374b062b812a37744a28b25d2abb55658d16ac771921b`.

**公式**　每 20 会话，I=Σ最近20会话 ln(C/O)，在 M(20)>0 且 I>0 的截面上，以 I 降序排名；上次目标中名次 ≤ b 的先按 I 续留，随后按 I 填至两席。

Net return 42.6983%. Instrument PnL in CNY {'159806.SZ': 2649.405844750006, '159941.SZ': -1180.6825841999844, '159977.SZ': 10109.552076750013, '511010.SH': 1153.985603400016, '512200.SH': -4154.051365099993, '512290.SH': -8046.060812300004, '512690.SH': 43109.72885100003, '512760.SH': 8566.969010500003, '512880.SH': -4409.356317799993, '512980.SH': 678.7465203750035, '513100.SH': -6678.988262099996, '515030.SH': 3896.041799750004, '515220.SH': -2997.0016404999806}.

Maximum drawdown -26.5877%. Calendar-year PnL in CNY {2020: 42698.28872452512}.

Mean exposure 99.0326%, filled orders 34, fees 584.39 CNY, slippage 4695.62 CNY.

Direct control TS90-01-control net return 30.1781%. Double-cost return 37.1501%. Delayed return 45.8338%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 名次为 1 加严格高于自身的标的数，在相关去重前计算。b=20，C1 取 16、24。对照关闭续留优先权，每次直接按 I 取两席。两臂均在买压或正趋势消失时退出。与 TS89-02 共用全套买压入场与两席规则；两臂共同放慢至 20 会话，故净差只解释缓冲。旧行业驻留按固定组及连续第一名认定，本比较在匿名 ETF 截面允许强度回落。若名次滑落的旧席损失吞去省下的成本，或实际换手未低于裸排，则“缓冲保住毛利”的解释失败。
