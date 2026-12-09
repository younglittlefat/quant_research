# TS96-03 · cash_start_2024

Independent CNY 100,000 cash start. Rust run `458dc34950524038b17a5bc778a67329`, archive `fb275c2b3302a64a32655375b2f4b232cf6461ff1f66476390f5bd001c0bc447`.

3. **TS96-03** inherits TS95-05 entry. For each day `A=(H−L)/C` on valid same-day candles. Define `X=median(A[t−10..t−1])/median(A[t−40..t−11])` with positive denominator, `B=P_t/max(P[t−20..t−1])`, and `Z = S_main(t) ∩ valid(V,T,X,B)`. Take successive `V≤P50`, `T≤P60`, `X≤P50` in shrinking sets and rank by `−abs(ln(B)−ln(1.01))`. Both arms require `Z` and `V≤Q.65(V|Z)` for retention. Candidate retention support is `P_t≥.85×max(P[t−59..t]) AND P_t≥P_{t−40}`. The control support is `P_t≥.90×median(P[t−39..t])`. Each tests only its own support inputs. New entry remains identical, including refill eligibility after rejected retention. Count actual removals, re-entries and lost winners. The experiment identifies the combined support-replacement rule, not its two components individually. [Parent implementation](../../../../src/quant_research_signals/dynamic_stock_microstructure.py)

With the same entering prior, the dual support rule removed 13 seats the inherited median-support control would retain. Later candidate entries included 0 previously removed names. The independently funded control earned positive next-interval contributions in 3 removed-name intervals, CNY 1,854.00 combined. These are observed control gains where the name was held. Annual two-sided turnover was 10.888x versus 5.849x, against the prior 10x ceiling. Net P&L CNY -21,485.32. Top five contributions in CNY [('000962.SZ', 4567.688815500001), ('603093.SH', 4027.609353600002), ('605368.SH', 3490.1098016000014), ('601518.SH', 2444.094739350002), ('002034.SZ', 2226.201459875003)].

Maximum drawdown -30.25% versus -28.25% for the control. Worst calendar-year contribution 2024 at CNY -21,485.32.

Average exposure 96.13% versus 96.59%, two-sided annual turnover 10.888x versus 5.849x. Candidate fills 60, fees CNY 1,556.32 and slippage CNY 2,290.90.

Net ordinary return -21.485% versus 5.092%; double cost -23.313% versus 3.472%; delay -19.631% versus 5.478%.

The paired ordinary result did not favor the candidate by -26.577%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
