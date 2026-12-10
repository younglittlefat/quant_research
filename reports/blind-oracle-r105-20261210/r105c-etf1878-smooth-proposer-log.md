# Blind proposer log — r105c-etf1878-smooth

## Scope and isolation

- Campaign: `r105c-etf1878-smooth`.
- Research observations came exclusively from `blind-r105c`: `oracle_describe_schema`, `oracle_budget_status`, and `oracle_submit_wave`.
- No shell, repository/source/report reads, git, databases, environment variables, other blind servers, market-identity inference, ticker inference, calendar inference, V0 probes, external services, or delegates were used.
- The sole filesystem operation was writing this explicitly requested proposer log with the patch tool. No commit or other file modification was performed.
- Anonymous features and construction choices were taken only from the schema response. Numerical feedback is retained in its original precision; hidden account details and independent evidence are not available through these calls.

## Frozen objective, grammar and selection policy

The objective was CAGR-first excess-return improvement within active-liquidity-filtered smooth trend and risk-adjusted leadership, with positive excess Sharpe, mild double-cost/delay decay, and restrained turnover. All submitted constructions used `volatility_target: 0.95`; each code definition ended with `fillna(..., -999.0)` and each excluded-admission branch used `-999.0`.

Every candidate definition was frozen before submitting its wave. Later V1 waves were adaptive exploration, not untouched confirmation. V2 reused the exact original four submission fields: `signal_code`, `construction`, `hypothesis`, and `regime_prediction`. The six V2 definitions were selected and frozen together before observing any V2 feedback.

Ranking used `excess_cagr_band[0]` descending, then `excess_sharpe[0]` descending. Exact ties on both reported values retained original V1 submission order. This explicit array convention is used because schema did not provide names for all four CAGR-array elements. All four elements are preserved below; the first edge is not presented as a positive confidence bound. No annualization, confidence-level, unit or account claim was independently inferred.

Finalist eligibility required an identical V1/V2 submission and an oracle `threshold: pass`; the first three eligible definitions in the frozen ranking were selected. Parameter/horizon changes count as distinct definitions, not automatically distinct economic discoveries.

## Wave history and adaptation

1. V1 wave 1: A–E, five initial liquidity-filtered mechanisms. All CAGR lower edges were negative. B/D had the best reported Sharpe (zero); E had high turnover and weak economics.
2. V1 wave 2: F–J. Increased persistence, tested horizon agreement and drawdown orientation, and relaxed the trend regime switch. H reached a nonnegative reported CAGR-band lower edge with positive Sharpe and reduced friction.
3. V1 wave 3: K–O. Tested stable low-risk leadership, slow resilience, very long efficiency, strict liquidity admission and smoothed breadth overlays. Stronger volatility penalization reduced turnover without improving net returns. O led on Sharpe among candidates with a nonnegative CAGR edge.
4. V1 wave 4: P–R, the final three V1 definitions. Tested tempered risk, intermediate-risk admission and persistent liquidity plus worst-horizon efficiency. R led the frozen ranking on the Sharpe tie-break.
5. V2 first batch: R, O, P, H, N, all passed. Precommitted sixth candidate Q was submitted in a one-item follow-up wave and failed. No candidate was changed or resubmitted after V2 feedback.

## Budgets and completeness

Initial budget: V1=18, V2=6, C5=454. Final budget: V1=0, V2=0, C5=478. Used 18 V1 queries in batches 5+5+5+3 and 6 V2 queries in batches 5+1. C5 increased by 24, matching the 24 submissions.

All 18 V1 submissions returned feedback. All six V2 submissions returned threshold feedback. No tool error, missing result, retry, duplicate submission, abandoned pending trial, or unspent query was observed. Process wall-clock accounting was not supplied by the oracle and is not fabricated here.

## Frozen V2 selection and final outcome

Frozen V2 order: R, O, P, H, N, Q.

Finalists, in mechanical order: **R, O, P**.

| Definition | V1 trial | V2 trial | Exact fields | V2 threshold | Outcome |
|---|---|---|---|---|---|
| R | cf2084ed72954dc1972af8aad3483331 | fbc447499823474eae2975507cd3c82e | true | pass | Finalist 1 |
| O | a27a5c7e58ad43d8ba36bd9075d46727 | 451a19aea53c4ea89ec68f53474eba9f | true | pass | Finalist 2 |
| P | 324145d9347c4c958100a72e5305c22c | 3078baa042ed410c9fb9966c13023d40 | true | pass | Finalist 3 |
| H | 7a81cd4c22ee462fb5a678c395260c0b | 4c55cf75e98a40e8a48c6a1128cb63b2 | true | pass | Passed reserve |
| N | 2a49c487836844b09fef425169038624 | 93d246e0b9d54a52a15362fb83df5127 | true | pass | Passed reserve |
| Q | 56d4703b7e9b445fab8c0b52884ca6ff | 553e011156f24225a6795bacda4166eb | true | fail | Ineligible |

V2 revealed only pass/fail. It did not reveal a new V2 CAGR, Sharpe, confidence band, drawdown or turnover estimate. Therefore final ordering uses frozen V1 measurements among V2 passers; the V1 values below are not relabeled as V2 performance.

## Complete V1 economic comparison

All CAGR arrays and diagnostic point values below are raw oracle values. All reported finalists have a zero first CAGR-band edge, with additional negative elements in their four-element CAGR arrays. A V2 threshold pass alone does not establish a strictly positive CAGR lower confidence bound.

| ID | Wave | CAGR full array | Sharpe[0] | Turnover[0] | Double cost[0] | Delay[0] | Top5 weight[0] | Excess max DD[0] | Prediction hit |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| A | 1 | [-0.1,-0.05,-0.2,0.05] | -0.5 | 19.55 | -0.05 | 0.02 | 0.92 | 0.48 | false |
| B | 1 | [-0.05,0,-0.15,0.15] | 0 | 18.46 | -0.05 | -0.02 | 0.91 | 0.25 | true |
| C | 1 | [-0.05,0,-0.15,0.1] | -0.2 | 17.49 | -0.04 | 0.01 | 0.89 | 0.36 | false |
| D | 1 | [-0.05,0,-0.15,0.15] | 0 | 19.58 | -0.05 | 0.02 | 0.94 | 0.37 | false |
| E | 1 | [-0.15,-0.1,-0.2,0] | -0.8 | 25.2 | -0.06 | 0.02 | 0.54 | 0.62 | false |
| F | 2 | [-0.1,-0.05,-0.25,0.1] | -0.3 | 18.64 | -0.05 | 0 | 0.96 | 0.54 | false |
| G | 2 | [-0.05,0,-0.15,0.15] | 0 | 18.91 | -0.05 | 0.01 | 0.93 | 0.4 | true |
| H | 2 | [0,0.05,-0.15,0.15] | 0.1 | 10.92 | -0.03 | 0.01 | 0.9 | 0.28 | true |
| I | 2 | [-0.1,-0.05,-0.2,0] | -0.5 | 18.18 | -0.05 | 0.02 | 0.95 | 0.45 | true |
| J | 2 | [-0.1,-0.05,-0.2,0.05] | -0.4 | 18.28 | -0.05 | -0.01 | 0.89 | 0.57 | false |
| K | 3 | [-0.05,0,-0.2,0.1] | -0.1 | 9.41 | -0.02 | 0 | 0.85 | 0.45 | true |
| L | 3 | [-0.05,0,-0.15,0.1] | -0.2 | 8.69 | -0.02 | 0 | 0.84 | 0.46 | true |
| M | 3 | [-0.05,0,-0.15,0.1] | 0.1 | 7.3 | -0.02 | 0 | 0.85 | 0.42 | true |
| N | 3 | [0,0.05,-0.15,0.15] | 0.1 | 9.97 | -0.02 | 0 | 0.88 | 0.29 | true |
| O | 3 | [0,0.05,-0.1,0.15] | 0.2 | 9.91 | -0.02 | 0 | 0.87 | 0.3 | true |
| P | 4 | [0,0.05,-0.1,0.15] | 0.2 | 8.61 | -0.02 | 0.01 | 0.85 | 0.35 | true |
| Q | 4 | [0,0.05,-0.1,0.1] | 0.1 | 14.17 | -0.04 | 0 | 0.93 | 0.26 | true |
| R | 4 | [0,0.05,-0.1,0.2] | 0.3 | 12.02 | -0.03 | -0.01 | 0.88 | 0.21 | true |

## Investment, friction and regime limitations

- The final negative sentinel guard was present in all 18 definitions, and each definition was accepted by the oracle. This avoids the explicitly warned-about zero-fill preference for missing funds when valid scores are negative.
- The reported top-five weights for R/O/P were 0.88/0.87/0.85. They are below one. The feedback does not expose daily cash or total invested weight, so full investment is not proven. Neither the underlying cause nor the absence of every sentinel tie can be established from these summaries.
- E uses top_k=8; its 0.54 top-five weight cannot be interpreted as 46% cash. All other definitions use three or five positions. No candidate was described as fully invested merely from a concentration statistic.
- R/O/P reported double-cost deltas -0.03/-0.02/-0.02 and delay deltas -0.01/0.00/0.01, respectively; wider returned ranges are retained in raw feedback.
- Winning exploration candidates generally had negative high-breadth and positive low-breadth feedback. This persistent conditional asymmetry limits claims of broad regime robustness. Prediction hits are descriptive, not independent proof.
- R/O/P are economically related risk-adjusted smooth-trend definitions; P is explicitly an O variant. Distinct source definitions do not prove uncorrelated or independent mechanisms.
- No local performance computation, live nomination, production adoption, source archive, public report publication, or repository commit was attempted.

## Candidate definitions and individual economic reviews

### A — V1 wave 1

Initial mechanism: multi-horizon smooth trend consensus.

V1 trial: `f7dcc8ce7d284ccca01f3caa8514d30a`.
V2: not submitted.

Negative CAGR band and negative net excess Sharpe; broad smooth trend did not overcome cost drag. The breadth prediction failed. Not selected.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    trend = 0.45 * X[\"return_60_rank\"] + 0.25 * rolling_mean(X[\"return_20_rank\"], 10) + 0.20 * rolling_mean(X[\"vol_scaled_return\"], 20) + 0.15 * X[\"cluster_rel_return_rank\"] - 0.15 * X[\"volatility_rank\"]\n    return fillna(where(liquidity > 0.40, trend, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 5,
    "volatility_target": 0.95,
    "weight_cap": 0.35
  },
  "hypothesis": "A: Active-liquidity dual-horizon trend consensus combines persistent absolute and cluster-relative leadership while penalizing volatile noise.",
  "regime_prediction": "breadth:high>low"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    trend = 0.45 * X["return_60_rank"] + 0.25 * rolling_mean(X["return_20_rank"], 10) + 0.20 * rolling_mean(X["vol_scaled_return"], 20) + 0.15 * X["cluster_rel_return_rank"] - 0.15 * X["volatility_rank"]
    return fillna(where(liquidity > 0.40, trend, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -0.74,
      -1,
      -0.35
    ],
    "breadth_low": [
      0.48,
      0.13,
      0.8
    ],
    "breadth_mid": [
      0.01,
      -0.17,
      0.25
    ],
    "cluster_hhi": [
      0.51,
      0.48,
      0.55
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0.02,
      -0.01,
      0.05
    ],
    "dispersion_high": [
      -0.35,
      -0.75,
      -0.04
    ],
    "dispersion_low": [
      0.17,
      0.06,
      0.3
    ],
    "dispersion_mid": [
      -0.02,
      -0.19,
      0.16
    ],
    "double_cost_delta": [
      -0.05,
      -0.05,
      -0.05
    ],
    "excess_cagr_band": [
      -0.1,
      -0.05,
      -0.2,
      0.05
    ],
    "excess_dd_duration_frac": [
      0.9,
      0.4,
      0.9
    ],
    "excess_gross_sharpe": [
      -0.1,
      -0.8,
      0.6
    ],
    "excess_max_dd": [
      0.48,
      0.27,
      0.76
    ],
    "excess_sharpe": [
      -0.5,
      -1.1,
      0.2
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.18,
      0.17,
      0.18
    ],
    "holding_p25": [
      6,
      6,
      7
    ],
    "holding_p50": [
      12,
      12,
      13
    ],
    "holding_p75": [
      18,
      18,
      19
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.47,
      0.46,
      0.49
    ],
    "monotonicity": [
      -0.02,
      -0.05,
      0.01
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0,
      0,
      0.01
    ],
    "rank_ic_10": [
      -0.01,
      -0.03,
      0.01
    ],
    "rank_ic_20": [
      -0.01,
      -0.03,
      0.01
    ],
    "rank_ic_5": [
      -0.01,
      -0.02,
      0.01
    ],
    "rank_ic_60": [
      0,
      -0.03,
      0.03
    ],
    "slippage": [
      0.0002,
      0.0002,
      0.0002
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.92,
      0.89,
      0.94
    ],
    "turnover": [
      19.55,
      18.57,
      20.44
    ],
    "underwater_1_5": [
      0,
      0,
      0
    ],
    "underwater_21_plus": [
      0.9,
      0.9,
      0.9
    ],
    "underwater_6_20": [
      0,
      0,
      0.05
    ],
    "volatility_high": [
      -0.22,
      -0.47,
      0.05
    ],
    "volatility_low": [
      0.11,
      -0.07,
      0.32
    ],
    "volatility_mid": [
      -0.05,
      -0.22,
      0.07
    ],
    "volatility_rank": [
      0.5,
      0.44,
      0.55
    ]
  },
  "prediction_hit": false
}
```

### B — V1 wave 1

Initial mechanism: risk-adjusted efficiency leadership.

V1 trial: `86d98099770147238f0675454d27deb4`.
V2: not submitted.

Near-zero excess Sharpe and negative CAGR lower bound; low-risk efficiency improved on broad trend but turnover and cost drag remained high. Superseded by longer-horizon variants.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    efficiency = rolling_mean(X[\"vol_scaled_return\"], 20) / (0.35 + X[\"volatility_rank\"])\n    score = 0.60 * efficiency + 0.30 * X[\"return_60_rank\"] + 0.15 * rolling_mean(X[\"cluster_rel_return_rank\"], 10) - 0.10 * X[\"volatility_rank\"]\n    return fillna(where(liquidity > 0.45, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "B: Active-liquidity risk-adjusted momentum efficiency favors smooth persistent advances per unit of cross-sectional volatility.",
  "regime_prediction": "volatility:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    efficiency = rolling_mean(X["vol_scaled_return"], 20) / (0.35 + X["volatility_rank"])
    score = 0.60 * efficiency + 0.30 * X["return_60_rank"] + 0.15 * rolling_mean(X["cluster_rel_return_rank"], 10) - 0.10 * X["volatility_rank"]
    return fillna(where(liquidity > 0.45, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -1.75,
      -2.05,
      -1.48
    ],
    "breadth_low": [
      1.61,
      1.42,
      1.83
    ],
    "breadth_mid": [
      0.06,
      -0.04,
      0.16
    ],
    "cluster_hhi": [
      0.54,
      0.5,
      0.58
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      -0.02,
      -0.05,
      0.01
    ],
    "dispersion_high": [
      -0.13,
      -0.44,
      0.18
    ],
    "dispersion_low": [
      0.16,
      0.06,
      0.26
    ],
    "dispersion_mid": [
      0,
      -0.14,
      0.14
    ],
    "double_cost_delta": [
      -0.05,
      -0.05,
      -0.04
    ],
    "excess_cagr_band": [
      -0.05,
      0,
      -0.15,
      0.15
    ],
    "excess_dd_duration_frac": [
      0.5,
      0.2,
      0.9
    ],
    "excess_gross_sharpe": [
      0.4,
      -0.3,
      1.1
    ],
    "excess_max_dd": [
      0.25,
      0.16,
      0.63
    ],
    "excess_sharpe": [
      0,
      -0.7,
      0.7
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.29,
      0.27,
      0.3
    ],
    "holding_p25": [
      7,
      6,
      7
    ],
    "holding_p50": [
      13,
      12,
      14
    ],
    "holding_p75": [
      19,
      18,
      20
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.49,
      0.48,
      0.51
    ],
    "monotonicity": [
      -0.02,
      -0.05,
      0.01
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0,
      -0.01,
      0
    ],
    "rank_ic_10": [
      -0.01,
      -0.02,
      0.01
    ],
    "rank_ic_20": [
      -0.01,
      -0.02,
      0.02
    ],
    "rank_ic_5": [
      -0.01,
      -0.02,
      0
    ],
    "rank_ic_60": [
      0,
      -0.03,
      0.02
    ],
    "slippage": [
      0.0002,
      0.0002,
      0.0002
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.91,
      0.89,
      0.93
    ],
    "turnover": [
      18.46,
      16.99,
      19.62
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.85,
      0.9
    ],
    "underwater_6_20": [
      0,
      0,
      0.1
    ],
    "volatility_high": [
      -0.07,
      -0.28,
      0.19
    ],
    "volatility_low": [
      0,
      -0.16,
      0.11
    ],
    "volatility_mid": [
      0.09,
      -0.07,
      0.23
    ],
    "volatility_rank": [
      0.2,
      0.17,
      0.23
    ]
  },
  "prediction_hit": true
}
```

