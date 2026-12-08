# TS91-01 · cash_start_2026

Service run `c2e1f5416aca4a1bbe6bcfe02cd2de19`, archive `7742155a243e27fcd0ef6de434739e6267ee5eb695c8d1bd61a8556e5190099f`.

**公式**　每 20 会话，在 M(120)>0 的有效截面按 M(120) 取一席，仅当该席 Z=M(120)/(σ(120)√120)>z 才持有，未达则整格持币。

Net return -20.9939%. Instrument PnL in CNY {'513310.SH': 0.0, '515880.SH': 12954.872240100014, '589020.SH': -33948.76005937498}.

Maximum drawdown -40.5215%. Calendar-year PnL in CNY {2026: -20993.887819274973}.

Mean exposure 35.4907%, filled orders 4, fees 120.89 CNY, slippage 1007.30 CNY.

Direct control TS91-01-control net return -14.9526%. Double-cost return -21.7258%. Delayed return -19.0133%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 两臂需完整 121 个 P、σ>0。z=2，C1 取 1.8、2.2。control 仅跳过 Z 审查；选出第一名后不递补。这避免在大量 ETF 中逐个寻找碰巧过线的次名。Z 是描述性信噪尺度，序列相关与截面选择使其不具常规显著性解释。记录被否决网格数、被挡截面的对照毛损益、持币时长和 C8 等曝险差。若未实质降低曝险，或错过上涨致连续净差未越 C3，则否定“此门槛保住复利”的主张。
