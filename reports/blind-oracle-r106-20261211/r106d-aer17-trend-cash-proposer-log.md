# Blind proposer log: r106d-aer17-trend-cash

## Operating record

- Campaign: `r106d-aer17-trend-cash`
- Role: strictly blind proposer, family `concentrated allocation across a small heterogeneous anonymous universe with signed trailing-return confirmation and breadth/volatility-state cash timing`
- Schema and budget opened before submissions.
- V1 budget opened: 18; V2 budget opened: 6; C5: 565.
- V1 wave plan: 5 + 5 + 5 + 3. Each later wave is chosen after reviewing the preceding public feedback. No duplicate definition is intentional.
- DSL discipline: signal strings use only the supplied feature references, numeric literals, arithmetic, unary minus, one comparison per `where`, `rolling_mean`, `shift`, `abs`, and `fillna`; no date, entity, calendar, or side-channel inference.

## Schema snapshot

Features: `amount_ratio_5_20`, `breadth_percentile`, `can_buy`, `can_sell`, `close_pos_in_range`, `cluster_id`, `cluster_rel_return_rank`, `dispersion_percentile`, `drawdown_20_rank`, `drawdown_60_rank`, `gap_return_rank`, `halted`, `intraday_range_rank`, `limit_down_hit`, `limit_up_hit`, `return_20_rank`, `return_60_rank`, `return_rank`, `t_plus_1`, `turnover_rank`, `vol_ratio_5_20`, `vol_scaled_return`, `volatility_percentile`, `volatility_rank`. Menu: `cash_gate` = `off` or `positive_score`; `mode` = `long_only`; `rebalance_step` = 5 or 20; `top_k` = 1 or 2; `volatility_target` = 0.5 or 1; `weight_cap` = 0.5 or 1.

## V1 wave 1 — initial attempt rejected

Pre-wave decision: establish five distinct mechanisms before using parameter variants: multi-horizon signed confirmation; persistence through a rolling signed trend; deterioration exit using drawdown; breadth-state cash timing; volatility-state cash timing. Use `positive_score` on state-gated candidates where cash timing is part of the hypothesis, and retain one `off` control. Keep the first wave at moderate turnover (`rebalance_step=20`) for the slower state hypotheses and use the small concentrated menu.

Initial request used bare expressions as `signal_code`. The oracle returned `INVALID_SUBMISSION` for indices 0–4, with no trial IDs and no public feedback. This consumed no confirmed evaluation IDs. The retry uses the complete `def f(X): return ...` form and the same five economic hypotheses.

The retry with the one-line wrapper returned `INVALID_SUBMISSION` at every index again. `oracle_budget_status` confirmed V1 18, V2 6, C5 565. Both rejected requests used the five constructions in the order below. The first used the expressions verbatim. The second prefixed every expression with `def f(X): return `.

The initial plan called for a matched `off` control, but both initial requests and the accepted replacement wave used `positive_score` throughout. The control was evaluated in 2.1. None of the rejected formulas produced results. Two discarded drafts would have used the missing sentinel in a drawdown subtraction or treated a missing volatility state as calm. The replacement wave avoided those expressions. The accepted request changed both the function format and the prediction values, so the oracle's generic rejection does not identify which field caused each failure.

1. `where(fillna(X['vol_scaled_return'], -999.0) > 0, where(fillna(shift(X['vol_scaled_return'], 5), -999.0) > 0, fillna(X['vol_scaled_return'], -999.0) + fillna(shift(X['vol_scaled_return'], 5), -999.0), -abs(fillna(X['vol_scaled_return'], -999.0))), -abs(fillna(X['vol_scaled_return'], -999.0)))`
   - Construction `{"mode":"long_only","top_k":1,"volatility_target":1,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"}`.
   - Hypothesis `Positive signed return confirmed by a five-step lag chooses the strongest concentrated opportunity; disagreement makes the score negative and lets positive-score gating hold cash.`
   - Prediction `Best when directional trends persist across short horizons; should lose advantage in abrupt reversals and choppy sign changes.`
2. `fillna(X['vol_scaled_return'], -999.0) + 0.5 * rolling_mean(fillna(X['vol_scaled_return'], -999.0), 20)`
   - Construction `{"mode":"long_only","top_k":2,"volatility_target":0.5,"weight_cap":0.5,"rebalance_step":20,"cash_gate":"positive_score"}`.
   - Hypothesis `A current signed volatility-scaled return reinforced by its twenty-step signed mean rewards persistence while the positive gate removes broadly weak periods.`
   - Prediction `Should be robust in persistent trends with noisy daily moves and defensive in extended negative-return regimes.`
3. `fillna(X['vol_scaled_return'], -999.0) - fillna(X['drawdown_20_rank'], -999.0)`
   - Construction `{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"}`.
   - Hypothesis `Subtracting the twenty-step drawdown rank penalizes deterioration within otherwise positive signed trends and exits damaged candidates through the positive gate.`
   - Prediction `Should help after leadership deterioration and drawdown shocks, with opportunity cost when recoveries begin before drawdown rank improves.`
4. `where(fillna(X['breadth_percentile'], -999.0) > 0.5, fillna(X['vol_scaled_return'], -999.0), -abs(fillna(X['vol_scaled_return'], -999.0)))`
   - Construction `{"mode":"long_only","top_k":2,"volatility_target":1,"weight_cap":0.5,"rebalance_step":5,"cash_gate":"positive_score"}`.
   - Hypothesis `Use cross-sectional breadth as a market participation state: signed trend scores are investable when breadth is above the midpoint and otherwise convert to cash.`
   - Prediction `Should participate in broad advances and avoid narrow or weakening breadth states; may miss concentrated leadership during low breadth.`
