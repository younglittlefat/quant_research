# TS90-05 · continuous_2020

Service run `59ab6647138443a581b30883bd6b417f`, archive `47e6867be35f2fec37c5aa697a03e4b560183cfb0ec00c31cebef932ad922df8`.

**公式**　每 20 会话，以 B=ln[P(t)/max(P(t−120)…P(t−1))]>0 的突破幅度降序开一席；旧席在 P(t)≥min(P(t−d)…P(t−1)) 时续留，空席再按 B 选。

Net return -45.9626%. Instrument PnL in CNY {'159819.SZ': -9054.269093099996, '159985.SZ': -2755.4274072249973, '512980.SH': -22193.397071999996, '516670.SH': -5489.238469050006, '516880.SH': -6470.303260050009}.

Maximum drawdown -65.4482%. Calendar-year PnL in CNY {2020: -2539.1395494999942, 2021: -25866.478983500012, 2022: 3294.7006520999785, 2023: -22129.017420524986, 2024: -8579.599999999999, 2025: 2940.2000000000044, 2026: 6916.700000000004}.

Mean exposure 98.5625%, filled orders 11, fees 232.39 CNY, slippage 1935.95 CNY.

Direct control TS90-05-control net return -44.3932%. Double-cost return -47.4303%. Delayed return -45.6010%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=flagged, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. d=40，C1 为 36、44。对照移除通道续留，每次只按同一正 B 入场，集合为空则持币。两臂共用完整窗口。R77-05 延续事件成熟资格，TS89-01 在共同通道下检验波动压缩入场且无摩擦重估也亏。本项重开只问“同一长期突破入场后，允许跨越未再创新高的月份是否创造净增量”。若差额可由 C8 的长仓曝险解释，则收窄选时归因；若留一最大事件后优势崩塌，或早段落后全池等权，则淘汰该原型。
