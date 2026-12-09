# TS97-04 路 cash_start_2024

Independent CNY 100,000 cash start. Rust run `a00ca1ca7ce94495be6d9d9596d97f84`, archive `602c97d63390edba29e13c598565a4bf8d6da57b76581f82d217e82ff1991eb1`.

4. **TS97-04 · Down-candle amount concentration.** Require 20 rows `[t−19..t]` with finite positive raw `open` and `close` and finite nonnegative `amount`. Set `down_share = sum(amount_i × I(close_i < open_i))/sum(amount_i)` for a finite positive denominator. Flat candles enter the denominator only. Missing raw rows, including a halt with absent OHLC/amount, invalidate the feature. Do not carry adjusted prices into raw candles or insert synthetic zero amount. Prefer finite `down_share ≤ Q.50(down_share | E ∩ valid(down_share))`. The proxy assigns the session’s amount by candle direction and does not identify who bought or sold. Report lower-tier fallbacks, changes in size exposure and the paired net increment after friction. Similar deployment and a C3 miss would defeat the proposed improvement.

Targets differed on 13/13 formations. Gross P&L before fees and slippage was CNY -5,306.80 versus 4,987.60. Measured friction was CNY 7,394.35 versus 7,703.03. Mean formation-level selected float cap was CNY 10,000 x 196,804, versus 178,973. Preferred names took 78/78 cold seats, leaving 0 fallback seats. Net P&L CNY -12,701.15. Top five contributions in CNY [('002622.SZ', 6443.9873639250045), ('600818.SH', 5879.842950000004), ('002762.SZ', 4956.567126525001), ('002114.SZ', 4806.347644350002), ('002012.SZ', 4519.325378100002)].

Maximum drawdown -34.64% versus -35.80% for the control. Worst calendar-year contribution 2024 at CNY -12,701.15.

Average exposure 95.32% versus 95.38%, two-sided annual turnover 22.850x versus 23.242x. Candidate fills 144, fees CNY 2,580.41 and slippage CNY 4,813.93.

Net ordinary return -12.701% versus -2.715%; double cost -14.437% versus -5.490%; delay -21.825% versus -20.134%.

The paired ordinary result did not favor the candidate by -9.986%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
