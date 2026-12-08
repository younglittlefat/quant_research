# TS93-02 · cash_start_2022

Service run `5d9c238c2ec24f0da1f0c598b607b845`, archive `6724df1c2b0c2ea7bdb4639dac9d60b8da5c0a3f82a95919e049ff8c76012f26`.

**公式**　每 20 会话，在 M(3h)>0 的截面要求三个非重叠 h 会话涨幅全部严格为正，按 M(3h) 降序取一席。

Net return -30.2903%. Instrument PnL in CNY {'159855.SZ': -19080.417131999984, '159985.SZ': 12858.918515450016, '512690.SH': -5388.649807799988, '513360.SH': -460.2670903499914, '515220.SH': -9504.237106000008, '516110.SH': -8715.670093199977}.

Maximum drawdown -38.5047%. Calendar-year PnL in CNY {2022: -30290.322713899935}.

Mean exposure 74.4767%, filled orders 13, fees 299.48 CNY, slippage 2495.04 CNY.

Direct control TS93-02-control net return -31.1994%. Double-cost return -32.6314%. Delayed return -22.4820%.

Continuous-account diagnostics C1=flagged, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. 第 j 段涨幅为 ln[P(t−jh)/P(t−(j+1)h)]，j=0,1,2，须有 3h+1 个完整正价。直接对照去掉三段符号条件。共同总涨幅门在候选臂逻辑冗余，确保两臂排序及基本门完全一致。U16 为 TS90-03-control → TS91-03-control → 本项的中周期变体，TS92-04 继承过同一父规则。预期短暂单段暴涨的假领涨被过滤，代价是错过快速反转。记录被否决冠军、替补或现金、两臂毛利和净差；若过滤未带来 C3 以上净差则假设失败。与已暴露 3×40 只作描述参照，不能从本配对单独归因“缩短窗口”。

## 实际机制与账表

两臂在 13 个形成格中异选 7 格。异选区间候选、对照净损益分别为 -18255.68、-19785.75 元。全期候选相对毛利差 -216.20 元，节省的佣金和滑点 1125.32 元，实际净利差 909.12 元。候选年双边换手 13.134 倍，对照 17.127 倍。

否决对照冠军后 3 格空仓，4 格换为另一席。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
