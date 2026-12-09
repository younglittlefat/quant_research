# TS96-04 · continuous_2020

Independent CNY 100,000 cash start. Rust run `423c4a2322fd4b029bb65f1212022f50`, archive `135800483c9219827b794864f2d99f5843c6b2e237ebdf09c8e2b227abc15bc5`.

4. **TS96-04** uses `J=median(A[t−19..t])` and positive path length `L=sum(|ln(P_i/P_{i−1})|, i=t−19..t)`. Set `q=max_i |ln(P_i/P_{i−1})| / L`. Compute the bottom `V` quintile among `U` with valid `J,q`, then require `D>0`. From these names take the intersection of the lower `T` and lower `J` halves, both cutoffs computed on that same subset. The control score is `g=D/(1+D)`. The candidate score is `2×I(q≤.20)+g`. This prioritizes a distributed path, with fallback to the common trend order if few qualify. Both arms retain prior names inside their pool up to rank `3K` under their own score, then fill by that score. This tests the distribution of movement across days at stock selection, independently of the market switches and duration rules. A large reversing move can also raise `q`. Audit priority-tier coverage and changed seats. Failure to differentiate selections or exceed the direct control defeats the claim.

The q≤0.20 tier covered 5563/7258 entry-pool name-formations and 499/500 selected seats. Against the g-only control, targets differed on 68/84 formations with 302 names in their summed symmetric differences. Net P&L CNY -17,368.60. Top five contributions in CNY [('600121.SH', 13359.807041700002), ('605366.SH', 12310.877571525001), ('002403.SZ', 12071.474417475009), ('002667.SZ', 10844.639312250001), ('600818.SH', 8450.8497528)].

Maximum drawdown -57.78% versus -65.41% for the control. Worst calendar-year contribution 2024 at CNY -25,389.31.

Average exposure 93.89% versus 91.34%, two-sided annual turnover 20.462x versus 19.815x. Candidate fills 901, fees CNY 19,401.00 and slippage CNY 32,694.30.

Net ordinary return -17.369% versus -63.107%; double cost -42.354% versus -73.650%; delay -1.434% versus -54.567%.

The paired ordinary result favored the candidate by +45.739%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
