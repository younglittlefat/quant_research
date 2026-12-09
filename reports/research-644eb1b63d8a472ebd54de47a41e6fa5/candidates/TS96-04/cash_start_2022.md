# TS96-04 · cash_start_2022

Independent CNY 100,000 cash start. Rust run `ee9aaf267f524d3d9500950c4eb00046`, archive `b0c739b9050809b0237cce048a1bf3763bff4d7027b7a39800008855c4e71441`.

4. **TS96-04** uses `J=median(A[t−19..t])` and positive path length `L=sum(|ln(P_i/P_{i−1})|, i=t−19..t)`. Set `q=max_i |ln(P_i/P_{i−1})| / L`. Compute the bottom `V` quintile among `U` with valid `J,q`, then require `D>0`. From these names take the intersection of the lower `T` and lower `J` halves, both cutoffs computed on that same subset. The control score is `g=D/(1+D)`. The candidate score is `2×I(q≤.20)+g`. This prioritizes a distributed path, with fallback to the common trend order if few qualify. Both arms retain prior names inside their pool up to rank `3K` under their own score, then fill by that score. This tests the distribution of movement across days at stock selection, independently of the market switches and duration rules. A large reversing move can also raise `q`. Audit priority-tier coverage and changed seats. Failure to differentiate selections or exceed the direct control defeats the claim.

The q≤0.20 tier covered 942/1211 entry-pool name-formations and 78/78 selected seats. Against the g-only control, targets differed on 10/13 formations with 30 names in their summed symmetric differences. Net P&L CNY 10,296.38. Top five contributions in CNY [('000965.SZ', 27345.47633685), ('605366.SH', 13123.215183000004), ('000628.SZ', 8374.3251634), ('603332.SH', 6465.937839450006), ('603388.SH', 3581.947183500002)].

Maximum drawdown -25.92% versus -24.80% for the control. Worst calendar-year contribution 2022 at CNY 10,296.38.

Average exposure 94.04% versus 94.43%, two-sided annual turnover 21.117x versus 21.448x. Candidate fills 135, fees CNY 3,570.34 and slippage CNY 5,830.28.

Net ordinary return 10.296% versus 23.251%; double cost 5.223% versus 18.556%; delay 20.305% versus 37.920%.

The paired ordinary result did not favor the candidate by -12.955%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
