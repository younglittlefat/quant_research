# TS96-04 · cash_start_2020

Independent CNY 100,000 cash start. Rust run `32f36aa4f19049fe948c7db566507548`, archive `e5c0e84254bfec4349e4c8fbbf9c26e1d97a8a0399a93ec9d105e7db3f1900f3`.

4. **TS96-04** uses `J=median(A[t−19..t])` and positive path length `L=sum(|ln(P_i/P_{i−1})|, i=t−19..t)`. Set `q=max_i |ln(P_i/P_{i−1})| / L`. Compute the bottom `V` quintile among `U` with valid `J,q`, then require `D>0`. From these names take the intersection of the lower `T` and lower `J` halves, both cutoffs computed on that same subset. The control score is `g=D/(1+D)`. The candidate score is `2×I(q≤.20)+g`. This prioritizes a distributed path, with fallback to the common trend order if few qualify. Both arms retain prior names inside their pool up to rank `3K` under their own score, then fill by that score. This tests the distribution of movement across days at stock selection, independently of the market switches and duration rules. A large reversing move can also raise `q`. Audit priority-tier coverage and changed seats. Failure to differentiate selections or exceed the direct control defeats the claim.

The q≤0.20 tier covered 775/982 entry-pool name-formations and 78/78 selected seats. Against the g-only control, targets differed on 11/13 formations with 44 names in their summed symmetric differences. Net P&L CNY -4,900.56. Top five contributions in CNY [('600121.SH', 13359.807041700002), ('002723.SZ', 6146.219274300003), ('603915.SH', 5767.5929548), ('002960.SZ', 5082.322759999999), ('000821.SZ', 4275.0745411000025)].

Maximum drawdown -20.81% versus -27.93% for the control. Worst calendar-year contribution 2020 at CNY -4,900.56.

Average exposure 90.43% versus 89.76%, two-sided annual turnover 20.862x versus 20.672x. Candidate fills 131, fees CNY 2,953.71 and slippage CNY 4,733.56.

Net ordinary return -4.901% versus -22.766%; double cost -9.486% versus -26.946%; delay 5.874% versus -16.401%.

The paired ordinary result favored the candidate by +17.865%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
