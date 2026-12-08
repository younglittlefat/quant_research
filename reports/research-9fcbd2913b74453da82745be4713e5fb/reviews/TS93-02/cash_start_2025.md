# TS93-02 · cash_start_2025

Service run `a4825d1daa854690b138b700dc5e5625`, archive `9d30bb9fb7c5bb51214d17ccc15b49dd713f01e06ac20bf832aa0102dc137338`.

**公式**　每 20 会话，在 M(3h)>0 的截面要求三个非重叠 h 会话涨幅全部严格为正，按 M(3h) 降序取一席。

Net return 2.5182%. Instrument PnL in CNY {'159206.SZ': 6397.664063550012, '159502.SZ': 774.6520960500272, '159513.SZ': -10880.260885200001, '159529.SZ': 0.0, '159570.SZ': 6080.673656400017, '513160.SH': -21666.31964122499, '513310.SH': 0.0, '513780.SH': 4322.239770800023, '515880.SH': 5241.758560149996, '520500.SH': 0.0, '520700.SH': 12247.818160200015}.

Maximum drawdown -33.3276%. Calendar-year PnL in CNY {2025: 2518.225780725101}.

Mean exposure 66.4310%, filled orders 15, fees 386.92 CNY, slippage 3223.75 CNY.

Direct control TS93-02-control net return 15.0459%. Double-cost return -1.2625%. Delayed return 23.0550%.

Continuous-account diagnostics C1=flagged, C2=flagged, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=observed, C9=observed, C10=observed. 第 j 段涨幅为 ln[P(t−jh)/P(t−(j+1)h)]，j=0,1,2，须有 3h+1 个完整正价。直接对照去掉三段符号条件。共同总涨幅门在候选臂逻辑冗余，确保两臂排序及基本门完全一致。U16 为 TS90-03-control → TS91-03-control → 本项的中周期变体，TS92-04 继承过同一父规则。预期短暂单段暴涨的假领涨被过滤，代价是错过快速反转。记录被否决冠军、替补或现金、两臂毛利和净差；若过滤未带来 C3 以上净差则假设失败。与已暴露 3×40 只作描述参照，不能从本配对单独归因“缩短窗口”。

## 实际机制与账表

两臂在 13 个形成格中异选 1 格。异选区间候选、对照净损益分别为 -10631.50、0.00 元。全期候选相对毛利差 -12379.00 元，节省的佣金和滑点 -148.69 元，实际净利差 -12527.69 元。候选年双边换手 14.960 倍，对照 12.969 倍。

否决对照冠军后 0 格空仓，1 格换为另一席。

同期实盘、被动账户、压力情景及连续全段体检见[总报告](../../README.md)。
