# TS101-02 / cash_start_2022

Independent CNY 100,000 cash start. Rust run `81ae3bbf785c4eb0adf54bfb230d0f98`, archive `01dc7eaf206ee04bf67931fe6078cd4aeed5196fff7c0d0ab3bc2afdacae5c16`.

| `TS101-02 / TS101-02C` | Candidate keeps the `E40`/Q.25-pullback ordering but changes active seat count to `K_t=floor(5×min(1,B_t/B*))`, where `B_t=count(eligible ∩ valid D40 ∩ {D40>0}) / count(eligible)`; if valid-D40 coverage is below 90% of eligible names, `K_t=0`. Control uses the same selector ordering with fixed `K=5`. | `B* = 0.55 / 0.65 / 0.75`; pullback fixed at Q.25. |

Targets differed on 10/13 formations. Gross P&L before fees and slippage was CNY -3,119.00 versus 33,909.00. Measured friction was CNY 5,181.26 versus 10,715.00. Vacant seat-formations 27 versus 0 for the control. Net P&L CNY -8,300.26. Top five contributions in CNY [('603356.SH', 3458.450563100002), ('002879.SZ', 3336.0920496750005), ('603209.SH', 2615.157054450002), ('603949.SH', 2595.426458400001), ('002982.SZ', 2329.4249414999986)].

Maximum drawdown -16.08% versus -23.69% for the control. Worst calendar-year contribution 2022 at CNY -8,300.26.

Average exposure 55.74% versus 96.82%, two-sided annual turnover 13.879x versus 24.309x. Candidate fills 72, fees CNY 1,959.37 and slippage CNY 3,221.90.

Net ordinary return -8.300% versus 23.194%; double cost -11.433% versus 14.422%; delay -7.926% versus 13.405%.

The paired ordinary result did not favor the candidate by -31.494%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