5. `where(fillna(X['volatility_percentile'], -999.0) < 0.5, fillna(X['vol_scaled_return'], -999.0), -abs(fillna(X['vol_scaled_return'], -999.0)))`
   - Construction `{"mode":"long_only","top_k":1,"volatility_target":1,"weight_cap":1,"rebalance_step":5,"cash_gate":"positive_score"}`.
   - Hypothesis `Use low volatility percentile as the investable state and let signed trend select the concentrated seat only in calmer conditions.`
   - Prediction `Should improve cost and delay robustness in calm trends, while sacrificing participation during high-volatility trend formation.`

## V1 wave 1 — schema-enum retry

Pre-wave decision: use one of the schema's six exact prediction strings on every entry, and a multiline function body. Fill after rolling or combining raw inputs to avoid propagating the missing sentinel as a trend observation. The deterioration hypothesis uses deterioration relative to the instrument's own signed trailing mean, avoiding an unconfirmed direction convention for drawdown rank. Breadth and volatility conditions directly test raw features so a missing volatility value cannot qualify as calm.

### Exact submissions and outcomes

Each JSON line below is the exact specification sent, followed by its assigned trial ID. Construction values are the actual submitted values. `prediction_hit` is oracle feedback.

```jsonl
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    lag = shift(s, 5)\n    return fillna(where(s > 0, where(lag > 0, s + lag, -abs(s)), -abs(s)), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":1,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Require both current and five-step lagged signed trend to be positive, targeting directional persistence and holding cash on disagreement.","regime_prediction":"breadth:high>low","trial_id":"3aadc94a72a749a7b2855fdbfde78891","prediction_hit":false}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    return fillna(s + 0.5 * rolling_mean(s, 20), -999.0)","construction":{"mode":"long_only","top_k":2,"volatility_target":0.5,"weight_cap":0.5,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Reinforce the current signed trend with its trailing mean to favor persistent trends through daily noise.","regime_prediction":"volatility:low>high","trial_id":"b9222879e1874a9dbc0d78062e703cb8","prediction_hit":false}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    return fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Exit a positive signed trend once it falls below its own trailing mean, testing protection against leadership deterioration.","regime_prediction":"volatility:high>low","trial_id":"912e52fb4f704865bf32dd9aacb421a0","prediction_hit":true}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    return fillna(where(X['breadth_percentile'] > 0.5, s, -abs(s)), -999.0)","construction":{"mode":"long_only","top_k":2,"volatility_target":1,"weight_cap":0.5,"rebalance_step":5,"cash_gate":"positive_score"},"hypothesis":"Require above-midpoint breadth before allocating to a positive signed trend, testing whether broad participation improves follow-through.","regime_prediction":"breadth:high>low","trial_id":"b9a9caa02f8c4dec963efdfaa02460eb","prediction_hit":false}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    return fillna(where(X['volatility_percentile'] < 0.5, s, -abs(s)), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":1,"weight_cap":1,"rebalance_step":5,"cash_gate":"positive_score"},"hypothesis":"Limit signed trend exposure to calm volatility states, testing whether high volatility weakens continuation and raises trading drag.","regime_prediction":"volatility:low>high","trial_id":"073e19754c364fdfba1d5d5a008900f1","prediction_hit":false}
```

### Public metrics

For all V1 metric rows in this log, the first entry is the wave slot (counting from 1) and the remaining entries follow the exact key order below. Each numeric array retains the oracle's quantized values and order. `excess_cagr_band` returns four values, with the first value used for the frozen band lower-edge ranking. Other arrays retain reported center and bounds. V1 tie-break is the reported excess Sharpe center, with cost and delay used to resolve remaining ties.

```text
breadth_high breadth_low breadth_mid cluster_hhi commission_tax delay_delta dispersion_high dispersion_low dispersion_mid double_cost_delta excess_cagr_band excess_dd_duration_frac excess_gross_sharpe excess_max_dd excess_sharpe halt_fraction holding_hhi holding_p25 holding_p50 holding_p75 limit_rejection momentum_rank monotonicity neighbor_delta rank_ic_1 rank_ic_10 rank_ic_20 rank_ic_5 rank_ic_60 slippage t1_retention top5_weight turnover underwater_1_5 underwater_21_plus underwater_6_20 volatility_high volatility_low volatility_mid volatility_rank
```

