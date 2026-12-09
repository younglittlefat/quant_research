# TS96-03 · cash_start_2026

Independent CNY 100,000 cash start. Rust run `a1a79dde357c415d9cc953df322f29da`, archive `5ba1fa082f9e37ff55d58017fa437631da91014f961a5d43251e06bc46b758d4`.

3. **TS96-03** inherits TS95-05 entry. For each day `A=(H−L)/C` on valid same-day candles. Define `X=median(A[t−10..t−1])/median(A[t−40..t−11])` with positive denominator, `B=P_t/max(P[t−20..t−1])`, and `Z = S_main(t) ∩ valid(V,T,X,B)`. Take successive `V≤P50`, `T≤P60`, `X≤P50` in shrinking sets and rank by `−abs(ln(B)−ln(1.01))`. Both arms require `Z` and `V≤Q.65(V|Z)` for retention. Candidate retention support is `P_t≥.85×max(P[t−59..t]) AND P_t≥P_{t−40}`. The control support is `P_t≥.90×median(P[t−39..t])`. Each tests only its own support inputs. New entry remains identical, including refill eligibility after rejected retention. Count actual removals, re-entries and lost winners. The experiment identifies the combined support-replacement rule, not its two components individually. [Parent implementation](../../../../src/quant_research_signals/dynamic_stock_microstructure.py)

With the same entering prior, the dual support rule removed 21 seats the inherited median-support control would retain. Later candidate entries included 0 previously removed names. The independently funded control earned positive next-interval contributions in 2 removed-name intervals, CNY 1,394.00 combined. These are observed control gains where the name was held. Annual two-sided turnover was 15.010x versus 5.431x, against the prior 10x ceiling. Net P&L CNY -36,817.67. Top five contributions in CNY [('002084.SZ', 12390.096426075002), ('002609.SZ', 2027.4618546000052), ('002066.SZ', 1196.6611694750054), ('002605.SZ', 1131.2338320000044), ('000428.SZ', 1075.6428084500012)].

Maximum drawdown -47.40% versus -39.39% for the control. Worst calendar-year contribution 2026 at CNY -36,817.67.

Average exposure 95.10% versus 95.04%, two-sided annual turnover 15.010x versus 5.431x. Candidate fills 83, fees CNY 1,469.86 and slippage CNY 2,820.21.

Net ordinary return -36.818% versus -27.238%; double cost -38.326% versus -27.797%; delay -38.242% versus -26.908%.

The paired ordinary result did not favor the candidate by -9.580%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