### C — V1 wave 1

Initial mechanism: drawdown-resilient trend blend.

V1 trial: `179a17b2ee224b1192b60bc2acb9e5db`.
V2: not submitted.

Drawdown-resilient blend retained negative net excess Sharpe despite a small improvement in longer-horizon IC. Positive drawdown orientation alone did not solve weak economics.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    score = 0.35 * X[\"return_60_rank\"] + 0.35 * X[\"drawdown_60_rank\"] + 0.15 * rolling_mean(X[\"return_20_rank\"], 10) + 0.15 * X[\"cluster_rel_return_rank\"] - 0.20 * X[\"volatility_rank\"]\n    return fillna(where(liquidity > 0.40, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 5,
    "volatility_target": 0.95,
    "weight_cap": 0.25
  },
  "hypothesis": "C: Active-liquidity drawdown-resilient trend selection rewards preservation of gains and penalizes volatile rebounds.",
  "regime_prediction": "volatility:high>low"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    score = 0.35 * X["return_60_rank"] + 0.35 * X["drawdown_60_rank"] + 0.15 * rolling_mean(X["return_20_rank"], 10) + 0.15 * X["cluster_rel_return_rank"] - 0.20 * X["volatility_rank"]
    return fillna(where(liquidity > 0.40, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -1.22,
      -1.52,
      -0.94
    ],
    "breadth_low": [
      1.03,
      0.71,
      1.33
    ],
    "breadth_mid": [
      0.05,
      -0.11,
      0.2
    ],
    "cluster_hhi": [
      0.48,
      0.43,
      0.51
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0.01,
      -0.01,
      0.03
    ],
    "dispersion_high": [
      -0.29,
      -0.61,
      -0.02
    ],
    "dispersion_low": [
      0.15,
      0.04,
      0.25
    ],
    "dispersion_mid": [
      0.06,
      -0.08,
      0.22
    ],
    "double_cost_delta": [
      -0.04,
      -0.04,
      -0.04
    ],
    "excess_cagr_band": [
      -0.05,
      0,
      -0.15,
      0.1
    ],
    "excess_dd_duration_frac": [
      0.45,
      0.3,
      0.9
    ],
    "excess_gross_sharpe": [
      0.1,
      -0.6,
      0.8
    ],
    "excess_max_dd": [
      0.36,
      0.2,
      0.69
    ],
    "excess_sharpe": [
      -0.2,
      -1,
      0.5
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.17,
      0.16,
      0.18
    ],
    "holding_p25": [
      7,
      7,
      7
    ],
    "holding_p50": [
      14,
      13,
      14
    ],
    "holding_p75": [
      20,
      19,
      23
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.47,
      0.45,
      0.48
    ],
    "monotonicity": [
      -0.01,
      -0.04,
      0.02
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0,
      0,
      0.01
    ],
    "rank_ic_10": [
      0,
      -0.02,
      0.02
    ],
    "rank_ic_20": [
      0.01,
      -0.02,
      0.03
    ],
    "rank_ic_5": [
      0,
      -0.01,
      0.01
    ],
    "rank_ic_60": [
      0.01,
      -0.02,
      0.05
    ],
    "slippage": [
      0.0002,
      0.0002,
      0.0002
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.89,
      0.86,
      0.93
    ],
    "turnover": [
      17.49,
      16.29,
      18.6
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.85,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.05
    ],
    "volatility_high": [
      -0.04,
      -0.29,
      0.15
    ],
    "volatility_low": [
      -0.01,
      -0.17,
      0.18
    ],
    "volatility_mid": [
      -0.03,
      -0.22,
      0.11
    ],
    "volatility_rank": [
      0.32,
      0.27,
      0.37
    ]
  },
  "prediction_hit": false
}
```

### D — V1 wave 1

Initial mechanism: PIT breadth/volatility switching.

V1 trial: `eb69b8809302423dac544687190cfebc`.
V2: not submitted.

Regime switching reached zero reported excess Sharpe but a negative CAGR lower bound, with high turnover. The breadth prediction failed; no confirmation selection.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    trend = 0.50 * X[\"return_60_rank\"] + 0.25 * rolling_mean(X[\"return_20_rank\"], 10) + 0.25 * rolling_mean(X[\"vol_scaled_return\"], 20) + 0.15 * X[\"cluster_rel_return_rank\"]\n    resilience = 0.40 * X[\"drawdown_60_rank\"] + 0.30 * X[\"return_60_rank\"] - 0.40 * X[\"volatility_rank\"]\n    score = where(X[\"breadth_percentile\"] > 0.55, where(X[\"volatility_percentile\"] < 0.65, trend, resilience), resilience)\n    return fillna(where(liquidity > 0.40, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "D: Active-liquidity PIT breadth and volatility gating rotates from smooth trend leadership to drawdown resilience when participation weakens or volatility rises.",
  "regime_prediction": "breadth:high>low"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    trend = 0.50 * X["return_60_rank"] + 0.25 * rolling_mean(X["return_20_rank"], 10) + 0.25 * rolling_mean(X["vol_scaled_return"], 20) + 0.15 * X["cluster_rel_return_rank"]
    resilience = 0.40 * X["drawdown_60_rank"] + 0.30 * X["return_60_rank"] - 0.40 * X["volatility_rank"]
    score = where(X["breadth_percentile"] > 0.55, where(X["volatility_percentile"] < 0.65, trend, resilience), resilience)
    return fillna(where(liquidity > 0.40, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -1.53,
      -1.87,
      -1.19
    ],
    "breadth_low": [
      1.44,
      1.14,
      1.78
    ],
    "breadth_mid": [
      0.02,
      -0.15,
      0.18
    ],
    "cluster_hhi": [
      0.56,
      0.52,
      0.59
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0.02,
      0,
      0.04
    ],
    "dispersion_high": [
      -0.11,
      -0.42,
      0.16
    ],
    "dispersion_low": [
      0.08,
      -0.02,
      0.22
    ],
    "dispersion_mid": [
      0.03,
      -0.1,
      0.19
    ],
    "double_cost_delta": [
      -0.05,
      -0.05,
      -0.04
    ],
    "excess_cagr_band": [
      -0.05,
      0,
      -0.15,
      0.15
    ],
    "excess_dd_duration_frac": [
      0.5,
      0.2,
      0.9
    ],
    "excess_gross_sharpe": [
      0.3,
      -0.3,
      1.2
    ],
    "excess_max_dd": [
      0.37,
      0.2,
      0.66
    ],
    "excess_sharpe": [
      0,
      -0.7,
      0.9
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.3,
      0.29,
      0.31
    ],
    "holding_p25": [
      6,
      6,
      7
    ],
    "holding_p50": [
      12,
      12,
      13
    ],
    "holding_p75": [
      18,
      17,
      19
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.49,
      0.48,
      0.51
    ],
    "monotonicity": [
      -0.02,
      -0.05,
      0.01
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0,
      0,
      0.01
    ],
    "rank_ic_10": [
      0,
      -0.02,
      0.02
    ],
    "rank_ic_20": [
      0.01,
      -0.01,
      0.03
    ],
    "rank_ic_5": [
      0,
      -0.01,
      0.02
    ],
    "rank_ic_60": [
      0.02,
      -0.01,
      0.06
    ],
    "slippage": [
      0.0002,
      0.0002,
      0.0002
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.94,
      0.92,
      0.96
    ],
    "turnover": [
      19.58,
      18.31,
      21.22
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.8,
      0.9
    ],
    "underwater_6_20": [
      0,
      0,
      0.1
    ],
    "volatility_high": [
      -0.04,
      -0.28,
      0.21
    ],
    "volatility_low": [
      0.03,
      -0.15,
      0.23
    ],
    "volatility_mid": [
      0.02,
      -0.12,
      0.18
    ],
    "volatility_rank": [
      0.25,
      0.2,
      0.31
    ]
  },
  "prediction_hit": false
}
```

### E — V1 wave 1

Initial mechanism: dispersion-conditioned cluster leadership.

V1 trial: `5da1a4c2958e4719b91c2dd59ebb1b45`.
V2: not submitted.

The eight-position, ten-step dispersion switch had the worst CAGR band, negative Sharpe and the highest turnover. Its top-five weight is not a total-investment measure because top_k is eight.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    leadership = 0.45 * rolling_mean(X[\"cluster_rel_return_rank\"], 10) + 0.30 * X[\"return_60_rank\"] + 0.20 * rolling_mean(X[\"vol_scaled_return\"], 20) - 0.15 * X[\"volatility_rank\"]\n    broad = 0.45 * X[\"return_60_rank\"] + 0.30 * X[\"drawdown_60_rank\"] - 0.20 * X[\"volatility_rank\"]\n    score = where(X[\"dispersion_percentile\"] > 0.55, leadership, broad)\n    return fillna(where(liquidity > 0.50, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 8,
    "volatility_target": 0.95,
    "weight_cap": 0.25
  },
  "hypothesis": "E: Active-liquidity dispersion gating emphasizes persistent cluster leadership when cross-sectional opportunity is broad and resilient trend otherwise.",
  "regime_prediction": "dispersion:high>low"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    leadership = 0.45 * rolling_mean(X["cluster_rel_return_rank"], 10) + 0.30 * X["return_60_rank"] + 0.20 * rolling_mean(X["vol_scaled_return"], 20) - 0.15 * X["volatility_rank"]
    broad = 0.45 * X["return_60_rank"] + 0.30 * X["drawdown_60_rank"] - 0.20 * X["volatility_rank"]
    score = where(X["dispersion_percentile"] > 0.55, leadership, broad)
    return fillna(where(liquidity > 0.50, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -1.11,
      -1.51,
      -0.84
    ],
    "breadth_low": [
      0.85,
      0.56,
      1.14
    ],
    "breadth_mid": [
      -0.13,
      -0.22,
      -0.01
    ],
    "cluster_hhi": [
      0.37,
      0.33,
      0.41
    ],
    "commission_tax": [
      0.0001,
      0.0001,
      0.0001
    ],
    "delay_delta": [
      0.02,
      0,
      0.04
    ],
    "dispersion_high": [
      -0.41,
      -0.68,
      -0.16
    ],
    "dispersion_low": [
      0.1,
      -0.01,
      0.17
    ],
    "dispersion_mid": [
      -0.02,
      -0.17,
      0.12
    ],
    "double_cost_delta": [
      -0.06,
      -0.07,
      -0.05
    ],
    "excess_cagr_band": [
      -0.15,
      -0.1,
      -0.2,
      0
    ],
    "excess_dd_duration_frac": [
      0.85,
      0.65,
      0.9
    ],
    "excess_gross_sharpe": [
      -0.3,
      -0.9,
      0.5
    ],
    "excess_max_dd": [
      0.62,
      0.39,
      0.78
    ],
    "excess_sharpe": [
      -0.8,
      -1.5,
      -0.1
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.1,
      0.09,
      0.1
    ],
    "holding_p25": [
      4,
      4,
      5
    ],
    "holding_p50": [
      8,
      8,
      9
    ],
    "holding_p75": [
      17,
      15,
      19
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.4,
      0.37,
      0.43
    ],
    "monotonicity": [
      0,
      -0.04,
      0.03
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0,
      -0.01,
      0.01
    ],
    "rank_ic_10": [
      -0.01,
      -0.02,
      0.01
    ],
    "rank_ic_20": [
      -0.01,
      -0.03,
      0.02
    ],
    "rank_ic_5": [
      0,
      -0.02,
      0.01
    ],
    "rank_ic_60": [
      -0.01,
      -0.04,
      0.02
    ],
    "slippage": [
      0.0003,
      0.0002,
      0.0003
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.54,
      0.52,
      0.57
    ],
    "turnover": [
      25.2,
      22.48,
      27.69
    ],
    "underwater_1_5": [
      0,
      0,
      0
    ],
    "underwater_21_plus": [
      0.9,
      0.9,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.05
    ],
    "volatility_high": [
      -0.2,
      -0.41,
      -0.01
    ],
    "volatility_low": [
      -0.04,
      -0.21,
      0.11
    ],
    "volatility_mid": [
      -0.08,
      -0.21,
      0.05
    ],
    "volatility_rank": [
      0.32,
      0.27,
      0.36
    ]
  },
  "prediction_hit": false
}
```

### F — V1 wave 2

Variant of A: all trend components smoothed and slower concentrated construction.

V1 trial: `db36f75b7a4f4259a47b6efd6ccc94de`.
V2: not submitted.

Smoothing every trend component improved the top-five-weight diagnostic but still left a negative CAGR band and negative Sharpe. Smoothing raw trend ranks alone was insufficient.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    score = 0.65 * rolling_mean(X[\"return_60_rank\"], 20) + 0.15 * rolling_mean(X[\"return_20_rank\"], 20) + 0.20 * rolling_mean(X[\"cluster_rel_return_rank\"], 20) - 0.10 * rolling_mean(X[\"volatility_rank\"], 20)\n    return fillna(where(liquidity > 0.25, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "F: Slow persistent leadership averages all trend components across twenty observations to reduce rank churn while excluding the inactive tail.",
  "regime_prediction": "breadth:high>low"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    score = 0.65 * rolling_mean(X["return_60_rank"], 20) + 0.15 * rolling_mean(X["return_20_rank"], 20) + 0.20 * rolling_mean(X["cluster_rel_return_rank"], 20) - 0.10 * rolling_mean(X["volatility_rank"], 20)
    return fillna(where(liquidity > 0.25, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -0.5,
      -0.88,
      -0.11
    ],
    "breadth_low": [
      0.25,
      -0.15,
      0.6
    ],
    "breadth_mid": [
      0.08,
      -0.17,
      0.3
    ],
    "cluster_hhi": [
      0.63,
      0.6,
      0.67
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0,
      -0.04,
      0.04
    ],
    "dispersion_high": [
      -0.39,
      -0.79,
      -0.05
    ],
    "dispersion_low": [
      0.18,
      0.03,
      0.29
    ],
    "dispersion_mid": [
      0.06,
      -0.1,
      0.24
    ],
    "double_cost_delta": [
      -0.05,
      -0.05,
      -0.04
    ],
    "excess_cagr_band": [
      -0.1,
      -0.05,
      -0.25,
      0.1
    ],
    "excess_dd_duration_frac": [
      0.7,
      0.25,
      0.9
    ],
    "excess_gross_sharpe": [
      0,
      -0.8,
      0.6
    ],
    "excess_max_dd": [
      0.54,
      0.33,
      0.82
    ],
    "excess_sharpe": [
      -0.3,
      -1,
      0.4
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.32,
      0.31,
      0.32
    ],
    "holding_p25": [
      7,
      6,
      7
    ],
    "holding_p50": [
      13,
      13,
      14
    ],
    "holding_p75": [
      20,
      19,
      23
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.5,
      0.48,
      0.51
    ],
    "monotonicity": [
      0.01,
      -0.02,
      0.04
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0.01,
      0,
      0.01
    ],
    "rank_ic_10": [
      -0.01,
      -0.03,
      0.02
    ],
    "rank_ic_20": [
      0,
      -0.04,
      0.02
    ],
    "rank_ic_5": [
      0,
      -0.02,
      0.01
    ],
    "rank_ic_60": [
      0.01,
      -0.04,
      0.05
    ],
    "slippage": [
      0.0002,
      0.0002,
      0.0002
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.96,
      0.94,
      0.98
    ],
    "turnover": [
      18.64,
      17.15,
      20.08
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.9,
      0.9
    ],
    "underwater_6_20": [
      0,
      0,
      0.05
    ],
    "volatility_high": [
      -0.22,
      -0.54,
      0.02
    ],
    "volatility_low": [
      0.28,
      0.03,
      0.52
    ],
    "volatility_mid": [
      -0.1,
      -0.29,
      0.11
    ],
    "volatility_rank": [
      0.56,
      0.51,
      0.61
    ]
  },
  "prediction_hit": false
}
```

