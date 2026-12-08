# TS90-05 · cash_start_2020

Service run `9cdf292f54cd40279ebae6dd7614c81a`, archive `bf6b1eda0d8d2260603374b062b812a37744a28b25d2abb55658d16ac771921b`.

**公式**　每 20 会话，以 B=ln[P(t)/max(P(t−120)…P(t−1))]>0 的突破幅度降序开一席；旧席在 P(t)≥min(P(t−d)…P(t−1)) 时续留，空席再按 B 选。

Net return -2.5391%. Instrument PnL in CNY {'512980.SH': -2539.1395494999924}.

Maximum drawdown -24.2006%. Calendar-year PnL in CNY {2020: -2539.1395494999942}.

Mean exposure 99.5355%, filled orders 1, fees 29.97 CNY, slippage 249.16 CNY.

Direct control TS90-05-control net return -21.3447%. Double-cost return -2.7810%. Delayed return -2.0896%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. d=40，C1 为 36、44。对照移除通道续留，每次只按同一正 B 入场，集合为空则持币。两臂共用完整窗口。R77-05 延续事件成熟资格，TS89-01 在共同通道下检验波动压缩入场且无摩擦重估也亏。本项重开只问“同一长期突破入场后，允许跨越未再创新高的月份是否创造净增量”。若差额可由 C8 的长仓曝险解释，则收窄选时归因；若留一最大事件后优势崩塌，或早段落后全池等权，则淘汰该原型。
