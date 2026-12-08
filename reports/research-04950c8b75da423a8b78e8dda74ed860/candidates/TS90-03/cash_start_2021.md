# TS90-03 · cash_start_2021

Service run `91b0fc6d2116465b9af1d6a2fa563461`, archive `06bd02425472fb5dd18b3e12e35eac3ceed17bf066c965806b6ba5c2aa79606e`.

**公式**　每 40 会话，把最近 3h 会话划为三段不重叠的 h 会话，三段对数收益均为正时按三者的最小值降序取一席。

Net return -21.4423%. Instrument PnL in CNY {'159824.SZ': 993.2574245999986, '159930.SZ': 10966.096839075011, '159941.SZ': -340.5437244999936, '159980.SZ': -3962.0416919999925, '512690.SH': -22949.818961474994, '512730.SH': 1106.5009956000208, '516070.SH': -7255.739295874989}.

Maximum drawdown -35.1438%. Calendar-year PnL in CNY {2021: -21442.288414574938}.

Mean exposure 99.4771%, filled orders 13, fees 317.39 CNY, slippage 2644.30 CNY.

Direct control TS90-03-control net return -28.2122%. Double-cost return -23.9416%. Delayed return -16.5460%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. g(j)=ln[P(t−jh)/P(t−(j+1)h)]，j=0,1,2。h=40，C1 为 36、44。对照在同一三段全正集合中按三段算术均值排名，每次重选；两臂均在不再合格或被超越时退出。独立问题是单段暴涨是否掩盖其余阶段已无进展。R89-04 奖励近期加速，R61 删除最大正日，本项直接比较同方向三段路径的最弱段与总涨幅。它继承多期限动量家族。若普通净差未越 C3 或延迟后倒挂，则无持续性选股增量；若多段同正稀少、长期空仓，另列有效比较事件和曝险。
