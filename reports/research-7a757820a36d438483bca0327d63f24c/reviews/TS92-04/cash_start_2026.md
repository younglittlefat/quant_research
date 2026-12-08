# TS92-04 · cash_start_2026

Service run `7aff3f52390d49e6a4d97ec22b736247`, archive `ed1c8e6b92c7cc2c9469d3092f85330b797a3b37b0c8d9196a1171ad4a29e4bc`.

**公式**　每 40 会话，沿用 TS90-03-control 三个非重叠 40 日段全正的强势截面与一席冠军；旧席仍合格时，仅在冠军的三段累计对数涨幅比旧席高出严格超过 Δ 时换入。

Net return -12.6145%. Instrument PnL in CNY {'159509.SZ': 0.0, '513290.SH': 6547.6617906000165, '513310.SH': 0.0, '515880.SH': 6105.299728499987, '589020.SH': -25267.4937592}.

Maximum drawdown -40.4949%. Calendar-year PnL in CNY {2026: -12614.532240099994}.

Mean exposure 45.7921%, filled orders 5, fees 141.53 CNY, slippage 1178.80 CNY.

Direct control TS92-04-control net return -12.6145%. Double-cost return -13.7366%. Delayed return -13.3393%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. U16 登记 TS90-03-control（control）→TS91-03-control（inherited control）→本候选（variant）；TS90-01 的名次缓冲与 TS90-02/TS91-02 的成交额续留是邻近机制。原成交额续留回执仅作历史解释，三席/20 日的原账户不作本项配对控制。主比较只增分差续持。逐格记挑战次数、被拒差值、放弃的挑战者毛利、节省滑点及佣金。毛利让渡超过节省摩擦或 LOO 后净优消失，将对应判为无净增量或单事件依赖。[直接父函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py)
