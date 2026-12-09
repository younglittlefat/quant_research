# TS97-02 路 continuous_2020

Independent CNY 100,000 cash start. Rust run `cfb90c3ea55a49529e8bb2b755264467`, archive `894a2303d68e2b5b6efc315a2eb32c023dd036ffea2dfb4aef719504a78c245a`.

2. **TS97-02 · Portfolio breadth switch.** Let `n = |S(t)|`, `k = count(i∈S(t) with finite D)`, `v = count(i∈S(t) with finite D and D>0)`. The state is ON iff `n>0`, `k ≥ .90n` and `v ≥ .43n`. Use the eligible denominator for both inequalities. Evaluate before cross-sectional entry and before the buy screen. ON selects the five smallest buyable `E` names. OFF requests cash via an empty selection. 02C has the same strict five-name core without the switch. Test exposure-adjusted attribution through C8, confirm actual OFF exits, and count whipsaw trades and lost rebounds. Missing-coverage OFF and limited execution are tracked separately. An advantage explained by lower exposure alone does not establish timing value.

Targets differed on 34/84 formations. Gross P&L before fees and slippage was CNY 53,408.81 versus 235,898.41. Measured friction was CNY 43,061.62 versus 98,959.14. Breadth was ON at 50/84 closes. 17 OFF switches produced 80 filled sell orders. 16 re-entry switches produced 80 filled buys. 20 OFF sessions ended with equity, peaking at CNY 28,798.00. Incomplete exit orders by reason {'frozen_formation': 1}. 5 OFF intervals reversed after one formation. The always-on control gained close-to-close during 13/16 completed OFF intervals, a measure of rebound opportunity. Net P&L CNY 10,347.19. Top five contributions in CNY [('603301.SH', 28371.02163030001), ('600889.SH', 11055.126724575006), ('603696.SH', 9745.861524075004), ('002921.SZ', 8770.015575290006), ('603809.SH', 8101.011050750004)].

Maximum drawdown -45.37% versus -46.38% for the control. Worst calendar-year contribution 2026 at CNY -17,453.42.

Average exposure 57.09% versus 95.52%, two-sided annual turnover 13.120x versus 21.443x. Candidate fills 472, fees CNY 15,784.54 and slippage CNY 27,277.08.

Net ordinary return 10.347% versus 136.939%; double cost -10.937% versus 64.956%; delay -0.305% versus 88.859%.

The paired ordinary result did not favor the candidate by -126.592%. Across all nine windows Option B False. Failed or unverified gates ordinary, independent_years, cost, delay, cost_excess, delay_excess, excess. The frozen history has prior exposure. A new prospective window would address that limitation.
