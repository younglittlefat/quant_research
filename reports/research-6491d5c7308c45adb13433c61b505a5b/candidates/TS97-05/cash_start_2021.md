# TS97-05 路 cash_start_2021

Independent CNY 100,000 cash start. Rust run `3c50d25d9318452f87ca481833ceea3f`, archive `ea5be5ceb22232c45d9e0443358b8b911f6ae5dcd9e85218d00764b36a06c56d`.

5. **TS97-05 · Moderate amount-activity persistence.** Both arms apply the identical 02 breadth state every ten sessions. When ON, require 15 complete finite nonnegative `amount` observations `[t−14..t]`. For `d=t−9..t`, compute `r_d = amount_d / mean(amount[d−5..d−1])` with an arithmetic mean and every denominator strictly positive. Require all ten ratios finite. Prefer names for which at least five ratios lie in inclusive `[1.00, 1.75]`. A nonmissing zero current amount is a zero ratio if its denominator is valid. Missing frozen raw amount stays missing. No adjustment by price or external activity series enters either arm. This tests recurring moderate participation at a fixed portfolio-risk gate and skips isolated spikes as qualifying observations. If rank changes add friction without sufficient net excess, reject the activity hypothesis.

Targets differed on 19/25 formations. Gross P&L before fees and slippage was CNY -12,730.00 versus 292.81. Measured friction was CNY 11,573.43 versus 10,863.91. Preferred names took 95/95 cold seats, leaving 0 fallback seats. Breadth was ON at 19/25 closes. 2 OFF switches produced 10 filled sell orders. 2 re-entry switches produced 10 filled buys. 0 OFF sessions ended with equity, peaking at CNY 0.00. Incomplete exit orders by reason {}. Net P&L CNY -24,303.43. Top five contributions in CNY [('600818.SH', 3787.5025970000015), ('603616.SH', 2470.4840305000007), ('002947.SZ', 2412.8607525000016), ('603798.SH', 2068.7879903999997), ('002753.SZ', 1456.1464230000056)].

Maximum drawdown -28.95% versus -23.18% for the control. Worst calendar-year contribution 2021 at CNY -24,303.43.

Average exposure 72.69% versus 74.21%, two-sided annual turnover 34.562x versus 31.372x. Candidate fills 177, fees CNY 4,485.57 and slippage CNY 7,087.86.

Net ordinary return -24.303% versus -10.571%; double cost -30.752% versus -16.426%; delay -18.353% versus -8.240%.

The paired ordinary result did not favor the candidate by -13.732%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess. The frozen history has prior exposure. A new prospective window would address that limitation.
