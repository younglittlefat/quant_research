# TS93-02 · cash_start_2020

Service run `c6877386680c4fc4969e7b367e5655e8`, archive `29ffe5d2e01bbc794189b22d4386fb62f996882c3ddb6f245dc462d81ba2456b`.

**公式**　每 20 会话，在 M(3h)>0 的截面要求三个非重叠 h 会话涨幅全部严格为正，按 M(3h) 降序取一席。

Net return 31.7000%. Instrument PnL in CNY {'159806.SZ': 7077.639301200001, '159985.SZ': 7951.191761800021, '510630.SH': 21502.333386800005, '511010.SH': 1298.2338038250143, '512290.SH': -18111.059393000032, '512480.SH': -4566.005844924983, '512690.SH': -1269.6578735749963, '512760.SH': 21248.98568100001, '515220.SH': -3431.6562832999934}.

Maximum drawdown -35.1278%. Calendar-year PnL in CNY {2020: 31700.004539825048}.

Mean exposure 90.6264%, filled orders 19, fees 713.32 CNY, slippage 5943.77 CNY.

Direct control TS93-02-control net return 62.2169%. Double-cost return 25.7571%. Delayed return 25.0773%.

Continuous-account diagnostics C1=flagged, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. 第 j 段涨幅为 ln[P(t−jh)/P(t−(j+1)h)]，j=0,1,2，须有 3h+1 个完整正价。直接对照去掉三段符号条件。共同总涨幅门在候选臂逻辑冗余，确保两臂排序及基本门完全一致。U16 为 TS90-03-control → TS91-03-control → 本项的中周期变体，TS92-04 继承过同一父规则。预期短暂单段暴涨的假领涨被过滤，代价是错过快速反转。记录被否决冠军、替补或现金、两臂毛利和净差；若过滤未带来 C3 以上净差则假设失败。与已暴露 3×40 只作描述参照，不能从本配对单独归因“缩短窗口”。

## 实际机制与账表

两臂在 13 个形成格中异选 6 格。异选区间候选、对照净损益分别为 28777.70、60515.01 元。全期候选相对毛利差 -31704.30 元，节省的佣金和滑点 1187.36 元，实际净利差 -30516.94 元。候选年双边换手 18.919 倍，对照 21.062 倍。

否决对照冠军后 1 格空仓，5 格换为另一席。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
