# r107b-aer17-entry-exit Blind Proposer Log

## Scope and frozen contract

- Oracle: MCP blind-r107b only; campaign `r107b-aer17-entry-exit`.
- Parent ranking: `s = X['vol_scaled_return']`; `q = minimum(s, s - rolling_mean(s, 20))`; parent output `fillna(q, -999.0)`.
- All constructions were exactly `{top_k:1,volatility_target:1.0,weight_cap:1.0,rebalance_step:20,mode:long_only,cash_gate:positive_score}`.
- The matched parent was submitted once to V0. Each valid new definition retained the unchanged q and used a market-wide gate; parent missing scores were filled to `-999.0` before gating, preserving q-positive eligibility.
- Prediction values used only schema enums: `breadth:high>low`, `volatility:low>high`, and `dispersion:low>high`.
- Ranking for V1 selection: `excess_cagr_band` lower edge descending, then `excess_sharpe` descending. The lower edge is the third element in the returned band vector.

## Control

Submission: V0 inherited matched control, trial `cbf82f8733234646a4788a7dbbe36d20`.

```python
def f(X):
    s = X['vol_scaled_return']
    q = minimum(s, s - rolling_mean(s, 20))
    return fillna(q, -999.0)
```

Hypothesis: Inherited matched control: frozen parent ranking and q-positive eligibility, with no market gate. Reference only; not a new candidate.

Prediction: `breadth:high>low`.

Public feedback: `{"status":"valid"}`. V0 is unlimited and not counted against V1/V2.

## Invalid V1 Requests

The first V1 wave contained four submissions and each returned `SIGNAL_ValueError:5` without a trial ID. The raw q was not filled before `where`, leaving non-finite warm-up scores. Each consumed one V1 attempt. The same four hypotheses were subsequently submitted as valid definitions with missing q filled to `-999.0`.

### Invalid 1: breadth midpoint

```python
def f(X):
    s = X['vol_scaled_return']
    q = minimum(s, s - rolling_mean(s, 20))
    b = X['breadth_percentile']
    return where(b > 0.5, q, -999.0)
```

Hypothesis: Market-wide participation gate: require breadth to exceed its midpoint while preserving q and q-positive eligibility. May avoid drawdowns as participation deteriorates; may miss early rebound participation before breadth recovers.

Prediction: `breadth:high>low`. Feedback: `SIGNAL_ValueError:5`.

### Invalid 2: volatility stress brake

```python
def f(X):
    s = X['vol_scaled_return']
    q = minimum(s, s - rolling_mean(s, 20))
    v = X['volatility_percentile']
    return where(v < 0.75, q, -999.0)
```

Hypothesis: Market-wide volatility stress brake: suspend the unchanged parent ranking in the upper volatility quartile. May avoid stress drawdowns; may miss sharp high-volatility rebounds and delay renewed participation.

Prediction: `volatility:low>high`. Feedback: `SIGNAL_ValueError:5`.

### Invalid 3: dispersion stress brake

```python
def f(X):
    s = X['vol_scaled_return']
    q = minimum(s, s - rolling_mean(s, 20))
    d = X['dispersion_percentile']
    return where(d < 0.75, q, -999.0)
```

Hypothesis: Market-wide dispersion brake: keep parent eligibility only outside the highest dispersion quartile. May avoid broad instability during dispersed conditions; may miss rebound leadership and gains when dispersion remains elevated.

Prediction: `dispersion:low>high`. Feedback: `SIGNAL_ValueError:5`.

### Invalid 4: breadth recovery confirmation

```python
def f(X):
    s = X['vol_scaled_return']
    q = minimum(s, s - rolling_mean(s, 20))
    b = X['breadth_percentile']
    return where(b > shift(b, 1), q, -999.0)
```

Hypothesis: Breadth recovery confirmation: activate unchanged parent scores only after market-wide breadth improves from its prior observable value. May avoid continued deterioration; may miss the first rebound interval before participation turns upward.

Prediction: `breadth:high>low`. Feedback: `SIGNAL_ValueError:5`.

## Valid V1 Candidates

Every definition below uses the fixed construction listed above. Feedback objects are recorded as returned by `oracle_get_feedback` or the V1 submission response.

