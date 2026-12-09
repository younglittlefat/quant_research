# TS97-03 路 cash_start_2020

Independent CNY 100,000 cash start. Rust run `2d39327520554bcfa0248de9bb9d1a97`, archive `2d254f1c3d85506f964c192bd0c1d93c4da99a85d6ed705a94b8e1b62bcb49ca`.

3. **TS97-03 · Distributed advance.** On the last 21 adjusted `P` observations, take 20 finite absolute adjacent log changes `m_i = |ln(P_i/P_{i−1})|` for `i=t−19..t`. With finite positive price observations and positive path length, calculate `q = max(m)/sum(m)` and prefer `q ≤ .20`. Zero individual moves qualify as observations. The feature penalizes one-day dominance in either direction. Test whether the preference improves the matched net result with similar equity deployment. Frequent priority eligibility without actual seat differences gives weak evidence, and a C3 miss refutes the tested economic gain.

Targets differed on 10/13 formations. Gross P&L before fees and slippage was CNY 27,331.60 versus 28,541.40. Measured friction was CNY 10,621.88 versus 11,714.79. Preferred names took 78/78 cold seats, leaving 0 fallback seats. Net P&L CNY 16,709.72. Top five contributions in CNY [('603301.SH', 22066.350156900004), ('002835.SZ', 7151.710233600006), ('000881.SZ', 7036.999701199997), ('600883.SH', 4598.800895850001), ('603378.SH', 4516.6592859500015)].

Maximum drawdown -24.07% versus -21.40% for the control. Worst calendar-year contribution 2020 at CNY 16,709.72.

Average exposure 89.91% versus 96.14%, two-sided annual turnover 20.812x versus 23.290x. Candidate fills 130, fees CNY 4,070.73 and slippage CNY 6,551.14.

Net ordinary return 16.710% versus 16.827%; double cost 11.190% versus 9.994%; delay 10.110% versus 12.385%.

The paired ordinary result did not favor the candidate by -0.117%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
