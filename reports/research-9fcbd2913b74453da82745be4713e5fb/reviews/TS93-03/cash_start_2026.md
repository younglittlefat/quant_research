# TS93-03 · cash_start_2026

Service run `06c1170fc6144fc29278e6dafda5ec09`, archive `92569f72b14eb9068b7c1791596a95de2fa40a76afa32e9d60a58af07752bf6b`.

**公式**　每 20 会话，在 M(W)>0 的完整截面按过去 W+1 个对数收盘对会话序号的二次回归系数降序取一席。

Net return -23.9203%. Instrument PnL in CNY {'159218.SZ': 8209.401228000026, '159366.SZ': 6048.317859150011, '159509.SZ': 0.0, '159855.SZ': -6342.317140000003, '159967.SZ': 4278.787659999996, '159981.SZ': 3390.6681796750013, '513350.SH': -2968.813784999962, '520970.SH': -10407.415451999994, '589020.SH': -26128.885591900013}.

Maximum drawdown -49.8691%. Calendar-year PnL in CNY {2026: -23920.257042074936}.

Mean exposure 89.5050%, filled orders 15, fees 419.01 CNY, slippage 3491.15 CNY.

Direct control TS93-03-control net return -14.9526%. Double-cost return -26.6560%. Delayed return -33.8268%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 按时间先后 j=0,…,W，x=j−W/2，q=x²−mean(x²)，y=ln[P(t−W+j)/P(t−W)]。含截距和线性项的二次系数 b₂=Σ(qy)/Σ(q²)，因为 q 与常量和 x 正交。用全窗区分近端斜率上升与匀速上涨，允许负曲率参加排序。对照只将分数换成 M(W)。U16 为 TS89-04 周频端点加速度重开；旧定义联合了 A>0、十日转强及两席，R93 检验纯排序。与 TS92-01 跳近月不同，此处拟合每个会话的曲率。核异选格、入选曲率、异选后毛利与延迟倒挂；若加速主要选到行情末端且净差未越 C3，曲率无已证增量。合成抛物线系数可精确对照，匀速对数路径应近零。[R89 关口 1 修订公式](../../../trend-r89-proposal-draft-20261208/proposal-v2.md)

## 实际机制与账表

两臂在 12 个形成格中异选 10 格。异选区间候选、对照净损益分别为 154.68、16075.73 元。全期候选相对毛利差 -6591.10 元，节省的佣金和滑点 -2376.55 元，实际净利差 -8967.65 元。候选年双边换手 16.066 倍，对照 5.306 倍。

被选曲率范围 1.6339939332368172e-05 至 0.00012544822984465433，负曲率入选 0 格。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
