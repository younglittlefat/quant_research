# TS96-04 · cash_start_2025

Independent CNY 100,000 cash start. Rust run `09632824f3c24d689dc20bc655db003a`, archive `de73b08d0d4c9968dce1b491c4907ad4eac043768bccc88b4cd6eea8b98f0745`.

4. **TS96-04** uses `J=median(A[t−19..t])` and positive path length `L=sum(|ln(P_i/P_{i−1})|, i=t−19..t)`. Set `q=max_i |ln(P_i/P_{i−1})| / L`. Compute the bottom `V` quintile among `U` with valid `J,q`, then require `D>0`. From these names take the intersection of the lower `T` and lower `J` halves, both cutoffs computed on that same subset. The control score is `g=D/(1+D)`. The candidate score is `2×I(q≤.20)+g`. This prioritizes a distributed path, with fallback to the common trend order if few qualify. Both arms retain prior names inside their pool up to rank `3K` under their own score, then fill by that score. This tests the distribution of movement across days at stock selection, independently of the market switches and duration rules. A large reversing move can also raise `q`. Audit priority-tier coverage and changed seats. Failure to differentiate selections or exceed the direct control defeats the claim.

The q≤0.20 tier covered 995/1328 entry-pool name-formations and 77/78 selected seats. Against the g-only control, targets differed on 12/13 formations with 52 names in their summed symmetric differences. Net P&L CNY 39,275.40. Top five contributions in CNY [('603948.SH', 7929.600002425004), ('000663.SZ', 4713.676644600008), ('600539.SH', 4544.531716800006), ('603726.SH', 4453.597428000001), ('603633.SH', 4313.591010675)].

Maximum drawdown -18.64% versus -16.26% for the control. Worst calendar-year contribution 2025 at CNY 39,275.40.

Average exposure 94.96% versus 88.37%, two-sided annual turnover 21.328x versus 19.368x. Candidate fills 136, fees CNY 3,183.84 and slippage CNY 6,179.06.

Net ordinary return 39.275% versus 40.974%; double cost 32.047% versus 34.498%; delay 45.715% versus 65.399%.

The paired ordinary result did not favor the candidate by -1.698%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
