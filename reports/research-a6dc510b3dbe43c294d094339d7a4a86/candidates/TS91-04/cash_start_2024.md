# TS91-04 · cash_start_2024

Service run `97a8ddfc740b446bae6d67fe6a580b17`, archive `33c6f7efaa09425db55e246dcf1887caf95f45d92aaad526841e59b18dff2c6f`.

**公式**　每 5 会话，以 M(120)>ln(1.15) 的 ETF 按 M(120) 重选一席；若上次目标在本格五个收盘中从高点至本次收盘的跌幅达到 k 个事前日波动单位，本格清仓，下一格恢复常规入场。

Net return -23.2300%. Instrument PnL in CNY {'159509.SZ': 5088.800448900019, '159562.SZ': -7035.698946499966, '159851.SZ': 4664.586276000004, '513090.SH': 10774.655780000012, '513520.SH': 0.0, '513730.SH': 104.87610787502194, '513750.SH': 0.0, '515220.SH': -6970.091462949995, '516860.SH': -23623.282443474956, '517520.SH': -6233.7970437749755}.

Maximum drawdown -30.0227%. Calendar-year PnL in CNY {2024: -23229.951283924835}.

Mean exposure 60.0600%, filled orders 29, fees 774.24 CNY, slippage 6451.41 CNY.

Direct control TS91-04-control net return -10.6630%. Double-cost return -28.6286%. Delayed return -16.0139%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 两臂当前选席均需 121 个完整 P。对唯一旧目标 i，H=max P_i(t−4…t)，v 为截至 t−5 的 20 个日 r 总体标准差。仅当 i 仍在 E、止损窗口完整且 v>0 时，计算 D=ln[H/P_i(t)]/v。prior 为空或不具备止损条件时执行常规重选（旧目标已不合格则自然失席）。k=2.5，C1 为 2.25、2.75；D≥k 时直接返回空集，即便别的 ETF 合格也等到下一格。control 仅禁用这一清仓事件，同频重选。H 每格重置，只观测上次目标形成以后的收盘；prior 没有成交时点或跨格最高价，故这里检验的是**五会话区间**止损。盘中跌破再收复不会触发，跳空或停牌仍可能产生深亏。分别报告触发退出、执行受阻、下一格再入、触发区间的对照损益及两臂摩擦。若普通净差未越 C3 或延迟后倒挂，保护对可交易复利的解释失败。
