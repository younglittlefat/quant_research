# TS97-03 路 cash_start_2021

Independent CNY 100,000 cash start. Rust run `3c50d25d9318452f87ca481833ceea3f`, archive `ea5be5ceb22232c45d9e0443358b8b911f6ae5dcd9e85218d00764b36a06c56d`.

3. **TS97-03 · Distributed advance.** On the last 21 adjusted `P` observations, take 20 finite absolute adjacent log changes `m_i = |ln(P_i/P_{i−1})|` for `i=t−19..t`. With finite positive price observations and positive path length, calculate `q = max(m)/sum(m)` and prefer `q ≤ .20`. Zero individual moves qualify as observations. The feature penalizes one-day dominance in either direction. Test whether the preference improves the matched net result with similar equity deployment. Frequent priority eligibility without actual seat differences gives weak evidence, and a C3 miss refutes the tested economic gain.

Targets differed on 10/13 formations. Gross P&L before fees and slippage was CNY 7,363.82 versus -2,844.54. Measured friction was CNY 8,867.08 versus 8,282.10. Preferred names took 78/78 cold seats, leaving 0 fallback seats. Net P&L CNY -1,503.26. Top five contributions in CNY [('002184.SZ', 4689.084031200002), ('000695.SZ', 3364.765084800002), ('605080.SH', 2581.021314400001), ('603755.SH', 2248.4750236500013), ('002858.SZ', 2166.080404950002)].

Maximum drawdown -17.52% versus -17.53% for the control. Worst calendar-year contribution 2021 at CNY -1,503.26.

Average exposure 95.20% versus 94.31%, two-sided annual turnover 22.468x versus 23.057x. Candidate fills 141, fees CNY 3,443.78 and slippage CNY 5,423.29.

Net ordinary return -1.503% versus -11.127%; double cost -5.844% versus -16.062%; delay -3.279% versus -7.826%.

The paired ordinary result favored the candidate by +9.623%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
