# TS92-04 · cash_start_2020

Service run `546724b06601437da2962aa408d072a3`, archive `e2a55e9ee6c080422e212d7da5e704fe34754642f8a6c848c9b46d6dc3714bba`.

**公式**　每 40 会话，沿用 TS90-03-control 三个非重叠 40 日段全正的强势截面与一席冠军；旧席仍合格时，仅在冠军的三段累计对数涨幅比旧席高出严格超过 Δ 时换入。

Net return 95.7037%. Instrument PnL in CNY {'512290.SH': 16766.919305850002, '512690.SH': 50415.567778950004, '512760.SH': 28006.01796300002, '513100.SH': 515.1785640750122}.

Maximum drawdown -34.0266%. Calendar-year PnL in CNY {2020: 95703.68361187505}.

Mean exposure 99.3006%, filled orders 7, fees 270.09 CNY, slippage 2250.13 CNY.

Direct control TS92-04-control net return 91.8213%. Double-cost return 92.6000%. Delayed return 92.5199%.

Continuous-account diagnostics C1=flagged, C2=observed, C3=flagged, C4=flagged, C5=unverified, C6=observed, C7=unobserved, C8=flagged, C9=observed, C10=observed. U16 登记 TS90-03-control（control）→TS91-03-control（inherited control）→本候选（variant）；TS90-01 的名次缓冲与 TS90-02/TS91-02 的成交额续留是邻近机制。原成交额续留回执仅作历史解释，三席/20 日的原账户不作本项配对控制。主比较只增分差续持。逐格记挑战次数、被拒差值、放弃的挑战者毛利、节省滑点及佣金。毛利让渡超过节省摩擦或 LOO 后净优消失，将对应判为无净增量或单事件依赖。[直接父函数](../../../../src/quant_research_signals/dynamic_etf_continuation.py)