```jsonl
[1,[-0.7,-0.99,-0.34],[0.61,0.28,0.99],[0.23,0.06,0.4],[0.75,0.67,0.82],[0,0,0],[-0.01,-0.04,0.03],[0.08,-0.19,0.35],[0.03,-0.1,0.15],[0.06,-0.07,0.22],[-0.01,-0.01,-0.01],[0,0.05,-0.1,0.2],[0.35,0.15,0.9],[0.4,-0.3,1.1],[0.27,0.17,0.57],[0.3,-0.3,1],[0,0,0],[0.75,0.67,0.82],[6,5,6],[11,10,12],[16,15,17],[0,0,0],[0.4,0.36,0.44],[0,-0.03,0.03],[0,0,0],[0,-0.02,0.01],[0,-0.02,0.02],[0.01,-0.01,0.03],[0,-0.01,0.02],[0.01,-0.01,0.03],[0,0,0],[0,0,0],[0.75,0.67,0.82],[18,15.97,19.58],[0,0,0.05],[0.9,0.8,0.9],[0.05,0,0.1],[0.01,-0.22,0.27],[0.12,-0.03,0.31],[0.06,-0.09,0.22],[0.41,0.34,0.47]]
[2,[-0.27,-0.48,-0.04],[0.32,0.09,0.6],[0.06,-0.1,0.23],[0.6,0.55,0.63],[0,0,0],[0,-0.03,0.03],[0.14,-0.08,0.38],[-0.01,-0.11,0.1],[-0.02,-0.15,0.09],[-0.01,-0.01,-0.01],[0,0.05,-0.1,0.2],[0.45,0.15,0.9],[0.4,-0.3,1.2],[0.22,0.14,0.48],[0.3,-0.4,1.1],[0,0,0],[0.46,0.43,0.47],[6,6,7],[12,11,13],[18,17,19],[0,0,0],[0.49,0.47,0.52],[0.04,0.01,0.08],[0,0,0],[0.02,0,0.04],[0.02,0,0.04],[0.02,0,0.05],[0.02,0,0.04],[0.01,-0.02,0.04],[0,0,0],[0,0,0],[0.92,0.87,0.95],[19.71,18.23,21.1],[0,0,0.05],[0.9,0.75,0.9],[0.05,0,0.1],[0.12,-0.06,0.3],[-0.04,-0.17,0.07],[0.04,-0.1,0.19],[0.46,0.42,0.5]]
[3,[-0.18,-0.41,0.16],[0.42,0.14,0.8],[0.19,0.01,0.39],[0.92,0.87,0.96],[0,0,0],[0,-0.05,0.04],[0.37,0.03,0.63],[0.02,-0.11,0.15],[0.01,-0.15,0.18],[-0.01,-0.01,-0.01],[0.1,0.15,0,0.35],[0.25,0.1,0.8],[0.9,0.2,1.7],[0.21,0.17,0.48],[0.8,0.1,1.6],[0,0,0],[0.92,0.87,0.96],[6,5,6],[11,10,11],[16,16,17],[0,0,0],[0.5,0.47,0.53],[0.02,-0.01,0.05],[0,0,0],[0.01,-0.01,0.03],[0.01,-0.01,0.03],[0.02,0,0.03],[0.01,-0.01,0.03],[0,-0.01,0.02],[0,0,0],[0,0,0],[0.92,0.88,0.96],[22.22,20.6,23.43],[0,0,0.05],[0.85,0.7,0.9],[0.1,0,0.15],[0.3,0.08,0.55],[0.09,-0.16,0.28],[0.05,-0.23,0.2],[0.48,0.42,0.53]]
[4,[-1.26,-1.54,-0.98],[1.23,0.97,1.47],[-0.05,-0.17,0.08],[0.3,0.27,0.34],[0.0001,0,0.0001],[-0.02,-0.09,0.05],[-0.06,-0.32,0.22],[-0.01,-0.13,0.11],[0.03,-0.11,0.16],[-0.02,-0.02,-0.02],[-0.05,0,-0.15,0.1],[0.85,0.2,0.9],[0,-0.5,0.7],[0.4,0.21,0.63],[-0.1,-0.6,0.5],[0,0,0],[0.24,0.21,0.26],[2,2,2],[3,3,3],[5,4,5],[0,0,0],[0.25,0.22,0.28],[0.02,0,0.05],[0,0,0],[0.01,0,0.03],[0.01,-0.01,0.03],[0.01,-0.01,0.02],[0.01,-0.01,0.02],[0,-0.02,0.02],[0,0,0],[0,0,0],[0.47,0.43,0.53],[43.49,40.1,47.75],[0,0,0],[0.9,0.85,0.9],[0,0,0.1],[0.07,-0.14,0.28],[-0.09,-0.29,0.02],[-0.03,-0.18,0.13],[0.26,0.23,0.29]]
[5,[-1.83,-2.11,-1.4],[1.5,1.19,1.87],[0.05,-0.1,0.21],[0.43,0.37,0.52],[0,0,0.0001],[0.02,-0.06,0.08],[-0.23,-0.55,0.11],[-0.01,-0.14,0.13],[0.05,-0.11,0.21],[-0.02,-0.02,-0.02],[-0.1,-0.05,-0.2,0.1],[0.8,0.3,0.9],[-0.3,-0.9,0.5],[0.52,0.29,0.76],[-0.4,-1,0.4],[0,0,0],[0.43,0.37,0.52],[2,2,2],[3,3,3],[5,4,5],[0,0,0],[0.23,0.19,0.27],[0,-0.02,0.03],[0,-0.02,0.01],[0.01,-0.01,0.02],[0.01,-0.01,0.02],[0.01,-0.01,0.03],[0.01,-0.01,0.03],[0,0,0],[0,0,0],[0.44,0.37,0.52],[39.73,33.12,47.36],[0,0,0],[0.9,0.9,0.9],[0,0,0.05],[0.01,-0.21,0.3],[-0.17,-0.38,0],[-0.07,-0.22,0.15],[0.23,0.2,0.29]]
```

## V1 wave 2

Pre-wave decision: 1.3 leads with band `[0.10,0.15]` and excess Sharpe `[0.8,0.1,1.6]`. Run its matched `off` control and a matched exposure variant to test the gate and target separately. The 5-step state gates from wave 1 had lower bands and higher turnover than the 20-step formulas. Use two slower constructions built from breadth change and a combined breadth/volatility state. Use a signed 5-/20-step mean agreement rather than comparing two point observations to test a genuinely smoothed horizon pair.

### Exact submissions and outcomes

