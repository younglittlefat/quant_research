# TS92-04 · cash_start_2023

Service run `e11a7049a3554850a91c91a63fdd0723`, archive `4595c5e29f6d4c9b8168be4767a3d319b774d09e7d66ddfeb16aafbc12e7dabd`.

**公式**　每 40 会话，沿用 TS90-03-control 三个非重叠 40 日段全正的强势截面与一席冠军；旧席仍合格时，仅在冠军的三段累计对数涨幅比旧席高出严格超过 Δ 时换入。

Net return -15.2693%. Instrument PnL in CNY {'159869.SZ': -14846.634126449979, '159937.SZ': 527.1109421500087, '159985.SZ': -1933.2106415999901, '513300.SH': -3309.784521749975, '515880.SH': -12362.403118799979, '516510.SH': 16655.670458699995}.

Maximum drawdown -37.2891%. Calendar-year PnL in CNY {2023: -15269.25100774992}.

Mean exposure 99.0393%, filled orders 11, fees 318.95 CNY, slippage 2657.30 CNY.

Direct control TS92-04-control net return -15.6466%. Double-cost return -17.6037%. Delayed return -12.0424%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. U16 登记 TS90-03-control（control）→TS91-03-control（inherited control）→本候选（variant）；TS90-01 的名次缓冲与 TS90-02/TS91-02 的成交额续留是邻近机制。原成交额续留回执仅作历史解释，三席/20 日的原账户不作本项配对控制。主比较只增分差续持。逐格记挑战次数、被拒差值、放弃的挑战者毛利、节省滑点及佣金。毛利让渡超过节省摩擦或 LOO 后净优消失，将对应判为无净增量或单事件依赖。[直接父函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py)
