# TS97-04 路 cash_start_2020

Independent CNY 100,000 cash start. Rust run `2d39327520554bcfa0248de9bb9d1a97`, archive `2d254f1c3d85506f964c192bd0c1d93c4da99a85d6ed705a94b8e1b62bcb49ca`.

4. **TS97-04 · Down-candle amount concentration.** Require 20 rows `[t−19..t]` with finite positive raw `open` and `close` and finite nonnegative `amount`. Set `down_share = sum(amount_i × I(close_i < open_i))/sum(amount_i)` for a finite positive denominator. Flat candles enter the denominator only. Missing raw rows, including a halt with absent OHLC/amount, invalidate the feature. Do not carry adjusted prices into raw candles or insert synthetic zero amount. Prefer finite `down_share ≤ Q.50(down_share | E ∩ valid(down_share))`. The proxy assigns the session’s amount by candle direction and does not identify who bought or sold. Report lower-tier fallbacks, changes in size exposure and the paired net increment after friction. Similar deployment and a C3 miss would defeat the proposed improvement.

Targets differed on 13/13 formations. Gross P&L before fees and slippage was CNY 35,748.60 versus 28,541.40. Measured friction was CNY 12,144.69 versus 11,714.79. Mean formation-level selected float cap was CNY 10,000 x 167,885, versus 148,247. Preferred names took 78/78 cold seats, leaving 0 fallback seats. Net P&L CNY 23,603.91. Top five contributions in CNY [('603301.SH', 22066.350156900004), ('002723.SZ', 7902.281924100003), ('002835.SZ', 7549.027468800007), ('603527.SH', 5652.664866000003), ('002560.SZ', 4971.026104800003)].

Maximum drawdown -21.04% versus -21.40% for the control. Worst calendar-year contribution 2020 at CNY 23,603.91.

Average exposure 97.37% versus 96.14%, two-sided annual turnover 23.547x versus 23.290x. Candidate fills 146, fees CNY 4,644.03 and slippage CNY 7,500.66.

Net ordinary return 23.604% versus 16.827%; double cost 17.074% versus 9.994%; delay 14.863% versus 12.385%.

The paired ordinary result favored the candidate by +6.777%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
