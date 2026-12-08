# TS92-05 · cash_start_2020

Service run `546724b06601437da2962aa408d072a3`, archive `e2a55e9ee6c080422e212d7da5e704fe34754642f8a6c848c9b46d6dc3714bba`.

**公式**　每 20 会话，在 E(t) 且 M(120)>0、具备 W 日完整均线的截面按 M(120) 取一席；只在该席 P(t)>ΣP[t−W+1:t]/W 时持有，否则持币。 W=60 (Gate 1), lookback=120, C1 54/66.

Net return 65.9544%. Instrument PnL in CNY {'512290.SH': -17665.705473500017, '512480.SH': -12125.279144649952, '512690.SH': 17774.604597525078, '512760.SH': 58130.28585997503, '515700.SH': 19840.516626699995}.

Maximum drawdown -35.2568%. Calendar-year PnL in CNY {2020: 65954.42246605015}.

Mean exposure 91.1888%, filled orders 15, fees 586.54 CNY, slippage 4887.24 CNY.

Direct control TS92-05-control net return 81.4840%. Double-cost return 59.9802%. Delayed return 84.2642%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照去掉末步均线条件，保留同一完整掩码、领涨分数与候选冠军。先选后审；等于均线也持币，本格不递补。每格从头选，无格间止损。U16 为 TS91-01-control 的领涨框架变体，比父对照多共同长窗掩码；TS91-01 审的是冠军自身噪声尺度，TS91-03 才是全池广度开关。此处仅以该席价格相对自身长期均线的位置解释持币。记录否决格两臂实际仓位、对照上涨/下跌金额与 C8 等曝险效果。若挡掉的毛利为正、双成本/延迟发生倒挂或净优势只来自低曝险，分别削弱保护、可执行性或择时主张。[R91 原定义](../../../trend-r91-proposal-draft-20261208/proposal.md)
