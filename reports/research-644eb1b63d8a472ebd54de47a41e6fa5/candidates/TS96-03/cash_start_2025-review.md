# TS96-03 · cash_start_2025

Independent CNY 100,000 cash start. Rust run `09632824f3c24d689dc20bc655db003a`, archive `de73b08d0d4c9968dce1b491c4907ad4eac043768bccc88b4cd6eea8b98f0745`.

3. **TS96-03** inherits TS95-05 entry. For each day `A=(H−L)/C` on valid same-day candles. Define `X=median(A[t−10..t−1])/median(A[t−40..t−11])` with positive denominator, `B=P_t/max(P[t−20..t−1])`, and `Z = S_main(t) ∩ valid(V,T,X,B)`. Take successive `V≤P50`, `T≤P60`, `X≤P50` in shrinking sets and rank by `−abs(ln(B)−ln(1.01))`. Both arms require `Z` and `V≤Q.65(V|Z)` for retention. Candidate retention support is `P_t≥.85×max(P[t−59..t]) AND P_t≥P_{t−40}`. The control support is `P_t≥.90×median(P[t−39..t])`. Each tests only its own support inputs. New entry remains identical, including refill eligibility after rejected retention. Count actual removals, re-entries and lost winners. The experiment identifies the combined support-replacement rule, not its two components individually. [Parent implementation](../../../../src/quant_research_signals/dynamic_stock_microstructure.py)

With the same entering prior, the dual support rule removed 19 seats the inherited median-support control would retain. Later candidate entries included 0 previously removed names. The independently funded control earned positive next-interval contributions in 8 removed-name intervals, CNY 17,641.24 combined. These are observed control gains where the name was held. Annual two-sided turnover was 11.775x versus 6.086x, against the prior 10x ceiling. Net P&L CNY -10,366.17. Top five contributions in CNY [('000823.SZ', 4498.523598800001), ('000915.SZ', 2838.826455625002), ('002420.SZ', 2298.5605288000024), ('603773.SH', 2195.766614000003), ('603612.SH', 2136.0574824500018)].

Maximum drawdown -16.34% versus -10.46% for the control. Worst calendar-year contribution 2025 at CNY -10,366.17.

Average exposure 95.81% versus 97.02%, two-sided annual turnover 11.775x versus 6.086x. Candidate fills 71, fees CNY 1,604.19 and slippage CNY 2,720.41.

Net ordinary return -10.366% versus 32.149%; double cost -13.276% versus 29.707%; delay -11.488% versus 31.316%.

The paired ordinary result did not favor the candidate by -42.515%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess, early. The frozen history has prior exposure. A new prospective window would address that limitation.
