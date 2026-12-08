# TS90-05 · cash_start_2026

Service run `b6cedae123484b3d8c4eef782a2e44dc`, archive `ae2958e3cd5c6c1e3a33b3c9dd2078b977ba50911536e4a4ad1c13e8df98d530`.

**公式**　每 20 会话，以 B=ln[P(t)/max(P(t−120)…P(t−1))]>0 的突破幅度降序开一席；旧席在 P(t)≥min(P(t−d)…P(t−1)) 时续留，空席再按 B 选。

Net return -15.9390%. Instrument PnL in CNY {'588270.SH': -15939.038722500001}.

Maximum drawdown -49.1047%. Calendar-year PnL in CNY {2026: -15939.038722499998}.

Mean exposure 99.4710%, filled orders 1, fees 29.96 CNY, slippage 249.07 CNY.

Direct control TS90-05-control net return -12.0765%. Double-cost return -16.1402%. Delayed return -16.6272%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. d=40，C1 为 36、44。对照移除通道续留，每次只按同一正 B 入场，集合为空则持币。两臂共用完整窗口。R77-05 延续事件成熟资格，TS89-01 在共同通道下检验波动压缩入场且无摩擦重估也亏。本项重开只问“同一长期突破入场后，允许跨越未再创新高的月份是否创造净增量”。若差额可由 C8 的长仓曝险解释，则收窄选时归因；若留一最大事件后优势崩塌，或早段落后全池等权，则淘汰该原型。
