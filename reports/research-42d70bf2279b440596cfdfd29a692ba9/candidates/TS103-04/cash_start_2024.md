# TS103-04 / cash_start_2024

Independent CNY 100,000 cash start. Rust run `f268075af88f49b592e873083ebfee20`, archive `8e708f79c46aecf5d23a3c36f008461a2dc9bdcfbade32ffb2b0bc4c5a836915`.

| `TS103-04 / TS103-04C` | `Kmax=5` — small-pool breadth scaling | Apply the `TS99-01` priority (`Epb`, then remaining `E40`) and set `B_small=|X40|/|S40|`, `K_t=floor(5×min(1,B_small/B_s*))`. If `S40` is empty, or `|U40|<0.90×eligible_count`, set `K_t=0`. Keep each occupied seat at `1/5`; excess cash stays uninvested. Freeze `B_s*=0.35` from the pre-return close-only exposure calibration: 83.66% mean gross target exposure, within the requested 80–88% range. | Promoted `TS99-01`, fixed `K=5`, same `Epb`-then-`E40` priority. | `B_s*=0.25 / 0.35 / 0.45`; `pullback_q=0.25` fixed. |

Targets differed on 5/13 formations. Gross P&L before fees and slippage was CNY -2,178.00 versus -496.00. Measured friction was CNY 5,484.42 versus 7,840.09. Vacant seat-formations 18 versus 0 for the control. Net P&L CNY -7,662.42. Top five contributions in CNY [('003042.SZ', 8885.797576200004), ('603028.SH', 6134.55179415), ('603839.SH', 4801.859010750001), ('002811.SZ', 4327.67931435), ('002365.SZ', 3938.9233515000033)].

Maximum drawdown -32.47% versus -33.26% for the control. Worst calendar-year contribution 2024 at CNY -7,662.42.

Average exposure 63.24% versus 91.87%, two-sided annual turnover 16.435x versus 23.355x. Candidate fills 85, fees CNY 1,903.75 and slippage CNY 3,580.67.

Net ordinary return -7.662% versus -8.336%; double cost -5.310% versus -8.336%; delay -24.330% versus -25.192%.

The paired ordinary result favored the candidate by +0.674%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
