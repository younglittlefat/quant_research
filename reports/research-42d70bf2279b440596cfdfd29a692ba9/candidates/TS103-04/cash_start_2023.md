# TS103-04 / cash_start_2023

Independent CNY 100,000 cash start. Rust run `c4ca112a36854651ab226ffcb1bc66be`, archive `8bb65ffafc7aa872154f9906763120a6e6caa95272b0aefeff8628033aba324d`.

| `TS103-04 / TS103-04C` | `Kmax=5` — small-pool breadth scaling | Apply the `TS99-01` priority (`Epb`, then remaining `E40`) and set `B_small=|X40|/|S40|`, `K_t=floor(5×min(1,B_small/B_s*))`. If `S40` is empty, or `|U40|<0.90×eligible_count`, set `K_t=0`. Keep each occupied seat at `1/5`; excess cash stays uninvested. Freeze `B_s*=0.35` from the pre-return close-only exposure calibration: 83.66% mean gross target exposure, within the requested 80–88% range. | Promoted `TS99-01`, fixed `K=5`, same `Epb`-then-`E40` priority. | `B_s*=0.25 / 0.35 / 0.45`; `pullback_q=0.25` fixed. |

Targets differed on 3/13 formations. Gross P&L before fees and slippage was CNY 20,673.82 versus 23,098.82. Measured friction was CNY 9,579.63 versus 10,506.26. Vacant seat-formations 5 versus 0 for the control. Net P&L CNY 11,094.19. Top five contributions in CNY [('002921.SZ', 3567.2643562500048), ('002853.SZ', 3081.120681600002), ('002862.SZ', 2354.7141130499976), ('603219.SH', 2309.9889697500025), ('002888.SZ', 2034.5507426250047)].

Maximum drawdown -10.78% versus -10.98% for the control. Worst calendar-year contribution 2023 at CNY 11,094.19.

Average exposure 89.04% versus 96.79%, two-sided annual turnover 22.272x versus 24.156x. Candidate fills 114, fees CNY 3,541.91 and slippage CNY 6,037.71.

Net ordinary return 11.094% versus 12.593%; double cost 5.488% versus 6.344%; delay 12.222% versus 12.162%.

The paired ordinary result did not favor the candidate by -1.498%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
