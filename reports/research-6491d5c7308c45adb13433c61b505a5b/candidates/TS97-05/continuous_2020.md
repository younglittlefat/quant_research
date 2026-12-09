# TS97-05 路 continuous_2020

Independent CNY 100,000 cash start. Rust run `cfb90c3ea55a49529e8bb2b755264467`, archive `894a2303d68e2b5b6efc315a2eb32c023dd036ffea2dfb4aef719504a78c245a`.

5. **TS97-05 · Moderate amount-activity persistence.** Both arms apply the identical 02 breadth state every ten sessions. When ON, require 15 complete finite nonnegative `amount` observations `[t−14..t]`. For `d=t−9..t`, compute `r_d = amount_d / mean(amount[d−5..d−1])` with an arithmetic mean and every denominator strictly positive. Require all ten ratios finite. Prefer names for which at least five ratios lie in inclusive `[1.00, 1.75]`. A nonmissing zero current amount is a zero ratio if its denominator is valid. Missing frozen raw amount stays missing. No adjustment by price or external activity series enters either arm. This tests recurring moderate participation at a fixed portfolio-risk gate and skips isolated spikes as qualifying observations. If rank changes add friction without sufficient net excess, reject the activity hypothesis.

Targets differed on 100/168 formations. Gross P&L before fees and slippage was CNY 72,776.18 versus 93,544.76. Measured friction was CNY 89,928.62 versus 84,225.95. Preferred names took 500/500 cold seats, leaving 0 fallback seats. Breadth was ON at 100/168 closes. 18 OFF switches produced 89 filled sell orders. 17 re-entry switches produced 85 filled buys. 10 OFF sessions ended with equity, peaking at CNY 30,312.00. Incomplete exit orders by reason {'frozen_formation': 1}. Net P&L CNY -17,152.44. Top five contributions in CNY [('000856.SZ', 21801.44429), ('002902.SZ', 13730.86995990001), ('000004.SZ', 12618.0910008), ('002278.SZ', 10890.080575050011), ('002996.SZ', 7666.693375949999)].

Maximum drawdown -55.43% versus -34.87% for the control. Worst calendar-year contribution 2024 at CNY -54,762.23.

Average exposure 57.67% versus 57.51%, two-sided annual turnover 26.899x versus 25.456x. Candidate fills 964, fees CNY 33,158.30 and slippage CNY 56,770.32.

Net ordinary return -17.152% versus 9.319%; double cost -46.039% versus -23.720%; delay -14.653% versus 2.691%.

The paired ordinary result did not favor the candidate by -26.471%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess. The frozen history has prior exposure. A new prospective window would address that limitation.
