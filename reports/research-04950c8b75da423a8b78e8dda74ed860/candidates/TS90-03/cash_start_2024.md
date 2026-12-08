# TS90-03 · cash_start_2024

Service run `f5d6c0b95f164029bb77879667597648`, archive `32c5d3b28d7f70408d9520bf75fd66c991af4c6b33eef5107f7a76587f25d636`.

**公式**　每 40 会话，把最近 3h 会话划为三段不重叠的 h 会话，三段对数收益均为正时按三者的最小值降序取一席。

Net return 9.1825%. Instrument PnL in CNY {'159519.SZ': -8401.169718199977, '512040.SH': -7192.79725919999, '513730.SH': 12658.70228600001, '518880.SH': 12117.802333700009}.

Maximum drawdown -22.4436%. Calendar-year PnL in CNY {2024: 9182.53764230005}.

Mean exposure 99.5158%, filled orders 7, fees 217.98 CNY, slippage 1815.88 CNY.

Direct control TS90-03-control net return -12.0123%. Double-cost return 7.2667%. Delayed return 10.9165%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. g(j)=ln[P(t−jh)/P(t−(j+1)h)]，j=0,1,2。h=40，C1 为 36、44。对照在同一三段全正集合中按三段算术均值排名，每次重选；两臂均在不再合格或被超越时退出。独立问题是单段暴涨是否掩盖其余阶段已无进展。R89-04 奖励近期加速，R61 删除最大正日，本项直接比较同方向三段路径的最弱段与总涨幅。它继承多期限动量家族。若普通净差未越 C3 或延迟后倒挂，则无持续性选股增量；若多段同正稀少、长期空仓，另列有效比较事件和曝险。
