# TS91-05 · cash_start_2025

Service run `890b52cf2c4443ea99b98a285cedac39`, archive `ba5846f233e84fe9ca2a7ebbfd5f569ca71d3ba52bedc8a7de4b1fa54fe02f2a`.

**公式**　每 40 会话，在 M(h)>ln(1.15) 且 M(60)>0 的截面按 M(h)×R²(h) 降序取两席，无合格者持币。

Net return 23.7327%. Instrument PnL in CNY {'159567.SZ': 10088.788911600006, '159770.SZ': -6942.197822174985, '159851.SZ': 7525.239949500003, '513090.SH': 6402.5635856000135, '513150.SH': -142.48889987499706, '513160.SH': -9117.07081792499, '513310.SH': 0.0, '515880.SH': 10233.075091375003, '517520.SH': 7430.3882297750115, '518660.SH': -1212.954310399996, '520700.SH': -4298.587596624995, '561330.SH': 3765.9783458500037}.

Maximum drawdown -27.8449%. Calendar-year PnL in CNY {2025: 23732.73466670008}.

Mean exposure 91.1592%, filled orders 22, fees 325.78 CNY, slippage 2649.79 CNY.

Direct control TS91-05-control net return 25.5698%. Double-cost return 20.7181%. Delayed return 28.1952%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. x=0,…,h，y(x)=ln P(t−h+x)，以常数项和 x 作 OLS；R²=[Σ(x−均值x)(y−均值y)]²/[Σ(x−均值x)² Σ(y−均值y)²]。h=120，C1 取 108、132。两个分母均须正且 h+1 个价格有效。control 把 R² 权重置为 1，保留有效掩码、强入场门和同一截面的原始 M(h) 分数。拟合度自身不辨方向，方向由正端点及近段涨幅控制。强入场门是共有配置，收益差只检验截面排序。若两臂几乎同选则缺功效；若有分歧但普通差未越 C3，或任一压力倒挂，则否定路径平滑度提供可交易增量。列两臂所选路径的 R²、端点涨幅和持仓贡献，检查是否只集中于单一赢家。
