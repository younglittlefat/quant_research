# TS92-05 · cash_start_2024

Service run `5d4497094b4548c1a1b75ccacf30fe4e`, archive `733bb49661e2c092dc0ef627f252bdd373e15688d71540d0504cd088d4125f09`.

**公式**　每 20 会话，在 E(t) 且 M(120)>0、具备 W 日完整均线的截面按 M(120) 取一席；只在该席 P(t)>ΣP[t−W+1:t]/W 时持有，否则持币。 W=60 (Gate 1), lookback=120, C1 54/66.

Net return -9.1198%. Instrument PnL in CNY {'159509.SZ': 0.0, '159851.SZ': -5934.3790353749855, '513090.SH': 818.9800410750158, '513520.SH': 0.0, '513730.SH': 1196.4306798500174, '513750.SH': 0.0, '515220.SH': 106.49649920002321, '516860.SH': -5307.351034050001}.

Maximum drawdown -20.9058%. Calendar-year PnL in CNY {2024: -9119.822849299926}.

Mean exposure 33.4176%, filled orders 9, fees 269.42 CNY, slippage 2244.60 CNY.

Direct control TS92-05-control net return -15.3592%. Double-cost return -11.1435%. Delayed return -8.6306%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照去掉末步均线条件，保留同一完整掩码、领涨分数与候选冠军。先选后审；等于均线也持币，本格不递补。每格从头选，无格间止损。U16 为 TS91-01-control 的领涨框架变体，比父对照多共同长窗掩码；TS91-01 审的是冠军自身噪声尺度，TS91-03 才是全池广度开关。此处仅以该席价格相对自身长期均线的位置解释持币。记录否决格两臂实际仓位、对照上涨/下跌金额与 C8 等曝险效果。若挡掉的毛利为正、双成本/延迟发生倒挂或净优势只来自低曝险，分别削弱保护、可执行性或择时主张。[R91 原定义](../../../trend-r91-proposal-draft-20261208/proposal.md)
