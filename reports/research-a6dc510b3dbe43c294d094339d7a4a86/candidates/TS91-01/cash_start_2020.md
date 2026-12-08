# TS91-01 · cash_start_2020

Service run `0ceebfd341534fb299888db6c6ec8b2b`, archive `bded5e9bbc1d373f3673f25eaac2ec7226f3c82cbebae12c5754ca036e78f339`.

**公式**　每 20 会话，在 M(120)>0 的有效截面按 M(120) 取一席，仅当该席 Z=M(120)/(σ(120)√120)>z 才持有，未达则整格持币。

Net return -0.8229%. Instrument PnL in CNY {'512290.SH': -12558.980529900015, '512690.SH': 7977.885381375026, '512760.SH': 3758.218044350011}.

Maximum drawdown -37.8563%. Calendar-year PnL in CNY {2020: -822.8771041749776}.

Mean exposure 40.9922%, filled orders 6, fees 176.14 CNY, slippage 1467.84 CNY.

Direct control TS91-01-control net return 81.4840%. Double-cost return -2.2333%. Delayed return -1.5225%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 两臂需完整 121 个 P、σ>0。z=2，C1 取 1.8、2.2。control 仅跳过 Z 审查；选出第一名后不递补。这避免在大量 ETF 中逐个寻找碰巧过线的次名。Z 是描述性信噪尺度，序列相关与截面选择使其不具常规显著性解释。记录被否决网格数、被挡截面的对照毛损益、持币时长和 C8 等曝险差。若未实质降低曝险，或错过上涨致连续净差未越 C3，则否定“此门槛保住复利”的主张。
