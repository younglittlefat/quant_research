# TS103-04 / cash_start_2022

Independent CNY 100,000 cash start. Rust run `105509d75d664f4199fcdff3689a72c5`, archive `9c1a7000eb3ac0b2effbbf338cefa3ba9c3f162debe3c61f1bb0dde97a93e9b1`.

| `TS103-04 / TS103-04C` | `Kmax=5` — small-pool breadth scaling | Apply the `TS99-01` priority (`Epb`, then remaining `E40`) and set `B_small=|X40|/|S40|`, `K_t=floor(5×min(1,B_small/B_s*))`. If `S40` is empty, or `|U40|<0.90×eligible_count`, set `K_t=0`. Keep each occupied seat at `1/5`; excess cash stays uninvested. Freeze `B_s*=0.35` from the pre-return close-only exposure calibration: 83.66% mean gross target exposure, within the requested 80–88% range. | Promoted `TS99-01`, fixed `K=5`, same `Epb`-then-`E40` priority. | `B_s*=0.25 / 0.35 / 0.45`; `pullback_q=0.25` fixed. |

Targets differed on 3/13 formations. Gross P&L before fees and slippage was CNY 15,811.20 versus 33,909.00. Measured friction was CNY 8,839.22 versus 10,715.00. Vacant seat-formations 6 versus 0 for the control. Net P&L CNY 6,971.98. Top five contributions in CNY [('000892.SZ', 12924.2281536), ('002997.SZ', 4238.851045000003), ('002879.SZ', 3639.373145100001), ('603356.SH', 3458.450563100002), ('000608.SZ', 3370.6615770000017)].

Maximum drawdown -21.94% versus -23.69% for the control. Worst calendar-year contribution 2022 at CNY 6,971.98.

Average exposure 87.37% versus 96.82%, two-sided annual turnover 22.002x versus 24.309x. Candidate fills 112, fees CNY 3,392.98 and slippage CNY 5,446.23.

Net ordinary return 6.972% versus 23.194%; double cost 1.295% versus 14.422%; delay 3.773% versus 13.405%.

The paired ordinary result did not favor the candidate by -16.222%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
