# TS96-03 · continuous_2020

Independent CNY 100,000 cash start. Rust run `423c4a2322fd4b029bb65f1212022f50`, archive `135800483c9219827b794864f2d99f5843c6b2e237ebdf09c8e2b227abc15bc5`.

3. **TS96-03** inherits TS95-05 entry. For each day `A=(H−L)/C` on valid same-day candles. Define `X=median(A[t−10..t−1])/median(A[t−40..t−11])` with positive denominator, `B=P_t/max(P[t−20..t−1])`, and `Z = S_main(t) ∩ valid(V,T,X,B)`. Take successive `V≤P50`, `T≤P60`, `X≤P50` in shrinking sets and rank by `−abs(ln(B)−ln(1.01))`. Both arms require `Z` and `V≤Q.65(V|Z)` for retention. Candidate retention support is `P_t≥.85×max(P[t−59..t]) AND P_t≥P_{t−40}`. The control support is `P_t≥.90×median(P[t−39..t])`. Each tests only its own support inputs. New entry remains identical, including refill eligibility after rejected retention. Count actual removals, re-entries and lost winners. The experiment identifies the combined support-replacement rule, not its two components individually. [Parent implementation](../../../../src/quant_research_signals/dynamic_stock_microstructure.py)

With the same entering prior, the dual support rule removed 116 seats the inherited median-support control would retain. Later candidate entries included 4 previously removed names. The independently funded control earned positive next-interval contributions in 27 removed-name intervals, CNY 64,425.57 combined. These are observed control gains where the name was held. Annual two-sided turnover was 9.272x versus 3.861x, against the prior 10x ceiling. Net P&L CNY 8,224.56. Top five contributions in CNY [('600532.SH', 34402.47369605), ('603991.SH', 23980.727369475), ('002779.SZ', 16467.331665), ('002364.SZ', 12244.100734700001), ('000973.SZ', 11529.549762700006)].

Maximum drawdown -70.94% versus -53.24% for the control. Worst calendar-year contribution 2022 at CNY -63,195.45.

Average exposure 94.84% versus 96.68%, two-sided annual turnover 9.272x versus 3.861x. Candidate fills 405, fees CNY 10,325.85 and slippage CNY 16,419.07.

Net ordinary return 8.225% versus 24.216%; double cost -11.382% versus 18.299%; delay 10.868% versus 25.845%.

The paired ordinary result did not favor the candidate by -15.992%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
