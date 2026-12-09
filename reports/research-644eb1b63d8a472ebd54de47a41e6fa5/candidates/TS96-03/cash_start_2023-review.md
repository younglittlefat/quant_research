# TS96-03 · cash_start_2023

Independent CNY 100,000 cash start. Rust run `471f47c249044c4795ad91a4eca50cb3`, archive `6c6c6525ea3344180ca345a7f07af306df68481fe9d5fe679afc9591ea0e1a4e`.

3. **TS96-03** inherits TS95-05 entry. For each day `A=(H−L)/C` on valid same-day candles. Define `X=median(A[t−10..t−1])/median(A[t−40..t−11])` with positive denominator, `B=P_t/max(P[t−20..t−1])`, and `Z = S_main(t) ∩ valid(V,T,X,B)`. Take successive `V≤P50`, `T≤P60`, `X≤P50` in shrinking sets and rank by `−abs(ln(B)−ln(1.01))`. Both arms require `Z` and `V≤Q.65(V|Z)` for retention. Candidate retention support is `P_t≥.85×max(P[t−59..t]) AND P_t≥P_{t−40}`. The control support is `P_t≥.90×median(P[t−39..t])`. Each tests only its own support inputs. New entry remains identical, including refill eligibility after rejected retention. Count actual removals, re-entries and lost winners. The experiment identifies the combined support-replacement rule, not its two components individually. [Parent implementation](../../../../src/quant_research_signals/dynamic_stock_microstructure.py)

With the same entering prior, the dual support rule removed 17 seats the inherited median-support control would retain. Later candidate entries included 0 previously removed names. The independently funded control earned positive next-interval contributions in 3 removed-name intervals, CNY 7,572.00 combined. These are observed control gains where the name was held. Annual two-sided turnover was 10.111x versus 4.435x, against the prior 10x ceiling. Net P&L CNY -7,199.59. Top five contributions in CNY [('000719.SZ', 6387.942386825007), ('002609.SZ', 4325.477576650004), ('600986.SH', 4280.693646450005), ('603773.SH', 1845.138115974999), ('605056.SH', 1776.7366781999995)].

Maximum drawdown -25.81% versus -19.49% for the control. Worst calendar-year contribution 2023 at CNY -7,199.59.

Average exposure 95.98% versus 97.13%, two-sided annual turnover 10.111x versus 4.435x. Candidate fills 60, fees CNY 1,544.43 and slippage CNY 2,542.16.

Net ordinary return -7.200% versus 5.858%; double cost -9.444% versus 4.742%; delay -4.773% versus 6.257%.

The paired ordinary result did not favor the candidate by -13.058%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
