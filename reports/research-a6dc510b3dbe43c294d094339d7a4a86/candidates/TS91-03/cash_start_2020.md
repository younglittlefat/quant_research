# TS91-03 · cash_start_2020

Service run `0ceebfd341534fb299888db6c6ec8b2b`, archive `bded5e9bbc1d373f3673f25eaac2ec7226f3c82cbebae12c5754ca036e78f339`.

**公式**　每 40 会话，仅当全池广度 B≥b 时，在三个不重叠的 40 会话对数涨幅均为正者中按三段均值降序持有一席，否则持币。

Net return 52.9677%. Instrument PnL in CNY {'512290.SH': 16441.10473040001, '512480.SH': -1031.3484448749696, '512690.SH': 10520.294091050053, '512760.SH': 26531.75637420001, '513100.SH': 505.8960674250054}.

Maximum drawdown -35.2568%. Calendar-year PnL in CNY {2020: 52967.70281820011}.

Mean exposure 82.8919%, filled orders 11, fees 429.18 CNY, slippage 3575.92 CNY.

Direct control TS91-03-control net return 91.8213%. Double-cost return 48.9501%. Delayed return 48.1005%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. g(j)=ln[P(t−40j)/P(t−40(j+1))]，j=0,1,2。选席使用完整 121 个 P 且 min(g)>0，分数 Σg/3。广度分母为 E 内有完整 61 个 P 的全部证券数，分子为其中 M(60)>0 的数量；零分母令 B=0。b=0.50，C1 为 0.45、0.55。分母含未过三段过滤者，先形成 B，再调用原 weakest_trend_block(h=40,control=true)。直接对照始终调用该原排序，初始状态、掩码、同分规则和网格完全继承。普通格逐格核对旧对照目标。披露门关/门开两组的对照损益、回撤和领涨者集中度；若回撤缓和仅来自更低平均曝险，C8 后不主张广度择时。若早段仍落后同格全池或普通连续差未越 C3，拒绝本广度门的跨期增量主张。
