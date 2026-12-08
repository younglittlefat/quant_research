# TS91-04 · cash_start_2025

Service run `890b52cf2c4443ea99b98a285cedac39`, archive `ba5846f233e84fe9ca2a7ebbfd5f569ca71d3ba52bedc8a7de4b1fa54fe02f2a`.

**公式**　每 5 会话，以 M(120)>ln(1.15) 的 ETF 按 M(120) 重选一席；若上次目标在本格五个收盘中从高点至本次收盘的跌幅达到 k 个事前日波动单位，本格清仓，下一格恢复常规入场。

Net return 36.8594%. Instrument PnL in CNY {'159570.SZ': 24568.99507650005, '159851.SZ': 420.3438111250234, '515880.SH': 21640.403379000003, '516860.SH': -1095.9902491999737, '518600.SH': -4657.67688329999, '518660.SH': -3876.9511994499853, '520700.SH': 8568.745081050027, '588200.SH': -8915.609088749987, '588290.SH': 207.171013699995}.

Maximum drawdown -33.7272%. Calendar-year PnL in CNY {2025: 36859.43094067516}.

Mean exposure 87.1401%, filled orders 31, fees 957.22 CNY, slippage 7976.25 CNY.

Direct control TS91-04-control net return 53.5077%. Double-cost return 26.6079%. Delayed return 48.3426%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 两臂当前选席均需 121 个完整 P。对唯一旧目标 i，H=max P_i(t−4…t)，v 为截至 t−5 的 20 个日 r 总体标准差。仅当 i 仍在 E、止损窗口完整且 v>0 时，计算 D=ln[H/P_i(t)]/v。prior 为空或不具备止损条件时执行常规重选（旧目标已不合格则自然失席）。k=2.5，C1 为 2.25、2.75；D≥k 时直接返回空集，即便别的 ETF 合格也等到下一格。control 仅禁用这一清仓事件，同频重选。H 每格重置，只观测上次目标形成以后的收盘；prior 没有成交时点或跨格最高价，故这里检验的是**五会话区间**止损。盘中跌破再收复不会触发，跳空或停牌仍可能产生深亏。分别报告触发退出、执行受阻、下一格再入、触发区间的对照损益及两臂摩擦。若普通净差未越 C3 或延迟后倒挂，保护对可交易复利的解释失败。
