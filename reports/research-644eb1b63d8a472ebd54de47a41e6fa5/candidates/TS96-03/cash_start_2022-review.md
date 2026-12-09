# TS96-03 · cash_start_2022

Independent CNY 100,000 cash start. Rust run `ee9aaf267f524d3d9500950c4eb00046`, archive `b0c739b9050809b0237cce048a1bf3763bff4d7027b7a39800008855c4e71441`.

3. **TS96-03** inherits TS95-05 entry. For each day `A=(H−L)/C` on valid same-day candles. Define `X=median(A[t−10..t−1])/median(A[t−40..t−11])` with positive denominator, `B=P_t/max(P[t−20..t−1])`, and `Z = S_main(t) ∩ valid(V,T,X,B)`. Take successive `V≤P50`, `T≤P60`, `X≤P50` in shrinking sets and rank by `−abs(ln(B)−ln(1.01))`. Both arms require `Z` and `V≤Q.65(V|Z)` for retention. Candidate retention support is `P_t≥.85×max(P[t−59..t]) AND P_t≥P_{t−40}`. The control support is `P_t≥.90×median(P[t−39..t])`. Each tests only its own support inputs. New entry remains identical, including refill eligibility after rejected retention. Count actual removals, re-entries and lost winners. The experiment identifies the combined support-replacement rule, not its two components individually. [Parent implementation](../../../../src/quant_research_signals/dynamic_stock_microstructure.py)

With the same entering prior, the dual support rule removed 14 seats the inherited median-support control would retain. Later candidate entries included 0 previously removed names. The independently funded control earned positive next-interval contributions in 2 removed-name intervals, CNY 1,664.00 combined. These are observed control gains where the name was held. Annual two-sided turnover was 11.488x versus 6.379x, against the prior 10x ceiling. Net P&L CNY -19,264.43. Top five contributions in CNY [('002729.SZ', 4728.158934210003), ('600756.SH', 4170.184242000005), ('000888.SZ', 3891.9592541750026), ('002768.SZ', 2715.3027457500048), ('000802.SZ', 1434.3180804250023)].

Maximum drawdown -28.88% versus -32.04% for the control. Worst calendar-year contribution 2022 at CNY -19,264.43.

Average exposure 94.72% versus 94.78%, two-sided annual turnover 11.488x versus 6.379x. Candidate fills 69, fees CNY 1,473.05 and slippage CNY 2,413.78.

Net ordinary return -19.264% versus -27.579%; double cost -21.359% versus -28.160%; delay -21.115% versus -29.385%.

The paired ordinary result favored the candidate by +8.315%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
