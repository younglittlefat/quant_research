# TS101-02 / cash_start_2024

Independent CNY 100,000 cash start. Rust run `59d5af4d088348a1ab206b8ac4298d2f`, archive `2f20508e32fd932134dcad6c2d75eafd110de8109e024548b2730ba71aab67bc`.

| `TS101-02 / TS101-02C` | Candidate keeps the `E40`/Q.25-pullback ordering but changes active seat count to `K_t=floor(5×min(1,B_t/B*))`, where `B_t=count(eligible ∩ valid D40 ∩ {D40>0}) / count(eligible)`; if valid-D40 coverage is below 90% of eligible names, `K_t=0`. Control uses the same selector ordering with fixed `K=5`. | `B* = 0.55 / 0.65 / 0.75`; pullback fixed at Q.25. |

Targets differed on 9/13 formations. Gross P&L before fees and slippage was CNY -5,148.00 versus -496.00. Measured friction was CNY 4,729.28 versus 7,840.09. Vacant seat-formations 26 versus 0 for the control. Net P&L CNY -9,877.28. Top five contributions in CNY [('003042.SZ', 8885.797576200004), ('603028.SH', 7078.328993250001), ('600615.SH', 3499.6296159000017), ('603320.SH', 2081.362630499999), ('001311.SZ', 1773.0607980000045)].

Maximum drawdown -27.29% versus -33.26% for the control. Worst calendar-year contribution 2024 at CNY -9,877.28.

Average exposure 52.93% versus 91.87%, two-sided annual turnover 13.679x versus 23.355x. Candidate fills 70, fees CNY 1,629.57 and slippage CNY 3,099.71.

Net ordinary return -9.877% versus -8.336%; double cost -6.215% versus -8.336%; delay -23.618% versus -25.192%.

The paired ordinary result did not favor the candidate by -1.541%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, neighbors, loo. The frozen history has prior exposure. A new prospective window would address that limitation.
