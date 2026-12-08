# TS90-05 · cash_start_2021

Service run `91b0fc6d2116465b9af1d6a2fa563461`, archive `06bd02425472fb5dd18b3e12e35eac3ceed17bf066c965806b6ba5c2aa79606e`.

**公式**　每 20 会话，以 B=ln[P(t)/max(P(t−120)…P(t−1))]>0 的突破幅度降序开一席；旧席在 P(t)≥min(P(t−d)…P(t−1)) 时续留，空席再按 B 选。

Net return -27.2017%. Instrument PnL in CNY {'159827.SZ': -3742.1223356999803, '511380.SH': 636.5621937999817, '512670.SH': -27700.11265349998, '513500.SH': 3603.942013875012}.

Maximum drawdown -30.9876%. Calendar-year PnL in CNY {2021: -27201.730781524966}.

Mean exposure 82.9626%, filled orders 7, fees 161.89 CNY, slippage 1348.44 CNY.

Direct control TS90-05-control net return -14.9439%. Double-cost return -28.4641%. Delayed return -26.9770%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. d=40，C1 为 36、44。对照移除通道续留，每次只按同一正 B 入场，集合为空则持币。两臂共用完整窗口。R77-05 延续事件成熟资格，TS89-01 在共同通道下检验波动压缩入场且无摩擦重估也亏。本项重开只问“同一长期突破入场后，允许跨越未再创新高的月份是否创造净增量”。若差额可由 C8 的长仓曝险解释，则收窄选时归因；若留一最大事件后优势崩塌，或早段落后全池等权，则淘汰该原型。
