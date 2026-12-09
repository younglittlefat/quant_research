# TS97-03 路 cash_start_2022

Independent CNY 100,000 cash start. Rust run `9a44520e146d49ceae0a0f93d524788b`, archive `727faf0078d500f7f113e4b97b4e6885a6b2a7aade9ed22cd709277438243fd8`.

3. **TS97-03 · Distributed advance.** On the last 21 adjusted `P` observations, take 20 finite absolute adjacent log changes `m_i = |ln(P_i/P_{i−1})|` for `i=t−19..t`. With finite positive price observations and positive path length, calculate `q = max(m)/sum(m)` and prefer `q ≤ .20`. Zero individual moves qualify as observations. The feature penalizes one-day dominance in either direction. Test whether the preference improves the matched net result with similar equity deployment. Frequent priority eligibility without actual seat differences gives weak evidence, and a C3 miss refutes the tested economic gain.

Targets differed on 9/13 formations. Gross P&L before fees and slippage was CNY 1,699.78 versus -7,265.22. Measured friction was CNY 8,048.42 versus 7,646.82. Preferred names took 78/78 cold seats, leaving 0 fallback seats. Net P&L CNY -6,348.64. Top five contributions in CNY [('002205.SZ', 11067.527519350002), ('603356.SH', 2688.7519329000015), ('000985.SZ', 2376.71970255), ('002993.SZ', 2294.9072485000015), ('002883.SZ', 2269.596447300003)].

Maximum drawdown -21.44% versus -23.54% for the control. Worst calendar-year contribution 2022 at CNY -6,348.64.

Average exposure 88.29% versus 88.33%, two-sided annual turnover 21.881x versus 20.993x. Candidate fills 136, fees CNY 3,072.89 and slippage CNY 4,975.53.

Net ordinary return -6.349% versus -14.912%; double cost -11.094% versus -18.952%; delay -4.855% versus -11.292%.

The paired ordinary result favored the candidate by +8.563%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