```jsonl
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    return fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"off"},"hypothesis":"Turn off the cash gate on the deterioration score to isolate the effect of withholding capital when all scores are nonpositive.","regime_prediction":"volatility:high>low","trial_id":"5745634adc0d4b3c9c61a5d67743e49b","prediction_hit":true}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    return fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":1,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Raise the volatility target on the deterioration exit to test whether its defensive cash timing remains useful at higher exposure.","regime_prediction":"volatility:high>low","trial_id":"feca49e41a39402e844372659aabb11c","prediction_hit":true}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    fast = rolling_mean(s, 5)\n    slow = rolling_mean(s, 20)\n    return fillna(minimum(fast, slow), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Allocate only when short and long signed averages agree; the weaker horizon sets conviction and prevents a strong single horizon from masking disagreement.","regime_prediction":"breadth:high>low","trial_id":"33335a0052134565bbb2a9fef2132db8","prediction_hit":false}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    b = X['breadth_percentile']\n    return fillna(where(b > shift(b, 5), s, -abs(s)), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Confirm signed trend with improving breadth instead of an absolute breadth threshold, testing entry during developing participation and cash during deterioration.","regime_prediction":"breadth:low>high","trial_id":"f6e94c0786b54b13ae9555f799a26459","prediction_hit":true}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    b = X['breadth_percentile']\n    v = X['volatility_percentile']\n    return fillna(where(b > v, s, -abs(s)), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Allocate to positive signed trends only when breadth state exceeds volatility state, testing whether participation should clear a hurdle that tightens as volatility rises.","regime_prediction":"volatility:low>high","trial_id":"40e58d72c1de4113985173172e9a8492","prediction_hit":false}
```

### Public metrics

```jsonl
[1,[-0.04,-0.34,0.29],[0.24,-0.05,0.49],[0.19,0.02,0.39],[0.98,0.95,0.99],[0,0,0],[0,-0.05,0.04],[0.35,0.02,0.68],[0.01,-0.11,0.14],[0,-0.12,0.15],[-0.01,-0.01,-0.01],[0.1,0.15,-0.05,0.3],[0.25,0.1,0.85],[0.8,0,1.5],[0.23,0.18,0.49],[0.7,-0.1,1.4],[0,0,0],[0.98,0.95,0.99],[6,6,6],[11,11,11],[16,16,17],[0,0,0],[0.53,0.52,0.55],[0.02,-0.01,0.05],[0,0,0],[0.01,-0.01,0.03],[0.01,-0.01,0.03],[0.02,0,0.03],[0.01,-0.02,0.02],[0,-0.01,0.02],[0,0,0],[0,0,0],[0.98,0.96,1],[23.7,22.24,24.73],[0,0,0.05],[0.85,0.7,0.9],[0.1,0,0.15],[0.28,0,0.49],[0.08,-0.08,0.3],[0.03,-0.2,0.23],[0.52,0.46,0.57]]
[2,[-0.17,-0.43,0.11],[0.42,0.12,0.73],[0.19,0.01,0.41],[0.92,0.88,0.96],[0,0,0],[0,-0.06,0.04],[0.38,0.11,0.68],[0.02,-0.11,0.18],[0.01,-0.16,0.19],[-0.01,-0.01,-0.01],[0.1,0.15,0,0.35],[0.25,0.1,0.7],[0.9,0.2,1.7],[0.21,0.15,0.46],[0.8,0.2,1.7],[0,0,0],[0.92,0.88,0.96],[6,5,6],[11,11,11],[16,16,17],[0,0,0],[0.5,0.48,0.53],[0.02,-0.01,0.04],[0,0,0],[0.01,0,0.03],[0.01,-0.01,0.02],[0.02,0,0.03],[0.01,-0.01,0.02],[0,-0.02,0.02],[0,0,0],[0,0,0],[0.93,0.89,0.96],[22.28,20.82,23.6],[0,0,0.1],[0.8,0.65,0.9],[0.1,0,0.15],[0.3,0.08,0.59],[0.09,-0.12,0.31],[0.05,-0.16,0.28],[0.48,0.44,0.54]]
[3,[-0.73,-1.11,-0.29],[0.61,0.32,0.93],[0.26,0.01,0.44],[0.84,0.78,0.89],[0,0,0],[-0.01,-0.04,0.02],[-0.14,-0.5,0.17],[0.05,-0.08,0.16],[0.26,0.1,0.43],[-0.01,-0.01,-0.01],[0,0.05,-0.15,0.2],[0.35,0.2,0.9],[0.3,-0.6,1],[0.37,0.24,0.7],[0.3,-0.6,1],[0,0,0],[0.84,0.78,0.89],[6,6,7],[12,11,13],[18,17,20],[0,0,0],[0.47,0.43,0.49],[0.03,0,0.06],[0,0,0],[0.01,-0.01,0.03],[0.03,-0.01,0.07],[0.04,-0.01,0.09],[0.02,-0.01,0.05],[0.03,-0.03,0.07],[0,0,0],[0,0,0],[0.85,0.79,0.9],[18.12,16.47,19.91],[0,0,0.05],[0.9,0.75,0.9],[0.05,0,0.1],[0.04,-0.23,0.29],[0.23,-0.05,0.54],[-0.06,-0.35,0.17],[0.46,0.41,0.52]]
[4,[-1.47,-1.81,-1.17],[1.33,0.98,1.7],[0.14,-0.02,0.3],[0.46,0.37,0.54],[0,0,0],[0.03,-0.01,0.07],[-0.09,-0.43,0.21],[0.03,-0.1,0.16],[0.12,-0.09,0.3],[-0.01,-0.01,0],[0,0.05,-0.15,0.2],[0.9,0.15,0.9],[0.1,-0.7,0.9],[0.42,0.21,0.7],[0.1,-0.7,0.9],[0,0,0],[0.46,0.37,0.54],[6,5,6],[11,10,12],[16,15,17],[0,0,0],[0.25,0.21,0.3],[0.02,-0.01,0.04],[0,0,0],[0.01,-0.01,0.02],[0.02,0,0.04],[0.01,-0.01,0.03],[0.01,-0.01,0.03],[0,-0.02,0.02],[0,0,0],[0,0,0],[0.46,0.38,0.54],[11.08,9.62,12.72],[0,0,0.05],[0.9,0.75,0.9],[0.05,0,0.1],[0.07,-0.21,0.34],[-0.02,-0.25,0.15],[0,-0.22,0.16],[0.26,0.22,0.32]]
[5,[-1.47,-1.87,-1.11],[1.33,1.04,1.76],[0.12,-0.01,0.25],[0.48,0.4,0.54],[0,0,0],[0.01,-0.02,0.06],[-0.02,-0.35,0.28],[0,-0.12,0.12],[0.05,-0.13,0.21],[-0.01,-0.01,0],[-0.05,0,-0.15,0.15],[0.9,0.2,0.9],[0.1,-0.6,0.8],[0.31,0.22,0.63],[0.1,-0.6,0.8],[0,0,0],[0.48,0.4,0.54],[6,5,6],[11,10,12],[16,15,17],[0,0,0],[0.26,0.22,0.29],[0.01,-0.01,0.03],[0,0,0],[0,-0.01,0.01],[0.01,-0.01,0.03],[0.01,-0.01,0.02],[0.01,-0.01,0.02],[0.01,-0.01,0.03],[0,0,0],[0,0,0],[0.48,0.4,0.54],[11.8,10.17,13.49],[0,0,0.05],[0.9,0.85,0.9],[0.05,0,0.05],[0.02,-0.2,0.28],[-0.04,-0.26,0.18],[0.04,-0.12,0.21],[0.25,0.2,0.3]]
```

