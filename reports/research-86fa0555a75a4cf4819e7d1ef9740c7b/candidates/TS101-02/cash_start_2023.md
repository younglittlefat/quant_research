# TS101-02 / cash_start_2023

Independent CNY 100,000 cash start. Rust run `3a046665dc2f4e9da0d0f6d3a58cf2d4`, archive `a6f43587346b071dd3cb7523e94c631d3c17d21dd8d24c17839763cfd43fcdda`.

| `TS101-02 / TS101-02C` | Candidate keeps the `E40`/Q.25-pullback ordering but changes active seat count to `K_t=floor(5×min(1,B_t/B*))`, where `B_t=count(eligible ∩ valid D40 ∩ {D40>0}) / count(eligible)`; if valid-D40 coverage is below 90% of eligible names, `K_t=0`. Control uses the same selector ordering with fixed `K=5`. | `B* = 0.55 / 0.65 / 0.75`; pullback fixed at Q.25. |

Targets differed on 12/13 formations. Gross P&L before fees and slippage was CNY 16,687.80 versus 23,098.82. Measured friction was CNY 6,236.76 versus 10,506.26. Vacant seat-formations 26 versus 0 for the control. Net P&L CNY 10,451.04. Top five contributions in CNY [('002921.SZ', 3567.2643562500048), ('002862.SZ', 2354.7141130499976), ('603219.SH', 2099.9899725000023), ('002888.SZ', 2034.5507426250047), ('600455.SH', 1498.5698412000033)].

Maximum drawdown -10.13% versus -10.98% for the control. Worst calendar-year contribution 2023 at CNY 10,451.04.

Average exposure 58.27% versus 96.79%, two-sided annual turnover 14.791x versus 24.156x. Candidate fills 75, fees CNY 2,308.63 and slippage CNY 3,928.13.

Net ordinary return 10.451% versus 12.593%; double cost 6.583% versus 6.344%; delay 10.958% versus 12.162%.

The paired ordinary result did not favor the candidate by -2.142%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
