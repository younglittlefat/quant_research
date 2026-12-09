# TS103-04 / continuous_2020

Independent CNY 100,000 cash start. Rust run `b9dc62fe22d44bfb849e5c5955a74fa4`, archive `1a649911ebba3a52f139767f9015d0cb2802025a78d44a4a61b124d828e7d59d`.

| `TS103-04 / TS103-04C` | `Kmax=5` — small-pool breadth scaling | Apply the `TS99-01` priority (`Epb`, then remaining `E40`) and set `B_small=|X40|/|S40|`, `K_t=floor(5×min(1,B_small/B_s*))`. If `S40` is empty, or `|U40|<0.90×eligible_count`, set `K_t=0`. Keep each occupied seat at `1/5`; excess cash stays uninvested. Freeze `B_s*=0.35` from the pre-return close-only exposure calibration: 83.66% mean gross target exposure, within the requested 80–88% range. | Promoted `TS99-01`, fixed `K=5`, same `Epb`-then-`E40` priority. | `B_s*=0.25 / 0.35 / 0.45`; `pullback_q=0.25` fixed. |

Targets differed on 24/84 formations. Gross P&L before fees and slippage was CNY 338,445.20 versus 648,443.30. Measured friction was CNY 110,839.95 versus 197,689.13. Vacant seat-formations 52 versus 0 for the control. Net P&L CNY 227,605.25. Top five contributions in CNY [('002084.SZ', 58814.26398750002), ('605100.SH', 39019.137280575014), ('002614.SZ', 27104.642594925015), ('000017.SZ', 25396.13470980001), ('600889.SH', 22830.39559445001)].

Maximum drawdown -46.76% versus -48.96% for the control. Worst calendar-year contribution 2026 at CNY -36,762.98.

Average exposure 85.14% versus 97.49%, two-sided annual turnover 19.933x versus 22.754x. Candidate fills 709, fees CNY 39,886.71 and slippage CNY 70,953.24.

Net ordinary return 227.605% versus 450.754%; double cost 134.504% versus 271.283%; delay 129.429% versus 274.473%.

The paired ordinary result did not favor the candidate by -223.149%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
