# TS91-05 · cash_start_2022

Service run `8de42a5773584a7899acee6ad2cb4827`, archive `d9dd1481a629abb248e2301c2433adb5cf4d6469aeecbf0f3d7e6496f2935545`.

**公式**　每 40 会话，在 M(h)>ln(1.15) 且 M(60)>0 的截面按 M(h)×R²(h) 降序取两席，无合格者持币。

Net return -22.0200%. Instrument PnL in CNY {'159930.SZ': -2659.925692199996, '159980.SZ': -5139.220983049997, '159985.SZ': 1529.8532526750132, '512810.SH': -9737.900714499992, '513360.SH': 6612.9976970000025, '515220.SH': 3824.7549931500216, '516670.SH': -3096.3468081, '516770.SH': -13354.221033999995}.

Maximum drawdown -36.7635%. Calendar-year PnL in CNY {2022: -22020.009289024943}.

Mean exposure 99.2381%, filled orders 17, fees 223.72 CNY, slippage 1824.29 CNY.

Direct control TS91-05-control net return -21.6765%. Double-cost return -23.9230%. Delayed return -14.8642%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. x=0,…,h，y(x)=ln P(t−h+x)，以常数项和 x 作 OLS；R²=[Σ(x−均值x)(y−均值y)]²/[Σ(x−均值x)² Σ(y−均值y)²]。h=120，C1 取 108、132。两个分母均须正且 h+1 个价格有效。control 把 R² 权重置为 1，保留有效掩码、强入场门和同一截面的原始 M(h) 分数。拟合度自身不辨方向，方向由正端点及近段涨幅控制。强入场门是共有配置，收益差只检验截面排序。若两臂几乎同选则缺功效；若有分歧但普通差未越 C3，或任一压力倒挂，则否定路径平滑度提供可交易增量。列两臂所选路径的 R²、端点涨幅和持仓贡献，检查是否只集中于单一赢家。