### V1-A: breadth midpoint

Trial: `afb6a7e4e2154b0ebc19127b7e35d719`.

```python
def f(X):
    s = X['vol_scaled_return']
    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
    b = X['breadth_percentile']
    return where(b > 0.5, q, -999.0)
```

Hypothesis: Market-wide participation gate: require breadth to exceed its midpoint while preserving parent q and q-positive eligibility. May avoid drawdowns as participation deteriorates; may miss early rebound participation before breadth recovers.

Prediction: `breadth:high>low`.

Feedback:

```json
{"metrics":{"breadth_high":[-1.41,-1.7,-1.01],"breadth_low":[1.34,0.96,1.71],"breadth_mid":[0.05,-0.12,0.22],"cluster_hhi":[0.42,0.35,0.5],"commission_tax":[0,0,0],"delay_delta":[0,-0.04,0.04],"dispersion_high":[0.07,-0.25,0.36],"dispersion_low":[0.06,-0.06,0.19],"dispersion_mid":[-0.08,-0.25,0.08],"double_cost_delta":[0,-0.01,0],"excess_cagr_band":[-0.05,0,-0.15,0.15],"excess_dd_duration_frac":[0.3,0.3,0.9],"excess_gross_sharpe":[0.1,-0.7,0.8],"excess_max_dd":[0.32,0.22,0.68],"excess_sharpe":[0.1,-0.7,0.8],"halt_fraction":[0,0,0],"holding_hhi":[0.42,0.35,0.5],"holding_p25":[6,5,7],"holding_p50":[11,10,12],"holding_p75":[16,15,18],"limit_rejection":[0,0,0],"momentum_rank":[0.23,0.19,0.28],"monotonicity":[0.01,-0.01,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.02],"rank_ic_10":[0,-0.01,0.02],"rank_ic_20":[0.01,-0.01,0.02],"rank_ic_5":[0,-0.02,0.01],"rank_ic_60":[-0.01,-0.02,0.01],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.42,0.35,0.5],"turnover":[9.89,8.13,11.51],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.8,0.9],"underwater_6_20":[0.05,0,0.1],"volatility_high":[0.1,-0.18,0.33],"volatility_low":[0,-0.19,0.21],"volatility_mid":[-0.05,-0.22,0.1],"volatility_rank":[0.25,0.2,0.32]},"prediction_hit":false}
```

### V1-B: volatility stress brake

Trial: `90a47ec7ea674c189a373fe7ce43b8fd`.

```python
def f(X):
    s = X['vol_scaled_return']
    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
    v = X['volatility_percentile']
    return where(v < 0.75, q, -999.0)
```

Hypothesis: Market-wide volatility stress brake: suspend the unchanged parent ranking in the upper volatility quartile. May avoid stress drawdowns; may miss sharp high-volatility rebounds and delay renewed participation.

Prediction: `volatility:low>high`.

Feedback:

```json
{"metrics":{"breadth_high":[-1.05,-1.39,-0.68],"breadth_low":[1.11,0.79,1.43],"breadth_mid":[0.1,-0.04,0.27],"cluster_hhi":[0.62,0.52,0.7],"commission_tax":[0,0,0],"delay_delta":[0,-0.05,0.03],"dispersion_high":[0.18,-0.17,0.5],"dispersion_low":[0.02,-0.08,0.16],"dispersion_mid":[-0.01,-0.14,0.19],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.05,0.1,-0.1,0.25],"excess_dd_duration_frac":[0.4,0.15,0.9],"excess_gross_sharpe":[0.4,-0.3,1.1],"excess_max_dd":[0.33,0.2,0.54],"excess_sharpe":[0.4,-0.3,1.1],"halt_fraction":[0,0,0],"holding_hhi":[0.62,0.52,0.7],"holding_p25":[5,5,6],"holding_p50":[10,10,11],"holding_p75":[15,15,16],"limit_rejection":[0,0,0],"momentum_rank":[0.34,0.28,0.39],"monotonicity":[0.01,-0.02,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,-0.01,0.02],"rank_ic_10":[0.01,0,0.02],"rank_ic_20":[0.02,0,0.03],"rank_ic_5":[0.01,-0.01,0.03],"rank_ic_60":[0.01,-0.01,0.03],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.62,0.52,0.7],"turnover":[15.48,13.16,17.43],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.75,0.9],"underwater_6_20":[0,0,0.1],"volatility_high":[0.13,-0.1,0.4],"volatility_low":[0.06,-0.16,0.27],"volatility_mid":[0.01,-0.21,0.22],"volatility_rank":[0.32,0.27,0.38]},"prediction_hit":false}
```

