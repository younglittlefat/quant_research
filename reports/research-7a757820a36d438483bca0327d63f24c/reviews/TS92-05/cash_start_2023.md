# TS92-05 · cash_start_2023

Service run `e11a7049a3554850a91c91a63fdd0723`, archive `4595c5e29f6d4c9b8168be4767a3d319b774d09e7d66ddfeb16aafbc12e7dabd`.

**公式**　每 20 会话，在 E(t) 且 M(120)>0、具备 W 日完整均线的截面按 M(120) 取一席；只在该席 P(t)>ΣP[t−W+1:t]/W 时持有，否则持币。 W=60 (Gate 1), lookback=120, C1 54/66.

Net return 14.4560%. Instrument PnL in CNY {'159869.SZ': 4379.449932025016, '159981.SZ': -598.3973977499785, '159985.SZ': -4998.127005199955, '513360.SH': -1077.9570332999974, '515880.SH': -8356.251350999977, '516510.SH': 25107.250896000023}.

Maximum drawdown -30.7013%. Calendar-year PnL in CNY {2023: 14455.968040775133}.

Mean exposure 74.5725%, filled orders 13, fees 438.36 CNY, slippage 3652.38 CNY.

Direct control TS92-05-control net return -8.7304%. Double-cost return 10.7934%. Delayed return 18.0516%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照去掉末步均线条件，保留同一完整掩码、领涨分数与候选冠军。先选后审；等于均线也持币，本格不递补。每格从头选，无格间止损。U16 为 TS91-01-control 的领涨框架变体，比父对照多共同长窗掩码；TS91-01 审的是冠军自身噪声尺度，TS91-03 才是全池广度开关。此处仅以该席价格相对自身长期均线的位置解释持币。记录否决格两臂实际仓位、对照上涨/下跌金额与 C8 等曝险效果。若挡掉的毛利为正、双成本/延迟发生倒挂或净优势只来自低曝险，分别削弱保护、可执行性或择时主张。[R91 原定义](../../../trend-r91-proposal-draft-20261208/proposal.md)
