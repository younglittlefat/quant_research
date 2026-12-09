# TS97-04 路 cash_start_2021

Independent CNY 100,000 cash start. Rust run `3c50d25d9318452f87ca481833ceea3f`, archive `ea5be5ceb22232c45d9e0443358b8b911f6ae5dcd9e85218d00764b36a06c56d`.

4. **TS97-04 · Down-candle amount concentration.** Require 20 rows `[t−19..t]` with finite positive raw `open` and `close` and finite nonnegative `amount`. Set `down_share = sum(amount_i × I(close_i < open_i))/sum(amount_i)` for a finite positive denominator. Flat candles enter the denominator only. Missing raw rows, including a halt with absent OHLC/amount, invalidate the feature. Do not carry adjusted prices into raw candles or insert synthetic zero amount. Prefer finite `down_share ≤ Q.50(down_share | E ∩ valid(down_share))`. The proxy assigns the session’s amount by candle direction and does not identify who bought or sold. Report lower-tier fallbacks, changes in size exposure and the paired net increment after friction. Similar deployment and a C3 miss would defeat the proposed improvement.

Targets differed on 13/13 formations. Gross P&L before fees and slippage was CNY 4,117.10 versus -2,844.54. Measured friction was CNY 9,015.77 versus 8,282.10. Mean formation-level selected float cap was CNY 10,000 x 166,465, versus 151,964. Preferred names took 78/78 cold seats, leaving 0 fallback seats. Net P&L CNY -4,898.67. Top five contributions in CNY [('603662.SH', 6914.042273600003), ('002184.SZ', 4689.084031200002), ('600889.SH', 4200.359112600003), ('603036.SH', 3182.5246907500023), ('002748.SZ', 2948.6565251000006)].

Maximum drawdown -26.74% versus -17.53% for the control. Worst calendar-year contribution 2021 at CNY -4,898.67.

Average exposure 95.87% versus 94.31%, two-sided annual turnover 22.602x versus 23.057x. Candidate fills 141, fees CNY 3,474.18 and slippage CNY 5,541.60.

Net ordinary return -4.899% versus -11.127%; double cost -9.199% versus -16.062%; delay -3.140% versus -7.826%.

The paired ordinary result favored the candidate by +6.228%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