## V1 wave 3

Root feature clarification received after wave 2. `vol_ratio_5_20`, `amount_ratio_5_20`, `return_20_rank` and `return_60_rank` are cross-sectional ranks in `[0,1]`. The endpoint `1` is a rank endpoint. None appeared in an earlier submission. The wave 3 rank overlay uses the last two only as positive relative ordering weights on a signed score.

Pre-wave decision: both gated deterioration constructions and the `off` control tied at `[0.10,0.15]`. The `off` control had lower displayed Sharpe (`0.7` vs `0.8`) and higher turnover (`23.7` vs `22.22`), with overlapping bounds. The higher volatility target earned the same displayed band and Sharpe as 1.3. Separate the deterioration hurdle from the underlying signed feature using a plain signed control. Test smoothing the fast side of the deterioration comparison, check whether trailing relative agreement adds to ranking within valid signed trends, and test a narrower stress override that requires both weakening breadth and rising volatility. Use one allocation variant to see whether two concentrated seats retain the effect.

### Exact submissions and outcomes

```jsonl
{"signal_code":"def f(X):\n    return fillna(X['vol_scaled_return'], -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Use signed trend alone as the matched control for the additional twenty-step deterioration hurdle.","regime_prediction":"breadth:low>high","trial_id":"d017c4dd9562456284382b1949d2f4ef","prediction_hit":true}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    fast = rolling_mean(s, 5)\n    slow = rolling_mean(s, 20)\n    return fillna(minimum(fast, fast - slow), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Compare short and long signed trend averages to keep the deterioration exit while reducing the impact of transitory daily changes.","regime_prediction":"volatility:high>low","trial_id":"ec4a57f2adcf4cf4aafeefa7331a2da0","prediction_hit":false}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    q = minimum(s, s - rolling_mean(s, 20))\n    agreement = minimum(X['return_20_rank'], X['return_60_rank'])\n    return fillna(q * (0.5 + 0.5 * agreement), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Give extra within-seat priority to stronger relative agreement across both return horizons after requiring the same signed deterioration hurdle.","regime_prediction":"dispersion:high>low","trial_id":"484798d21089424b9572ef663bfb7d96","prediction_hit":true}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    q = minimum(s, s - rolling_mean(s, 20))\n    b = X['breadth_percentile']\n    v = X['volatility_percentile']\n    stressed = where(b < shift(b, 5), v - shift(v, 5), 0.0)\n    return fillna(where(stressed > 0, -abs(q), q), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Override a signed trend only when breadth falls and volatility rises together, testing a stress exit in place of a blanket low-volatility condition.","regime_prediction":"volatility:high>low","trial_id":"f3225877d714438782934ad76ed3bdb5","prediction_hit":true}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    return fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)","construction":{"mode":"long_only","top_k":2,"volatility_target":0.5,"weight_cap":0.5,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Admit two concentrated seats under the same signed deterioration hurdle to test whether diversification improves the one-seat result.","regime_prediction":"volatility:high>low","trial_id":"480dd2de74e1470f923a9512ffb579e2","prediction_hit":true}
```

### Public metrics

