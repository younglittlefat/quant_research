# TS97-05 路 cash_start_2022

Independent CNY 100,000 cash start. Rust run `9a44520e146d49ceae0a0f93d524788b`, archive `727faf0078d500f7f113e4b97b4e6885a6b2a7aade9ed22cd709277438243fd8`.

5. **TS97-05 · Moderate amount-activity persistence.** Both arms apply the identical 02 breadth state every ten sessions. When ON, require 15 complete finite nonnegative `amount` observations `[t−14..t]`. For `d=t−9..t`, compute `r_d = amount_d / mean(amount[d−5..d−1])` with an arithmetic mean and every denominator strictly positive. Require all ten ratios finite. Prefer names for which at least five ratios lie in inclusive `[1.00, 1.75]`. A nonmissing zero current amount is a zero ratio if its denominator is valid. Missing frozen raw amount stays missing. No adjustment by price or external activity series enters either arm. This tests recurring moderate participation at a fixed portfolio-risk gate and skips isolated spikes as qualifying observations. If rank changes add friction without sufficient net excess, reject the activity hypothesis.

Targets differed on 15/25 formations. Gross P&L before fees and slippage was CNY 4,832.44 versus 2,589.04. Measured friction was CNY 10,470.61 versus 9,731.80. Preferred names took 75/75 cold seats, leaving 0 fallback seats. Breadth was ON at 15/25 closes. 2 OFF switches produced 10 filled sell orders. 2 re-entry switches produced 10 filled buys. 0 OFF sessions ended with equity, peaking at CNY 0.00. Incomplete exit orders by reason {}. Net P&L CNY -5,638.17. Top five contributions in CNY [('000715.SZ', 8639.569730400002), ('603716.SH', 6798.810159050003), ('000573.SZ', 4036.7200512000027), ('002289.SZ', 3326.244044325), ('000695.SZ', 2782.440373500003)].

Maximum drawdown -22.74% versus -14.80% for the control. Worst calendar-year contribution 2022 at CNY -5,638.17.

Average exposure 56.58% versus 55.92%, two-sided annual turnover 28.468x versus 26.235x. Candidate fills 145, fees CNY 4,053.07 and slippage CNY 6,417.54.

Net ordinary return -5.638% versus -7.143%; double cost -12.222% versus -12.337%; delay -2.899% versus -21.418%.

The paired ordinary result favored the candidate by +1.505%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess. The frozen history has prior exposure. A new prospective window would address that limitation.
