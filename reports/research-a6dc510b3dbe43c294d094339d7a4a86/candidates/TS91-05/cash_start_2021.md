# TS91-05 · cash_start_2021

Service run `e3bd0c7cd847419eaf3f5264b34920ff`, archive `1968232e318b106b2c3967adaf5041c34bae8210ea2b85ecebd1f71cb40a7393`.

**公式**　每 40 会话，在 M(h)>ln(1.15) 且 M(60)>0 的截面按 M(h)×R²(h) 降序取两席，无合格者持币。

Net return -4.7597%. Instrument PnL in CNY {'159824.SZ': -3949.5100703749977, '159857.SZ': -3275.8815654249993, '159863.SZ': -3897.997037549999, '159980.SZ': -2177.6662976249963, '512400.SH': 4207.939329999996, '512690.SH': -11442.766877149996, '512810.SH': 1473.370192800004, '515210.SH': 8090.275776500005, '515220.SH': 12351.195776150014, '515700.SH': -6336.786536949989, '516780.SH': 198.15456150000176}.

Maximum drawdown -29.9241%. Calendar-year PnL in CNY {2021: -4759.6727481249545}.

Mean exposure 99.4374%, filled orders 23, fees 292.89 CNY, slippage 2325.48 CNY.

Direct control TS91-05-control net return -11.7167%. Double-cost return -7.0639%. Delayed return -0.9959%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. x=0,…,h，y(x)=ln P(t−h+x)，以常数项和 x 作 OLS；R²=[Σ(x−均值x)(y−均值y)]²/[Σ(x−均值x)² Σ(y−均值y)²]。h=120，C1 取 108、132。两个分母均须正且 h+1 个价格有效。control 把 R² 权重置为 1，保留有效掩码、强入场门和同一截面的原始 M(h) 分数。拟合度自身不辨方向，方向由正端点及近段涨幅控制。强入场门是共有配置，收益差只检验截面排序。若两臂几乎同选则缺功效；若有分歧但普通差未越 C3，或任一压力倒挂，则否定路径平滑度提供可交易增量。列两臂所选路径的 R²、端点涨幅和持仓贡献，检查是否只集中于单一赢家。
