# TS90-05 · cash_start_2022

Service run `908b009920334eb9af4c7678f21dee3b`, archive `3ec398850fc1c66efc139b109df31436e32182aa19d6f1274c03e9cd80a57f7a`.

**公式**　每 20 会话，以 B=ln[P(t)/max(P(t−120)…P(t−1))]>0 的突破幅度降序开一席；旧席在 P(t)≥min(P(t−d)…P(t−1)) 时续留，空席再按 B 选。

Net return -32.4397%. Instrument PnL in CNY {'159867.SZ': -12189.579947999995, '159930.SZ': -8583.334926974998, '159980.SZ': -11666.762326449983}.

Maximum drawdown -33.8198%. Calendar-year PnL in CNY {2022: -32439.677201424976}.

Mean exposure 91.2209%, filled orders 5, fees 128.23 CNY, slippage 1067.95 CNY.

Direct control TS90-05-control net return -28.1742%. Double-cost return -33.2871%. Delayed return -22.7497%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. d=40，C1 为 36、44。对照移除通道续留，每次只按同一正 B 入场，集合为空则持币。两臂共用完整窗口。R77-05 延续事件成熟资格，TS89-01 在共同通道下检验波动压缩入场且无摩擦重估也亏。本项重开只问“同一长期突破入场后，允许跨越未再创新高的月份是否创造净增量”。若差额可由 C8 的长仓曝险解释，则收窄选时归因；若留一最大事件后优势崩塌，或早段落后全池等权，则淘汰该原型。
