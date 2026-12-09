# TS97-04 路 cash_start_2023

Independent CNY 100,000 cash start. Rust run `cfaace6f50e74f5a832827400127399a`, archive `594465c71af063d693a4843bd7f2c58725ce3de7a79bc30dadfa6d5f165607ca`.

4. **TS97-04 · Down-candle amount concentration.** Require 20 rows `[t−19..t]` with finite positive raw `open` and `close` and finite nonnegative `amount`. Set `down_share = sum(amount_i × I(close_i < open_i))/sum(amount_i)` for a finite positive denominator. Flat candles enter the denominator only. Missing raw rows, including a halt with absent OHLC/amount, invalidate the feature. Do not carry adjusted prices into raw candles or insert synthetic zero amount. Prefer finite `down_share ≤ Q.50(down_share | E ∩ valid(down_share))`. The proxy assigns the session’s amount by candle direction and does not identify who bought or sold. Report lower-tier fallbacks, changes in size exposure and the paired net increment after friction. Similar deployment and a C3 miss would defeat the proposed improvement.

Targets differed on 13/13 formations. Gross P&L before fees and slippage was CNY 7,480.88 versus 20,541.00. Measured friction was CNY 8,849.36 versus 9,194.97. Mean formation-level selected float cap was CNY 10,000 x 189,370, versus 168,915. Preferred names took 78/78 cold seats, leaving 0 fallback seats. Net P&L CNY -1,368.48. Top five contributions in CNY [('000586.SZ', 2742.8751372999986), ('603038.SH', 2637.2326185750026), ('002823.SZ', 2508.820886550001), ('002970.SZ', 2310.7363510500018), ('003020.SZ', 2202.9048384000043)].

Maximum drawdown -15.73% versus -10.77% for the control. Worst calendar-year contribution 2023 at CNY -1,368.48.

Average exposure 96.04% versus 96.06%, two-sided annual turnover 23.018x versus 21.805x. Candidate fills 143, fees CNY 3,259.77 and slippage CNY 5,589.59.

Net ordinary return -1.368% versus 11.346%; double cost -6.493% versus 6.002%; delay 2.476% versus 12.855%.

The paired ordinary result did not favor the candidate by -12.715%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
