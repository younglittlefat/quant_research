# TS92-04 · cash_start_2025

Service run `ca3cb6cb99c4478193719dab00309ade`, archive `0c14274d23c101e716a188bf67e4e64668c80126fb2b2d35684b851fe175dd6a`.

**公式**　每 40 会话，沿用 TS90-03-control 三个非重叠 40 日段全正的强势截面与一席冠军；旧席仍合格时，仅在冠军的三段累计对数涨幅比旧席高出严格超过 Δ 时换入。

Net return 59.8677%. Instrument PnL in CNY {'159555.SZ': 12088.829591649988, '513190.SH': -2200.563744399983, '515880.SH': 16675.217597325012, '516310.SH': 15576.32789632501, '520700.SH': 17727.844260000013}.

Maximum drawdown -23.2194%. Calendar-year PnL in CNY {2025: 59867.65560090004}.

Mean exposure 99.5494%, filled orders 9, fees 324.23 CNY, slippage 2701.31 CNY.

Direct control TS92-04-control net return 59.8677%. Double-cost return 56.2893%. Delayed return 74.0794%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. U16 登记 TS90-03-control（control）→TS91-03-control（inherited control）→本候选（variant）；TS90-01 的名次缓冲与 TS90-02/TS91-02 的成交额续留是邻近机制。原成交额续留回执仅作历史解释，三席/20 日的原账户不作本项配对控制。主比较只增分差续持。逐格记挑战次数、被拒差值、放弃的挑战者毛利、节省滑点及佣金。毛利让渡超过节省摩擦或 LOO 后净优消失，将对应判为无净增量或单事件依赖。[直接父函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py)
