# TS92-04 · cash_start_2021

Service run `41020dd5578240219f5c6526c2a66aaa`, archive `710d3e8bac50999aea1a33f81fb63d0f923d4100dcaed0dff88c1ee557239c12`.

**公式**　每 40 会话，沿用 TS90-03-control 三个非重叠 40 日段全正的强势截面与一席冠军；旧席仍合格时，仅在冠军的三段累计对数涨幅比旧席高出严格超过 Δ 时换入。

Net return -6.9545%. Instrument PnL in CNY {'159824.SZ': -9814.37374574997, '159857.SZ': -6969.960777499988, '159930.SZ': -879.092478099996, '510410.SH': 33658.7704383, '512690.SH': -22949.818961474994}.

Maximum drawdown -35.2954%. Calendar-year PnL in CNY {2021: -6954.475524524947}.

Mean exposure 99.5066%, filled orders 9, fees 261.04 CNY, slippage 2174.73 CNY.

Direct control TS92-04-control net return -28.2122%. Double-cost return -9.0111%. Delayed return -3.6227%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. U16 登记 TS90-03-control（control）→TS91-03-control（inherited control）→本候选（variant）；TS90-01 的名次缓冲与 TS90-02/TS91-02 的成交额续留是邻近机制。原成交额续留回执仅作历史解释，三席/20 日的原账户不作本项配对控制。主比较只增分差续持。逐格记挑战次数、被拒差值、放弃的挑战者毛利、节省滑点及佣金。毛利让渡超过节省摩擦或 LOO 后净优消失，将对应判为无净增量或单事件依赖。[直接父函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py)
