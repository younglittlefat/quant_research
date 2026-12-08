# TS91-04 · cash_start_2021

Service run `e3bd0c7cd847419eaf3f5264b34920ff`, archive `1968232e318b106b2c3967adaf5041c34bae8210ea2b85ecebd1f71cb40a7393`.

**公式**　每 5 会话，以 M(120)>ln(1.15) 的 ETF 按 M(120) 重选一席；若上次目标在本格五个收盘中从高点至本次收盘的跌幅达到 k 个事前日波动单位，本格清仓，下一格恢复常规入场。

Net return -51.7984%. Instrument PnL in CNY {'159813.SZ': 2434.8455286750104, '159824.SZ': -5695.944680999989, '159857.SZ': -6042.013997074984, '159863.SZ': -4971.051856749982, '159967.SZ': 511.31122857505034, '159981.SZ': -11072.352868499995, '512400.SH': 6892.330954599996, '512690.SH': -12810.281019549979, '515210.SH': -3055.47554059998, '515220.SH': -14604.720761574985, '515700.SH': -580.6721957749487, '516150.SH': -3007.307072174996, '516780.SH': 202.97290950000524}.

Maximum drawdown -54.9499%. Calendar-year PnL in CNY {2021: -51798.35937164978}.

Mean exposure 86.8563%, filled orders 49, fees 1134.40 CNY, slippage 9452.76 CNY.

Direct control TS91-04-control net return -53.5080%. Double-cost return -57.4007%. Delayed return -26.1874%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 两臂当前选席均需 121 个完整 P。对唯一旧目标 i，H=max P_i(t−4…t)，v 为截至 t−5 的 20 个日 r 总体标准差。仅当 i 仍在 E、止损窗口完整且 v>0 时，计算 D=ln[H/P_i(t)]/v。prior 为空或不具备止损条件时执行常规重选（旧目标已不合格则自然失席）。k=2.5，C1 为 2.25、2.75；D≥k 时直接返回空集，即便别的 ETF 合格也等到下一格。control 仅禁用这一清仓事件，同频重选。H 每格重置，只观测上次目标形成以后的收盘；prior 没有成交时点或跨格最高价，故这里检验的是**五会话区间**止损。盘中跌破再收复不会触发，跳空或停牌仍可能产生深亏。分别报告触发退出、执行受阻、下一格再入、触发区间的对照损益及两臂摩擦。若普通净差未越 C3 或延迟后倒挂，保护对可交易复利的解释失败。
