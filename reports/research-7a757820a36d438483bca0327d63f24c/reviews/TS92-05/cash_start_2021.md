# TS92-05 · cash_start_2021

Service run `41020dd5578240219f5c6526c2a66aaa`, archive `710d3e8bac50999aea1a33f81fb63d0f923d4100dcaed0dff88c1ee557239c12`.

**公式**　每 20 会话，在 E(t) 且 M(120)>0、具备 W 日完整均线的截面按 M(120) 取一席；只在该席 P(t)>ΣP[t−W+1:t]/W 时持有，否则持币。 W=60 (Gate 1), lookback=120, C1 54/66.

Net return -28.5548%. Instrument PnL in CNY {'159813.SZ': 10910.847768449994, '159824.SZ': 3966.6523512000076, '159857.SZ': -13245.701699999987, '159863.SZ': -5879.8069792, '512690.SH': -4829.384972999974, '515220.SH': -13346.460139599983, '515700.SH': -6431.521718999982, '516780.SH': 300.5444565000105}.

Maximum drawdown -33.9327%. Calendar-year PnL in CNY {2021: -28554.830934649915}.

Mean exposure 82.9765%, filled orders 19, fees 491.38 CNY, slippage 4094.25 CNY.

Direct control TS92-05-control net return -24.6521%. Double-cost return -31.9402%. Delayed return -33.4559%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照去掉末步均线条件，保留同一完整掩码、领涨分数与候选冠军。先选后审；等于均线也持币，本格不递补。每格从头选，无格间止损。U16 为 TS91-01-control 的领涨框架变体，比父对照多共同长窗掩码；TS91-01 审的是冠军自身噪声尺度，TS91-03 才是全池广度开关。此处仅以该席价格相对自身长期均线的位置解释持币。记录否决格两臂实际仓位、对照上涨/下跌金额与 C8 等曝险效果。若挡掉的毛利为正、双成本/延迟发生倒挂或净优势只来自低曝险，分别削弱保护、可执行性或择时主张。[R91 原定义](../../../trend-r91-proposal-draft-20261208/proposal.md)
