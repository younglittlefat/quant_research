# TS97-04 路 cash_start_2022

Independent CNY 100,000 cash start. Rust run `9a44520e146d49ceae0a0f93d524788b`, archive `727faf0078d500f7f113e4b97b4e6885a6b2a7aade9ed22cd709277438243fd8`.

4. **TS97-04 · Down-candle amount concentration.** Require 20 rows `[t−19..t]` with finite positive raw `open` and `close` and finite nonnegative `amount`. Set `down_share = sum(amount_i × I(close_i < open_i))/sum(amount_i)` for a finite positive denominator. Flat candles enter the denominator only. Missing raw rows, including a halt with absent OHLC/amount, invalidate the feature. Do not carry adjusted prices into raw candles or insert synthetic zero amount. Prefer finite `down_share ≤ Q.50(down_share | E ∩ valid(down_share))`. The proxy assigns the session’s amount by candle direction and does not identify who bought or sold. Report lower-tier fallbacks, changes in size exposure and the paired net increment after friction. Similar deployment and a C3 miss would defeat the proposed improvement.

Targets differed on 13/13 formations. Gross P&L before fees and slippage was CNY 10,356.04 versus -7,265.22. Measured friction was CNY 10,061.52 versus 7,646.82. Mean formation-level selected float cap was CNY 10,000 x 175,680, versus 153,719. Preferred names took 78/78 cold seats, leaving 0 fallback seats. Net P&L CNY 294.52. Top five contributions in CNY [('002693.SZ', 6302.555430300002), ('002997.SZ', 3853.5009500000033), ('000985.SZ', 2904.8796364499995), ('002993.SZ', 2868.634060625002), ('603949.SH', 2423.801376000002)].

Maximum drawdown -23.97% versus -23.54% for the control. Worst calendar-year contribution 2022 at CNY 294.52.

Average exposure 95.90% versus 88.33%, two-sided annual turnover 23.692x versus 20.993x. Candidate fills 146, fees CNY 3,807.56 and slippage CNY 6,253.96.

Net ordinary return 0.295% versus -14.912%; double cost -5.616% versus -18.952%; delay 4.173% versus -11.292%.

The paired ordinary result favored the candidate by +15.207%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
