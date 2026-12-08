# TS90-03 · cash_start_2022

Service run `908b009920334eb9af4c7678f21dee3b`, archive `3ec398850fc1c66efc139b109df31436e32182aa19d6f1274c03e9cd80a57f7a`.

**公式**　每 40 会话，把最近 3h 会话划为三段不重叠的 h 会话，三段对数收益均为正时按三者的最小值降序取一席。

Net return -31.0588%. Instrument PnL in CNY {'159980.SZ': -11374.484355849989, '159985.SZ': 596.2739134499903, '512890.SH': -5899.074644924993, '513500.SH': -14381.508317399986}.

Maximum drawdown -32.5981%. Calendar-year PnL in CNY {2022: -31058.793404724976}.

Mean exposure 49.9231%, filled orders 7, fees 166.62 CNY, slippage 1387.87 CNY.

Direct control TS90-03-control net return -35.1793%. Double-cost return -32.2554%. Delayed return -19.5492%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. g(j)=ln[P(t−jh)/P(t−(j+1)h)]，j=0,1,2。h=40，C1 为 36、44。对照在同一三段全正集合中按三段算术均值排名，每次重选；两臂均在不再合格或被超越时退出。独立问题是单段暴涨是否掩盖其余阶段已无进展。R89-04 奖励近期加速，R61 删除最大正日，本项直接比较同方向三段路径的最弱段与总涨幅。它继承多期限动量家族。若普通净差未越 C3 或延迟后倒挂，则无持续性选股增量；若多段同正稀少、长期空仓，另列有效比较事件和曝险。
