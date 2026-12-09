# TS96-04 · cash_start_2021

Independent CNY 100,000 cash start. Rust run `c69c4ce05b4846779f784780448da883`, archive `b6fa0fb3e7e8401c368498b0f1f6ea6eb72117c183ce596cd6bd9e2a6373a65c`.

4. **TS96-04** uses `J=median(A[t−19..t])` and positive path length `L=sum(|ln(P_i/P_{i−1})|, i=t−19..t)`. Set `q=max_i |ln(P_i/P_{i−1})| / L`. Compute the bottom `V` quintile among `U` with valid `J,q`, then require `D>0`. From these names take the intersection of the lower `T` and lower `J` halves, both cutoffs computed on that same subset. The control score is `g=D/(1+D)`. The candidate score is `2×I(q≤.20)+g`. This prioritizes a distributed path, with fallback to the common trend order if few qualify. Both arms retain prior names inside their pool up to rank `3K` under their own score, then fill by that score. This tests the distribution of movement across days at stock selection, independently of the market switches and duration rules. A large reversing move can also raise `q`. Audit priority-tier coverage and changed seats. Failure to differentiate selections or exceed the direct control defeats the claim.

The q≤0.20 tier covered 830/1102 entry-pool name-formations and 78/78 selected seats. Against the g-only control, targets differed on 13/13 formations with 36 names in their summed symmetric differences. Net P&L CNY -31,696.09. Top five contributions in CNY [('002667.SZ', 7600.79911175), ('002184.SZ', 4689.084031200002), ('600857.SH', 4545.265913400004), ('002015.SZ', 2883.105480150004), ('002562.SZ', 1854.8891725000003)].

Maximum drawdown -34.22% versus -27.56% for the control. Worst calendar-year contribution 2021 at CNY -31,696.09.

Average exposure 95.16% versus 94.57%, two-sided annual turnover 22.749x versus 22.942x. Candidate fills 143, fees CNY 2,783.98 and slippage CNY 4,568.01.

Net ordinary return -31.696% versus -23.376%; double cost -35.506% versus -27.097%; delay -29.256% versus -17.523%.

The paired ordinary result did not favor the candidate by -8.320%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
