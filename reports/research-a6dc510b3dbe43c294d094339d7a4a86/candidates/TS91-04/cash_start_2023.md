# TS91-04 · cash_start_2023

Service run `1a01609ae3614721959d78598d45b6e9`, archive `e98b4d86319cdcaa61ac5eeb048baa0ecc3e8e399b4d4e85d76f5cafcaf1ed0f`.

**公式**　每 5 会话，以 M(120)>ln(1.15) 的 ETF 按 M(120) 重选一席；若上次目标在本格五个收盘中从高点至本次收盘的跌幅达到 k 个事前日波动单位，本格清仓，下一格恢复常规入场。

Net return -12.1061%. Instrument PnL in CNY {'159632.SZ': -2988.7651079999314, '159869.SZ': -6399.234283224972, '159890.SZ': 1084.4479296000113, '159985.SZ': -8771.514130049964, '513110.SH': -2981.9651063999886, '513300.SH': 680.770713700033, '513360.SH': -3704.8972569000107, '515880.SH': -3728.275063449988, '516510.SH': 9256.740474800004, '516630.SH': 7342.553479799999, '516770.SH': -1895.943641724979}.

Maximum drawdown -40.1246%. Calendar-year PnL in CNY {2023: -12106.08199184979}.

Mean exposure 90.7529%, filled orders 36, fees 1115.39 CNY, slippage 9294.89 CNY.

Direct control TS91-04-control net return -15.4818%. Double-cost return -19.6328%. Delayed return 1.5743%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 两臂当前选席均需 121 个完整 P。对唯一旧目标 i，H=max P_i(t−4…t)，v 为截至 t−5 的 20 个日 r 总体标准差。仅当 i 仍在 E、止损窗口完整且 v>0 时，计算 D=ln[H/P_i(t)]/v。prior 为空或不具备止损条件时执行常规重选（旧目标已不合格则自然失席）。k=2.5，C1 为 2.25、2.75；D≥k 时直接返回空集，即便别的 ETF 合格也等到下一格。control 仅禁用这一清仓事件，同频重选。H 每格重置，只观测上次目标形成以后的收盘；prior 没有成交时点或跨格最高价，故这里检验的是**五会话区间**止损。盘中跌破再收复不会触发，跳空或停牌仍可能产生深亏。分别报告触发退出、执行受阻、下一格再入、触发区间的对照损益及两臂摩擦。若普通净差未越 C3 或延迟后倒挂，保护对可交易复利的解释失败。
