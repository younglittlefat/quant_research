# TS91-03 · cash_start_2024

Service run `97a8ddfc740b446bae6d67fe6a580b17`, archive `33c6f7efaa09425db55e246dcf1887caf95f45d92aaad526841e59b18dff2c6f`.

**公式**　每 40 会话，仅当全池广度 B≥b 时，在三个不重叠的 40 会话对数涨幅均为正者中按三段均值降序持有一席，否则持币。

Net return -4.7132%. Instrument PnL in CNY {'510230.SH': 2987.334374325044, '512880.SH': -4756.276786250006, '517520.SH': -2944.220917749984}.

Maximum drawdown -16.9988%. Calendar-year PnL in CNY {2024: -4713.163329674947}.

Mean exposure 33.3339%, filled orders 5, fees 147.74 CNY, slippage 1230.53 CNY.

Direct control TS91-03-control net return -12.0123%. Double-cost return -5.9021%. Delayed return -3.0319%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. g(j)=ln[P(t−40j)/P(t−40(j+1))]，j=0,1,2。选席使用完整 121 个 P 且 min(g)>0，分数 Σg/3。广度分母为 E 内有完整 61 个 P 的全部证券数，分子为其中 M(60)>0 的数量；零分母令 B=0。b=0.50，C1 为 0.45、0.55。分母含未过三段过滤者，先形成 B，再调用原 weakest_trend_block(h=40,control=true)。直接对照始终调用该原排序，初始状态、掩码、同分规则和网格完全继承。普通格逐格核对旧对照目标。披露门关/门开两组的对照损益、回撤和领涨者集中度；若回撤缓和仅来自更低平均曝险，C8 后不主张广度择时。若早段仍落后同格全池或普通连续差未越 C3，拒绝本广度门的跨期增量主张。
