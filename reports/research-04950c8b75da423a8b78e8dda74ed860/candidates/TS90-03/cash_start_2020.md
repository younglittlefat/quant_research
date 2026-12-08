# TS90-03 · cash_start_2020

Service run `9cdf292f54cd40279ebae6dd7614c81a`, archive `bf6b1eda0d8d2260603374b062b812a37744a28b25d2abb55658d16ac771921b`.

**公式**　每 40 会话，把最近 3h 会话划为三段不重叠的 h 会话，三段对数收益均为正时按三者的最小值降序取一席。

Net return 10.3821%. Instrument PnL in CNY {'159901.SZ': 79.00559940001403, '159996.SZ': 34.23119279999969, '510630.SH': -7141.124975249991, '512290.SH': 13107.770996949996, '512580.SH': 3899.97291370003, '513100.SH': 402.24152149999554}.

Maximum drawdown -21.3153%. Calendar-year PnL in CNY {2020: 10382.097249100045}.

Mean exposure 99.3579%, filled orders 11, fees 345.30 CNY, slippage 2876.90 CNY.

Direct control TS90-03-control net return 91.8213%. Double-cost return 7.4334%. Delayed return 3.2488%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. g(j)=ln[P(t−jh)/P(t−(j+1)h)]，j=0,1,2。h=40，C1 为 36、44。对照在同一三段全正集合中按三段算术均值排名，每次重选；两臂均在不再合格或被超越时退出。独立问题是单段暴涨是否掩盖其余阶段已无进展。R89-04 奖励近期加速，R61 删除最大正日，本项直接比较同方向三段路径的最弱段与总涨幅。它继承多期限动量家族。若普通净差未越 C3 或延迟后倒挂，则无持续性选股增量；若多段同正稀少、长期空仓，另列有效比较事件和曝险。
