# TS96-04 · cash_start_2026

Independent CNY 100,000 cash start. Rust run `a1a79dde357c415d9cc953df322f29da`, archive `5ba1fa082f9e37ff55d58017fa437631da91014f961a5d43251e06bc46b758d4`.

4. **TS96-04** uses `J=median(A[t−19..t])` and positive path length `L=sum(|ln(P_i/P_{i−1})|, i=t−19..t)`. Set `q=max_i |ln(P_i/P_{i−1})| / L`. Compute the bottom `V` quintile among `U` with valid `J,q`, then require `D>0`. From these names take the intersection of the lower `T` and lower `J` halves, both cutoffs computed on that same subset. The control score is `g=D/(1+D)`. The candidate score is `2×I(q≤.20)+g`. This prioritizes a distributed path, with fallback to the common trend order if few qualify. Both arms retain prior names inside their pool up to rank `3K` under their own score, then fill by that score. This tests the distribution of movement across days at stock selection, independently of the market switches and duration rules. A large reversing move can also raise `q`. Audit priority-tier coverage and changed seats. Failure to differentiate selections or exceed the direct control defeats the claim.

The q≤0.20 tier covered 660/838 entry-pool name-formations and 72/72 selected seats. Against the g-only control, targets differed on 9/12 formations with 40 names in their summed symmetric differences. Net P&L CNY -12,420.66. Top five contributions in CNY [('603139.SH', 7854.832290449999), ('603637.SH', 6696.877452525001), ('000007.SZ', 4343.301936900003), ('002303.SZ', 4078.1501805749986), ('001216.SZ', 3755.695203450001)].

Maximum drawdown -30.73% versus -37.47% for the control. Worst calendar-year contribution 2026 at CNY -12,420.66.

Average exposure 94.88% versus 94.83%, two-sided annual turnover 21.657x versus 20.861x. Candidate fills 128, fees CNY 2,572.46 and slippage CNY 5,013.00.

Net ordinary return -12.421% versus -18.844%; double cost -15.913% versus -21.267%; delay -19.688% versus -22.878%.

The paired ordinary result favored the candidate by +6.423%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
