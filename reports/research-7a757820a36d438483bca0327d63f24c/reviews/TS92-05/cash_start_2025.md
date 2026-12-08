# TS92-05 · cash_start_2025

Service run `ca3cb6cb99c4478193719dab00309ade`, archive `0c14274d23c101e716a188bf67e4e64668c80126fb2b2d35684b851fe175dd6a`.

**公式**　每 20 会话，在 E(t) 且 M(120)>0、具备 W 日完整均线的截面按 M(120) 取一席；只在该席 P(t)>ΣP[t−W+1:t]/W 时持有，否则持币。 W=60 (Gate 1), lookback=120, C1 54/66.

Net return 37.7269%. Instrument PnL in CNY {'159570.SZ': 7800.864230250024, '515880.SH': 21802.874737874998, '516860.SH': -18409.095825749973, '518660.SH': -1949.0853768749948, '518850.SH': 6921.351145799998, '520700.SH': 21559.948891075008}.

Maximum drawdown -24.4959%. Calendar-year PnL in CNY {2025: 37726.85780237506}.

Mean exposure 91.1905%, filled orders 11, fees 309.24 CNY, slippage 2576.40 CNY.

Direct control TS92-05-control net return 53.7986%. Double-cost return 33.9946%. Delayed return 28.0757%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照去掉末步均线条件，保留同一完整掩码、领涨分数与候选冠军。先选后审；等于均线也持币，本格不递补。每格从头选，无格间止损。U16 为 TS91-01-control 的领涨框架变体，比父对照多共同长窗掩码；TS91-01 审的是冠军自身噪声尺度，TS91-03 才是全池广度开关。此处仅以该席价格相对自身长期均线的位置解释持币。记录否决格两臂实际仓位、对照上涨/下跌金额与 C8 等曝险效果。若挡掉的毛利为正、双成本/延迟发生倒挂或净优势只来自低曝险，分别削弱保护、可执行性或择时主张。[R91 原定义](../../../trend-r91-proposal-draft-20261208/proposal.md)