### G — V1 wave 2

Distinct composition: bottleneck agreement between trend horizons.

V1 trial: `41377563a94b4db49066028e6db26478`.
V2: not submitted.

Worst-horizon trend agreement yielded zero reported Sharpe and a negative CAGR lower bound. Low-dispersion prediction hit, but net economics remained inadequate for the final verification set.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    agreement = minimum(rolling_mean(X[\"return_60_rank\"], 20), rolling_mean(X[\"return_20_rank\"], 20))\n    score = 0.65 * agreement + 0.30 * rolling_mean(X[\"vol_scaled_return\"], 60) + 0.10 * X[\"drawdown_60_rank\"] - 0.15 * rolling_mean(X[\"volatility_rank\"], 20)\n    return fillna(where(liquidity > 0.35, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "G: Liquidity-filtered horizon agreement uses the weaker of smoothed medium and long trends to avoid one-horizon rebounds, reinforced by long-window risk-adjusted persistence.",
  "regime_prediction": "dispersion:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    agreement = minimum(rolling_mean(X["return_60_rank"], 20), rolling_mean(X["return_20_rank"], 20))
    score = 0.65 * agreement + 0.30 * rolling_mean(X["vol_scaled_return"], 60) + 0.10 * X["drawdown_60_rank"] - 0.15 * rolling_mean(X["volatility_rank"], 20)
    return fillna(where(liquidity > 0.35, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -0.81,
      -1.29,
      -0.38
    ],
    "breadth_low": [
      0.66,
      0.35,
      1.1
    ],
    "breadth_mid": [
      0.09,
      -0.06,
      0.34
    ],
    "cluster_hhi": [
      0.62,
      0.57,
      0.65
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0.01,
      -0.03,
      0.05
    ],
    "dispersion_high": [
      -0.22,
      -0.64,
      0.09
    ],
    "dispersion_low": [
      0.18,
      0.03,
      0.32
    ],
    "dispersion_mid": [
      0.04,
      -0.13,
      0.2
    ],
    "double_cost_delta": [
      -0.05,
      -0.05,
      -0.04
    ],
    "excess_cagr_band": [
      -0.05,
      0,
      -0.15,
      0.15
    ],
    "excess_dd_duration_frac": [
      0.5,
      0.25,
      0.9
    ],
    "excess_gross_sharpe": [
      0.3,
      -0.5,
      0.9
    ],
    "excess_max_dd": [
      0.4,
      0.24,
      0.75
    ],
    "excess_sharpe": [
      0,
      -0.8,
      0.6
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.3,
      0.29,
      0.31
    ],
    "holding_p25": [
      7,
      6,
      7
    ],
    "holding_p50": [
      13,
      12,
      14
    ],
    "holding_p75": [
      19,
      18,
      20
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.48,
      0.46,
      0.5
    ],
    "monotonicity": [
      -0.01,
      -0.05,
      0.03
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0.01,
      0,
      0.01
    ],
    "rank_ic_10": [
      0,
      -0.02,
      0.02
    ],
    "rank_ic_20": [
      0,
      -0.03,
      0.03
    ],
    "rank_ic_5": [
      0,
      -0.01,
      0.01
    ],
    "rank_ic_60": [
      0.02,
      -0.02,
      0.05
    ],
    "slippage": [
      0.0002,
      0.0002,
      0.0002
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.93,
      0.89,
      0.96
    ],
    "turnover": [
      18.91,
      17.5,
      20.06
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.85,
      0.9
    ],
    "underwater_6_20": [
      0,
      0,
      0.05
    ],
    "volatility_high": [
      -0.1,
      -0.41,
      0.11
    ],
    "volatility_low": [
      0.24,
      0.03,
      0.58
    ],
    "volatility_mid": [
      -0.08,
      -0.23,
      0.12
    ],
    "volatility_rank": [
      0.44,
      0.38,
      0.49
    ]
  },
  "prediction_hit": true
}
```

### H — V1 wave 2

Variant of B: longer and smoother efficiency/resilience horizons.

V1 trial: `7a81cd4c22ee462fb5a678c395260c0b`.
V2 trial: `4c55cf75e98a40e8a48c6a1128cb63b2`; threshold: **pass**; exact original fields: **true**.

Long-window risk-adjusted leadership reached a nonnegative CAGR band lower edge, positive Sharpe, lower turnover and milder double-cost decay. Exact-match V2 passed; ranked below R/O/P on reported Sharpe.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    efficiency = rolling_mean(X[\"vol_scaled_return\"], 60) / (0.50 + rolling_mean(X[\"volatility_rank\"], 20))\n    score = 0.70 * efficiency + 0.15 * rolling_mean(X[\"return_60_rank\"], 20) + 0.15 * rolling_mean(X[\"drawdown_60_rank\"], 20)\n    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "H: Long-window risk-adjusted leadership extends the efficiency horizon and smooths both risk and resilience to favor persistent low-churn advances among liquid funds.",
  "regime_prediction": "volatility:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    efficiency = rolling_mean(X["vol_scaled_return"], 60) / (0.50 + rolling_mean(X["volatility_rank"], 20))
    score = 0.70 * efficiency + 0.15 * rolling_mean(X["return_60_rank"], 20) + 0.15 * rolling_mean(X["drawdown_60_rank"], 20)
    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -1.85,
      -2.18,
      -1.53
    ],
    "breadth_low": [
      1.73,
      1.5,
      1.96
    ],
    "breadth_mid": [
      0.09,
      -0.01,
      0.21
    ],
    "cluster_hhi": [
      0.55,
      0.51,
      0.59
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0.01,
      -0.02,
      0.04
    ],
    "dispersion_high": [
      -0.19,
      -0.46,
      0.11
    ],
    "dispersion_low": [
      0.22,
      0.13,
      0.3
    ],
    "dispersion_mid": [
      0.05,
      -0.09,
      0.17
    ],
    "double_cost_delta": [
      -0.03,
      -0.03,
      -0.02
    ],
    "excess_cagr_band": [
      0,
      0.05,
      -0.15,
      0.15
    ],
    "excess_dd_duration_frac": [
      0.65,
      0.15,
      0.9
    ],
    "excess_gross_sharpe": [
      0.3,
      -0.5,
      1.1
    ],
    "excess_max_dd": [
      0.28,
      0.19,
      0.62
    ],
    "excess_sharpe": [
      0.1,
      -0.7,
      0.9
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.28,
      0.27,
      0.29
    ],
    "holding_p25": [
      11,
      9,
      13
    ],
    "holding_p50": [
      22,
      19,
      28
    ],
    "holding_p75": [
      49,
      41,
      56
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.49,
      0.47,
      0.51
    ],
    "monotonicity": [
      -0.02,
      -0.06,
      0.03
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0.01,
      0,
      0.01
    ],
    "rank_ic_10": [
      0,
      -0.02,
      0.02
    ],
    "rank_ic_20": [
      0.01,
      -0.02,
      0.03
    ],
    "rank_ic_5": [
      0,
      -0.01,
      0.01
    ],
    "rank_ic_60": [
      0.02,
      -0.01,
      0.05
    ],
    "slippage": [
      0.0001,
      0.0001,
      0.0001
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.9,
      0.86,
      0.93
    ],
    "turnover": [
      10.92,
      9.23,
      12.5
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.8,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.1
    ],
    "volatility_high": [
      -0.07,
      -0.33,
      0.16
    ],
    "volatility_low": [
      0.04,
      -0.13,
      0.22
    ],
    "volatility_mid": [
      0.09,
      -0.05,
      0.23
    ],
    "volatility_rank": [
      0.18,
      0.15,
      0.21
    ]
  },
  "prediction_hit": true
}
```

Complete V2 public feedback:

```json
{
  "threshold": "pass"
}
```

### I — V1 wave 2

Direction experiment related to C: opposite numerical drawdown-rank sign.

V1 trial: `df6d9084e05a4c45b5df53d01d5041ef`.
V2: not submitted.

Reversing the numerical drawdown-rank sign produced negative CAGR and negative Sharpe. The direction experiment was not evidence that the alternate sign improved resilience.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    score = 0.45 * rolling_mean(X[\"return_60_rank\"], 20) - 0.35 * rolling_mean(X[\"drawdown_60_rank\"], 20) - 0.20 * rolling_mean(X[\"volatility_rank\"], 20) + 0.15 * rolling_mean(X[\"cluster_rel_return_rank\"], 20)\n    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "I: Liquidity-filtered smooth trend with an explicit numerical drawdown-rank penalty tests the opposite drawdown orientation as a downside-risk correction.",
  "regime_prediction": "breadth:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    score = 0.45 * rolling_mean(X["return_60_rank"], 20) - 0.35 * rolling_mean(X["drawdown_60_rank"], 20) - 0.20 * rolling_mean(X["volatility_rank"], 20) + 0.15 * rolling_mean(X["cluster_rel_return_rank"], 20)
    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -0.22,
      -0.51,
      0.08
    ],
    "breadth_low": [
      0.04,
      -0.25,
      0.28
    ],
    "breadth_mid": [
      -0.05,
      -0.24,
      0.08
    ],
    "cluster_hhi": [
      0.59,
      0.55,
      0.63
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0.02,
      -0.01,
      0.05
    ],
    "dispersion_high": [
      -0.16,
      -0.41,
      0.07
    ],
    "dispersion_low": [
      0.01,
      -0.1,
      0.11
    ],
    "dispersion_mid": [
      -0.06,
      -0.23,
      0.06
    ],
    "double_cost_delta": [
      -0.05,
      -0.05,
      -0.04
    ],
    "excess_cagr_band": [
      -0.1,
      -0.05,
      -0.2,
      0
    ],
    "excess_dd_duration_frac": [
      0.8,
      0.5,
      0.9
    ],
    "excess_gross_sharpe": [
      -0.2,
      -1,
      0.4
    ],
    "excess_max_dd": [
      0.45,
      0.31,
      0.76
    ],
    "excess_sharpe": [
      -0.5,
      -1.3,
      0
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.31,
      0.3,
      0.32
    ],
    "holding_p25": [
      7,
      7,
      8
    ],
    "holding_p50": [
      14,
      13,
      15
    ],
    "holding_p75": [
      20,
      19,
      24
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.48,
      0.47,
      0.49
    ],
    "monotonicity": [
      -0.01,
      -0.05,
      0.01
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0,
      -0.01,
      0.01
    ],
    "rank_ic_10": [
      -0.01,
      -0.03,
      0.01
    ],
    "rank_ic_20": [
      -0.01,
      -0.04,
      0.01
    ],
    "rank_ic_5": [
      -0.01,
      -0.02,
      0.01
    ],
    "rank_ic_60": [
      0.01,
      -0.02,
      0.04
    ],
    "slippage": [
      0.0002,
      0.0002,
      0.0002
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.95,
      0.93,
      0.97
    ],
    "turnover": [
      18.18,
      16.74,
      19.51
    ],
    "underwater_1_5": [
      0,
      0,
      0
    ],
    "underwater_21_plus": [
      0.9,
      0.9,
      0.9
    ],
    "underwater_6_20": [
      0,
      0,
      0.05
    ],
    "volatility_high": [
      -0.12,
      -0.3,
      0.06
    ],
    "volatility_low": [
      0.06,
      -0.16,
      0.2
    ],
    "volatility_mid": [
      -0.12,
      -0.25,
      -0.03
    ],
    "volatility_rank": [
      0.53,
      0.5,
      0.58
    ]
  },
  "prediction_hit": true
}
```

### J — V1 wave 2

Variant of D: less restrictive trend regime and long efficiency defense.

V1 trial: `85a412e255504ef3857d4040fee8b4f3`.
V2: not submitted.

Retaining more trend exposure outside weak breadth/extreme volatility did not improve CAGR or net Sharpe. Prediction missed and turnover remained high.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    leadership = 0.60 * rolling_mean(X[\"return_60_rank\"], 10) + 0.25 * rolling_mean(X[\"return_20_rank\"], 10) + 0.15 * rolling_mean(X[\"cluster_rel_return_rank\"], 10) - 0.05 * X[\"volatility_rank\"]\n    defense = 0.50 * rolling_mean(X[\"vol_scaled_return\"], 60) + 0.30 * X[\"drawdown_60_rank\"] - 0.30 * X[\"volatility_rank\"]\n    score = where(X[\"breadth_percentile\"] < 0.35, defense, where(X[\"volatility_percentile\"] > 0.80, defense, leadership))\n    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "J: Liquidity-filtered participation gating retains stronger smooth trend exposure outside weak-breadth or extreme-volatility regimes and uses persistent risk-adjusted resilience inside them.",
  "regime_prediction": "breadth:high>low"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    leadership = 0.60 * rolling_mean(X["return_60_rank"], 10) + 0.25 * rolling_mean(X["return_20_rank"], 10) + 0.15 * rolling_mean(X["cluster_rel_return_rank"], 10) - 0.05 * X["volatility_rank"]
    defense = 0.50 * rolling_mean(X["vol_scaled_return"], 60) + 0.30 * X["drawdown_60_rank"] - 0.30 * X["volatility_rank"]
    score = where(X["breadth_percentile"] < 0.35, defense, where(X["volatility_percentile"] > 0.80, defense, leadership))
    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -1.4,
      -1.76,
      -0.97
    ],
    "breadth_low": [
      1.08,
      0.68,
      1.49
    ],
    "breadth_mid": [
      0.02,
      -0.16,
      0.16
    ],
    "cluster_hhi": [
      0.55,
      0.51,
      0.59
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      -0.01,
      -0.04,
      0.03
    ],
    "dispersion_high": [
      -0.33,
      -0.69,
      -0.01
    ],
    "dispersion_low": [
      0.14,
      0,
      0.26
    ],
    "dispersion_mid": [
      -0.04,
      -0.23,
      0.13
    ],
    "double_cost_delta": [
      -0.05,
      -0.05,
      -0.04
    ],
    "excess_cagr_band": [
      -0.1,
      -0.05,
      -0.2,
      0.05
    ],
    "excess_dd_duration_frac": [
      0.4,
      0.4,
      0.9
    ],
    "excess_gross_sharpe": [
      -0.2,
      -0.8,
      0.5
    ],
    "excess_max_dd": [
      0.57,
      0.34,
      0.8
    ],
    "excess_sharpe": [
      -0.4,
      -1.1,
      0.2
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.28,
      0.26,
      0.29
    ],
    "holding_p25": [
      7,
      6,
      7
    ],
    "holding_p50": [
      13,
      12,
      14
    ],
    "holding_p75": [
      19,
      18,
      20
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.47,
      0.44,
      0.49
    ],
    "monotonicity": [
      -0.01,
      -0.04,
      0.02
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0,
      0,
      0.01
    ],
    "rank_ic_10": [
      0,
      -0.02,
      0.03
    ],
    "rank_ic_20": [
      0.01,
      -0.02,
      0.04
    ],
    "rank_ic_5": [
      0,
      -0.01,
      0.01
    ],
    "rank_ic_60": [
      0.03,
      -0.01,
      0.06
    ],
    "slippage": [
      0.0002,
      0.0002,
      0.0002
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.89,
      0.85,
      0.92
    ],
    "turnover": [
      18.28,
      16.65,
      19.78
    ],
    "underwater_1_5": [
      0,
      0,
      0
    ],
    "underwater_21_plus": [
      0.9,
      0.9,
      0.9
    ],
    "underwater_6_20": [
      0,
      0,
      0.05
    ],
    "volatility_high": [
      -0.14,
      -0.41,
      0.08
    ],
    "volatility_low": [
      0.06,
      -0.21,
      0.27
    ],
    "volatility_mid": [
      -0.11,
      -0.31,
      0.06
    ],
    "volatility_rank": [
      0.35,
      0.29,
      0.41
    ]
  },
  "prediction_hit": false
}
```

### K — V1 wave 3

Variant of H: dominant slowly varying volatility penalty.

V1 trial: `9f216658b2aa4d658bfad13c17c8177a`.
V2: not submitted.

Dominant slowly smoothed low-volatility preference lowered turnover and cost decay, but net Sharpe and CAGR lower edge were negative. The better longer-horizon IC did not establish better net returns.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    efficiency = rolling_mean(X[\"vol_scaled_return\"], 60) / (0.50 + rolling_mean(X[\"volatility_rank\"], 60))\n    score = 0.20 * efficiency + 0.15 * rolling_mean(X[\"return_60_rank\"], 20) + 0.15 * rolling_mean(X[\"drawdown_60_rank\"], 20) - 0.70 * rolling_mean(X[\"volatility_rank\"], 60)\n    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "K: Stable low-risk leadership combines long-window efficiency and resilient trend with a dominant slowly moving volatility penalty to lower turnover and friction.",
  "regime_prediction": "breadth:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    efficiency = rolling_mean(X["vol_scaled_return"], 60) / (0.50 + rolling_mean(X["volatility_rank"], 60))
    score = 0.20 * efficiency + 0.15 * rolling_mean(X["return_60_rank"], 20) + 0.15 * rolling_mean(X["drawdown_60_rank"], 20) - 0.70 * rolling_mean(X["volatility_rank"], 60)
    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -2.56,
      -2.8,
      -2.33
    ],
    "breadth_low": [
      2.36,
      2.11,
      2.57
    ],
    "breadth_mid": [
      0.03,
      -0.04,
      0.1
    ],
    "cluster_hhi": [
      0.49,
      0.45,
      0.53
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0,
      0,
      0.01
    ],
    "dispersion_high": [
      -0.26,
      -0.57,
      0.12
    ],
    "dispersion_low": [
      0.17,
      0.08,
      0.27
    ],
    "dispersion_mid": [
      0.06,
      -0.1,
      0.2
    ],
    "double_cost_delta": [
      -0.02,
      -0.03,
      -0.02
    ],
    "excess_cagr_band": [
      -0.05,
      0,
      -0.2,
      0.1
    ],
    "excess_dd_duration_frac": [
      0.85,
      0.2,
      0.9
    ],
    "excess_gross_sharpe": [
      0.1,
      -0.8,
      0.8
    ],
    "excess_max_dd": [
      0.45,
      0.22,
      0.73
    ],
    "excess_sharpe": [
      -0.1,
      -1,
      0.6
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.25,
      0.24,
      0.27
    ],
    "holding_p25": [
      12,
      10,
      14
    ],
    "holding_p50": [
      26,
      20,
      32
    ],
    "holding_p75": [
      54,
      44,
      62
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.46,
      0.44,
      0.48
    ],
    "monotonicity": [
      -0.01,
      -0.05,
      0.03
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0.01,
      0,
      0.02
    ],
    "rank_ic_10": [
      0.01,
      -0.02,
      0.04
    ],
    "rank_ic_20": [
      0.02,
      -0.01,
      0.05
    ],
    "rank_ic_5": [
      0.01,
      -0.01,
      0.02
    ],
    "rank_ic_60": [
      0.05,
      0,
      0.09
    ],
    "slippage": [
      0.0001,
      0.0001,
      0.0001
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.85,
      0.82,
      0.88
    ],
    "turnover": [
      9.41,
      7.75,
      11.01
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.85,
      0.9
    ],
    "underwater_6_20": [
      0,
      0,
      0.1
    ],
    "volatility_high": [
      -0.05,
      -0.32,
      0.18
    ],
    "volatility_low": [
      -0.07,
      -0.26,
      0.06
    ],
    "volatility_mid": [
      0.05,
      -0.11,
      0.21
    ],
    "volatility_rank": [
      0.05,
      0.04,
      0.06
    ]
  },
  "prediction_hit": true
}
```

### L — V1 wave 3

Variant of C/E: slowly varying resilience core with cluster overlay.

V1 trial: `706b3d5e148f4b36aa9bc1929adc06fe`.
V2: not submitted.

Slow resilience with cluster leadership further reduced turnover but still had negative CAGR lower edge and Sharpe. Low-breadth prediction hit without sufficient economic performance.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    resilience = 0.35 * rolling_mean(X[\"drawdown_60_rank\"], 60) - 0.50 * rolling_mean(X[\"volatility_rank\"], 60)\n    score = resilience + 0.20 * rolling_mean(X[\"cluster_rel_return_rank\"], 20) + 0.10 * rolling_mean(X[\"return_60_rank\"], 20) + 0.10 * rolling_mean(X[\"vol_scaled_return\"], 60)\n    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "L: Slow drawdown resilience anchors liquid-fund rotation, with modest persistent cluster leadership and trend overlays rather than frequent full momentum reranking.",
  "regime_prediction": "breadth:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    resilience = 0.35 * rolling_mean(X["drawdown_60_rank"], 60) - 0.50 * rolling_mean(X["volatility_rank"], 60)
    score = resilience + 0.20 * rolling_mean(X["cluster_rel_return_rank"], 20) + 0.10 * rolling_mean(X["return_60_rank"], 20) + 0.10 * rolling_mean(X["vol_scaled_return"], 60)
    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -2.59,
      -2.81,
      -2.33
    ],
    "breadth_low": [
      2.38,
      2.15,
      2.59
    ],
    "breadth_mid": [
      0,
      -0.06,
      0.08
    ],
    "cluster_hhi": [
      0.46,
      0.43,
      0.49
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0,
      0,
      0
    ],
    "dispersion_high": [
      -0.26,
      -0.58,
      0.03
    ],
    "dispersion_low": [
      0.13,
      0.05,
      0.22
    ],
    "dispersion_mid": [
      0.05,
      -0.07,
      0.2
    ],
    "double_cost_delta": [
      -0.02,
      -0.03,
      -0.02
    ],
    "excess_cagr_band": [
      -0.05,
      0,
      -0.15,
      0.1
    ],
    "excess_dd_duration_frac": [
      0.85,
      0.25,
      0.9
    ],
    "excess_gross_sharpe": [
      0,
      -0.7,
      0.6
    ],
    "excess_max_dd": [
      0.46,
      0.23,
      0.72
    ],
    "excess_sharpe": [
      -0.2,
      -0.9,
      0.4
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.25,
      0.24,
      0.26
    ],
    "holding_p25": [
      12,
      11,
      14
    ],
    "holding_p50": [
      29,
      23,
      34
    ],
    "holding_p75": [
      63,
      53,
      74
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.45,
      0.43,
      0.47
    ],
    "monotonicity": [
      -0.02,
      -0.05,
      0.01
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0.01,
      0,
      0.02
    ],
    "rank_ic_10": [
      0.02,
      -0.01,
      0.04
    ],
    "rank_ic_20": [
      0.03,
      0,
      0.05
    ],
    "rank_ic_5": [
      0.01,
      0,
      0.03
    ],
    "rank_ic_60": [
      0.05,
      0.01,
      0.09
    ],
    "slippage": [
      0.0001,
      0.0001,
      0.0001
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.84,
      0.8,
      0.88
    ],
    "turnover": [
      8.69,
      7.56,
      10.34
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.85,
      0.9
    ],
    "underwater_6_20": [
      0,
      0,
      0.1
    ],
    "volatility_high": [
      -0.05,
      -0.29,
      0.22
    ],
    "volatility_low": [
      -0.07,
      -0.25,
      0.11
    ],
    "volatility_mid": [
      0.02,
      -0.13,
      0.13
    ],
    "volatility_rank": [
      0.03,
      0.03,
      0.04
    ]
  },
  "prediction_hit": true
}
```

