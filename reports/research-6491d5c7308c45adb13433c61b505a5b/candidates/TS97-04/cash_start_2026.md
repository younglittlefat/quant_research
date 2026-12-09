# TS97-04 路 cash_start_2026

Independent CNY 100,000 cash start. Rust run `92a040aa579843cca0a24574f9f4a5c6`, archive `9e4587a55615e6e08904a32adfc9050feffabeda160adfc84afdb541ce21ebb3`.

4. **TS97-04 · Down-candle amount concentration.** Require 20 rows `[t−19..t]` with finite positive raw `open` and `close` and finite nonnegative `amount`. Set `down_share = sum(amount_i × I(close_i < open_i))/sum(amount_i)` for a finite positive denominator. Flat candles enter the denominator only. Missing raw rows, including a halt with absent OHLC/amount, invalidate the feature. Do not carry adjusted prices into raw candles or insert synthetic zero amount. Prefer finite `down_share ≤ Q.50(down_share | E ∩ valid(down_share))`. The proxy assigns the session’s amount by candle direction and does not identify who bought or sold. Report lower-tier fallbacks, changes in size exposure and the paired net increment after friction. Similar deployment and a C3 miss would defeat the proposed improvement.

Targets differed on 12/12 formations. Gross P&L before fees and slippage was CNY -28,150.00 versus -23,500.20. Measured friction was CNY 6,413.08 versus 6,994.12. Mean formation-level selected float cap was CNY 10,000 x 278,670, versus 232,043. Preferred names took 72/72 cold seats, leaving 0 fallback seats. Net P&L CNY -34,563.08. Top five contributions in CNY [('002887.SZ', 3555.9664668), ('601996.SH', 3299.585091750001), ('002086.SZ', 2303.968697850003), ('603880.SH', 2194.738373025003), ('603519.SH', 1750.795903350003)].

Maximum drawdown -40.02% versus -38.65% for the control. Worst calendar-year contribution 2026 at CNY -34,563.08.

Average exposure 89.52% versus 94.38%, two-sided annual turnover 21.062x versus 21.889x. Candidate fills 123, fees CNY 2,299.75 and slippage CNY 4,113.33.

Net ordinary return -34.563% versus -30.494%; double cost -38.241% versus -34.018%; delay -32.725% versus -27.131%.

The paired ordinary result did not favor the candidate by -4.069%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
