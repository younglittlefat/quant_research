# TS97-05 路 cash_start_2026

Independent CNY 100,000 cash start. Rust run `92a040aa579843cca0a24574f9f4a5c6`, archive `9e4587a55615e6e08904a32adfc9050feffabeda160adfc84afdb541ce21ebb3`.

5. **TS97-05 · Moderate amount-activity persistence.** Both arms apply the identical 02 breadth state every ten sessions. When ON, require 15 complete finite nonnegative `amount` observations `[t−14..t]`. For `d=t−9..t`, compute `r_d = amount_d / mean(amount[d−5..d−1])` with an arithmetic mean and every denominator strictly positive. Require all ten ratios finite. Prefer names for which at least five ratios lie in inclusive `[1.00, 1.75]`. A nonmissing zero current amount is a zero ratio if its denominator is valid. Missing frozen raw amount stays missing. No adjustment by price or external activity series enters either arm. This tests recurring moderate participation at a fixed portfolio-risk gate and skips isolated spikes as qualifying observations. If rank changes add friction without sufficient net excess, reject the activity hypothesis.

Targets differed on 10/23 formations. Gross P&L before fees and slippage was CNY -5,366.00 versus -4,415.20. Measured friction was CNY 7,134.20 versus 6,998.92. Preferred names took 50/50 cold seats, leaving 0 fallback seats. Breadth was ON at 10/23 closes. 3 OFF switches produced 15 filled sell orders. 2 re-entry switches produced 10 filled buys. 0 OFF sessions ended with equity, peaking at CNY 0.00. Incomplete exit orders by reason {}. Net P&L CNY -12,500.20. Top five contributions in CNY [('002742.SZ', 3914.4989327250046), ('605258.SH', 3078.1514681999997), ('603165.SH', 2209.3642966500033), ('002524.SZ', 1409.0879450250027), ('600831.SH', 1260.3310101000025)].

Maximum drawdown -18.31% versus -18.03% for the control. Worst calendar-year contribution 2026 at CNY -12,500.20.

Average exposure 43.45% versus 42.94%, two-sided annual turnover 21.075x versus 20.401x. Candidate fills 100, fees CNY 2,430.89 and slippage CNY 4,703.31.

Net ordinary return -12.500% versus -11.414%; double cost -16.673% versus -15.209%; delay -7.773% versus -14.511%.

The paired ordinary result did not favor the candidate by -1.086%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess. The frozen history has prior exposure. A new prospective window would address that limitation.
