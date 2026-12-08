# TS92-04 · cash_start_2022

Service run `ab95bf4f63e640d79f36dbc674bdbf25`, archive `65c1928683c3467ec4c58fe7f39839cc472e41f14a545792545f00553a8adcd7`.

**公式**　每 40 会话，沿用 TS90-03-control 三个非重叠 40 日段全正的强势截面与一席冠军；旧席仍合格时，仅在冠军的三段累计对数涨幅比旧席高出严格超过 Δ 时换入。

Net return -35.1793%. Instrument PnL in CNY {'159980.SZ': -10692.50242444998, '159985.SZ': 561.4040939499953, '512810.SH': -19507.21401194999, '512890.SH': -5540.940674499992}.

Maximum drawdown -36.6265%. Calendar-year PnL in CNY {2022: -35179.253016949966}.

Mean exposure 49.9276%, filled orders 7, fees 158.49 CNY, slippage 1320.16 CNY.

Direct control TS92-04-control net return -35.1793%. Double-cost return -36.3275%. Delayed return -24.3521%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. U16 登记 TS90-03-control（control）→TS91-03-control（inherited control）→本候选（variant）；TS90-01 的名次缓冲与 TS90-02/TS91-02 的成交额续留是邻近机制。原成交额续留回执仅作历史解释，三席/20 日的原账户不作本项配对控制。主比较只增分差续持。逐格记挑战次数、被拒差值、放弃的挑战者毛利、节省滑点及佣金。毛利让渡超过节省摩擦或 LOO 后净优消失，将对应判为无净增量或单事件依赖。[直接父函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py)
