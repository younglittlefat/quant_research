# TS96-03 · cash_start_2021

Independent CNY 100,000 cash start. Rust run `c69c4ce05b4846779f784780448da883`, archive `b6fa0fb3e7e8401c368498b0f1f6ea6eb72117c183ce596cd6bd9e2a6373a65c`.

3. **TS96-03** inherits TS95-05 entry. For each day `A=(H−L)/C` on valid same-day candles. Define `X=median(A[t−10..t−1])/median(A[t−40..t−11])` with positive denominator, `B=P_t/max(P[t−20..t−1])`, and `Z = S_main(t) ∩ valid(V,T,X,B)`. Take successive `V≤P50`, `T≤P60`, `X≤P50` in shrinking sets and rank by `−abs(ln(B)−ln(1.01))`. Both arms require `Z` and `V≤Q.65(V|Z)` for retention. Candidate retention support is `P_t≥.85×max(P[t−59..t]) AND P_t≥P_{t−40}`. The control support is `P_t≥.90×median(P[t−39..t])`. Each tests only its own support inputs. New entry remains identical, including refill eligibility after rejected retention. Count actual removals, re-entries and lost winners. The experiment identifies the combined support-replacement rule, not its two components individually. [Parent implementation](../../../../src/quant_research_signals/dynamic_stock_microstructure.py)

With the same entering prior, the dual support rule removed 18 seats the inherited median-support control would retain. Later candidate entries included 0 previously removed names. The independently funded control earned positive next-interval contributions in 5 removed-name intervals, CNY 12,624.00 combined. These are observed control gains where the name was held. Annual two-sided turnover was 11.286x versus 4.880x, against the prior 10x ceiling. Net P&L CNY 5,707.01. Top five contributions in CNY [('002154.SZ', 11335.526830200002), ('000635.SZ', 8939.788670850008), ('000962.SZ', 8499.949773750008), ('603158.SH', 3131.3711559000017), ('605222.SH', 1546.4875252000002)].

Maximum drawdown -23.51% versus -11.85% for the control. Worst calendar-year contribution 2021 at CNY 5,707.01.

Average exposure 97.08% versus 95.86%, two-sided annual turnover 11.286x versus 4.880x. Candidate fills 71, fees CNY 1,803.44 and slippage CNY 2,873.55.

Net ordinary return 5.707% versus 49.778%; double cost 2.829% versus 48.190%; delay -2.550% versus 40.426%.

The paired ordinary result did not favor the candidate by -44.071%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
