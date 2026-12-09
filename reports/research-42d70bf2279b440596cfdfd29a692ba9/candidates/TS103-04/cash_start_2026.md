# TS103-04 / cash_start_2026

Independent CNY 100,000 cash start. Rust run `7d3b2f97df9e464e8db9bb1e257d9f69`, archive `c275f44e50d64d1147e0ded88f93cf088d58e747ab65551dbd5ecaa2684ea1c1`.

| `TS103-04 / TS103-04C` | `Kmax=5` — small-pool breadth scaling | Apply the `TS99-01` priority (`Epb`, then remaining `E40`) and set `B_small=|X40|/|S40|`, `K_t=floor(5×min(1,B_small/B_s*))`. If `S40` is empty, or `|U40|<0.90×eligible_count`, set `K_t=0`. Keep each occupied seat at `1/5`; excess cash stays uninvested. Freeze `B_s*=0.35` from the pre-return close-only exposure calibration: 83.66% mean gross target exposure, within the requested 80–88% range. | Promoted `TS99-01`, fixed `K=5`, same `Epb`-then-`E40` priority. | `B_s*=0.25 / 0.35 / 0.45`; `pullback_q=0.25` fixed. |

Targets differed on 5/12 formations. Gross P&L before fees and slippage was CNY -25,642.60 versus -37,124.70. Measured friction was CNY 5,219.46 versus 6,251.49. Vacant seat-formations 14 versus 0 for the control. Net P&L CNY -30,862.06. Top five contributions in CNY [('002887.SZ', 4741.288622399999), ('600322.SH', 3247.0784725500043), ('002952.SZ', 2911.3207515000013), ('603880.SH', 2845.9340624250012), ('002107.SZ', 2582.3559993750027)].

Maximum drawdown -39.17% versus -52.33% for the control. Worst calendar-year contribution 2026 at CNY -30,862.06.

Average exposure 69.94% versus 87.76%, two-sided annual turnover 16.428x versus 21.223x. Candidate fills 80, fees CNY 1,808.07 and slippage CNY 3,411.38.

Net ordinary return -30.862% versus -43.376%; double cost -33.522% versus -46.452%; delay -25.923% versus -35.772%.

The paired ordinary result favored the candidate by +12.514%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