### V1-C: dispersion stress brake

Trial: `d9b3d57aa4914e23bc4ee73a9e41a6b3`.

```python
def f(X):
    s = X['vol_scaled_return']
    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
    d = X['dispersion_percentile']
    return where(d < 0.75, q, -999.0)
```

Hypothesis: Market-wide dispersion brake: keep parent eligibility only outside the highest dispersion quartile. May avoid broad instability during dispersed conditions; may miss rebound leadership and gains when dispersion remains elevated.

Prediction: `dispersion:low>high`.

Feedback:

```json
{"metrics":{"breadth_high":[-0.85,-1.15,-0.46],"breadth_low":[1.09,0.7,1.43],"breadth_mid":[0.18,0.01,0.32],"cluster_hhi":[0.69,0.62,0.76],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.03,0.05],"dispersion_high":[0.29,0.03,0.57],"dispersion_low":[-0.02,-0.15,0.12],"dispersion_mid":[0.14,-0.02,0.31],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,0,0.3],"excess_dd_duration_frac":[0.25,0.1,0.7],"excess_gross_sharpe":[0.9,0.2,1.5],"excess_max_dd":[0.21,0.17,0.42],"excess_sharpe":[0.8,0.1,1.5],"halt_fraction":[0,0,0],"holding_hhi":[0.69,0.62,0.76],"holding_p25":[5,5,6],"holding_p50":[10,10,11],"holding_p75":[15,15,16],"limit_rejection":[0,0,0],"momentum_rank":[0.38,0.34,0.43],"monotonicity":[0.01,-0.01,0.04],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,-0.01,0.02],"rank_ic_10":[0.01,-0.01,0.02],"rank_ic_20":[0.01,0,0.03],"rank_ic_5":[0,-0.01,0.02],"rank_ic_60":[0.01,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.69,0.62,0.76],"turnover":[17.25,15.49,19.07],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.85,0.65,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.25,0.04,0.53],"volatility_low":[0.08,-0.1,0.31],"volatility_mid":[0.11,-0.09,0.31],"volatility_rank":[0.35,0.31,0.43]},"prediction_hit":false}
```

### V1-D: breadth recovery confirmation

Trial: `ab00a7e98ae04abc91ad3aa097e5a55d`.

```python
def f(X):
    s = X['vol_scaled_return']
    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
    b = X['breadth_percentile']
    return where(b > shift(b, 1), q, -999.0)
```

Hypothesis: Breadth recovery confirmation: activate unchanged parent scores only after market-wide breadth improves from its prior observable value. May avoid continued deterioration; may miss the first rebound interval before participation turns upward.

Prediction: `breadth:high>low`.

Feedback:

```json
{"metrics":{"breadth_high":[-1.39,-1.72,-1],"breadth_low":[1.33,0.94,1.69],"breadth_mid":[0.04,-0.12,0.16],"cluster_hhi":[0.44,0.35,0.53],"commission_tax":[0,0,0],"delay_delta":[0,-0.05,0.04],"dispersion_high":[0.05,-0.37,0.31],"dispersion_low":[0.06,-0.05,0.18],"dispersion_mid":[-0.06,-0.24,0.08],"double_cost_delta":[-0.01,-0.01,0],"excess_cagr_band":[-0.05,0,-0.2,0.15],"excess_dd_duration_frac":[0.6,0.2,0.9],"excess_gross_sharpe":[0.1,-0.9,0.8],"excess_max_dd":[0.47,0.24,0.75],"excess_sharpe":[0.1,-0.9,0.8],"halt_fraction":[0,0,0],"holding_hhi":[0.44,0.35,0.53],"holding_p25":[6,5,7],"holding_p50":[11,10,12],"holding_p75":[16,15,17],"limit_rejection":[0,0,0],"momentum_rank":[0.24,0.19,0.28],"monotonicity":[0,-0.02,0.02],"neighbor_delta":[0,0,0],"rank_ic_1":[0,-0.01,0.02],"rank_ic_10":[0,-0.01,0.02],"rank_ic_20":[0.01,0,0.02],"rank_ic_5":[0,-0.01,0.01],"rank_ic_60":[0,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.44,0.35,0.53],"turnover":[10.48,8.3,12.12],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.85,0.9],"underwater_6_20":[0,0,0.1],"volatility_high":[0.17,-0.09,0.5],"volatility_low":[-0.04,-0.24,0.14],"volatility_mid":[-0.11,-0.36,0.06],"volatility_rank":[0.26,0.2,0.32]},"prediction_hit":false}
```

