# TS91-05 · cash_start_2023

Service run `1a01609ae3614721959d78598d45b6e9`, archive `e98b4d86319cdcaa61ac5eeb048baa0ecc3e8e399b4d4e85d76f5cafcaf1ed0f`.

**公式**　每 40 会话，在 M(h)>ln(1.15) 且 M(60)>0 的截面按 M(h)×R²(h) 降序取两席，无合格者持币。

Net return -18.7607%. Instrument PnL in CNY {'159632.SZ': -790.6819223749883, '159869.SZ': -11365.57024364999, '159890.SZ': 8785.609381850003, '159985.SZ': -6635.505019674992, '513360.SH': 296.95436057500046, '516620.SH': -9051.48889855}.

Maximum drawdown -30.7660%. Calendar-year PnL in CNY {2023: -18760.682341824966}.

Mean exposure 99.0746%, filled orders 17, fees 237.70 CNY, slippage 1909.88 CNY.

Direct control TS91-05-control net return -21.6457%. Double-cost return -20.3715%. Delayed return -19.4840%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. x=0,…,h，y(x)=ln P(t−h+x)，以常数项和 x 作 OLS；R²=[Σ(x−均值x)(y−均值y)]²/[Σ(x−均值x)² Σ(y−均值y)²]。h=120，C1 取 108、132。两个分母均须正且 h+1 个价格有效。control 把 R² 权重置为 1，保留有效掩码、强入场门和同一截面的原始 M(h) 分数。拟合度自身不辨方向，方向由正端点及近段涨幅控制。强入场门是共有配置，收益差只检验截面排序。若两臂几乎同选则缺功效；若有分歧但普通差未越 C3，或任一压力倒挂，则否定路径平滑度提供可交易增量。列两臂所选路径的 R²、端点涨幅和持仓贡献，检查是否只集中于单一赢家。
