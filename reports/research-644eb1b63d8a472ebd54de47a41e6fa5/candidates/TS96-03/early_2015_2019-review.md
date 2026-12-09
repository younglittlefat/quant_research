# TS96-03 · early_2015_2019

Independent CNY 100,000 cash start. Rust run `9b7b95baecba4f2d8bdc24548cc1505b`, archive `25394f1839600ca687a551e6cc2cc919b0b65aa129de8acdcb619f8056b86a24`.

3. **TS96-03** inherits TS95-05 entry. For each day `A=(H−L)/C` on valid same-day candles. Define `X=median(A[t−10..t−1])/median(A[t−40..t−11])` with positive denominator, `B=P_t/max(P[t−20..t−1])`, and `Z = S_main(t) ∩ valid(V,T,X,B)`. Take successive `V≤P50`, `T≤P60`, `X≤P50` in shrinking sets and rank by `−abs(ln(B)−ln(1.01))`. Both arms require `Z` and `V≤Q.65(V|Z)` for retention. Candidate retention support is `P_t≥.85×max(P[t−59..t]) AND P_t≥P_{t−40}`. The control support is `P_t≥.90×median(P[t−39..t])`. Each tests only its own support inputs. New entry remains identical, including refill eligibility after rejected retention. Count actual removals, re-entries and lost winners. The experiment identifies the combined support-replacement rule, not its two components individually. [Parent implementation](../../../../src/quant_research_signals/dynamic_stock_microstructure.py)

With the same entering prior, the dual support rule removed 69 seats the inherited median-support control would retain. Later candidate entries included 4 previously removed names. The independently funded control earned positive next-interval contributions in 14 removed-name intervals, CNY 39,390.42 combined. These are observed control gains where the name was held. Annual two-sided turnover was 8.555x versus 4.998x, against the prior 10x ceiling. Net P&L CNY -54,328.01. Top five contributions in CNY [('600622.SH', 11080.22895), ('600621.SH', 10791.684637500006), ('600647.SH', 9798.1774975), ('000911.SZ', 5708.777445450003), ('002517.SZ', 5339.129445000002)].

Maximum drawdown -78.41% versus -73.45% for the control. Worst calendar-year contribution 2016 at CNY -38,532.95.

Average exposure 80.11% versus 86.02%, two-sided annual turnover 8.555x versus 4.998x. Candidate fills 261, fees CNY 4,816.91 and slippage CNY 7,488.30.

Net ordinary return -54.328% versus -40.918%; double cost -59.071% versus -47.429%; delay -45.969% versus -49.828%.

The paired ordinary result did not favor the candidate by -13.410%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