### V1-E: cross-sectional market trend

Trial: `4f84a65823cd4446a5a2423c7e144700`.

```python
def f(X):
    s = X['vol_scaled_return']
    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
    m = fillna(mean(X['vol_scaled_return']), -999.0)
    return where(m > 0.0, q, -999.0)
```

Hypothesis: Market-average trend gate: retain the unchanged parent ranking only when the cross-sectional mean of past vol-scaled returns is positive. May avoid broad market deterioration; may miss early rebound participation while the aggregate remains negative.

Prediction: `breadth:high>low`.

Feedback:

```json
{"metrics":{"breadth_high":[-2.78,-3.06,-2.52],"breadth_low":[2.51,2.29,2.77],"breadth_mid":[0.01,-0.06,0.06],"cluster_hhi":[0,0,0],"commission_tax":[0,0,0],"delay_delta":[0,0,0],"dispersion_high":[-0.22,-0.5,0.07],"dispersion_low":[0.1,-0.03,0.22],"dispersion_mid":[0.02,-0.14,0.17],"double_cost_delta":[0,0,0],"excess_cagr_band":[-0.1,-0.05,-0.2,0.05],"excess_dd_duration_frac":[0.85,0.35,0.9],"excess_gross_sharpe":[-0.3,-1.1,0.4],"excess_max_dd":[0.48,0.29,0.79],"excess_sharpe":[-0.3,-1.1,0.4],"halt_fraction":[0,0,0],"holding_hhi":[0,0,0],"holding_p25":[1,1,1],"holding_p50":[1,1,1],"holding_p75":[1,1,1],"limit_rejection":[0,0,0],"momentum_rank":[0,0,0],"monotonicity":[0,0,0],"neighbor_delta":[0,0,0],"rank_ic_1":[0,0,0],"rank_ic_10":[0,0,0],"rank_ic_20":[0,0,0],"rank_ic_5":[0,0,0],"rank_ic_60":[0,0,0],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0,0,0],"turnover":[0,0,0],"underwater_1_5":[0,0,0],"underwater_21_plus":[0.9,0.9,0.9],"underwater_6_20":[0,0,0.05],"volatility_high":[-0.05,-0.38,0.22],"volatility_low":[0,-0.14,0.17],"volatility_mid":[-0.1,-0.29,0.06],"volatility_rank":[0,0,0]},"prediction_hit":false}
```

### V1-F: volatility easing confirmation

Trial: `d5c78719c2854fd4b98556974f43a8e0`.

```python
def f(X):
    s = X['vol_scaled_return']
    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
    v = X['volatility_percentile']
    return where(v < shift(v, 1), q, -999.0)
```

Hypothesis: Volatility easing confirmation: re-enable unchanged parent eligibility only when the market-wide volatility percentile falls versus its prior observable value. May avoid ongoing stress; may miss the first rebound while volatility is still rising.

Prediction: `volatility:low>high`.

Feedback:

