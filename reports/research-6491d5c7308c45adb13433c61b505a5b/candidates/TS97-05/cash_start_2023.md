# TS97-05 路 cash_start_2023

Independent CNY 100,000 cash start. Rust run `cfaace6f50e74f5a832827400127399a`, archive `594465c71af063d693a4843bd7f2c58725ce3de7a79bc30dadfa6d5f165607ca`.

5. **TS97-05 · Moderate amount-activity persistence.** Both arms apply the identical 02 breadth state every ten sessions. When ON, require 15 complete finite nonnegative `amount` observations `[t−14..t]`. For `d=t−9..t`, compute `r_d = amount_d / mean(amount[d−5..d−1])` with an arithmetic mean and every denominator strictly positive. Require all ten ratios finite. Prefer names for which at least five ratios lie in inclusive `[1.00, 1.75]`. A nonmissing zero current amount is a zero ratio if its denominator is valid. Missing frozen raw amount stays missing. No adjustment by price or external activity series enters either arm. This tests recurring moderate participation at a fixed portfolio-risk gate and skips isolated spikes as qualifying observations. If rank changes add friction without sufficient net excess, reject the activity hypothesis.

Targets differed on 14/25 formations. Gross P&L before fees and slippage was CNY 5,477.40 versus 12,323.00. Measured friction was CNY 9,947.99 versus 9,060.38. Preferred names took 70/70 cold seats, leaving 0 fallback seats. Breadth was ON at 14/25 closes. 2 OFF switches produced 10 filled sell orders. 2 re-entry switches produced 10 filled buys. 0 OFF sessions ended with equity, peaking at CNY 0.00. Incomplete exit orders by reason {}. Net P&L CNY -4,470.59. Top five contributions in CNY [('601086.SH', 8643.033021000003), ('603602.SH', 3573.197373600001), ('003020.SZ', 2753.631048000005), ('603161.SH', 1706.0771832000005), ('603219.SH', 1510.464891749999)].

Maximum drawdown -15.87% versus -17.30% for the control. Worst calendar-year contribution 2023 at CNY -4,470.59.

Average exposure 52.57% versus 52.38%, two-sided annual turnover 25.301x versus 22.448x. Candidate fills 129, fees CNY 3,617.00 and slippage CNY 6,331.00.

Net ordinary return -4.471% versus 3.263%; double cost -9.981% versus -2.171%; delay -10.211% versus -9.379%.

The paired ordinary result did not favor the candidate by -7.733%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess. The frozen history has prior exposure. A new prospective window would address that limitation.
