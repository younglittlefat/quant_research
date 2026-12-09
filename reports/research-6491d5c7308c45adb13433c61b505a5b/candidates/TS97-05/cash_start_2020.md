# TS97-05 路 cash_start_2020

Independent CNY 100,000 cash start. Rust run `2d39327520554bcfa0248de9bb9d1a97`, archive `2d254f1c3d85506f964c192bd0c1d93c4da99a85d6ed705a94b8e1b62bcb49ca`.

5. **TS97-05 · Moderate amount-activity persistence.** Both arms apply the identical 02 breadth state every ten sessions. When ON, require 15 complete finite nonnegative `amount` observations `[t−14..t]`. For `d=t−9..t`, compute `r_d = amount_d / mean(amount[d−5..d−1])` with an arithmetic mean and every denominator strictly positive. Require all ten ratios finite. Prefer names for which at least five ratios lie in inclusive `[1.00, 1.75]`. A nonmissing zero current amount is a zero ratio if its denominator is valid. Missing frozen raw amount stays missing. No adjustment by price or external activity series enters either arm. This tests recurring moderate participation at a fixed portfolio-risk gate and skips isolated spikes as qualifying observations. If rank changes add friction without sufficient net excess, reject the activity hypothesis.

Targets differed on 16/25 formations. Gross P&L before fees and slippage was CNY 34,246.20 versus 21,347.40. Measured friction was CNY 13,946.88 versus 12,315.92. Preferred names took 80/80 cold seats, leaving 0 fallback seats. Breadth was ON at 16/25 closes. 4 OFF switches produced 19 filled sell orders. 3 re-entry switches produced 15 filled buys. 10 OFF sessions ended with equity, peaking at CNY 30,312.00. Incomplete exit orders by reason {'frozen_formation': 1}. Net P&L CNY 20,299.32. Top five contributions in CNY [('000004.SZ', 12618.0910008), ('000757.SZ', 9154.19266655), ('002940.SZ', 4833.523035050005), ('603970.SH', 4274.444440300009), ('002765.SZ', 4022.0205115000076)].

Maximum drawdown -14.97% versus -15.94% for the control. Worst calendar-year contribution 2020 at CNY 20,299.32.

Average exposure 64.72% versus 63.93%, two-sided annual turnover 29.833x versus 28.766x. Candidate fills 157, fees CNY 5,397.58 and slippage CNY 8,549.29.

Net ordinary return 20.299% versus 9.031%; double cost 11.752% versus 0.548%; delay 38.405% versus 17.781%.

The paired ordinary result favored the candidate by +11.268%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess. The frozen history has prior exposure. A new prospective window would address that limitation.
