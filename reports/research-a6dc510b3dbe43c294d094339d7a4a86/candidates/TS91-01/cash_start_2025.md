# TS91-01 · cash_start_2025

Service run `890b52cf2c4443ea99b98a285cedac39`, archive `ba5846f233e84fe9ca2a7ebbfd5f569ca71d3ba52bedc8a7de4b1fa54fe02f2a`.

**公式**　每 20 会话，在 M(120)>0 的有效截面按 M(120) 取一席，仅当该席 Z=M(120)/(σ(120)√120)>z 才持有，未达则整格持币。

Net return 34.9760%. Instrument PnL in CNY {'515880.SH': 21363.890682750003, '518850.SH': 8518.586025600005, '520700.SH': 5093.5272426500105}.

Maximum drawdown -18.3338%. Calendar-year PnL in CNY {2025: 34976.00395100002}.

Mean exposure 50.0925%, filled orders 5, fees 162.49 CNY, slippage 1353.50 CNY.

Direct control TS91-01-control net return 53.7986%. Double-cost return 33.3115%. Delayed return 30.2842%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 两臂需完整 121 个 P、σ>0。z=2，C1 取 1.8、2.2。control 仅跳过 Z 审查；选出第一名后不递补。这避免在大量 ETF 中逐个寻找碰巧过线的次名。Z 是描述性信噪尺度，序列相关与截面选择使其不具常规显著性解释。记录被否决网格数、被挡截面的对照毛损益、持币时长和 C8 等曝险差。若未实质降低曝险，或错过上涨致连续净差未越 C3，则否定“此门槛保住复利”的主张。
