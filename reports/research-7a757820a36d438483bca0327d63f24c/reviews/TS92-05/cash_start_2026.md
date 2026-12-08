# TS92-05 · cash_start_2026

Service run `7aff3f52390d49e6a4d97ec22b736247`, archive `ed1c8e6b92c7cc2c9469d3092f85330b797a3b37b0c8d9196a1171ad4a29e4bc`.

**公式**　每 20 会话，在 E(t) 且 M(120)>0、具备 W 日完整均线的截面按 M(120) 取一席；只在该席 P(t)>ΣP[t−W+1:t]/W 时持有，否则持币。 W=60 (Gate 1), lookback=120, C1 54/66.

Net return 11.4560%. Instrument PnL in CNY {'513290.SH': 8345.96326830002, '513310.SH': 0.0, '515880.SH': 47107.60184655002, '589020.SH': -43997.59303695}.

Maximum drawdown -48.6708%. Calendar-year PnL in CNY {2026: 11455.972077900027}.

Mean exposure 72.3369%, filled orders 5, fees 179.05 CNY, slippage 1491.48 CNY.

Direct control TS92-05-control net return -14.9526%. Double-cost return 9.9519%. Delayed return 15.8891%.

Continuous-account diagnostics C1=observed, C2=observed, C3=flagged, C4=observed, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. 对照去掉末步均线条件，保留同一完整掩码、领涨分数与候选冠军。先选后审；等于均线也持币，本格不递补。每格从头选，无格间止损。U16 为 TS91-01-control 的领涨框架变体，比父对照多共同长窗掩码；TS91-01 审的是冠军自身噪声尺度，TS91-03 才是全池广度开关。此处仅以该席价格相对自身长期均线的位置解释持币。记录否决格两臂实际仓位、对照上涨/下跌金额与 C8 等曝险效果。若挡掉的毛利为正、双成本/延迟发生倒挂或净优势只来自低曝险，分别削弱保护、可执行性或择时主张。[R91 原定义](../../../trend-r91-proposal-draft-20261208/proposal.md)
