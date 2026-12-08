# TS91-05 · cash_start_2024

Service run `97a8ddfc740b446bae6d67fe6a580b17`, archive `33c6f7efaa09425db55e246dcf1887caf95f45d92aaad526841e59b18dff2c6f`.

**公式**　每 40 会话，在 M(h)>ln(1.15) 且 M(60)>0 的截面按 M(h)×R²(h) 降序取两席，无合格者持币。

Net return 0.1934%. Instrument PnL in CNY {'159509.SZ': 6751.933677300001, '159519.SZ': -3867.865266299995, '159851.SZ': -3104.845616000003, '159930.SZ': 582.6372378750076, '512070.SH': 17.19870425000539, '513090.SH': -1483.8159677249992, '513520.SH': -4814.968610550008, '513730.SH': 6113.137963650003}.

Maximum drawdown -18.6552%. Calendar-year PnL in CNY {2024: 193.41212250001263}.

Mean exposure 74.5396%, filled orders 15, fees 211.90 CNY, slippage 1733.29 CNY.

Direct control TS91-05-control net return -0.4977%. Double-cost return -1.4909%. Delayed return 1.9808%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. x=0,…,h，y(x)=ln P(t−h+x)，以常数项和 x 作 OLS；R²=[Σ(x−均值x)(y−均值y)]²/[Σ(x−均值x)² Σ(y−均值y)²]。h=120，C1 取 108、132。两个分母均须正且 h+1 个价格有效。control 把 R² 权重置为 1，保留有效掩码、强入场门和同一截面的原始 M(h) 分数。拟合度自身不辨方向，方向由正端点及近段涨幅控制。强入场门是共有配置，收益差只检验截面排序。若两臂几乎同选则缺功效；若有分歧但普通差未越 C3，或任一压力倒挂，则否定路径平滑度提供可交易增量。列两臂所选路径的 R²、端点涨幅和持仓贡献，检查是否只集中于单一赢家。