```jsonl
[1,[-0.08,-0.31,0.18],[0.27,0.02,0.59],[0.25,0.07,0.49],[0.93,0.89,0.96],[0,0,0],[0.01,-0.03,0.05],[0.33,0.07,0.58],[0.01,-0.1,0.15],[0.07,-0.09,0.25],[-0.01,-0.01,-0.01],[0.1,0.15,0,0.35],[0.25,0.1,0.6],[0.9,0.3,1.6],[0.23,0.15,0.4],[0.8,0.2,1.6],[0,0,0],[0.93,0.89,0.96],[6,5,6],[11,11,11],[16,16,17],[0,0,0],[0.51,0.48,0.53],[0.03,0.01,0.06],[0,0,0],[0.01,0,0.03],[0.01,0,0.03],[0.02,0,0.03],[0.01,-0.01,0.03],[0,-0.02,0.02],[0,0,0],[0,0,0],[0.94,0.9,0.97],[22.53,21.35,23.67],[0.05,0,0.05],[0.8,0.65,0.9],[0.1,0,0.15],[0.25,0.01,0.49],[0.01,-0.17,0.26],[0.16,-0.05,0.35],[0.51,0.45,0.57]]
[2,[0.01,-0.29,0.33],[0.18,-0.17,0.51],[0.08,-0.11,0.24],[0.91,0.86,0.95],[0,0,0],[0,-0.05,0.03],[0.24,-0.08,0.56],[-0.07,-0.19,0.08],[0.05,-0.12,0.23],[-0.01,-0.01,-0.01],[0.05,0.1,-0.1,0.25],[0.35,0.1,0.9],[0.5,-0.2,1.4],[0.31,0.2,0.55],[0.5,-0.2,1.3],[0,0,0],[0.91,0.86,0.95],[6,6,6],[11,11,12],[16,16,17],[0,0,0],[0.49,0.47,0.52],[0.01,-0.02,0.04],[0,0,0],[0,-0.01,0.02],[0.02,-0.01,0.05],[0.04,0.02,0.07],[0.01,-0.02,0.04],[0.02,-0.02,0.05],[0,0,0],[0,0,0],[0.92,0.87,0.95],[21.52,20.04,23.05],[0.05,0,0.05],[0.9,0.75,0.9],[0.05,0,0.1],[0.09,-0.16,0.35],[0.15,-0.13,0.45],[0.03,-0.21,0.25],[0.52,0.46,0.58]]
[3,[-0.24,-0.53,0.04],[0.32,0.04,0.6],[0.25,0.07,0.47],[0.92,0.86,0.96],[0,0,0],[0.01,-0.03,0.05],[0.13,-0.1,0.46],[0.05,-0.04,0.19],[0.15,-0.01,0.36],[-0.01,-0.01,-0.01],[0.1,0.15,0,0.3],[0.35,0.15,0.8],[0.7,0.2,1.6],[0.3,0.16,0.46],[0.7,0.2,1.5],[0,0,0],[0.92,0.86,0.96],[6,6,6],[11,11,12],[16,16,18],[0,0,0],[0.51,0.47,0.53],[0.02,-0.01,0.05],[0,0,0],[0.01,0,0.03],[0.01,-0.01,0.03],[0.02,0,0.03],[0,-0.01,0.02],[0,-0.02,0.02],[0,0,0],[0,0,0],[0.93,0.87,0.97],[21.68,19.99,23.31],[0,0,0.05],[0.85,0.7,0.9],[0.1,0,0.15],[0.22,0.05,0.5],[0.09,-0.09,0.25],[0.04,-0.14,0.29],[0.48,0.43,0.53]]
[4,[-0.77,-1.11,-0.43],[0.87,0.56,1.22],[0.16,-0.03,0.32],[0.69,0.62,0.76],[0,0,0],[0.02,-0.02,0.06],[0.26,-0.07,0.56],[-0.03,-0.15,0.1],[0.03,-0.16,0.15],[-0.01,-0.01,-0.01],[0.05,0.1,-0.05,0.25],[0.4,0.1,0.9],[0.6,-0.2,1.3],[0.28,0.16,0.54],[0.6,-0.2,1.2],[0,0,0],[0.69,0.62,0.76],[6,5,6],[11,10,12],[16,15,17],[0,0,0],[0.38,0.34,0.41],[0.01,-0.02,0.04],[0,0,0],[0.01,-0.01,0.02],[0.01,-0.01,0.03],[0.01,0,0.03],[0.01,-0.01,0.02],[0,-0.02,0.02],[0,0,0],[0,0,0],[0.69,0.63,0.76],[16.67,14.91,18.53],[0,0,0.05],[0.9,0.75,0.9],[0.05,0,0.15],[0.19,-0.06,0.48],[0.1,-0.1,0.29],[0.01,-0.14,0.16],[0.37,0.32,0.42]]
[5,[-0.36,-0.63,-0.14],[0.42,0.17,0.76],[0.14,-0.03,0.31],[0.56,0.51,0.61],[0,0,0],[0.01,-0.03,0.04],[0.19,-0.04,0.47],[0.01,-0.1,0.1],[0,-0.16,0.13],[-0.01,-0.01,-0.01],[0.05,0.1,-0.05,0.2],[0.45,0.15,0.9],[0.6,-0.1,1.4],[0.24,0.15,0.45],[0.5,-0.2,1.3],[0,0,0],[0.44,0.41,0.46],[6,6,6],[12,11,12],[17,17,18],[0,0,0],[0.47,0.44,0.49],[0.02,0,0.04],[0,0,0],[0.01,0,0.03],[0.01,-0.01,0.03],[0.02,0,0.03],[0.01,-0.02,0.03],[0,-0.02,0.02],[0,0,0],[0,0,0],[0.88,0.82,0.92],[19.42,17.99,20.64],[0.05,0,0.05],[0.85,0.7,0.9],[0.05,0,0.15],[0.17,-0.02,0.36],[0,-0.11,0.12],[0.03,-0.15,0.2],[0.44,0.4,0.49]]
```

## V1 wave 4

Pre-wave decision: 3.1 matched the leading deterioration band and Sharpe, with a better reported delay interval. A 5-step matched cadence variant tests whether faster updates help the simple signed signal under costs and delay. Use one longer deterioration reference as a parameter sensitivity check. Test a soft cash hurdle that rises when breadth weakens against its trailing mean and a previously positive trend was stronger. The combined hard override in 3.4 lowered the band edge by 0.05 versus 1.3. A continuous hurdle allows sufficiently strong positive trends to survive that state.

### Exact submissions and outcomes

