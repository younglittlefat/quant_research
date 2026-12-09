# TS103-04 / cash_start_2020

Independent CNY 100,000 cash start. Rust run `0463e292a8e44dee859c0b7af468b57b`, archive `8e1da4eb1cbb193c881ab9cf9ab5466ef3f7a53fc5f4bffa0b51a1b7587a6e61`.

| `TS103-04 / TS103-04C` | `Kmax=5` — small-pool breadth scaling | Apply the `TS99-01` priority (`Epb`, then remaining `E40`) and set `B_small=|X40|/|S40|`, `K_t=floor(5×min(1,B_small/B_s*))`. If `S40` is empty, or `|U40|<0.90×eligible_count`, set `K_t=0`. Keep each occupied seat at `1/5`; excess cash stays uninvested. Freeze `B_s*=0.35` from the pre-return close-only exposure calibration: 83.66% mean gross target exposure, within the requested 80–88% range. | Promoted `TS99-01`, fixed `K=5`, same `Epb`-then-`E40` priority. | `B_s*=0.25 / 0.35 / 0.45`; `pullback_q=0.25` fixed. |

Targets differed on 4/13 formations. Gross P&L before fees and slippage was CNY 34,129.60 versus 52,005.20. Measured friction was CNY 10,328.33 versus 11,999.57. Vacant seat-formations 9 versus 0 for the control. Net P&L CNY 23,801.27. Top five contributions in CNY [('002082.SZ', 14945.196966349999), ('603178.SH', 8405.367401600004), ('000782.SZ', 6307.3354848), ('603729.SH', 4744.560359500002), ('600379.SH', 3522.1420940000025)].

Maximum drawdown -18.31% versus -13.50% for the control. Worst calendar-year contribution 2020 at CNY 23,801.27.

Average exposure 84.39% versus 96.70%, two-sided annual turnover 21.241x versus 23.659x. Candidate fills 108, fees CNY 3,938.36 and slippage CNY 6,389.97.

Net ordinary return 23.801% versus 40.006%; double cost 17.449% versus 32.428%; delay 0.746% versus 10.086%.

The paired ordinary result did not favor the candidate by -16.204%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
