# TS97-05 路 cash_start_2025

Independent CNY 100,000 cash start. Rust run `05acbd48649742fbbf3ad385947b8508`, archive `9714a4094ccabd78662adc410be6d6f872fa472086fffb18c0d35992139a67c4`.

5. **TS97-05 · Moderate amount-activity persistence.** Both arms apply the identical 02 breadth state every ten sessions. When ON, require 15 complete finite nonnegative `amount` observations `[t−14..t]`. For `d=t−9..t`, compute `r_d = amount_d / mean(amount[d−5..d−1])` with an arithmetic mean and every denominator strictly positive. Require all ten ratios finite. Prefer names for which at least five ratios lie in inclusive `[1.00, 1.75]`. A nonmissing zero current amount is a zero ratio if its denominator is valid. Missing frozen raw amount stays missing. No adjustment by price or external activity series enters either arm. This tests recurring moderate participation at a fixed portfolio-risk gate and skips isolated spikes as qualifying observations. If rank changes add friction without sufficient net excess, reject the activity hypothesis.

Targets differed on 18/25 formations. Gross P&L before fees and slippage was CNY 45,809.60 versus 22,871.00. Measured friction was CNY 15,401.39 versus 12,290.23. Preferred names took 90/90 cold seats, leaving 0 fallback seats. Breadth was ON at 18/25 closes. 2 OFF switches produced 10 filled sell orders. 3 re-entry switches produced 15 filled buys. 0 OFF sessions ended with equity, peaking at CNY 0.00. Incomplete exit orders by reason {}. Net P&L CNY 30,408.21. Top five contributions in CNY [('002278.SZ', 18411.6426408), ('000663.SZ', 6853.729314300006), ('002021.SZ', 6852.364751400006), ('603051.SH', 5930.696809615003), ('000554.SZ', 4848.2326758)].

Maximum drawdown -10.50% versus -16.19% for the control. Worst calendar-year contribution 2025 at CNY 30,408.21.

Average exposure 68.48% versus 69.04%, two-sided annual turnover 33.629x versus 31.060x. Candidate fills 172, fees CNY 5,188.96 and slippage CNY 10,212.43.

Net ordinary return 30.408% versus 10.581%; double cost 20.343% versus 1.348%; delay 17.970% versus 11.767%.

The paired ordinary result favored the candidate by +19.827%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess. The frozen history has prior exposure. A new prospective window would address that limitation.
