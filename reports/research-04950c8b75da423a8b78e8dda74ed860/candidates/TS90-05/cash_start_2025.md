# TS90-05 · cash_start_2025

Service run `d63f941efcf648d49e41c02c1a7d05c5`, archive `c2880ff8104317844166d8ede261b459a12bfe9134b54517efe7ae79bfaa0708`.

**公式**　每 20 会话，以 B=ln[P(t)/max(P(t−120)…P(t−1))]>0 的突破幅度降序开一席；旧席在 P(t)≥min(P(t−d)…P(t−1)) 时续留，空席再按 B 选。

Net return -7.2081%. Instrument PnL in CNY {'159638.SZ': 2538.359387199999, '511130.SH': -3588.934832799989, '513120.SH': 9659.997203500003, '560280.SH': -15817.534532099991}.

Maximum drawdown -23.4176%. Calendar-year PnL in CNY {2025: -7208.11277419998}.

Mean exposure 81.6895%, filled orders 7, fees 185.03 CNY, slippage 1541.32 CNY.

Direct control TS90-05-control net return 10.5287%. Double-cost return -8.8057%. Delayed return -10.0182%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. d=40，C1 为 36、44。对照移除通道续留，每次只按同一正 B 入场，集合为空则持币。两臂共用完整窗口。R77-05 延续事件成熟资格，TS89-01 在共同通道下检验波动压缩入场且无摩擦重估也亏。本项重开只问“同一长期突破入场后，允许跨越未再创新高的月份是否创造净增量”。若差额可由 C8 的长仓曝险解释，则收窄选时归因；若留一最大事件后优势崩塌，或早段落后全池等权，则淘汰该原型。
