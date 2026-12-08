# TS90-05 · cash_start_2023

Service run `7f65bcf4eca84203bfa1202979a55df1`, archive `502589b4abc6bc294b74426295a9d5a32ae35019d626d090a1489e375bd3cc2a`.

**公式**　每 20 会话，以 B=ln[P(t)/max(P(t−120)…P(t−1))]>0 的突破幅度降序开一席；旧席在 P(t)≥min(P(t−d)…P(t−1)) 时续留，空席再按 B 选。

Net return 19.5614%. Instrument PnL in CNY {'159738.SZ': 7427.586165999996, '159869.SZ': 12133.853958824984}.

Maximum drawdown -43.3756%. Calendar-year PnL in CNY {2023: 19561.440124824978}.

Mean exposure 99.5585%, filled orders 3, fees 94.39 CNY, slippage 785.97 CNY.

Direct control TS90-05-control net return -26.1603%. Double-cost return 18.6723%. Delayed return 19.5827%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. d=40，C1 为 36、44。对照移除通道续留，每次只按同一正 B 入场，集合为空则持币。两臂共用完整窗口。R77-05 延续事件成熟资格，TS89-01 在共同通道下检验波动压缩入场且无摩擦重估也亏。本项重开只问“同一长期突破入场后，允许跨越未再创新高的月份是否创造净增量”。若差额可由 C8 的长仓曝险解释，则收窄选时归因；若留一最大事件后优势崩塌，或早段落后全池等权，则淘汰该原型。
