# TS97-04 路 continuous_2020

Independent CNY 100,000 cash start. Rust run `cfb90c3ea55a49529e8bb2b755264467`, archive `894a2303d68e2b5b6efc315a2eb32c023dd036ffea2dfb4aef719504a78c245a`.

4. **TS97-04 · Down-candle amount concentration.** Require 20 rows `[t−19..t]` with finite positive raw `open` and `close` and finite nonnegative `amount`. Set `down_share = sum(amount_i × I(close_i < open_i))/sum(amount_i)` for a finite positive denominator. Flat candles enter the denominator only. Missing raw rows, including a halt with absent OHLC/amount, invalidate the feature. Do not carry adjusted prices into raw candles or insert synthetic zero amount. Prefer finite `down_share ≤ Q.50(down_share | E ∩ valid(down_share))`. The proxy assigns the session’s amount by candle direction and does not identify who bought or sold. Report lower-tier fallbacks, changes in size exposure and the paired net increment after friction. Similar deployment and a C3 miss would defeat the proposed improvement.

Targets differed on 84/84 formations. Gross P&L before fees and slippage was CNY 76,933.20 versus 162,043.71. Measured friction was CNY 83,060.87 versus 76,522.95. Mean formation-level selected float cap was CNY 10,000 x 198,885, versus 174,657. Preferred names took 504/504 cold seats, leaving 0 fallback seats. Net P&L CNY -6,127.67. Top five contributions in CNY [('603301.SH', 22066.350156900004), ('603917.SH', 22056.830841250005), ('605366.SH', 19150.254000150006), ('603499.SH', 15471.883991850002), ('002184.SZ', 11890.263994200004)].

Maximum drawdown -49.28% versus -50.28% for the control. Worst calendar-year contribution 2026 at CNY -64,798.95.

Average exposure 96.15% versus 94.62%, two-sided annual turnover 21.851x versus 21.213x. Candidate fills 949, fees CNY 30,261.44 and slippage CNY 52,799.43.

Net ordinary return -6.128% versus 85.521%; double cost -33.907% versus 28.905%; delay -18.289% versus 56.818%.

The paired ordinary result did not favor the candidate by -91.648%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
