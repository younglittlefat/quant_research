# TS96-04 · cash_start_2024

Independent CNY 100,000 cash start. Rust run `458dc34950524038b17a5bc778a67329`, archive `fb275c2b3302a64a32655375b2f4b232cf6461ff1f66476390f5bd001c0bc447`.

4. **TS96-04** uses `J=median(A[t−19..t])` and positive path length `L=sum(|ln(P_i/P_{i−1})|, i=t−19..t)`. Set `q=max_i |ln(P_i/P_{i−1})| / L`. Compute the bottom `V` quintile among `U` with valid `J,q`, then require `D>0`. From these names take the intersection of the lower `T` and lower `J` halves, both cutoffs computed on that same subset. The control score is `g=D/(1+D)`. The candidate score is `2×I(q≤.20)+g`. This prioritizes a distributed path, with fallback to the common trend order if few qualify. Both arms retain prior names inside their pool up to rank `3K` under their own score, then fill by that score. This tests the distribution of movement across days at stock selection, independently of the market switches and duration rules. A large reversing move can also raise `q`. Audit priority-tier coverage and changed seats. Failure to differentiate selections or exceed the direct control defeats the claim.

The q≤0.20 tier covered 806/1091 entry-pool name-formations and 77/77 selected seats. Against the g-only control, targets differed on 8/13 formations with 26 names in their summed symmetric differences. Net P&L CNY -12,103.67. Top five contributions in CNY [('000659.SZ', 8792.216266349998), ('600626.SH', 4729.155645600001), ('000816.SZ', 4274.7118092), ('600527.SH', 4098.899855400001), ('002486.SZ', 3666.8641195500018)].

Maximum drawdown -41.65% versus -46.59% for the control. Worst calendar-year contribution 2024 at CNY -12,103.67.

Average exposure 87.39% versus 90.32%, two-sided annual turnover 20.478x versus 21.353x. Candidate fills 133, fees CNY 2,068.40 and slippage CNY 3,903.14.

Net ordinary return -12.104% versus -19.951%; double cost -16.532% versus -24.669%; delay -22.988% versus -12.519%.

The paired ordinary result favored the candidate by +7.848%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