```jsonl
{"signal_code":"def f(X):\n    return fillna(X['vol_scaled_return'], -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":5,"cash_gate":"positive_score"},"hypothesis":"Update the signed trend seat more frequently to test whether quicker entry and cash exits survive higher turnover and delayed fills.","regime_prediction":"breadth:low>high","trial_id":"575f95e14a4648c49a9b24c7c238c92a","prediction_hit":true}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    return fillna(minimum(s, s - rolling_mean(s, 60)), -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Use a longer signed trend reference to test whether the deterioration exit is stable to the baseline horizon at the same trading cadence.","regime_prediction":"volatility:high>low","trial_id":"1a9fab3c2eaf451fa637318a256dbf94","prediction_hit":true}
{"signal_code":"def f(X):\n    s = X['vol_scaled_return']\n    b = X['breadth_percentile']\n    weakness = maximum(0.0, rolling_mean(b, 20) - b)\n    hurdle = weakness * maximum(0.0, rolling_mean(s, 20))\n    return fillna(s - hurdle, -999.0)","construction":{"mode":"long_only","top_k":1,"volatility_target":0.5,"weight_cap":1,"rebalance_step":20,"cash_gate":"positive_score"},"hypothesis":"Raise the signed trend hurdle as breadth weakens relative to its trailing mean, allowing strong positive trends to retain exposure while weak trends go to cash.","regime_prediction":"breadth:low>high","trial_id":"5829d20ad9674fb8aa8539d8017e8f26","prediction_hit":true}
```

### Public metrics

```jsonl
[1,[-0.42,-0.65,-0.13],[0.19,-0.07,0.47],[0.12,-0.04,0.31],[0.91,0.87,0.93],[0.0001,0.0001,0.0001],[0,-0.09,0.12],[-0.13,-0.43,0.2],[0,-0.12,0.11],[0.05,-0.1,0.21],[-0.04,-0.04,-0.04],[-0.05,0,-0.15,0.15],[0.6,0.3,0.9],[0.1,-0.5,0.8],[0.47,0.26,0.7],[-0.2,-0.8,0.6],[0,0,0],[0.91,0.87,0.93],[2,2,2],[3,3,3],[5,4,5],[0,0,0],[0.48,0.46,0.5],[0.03,0.01,0.06],[0,0,0],[0.01,0,0.03],[0.01,0,0.03],[0.02,0,0.04],[0.01,-0.01,0.03],[0,-0.02,0.02],[0.0001,0.0001,0.0001],[0,0,0],[0.91,0.88,0.94],[84.47,81.51,87.69],[0,0,0],[0.9,0.9,0.9],[0,0,0.05],[0.03,-0.19,0.3],[-0.18,-0.33,0.03],[0.03,-0.14,0.21],[0.47,0.43,0.5]]
[2,[-0.14,-0.46,0.17],[0.28,-0.05,0.51],[0.14,-0.09,0.36],[0.91,0.85,0.95],[0,0,0],[0.02,-0.02,0.06],[0.28,-0.06,0.57],[-0.03,-0.18,0.1],[-0.01,-0.19,0.15],[-0.01,-0.01,-0.01],[0.05,0.1,-0.1,0.25],[0.4,0.15,0.9],[0.6,-0.2,1.3],[0.26,0.17,0.58],[0.5,-0.3,1.2],[0,0,0],[0.91,0.85,0.95],[6,5,6],[11,10,12],[16,16,17],[0,0,0],[0.49,0.46,0.51],[0.02,0,0.05],[0,0,0],[0.01,-0.01,0.03],[0.01,-0.01,0.03],[0.02,0,0.04],[0.01,-0.01,0.03],[0,-0.02,0.02],[0,0,0],[0,0,0],[0.91,0.86,0.95],[21.63,19.94,22.95],[0,0,0.05],[0.9,0.75,0.9],[0.05,0,0.1],[0.17,-0.11,0.4],[0,-0.17,0.2],[0.1,-0.07,0.28],[0.48,0.41,0.54]]
[3,[-0.11,-0.33,0.18],[0.27,-0.01,0.54],[0.24,0.07,0.48],[0.92,0.87,0.95],[0,0,0],[0,-0.03,0.05],[0.29,0.06,0.55],[0.02,-0.12,0.18],[0.07,-0.12,0.26],[-0.01,-0.01,-0.01],[0.1,0.15,-0.05,0.3],[0.25,0.1,0.85],[0.8,0.1,1.5],[0.23,0.15,0.46],[0.8,0,1.5],[0,0,0],[0.92,0.87,0.95],[6,5,6],[11,11,11],[16,16,17],[0,0,0],[0.5,0.47,0.53],[0.03,0,0.06],[0,0,0],[0.01,0,0.03],[0.01,0,0.03],[0.02,0,0.04],[0.01,-0.01,0.03],[0,-0.02,0.03],[0,0,0],[0,0,0],[0.92,0.88,0.95],[22.23,20.76,23.32],[0.05,0,0.05],[0.85,0.65,0.9],[0.1,0,0.2],[0.28,0.06,0.51],[0.02,-0.16,0.21],[0.09,-0.13,0.31],[0.5,0.45,0.56]]
```

The V1 completion budget returned V1 0, V2 6, C5 583. Root further clarified that `vol_ratio_5_20` ranks a short-window return-volatility to longer-window return-volatility ratio and `amount_ratio_5_20` ranks a short-window traded-amount to longer-window traded-amount ratio. Neither feature was used. The rank agreement in 3.3 had a positive ordering weight and did not change the sign of its signed hurdle score for finite inputs.

## V2 selection frozen before feedback

Replay the six distinct V1 leaders. Every selected V1 band starts at `0.10` and ends at `0.15`. Order by excess Sharpe center, then the double-cost bound, then delay lower bound and center. All six reported the same double-cost delta `[-0.01,-0.01,-0.01]`. The columns below preserve the full V1 CAGR tuple and the reported Sharpe and delay arrays.

