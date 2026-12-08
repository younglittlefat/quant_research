# TS90-03 · cash_start_2026

Service run `b6cedae123484b3d8c4eef782a2e44dc`, archive `ae2958e3cd5c6c1e3a33b3c9dd2078b977ba50911536e4a4ad1c13e8df98d530`.

**公式**　每 40 会话，把最近 3h 会话划为三段不重叠的 h 会话，三段对数收益均为正时按三者的最小值降序取一席。

Net return -6.5503%. Instrument PnL in CNY {'159655.SZ': -1531.687982999983, '513290.SH': 6993.3946355000035, '561330.SH': 13930.295856750017, '588270.SH': 2262.419775000011, '588780.SH': -28204.763605199998}.

Maximum drawdown -41.6246%. Calendar-year PnL in CNY {2026: -6550.341320949949}.

Mean exposure 99.2862%, filled orders 9, fees 271.81 CNY, slippage 2264.44 CNY.

Direct control TS90-03-control net return -12.6145%. Double-cost return -8.6173%. Delayed return -14.3541%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. g(j)=ln[P(t−jh)/P(t−(j+1)h)]，j=0,1,2。h=40，C1 为 36、44。对照在同一三段全正集合中按三段算术均值排名，每次重选；两臂均在不再合格或被超越时退出。独立问题是单段暴涨是否掩盖其余阶段已无进展。R89-04 奖励近期加速，R61 删除最大正日，本项直接比较同方向三段路径的最弱段与总涨幅。它继承多期限动量家族。若普通净差未越 C3 或延迟后倒挂，则无持续性选股增量；若多段同正稀少、长期空仓，另列有效比较事件和曝险。
