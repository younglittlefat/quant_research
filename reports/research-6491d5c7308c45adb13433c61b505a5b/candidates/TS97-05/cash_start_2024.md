# TS97-05 路 cash_start_2024

Independent CNY 100,000 cash start. Rust run `a00ca1ca7ce94495be6d9d9596d97f84`, archive `602c97d63390edba29e13c598565a4bf8d6da57b76581f82d217e82ff1991eb1`.

5. **TS97-05 · Moderate amount-activity persistence.** Both arms apply the identical 02 breadth state every ten sessions. When ON, require 15 complete finite nonnegative `amount` observations `[t−14..t]`. For `d=t−9..t`, compute `r_d = amount_d / mean(amount[d−5..d−1])` with an arithmetic mean and every denominator strictly positive. Require all ten ratios finite. Prefer names for which at least five ratios lie in inclusive `[1.00, 1.75]`. A nonmissing zero current amount is a zero ratio if its denominator is valid. Missing frozen raw amount stays missing. No adjustment by price or external activity series enters either arm. This tests recurring moderate participation at a fixed portfolio-risk gate and skips isolated spikes as qualifying observations. If rank changes add friction without sufficient net excess, reject the activity hypothesis.

Targets differed on 12/25 formations. Gross P&L before fees and slippage was CNY -33,030.00 versus -3,150.80. Measured friction was CNY 5,895.45 versus 6,899.81. Preferred names took 60/60 cold seats, leaving 0 fallback seats. Breadth was ON at 12/25 closes. 1 OFF switches produced 5 filled sell orders. 2 re-entry switches produced 10 filled buys. 0 OFF sessions ended with equity, peaking at CNY 0.00. Incomplete exit orders by reason {}. Net P&L CNY -38,925.45. Top five contributions in CNY [('000892.SZ', 4526.786684850001), ('605318.SH', 2091.8791362000024), ('002328.SZ', 1915.8939504000027), ('002278.SZ', 1494.3425400000024), ('002820.SZ', 1471.3210899)].

Maximum drawdown -40.00% versus -23.85% for the control. Worst calendar-year contribution 2024 at CNY -38,925.45.

Average exposure 41.40% versus 41.50%, two-sided annual turnover 20.486x versus 19.408x. Candidate fills 105, fees CNY 1,999.80 and slippage CNY 3,895.65.

Net ordinary return -38.925% versus -10.051%; double cost -38.803% versus -6.529%; delay -29.880% versus -10.836%.

The paired ordinary result did not favor the candidate by -28.875%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess. The frozen history has prior exposure. A new prospective window would address that limitation.
