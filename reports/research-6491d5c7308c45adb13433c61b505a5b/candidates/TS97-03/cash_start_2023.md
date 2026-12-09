# TS97-03 路 cash_start_2023

Independent CNY 100,000 cash start. Rust run `cfaace6f50e74f5a832827400127399a`, archive `594465c71af063d693a4843bd7f2c58725ce3de7a79bc30dadfa6d5f165607ca`.

3. **TS97-03 · Distributed advance.** On the last 21 adjusted `P` observations, take 20 finite absolute adjacent log changes `m_i = |ln(P_i/P_{i−1})|` for `i=t−19..t`. With finite positive price observations and positive path length, calculate `q = max(m)/sum(m)` and prefer `q ≤ .20`. Zero individual moves qualify as observations. The feature penalizes one-day dominance in either direction. Test whether the preference improves the matched net result with similar equity deployment. Frequent priority eligibility without actual seat differences gives weak evidence, and a C3 miss refutes the tested economic gain.

Targets differed on 8/13 formations. Gross P&L before fees and slippage was CNY 18,590.39 versus 20,541.00. Measured friction was CNY 9,185.80 versus 9,194.97. Preferred names took 78/78 cold seats, leaving 0 fallback seats. Net P&L CNY 9,404.59. Top five contributions in CNY [('000586.SZ', 2742.8751372999986), ('002806.SZ', 2204.3184334500006), ('002862.SZ', 2021.8888448999994), ('603829.SH', 2004.531316125001), ('605128.SH', 1931.5354767000033)].

Maximum drawdown -11.23% versus -10.77% for the control. Worst calendar-year contribution 2023 at CNY 9,404.59.

Average exposure 95.99% versus 96.06%, two-sided annual turnover 21.400x versus 21.805x. Candidate fills 136, fees CNY 3,568.99 and slippage CNY 5,616.80.

Net ordinary return 9.405% versus 11.346%; double cost 4.029% versus 6.002%; delay 8.372% versus 12.855%.

The paired ordinary result did not favor the candidate by -1.941%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
