# TS91-01 · cash_start_2021

Service run `e3bd0c7cd847419eaf3f5264b34920ff`, archive `1968232e318b106b2c3967adaf5041c34bae8210ea2b85ecebd1f71cb40a7393`.

**公式**　每 20 会话，在 M(120)>0 的有效截面按 M(120) 取一席，仅当该席 Z=M(120)/(σ(120)√120)>z 才持有，未达则整格持币。

Net return -19.2911%. Instrument PnL in CNY {'159857.SZ': -12537.598149999998, '159863.SZ': -1924.087680287491, '512690.SH': -4829.384972999974}.

Maximum drawdown -23.9375%. Calendar-year PnL in CNY {2021: -19291.070803287465}.

Mean exposure 24.6671%, filled orders 6, fees 160.73 CNY, slippage 1339.29 CNY.

Direct control TS91-01-control net return -24.6521%. Double-cost return -20.4786%. Delayed return -18.9951%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 两臂需完整 121 个 P、σ>0。z=2，C1 取 1.8、2.2。control 仅跳过 Z 审查；选出第一名后不递补。这避免在大量 ETF 中逐个寻找碰巧过线的次名。Z 是描述性信噪尺度，序列相关与截面选择使其不具常规显著性解释。记录被否决网格数、被挡截面的对照毛损益、持币时长和 C8 等曝险差。若未实质降低曝险，或错过上涨致连续净差未越 C3，则否定“此门槛保住复利”的主张。