### M — V1 wave 3

Variant of H: very long efficiency persistence horizon.

V1 trial: `908815f709694b0880a9c79aefacd768`.
V2: not submitted.

The very long efficiency window reduced turnover most, with positive reported Sharpe, but the CAGR lower edge remained negative. Not selected because CAGR-first ranking takes precedence over friction alone.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    efficiency = rolling_mean(X[\"vol_scaled_return\"], 120) / (0.50 + rolling_mean(X[\"volatility_rank\"], 60))\n    score = 0.85 * efficiency + 0.10 * rolling_mean(X[\"return_60_rank\"], 60) + 0.15 * rolling_mean(X[\"drawdown_60_rank\"], 60)\n    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "M: Very slow liquidity-filtered risk-adjusted leadership uses a longer persistence horizon to retain efficient trends across short-lived ranking reversals.",
  "regime_prediction": "volatility:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    efficiency = rolling_mean(X["vol_scaled_return"], 120) / (0.50 + rolling_mean(X["volatility_rank"], 60))
    score = 0.85 * efficiency + 0.10 * rolling_mean(X["return_60_rank"], 60) + 0.15 * rolling_mean(X["drawdown_60_rank"], 60)
    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -2.06,
      -2.32,
      -1.76
    ],
    "breadth_low": [
      1.89,
      1.64,
      2.14
    ],
    "breadth_mid": [
      0.11,
      0.01,
      0.19
    ],
    "cluster_hhi": [
      0.53,
      0.49,
      0.59
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0,
      -0.04,
      0.02
    ],
    "dispersion_high": [
      -0.25,
      -0.54,
      -0.01
    ],
    "dispersion_low": [
      0.21,
      0.12,
      0.31
    ],
    "dispersion_mid": [
      0.08,
      -0.06,
      0.22
    ],
    "double_cost_delta": [
      -0.02,
      -0.02,
      -0.02
    ],
    "excess_cagr_band": [
      -0.05,
      0,
      -0.15,
      0.1
    ],
    "excess_dd_duration_frac": [
      0.75,
      0.2,
      0.9
    ],
    "excess_gross_sharpe": [
      0.2,
      -0.5,
      0.8
    ],
    "excess_max_dd": [
      0.42,
      0.18,
      0.62
    ],
    "excess_sharpe": [
      0.1,
      -0.6,
      0.7
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.26,
      0.25,
      0.28
    ],
    "holding_p25": [
      15,
      13,
      18
    ],
    "holding_p50": [
      37,
      32,
      41
    ],
    "holding_p75": [
      74,
      65,
      91
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.47,
      0.44,
      0.5
    ],
    "monotonicity": [
      -0.02,
      -0.05,
      0.01
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0,
      0,
      0.01
    ],
    "rank_ic_10": [
      0,
      -0.02,
      0.02
    ],
    "rank_ic_20": [
      0.01,
      -0.02,
      0.04
    ],
    "rank_ic_5": [
      0,
      -0.01,
      0.02
    ],
    "rank_ic_60": [
      0.02,
      -0.01,
      0.06
    ],
    "slippage": [
      0.0001,
      0.0001,
      0.0001
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.85,
      0.81,
      0.9
    ],
    "turnover": [
      7.3,
      6.17,
      8.51
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.8,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.1
    ],
    "volatility_high": [
      -0.09,
      -0.34,
      0.07
    ],
    "volatility_low": [
      0.06,
      -0.12,
      0.23
    ],
    "volatility_mid": [
      0.08,
      -0.05,
      0.23
    ],
    "volatility_rank": [
      0.16,
      0.12,
      0.2
    ]
  },
  "prediction_hit": true
}
```

### N — V1 wave 3

Variant of H: stricter active-liquidity admission plus risk penalty.

V1 trial: `2a49c487836844b09fef425169038624`.
V2 trial: `93d246e0b9d54a52a15362fb83df5127`; threshold: **pass**; exact original fields: **true**.

Strict active-liquidity admission with persistent efficiency retained a nonnegative CAGR band edge and positive Sharpe with modest friction. Exact-match V2 passed; not in top three after Sharpe tie-breaking.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    efficiency = rolling_mean(X[\"vol_scaled_return\"], 60) / (0.50 + rolling_mean(X[\"volatility_rank\"], 20))\n    score = 0.70 * efficiency + 0.15 * rolling_mean(X[\"drawdown_60_rank\"], 20) + 0.15 * rolling_mean(X[\"return_60_rank\"], 20) - 0.20 * rolling_mean(X[\"volatility_rank\"], 20)\n    return fillna(where(liquidity > 0.65, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "N: Strict active-liquidity admission restricts persistent risk-adjusted trend to the most actively traded funds, testing whether noisy tail exposure explains friction and weak excess growth.",
  "regime_prediction": "volatility:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    efficiency = rolling_mean(X["vol_scaled_return"], 60) / (0.50 + rolling_mean(X["volatility_rank"], 20))
    score = 0.70 * efficiency + 0.15 * rolling_mean(X["drawdown_60_rank"], 20) + 0.15 * rolling_mean(X["return_60_rank"], 20) - 0.20 * rolling_mean(X["volatility_rank"], 20)
    return fillna(where(liquidity > 0.65, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -1.93,
      -2.15,
      -1.63
    ],
    "breadth_low": [
      1.78,
      1.57,
      1.95
    ],
    "breadth_mid": [
      0.09,
      0.02,
      0.18
    ],
    "cluster_hhi": [
      0.5,
      0.46,
      0.55
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0,
      -0.01,
      0.02
    ],
    "dispersion_high": [
      -0.27,
      -0.51,
      0.04
    ],
    "dispersion_low": [
      0.2,
      0.11,
      0.29
    ],
    "dispersion_mid": [
      0.11,
      -0.01,
      0.25
    ],
    "double_cost_delta": [
      -0.02,
      -0.03,
      -0.02
    ],
    "excess_cagr_band": [
      0,
      0.05,
      -0.15,
      0.15
    ],
    "excess_dd_duration_frac": [
      0.75,
      0.15,
      0.9
    ],
    "excess_gross_sharpe": [
      0.3,
      -0.5,
      1.1
    ],
    "excess_max_dd": [
      0.29,
      0.18,
      0.58
    ],
    "excess_sharpe": [
      0.1,
      -0.7,
      0.9
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.27,
      0.25,
      0.28
    ],
    "holding_p25": [
      12,
      10,
      13
    ],
    "holding_p50": [
      26,
      20,
      32
    ],
    "holding_p75": [
      58,
      47,
      71
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.48,
      0.46,
      0.5
    ],
    "monotonicity": [
      0.04,
      0,
      0.08
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0,
      0,
      0.01
    ],
    "rank_ic_10": [
      0,
      -0.02,
      0.02
    ],
    "rank_ic_20": [
      0,
      -0.02,
      0.02
    ],
    "rank_ic_5": [
      0,
      -0.01,
      0.01
    ],
    "rank_ic_60": [
      -0.01,
      -0.04,
      0.02
    ],
    "slippage": [
      0.0001,
      0.0001,
      0.0001
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.88,
      0.83,
      0.91
    ],
    "turnover": [
      9.97,
      8.62,
      11.33
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.8,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.1
    ],
    "volatility_high": [
      -0.07,
      -0.28,
      0.14
    ],
    "volatility_low": [
      0.01,
      -0.15,
      0.22
    ],
    "volatility_mid": [
      0.09,
      -0.04,
      0.24
    ],
    "volatility_rank": [
      0.15,
      0.12,
      0.18
    ]
  },
  "prediction_hit": true
}
```

