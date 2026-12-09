# TS103-04 / cash_start_2025

Independent CNY 100,000 cash start. Rust run `68a7ea2799a34950ac53bbd94dbe01ca`, archive `9e7693ea71119e3bfeceec410de0049f04f1d918faef02a1b140fe258cae44cd`.

| `TS103-04 / TS103-04C` | `Kmax=5` — small-pool breadth scaling | Apply the `TS99-01` priority (`Epb`, then remaining `E40`) and set `B_small=|X40|/|S40|`, `K_t=floor(5×min(1,B_small/B_s*))`. If `S40` is empty, or `|U40|<0.90×eligible_count`, set `K_t=0`. Keep each occupied seat at `1/5`; excess cash stays uninvested. Freeze `B_s*=0.35` from the pre-return close-only exposure calibration: 83.66% mean gross target exposure, within the requested 80–88% range. | Promoted `TS99-01`, fixed `K=5`, same `Epb`-then-`E40` priority. | `B_s*=0.25 / 0.35 / 0.45`; `pullback_q=0.25` fixed. |

Targets differed on 2/13 formations. Gross P&L before fees and slippage was CNY 64,200.00 versus 51,916.00. Measured friction was CNY 10,320.23 versus 9,563.27. Vacant seat-formations 4 versus 0 for the control. Net P&L CNY 53,879.77. Top five contributions in CNY [('000633.SZ', 7661.918729250001), ('003023.SZ', 7136.1132335999955), ('000010.SZ', 5869.783614375003), ('603900.SH', 5540.544649574999), ('603316.SH', 5174.685883575003)].

Maximum drawdown -22.56% versus -21.63% for the control. Worst calendar-year contribution 2025 at CNY 53,879.77.

Average exposure 93.19% versus 91.23%, two-sided annual turnover 20.755x versus 20.316x. Candidate fills 107, fees CNY 3,739.20 and slippage CNY 6,581.03.

Net ordinary return 53.880% versus 42.353%; double cost 45.158% versus 34.809%; delay 49.694% versus 78.861%.

The paired ordinary result favored the candidate by +11.527%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
