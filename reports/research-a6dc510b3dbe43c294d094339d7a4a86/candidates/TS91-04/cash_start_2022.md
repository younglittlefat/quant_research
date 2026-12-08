# TS91-04 · cash_start_2022

Service run `8de42a5773584a7899acee6ad2cb4827`, archive `d9dd1481a629abb248e2301c2433adb5cf4d6469aeecbf0f3d7e6496f2935545`.

**公式**　每 5 会话，以 M(120)>ln(1.15) 的 ETF 按 M(120) 重选一席；若上次目标在本格五个收盘中从高点至本次收盘的跌幅达到 k 个事前日波动单位，本格清仓，下一格恢复常规入场。

Net return -18.9624%. Instrument PnL in CNY {'159766.SZ': -3876.3771509750195, '159863.SZ': 1194.8880482000106, '159864.SZ': 2550.780203475036, '159865.SZ': -5655.371105999998, '159930.SZ': -2745.514427774977, '159981.SZ': -4565.50581497498, '159985.SZ': -2945.3031390999618, '513360.SH': 15564.115660800022, '515220.SH': -9873.310812749987, '516780.SH': -4836.148817499976, '516970.SH': -3774.6164013249922}.

Maximum drawdown -37.1337%. Calendar-year PnL in CNY {2022: -18962.363757924828}.

Mean exposure 86.4093%, filled orders 38, fees 871.99 CNY, slippage 7266.48 CNY.

Direct control TS91-04-control net return -36.5587%. Double-cost return -26.3471%. Delayed return -14.0305%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 两臂当前选席均需 121 个完整 P。对唯一旧目标 i，H=max P_i(t−4…t)，v 为截至 t−5 的 20 个日 r 总体标准差。仅当 i 仍在 E、止损窗口完整且 v>0 时，计算 D=ln[H/P_i(t)]/v。prior 为空或不具备止损条件时执行常规重选（旧目标已不合格则自然失席）。k=2.5，C1 为 2.25、2.75；D≥k 时直接返回空集，即便别的 ETF 合格也等到下一格。control 仅禁用这一清仓事件，同频重选。H 每格重置，只观测上次目标形成以后的收盘；prior 没有成交时点或跨格最高价，故这里检验的是**五会话区间**止损。盘中跌破再收复不会触发，跳空或停牌仍可能产生深亏。分别报告触发退出、执行受阻、下一格再入、触发区间的对照损益及两臂摩擦。若普通净差未越 C3 或延迟后倒挂，保护对可交易复利的解释失败。
