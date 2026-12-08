# TS91-03 · cash_start_2023

Service run `1a01609ae3614721959d78598d45b6e9`, archive `e98b4d86319cdcaa61ac5eeb048baa0ecc3e8e399b4d4e85d76f5cafcaf1ed0f`.

**公式**　每 40 会话，仅当全池广度 B≥b 时，在三个不重叠的 40 会话对数涨幅均为正者中按三段均值降序持有一席，否则持币。

Net return 14.7225%. Instrument PnL in CNY {'159985.SZ': -1933.2106415999901, '516510.SH': 16655.670458699995}.

Maximum drawdown -13.7254%. Calendar-year PnL in CNY {2023: 14722.459817100007}.

Mean exposure 32.7554%, filled orders 4, fees 122.17 CNY, slippage 1018.17 CNY.

Direct control TS91-03-control net return -15.6466%. Double-cost return 13.5757%. Delayed return 12.5080%.

Continuous-account diagnostics C1=observed, C2=flagged, C3=flagged, C4=observed, C5=observed, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. g(j)=ln[P(t−40j)/P(t−40(j+1))]，j=0,1,2。选席使用完整 121 个 P 且 min(g)>0，分数 Σg/3。广度分母为 E 内有完整 61 个 P 的全部证券数，分子为其中 M(60)>0 的数量；零分母令 B=0。b=0.50，C1 为 0.45、0.55。分母含未过三段过滤者，先形成 B，再调用原 weakest_trend_block(h=40,control=true)。直接对照始终调用该原排序，初始状态、掩码、同分规则和网格完全继承。普通格逐格核对旧对照目标。披露门关/门开两组的对照损益、回撤和领涨者集中度；若回撤缓和仅来自更低平均曝险，C8 后不主张广度择时。若早段仍落后同格全池或普通连续差未越 C3，拒绝本广度门的跨期增量主张。
