# TS91-05 · cash_start_2020

Service run `0ceebfd341534fb299888db6c6ec8b2b`, archive `bded5e9bbc1d373f3673f25eaac2ec7226f3c82cbebae12c5754ca036e78f339`.

**公式**　每 40 会话，在 M(h)>ln(1.15) 且 M(60)>0 的截面按 M(h)×R²(h) 降序取两席，无合格者持币。

Net return 117.5916%. Instrument PnL in CNY {'159806.SZ': 23828.826624, '159949.SZ': -707.5288001249937, '510630.SH': -5405.898345749998, '512170.SH': 8449.480748099992, '512290.SH': 23809.250158400006, '512330.SH': 6900.405400000014, '512690.SH': 28372.162100625, '512760.SH': 32344.869623300016}.

Maximum drawdown -29.8347%. Calendar-year PnL in CNY {2020: 117591.56750855004}.

Mean exposure 99.1008%, filled orders 17, fees 312.20 CNY, slippage 2495.13 CNY.

Direct control TS91-05-control net return 92.0447%. Double-cost return 114.0590%. Delayed return 107.5727%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. x=0,…,h，y(x)=ln P(t−h+x)，以常数项和 x 作 OLS；R²=[Σ(x−均值x)(y−均值y)]²/[Σ(x−均值x)² Σ(y−均值y)²]。h=120，C1 取 108、132。两个分母均须正且 h+1 个价格有效。control 把 R² 权重置为 1，保留有效掩码、强入场门和同一截面的原始 M(h) 分数。拟合度自身不辨方向，方向由正端点及近段涨幅控制。强入场门是共有配置，收益差只检验截面排序。若两臂几乎同选则缺功效；若有分歧但普通差未越 C3，或任一压力倒挂，则否定路径平滑度提供可交易增量。列两臂所选路径的 R²、端点涨幅和持仓贡献，检查是否只集中于单一赢家。