Complete V2 public feedback:

```json
{
  "threshold": "pass"
}
```

### O — V1 wave 3

Distinct composition related to D/H: smoothed breadth scales an overlay on a persistent core.

V1 trial: `a27a5c7e58ad43d8ba36bd9075d46727`.
V2 trial: `451a19aea53c4ea89ec68f53474eba9f`; threshold: **pass**; exact original fields: **true**.

Smoothed breadth-dependent trend overlay on a risk-adjusted low-risk core produced positive Sharpe and mild friction decay. Exact-match V2 passed and ranks second; exposure and broad uncertainty remain limitations.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    efficiency = rolling_mean(X[\"vol_scaled_return\"], 60) / (0.50 + rolling_mean(X[\"volatility_rank\"], 60))\n    base = 0.60 * efficiency + 0.20 * rolling_mean(X[\"drawdown_60_rank\"], 20) - 0.35 * rolling_mean(X[\"volatility_rank\"], 60)\n    trend = 0.25 * rolling_mean(X[\"return_60_rank\"], 20) + 0.15 * rolling_mean(X[\"cluster_rel_return_rank\"], 20)\n    score = base + where(rolling_mean(X[\"breadth_percentile\"], 20) > 0.65, trend, 0.10 * trend)\n    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "O: Smoothed participation gating scales a trend-and-cluster overlay on a persistent low-risk core, aiming to retain broad advances without abrupt defensive regime switching.",
  "regime_prediction": "breadth:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    efficiency = rolling_mean(X["vol_scaled_return"], 60) / (0.50 + rolling_mean(X["volatility_rank"], 60))
    base = 0.60 * efficiency + 0.20 * rolling_mean(X["drawdown_60_rank"], 20) - 0.35 * rolling_mean(X["volatility_rank"], 60)
    trend = 0.25 * rolling_mean(X["return_60_rank"], 20) + 0.15 * rolling_mean(X["cluster_rel_return_rank"], 20)
    score = base + where(rolling_mean(X["breadth_percentile"], 20) > 0.65, trend, 0.10 * trend)
    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -2.25,
      -2.5,
      -2.01
    ],
    "breadth_low": [
      2.15,
      1.96,
      2.34
    ],
    "breadth_mid": [
      0.07,
      -0.01,
      0.15
    ],
    "cluster_hhi": [
      0.53,
      0.48,
      0.58
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0,
      -0.02,
      0.01
    ],
    "dispersion_high": [
      -0.19,
      -0.49,
      0.12
    ],
    "dispersion_low": [
      0.2,
      0.12,
      0.29
    ],
    "dispersion_mid": [
      0.08,
      -0.05,
      0.19
    ],
    "double_cost_delta": [
      -0.02,
      -0.03,
      -0.02
    ],
    "excess_cagr_band": [
      0,
      0.05,
      -0.1,
      0.15
    ],
    "excess_dd_duration_frac": [
      0.7,
      0.15,
      0.9
    ],
    "excess_gross_sharpe": [
      0.3,
      -0.3,
      1
    ],
    "excess_max_dd": [
      0.3,
      0.17,
      0.58
    ],
    "excess_sharpe": [
      0.2,
      -0.5,
      0.8
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.26,
      0.25,
      0.28
    ],
    "holding_p25": [
      12,
      10,
      14
    ],
    "holding_p50": [
      25,
      20,
      32
    ],
    "holding_p75": [
      53,
      45,
      61
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.48,
      0.45,
      0.5
    ],
    "monotonicity": [
      -0.01,
      -0.04,
      0.03
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0.01,
      0,
      0.02
    ],
    "rank_ic_10": [
      0.01,
      -0.01,
      0.03
    ],
    "rank_ic_20": [
      0.02,
      -0.01,
      0.04
    ],
    "rank_ic_5": [
      0.01,
      -0.01,
      0.02
    ],
    "rank_ic_60": [
      0.04,
      0,
      0.08
    ],
    "slippage": [
      0.0001,
      0.0001,
      0.0001
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.87,
      0.83,
      0.9
    ],
    "turnover": [
      9.91,
      8.31,
      11.34
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.8,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.1
    ],
    "volatility_high": [
      -0.03,
      -0.29,
      0.2
    ],
    "volatility_low": [
      0.01,
      -0.16,
      0.17
    ],
    "volatility_mid": [
      0.09,
      -0.06,
      0.23
    ],
    "volatility_rank": [
      0.1,
      0.08,
      0.12
    ]
  },
  "prediction_hit": true
}
```

Complete V2 public feedback:

```json
{
  "threshold": "pass"
}
```

### P — V1 wave 4

Parameter/horizon variant of O; not an independent mechanism.

V1 trial: `324145d9347c4c958100a72e5305c22c`.
V2 trial: `3078baa042ed410c9fb9966c13023d40`; threshold: **pass**; exact original fields: **true**.

The tempered-risk variant tied O on reported CAGR edge and Sharpe, with a lower reported turnover but a deeper reported drawdown. Exact-match V2 passed; original submission order resolves the unresolved score tie. It is a related variant, not an independent discovery.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    efficiency = rolling_mean(X[\"vol_scaled_return\"], 90) / (0.50 + rolling_mean(X[\"volatility_rank\"], 40))\n    base = 0.70 * efficiency + 0.20 * rolling_mean(X[\"drawdown_60_rank\"], 20) - 0.15 * rolling_mean(X[\"volatility_rank\"], 40)\n    trend = 0.25 * rolling_mean(X[\"return_60_rank\"], 20) + 0.15 * rolling_mean(X[\"cluster_rel_return_rank\"], 20)\n    score = base + where(rolling_mean(X[\"breadth_percentile\"], 20) > 0.65, trend, 0.10 * trend)\n    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "P: A tempered-risk variant of smoothed participation gating extends efficiency persistence while reducing the low-volatility penalty to seek more excess growth without restoring short-horizon churn.",
  "regime_prediction": "breadth:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    efficiency = rolling_mean(X["vol_scaled_return"], 90) / (0.50 + rolling_mean(X["volatility_rank"], 40))
    base = 0.70 * efficiency + 0.20 * rolling_mean(X["drawdown_60_rank"], 20) - 0.15 * rolling_mean(X["volatility_rank"], 40)
    trend = 0.25 * rolling_mean(X["return_60_rank"], 20) + 0.15 * rolling_mean(X["cluster_rel_return_rank"], 20)
    score = base + where(rolling_mean(X["breadth_percentile"], 20) > 0.65, trend, 0.10 * trend)
    return fillna(where(liquidity > 0.30, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -2.17,
      -2.4,
      -1.97
    ],
    "breadth_low": [
      2.07,
      1.87,
      2.24
    ],
    "breadth_mid": [
      0.09,
      0,
      0.19
    ],
    "cluster_hhi": [
      0.51,
      0.47,
      0.55
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0.01,
      -0.01,
      0.02
    ],
    "dispersion_high": [
      -0.2,
      -0.54,
      0.08
    ],
    "dispersion_low": [
      0.22,
      0.12,
      0.31
    ],
    "dispersion_mid": [
      0.09,
      -0.07,
      0.25
    ],
    "double_cost_delta": [
      -0.02,
      -0.02,
      -0.02
    ],
    "excess_cagr_band": [
      0,
      0.05,
      -0.1,
      0.15
    ],
    "excess_dd_duration_frac": [
      0.7,
      0.2,
      0.9
    ],
    "excess_gross_sharpe": [
      0.3,
      -0.4,
      0.9
    ],
    "excess_max_dd": [
      0.35,
      0.19,
      0.61
    ],
    "excess_sharpe": [
      0.2,
      -0.5,
      0.8
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.26,
      0.25,
      0.28
    ],
    "holding_p25": [
      13,
      11,
      15
    ],
    "holding_p50": [
      30,
      24,
      35
    ],
    "holding_p75": [
      61,
      54,
      72
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.47,
      0.44,
      0.5
    ],
    "monotonicity": [
      -0.01,
      -0.03,
      0.02
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0.01,
      0,
      0.01
    ],
    "rank_ic_10": [
      0.01,
      -0.02,
      0.03
    ],
    "rank_ic_20": [
      0.01,
      -0.02,
      0.04
    ],
    "rank_ic_5": [
      0,
      -0.01,
      0.02
    ],
    "rank_ic_60": [
      0.02,
      -0.01,
      0.06
    ],
    "slippage": [
      0.0001,
      0.0001,
      0.0001
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.85,
      0.8,
      0.9
    ],
    "turnover": [
      8.61,
      7.26,
      10.01
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.8,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.1
    ],
    "volatility_high": [
      -0.05,
      -0.29,
      0.13
    ],
    "volatility_low": [
      0.03,
      -0.13,
      0.23
    ],
    "volatility_mid": [
      0.11,
      -0.04,
      0.25
    ],
    "volatility_rank": [
      0.12,
      0.09,
      0.15
    ]
  },
  "prediction_hit": true
}
```

Complete V2 public feedback:

```json
{
  "threshold": "pass"
}
```

### Q — V1 wave 4

Distinct admission mechanism related to H: intermediate-volatility risk band.

V1 trial: `56d4703b7e9b445fab8c0b52884ca6ff`.
V2 trial: `553e011156f24225a6795bacda4166eb`; threshold: **fail**; exact original fields: **true**.

