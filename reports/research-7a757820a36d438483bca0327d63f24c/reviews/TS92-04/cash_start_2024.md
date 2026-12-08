# TS92-04 · cash_start_2024

Service run `5d4497094b4548c1a1b75ccacf30fe4e`, archive `733bb49661e2c092dc0ef627f252bdd373e15688d71540d0504cd088d4125f09`.

**公式**　每 40 会话，沿用 TS90-03-control 三个非重叠 40 日段全正的强势截面与一席冠军；旧席仍合格时，仅在冠军的三段累计对数涨幅比旧席高出严格超过 Δ 时换入。

Net return -7.9808%. Instrument PnL in CNY {'159519.SZ': -7434.203401624985, '512880.SH': -4592.670213750009, '513360.SH': -4362.717068674996, '513730.SH': 11216.69999450001, '517520.SH': -2807.8802744999884}.

Maximum drawdown -26.3067%. Calendar-year PnL in CNY {2024: -7980.770964049973}.

Mean exposure 98.7738%, filled orders 9, fees 250.50 CNY, slippage 2086.87 CNY.

Direct control TS92-04-control net return -12.0123%. Double-cost return -10.0299%. Delayed return 0.0713%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. U16 登记 TS90-03-control（control）→TS91-03-control（inherited control）→本候选（variant）；TS90-01 的名次缓冲与 TS90-02/TS91-02 的成交额续留是邻近机制。原成交额续留回执仅作历史解释，三席/20 日的原账户不作本项配对控制。主比较只增分差续持。逐格记挑战次数、被拒差值、放弃的挑战者毛利、节省滑点及佣金。毛利让渡超过节省摩擦或 LOO 后净优消失，将对应判为无净增量或单事件依赖。[直接父函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py)
