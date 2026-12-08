# TS90-03 · cash_start_2025

Service run `d63f941efcf648d49e41c02c1a7d05c5`, archive `c2880ff8104317844166d8ede261b459a12bfe9134b54517efe7ae79bfaa0708`.

**公式**　每 40 会话，把最近 3h 会话划为三段不重叠的 h 会话，三段对数收益均为正时按三者的最小值降序取一席。

Net return 41.2338%. Instrument PnL in CNY {'159509.SZ': 0.0, '513730.SH': -11331.539302999994, '515290.SH': 16171.915414900004, '517520.SH': 28089.56760452501, '561330.SH': 8303.86529675001}.

Maximum drawdown -14.9067%. Calendar-year PnL in CNY {2025: 41233.80901317503}.

Mean exposure 82.8989%, filled orders 7, fees 224.00 CNY, slippage 1866.09 CNY.

Direct control TS90-03-control net return 59.8677%. Double-cost return 38.9172%. Delayed return 25.5497%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. g(j)=ln[P(t−jh)/P(t−(j+1)h)]，j=0,1,2。h=40，C1 为 36、44。对照在同一三段全正集合中按三段算术均值排名，每次重选；两臂均在不再合格或被超越时退出。独立问题是单段暴涨是否掩盖其余阶段已无进展。R89-04 奖励近期加速，R61 删除最大正日，本项直接比较同方向三段路径的最弱段与总涨幅。它继承多期限动量家族。若普通净差未越 C3 或延迟后倒挂，则无持续性选股增量；若多段同正稀少、长期空仓，另列有效比较事件和曝险。