An intermediate-risk band produced a nonnegative CAGR band edge and positive Sharpe, with stronger long-horizon IC but greater turnover and cost decay than the leading low-risk candidates. Exact-match V2 failed, so it is ineligible.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = rolling_mean(X[\"turnover_rank\"], 20)\n    risk = rolling_mean(X[\"volatility_rank\"], 40)\n    efficiency = rolling_mean(X[\"vol_scaled_return\"], 60) / (0.50 + risk)\n    score = 0.70 * efficiency + 0.15 * rolling_mean(X[\"return_60_rank\"], 20) + 0.15 * rolling_mean(X[\"drawdown_60_rank\"], 20) - 0.15 * risk\n    admitted = where(risk > 0.08, where(risk < 0.45, score, -999.0), -999.0)\n    return fillna(where(liquidity > 0.35, admitted, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "Q: Liquidity-filtered intermediate-risk leadership excludes both extremely low-risk and noisy high-risk tails, then ranks persistent risk-adjusted trends within the remaining risk band.",
  "regime_prediction": "volatility:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = rolling_mean(X["turnover_rank"], 20)
    risk = rolling_mean(X["volatility_rank"], 40)
    efficiency = rolling_mean(X["vol_scaled_return"], 60) / (0.50 + risk)
    score = 0.70 * efficiency + 0.15 * rolling_mean(X["return_60_rank"], 20) + 0.15 * rolling_mean(X["drawdown_60_rank"], 20) - 0.15 * risk
    admitted = where(risk > 0.08, where(risk < 0.45, score, -999.0), -999.0)
    return fillna(where(liquidity > 0.35, admitted, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -1.55,
      -1.79,
      -1.29
    ],
    "breadth_low": [
      1.44,
      1.18,
      1.67
    ],
    "breadth_mid": [
      0.09,
      -0.05,
      0.25
    ],
    "cluster_hhi": [
      0.62,
      0.58,
      0.67
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0,
      -0.02,
      0.02
    ],
    "dispersion_high": [
      -0.28,
      -0.56,
      -0.08
    ],
    "dispersion_low": [
      0.19,
      0.09,
      0.32
    ],
    "dispersion_mid": [
      0.16,
      -0.01,
      0.3
    ],
    "double_cost_delta": [
      -0.04,
      -0.04,
      -0.03
    ],
    "excess_cagr_band": [
      0,
      0.05,
      -0.1,
      0.1
    ],
    "excess_dd_duration_frac": [
      0.75,
      0.2,
      0.9
    ],
    "excess_gross_sharpe": [
      0.4,
      -0.3,
      1
    ],
    "excess_max_dd": [
      0.26,
      0.18,
      0.59
    ],
    "excess_sharpe": [
      0.1,
      -0.6,
      0.7
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.3,
      0.29,
      0.32
    ],
    "holding_p25": [
      9,
      8,
      10
    ],
    "holding_p50": [
      17,
      16,
      19
    ],
    "holding_p75": [
      35,
      28,
      38
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.49,
      0.47,
      0.51
    ],
    "monotonicity": [
      0.01,
      -0.04,
      0.05
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0.01,
      0,
      0.02
    ],
    "rank_ic_10": [
      0.02,
      0,
      0.04
    ],
    "rank_ic_20": [
      0.03,
      0,
      0.06
    ],
    "rank_ic_5": [
      0.01,
      0,
      0.03
    ],
    "rank_ic_60": [
      0.05,
      0.02,
      0.09
    ],
    "slippage": [
      0.0001,
      0.0001,
      0.0002
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.93,
      0.9,
      0.97
    ],
    "turnover": [
      14.17,
      12.69,
      15.49
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.8,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.1
    ],
    "volatility_high": [
      0,
      -0.19,
      0.15
    ],
    "volatility_low": [
      0.1,
      -0.07,
      0.32
    ],
    "volatility_mid": [
      -0.01,
      -0.16,
      0.11
    ],
    "volatility_rank": [
      0.27,
      0.24,
      0.3
    ]
  },
  "prediction_hit": true
}
```

Complete V2 public feedback:

```json
{
  "threshold": "fail"
}
```

### R — V1 wave 4

Distinct composition related to G/H: persistent activity admission plus worst-horizon efficiency.

V1 trial: `cf2084ed72954dc1972af8aad3483331`.
V2 trial: `fbc447499823474eae2975507cd3c82e`; threshold: **pass**; exact original fields: **true**.

Persistent-liquidity admission with weakest-horizon efficiency achieved the highest reported Sharpe among the tied nonnegative CAGR bands. Exact-match V2 passed and ranks first. Delay decay was mildly negative, and top-five weight does not establish full investment.

Exact submission object (JSON escaping preserves the original signal string; no trailing newline was added to signal_code):

```json
{
  "signal_code": "def f(X):\n    liquidity = minimum(rolling_mean(X[\"turnover_rank\"], 20), rolling_mean(X[\"turnover_rank\"], 60))\n    persistence = minimum(rolling_mean(X[\"vol_scaled_return\"], 40), rolling_mean(X[\"vol_scaled_return\"], 80))\n    efficiency = persistence / (0.50 + rolling_mean(X[\"volatility_rank\"], 40))\n    score = 0.75 * efficiency + 0.15 * rolling_mean(X[\"drawdown_60_rank\"], 20) + 0.10 * rolling_mean(X[\"return_60_rank\"], 20) - 0.20 * rolling_mean(X[\"volatility_rank\"], 40)\n    return fillna(where(liquidity > 0.35, score, -999.0), -999.0)",
  "construction": {
    "mode": "long_only",
    "rebalance_step": 20,
    "top_k": 3,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "R: Persistent-liquidity admission and worst-horizon risk-adjusted momentum jointly require sustained activity and efficient leadership, aiming to reduce transient entrants and turnover.",
  "regime_prediction": "breadth:low>high"
}
```

Readable signal code:

```python
def f(X):
    liquidity = minimum(rolling_mean(X["turnover_rank"], 20), rolling_mean(X["turnover_rank"], 60))
    persistence = minimum(rolling_mean(X["vol_scaled_return"], 40), rolling_mean(X["vol_scaled_return"], 80))
    efficiency = persistence / (0.50 + rolling_mean(X["volatility_rank"], 40))
    score = 0.75 * efficiency + 0.15 * rolling_mean(X["drawdown_60_rank"], 20) + 0.10 * rolling_mean(X["return_60_rank"], 20) - 0.20 * rolling_mean(X["volatility_rank"], 40)
    return fillna(where(liquidity > 0.35, score, -999.0), -999.0)
```

Complete V1 public feedback:

```json
{
  "metrics": {
    "breadth_high": [
      -2.09,
      -2.35,
      -1.82
    ],
    "breadth_low": [
      2.04,
      1.83,
      2.24
    ],
    "breadth_mid": [
      0.08,
      -0.03,
      0.19
    ],
    "cluster_hhi": [
      0.55,
      0.5,
      0.59
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      -0.01,
      -0.03,
      0.01
    ],
    "dispersion_high": [
      -0.18,
      -0.54,
      0.08
    ],
    "dispersion_low": [
      0.23,
      0.12,
      0.34
    ],
    "dispersion_mid": [
      0.1,
      -0.03,
      0.22
    ],
    "double_cost_delta": [
      -0.03,
      -0.03,
      -0.03
    ],
    "excess_cagr_band": [
      0,
      0.05,
      -0.1,
      0.2
    ],
    "excess_dd_duration_frac": [
      0.45,
      0.2,
      0.9
    ],
    "excess_gross_sharpe": [
      0.5,
      -0.2,
      1.2
    ],
    "excess_max_dd": [
      0.21,
      0.16,
      0.56
    ],
    "excess_sharpe": [
      0.3,
      -0.5,
      1
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.28,
      0.26,
      0.29
    ],
    "holding_p25": [
      10,
      9,
      11
    ],
    "holding_p50": [
      19,
      17,
      22
    ],
    "holding_p75": [
      41,
      35,
      47
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.48,
      0.46,
      0.51
    ],
    "monotonicity": [
      -0.01,
      -0.05,
      0.03
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      0.01,
      0,
      0.01
    ],
    "rank_ic_10": [
      0,
      -0.02,
      0.02
    ],
    "rank_ic_20": [
      0.01,
      -0.02,
      0.03
    ],
    "rank_ic_5": [
      0,
      -0.01,
      0.01
    ],
    "rank_ic_60": [
      0.02,
      -0.01,
      0.05
    ],
    "slippage": [
      0.0001,
      0.0001,
      0.0001
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.88,
      0.84,
      0.92
    ],
    "turnover": [
      12.02,
      10.52,
      13.7
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.75,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.15
    ],
    "volatility_high": [
      -0.02,
      -0.27,
      0.19
    ],
    "volatility_low": [
      0.07,
      -0.09,
      0.29
    ],
    "volatility_mid": [
      0.09,
      -0.05,
      0.24
    ],
    "volatility_rank": [
      0.13,
      0.11,
      0.16
    ]
  },
  "prediction_hit": true
}
```

Complete V2 public feedback:

```json
{
  "threshold": "pass"
}
```

## Raw schema and budget receipts

Initial schema:

```json
{
  "features": [
    "amount_ratio_5_20",
    "breadth_percentile",
    "can_buy",
    "can_sell",
    "close_pos_in_range",
    "cluster_id",
    "cluster_rel_return_rank",
    "dispersion_percentile",
    "drawdown_20_rank",
    "drawdown_60_rank",
    "gap_return_rank",
    "halted",
    "intraday_range_rank",
    "limit_down_hit",
    "limit_up_hit",
    "return_20_rank",
    "return_60_rank",
    "return_rank",
    "t_plus_1",
    "turnover_rank",
    "vol_ratio_5_20",
    "vol_scaled_return",
    "volatility_percentile",
    "volatility_rank"
  ],
  "menu": {
    "mode": [
      "long_only"
    ],
    "rebalance_step": [
      10,
      20
    ],
    "top_k": [
      3,
      5,
      8
    ],
    "volatility_target": [
      0.5,
      0.95
    ],
    "weight_cap": [
      0.25,
      0.35,
      0.5
    ]
  },
  "budgets": {
    "V1": 18,
    "V2": 6
  },
  "tags": {
    "asset_class": "etf",
    "universe_type": "cross_sectional"
  },
  "predictions": [
    "volatility:high>low",
    "volatility:low>high",
    "dispersion:high>low",
    "dispersion:low>high",
    "breadth:high>low",
    "breadth:low>high"
  ],
  "vaults": [
    "V0",
    "V1",
    "V2"
  ],
  "V0_counted": false
}
```

Initial budget:

```json
{
  "remaining": {
    "V1": 18,
    "V2": 6
  },
  "C5": 454,
  "V0": "unlimited"
}
```

Final budget:

```json
{
  "remaining": {
    "V1": 0,
    "V2": 0
  },
  "C5": 478,
  "V0": "unlimited"
}
```

## Batch receipts and exact-match verification

The candidate objects above are the exact four-field objects passed in their batch submission order. Request campaign_id and vault plus ordering are preserved below. Complete raw batch response objects follow for independent inspection of index-to-trial mapping.

### V1 wave 1 receipt

Request campaign_id: `r105c-etf1878-smooth`; vault: `V1`; ordered definitions: A, B, C, D, E.

```json
{"results":[{"index":0,"trial_id":"f7dcc8ce7d284ccca01f3caa8514d30a","feedback":{"metrics":{"breadth_high":[-0.74,-1,-0.35],"breadth_low":[0.48,0.13,0.8],"breadth_mid":[0.01,-0.17,0.25],"cluster_hhi":[0.51,0.48,0.55],"commission_tax":[0,0,0],"delay_delta":[0.02,-0.01,0.05],"dispersion_high":[-0.35,-0.75,-0.04],"dispersion_low":[0.17,0.06,0.3],"dispersion_mid":[-0.02,-0.19,0.16],"double_cost_delta":[-0.05,-0.05,-0.05],"excess_cagr_band":[-0.1,-0.05,-0.2,0.05],"excess_dd_duration_frac":[0.9,0.4,0.9],"excess_gross_sharpe":[-0.1,-0.8,0.6],"excess_max_dd":[0.48,0.27,0.76],"excess_sharpe":[-0.5,-1.1,0.2],"halt_fraction":[0,0,0],"holding_hhi":[0.18,0.17,0.18],"holding_p25":[6,6,7],"holding_p50":[12,12,13],"holding_p75":[18,18,19],"limit_rejection":[0,0,0],"momentum_rank":[0.47,0.46,0.49],"monotonicity":[-0.02,-0.05,0.01],"neighbor_delta":[0,0,0],"rank_ic_1":[0,0,0.01],"rank_ic_10":[-0.01,-0.03,0.01],"rank_ic_20":[-0.01,-0.03,0.01],"rank_ic_5":[-0.01,-0.02,0.01],"rank_ic_60":[0,-0.03,0.03],"slippage":[0.0002,0.0002,0.0002],"t1_retention":[0,0,0],"top5_weight":[0.92,0.89,0.94],"turnover":[19.55,18.57,20.44],"underwater_1_5":[0,0,0],"underwater_21_plus":[0.9,0.9,0.9],"underwater_6_20":[0,0,0.05],"volatility_high":[-0.22,-0.47,0.05],"volatility_low":[0.11,-0.07,0.32],"volatility_mid":[-0.05,-0.22,0.07],"volatility_rank":[0.5,0.44,0.55]},"prediction_hit":false}},{"index":1,"trial_id":"86d98099770147238f0675454d27deb4","feedback":{"metrics":{"breadth_high":[-1.75,-2.05,-1.48],"breadth_low":[1.61,1.42,1.83],"breadth_mid":[0.06,-0.04,0.16],"cluster_hhi":[0.54,0.5,0.58],"commission_tax":[0,0,0],"delay_delta":[-0.02,-0.05,0.01],"dispersion_high":[-0.13,-0.44,0.18],"dispersion_low":[0.16,0.06,0.26],"dispersion_mid":[0,-0.14,0.14],"double_cost_delta":[-0.05,-0.05,-0.04],"excess_cagr_band":[-0.05,0,-0.15,0.15],"excess_dd_duration_frac":[0.5,0.2,0.9],"excess_gross_sharpe":[0.4,-0.3,1.1],"excess_max_dd":[0.25,0.16,0.63],"excess_sharpe":[0,-0.7,0.7],"halt_fraction":[0,0,0],"holding_hhi":[0.29,0.27,0.3],"holding_p25":[7,6,7],"holding_p50":[13,12,14],"holding_p75":[19,18,20],"limit_rejection":[0,0,0],"momentum_rank":[0.49,0.48,0.51],"monotonicity":[-0.02,-0.05,0.01],"neighbor_delta":[0,0,0],"rank_ic_1":[0,-0.01,0],"rank_ic_10":[-0.01,-0.02,0.01],"rank_ic_20":[-0.01,-0.02,0.02],"rank_ic_5":[-0.01,-0.02,0],"rank_ic_60":[0,-0.03,0.02],"slippage":[0.0002,0.0002,0.0002],"t1_retention":[0,0,0],"top5_weight":[0.91,0.89,0.93],"turnover":[18.46,16.99,19.62],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.85,0.9],"underwater_6_20":[0,0,0.1],"volatility_high":[-0.07,-0.28,0.19],"volatility_low":[0,-0.16,0.11],"volatility_mid":[0.09,-0.07,0.23],"volatility_rank":[0.2,0.17,0.23]},"prediction_hit":true}},{"index":2,"trial_id":"179a17b2ee224b1192b60bc2acb9e5db","feedback":{"metrics":{"breadth_high":[-1.22,-1.52,-0.94],"breadth_low":[1.03,0.71,1.33],"breadth_mid":[0.05,-0.11,0.2],"cluster_hhi":[0.48,0.43,0.51],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.01,0.03],"dispersion_high":[-0.29,-0.61,-0.02],"dispersion_low":[0.15,0.04,0.25],"dispersion_mid":[0.06,-0.08,0.22],"double_cost_delta":[-0.04,-0.04,-0.04],"excess_cagr_band":[-0.05,0,-0.15,0.1],"excess_dd_duration_frac":[0.45,0.3,0.9],"excess_gross_sharpe":[0.1,-0.6,0.8],"excess_max_dd":[0.36,0.2,0.69],"excess_sharpe":[-0.2,-1,0.5],"halt_fraction":[0,0,0],"holding_hhi":[0.17,0.16,0.18],"holding_p25":[7,7,7],"holding_p50":[14,13,14],"holding_p75":[20,19,23],"limit_rejection":[0,0,0],"momentum_rank":[0.47,0.45,0.48],"monotonicity":[-0.01,-0.04,0.02],"neighbor_delta":[0,0,0],"rank_ic_1":[0,0,0.01],"rank_ic_10":[0,-0.02,0.02],"rank_ic_20":[0.01,-0.02,0.03],"rank_ic_5":[0,-0.01,0.01],"rank_ic_60":[0.01,-0.02,0.05],"slippage":[0.0002,0.0002,0.0002],"t1_retention":[0,0,0],"top5_weight":[0.89,0.86,0.93],"turnover":[17.49,16.29,18.6],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.85,0.9],"underwater_6_20":[0.05,0,0.05],"volatility_high":[-0.04,-0.29,0.15],"volatility_low":[-0.01,-0.17,0.18],"volatility_mid":[-0.03,-0.22,0.11],"volatility_rank":[0.32,0.27,0.37]},"prediction_hit":false}},{"index":3,"trial_id":"eb69b8809302423dac544687190cfebc","feedback":{"metrics":{"breadth_high":[-1.53,-1.87,-1.19],"breadth_low":[1.44,1.14,1.78],"breadth_mid":[0.02,-0.15,0.18],"cluster_hhi":[0.56,0.52,0.59],"commission_tax":[0,0,0],"delay_delta":[0.02,0,0.04],"dispersion_high":[-0.11,-0.42,0.16],"dispersion_low":[0.08,-0.02,0.22],"dispersion_mid":[0.03,-0.1,0.19],"double_cost_delta":[-0.05,-0.05,-0.04],"excess_cagr_band":[-0.05,0,-0.15,0.15],"excess_dd_duration_frac":[0.5,0.2,0.9],"excess_gross_sharpe":[0.3,-0.3,1.2],"excess_max_dd":[0.37,0.2,0.66],"excess_sharpe":[0,-0.7,0.9],"halt_fraction":[0,0,0],"holding_hhi":[0.3,0.29,0.31],"holding_p25":[6,6,7],"holding_p50":[12,12,13],"holding_p75":[18,17,19],"limit_rejection":[0,0,0],"momentum_rank":[0.49,0.48,0.51],"monotonicity":[-0.02,-0.05,0.01],"neighbor_delta":[0,0,0],"rank_ic_1":[0,0,0.01],"rank_ic_10":[0,-0.02,0.02],"rank_ic_20":[0.01,-0.01,0.03],"rank_ic_5":[0,-0.01,0.02],"rank_ic_60":[0.02,-0.01,0.06],"slippage":[0.0002,0.0002,0.0002],"t1_retention":[0,0,0],"top5_weight":[0.94,0.92,0.96],"turnover":[19.58,18.31,21.22],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.8,0.9],"underwater_6_20":[0,0,0.1],"volatility_high":[-0.04,-0.28,0.21],"volatility_low":[0.03,-0.15,0.23],"volatility_mid":[0.02,-0.12,0.18],"volatility_rank":[0.25,0.2,0.31]},"prediction_hit":false}},{"index":4,"trial_id":"5da1a4c2958e4719b91c2dd59ebb1b45","feedback":{"metrics":{"breadth_high":[-1.11,-1.51,-0.84],"breadth_low":[0.85,0.56,1.14],"breadth_mid":[-0.13,-0.22,-0.01],"cluster_hhi":[0.37,0.33,0.41],"commission_tax":[0.0001,0.0001,0.0001],"delay_delta":[0.02,0,0.04],"dispersion_high":[-0.41,-0.68,-0.16],"dispersion_low":[0.1,-0.01,0.17],"dispersion_mid":[-0.02,-0.17,0.12],"double_cost_delta":[-0.06,-0.07,-0.05],"excess_cagr_band":[-0.15,-0.1,-0.2,0],"excess_dd_duration_frac":[0.85,0.65,0.9],"excess_gross_sharpe":[-0.3,-0.9,0.5],"excess_max_dd":[0.62,0.39,0.78],"excess_sharpe":[-0.8,-1.5,-0.1],"halt_fraction":[0,0,0],"holding_hhi":[0.1,0.09,0.1],"holding_p25":[4,4,5],"holding_p50":[8,8,9],"holding_p75":[17,15,19],"limit_rejection":[0,0,0],"momentum_rank":[0.4,0.37,0.43],"monotonicity":[0,-0.04,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0,-0.01,0.01],"rank_ic_10":[-0.01,-0.02,0.01],"rank_ic_20":[-0.01,-0.03,0.02],"rank_ic_5":[0,-0.02,0.01],"rank_ic_60":[-0.01,-0.04,0.02],"slippage":[0.0003,0.0002,0.0003],"t1_retention":[0,0,0],"top5_weight":[0.54,0.52,0.57],"turnover":[25.2,22.48,27.69],"underwater_1_5":[0,0,0],"underwater_21_plus":[0.9,0.9,0.9],"underwater_6_20":[0.05,0,0.05],"volatility_high":[-0.2,-0.41,-0.01],"volatility_low":[-0.04,-0.21,0.11],"volatility_mid":[-0.08,-0.21,0.05],"volatility_rank":[0.32,0.27,0.36]},"prediction_hit":false}}]}
```

### V1 wave 2 receipt

Request campaign_id: `r105c-etf1878-smooth`; vault: `V1`; ordered definitions: F, G, H, I, J.

```json
{"results":[{"index":0,"trial_id":"db36f75b7a4f4259a47b6efd6ccc94de","feedback":{"metrics":{"breadth_high":[-0.5,-0.88,-0.11],"breadth_low":[0.25,-0.15,0.6],"breadth_mid":[0.08,-0.17,0.3],"cluster_hhi":[0.63,0.6,0.67],"commission_tax":[0,0,0],"delay_delta":[0,-0.04,0.04],"dispersion_high":[-0.39,-0.79,-0.05],"dispersion_low":[0.18,0.03,0.29],"dispersion_mid":[0.06,-0.1,0.24],"double_cost_delta":[-0.05,-0.05,-0.04],"excess_cagr_band":[-0.1,-0.05,-0.25,0.1],"excess_dd_duration_frac":[0.7,0.25,0.9],"excess_gross_sharpe":[0,-0.8,0.6],"excess_max_dd":[0.54,0.33,0.82],"excess_sharpe":[-0.3,-1,0.4],"halt_fraction":[0,0,0],"holding_hhi":[0.32,0.31,0.32],"holding_p25":[7,6,7],"holding_p50":[13,13,14],"holding_p75":[20,19,23],"limit_rejection":[0,0,0],"momentum_rank":[0.5,0.48,0.51],"monotonicity":[0.01,-0.02,0.04],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.01],"rank_ic_10":[-0.01,-0.03,0.02],"rank_ic_20":[0,-0.04,0.02],"rank_ic_5":[0,-0.02,0.01],"rank_ic_60":[0.01,-0.04,0.05],"slippage":[0.0002,0.0002,0.0002],"t1_retention":[0,0,0],"top5_weight":[0.96,0.94,0.98],"turnover":[18.64,17.15,20.08],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.9,0.9],"underwater_6_20":[0,0,0.05],"volatility_high":[-0.22,-0.54,0.02],"volatility_low":[0.28,0.03,0.52],"volatility_mid":[-0.1,-0.29,0.11],"volatility_rank":[0.56,0.51,0.61]},"prediction_hit":false}},{"index":1,"trial_id":"41377563a94b4db49066028e6db26478","feedback":{"metrics":{"breadth_high":[-0.81,-1.29,-0.38],"breadth_low":[0.66,0.35,1.1],"breadth_mid":[0.09,-0.06,0.34],"cluster_hhi":[0.62,0.57,0.65],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.03,0.05],"dispersion_high":[-0.22,-0.64,0.09],"dispersion_low":[0.18,0.03,0.32],"dispersion_mid":[0.04,-0.13,0.2],"double_cost_delta":[-0.05,-0.05,-0.04],"excess_cagr_band":[-0.05,0,-0.15,0.15],"excess_dd_duration_frac":[0.5,0.25,0.9],"excess_gross_sharpe":[0.3,-0.5,0.9],"excess_max_dd":[0.4,0.24,0.75],"excess_sharpe":[0,-0.8,0.6],"halt_fraction":[0,0,0],"holding_hhi":[0.3,0.29,0.31],"holding_p25":[7,6,7],"holding_p50":[13,12,14],"holding_p75":[19,18,20],"limit_rejection":[0,0,0],"momentum_rank":[0.48,0.46,0.5],"monotonicity":[-0.01,-0.05,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.01],"rank_ic_10":[0,-0.02,0.02],"rank_ic_20":[0,-0.03,0.03],"rank_ic_5":[0,-0.01,0.01],"rank_ic_60":[0.02,-0.02,0.05],"slippage":[0.0002,0.0002,0.0002],"t1_retention":[0,0,0],"top5_weight":[0.93,0.89,0.96],"turnover":[18.91,17.5,20.06],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.85,0.9],"underwater_6_20":[0,0,0.05],"volatility_high":[-0.1,-0.41,0.11],"volatility_low":[0.24,0.03,0.58],"volatility_mid":[-0.08,-0.23,0.12],"volatility_rank":[0.44,0.38,0.49]},"prediction_hit":true}},{"index":2,"trial_id":"7a81cd4c22ee462fb5a678c395260c0b","feedback":{"metrics":{"breadth_high":[-1.85,-2.18,-1.53],"breadth_low":[1.73,1.5,1.96],"breadth_mid":[0.09,-0.01,0.21],"cluster_hhi":[0.55,0.51,0.59],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.02,0.04],"dispersion_high":[-0.19,-0.46,0.11],"dispersion_low":[0.22,0.13,0.3],"dispersion_mid":[0.05,-0.09,0.17],"double_cost_delta":[-0.03,-0.03,-0.02],"excess_cagr_band":[0,0.05,-0.15,0.15],"excess_dd_duration_frac":[0.65,0.15,0.9],"excess_gross_sharpe":[0.3,-0.5,1.1],"excess_max_dd":[0.28,0.19,0.62],"excess_sharpe":[0.1,-0.7,0.9],"halt_fraction":[0,0,0],"holding_hhi":[0.28,0.27,0.29],"holding_p25":[11,9,13],"holding_p50":[22,19,28],"holding_p75":[49,41,56],"limit_rejection":[0,0,0],"momentum_rank":[0.49,0.47,0.51],"monotonicity":[-0.02,-0.06,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.01],"rank_ic_10":[0,-0.02,0.02],"rank_ic_20":[0.01,-0.02,0.03],"rank_ic_5":[0,-0.01,0.01],"rank_ic_60":[0.02,-0.01,0.05],"slippage":[0.0001,0.0001,0.0001],"t1_retention":[0,0,0],"top5_weight":[0.9,0.86,0.93],"turnover":[10.92,9.23,12.5],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.8,0.9],"underwater_6_20":[0.05,0,0.1],"volatility_high":[-0.07,-0.33,0.16],"volatility_low":[0.04,-0.13,0.22],"volatility_mid":[0.09,-0.05,0.23],"volatility_rank":[0.18,0.15,0.21]},"prediction_hit":true}},{"index":3,"trial_id":"df6d9084e05a4c45b5df53d01d5041ef","feedback":{"metrics":{"breadth_high":[-0.22,-0.51,0.08],"breadth_low":[0.04,-0.25,0.28],"breadth_mid":[-0.05,-0.24,0.08],"cluster_hhi":[0.59,0.55,0.63],"commission_tax":[0,0,0],"delay_delta":[0.02,-0.01,0.05],"dispersion_high":[-0.16,-0.41,0.07],"dispersion_low":[0.01,-0.1,0.11],"dispersion_mid":[-0.06,-0.23,0.06],"double_cost_delta":[-0.05,-0.05,-0.04],"excess_cagr_band":[-0.1,-0.05,-0.2,0],"excess_dd_duration_frac":[0.8,0.5,0.9],"excess_gross_sharpe":[-0.2,-1,0.4],"excess_max_dd":[0.45,0.31,0.76],"excess_sharpe":[-0.5,-1.3,0],"halt_fraction":[0,0,0],"holding_hhi":[0.31,0.3,0.32],"holding_p25":[7,7,8],"holding_p50":[14,13,15],"holding_p75":[20,19,24],"limit_rejection":[0,0,0],"momentum_rank":[0.48,0.47,0.49],"monotonicity":[-0.01,-0.05,0.01],"neighbor_delta":[0,0,0],"rank_ic_1":[0,-0.01,0.01],"rank_ic_10":[-0.01,-0.03,0.01],"rank_ic_20":[-0.01,-0.04,0.01],"rank_ic_5":[-0.01,-0.02,0.01],"rank_ic_60":[0.01,-0.02,0.04],"slippage":[0.0002,0.0002,0.0002],"t1_retention":[0,0,0],"top5_weight":[0.95,0.93,0.97],"turnover":[18.18,16.74,19.51],"underwater_1_5":[0,0,0],"underwater_21_plus":[0.9,0.9,0.9],"underwater_6_20":[0,0,0.05],"volatility_high":[-0.12,-0.3,0.06],"volatility_low":[0.06,-0.16,0.2],"volatility_mid":[-0.12,-0.25,-0.03],"volatility_rank":[0.53,0.5,0.58]},"prediction_hit":true}},{"index":4,"trial_id":"85a412e255504ef3857d4040fee8b4f3","feedback":{"metrics":{"breadth_high":[-1.4,-1.76,-0.97],"breadth_low":[1.08,0.68,1.49],"breadth_mid":[0.02,-0.16,0.16],"cluster_hhi":[0.55,0.51,0.59],"commission_tax":[0,0,0],"delay_delta":[-0.01,-0.04,0.03],"dispersion_high":[-0.33,-0.69,-0.01],"dispersion_low":[0.14,0,0.26],"dispersion_mid":[-0.04,-0.23,0.13],"double_cost_delta":[-0.05,-0.05,-0.04],"excess_cagr_band":[-0.1,-0.05,-0.2,0.05],"excess_dd_duration_frac":[0.4,0.4,0.9],"excess_gross_sharpe":[-0.2,-0.8,0.5],"excess_max_dd":[0.57,0.34,0.8],"excess_sharpe":[-0.4,-1.1,0.2],"halt_fraction":[0,0,0],"holding_hhi":[0.28,0.26,0.29],"holding_p25":[7,6,7],"holding_p50":[13,12,14],"holding_p75":[19,18,20],"limit_rejection":[0,0,0],"momentum_rank":[0.47,0.44,0.49],"monotonicity":[-0.01,-0.04,0.02],"neighbor_delta":[0,0,0],"rank_ic_1":[0,0,0.01],"rank_ic_10":[0,-0.02,0.03],"rank_ic_20":[0.01,-0.02,0.04],"rank_ic_5":[0,-0.01,0.01],"rank_ic_60":[0.03,-0.01,0.06],"slippage":[0.0002,0.0002,0.0002],"t1_retention":[0,0,0],"top5_weight":[0.89,0.85,0.92],"turnover":[18.28,16.65,19.78],"underwater_1_5":[0,0,0],"underwater_21_plus":[0.9,0.9,0.9],"underwater_6_20":[0,0,0.05],"volatility_high":[-0.14,-0.41,0.08],"volatility_low":[0.06,-0.21,0.27],"volatility_mid":[-0.11,-0.31,0.06],"volatility_rank":[0.35,0.29,0.41]},"prediction_hit":false}}]}
```

### V1 wave 3 receipt

Request campaign_id: `r105c-etf1878-smooth`; vault: `V1`; ordered definitions: K, L, M, N, O.

```json
{"results":[{"index":0,"trial_id":"9f216658b2aa4d658bfad13c17c8177a","feedback":{"metrics":{"breadth_high":[-2.56,-2.8,-2.33],"breadth_low":[2.36,2.11,2.57],"breadth_mid":[0.03,-0.04,0.1],"cluster_hhi":[0.49,0.45,0.53],"commission_tax":[0,0,0],"delay_delta":[0,0,0.01],"dispersion_high":[-0.26,-0.57,0.12],"dispersion_low":[0.17,0.08,0.27],"dispersion_mid":[0.06,-0.1,0.2],"double_cost_delta":[-0.02,-0.03,-0.02],"excess_cagr_band":[-0.05,0,-0.2,0.1],"excess_dd_duration_frac":[0.85,0.2,0.9],"excess_gross_sharpe":[0.1,-0.8,0.8],"excess_max_dd":[0.45,0.22,0.73],"excess_sharpe":[-0.1,-1,0.6],"halt_fraction":[0,0,0],"holding_hhi":[0.25,0.24,0.27],"holding_p25":[12,10,14],"holding_p50":[26,20,32],"holding_p75":[54,44,62],"limit_rejection":[0,0,0],"momentum_rank":[0.46,0.44,0.48],"monotonicity":[-0.01,-0.05,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.02],"rank_ic_10":[0.01,-0.02,0.04],"rank_ic_20":[0.02,-0.01,0.05],"rank_ic_5":[0.01,-0.01,0.02],"rank_ic_60":[0.05,0,0.09],"slippage":[0.0001,0.0001,0.0001],"t1_retention":[0,0,0],"top5_weight":[0.85,0.82,0.88],"turnover":[9.41,7.75,11.01],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.85,0.9],"underwater_6_20":[0,0,0.1],"volatility_high":[-0.05,-0.32,0.18],"volatility_low":[-0.07,-0.26,0.06],"volatility_mid":[0.05,-0.11,0.21],"volatility_rank":[0.05,0.04,0.06]},"prediction_hit":true}},{"index":1,"trial_id":"706b3d5e148f4b36aa9bc1929adc06fe","feedback":{"metrics":{"breadth_high":[-2.59,-2.81,-2.33],"breadth_low":[2.38,2.15,2.59],"breadth_mid":[0,-0.06,0.08],"cluster_hhi":[0.46,0.43,0.49],"commission_tax":[0,0,0],"delay_delta":[0,0,0],"dispersion_high":[-0.26,-0.58,0.03],"dispersion_low":[0.13,0.05,0.22],"dispersion_mid":[0.05,-0.07,0.2],"double_cost_delta":[-0.02,-0.03,-0.02],"excess_cagr_band":[-0.05,0,-0.15,0.1],"excess_dd_duration_frac":[0.85,0.25,0.9],"excess_gross_sharpe":[0,-0.7,0.6],"excess_max_dd":[0.46,0.23,0.72],"excess_sharpe":[-0.2,-0.9,0.4],"halt_fraction":[0,0,0],"holding_hhi":[0.25,0.24,0.26],"holding_p25":[12,11,14],"holding_p50":[29,23,34],"holding_p75":[63,53,74],"limit_rejection":[0,0,0],"momentum_rank":[0.45,0.43,0.47],"monotonicity":[-0.02,-0.05,0.01],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.02],"rank_ic_10":[0.02,-0.01,0.04],"rank_ic_20":[0.03,0,0.05],"rank_ic_5":[0.01,0,0.03],"rank_ic_60":[0.05,0.01,0.09],"slippage":[0.0001,0.0001,0.0001],"t1_retention":[0,0,0],"top5_weight":[0.84,0.8,0.88],"turnover":[8.69,7.56,10.34],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.85,0.9],"underwater_6_20":[0,0,0.1],"volatility_high":[-0.05,-0.29,0.22],"volatility_low":[-0.07,-0.25,0.11],"volatility_mid":[0.02,-0.13,0.13],"volatility_rank":[0.03,0.03,0.04]},"prediction_hit":true}},{"index":2,"trial_id":"908815f709694b0880a9c79aefacd768","feedback":{"metrics":{"breadth_high":[-2.06,-2.32,-1.76],"breadth_low":[1.89,1.64,2.14],"breadth_mid":[0.11,0.01,0.19],"cluster_hhi":[0.53,0.49,0.59],"commission_tax":[0,0,0],"delay_delta":[0,-0.04,0.02],"dispersion_high":[-0.25,-0.54,-0.01],"dispersion_low":[0.21,0.12,0.31],"dispersion_mid":[0.08,-0.06,0.22],"double_cost_delta":[-0.02,-0.02,-0.02],"excess_cagr_band":[-0.05,0,-0.15,0.1],"excess_dd_duration_frac":[0.75,0.2,0.9],"excess_gross_sharpe":[0.2,-0.5,0.8],"excess_max_dd":[0.42,0.18,0.62],"excess_sharpe":[0.1,-0.6,0.7],"halt_fraction":[0,0,0],"holding_hhi":[0.26,0.25,0.28],"holding_p25":[15,13,18],"holding_p50":[37,32,41],"holding_p75":[74,65,91],"limit_rejection":[0,0,0],"momentum_rank":[0.47,0.44,0.5],"monotonicity":[-0.02,-0.05,0.01],"neighbor_delta":[0,0,0],"rank_ic_1":[0,0,0.01],"rank_ic_10":[0,-0.02,0.02],"rank_ic_20":[0.01,-0.02,0.04],"rank_ic_5":[0,-0.01,0.02],"rank_ic_60":[0.02,-0.01,0.06],"slippage":[0.0001,0.0001,0.0001],"t1_retention":[0,0,0],"top5_weight":[0.85,0.81,0.9],"turnover":[7.3,6.17,8.51],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.8,0.9],"underwater_6_20":[0.05,0,0.1],"volatility_high":[-0.09,-0.34,0.07],"volatility_low":[0.06,-0.12,0.23],"volatility_mid":[0.08,-0.05,0.23],"volatility_rank":[0.16,0.12,0.2]},"prediction_hit":true}},{"index":3,"trial_id":"2a49c487836844b09fef425169038624","feedback":{"metrics":{"breadth_high":[-1.93,-2.15,-1.63],"breadth_low":[1.78,1.57,1.95],"breadth_mid":[0.09,0.02,0.18],"cluster_hhi":[0.5,0.46,0.55],"commission_tax":[0,0,0],"delay_delta":[0,-0.01,0.02],"dispersion_high":[-0.27,-0.51,0.04],"dispersion_low":[0.2,0.11,0.29],"dispersion_mid":[0.11,-0.01,0.25],"double_cost_delta":[-0.02,-0.03,-0.02],"excess_cagr_band":[0,0.05,-0.15,0.15],"excess_dd_duration_frac":[0.75,0.15,0.9],"excess_gross_sharpe":[0.3,-0.5,1.1],"excess_max_dd":[0.29,0.18,0.58],"excess_sharpe":[0.1,-0.7,0.9],"halt_fraction":[0,0,0],"holding_hhi":[0.27,0.25,0.28],"holding_p25":[12,10,13],"holding_p50":[26,20,32],"holding_p75":[58,47,71],"limit_rejection":[0,0,0],"momentum_rank":[0.48,0.46,0.5],"monotonicity":[0.04,0,0.08],"neighbor_delta":[0,0,0],"rank_ic_1":[0,0,0.01],"rank_ic_10":[0,-0.02,0.02],"rank_ic_20":[0,-0.02,0.02],"rank_ic_5":[0,-0.01,0.01],"rank_ic_60":[-0.01,-0.04,0.02],"slippage":[0.0001,0.0001,0.0001],"t1_retention":[0,0,0],"top5_weight":[0.88,0.83,0.91],"turnover":[9.97,8.62,11.33],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.8,0.9],"underwater_6_20":[0.05,0,0.1],"volatility_high":[-0.07,-0.28,0.14],"volatility_low":[0.01,-0.15,0.22],"volatility_mid":[0.09,-0.04,0.24],"volatility_rank":[0.15,0.12,0.18]},"prediction_hit":true}},{"index":4,"trial_id":"a27a5c7e58ad43d8ba36bd9075d46727","feedback":{"metrics":{"breadth_high":[-2.25,-2.5,-2.01],"breadth_low":[2.15,1.96,2.34],"breadth_mid":[0.07,-0.01,0.15],"cluster_hhi":[0.53,0.48,0.58],"commission_tax":[0,0,0],"delay_delta":[0,-0.02,0.01],"dispersion_high":[-0.19,-0.49,0.12],"dispersion_low":[0.2,0.12,0.29],"dispersion_mid":[0.08,-0.05,0.19],"double_cost_delta":[-0.02,-0.03,-0.02],"excess_cagr_band":[0,0.05,-0.1,0.15],"excess_dd_duration_frac":[0.7,0.15,0.9],"excess_gross_sharpe":[0.3,-0.3,1],"excess_max_dd":[0.3,0.17,0.58],"excess_sharpe":[0.2,-0.5,0.8],"halt_fraction":[0,0,0],"holding_hhi":[0.26,0.25,0.28],"holding_p25":[12,10,14],"holding_p50":[25,20,32],"holding_p75":[53,45,61],"limit_rejection":[0,0,0],"momentum_rank":[0.48,0.45,0.5],"monotonicity":[-0.01,-0.04,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.02],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.02,-0.01,0.04],"rank_ic_5":[0.01,-0.01,0.02],"rank_ic_60":[0.04,0,0.08],"slippage":[0.0001,0.0001,0.0001],"t1_retention":[0,0,0],"top5_weight":[0.87,0.83,0.9],"turnover":[9.91,8.31,11.34],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.8,0.9],"underwater_6_20":[0.05,0,0.1],"volatility_high":[-0.03,-0.29,0.2],"volatility_low":[0.01,-0.16,0.17],"volatility_mid":[0.09,-0.06,0.23],"volatility_rank":[0.1,0.08,0.12]},"prediction_hit":true}}]}
```

### V1 wave 4 receipt

Request campaign_id: `r105c-etf1878-smooth`; vault: `V1`; ordered definitions: P, Q, R.

```json
{"results":[{"index":0,"trial_id":"324145d9347c4c958100a72e5305c22c","feedback":{"metrics":{"breadth_high":[-2.17,-2.4,-1.97],"breadth_low":[2.07,1.87,2.24],"breadth_mid":[0.09,0,0.19],"cluster_hhi":[0.51,0.47,0.55],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.01,0.02],"dispersion_high":[-0.2,-0.54,0.08],"dispersion_low":[0.22,0.12,0.31],"dispersion_mid":[0.09,-0.07,0.25],"double_cost_delta":[-0.02,-0.02,-0.02],"excess_cagr_band":[0,0.05,-0.1,0.15],"excess_dd_duration_frac":[0.7,0.2,0.9],"excess_gross_sharpe":[0.3,-0.4,0.9],"excess_max_dd":[0.35,0.19,0.61],"excess_sharpe":[0.2,-0.5,0.8],"halt_fraction":[0,0,0],"holding_hhi":[0.26,0.25,0.28],"holding_p25":[13,11,15],"holding_p50":[30,24,35],"holding_p75":[61,54,72],"limit_rejection":[0,0,0],"momentum_rank":[0.47,0.44,0.5],"monotonicity":[-0.01,-0.03,0.02],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.01],"rank_ic_10":[0.01,-0.02,0.03],"rank_ic_20":[0.01,-0.02,0.04],"rank_ic_5":[0,-0.01,0.02],"rank_ic_60":[0.02,-0.01,0.06],"slippage":[0.0001,0.0001,0.0001],"t1_retention":[0,0,0],"top5_weight":[0.85,0.8,0.9],"turnover":[8.61,7.26,10.01],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.8,0.9],"underwater_6_20":[0.05,0,0.1],"volatility_high":[-0.05,-0.29,0.13],"volatility_low":[0.03,-0.13,0.23],"volatility_mid":[0.11,-0.04,0.25],"volatility_rank":[0.12,0.09,0.15]},"prediction_hit":true}},{"index":1,"trial_id":"56d4703b7e9b445fab8c0b52884ca6ff","feedback":{"metrics":{"breadth_high":[-1.55,-1.79,-1.29],"breadth_low":[1.44,1.18,1.67],"breadth_mid":[0.09,-0.05,0.25],"cluster_hhi":[0.62,0.58,0.67],"commission_tax":[0,0,0],"delay_delta":[0,-0.02,0.02],"dispersion_high":[-0.28,-0.56,-0.08],"dispersion_low":[0.19,0.09,0.32],"dispersion_mid":[0.16,-0.01,0.3],"double_cost_delta":[-0.04,-0.04,-0.03],"excess_cagr_band":[0,0.05,-0.1,0.1],"excess_dd_duration_frac":[0.75,0.2,0.9],"excess_gross_sharpe":[0.4,-0.3,1],"excess_max_dd":[0.26,0.18,0.59],"excess_sharpe":[0.1,-0.6,0.7],"halt_fraction":[0,0,0],"holding_hhi":[0.3,0.29,0.32],"holding_p25":[9,8,10],"holding_p50":[17,16,19],"holding_p75":[35,28,38],"limit_rejection":[0,0,0],"momentum_rank":[0.49,0.47,0.51],"monotonicity":[0.01,-0.04,0.05],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.02],"rank_ic_10":[0.02,0,0.04],"rank_ic_20":[0.03,0,0.06],"rank_ic_5":[0.01,0,0.03],"rank_ic_60":[0.05,0.02,0.09],"slippage":[0.0001,0.0001,0.0002],"t1_retention":[0,0,0],"top5_weight":[0.93,0.9,0.97],"turnover":[14.17,12.69,15.49],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.8,0.9],"underwater_6_20":[0.05,0,0.1],"volatility_high":[0,-0.19,0.15],"volatility_low":[0.1,-0.07,0.32],"volatility_mid":[-0.01,-0.16,0.11],"volatility_rank":[0.27,0.24,0.3]},"prediction_hit":true}},{"index":2,"trial_id":"cf2084ed72954dc1972af8aad3483331","feedback":{"metrics":{"breadth_high":[-2.09,-2.35,-1.82],"breadth_low":[2.04,1.83,2.24],"breadth_mid":[0.08,-0.03,0.19],"cluster_hhi":[0.55,0.5,0.59],"commission_tax":[0,0,0],"delay_delta":[-0.01,-0.03,0.01],"dispersion_high":[-0.18,-0.54,0.08],"dispersion_low":[0.23,0.12,0.34],"dispersion_mid":[0.1,-0.03,0.22],"double_cost_delta":[-0.03,-0.03,-0.03],"excess_cagr_band":[0,0.05,-0.1,0.2],"excess_dd_duration_frac":[0.45,0.2,0.9],"excess_gross_sharpe":[0.5,-0.2,1.2],"excess_max_dd":[0.21,0.16,0.56],"excess_sharpe":[0.3,-0.5,1],"halt_fraction":[0,0,0],"holding_hhi":[0.28,0.26,0.29],"holding_p25":[10,9,11],"holding_p50":[19,17,22],"holding_p75":[41,35,47],"limit_rejection":[0,0,0],"momentum_rank":[0.48,0.46,0.51],"monotonicity":[-0.01,-0.05,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.01],"rank_ic_10":[0,-0.02,0.02],"rank_ic_20":[0.01,-0.02,0.03],"rank_ic_5":[0,-0.01,0.01],"rank_ic_60":[0.02,-0.01,0.05],"slippage":[0.0001,0.0001,0.0001],"t1_retention":[0,0,0],"top5_weight":[0.88,0.84,0.92],"turnover":[12.02,10.52,13.7],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.75,0.9],"underwater_6_20":[0.05,0,0.15],"volatility_high":[-0.02,-0.27,0.19],"volatility_low":[0.07,-0.09,0.29],"volatility_mid":[0.09,-0.05,0.24],"volatility_rank":[0.13,0.11,0.16]},"prediction_hit":true}}]}
```

### V2 initial batch receipt

Request campaign_id: `r105c-etf1878-smooth`; vault: `V2`; ordered definitions: R, O, P, H, N.

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "fbc447499823474eae2975507cd3c82e",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "index": 1,
      "trial_id": "451a19aea53c4ea89ec68f53474eba9f",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "index": 2,
      "trial_id": "3078baa042ed410c9fb9966c13023d40",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "index": 3,
      "trial_id": "4c55cf75e98a40e8a48c6a1128cb63b2",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "index": 4,
      "trial_id": "93d246e0b9d54a52a15362fb83df5127",
      "feedback": {
        "threshold": "pass"
      }
    }
  ]
}
```

### V2 precommitted follow-up receipt

Request campaign_id: `r105c-etf1878-smooth`; vault: `V2`; ordered definition: Q.

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "553e011156f24225a6795bacda4166eb",
      "feedback": {
        "threshold": "fail"
      }
    }
  ]
}
```

### Local in-memory checks

- Eighteen V1 candidate objects present; eighteen unique `(signal_code, construction)` serialized pairs.
- Every signal had the required final `fillna` wrapper and final `-999.0` sentinel.
- All six V2 request objects compared equal to their V1 originals using exact serialized-object equality, including the complete signal, construction, hypothesis and regime_prediction.
- V2 selection was stored before the first V2 request, with the sixth submission already fixed.
- Finalists were filtered by exact match and threshold pass, then retained in the frozen V1 ranking.

No source or hidden data was read to perform these checks.