```json
{"metrics":{"breadth_high":[-1.43,-1.76,-1.12],"breadth_low":[1.31,0.92,1.7],"breadth_mid":[0.16,0.01,0.31],"cluster_hhi":[0.47,0.4,0.53],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.03,0.05],"dispersion_high":[0.07,-0.21,0.41],"dispersion_low":[0,-0.14,0.11],"dispersion_mid":[0.02,-0.15,0.16],"double_cost_delta":[-0.01,-0.01,0],"excess_cagr_band":[0,0.05,-0.15,0.2],"excess_dd_duration_frac":[0.75,0.2,0.9],"excess_gross_sharpe":[0.2,-0.5,1],"excess_max_dd":[0.36,0.2,0.66],"excess_sharpe":[0.2,-0.5,1],"halt_fraction":[0,0,0],"holding_hhi":[0.47,0.4,0.53],"holding_p25":[6,5,7],"holding_p50":[11,10,12],"holding_p75":[16,15,17],"limit_rejection":[0,0,0],"momentum_rank":[0.26,0.22,0.29],"monotonicity":[0,-0.02,0.02],"neighbor_delta":[0,0,0],"rank_ic_1":[0,-0.01,0.01],"rank_ic_10":[0.01,-0.01,0.02],"rank_ic_20":[0.01,0,0.02],"rank_ic_5":[0.01,0,0.02],"rank_ic_60":[0.01,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.47,0.4,0.54],"turnover":[11.35,9.89,12.66],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.8,0.9],"underwater_6_20":[0.05,0,0.1],"volatility_high":[0.12,-0.11,0.4],"volatility_low":[0.09,-0.13,0.29],"volatility_mid":[-0.11,-0.33,0.09],"volatility_rank":[0.24,0.19,0.3]},"prediction_hit":false}
```

### V1-G: dispersion contraction confirmation

Trial: `8f54674c7ac140c1a5f5e0584a3894cb`.

```python
def f(X):
    s = X['vol_scaled_return']
    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
    d = X['dispersion_percentile']
    return where(d < shift(d, 1), q, -999.0)
```

Hypothesis: Dispersion contraction confirmation: keep unchanged parent eligibility only as market-wide dispersion falls versus its prior observable value. May avoid deteriorating breadth of outcomes; may miss the early rebound while dispersion remains elevated.

Prediction: `dispersion:low>high`.

Feedback:

```json
{"metrics":{"breadth_high":[-1.23,-1.53,-0.85],"breadth_low":[1.53,1.16,1.88],"breadth_mid":[0.16,-0.02,0.3],"cluster_hhi":[0.48,0.39,0.57],"commission_tax":[0,0,0],"delay_delta":[-0.02,-0.05,0.01],"dispersion_high":[0.38,0.13,0.66],"dispersion_low":[-0.02,-0.12,0.08],"dispersion_mid":[0.1,-0.08,0.24],"double_cost_delta":[-0.01,-0.01,0],"excess_cagr_band":[0.15,0.2,0,0.35],"excess_dd_duration_frac":[0.25,0.1,0.75],"excess_gross_sharpe":[1,0.4,1.6],"excess_max_dd":[0.21,0.14,0.38],"excess_sharpe":[1,0.3,1.6],"halt_fraction":[0,0,0],"holding_hhi":[0.48,0.39,0.57],"holding_p25":[6,5,6],"holding_p50":[11,10,12],"holding_p75":[16,15,17],"limit_rejection":[0,0,0],"momentum_rank":[0.27,0.22,0.32],"monotonicity":[0.01,-0.01,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.02],"rank_ic_10":[0,-0.01,0.01],"rank_ic_20":[0,-0.01,0.01],"rank_ic_5":[0.01,-0.01,0.02],"rank_ic_60":[0,-0.02,0.01],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.48,0.39,0.58],"turnover":[11.8,9.59,13.55],"underwater_1_5":[0.05,0,0.05],"underwater_21_plus":[0.8,0.65,0.9],"underwater_6_20":[0.1,0.05,0.2],"volatility_high":[0.34,0.13,0.65],"volatility_low":[0.03,-0.15,0.18],"volatility_mid":[0.11,-0.04,0.25],"volatility_rank":[0.25,0.19,0.31]},"prediction_hit":false}
```

### V1-H: cross-sectional close strength

Trial: `98c7a44fe3ce414890e1794b25864c57`.

```python
def f(X):
    s = X['vol_scaled_return']
    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
    c = fillna(mean(X['close_pos_in_range']), -999.0)
    return where(c > 0.55, q, -999.0)
```

Hypothesis: Market-wide close-strength participation gate: require the cross-sectional mean close position in daily ranges to exceed 0.55. May avoid weak closing participation; may miss rebounds that recover from weak closes.

