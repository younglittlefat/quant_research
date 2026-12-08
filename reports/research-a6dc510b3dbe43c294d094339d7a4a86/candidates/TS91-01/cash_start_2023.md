# TS91-01 · cash_start_2023

Service run `1a01609ae3614721959d78598d45b6e9`, archive `e98b4d86319cdcaa61ac5eeb048baa0ecc3e8e399b4d4e85d76f5cafcaf1ed0f`.

**公式**　每 20 会话，在 M(120)>0 的有效截面按 M(120) 取一席，仅当该席 Z=M(120)/(σ(120)√120)>z 才持有，未达则整格持币。

Net return 3.4570%. Instrument PnL in CNY {'159869.SZ': 3456.9797690750092}.

Maximum drawdown -20.5152%. Calendar-year PnL in CNY {2023: 3456.9797690750092}.

Mean exposure 24.2135%, filled orders 2, fees 59.47 CNY, slippage 495.65 CNY.

Direct control TS91-01-control net return -8.7304%. Double-cost return 2.9613%. Delayed return 3.5295%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 两臂需完整 121 个 P、σ>0。z=2，C1 取 1.8、2.2。control 仅跳过 Z 审查；选出第一名后不递补。这避免在大量 ETF 中逐个寻找碰巧过线的次名。Z 是描述性信噪尺度，序列相关与截面选择使其不具常规显著性解释。记录被否决网格数、被挡截面的对照毛损益、持币时长和 C8 等曝险差。若未实质降低曝险，或错过上涨致连续净差未越 C3，则否定“此门槛保住复利”的主张。
