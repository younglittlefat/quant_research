# TS96-03 · cash_start_2020

Independent CNY 100,000 cash start. Rust run `32f36aa4f19049fe948c7db566507548`, archive `e5c0e84254bfec4349e4c8fbbf9c26e1d97a8a0399a93ec9d105e7db3f1900f3`.

3. **TS96-03** inherits TS95-05 entry. For each day `A=(H−L)/C` on valid same-day candles. Define `X=median(A[t−10..t−1])/median(A[t−40..t−11])` with positive denominator, `B=P_t/max(P[t−20..t−1])`, and `Z = S_main(t) ∩ valid(V,T,X,B)`. Take successive `V≤P50`, `T≤P60`, `X≤P50` in shrinking sets and rank by `−abs(ln(B)−ln(1.01))`. Both arms require `Z` and `V≤Q.65(V|Z)` for retention. Candidate retention support is `P_t≥.85×max(P[t−59..t]) AND P_t≥P_{t−40}`. The control support is `P_t≥.90×median(P[t−39..t])`. Each tests only its own support inputs. New entry remains identical, including refill eligibility after rejected retention. Count actual removals, re-entries and lost winners. The experiment identifies the combined support-replacement rule, not its two components individually. [Parent implementation](../../../../src/quant_research_signals/dynamic_stock_microstructure.py)

With the same entering prior, the dual support rule removed 13 seats the inherited median-support control would retain. Later candidate entries included 0 previously removed names. The independently funded control earned positive next-interval contributions in 2 removed-name intervals, CNY 3,302.90 combined. These are observed control gains where the name was held. Annual two-sided turnover was 9.122x versus 4.628x, against the prior 10x ceiling. Net P&L CNY 31,338.40. Top five contributions in CNY [('600532.SH', 34402.47369605), ('002577.SZ', 9161.0253188), ('603306.SH', 6953.523386600005), ('600496.SH', 4389.774078500001), ('002816.SZ', 3819.7308698499987)].

Maximum drawdown -21.35% versus -20.60% for the control. Worst calendar-year contribution 2020 at CNY 31,338.40.

Average exposure 96.46% versus 97.59%, two-sided annual turnover 9.122x versus 4.628x. Candidate fills 57, fees CNY 1,789.64 and slippage CNY 2,960.20.

Net ordinary return 31.338% versus 14.620%; double cost 29.134% versus 13.395%; delay 29.265% versus 16.953%.

The paired ordinary result favored the candidate by +16.718%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