Prediction: `breadth:high>low`.

Feedback:

```json
{"metrics":{"breadth_high":[-2.78,-3.04,-2.56],"breadth_low":[2.51,2.29,2.74],"breadth_mid":[0.01,-0.06,0.08],"cluster_hhi":[0,0,0],"commission_tax":[0,0,0],"delay_delta":[0,0,0],"dispersion_high":[-0.22,-0.64,0.05],"dispersion_low":[0.1,0,0.22],"dispersion_mid":[0.02,-0.14,0.18],"double_cost_delta":[0,0,0],"excess_cagr_band":[-0.1,-0.05,-0.2,0.1],"excess_dd_duration_frac":[0.85,0.35,0.9],"excess_gross_sharpe":[-0.3,-1.1,0.6],"excess_max_dd":[0.48,0.24,0.8],"excess_sharpe":[-0.3,-1.1,0.6],"halt_fraction":[0,0,0],"holding_hhi":[0,0,0],"holding_p25":[1,1,1],"holding_p50":[1,1,1],"holding_p75":[1,1,1],"limit_rejection":[0,0,0],"momentum_rank":[0,0,0],"monotonicity":[0,0,0],"neighbor_delta":[0,0,0],"rank_ic_1":[0,0,0],"rank_ic_10":[0,0,0],"rank_ic_20":[0,0,0],"rank_ic_5":[0,0,0],"rank_ic_60":[0,0,0],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0,0,0],"turnover":[0,0,0],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.85,0.9],"underwater_6_20":[0,0,0.05],"volatility_high":[-0.05,-0.32,0.25],"volatility_low":[0,-0.14,0.17],"volatility_mid":[-0.1,-0.31,0.07],"volatility_rank":[0,0,0]},"prediction_hit":false}
```

### V1-I: limit-down stress gate

Trial: `274eb8911ab14b6cbea3255a434791fd`.

```python
def f(X):
    s = X['vol_scaled_return']
    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)
    h = fillna(mean(X['limit_down_hit']), -999.0)
    return where(h < 0.05, q, -999.0)
```

Hypothesis: Market-wide limit-down stress gate: suspend the unchanged parent ranking when cross-sectional limit-down incidence reaches 5%. May avoid acute systemic drawdowns; may miss fast rebounds immediately after stress events.

Prediction: `volatility:low>high`.

Feedback:

```json
{"metrics":{"breadth_high":[-0.17,-0.52,0.12],"breadth_low":[0.42,0.08,0.69],"breadth_mid":[0.19,0,0.42],"cluster_hhi":[0.92,0.87,0.96],"commission_tax":[0,0,0],"delay_delta":[0,-0.05,0.05],"dispersion_high":[0.38,0.03,0.66],"dispersion_low":[0.02,-0.09,0.17],"dispersion_mid":[0.01,-0.16,0.17],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,0,0.35],"excess_dd_duration_frac":[0.25,0.1,0.8],"excess_gross_sharpe":[0.9,0.2,1.7],"excess_max_dd":[0.21,0.16,0.49],"excess_sharpe":[0.8,0.1,1.7],"halt_fraction":[0,0,0],"holding_hhi":[0.92,0.87,0.96],"holding_p25":[6,5,6],"holding_p50":[11,11,11],"holding_p75":[16,16,17],"limit_rejection":[0,0,0],"momentum_rank":[0.5,0.47,0.53],"monotonicity":[0.02,-0.01,0.05],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.03],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.02,0,0.03],"rank_ic_5":[0.01,-0.01,0.03],"rank_ic_60":[0,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.93,0.88,0.97],"turnover":[22.28,20.82,23.63],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.8,0.65,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.3,0.06,0.53],"volatility_low":[0.09,-0.12,0.31],"volatility_mid":[0.05,-0.19,0.23],"volatility_rank":[0.48,0.44,0.53]},"prediction_hit":false}
```

## V1 Central Ranking and V2 Selection

Lower edge is the third value of `excess_cagr_band`; ties are then ordered by `excess_sharpe`. Six distinct V1 definitions were selected for exact V2 evaluation:

