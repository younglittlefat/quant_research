# TS103-04 / cash_start_2021

Independent CNY 100,000 cash start. Rust run `e1b176cc6ae148e397f3fb104a429042`, archive `e9c27d02c5a5c988f357b43776ae4b3ebd31fab18eb64f197aff5d53e7d2c48f`.

| `TS103-04 / TS103-04C` | `Kmax=5` — small-pool breadth scaling | Apply the `TS99-01` priority (`Epb`, then remaining `E40`) and set `B_small=|X40|/|S40|`, `K_t=floor(5×min(1,B_small/B_s*))`. If `S40` is empty, or `|U40|<0.90×eligible_count`, set `K_t=0`. Keep each occupied seat at `1/5`; excess cash stays uninvested. Freeze `B_s*=0.35` from the pre-return close-only exposure calibration: 83.66% mean gross target exposure, within the requested 80–88% range. | Promoted `TS99-01`, fixed `K=5`, same `Epb`-then-`E40` priority. | `B_s*=0.25 / 0.35 / 0.45`; `pullback_q=0.25` fixed. |

Targets differed on 3/13 formations. Gross P&L before fees and slippage was CNY 24,482.20 versus 38,407.20. Measured friction was CNY 9,035.88 versus 10,757.11. Vacant seat-formations 6 versus 0 for the control. Net P&L CNY 15,446.32. Top five contributions in CNY [('002931.SZ', 6230.438750400001), ('002774.SZ', 5404.606087349998), ('600992.SH', 4929.371291200002), ('603086.SH', 4204.749448900004), ('605080.SH', 3871.5319716000004)].

Maximum drawdown -16.71% versus -16.87% for the control. Worst calendar-year contribution 2021 at CNY 15,446.32.

Average exposure 87.08% versus 96.73%, two-sided annual turnover 21.780x versus 24.132x. Candidate fills 111, fees CNY 3,503.71 and slippage CNY 5,532.17.

Net ordinary return 15.446% versus 27.650%; double cost 9.793% versus 20.062%; delay 22.639% versus 32.501%.

The paired ordinary result did not favor the candidate by -12.204%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
