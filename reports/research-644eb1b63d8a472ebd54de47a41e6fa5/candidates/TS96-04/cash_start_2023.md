# TS96-04 · cash_start_2023

Independent CNY 100,000 cash start. Rust run `471f47c249044c4795ad91a4eca50cb3`, archive `6c6c6525ea3344180ca345a7f07af306df68481fe9d5fe679afc9591ea0e1a4e`.

4. **TS96-04** uses `J=median(A[t−19..t])` and positive path length `L=sum(|ln(P_i/P_{i−1})|, i=t−19..t)`. Set `q=max_i |ln(P_i/P_{i−1})| / L`. Compute the bottom `V` quintile among `U` with valid `J,q`, then require `D>0`. From these names take the intersection of the lower `T` and lower `J` halves, both cutoffs computed on that same subset. The control score is `g=D/(1+D)`. The candidate score is `2×I(q≤.20)+g`. This prioritizes a distributed path, with fallback to the common trend order if few qualify. Both arms retain prior names inside their pool up to rank `3K` under their own score, then fill by that score. This tests the distribution of movement across days at stock selection, independently of the market switches and duration rules. A large reversing move can also raise `q`. Audit priority-tier coverage and changed seats. Failure to differentiate selections or exceed the direct control defeats the claim.

The q≤0.20 tier covered 947/1203 entry-pool name-formations and 78/78 selected seats. Against the g-only control, targets differed on 13/13 formations with 60 names in their summed symmetric differences. Net P&L CNY 12,120.90. Top five contributions in CNY [('603629.SH', 11599.597594200004), ('603518.SH', 5418.0277690500025), ('002546.SZ', 5297.265177750001), ('600513.SH', 4164.648858000004), ('600540.SH', 3810.8955802500022)].

Maximum drawdown -15.06% versus -19.63% for the control. Worst calendar-year contribution 2023 at CNY 12,120.90.

Average exposure 96.62% versus 95.76%, two-sided annual turnover 21.545x versus 20.774x. Candidate fills 134, fees CNY 3,564.65 and slippage CNY 5,671.44.

Net ordinary return 12.121% versus 5.997%; double cost 6.612% versus 1.362%; delay 10.667% versus 1.885%.

The paired ordinary result favored the candidate by +6.124%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
