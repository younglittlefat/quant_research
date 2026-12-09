# TS97-04 路 cash_start_2025

Independent CNY 100,000 cash start. Rust run `05acbd48649742fbbf3ad385947b8508`, archive `9714a4094ccabd78662adc410be6d6f872fa472086fffb18c0d35992139a67c4`.

4. **TS97-04 · Down-candle amount concentration.** Require 20 rows `[t−19..t]` with finite positive raw `open` and `close` and finite nonnegative `amount`. Set `down_share = sum(amount_i × I(close_i < open_i))/sum(amount_i)` for a finite positive denominator. Flat candles enter the denominator only. Missing raw rows, including a halt with absent OHLC/amount, invalidate the feature. Do not carry adjusted prices into raw candles or insert synthetic zero amount. Prefer finite `down_share ≤ Q.50(down_share | E ∩ valid(down_share))`. The proxy assigns the session’s amount by candle direction and does not identify who bought or sold. Report lower-tier fallbacks, changes in size exposure and the paired net increment after friction. Similar deployment and a C3 miss would defeat the proposed improvement.

Targets differed on 13/13 formations. Gross P&L before fees and slippage was CNY 90,402.00 versus 121,317.60. Measured friction was CNY 9,137.87 versus 9,943.31. Mean formation-level selected float cap was CNY 10,000 x 217,088, versus 189,689. Preferred names took 78/78 cold seats, leaving 0 fallback seats. Net P&L CNY 81,264.13. Top five contributions in CNY [('001331.SZ', 47728.91870850001), ('002873.SZ', 6388.306538999999), ('001328.SZ', 4546.470591900003), ('003028.SZ', 3815.1916737000047), ('001380.SZ', 3698.6408833500045)].

Maximum drawdown -17.12% versus -19.18% for the control. Worst calendar-year contribution 2025 at CNY 81,264.13.

Average exposure 89.20% versus 96.96%, two-sided annual turnover 20.214x versus 20.883x. Candidate fills 127, fees CNY 3,153.98 and slippage CNY 5,983.88.

Net ordinary return 81.264% versus 111.374%; double cost 74.642% versus 103.658%; delay 92.112% versus 127.451%.

The paired ordinary result did not favor the candidate by -30.110%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