| V1 order | Mechanism | V1 trial | Excess CAGR band | Lower edge | Excess Sharpe | V2 selected |
| --- | --- | --- | --- | ---: | ---: | --- |
| 1 | Dispersion contraction confirmation | `8f54674c7ac140c1a5f5e0584a3894cb` | `[0.15,0.2,0,0.35]` | 0 | 1.0 | Yes |
| 2-3 | Dispersion stress brake | `d9b3d57aa4914e23bc4ee73a9e41a6b3` | `[0.1,0.15,0,0.3]` | 0 | 0.8 | Yes |
| 2-3 | Limit-down stress gate | `274eb8911ab14b6cbea3255a434791fd` | `[0.1,0.15,0,0.35]` | 0 | 0.8 | Yes |
| 4 | Volatility stress brake | `90a47ec7ea674c189a373fe7ce43b8fd` | `[0.05,0.1,-0.1,0.25]` | -0.1 | 0.8 | Yes |
| 5 | Volatility easing confirmation | `d5c78719c2854fd4b98556974f43a8e0` | `[0,0.05,-0.15,0.2]` | -0.15 | 0.2 | Yes |
| 6 | Breadth midpoint participation | `afb6a7e4e2154b0ebc19127b7e35d719` | `[-0.05,0,-0.15,0.15]` | -0.15 | 0.1 | Yes |
| 7 | Breadth recovery confirmation | `ab00a7e98ae04abc91ad3aa097e5a55d` | `[-0.05,0,-0.2,0.15]` | -0.2 | 0.1 | No |
| 8-9 | Cross-sectional market trend | `4f84a65823cd4446a5a2423c7e144700` | `[-0.1,-0.05,-0.2,0.05]` | -0.2 | -0.3 | No |
| 8-9 | Cross-sectional close strength | `98c7a44fe3ce414890e1794b25864c57` | `[-0.1,-0.05,-0.2,0.1]` | -0.2 | -0.3 | No |

## Exact V2 Replay Results

Each V2 submission reused its V1 `signal_code`, construction, hypothesis, and regime prediction exactly. No V2 duplicates were submitted.

| V1 trial | V2 trial | Mechanism | Public V2 feedback |
| --- | --- | --- | --- |
| `8f54674c7ac140c1a5f5e0584a3894cb` | `afc632ff980f482a91c9764bad161264` | Dispersion contraction confirmation | `{"threshold":"pass"}` |
| `d9b3d57aa4914e23bc4ee73a9e41a6b3` | `cfb45236be2749289bfe57bedb0b6ff4` | Dispersion stress brake | `{"threshold":"pass"}` |
| `274eb8911ab14b6cbea3255a434791fd` | `64dc54439fb142faa8cb5750ea172301` | Limit-down stress gate | `{"threshold":"pass"}` |
| `90a47ec7ea674c189a373fe7ce43b8fd` | `e3cca605d3e14806b9983e87c59f5788` | Volatility stress brake | `{"threshold":"pass"}` |
| `d5c78719c2854fd4b98556974f43a8e0` | `c4286c1999fd4c5cb317f45153857138` | Volatility easing confirmation | `{"threshold":"fail"}` |
| `afb6a7e4e2154b0ebc19127b7e35d719` | `242f31ad4ff6490bac96d9f13f50f928` | Breadth midpoint participation | `{"threshold":"fail"}` |

Top three V1 definitions by the prescribed central ordering, all with V2 threshold pass: dispersion contraction confirmation, dispersion stress brake, and the limit-down stress gate. These are the three proposed official-finalist candidates; no V3 was accessed.

## Budget and Closeout

| Item | Initial | Used | Remaining |
| --- | ---: | ---: | ---: |
| V1 | 18 | 13 | 5 |
| V2 | 6 | 6 | 0 |
| V0 | Unlimited | 1 control | Unlimited |

C5 was inherited at `595` on initial status and was not reset. Final oracle budget status: `{"remaining":{"V1":5,"V2":0},"C5":614,"V0":"unlimited"}`.

V1 attempts comprise four invalid raw-q submissions and nine valid candidate definitions. All nine valid candidates preserve the fixed parent ranking; six were sent as exact unique V2 replays. No absolute-return/date/asset-identity guesses or future-return information were used.