| Replay order | V1 slot | V1 trial ID | V1 excess CAGR tuple | V1 excess Sharpe | V1 delay delta |
| --- | --- | --- | --- | --- | --- |
| 1 | 3.1 | `d017c4dd9562456284382b1949d2f4ef` | `[0.1,0.15,0,0.35]` | `[0.8,0.2,1.6]` | `[0.01,-0.03,0.05]` |
| 2 | 4.3 | `5829d20ad9674fb8aa8539d8017e8f26` | `[0.1,0.15,-0.05,0.3]` | `[0.8,0,1.5]` | `[0,-0.03,0.05]` |
| 3 | 1.3 | `912e52fb4f704865bf32dd9aacb421a0` | `[0.1,0.15,0,0.35]` | `[0.8,0.1,1.6]` | `[0,-0.05,0.04]` |
| 4 | 2.2 | `feca49e41a39402e844372659aabb11c` | `[0.1,0.15,0,0.35]` | `[0.8,0.2,1.7]` | `[0,-0.06,0.04]` |
| 5 | 3.3 | `484798d21089424b9572ef663bfb7d96` | `[0.1,0.15,0,0.3]` | `[0.7,0.2,1.5]` | `[0.01,-0.03,0.05]` |
| 6 | 2.1 | `5745634adc0d4b3c9c61a5d67743e49b` | `[0.1,0.15,-0.05,0.3]` | `[0.7,-0.1,1.4]` | `[0,-0.05,0.04]` |

Pre-wave decision: replay rows 1–5 in wave 1 and row 6 in wave 2. All four fields are copied verbatim from the chosen V1 submissions, including the code's whitespace and the control's explicit `off`. Wave 2 selection is fixed before wave 1 feedback.

### V2 wave 1 outcomes

Each V2 row reuses the exact four fields recorded in its V1 slot. The returned public feedback is limited to the threshold label.

| V1 slot | V2 trial ID | Oracle feedback |
| --- | --- | --- |
| 3.1 | `5d57121f0caa498f9d498b79c2b4eee1` | `{"threshold":"pass"}` |
| 4.3 | `4fef257e84464619aa5088844f661daa` | `{"threshold":"pass"}` |
| 1.3 | `efdb7d8db0334467b3c9300685203bf1` | `{"threshold":"pass"}` |
| 2.2 | `5ca355a9a46c44daa2cad00e91023896` | `{"threshold":"pass"}` |
| 3.3 | `b535a89e55f6410ca868a48bd6fbb13d` | `{"threshold":"pass"}` |

### V2 wave 2

Pre-wave decision: replay 2.1 as fixed above regardless of the first wave's threshold labels.

| V1 slot | V2 trial ID | Oracle feedback |
| --- | --- | --- |
| 2.1 | `3480ab6789d34577aee8dbe5c0b46afd` | `{"threshold":"pass"}` |

## Handoff to Root

Final `oracle_budget_status` returned `{"remaining":{"V1":0,"V2":0},"C5":589,"V0":"unlimited"}`. Eighteen V1 evaluations and six exact V2 replays returned trial IDs. The two initial requests accounted for ten additional indexed `INVALID_SUBMISSION` responses before any budget was spent. All six V2 replays returned `pass`.

The three finalists follow the V1 selection order among the passing trials. All three use `long_only`, one seat, volatility target `0.5`, weight cap `1`, a 20-step rebalance, and `positive_score`.

| Rank | Mechanism | V1 trial ID | Exact V2 trial ID | V1 excess CAGR band | V1 excess Sharpe | V1 double-cost delta | V1 delay delta |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Signed trend with positive-score cash gate | `d017c4dd9562456284382b1949d2f4ef` | `5d57121f0caa498f9d498b79c2b4eee1` | `[0.10,0.15]` | `[0.8,0.2,1.6]` | `[-0.01,-0.01,-0.01]` | `[0.01,-0.03,0.05]` |
| 2 | Signed trend with a rising hurdle as breadth weakens | `5829d20ad9674fb8aa8539d8017e8f26` | `4fef257e84464619aa5088844f661daa` | `[0.10,0.15]` | `[0.8,0,1.5]` | `[-0.01,-0.01,-0.01]` | `[0,-0.03,0.05]` |
| 3 | Signed trend with a 20-step deterioration exit | `912e52fb4f704865bf32dd9aacb421a0` | `efdb7d8db0334467b3c9300685203bf1` | `[0.10,0.15]` | `[0.8,0.1,1.6]` | `[-0.01,-0.01,-0.01]` | `[0,-0.05,0.04]` |

- The signed-only control tied the deterioration exit and soft breadth hurdle on the displayed band and Sharpe center. The delay intervals overlap and admit deterioration. The cost feedback shows a `-0.01` delta for each finalist. The shortlist order uses the reported delay values after the band and Sharpe ties.
- The matched `off` deterioration control also tied on the V1 band and passed V2. Its V1 Sharpe center was `0.7` versus `0.8` with gating. That comparison leaves the incremental value of state-dependent cash timing uncertain. The separate breadth and volatility hard gates, the joint stress override, and signed persistence and agreement tests had lower V1 band edges than the finalists. The relative rank overlay tied on the band with a lower Sharpe center.
- The matched 5-step signed control showed turnover `[84.47,81.51,87.69]`, versus `[22.53,21.35,23.67]` at 20 steps. Its V1 double-cost delta moved from `[-0.01,-0.01,-0.01]` to `[-0.04,-0.04,-0.04]` and its excess CAGR band fell to `[-0.05,0]`. The 60-step deterioration variant and two-seat allocation also ranked below their 20-step and one-seat comparison respectively.
- Public V1 bands measure excess CAGR relative to the oracle's Base. The numeric arrays preserve quantized feedback. Zero IC and one-step holding-age values under positive gating can reflect unavailable diagnostics and were excluded from the selection argument. The V2 noisy threshold pass supplies no absolute CAGR, true-account economics, or eligibility evidence. Root evaluates the absolute target and economic criteria after locking.

