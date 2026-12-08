# TS90-03 · cash_start_2023

Service run `7f65bcf4eca84203bfa1202979a55df1`, archive `502589b4abc6bc294b74426295a9d5a32ae35019d626d090a1489e375bd3cc2a`.

**公式**　每 40 会话，把最近 3h 会话划为三段不重叠的 h 会话，三段对数收益均为正时按三者的最小值降序取一席。

Net return -25.7428%. Instrument PnL in CNY {'159941.SZ': -3095.122164749996, '512980.SH': -12486.16128969999, '513360.SH': 367.26597599999695, '515880.SH': -10880.176214249977, '518680.SH': 351.43048537499817}.

Maximum drawdown -36.9136%. Calendar-year PnL in CNY {2023: -25742.76320732497}.

Mean exposure 99.4131%, filled orders 9, fees 233.17 CNY, slippage 1942.49 CNY.

Direct control TS90-03-control net return -15.6466%. Double-cost return -27.3945%. Delayed return -28.2636%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. g(j)=ln[P(t−jh)/P(t−(j+1)h)]，j=0,1,2。h=40，C1 为 36、44。对照在同一三段全正集合中按三段算术均值排名，每次重选；两臂均在不再合格或被超越时退出。独立问题是单段暴涨是否掩盖其余阶段已无进展。R89-04 奖励近期加速，R61 删除最大正日，本项直接比较同方向三段路径的最弱段与总涨幅。它继承多期限动量家族。若普通净差未越 C3 或延迟后倒挂，则无持续性选股增量；若多段同正稀少、长期空仓，另列有效比较事件和曝险。
