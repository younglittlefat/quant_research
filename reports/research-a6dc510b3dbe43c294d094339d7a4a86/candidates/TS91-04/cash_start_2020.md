# TS91-04 · cash_start_2020

Service run `0ceebfd341534fb299888db6c6ec8b2b`, archive `bded5e9bbc1d373f3673f25eaac2ec7226f3c82cbebae12c5754ca036e78f339`.

**公式**　每 5 会话，以 M(120)>ln(1.15) 的 ETF 按 M(120) 重选一席；若上次目标在本格五个收盘中从高点至本次收盘的跌幅达到 k 个事前日波动单位，本格清仓，下一格恢复常规入场。

Net return 93.5135%. Instrument PnL in CNY {'512290.SH': 1180.3844001250527, '512480.SH': -23918.25238774992, '512690.SH': 47917.11424147508, '512760.SH': 62067.97546407517, '515700.SH': 6266.233712200023}.

Maximum drawdown -30.7629%. Calendar-year PnL in CNY {2020: 93513.4554301254}.

Mean exposure 91.2335%, filled orders 33, fees 1362.82 CNY, slippage 11356.32 CNY.

Direct control TS91-04-control net return 88.3216%. Double-cost return 78.3198%. Delayed return 102.4369%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 两臂当前选席均需 121 个完整 P。对唯一旧目标 i，H=max P_i(t−4…t)，v 为截至 t−5 的 20 个日 r 总体标准差。仅当 i 仍在 E、止损窗口完整且 v>0 时，计算 D=ln[H/P_i(t)]/v。prior 为空或不具备止损条件时执行常规重选（旧目标已不合格则自然失席）。k=2.5，C1 为 2.25、2.75；D≥k 时直接返回空集，即便别的 ETF 合格也等到下一格。control 仅禁用这一清仓事件，同频重选。H 每格重置，只观测上次目标形成以后的收盘；prior 没有成交时点或跨格最高价，故这里检验的是**五会话区间**止损。盘中跌破再收复不会触发，跳空或停牌仍可能产生深亏。分别报告触发退出、执行受阻、下一格再入、触发区间的对照损益及两臂摩擦。若普通净差未越 C3 或延迟后倒挂，保护对可交易复利的解释失败。
