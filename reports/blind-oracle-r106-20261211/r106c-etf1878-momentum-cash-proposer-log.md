# Blind proposer log: r106c-etf1878-momentum-cash

## Scope and constraints

Work performed strictly through blind-r106c oracle calls plus this report write. No repository/source/history/environment reads, identity/date inference, category exclusions, sibling results, delegation, V3, sealing or real-account calculations. Universe is the existing anonymous full universe. Focus is relative winner selection with momentum and persistent participation, distinct from a small-universe market-state allocation track. No dominant negative volatility_rank driver is used. Feedback bands measure excess CAGR, not absolute strategy CAGR; V2 is not economic or live qualification.

Initial budget: V1 18, V2 6; C5 534. V0 is uncounted but is not used. At most three finalists. Construction menu: long_only; top_k 1/2/3; weight_cap .5/1; volatility_target .5/1; rebalance_step 5/10/20; cash_gate off/positive_score. positive_score filters before ranking; unused seats retain original top_k denominator and stay cash. Empty scheduled targets are sell instructions subject to execution constraints; Base remains independent. Missing final scores are -999.0. An off gate does not itself exclude that sentinel.

Schema features: amount_ratio_5_20, breadth_percentile, can_buy, can_sell, close_pos_in_range, cluster_id, cluster_rel_return_rank, dispersion_percentile, drawdown_20_rank, drawdown_60_rank, gap_return_rank, halted, intraday_range_rank, limit_down_hit, limit_up_hit, return_20_rank, return_60_rank, return_rank, t_plus_1, turnover_rank, vol_ratio_5_20, vol_scaled_return, volatility_percentile, volatility_rank. Allowed regime predictions: volatility:high>low / low>high, dispersion:high>low / low>high, breadth:high>low / low>high. Schema does not expose numeric feature ranges; 0.5 rank thresholds below are explicit formula hypotheses, not inferred percentile calibration. No full-sample normalization is used.

## Wave 1 — V1, five distinct formula hypotheses

Pre-wave design: compare medium-horizon price leadership alone with bounded persistent volume, bounded persistent amount, cluster-relative leadership, and persistent upper-range closes. Hold construction fixed at one winner, full cap/target, step 10, gate off. This establishes interpretable relative-selection differences before spending slots on cash gating and concentration. Predictions are frozen below before feedback. Ordering objective: excess CAGR band lower edge, then excess Sharpe; retain cost/delay robustness and exact V2 pass.

### V1-1: H1_leadership

Hypothesis: Persistent medium-horizon price leadership: 65% return_60_rank plus 35% return_20_rank; score zero is an explicit numerical rank threshold of 0.5, not a claim about calibrated percentiles.

Regime prediction: dispersion:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":10,"cash_gate":"off"}`

```python
def f(X):
    s = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    return fillna(s, -999.0)
```

### V1-2: H2_volume_persistence

Hypothesis: Medium-horizon price leaders with persistent relative volume participation outperform equally strong leaders without participation; rolling volume ratio is bounded so it cannot dominate price leadership.

Regime prediction: breadth:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":10,"cash_gate":"off"}`

```python
def f(X):
    m = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 5) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### V1-3: H3_liquidity_confirmation

Hypothesis: Recent price leaders confirmed by persistent traded-amount expansion have stronger continuation; amount participation contributes a bounded secondary term and the explicit zero keeps weak combined scores distinguishable.

Regime prediction: dispersion:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":10,"cash_gate":"off"}`

```python
def f(X):
    m = 0.4 * X['return_60_rank'] + 0.6 * X['return_20_rank'] - 0.5
    p = minimum(maximum(rolling_mean(X['amount_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.25 * p
    return fillna(s, -999.0)
```

### V1-4: H4_cluster_leadership

Hypothesis: Own-cluster relative leadership adds information to medium-horizon absolute-universe rank leadership; the cluster-relative term is secondary and no anonymous cluster identity is selected.

Regime prediction: dispersion:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":10,"cash_gate":"off"}`

```python
def f(X):
    s = 0.5 * X['return_60_rank'] + 0.3 * X['return_20_rank'] + 0.2 * X['cluster_rel_return_rank'] - 0.5
    return fillna(s, -999.0)
```

### V1-5: H5_breakout_persistence

Hypothesis: Price leaders that persistently close near the upper end of their observed range continue more strongly; smoothed close position confirms momentum without a volatility-rank preference.

Regime prediction: breadth:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":10,"cash_gate":"off"}`

```python
def f(X):
    m = 0.6 * X['return_60_rank'] + 0.4 * X['return_20_rank'] - 0.5
    p = rolling_mean(X['close_pos_in_range'], 5) - 0.5
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

## Wave 1 complete feedback

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "b6151093e3ce463fa320b7bd9d678620",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.09,
            -0.53,
            0.38
          ],
          "breadth_low": [
            -0.4,
            -0.87,
            0.11
          ],
          "breadth_mid": [
            0.11,
            -0.11,
            0.47
          ],
          "cluster_hhi": [
            0.96,
            0.93,
            0.98
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            0.07,
            -0.07,
            0.27
          ],
          "dispersion_high": [
            -0.52,
            -1.25,
            0.11
          ],
          "dispersion_low": [
            0.11,
            -0.08,
            0.31
          ],
          "dispersion_mid": [
            -0.06,
            -0.44,
            0.29
          ],
          "double_cost_delta": [
            -0.09,
            -0.1,
            -0.08
          ],
          "excess_cagr_band": [
            -0.2,
            -0.15,
            -0.35,
            0.15
          ],
          "excess_dd_duration_frac": [
            0.7,
            0.35,
            0.9
          ],
          "excess_gross_sharpe": [
            -0.1,
            -0.9,
            0.8
          ],
          "excess_max_dd": [
            0.81,
            0.46,
            0.95
          ],
          "excess_sharpe": [
            -0.5,
            -1.2,
            0.5
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.96,
            0.93,
            0.98
          ],
          "holding_p25": [
            4,
            3,
            4
          ],
          "holding_p50": [
            7,
            6,
            7
          ],
          "holding_p75": [
            10,
            9,
            12
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.49,
            0.46,
            0.51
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
            -0.01,
            0.01
          ],
          "rank_ic_10": [
            0,
            -0.04,
            0.04
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.04
          ],
          "rank_ic_5": [
            -0.01,
            -0.04,
            0.02
          ],
          "rank_ic_60": [
            -0.01,
            -0.06,
            0.04
          ],
          "slippage": [
            0.0004,
            0.0003,
            0.0004
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.96,
            0.93,
            0.99
          ],
          "turnover": [
            37.7,
            34.77,
            40.37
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
            -0.26,
            -0.75,
            0.33
          ],
          "volatility_low": [
            0.06,
            -0.3,
            0.47
          ],
          "volatility_mid": [
            -0.17,
            -0.49,
            0.16
          ],
          "volatility_rank": [
            0.76,
            0.71,
            0.79
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 1,
      "trial_id": "2df0656bb13f469d8d8dbbf02012afdf",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.13,
            -0.57,
            0.3
          ],
          "breadth_low": [
            -0.05,
            -0.44,
            0.42
          ],
          "breadth_mid": [
            0.22,
            -0.09,
            0.56
          ],
          "cluster_hhi": [
            0.96,
            0.93,
            0.98
          ],
          "commission_tax": [
            0,
            0,
            0.0001
          ],
          "delay_delta": [
            0.03,
            -0.05,
            0.1
          ],
          "dispersion_high": [
            -0.25,
            -0.78,
            0.27
          ],
          "dispersion_low": [
            0.1,
            -0.13,
            0.31
          ],
          "dispersion_mid": [
            0.14,
            -0.13,
            0.45
          ],
          "double_cost_delta": [
            -0.1,
            -0.11,
            -0.1
          ],
          "excess_cagr_band": [
            -0.05,
            0,
            -0.25,
            0.15
          ],
          "excess_dd_duration_frac": [
            0.9,
            0.25,
            0.9
          ],
          "excess_gross_sharpe": [
            0.4,
            -0.3,
            1
          ],
          "excess_max_dd": [
            0.57,
            0.36,
            0.83
          ],
          "excess_sharpe": [
            0,
            -0.7,
            0.6
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.96,
            0.93,
            0.98
          ],
          "holding_p25": [
            3,
            3,
            4
          ],
          "holding_p50": [
            6,
            6,
            7
          ],
          "holding_p75": [
            9,
            9,
            10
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
            0,
            -0.03,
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
            0.02
          ],
          "rank_ic_10": [
            0,
            -0.05,
            0.04
          ],
          "rank_ic_20": [
            -0.01,
            -0.06,
            0.03
          ],
          "rank_ic_5": [
            -0.01,
            -0.04,
            0.02
          ],
          "rank_ic_60": [
            -0.01,
            -0.07,
            0.05
          ],
          "slippage": [
            0.0004,
            0.0004,
            0.0004
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.96,
            0.93,
            0.99
          ],
          "turnover": [
            41.79,
            39.41,
            44.1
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
            -0.07,
            -0.4,
            0.32
          ],
          "volatility_low": [
            0.13,
            -0.24,
            0.48
          ],
          "volatility_mid": [
            -0.01,
            -0.28,
            0.25
          ],
          "volatility_rank": [
            0.74,
            0.69,
            0.78
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 2,
      "trial_id": "93c4072b6d1c4dacbcce2f05480923f8",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.01,
            -0.48,
            0.43
          ],
          "breadth_low": [
            -0.3,
            -0.73,
            0.18
          ],
          "breadth_mid": [
            0.11,
            -0.21,
            0.47
          ],
          "cluster_hhi": [
            0.96,
            0.94,
            0.98
          ],
          "commission_tax": [
            0,
            0,
            0.0001
          ],
          "delay_delta": [
            0.03,
            -0.06,
            0.1
          ],
          "dispersion_high": [
            -0.19,
            -0.63,
            0.24
          ],
          "dispersion_low": [
            0.07,
            -0.11,
            0.34
          ],
          "dispersion_mid": [
            -0.14,
            -0.41,
            0.16
          ],
          "double_cost_delta": [
            -0.1,
            -0.11,
            -0.09
          ],
          "excess_cagr_band": [
            -0.15,
            -0.1,
            -0.3,
            0.1
          ],
          "excess_dd_duration_frac": [
            0.7,
            0.3,
            0.9
          ],
          "excess_gross_sharpe": [
            0.1,
            -0.7,
            0.8
          ],
          "excess_max_dd": [
            0.74,
            0.46,
            0.92
          ],
          "excess_sharpe": [
            -0.3,
            -1.1,
            0.4
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.96,
            0.94,
            0.98
          ],
          "holding_p25": [
            4,
            3,
            4
          ],
          "holding_p50": [
            7,
            6,
            7
          ],
          "holding_p75": [
            10,
            9,
            11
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
            0,
            -0.03,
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
            0,
            -0.03,
            0.04
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.04
          ],
          "rank_ic_5": [
            0,
            -0.03,
            0.02
          ],
          "rank_ic_60": [
            0,
            -0.05,
            0.03
          ],
          "slippage": [
            0.0004,
            0.0004,
            0.0004
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.97,
            0.94,
            0.99
          ],
          "turnover": [
            39.01,
            35.65,
            42.62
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
            0.03,
            -0.42,
            0.34
          ],
          "volatility_low": [
            -0.24,
            -0.52,
            0.07
          ],
          "volatility_mid": [
            -0.07,
            -0.29,
            0.26
          ],
          "volatility_rank": [
            0.74,
            0.7,
            0.79
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 3,
      "trial_id": "ca96cb7a2ad546859eb14ff2bd9b3502",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -2.33,
            -2.56,
            -2.08
          ],
          "breadth_low": [
            2.03,
            1.75,
            2.31
          ],
          "breadth_mid": [
            0.11,
            0.01,
            0.25
          ],
          "cluster_hhi": [
            0.97,
            0.97,
            0.98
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
            -0.25,
            -0.64,
            0.01
          ],
          "dispersion_low": [
            0.13,
            0,
            0.25
          ],
          "dispersion_mid": [
            -0.03,
            -0.18,
            0.16
          ],
          "double_cost_delta": [
            -0.02,
            -0.03,
            0
          ],
          "excess_cagr_band": [
            -0.1,
            -0.05,
            -0.2,
            0.1
          ],
          "excess_dd_duration_frac": [
            0.9,
            0.3,
            0.9
          ],
          "excess_gross_sharpe": [
            -0.2,
            -1,
            0.6
          ],
          "excess_max_dd": [
            0.43,
            0.25,
            0.78
          ],
          "excess_sharpe": [
            -0.3,
            -1.1,
            0.5
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.97,
            0.97,
            0.98
          ],
          "holding_p25": [
            6,
            6,
            7
          ],
          "holding_p50": [
            25,
            18,
            103
          ],
          "holding_p75": [
            120,
            120,
            120
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.04,
            0.02,
            0.08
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
            -0.01,
            -0.03,
            0
          ],
          "rank_ic_10": [
            -0.01,
            -0.04,
            0.03
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.03
          ],
          "rank_ic_5": [
            -0.01,
            -0.04,
            0.02
          ],
          "rank_ic_60": [
            -0.01,
            -0.05,
            0.04
          ],
          "slippage": [
            0,
            0,
            0.0001
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            1,
            1,
            1
          ],
          "turnover": [
            3.33,
            1.19,
            5.78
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
            -0.16,
            -0.42,
            0.11
          ],
          "volatility_low": [
            -0.02,
            -0.2,
            0.15
          ],
          "volatility_mid": [
            0.05,
            -0.12,
            0.23
          ],
          "volatility_rank": [
            0.07,
            0.03,
            0.12
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 4,
      "trial_id": "8f0a3e2d62344556bb22aa07df81ea22",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.08,
            -0.63,
            0.58
          ],
          "breadth_low": [
            -0.42,
            -0.9,
            0
          ],
          "breadth_mid": [
            0.21,
            -0.24,
            0.67
          ],
          "cluster_hhi": [
            0.97,
            0.95,
            0.99
          ],
          "commission_tax": [
            0,
            0,
            0.0001
          ],
          "delay_delta": [
            0.08,
            -0.07,
            0.23
          ],
          "dispersion_high": [
            -0.56,
            -1.17,
            -0.05
          ],
          "dispersion_low": [
            0.1,
            -0.15,
            0.33
          ],
          "dispersion_mid": [
            0.05,
            -0.3,
            0.41
          ],
          "double_cost_delta": [
            -0.1,
            -0.11,
            -0.09
          ],
          "excess_cagr_band": [
            -0.2,
            -0.15,
            -0.4,
            0.05
          ],
          "excess_dd_duration_frac": [
            0.9,
            0.3,
            0.9
          ],
          "excess_gross_sharpe": [
            0,
            -0.8,
            0.6
          ],
          "excess_max_dd": [
            0.78,
            0.47,
            0.96
          ],
          "excess_sharpe": [
            -0.4,
            -1.2,
            0.3
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.97,
            0.95,
            0.99
          ],
          "holding_p25": [
            4,
            3,
            4
          ],
          "holding_p50": [
            7,
            6,
            7
          ],
          "holding_p75": [
            10,
            9,
            10
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.5,
            0.48,
            0.52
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
            0,
            -0.01,
            0.01
          ],
          "rank_ic_10": [
            0,
            -0.04,
            0.03
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.03
          ],
          "rank_ic_5": [
            -0.01,
            -0.03,
            0.02
          ],
          "rank_ic_60": [
            -0.01,
            -0.06,
            0.03
          ],
          "slippage": [
            0.0004,
            0.0004,
            0.0004
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            0.99
          ],
          "turnover": [
            40.19,
            37.65,
            42.93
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
            -0.37,
            -0.98,
            0.11
          ],
          "volatility_low": [
            0.32,
            -0.04,
            0.69
          ],
          "volatility_mid": [
            -0.19,
            -0.48,
            0.12
          ],
          "volatility_rank": [
            0.73,
            0.7,
            0.77
          ]
        },
        "prediction_hit": true
      }
    }
  ]
}
```

## Wave 2 — V1, two gate pairs and three further mechanisms

Pre-wave evidence: H2 has the best reported excess_cagr_band [-0.05,0.0,-0.25,0.15] and excess_sharpe [0.0,-0.7,0.6]. All five point bands have negative lower edges. H4 has lower turnover but does not support the hypothesized relative-leadership improvement. No identities or asset categories are inferred from diagnostics. Frozen follow-up: exact score pairs for H1/H2 with positive_score; signed-return eligibility; joint volume/amount persistence; smoothed price leadership. H8 combines a distinct smoothing mechanism with step20, so any difference is not attributable solely to smoothing. Predictions on paired formulas are retained exactly. No economic pass is claimed from these feedbacks.

### V1-6: H1_positive_score

Hypothesis: Persistent medium-horizon price leadership: 65% return_60_rank plus 35% return_20_rank; score zero is an explicit numerical rank threshold of 0.5, not a claim about calibrated percentiles.

Regime prediction: dispersion:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":10,"cash_gate":"positive_score"}`

```python
def f(X):
    s = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    return fillna(s, -999.0)
```

### V1-7: H2_positive_score

Hypothesis: Medium-horizon price leaders with persistent relative volume participation outperform equally strong leaders without participation; rolling volume ratio is bounded so it cannot dominate price leadership.

Regime prediction: breadth:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":10,"cash_gate":"positive_score"}`

```python
def f(X):
    m = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 5) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### V1-8: H6_signed_momentum

Hypothesis: Positive signed vol_scaled_return defines economic eligibility while medium-horizon rank leadership scales conviction; the signed return zero determines the cash threshold and no volatility_rank penalty is used.

Regime prediction: breadth:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":10,"cash_gate":"positive_score"}`

```python
def f(X):
    p = 0.5 + 0.3 * X['return_60_rank'] + 0.2 * X['return_20_rank']
    s = rolling_mean(X['vol_scaled_return'], 5) * p
    return fillna(s, -999.0)
```

### V1-9: H7_consensus_participation

Hypothesis: Both volume and traded-amount persistence must confirm price leadership; taking the smaller bounded participation signal avoids rewarding an isolated participation spike and preserves an explicit combined-score zero.

Regime prediction: breadth:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":10,"cash_gate":"positive_score"}`

```python
def f(X):
    m = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    v = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 5) - 1.0, -0.5), 0.5)
    a = minimum(maximum(rolling_mean(X['amount_ratio_5_20'], 5) - 1.0, -0.5), 0.5)
    s = m + 0.3 * minimum(v, a)
    return fillna(s, -999.0)
```

### V1-10: H8_smoothed_leadership

Hypothesis: Persistent rank leadership rather than a single observation, confirmed by bounded persistent volume, reduces transient winner switching; step 20 is a construction choice within this persistence hypothesis.

Regime prediction: dispersion:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":20,"cash_gate":"off"}`

```python
def f(X):
    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```


## Wave 2 complete feedback

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "20b287d57b334223bf749b0461b4e693",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.09,
            -0.71,
            0.42
          ],
          "breadth_low": [
            -0.4,
            -1.07,
            0.1
          ],
          "breadth_mid": [
            0.11,
            -0.28,
            0.51
          ],
          "cluster_hhi": [
            0.96,
            0.93,
            0.99
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            0.07,
            -0.06,
            0.27
          ],
          "dispersion_high": [
            -0.52,
            -1.18,
            0.17
          ],
          "dispersion_low": [
            0.11,
            -0.12,
            0.33
          ],
          "dispersion_mid": [
            -0.06,
            -0.36,
            0.27
          ],
          "double_cost_delta": [
            -0.09,
            -0.1,
            -0.08
          ],
          "excess_cagr_band": [
            -0.2,
            -0.15,
            -0.4,
            0.1
          ],
          "excess_dd_duration_frac": [
            0.7,
            0.4,
            0.9
          ],
          "excess_gross_sharpe": [
            -0.1,
            -0.9,
            0.7
          ],
          "excess_max_dd": [
            0.81,
            0.45,
            0.96
          ],
          "excess_sharpe": [
            -0.5,
            -1.3,
            0.3
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.96,
            0.93,
            0.99
          ],
          "holding_p25": [
            4,
            3,
            4
          ],
          "holding_p50": [
            7,
            6,
            7
          ],
          "holding_p75": [
            10,
            9,
            12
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
            -0.01,
            0.02
          ],
          "rank_ic_10": [
            0,
            -0.04,
            0.03
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.03
          ],
          "rank_ic_5": [
            -0.01,
            -0.04,
            0.02
          ],
          "rank_ic_60": [
            -0.01,
            -0.06,
            0.04
          ],
          "slippage": [
            0.0004,
            0.0003,
            0.0004
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.96,
            0.93,
            0.99
          ],
          "turnover": [
            37.7,
            34.28,
            40.77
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
            -0.26,
            -0.79,
            0.19
          ],
          "volatility_low": [
            0.06,
            -0.39,
            0.47
          ],
          "volatility_mid": [
            -0.17,
            -0.54,
            0.13
          ],
          "volatility_rank": [
            0.76,
            0.7,
            0.79
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 1,
      "trial_id": "648c4dd0e1c94c34aa5f27f1dbca8980",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.13,
            -0.6,
            0.26
          ],
          "breadth_low": [
            -0.05,
            -0.44,
            0.39
          ],
          "breadth_mid": [
            0.22,
            -0.07,
            0.54
          ],
          "cluster_hhi": [
            0.96,
            0.92,
            0.98
          ],
          "commission_tax": [
            0,
            0,
            0.0001
          ],
          "delay_delta": [
            0.03,
            -0.06,
            0.11
          ],
          "dispersion_high": [
            -0.25,
            -0.72,
            0.29
          ],
          "dispersion_low": [
            0.1,
            -0.09,
            0.31
          ],
          "dispersion_mid": [
            0.14,
            -0.16,
            0.43
          ],
          "double_cost_delta": [
            -0.1,
            -0.11,
            -0.1
          ],
          "excess_cagr_band": [
            -0.05,
            0,
            -0.2,
            0.2
          ],
          "excess_dd_duration_frac": [
            0.9,
            0.25,
            0.9
          ],
          "excess_gross_sharpe": [
            0.4,
            -0.2,
            1.1
          ],
          "excess_max_dd": [
            0.57,
            0.35,
            0.82
          ],
          "excess_sharpe": [
            0,
            -0.6,
            0.7
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.96,
            0.92,
            0.98
          ],
          "holding_p25": [
            3,
            3,
            4
          ],
          "holding_p50": [
            6,
            6,
            7
          ],
          "holding_p75": [
            9,
            9,
            10
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.5,
            0.47,
            0.51
          ],
          "monotonicity": [
            0,
            -0.03,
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
            0.02
          ],
          "rank_ic_10": [
            0,
            -0.03,
            0.03
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.02
          ],
          "rank_ic_5": [
            -0.01,
            -0.03,
            0.02
          ],
          "rank_ic_60": [
            -0.01,
            -0.06,
            0.03
          ],
          "slippage": [
            0.0004,
            0.0004,
            0.0004
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.96,
            0.92,
            0.98
          ],
          "turnover": [
            41.79,
            38.7,
            44.79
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
            -0.07,
            -0.43,
            0.36
          ],
          "volatility_low": [
            0.13,
            -0.26,
            0.47
          ],
          "volatility_mid": [
            -0.01,
            -0.32,
            0.29
          ],
          "volatility_rank": [
            0.74,
            0.68,
            0.78
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 2,
      "trial_id": "1678db386d6f41c489b94c534270e15d",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -1.4,
            -1.73,
            -1.06
          ],
          "breadth_low": [
            0.78,
            0.34,
            1.13
          ],
          "breadth_mid": [
            0.04,
            -0.23,
            0.44
          ],
          "cluster_hhi": [
            0.9,
            0.88,
            0.93
          ],
          "commission_tax": [
            0.0001,
            0.0001,
            0.0001
          ],
          "delay_delta": [
            0.13,
            -0.01,
            0.3
          ],
          "dispersion_high": [
            -0.4,
            -0.94,
            0.12
          ],
          "dispersion_low": [
            -0.1,
            -0.23,
            0.05
          ],
          "dispersion_mid": [
            -0.1,
            -0.31,
            0.14
          ],
          "double_cost_delta": [
            -0.1,
            -0.11,
            -0.1
          ],
          "excess_cagr_band": [
            -0.2,
            -0.15,
            -0.4,
            0
          ],
          "excess_dd_duration_frac": [
            0.9,
            0.5,
            0.9
          ],
          "excess_gross_sharpe": [
            -0.2,
            -1.1,
            0.5
          ],
          "excess_max_dd": [
            0.81,
            0.5,
            0.96
          ],
          "excess_sharpe": [
            -0.7,
            -1.6,
            0
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.9,
            0.88,
            0.93
          ],
          "holding_p25": [
            3,
            3,
            3
          ],
          "holding_p50": [
            6,
            6,
            6
          ],
          "holding_p75": [
            9,
            8,
            9
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.49,
            0.47,
            0.5
          ],
          "monotonicity": [
            -0.03,
            -0.08,
            0.01
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            -0.03,
            -0.04,
            -0.01
          ],
          "rank_ic_10": [
            0,
            -0.02,
            0.02
          ],
          "rank_ic_20": [
            0,
            -0.02,
            0.03
          ],
          "rank_ic_5": [
            -0.02,
            -0.04,
            0
          ],
          "rank_ic_60": [
            0,
            -0.04,
            0.02
          ],
          "slippage": [
            0.0004,
            0.0004,
            0.0005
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
            44.19,
            42.3,
            46.09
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
            -0.35,
            -0.75,
            -0.03
          ],
          "volatility_low": [
            -0.21,
            -0.56,
            0.13
          ],
          "volatility_mid": [
            -0.02,
            -0.32,
            0.23
          ],
          "volatility_rank": [
            0.42,
            0.38,
            0.48
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 3,
      "trial_id": "06e1876a4afe41008a69333e9c8f3676",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.24,
            -0.75,
            0.29
          ],
          "breadth_low": [
            -0.19,
            -0.63,
            0.21
          ],
          "breadth_mid": [
            0.05,
            -0.34,
            0.33
          ],
          "cluster_hhi": [
            0.95,
            0.92,
            0.97
          ],
          "commission_tax": [
            0,
            0,
            0.0001
          ],
          "delay_delta": [
            0.03,
            -0.05,
            0.12
          ],
          "dispersion_high": [
            -0.4,
            -0.82,
            0.05
          ],
          "dispersion_low": [
            0.01,
            -0.16,
            0.2
          ],
          "dispersion_mid": [
            -0.06,
            -0.37,
            0.24
          ],
          "double_cost_delta": [
            -0.1,
            -0.11,
            -0.1
          ],
          "excess_cagr_band": [
            -0.2,
            -0.15,
            -0.35,
            0.05
          ],
          "excess_dd_duration_frac": [
            0.8,
            0.45,
            0.9
          ],
          "excess_gross_sharpe": [
            -0.1,
            -0.9,
            0.6
          ],
          "excess_max_dd": [
            0.77,
            0.48,
            0.93
          ],
          "excess_sharpe": [
            -0.5,
            -1.3,
            0.2
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.95,
            0.92,
            0.97
          ],
          "holding_p25": [
            3,
            3,
            4
          ],
          "holding_p50": [
            6,
            6,
            7
          ],
          "holding_p75": [
            9,
            9,
            10
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.49,
            0.47,
            0.5
          ],
          "monotonicity": [
            0,
            -0.03,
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
            0.02
          ],
          "rank_ic_10": [
            0,
            -0.04,
            0.03
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.03
          ],
          "rank_ic_5": [
            -0.01,
            -0.03,
            0.02
          ],
          "rank_ic_60": [
            -0.01,
            -0.06,
            0.03
          ],
          "slippage": [
            0.0004,
            0.0004,
            0.0004
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.96,
            0.93,
            0.98
          ],
          "turnover": [
            41.7,
            38.49,
            44.31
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
            -0.18,
            -0.49,
            0.16
          ],
          "volatility_low": [
            -0.01,
            -0.4,
            0.31
          ],
          "volatility_mid": [
            -0.19,
            -0.5,
            0.11
          ],
          "volatility_rank": [
            0.72,
            0.68,
            0.77
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 4,
      "trial_id": "6a6e879f5fe9431bba80772ffcee71ac",
      "feedback": {
        "metrics": {
          "breadth_high": [
            0.05,
            -0.47,
            0.48
          ],
          "breadth_low": [
            -0.06,
            -0.52,
            0.44
          ],
          "breadth_mid": [
            0.24,
            -0.12,
            0.56
          ],
          "cluster_hhi": [
            0.96,
            0.92,
            0.98
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.04,
            -0.12,
            0.03
          ],
          "dispersion_high": [
            -0.21,
            -0.61,
            0.25
          ],
          "dispersion_low": [
            0.28,
            0.07,
            0.49
          ],
          "dispersion_mid": [
            0.11,
            -0.24,
            0.35
          ],
          "double_cost_delta": [
            -0.06,
            -0.06,
            -0.05
          ],
          "excess_cagr_band": [
            0,
            0.05,
            -0.15,
            0.25
          ],
          "excess_dd_duration_frac": [
            0.45,
            0.2,
            0.9
          ],
          "excess_gross_sharpe": [
            0.5,
            -0.1,
            1
          ],
          "excess_max_dd": [
            0.5,
            0.31,
            0.71
          ],
          "excess_sharpe": [
            0.2,
            -0.3,
            0.8
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.96,
            0.92,
            0.98
          ],
          "holding_p25": [
            6,
            6,
            6
          ],
          "holding_p50": [
            11,
            11,
            12
          ],
          "holding_p75": [
            17,
            16,
            18
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.5,
            0.47,
            0.51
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
            0.01,
            0,
            0.02
          ],
          "rank_ic_10": [
            0,
            -0.03,
            0.03
          ],
          "rank_ic_20": [
            -0.01,
            -0.04,
            0.03
          ],
          "rank_ic_5": [
            0,
            -0.02,
            0.03
          ],
          "rank_ic_60": [
            0,
            -0.05,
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
            0.96,
            0.93,
            0.99
          ],
          "turnover": [
            22.24,
            20.32,
            24.02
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
            0.1
          ],
          "volatility_high": [
            0.03,
            -0.29,
            0.34
          ],
          "volatility_low": [
            0.38,
            -0.01,
            0.81
          ],
          "volatility_mid": [
            -0.12,
            -0.39,
            0.15
          ],
          "volatility_rank": [
            0.76,
            0.71,
            0.8
          ]
        },
        "prediction_hit": false
      }
    }
  ]
}
```

## Wave 3 — V1, four focused follow-ups

Pre-wave evidence: H8 improves to excess_cagr_band [0.0,0.05,-0.15,0.25], excess_sharpe [0.2,-0.3,0.8], turnover [22.24,20.32,24.02], double_cost_delta [-0.06,-0.06,-0.05], delay_delta [-0.04,-0.12,0.03]. The benefit may reflect both smoothing and step20. Gate pairs H1/H2 preserve the same point band and point Sharpe; uncertainty fields differ, and no exposure inference is made. Signed-momentum H6 and joint-participation H7 did not improve ordering. Freeze an exact H8 gate pair, a two-winner H8 construction variant, an H2 step20 variant to separate cadence from smoothing, and a distinct weakest-horizon persistence mechanism. The two-winner cap .5 matches the intended equal seat size; no asset categories are excluded. The three construction changes are variants, not new formula mechanisms.

### V1-11: H8_positive_score

Hypothesis: Persistent rank leadership rather than a single observation, confirmed by bounded persistent volume, reduces transient winner switching; step 20 is a construction choice within this persistence hypothesis.

Regime prediction: dispersion:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":20,"cash_gate":"positive_score"}`

```python
def f(X):
    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### V1-12: H8_two_winners

Hypothesis: Persistent rank leadership rather than a single observation, confirmed by bounded persistent volume, reduces transient winner switching; step 20 is a construction choice within this persistence hypothesis.

Regime prediction: dispersion:high>low

Construction: `{"mode":"long_only","top_k":2,"weight_cap":0.5,"volatility_target":1,"rebalance_step":20,"cash_gate":"off"}`

```python
def f(X):
    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### V1-13: H2_step20

Hypothesis: Medium-horizon price leaders with persistent relative volume participation outperform equally strong leaders without participation; rolling volume ratio is bounded so it cannot dominate price leadership.

Regime prediction: breadth:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":20,"cash_gate":"off"}`

```python
def f(X):
    m = 0.65 * X['return_60_rank'] + 0.35 * X['return_20_rank'] - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 5) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### V1-14: H9_weakest_horizon_persistence

Hypothesis: A leader must sustain both medium and shorter-horizon rank strength: the weaker smoothed horizon sets leadership and bounded volume persistence provides confirmation; nonpositive combined evidence leaves cash.

Regime prediction: dispersion:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":20,"cash_gate":"positive_score"}`

```python
def f(X):
    m = minimum(rolling_mean(X['return_60_rank'], 20), rolling_mean(X['return_20_rank'], 20)) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```


## Wave 3 complete feedback

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "07561bf9512440e49fe5b1b9257e6012",
      "feedback": {
        "metrics": {
          "breadth_high": [
            0.05,
            -0.37,
            0.49
          ],
          "breadth_low": [
            -0.06,
            -0.49,
            0.41
          ],
          "breadth_mid": [
            0.24,
            -0.06,
            0.68
          ],
          "cluster_hhi": [
            0.96,
            0.91,
            0.98
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.04,
            -0.13,
            0.03
          ],
          "dispersion_high": [
            -0.21,
            -0.65,
            0.2
          ],
          "dispersion_low": [
            0.28,
            0.08,
            0.49
          ],
          "dispersion_mid": [
            0.11,
            -0.25,
            0.41
          ],
          "double_cost_delta": [
            -0.06,
            -0.06,
            -0.05
          ],
          "excess_cagr_band": [
            0,
            0.05,
            -0.15,
            0.25
          ],
          "excess_dd_duration_frac": [
            0.45,
            0.15,
            0.9
          ],
          "excess_gross_sharpe": [
            0.5,
            -0.1,
            1.1
          ],
          "excess_max_dd": [
            0.5,
            0.27,
            0.75
          ],
          "excess_sharpe": [
            0.2,
            -0.3,
            0.9
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.96,
            0.91,
            0.98
          ],
          "holding_p25": [
            6,
            6,
            6
          ],
          "holding_p50": [
            11,
            11,
            12
          ],
          "holding_p75": [
            17,
            16,
            17
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.5,
            0.47,
            0.52
          ],
          "monotonicity": [
            0,
            -0.03,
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
            0,
            -0.04,
            0.03
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.03
          ],
          "rank_ic_5": [
            0,
            -0.03,
            0.02
          ],
          "rank_ic_60": [
            0,
            -0.05,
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
            0.92,
            0.99
          ],
          "turnover": [
            22.24,
            20.77,
            23.54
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
            0.03,
            -0.36,
            0.36
          ],
          "volatility_low": [
            0.38,
            0.06,
            0.77
          ],
          "volatility_mid": [
            -0.12,
            -0.36,
            0.15
          ],
          "volatility_rank": [
            0.76,
            0.7,
            0.8
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 1,
      "trial_id": "f703bd53f57348c4b897bd8fc672f882",
      "feedback": {
        "metrics": {
          "breadth_high": [
            0.05,
            -0.4,
            0.52
          ],
          "breadth_low": [
            -0.17,
            -0.54,
            0.3
          ],
          "breadth_mid": [
            0.09,
            -0.16,
            0.35
          ],
          "cluster_hhi": [
            0.73,
            0.69,
            0.76
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            0,
            -0.05,
            0.04
          ],
          "dispersion_high": [
            -0.15,
            -0.53,
            0.35
          ],
          "dispersion_low": [
            0.17,
            0,
            0.35
          ],
          "dispersion_mid": [
            -0.09,
            -0.31,
            0.17
          ],
          "double_cost_delta": [
            -0.05,
            -0.06,
            -0.05
          ],
          "excess_cagr_band": [
            -0.05,
            0,
            -0.2,
            0.15
          ],
          "excess_dd_duration_frac": [
            0.7,
            0.3,
            0.9
          ],
          "excess_gross_sharpe": [
            0.2,
            -0.4,
            0.8
          ],
          "excess_max_dd": [
            0.53,
            0.3,
            0.76
          ],
          "excess_sharpe": [
            -0.1,
            -0.6,
            0.6
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.48,
            0.47,
            0.49
          ],
          "holding_p25": [
            6,
            6,
            6
          ],
          "holding_p50": [
            11,
            11,
            12
          ],
          "holding_p75": [
            17,
            16,
            18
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
            0,
            -0.03,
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
            0,
            -0.04,
            0.03
          ],
          "rank_ic_20": [
            -0.01,
            -0.07,
            0.04
          ],
          "rank_ic_5": [
            0,
            -0.03,
            0.02
          ],
          "rank_ic_60": [
            0,
            -0.05,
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
            0.97,
            0.94,
            0.99
          ],
          "turnover": [
            22.05,
            20.54,
            23.37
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
            -0.07,
            -0.33,
            0.21
          ],
          "volatility_low": [
            0.21,
            -0.07,
            0.54
          ],
          "volatility_mid": [
            -0.14,
            -0.37,
            0.12
          ],
          "volatility_rank": [
            0.74,
            0.69,
            0.78
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 2,
      "trial_id": "93915c9be50b43a8bcc8ba8e4ec33465",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.36,
            -0.86,
            0.08
          ],
          "breadth_low": [
            0.15,
            -0.26,
            0.61
          ],
          "breadth_mid": [
            0.31,
            0.04,
            0.73
          ],
          "cluster_hhi": [
            0.93,
            0.89,
            0.96
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.11,
            0.05
          ],
          "dispersion_high": [
            -0.04,
            -0.51,
            0.38
          ],
          "dispersion_low": [
            0.2,
            -0.03,
            0.47
          ],
          "dispersion_mid": [
            -0.1,
            -0.41,
            0.23
          ],
          "double_cost_delta": [
            -0.05,
            -0.06,
            -0.05
          ],
          "excess_cagr_band": [
            -0.05,
            0,
            -0.2,
            0.2
          ],
          "excess_dd_duration_frac": [
            0.4,
            0.25,
            0.9
          ],
          "excess_gross_sharpe": [
            0.3,
            -0.3,
            0.9
          ],
          "excess_max_dd": [
            0.38,
            0.29,
            0.79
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
            0.93,
            0.89,
            0.96
          ],
          "holding_p25": [
            6,
            6,
            6
          ],
          "holding_p50": [
            11,
            11,
            12
          ],
          "holding_p75": [
            17,
            16,
            18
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
            0,
            -0.03,
            0.04
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            0,
            -0.01,
            0.02
          ],
          "rank_ic_10": [
            0,
            -0.04,
            0.04
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.03
          ],
          "rank_ic_5": [
            -0.01,
            -0.03,
            0.02
          ],
          "rank_ic_60": [
            -0.01,
            -0.06,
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
            0.94,
            0.9,
            0.97
          ],
          "turnover": [
            21.51,
            19.7,
            23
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
            0.06,
            -0.24,
            0.39
          ],
          "volatility_low": [
            0.11,
            -0.21,
            0.41
          ],
          "volatility_mid": [
            -0.08,
            -0.35,
            0.21
          ],
          "volatility_rank": [
            0.71,
            0.64,
            0.76
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 3,
      "trial_id": "5794d742792c47d7bb08e2da6171be05",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.08,
            -0.61,
            0.41
          ],
          "breadth_low": [
            0.11,
            -0.28,
            0.45
          ],
          "breadth_mid": [
            0.15,
            -0.17,
            0.51
          ],
          "cluster_hhi": [
            0.94,
            0.91,
            0.98
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            0,
            -0.08,
            0.08
          ],
          "dispersion_high": [
            -0.21,
            -0.67,
            0.13
          ],
          "dispersion_low": [
            0.31,
            0.03,
            0.51
          ],
          "dispersion_mid": [
            0.05,
            -0.25,
            0.32
          ],
          "double_cost_delta": [
            -0.05,
            -0.06,
            -0.05
          ],
          "excess_cagr_band": [
            0,
            0.05,
            -0.15,
            0.2
          ],
          "excess_dd_duration_frac": [
            0.7,
            0.2,
            0.9
          ],
          "excess_gross_sharpe": [
            0.4,
            -0.2,
            1
          ],
          "excess_max_dd": [
            0.46,
            0.29,
            0.73
          ],
          "excess_sharpe": [
            0.2,
            -0.4,
            0.7
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.94,
            0.91,
            0.98
          ],
          "holding_p25": [
            6,
            6,
            6
          ],
          "holding_p50": [
            12,
            11,
            12
          ],
          "holding_p75": [
            17,
            16,
            18
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.49,
            0.47,
            0.52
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
            0.03
          ],
          "rank_ic_10": [
            0,
            -0.04,
            0.02
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.03
          ],
          "rank_ic_5": [
            0,
            -0.02,
            0.03
          ],
          "rank_ic_60": [
            0.01,
            -0.03,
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
            0.95,
            0.91,
            0.99
          ],
          "turnover": [
            21.37,
            19.65,
            22.85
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
            -0.06,
            -0.39,
            0.23
          ],
          "volatility_low": [
            0.42,
            0.06,
            0.79
          ],
          "volatility_mid": [
            -0.09,
            -0.37,
            0.14
          ],
          "volatility_rank": [
            0.7,
            0.65,
            0.75
          ]
        },
        "prediction_hit": false
      }
    }
  ]
}
```

## Wave 4 — final four V1 definitions

Pre-wave evidence: H8 positive_score retains point band [0.0,0.05] and point Sharpe 0.2. Its top2 variant worsens point band to [-0.05,0.0], point Sharpe -0.1. H2 step20 retains band [-0.05,0.0] but improves point Sharpe to 0.1 and reduces cost delta magnitude. H9 weakest-horizon persistence reaches [0.0,0.05,-0.15,0.2], point Sharpe 0.2, double_cost_delta [-0.05,-0.06,-0.05], delay_delta [0.0,-0.08,0.08]. Freeze: (1) half-cap H8 as an explicit reserve construction variant; (2) clean H9 gate-off pair; (3) persistent long-horizon leadership with a modest immediate-pullback preference; (4) signed-return eligibility while preserving H8 rank selection. H10 is a new composite formula, not an isolated test of its pullback term. H11 differs from H6: signed return controls eligibility rather than rank intensity. No strong negative volatility_rank term, arbitrary positive gate-negating shift, or anonymous-position targeting is introduced.

V2 selection rule frozen before final V1 feedback: six distinct specs ordered by reported excess_cagr_band first lower edge (element 0), then excess_sharpe point (element 0); ties use less-negative double_cost_delta point, then larger delay_delta point, then earlier submission. The complete arrays remain in the log; neither their point bands nor their wider ranges imply qualification. Six exact definitions will be replayed as 3+3 V2, without edits to code/construction/hypothesis/regime_prediction.

### V1-15: H8_half_cap_cash_reserve

Hypothesis: Persistent rank leadership rather than a single observation, confirmed by bounded persistent volume, reduces transient winner switching; step 20 is a construction choice within this persistence hypothesis.

Regime prediction: dispersion:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":0.5,"volatility_target":1,"rebalance_step":20,"cash_gate":"positive_score"}`

```python
def f(X):
    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### V1-16: H9_gate_off_pair

Hypothesis: A leader must sustain both medium and shorter-horizon rank strength: the weaker smoothed horizon sets leadership and bounded volume persistence provides confirmation; nonpositive combined evidence leaves cash.

Regime prediction: dispersion:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":20,"cash_gate":"off"}`

```python
def f(X):
    m = minimum(rolling_mean(X['return_60_rank'], 20), rolling_mean(X['return_20_rank'], 20)) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = m + 0.2 * p
    return fillna(s, -999.0)
```

### V1-17: H10_long_leadership_pullback

Hypothesis: Persistent long-horizon leadership with volume confirmation can survive a modest short-horizon pullback; a small negative return_rank term avoids buying an immediate jump while long-horizon leadership remains dominant.

Regime prediction: dispersion:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":20,"cash_gate":"positive_score"}`

```python
def f(X):
    m = rolling_mean(X['return_60_rank'], 20) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    r = X['return_rank'] - 0.5
    s = m + 0.2 * p - 0.1 * r
    return fillna(s, -999.0)
```

### V1-18: H11_signed_eligibility_rank_selection

Hypothesis: Smoothed price leadership and persistent volume rank the winners only when their own smoothed signed vol_scaled_return is positive; an ineligible asset receives a negative score, creating an economically interpretable cash state without ranking by low volatility.

Regime prediction: breadth:high>low

Construction: `{"mode":"long_only","top_k":1,"weight_cap":1,"volatility_target":1,"rebalance_step":20,"cash_gate":"positive_score"}`

```python
def f(X):
    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5
    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)
    s = where(rolling_mean(X['vol_scaled_return'], 20) > 0.0, m + 0.2 * p, -1.0)
    return fillna(s, -999.0)
```


## Wave 4 complete feedback

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "bcf3b452d7f146ad9ed69d17269de2ff",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -1.19,
            -1.49,
            -0.89
          ],
          "breadth_low": [
            1.1,
            0.87,
            1.33
          ],
          "breadth_mid": [
            0.14,
            -0.04,
            0.36
          ],
          "cluster_hhi": [
            0.24,
            0.23,
            0.25
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.06,
            0.02
          ],
          "dispersion_high": [
            -0.2,
            -0.47,
            0.07
          ],
          "dispersion_low": [
            0.19,
            0.05,
            0.3
          ],
          "dispersion_mid": [
            0.06,
            -0.08,
            0.26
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
            0.15
          ],
          "excess_dd_duration_frac": [
            0.2,
            0.2,
            0.9
          ],
          "excess_gross_sharpe": [
            0.3,
            -0.2,
            1.1
          ],
          "excess_max_dd": [
            0.33,
            0.16,
            0.58
          ],
          "excess_sharpe": [
            0.2,
            -0.4,
            0.9
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.24,
            0.23,
            0.25
          ],
          "holding_p25": [
            6,
            6,
            6
          ],
          "holding_p50": [
            11,
            11,
            12
          ],
          "holding_p75": [
            17,
            16,
            17
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.25,
            0.24,
            0.26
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
            0.01,
            0,
            0.02
          ],
          "rank_ic_10": [
            0,
            -0.04,
            0.04
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.04
          ],
          "rank_ic_5": [
            0,
            -0.02,
            0.03
          ],
          "rank_ic_60": [
            0,
            -0.03,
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
            0.48,
            0.47,
            0.49
          ],
          "turnover": [
            11.17,
            10.46,
            11.88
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
            -0.17,
            0.19
          ],
          "volatility_low": [
            0.18,
            -0.01,
            0.37
          ],
          "volatility_mid": [
            -0.06,
            -0.2,
            0.1
          ],
          "volatility_rank": [
            0.38,
            0.36,
            0.4
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 1,
      "trial_id": "6f04407797af40d3b8d5f7798d15a658",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.08,
            -0.6,
            0.41
          ],
          "breadth_low": [
            0.11,
            -0.21,
            0.57
          ],
          "breadth_mid": [
            0.15,
            -0.2,
            0.5
          ],
          "cluster_hhi": [
            0.94,
            0.91,
            0.97
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            0,
            -0.09,
            0.06
          ],
          "dispersion_high": [
            -0.21,
            -0.83,
            0.26
          ],
          "dispersion_low": [
            0.31,
            0.07,
            0.57
          ],
          "dispersion_mid": [
            0.05,
            -0.2,
            0.37
          ],
          "double_cost_delta": [
            -0.05,
            -0.06,
            -0.05
          ],
          "excess_cagr_band": [
            0,
            0.05,
            -0.15,
            0.35
          ],
          "excess_dd_duration_frac": [
            0.7,
            0.2,
            0.9
          ],
          "excess_gross_sharpe": [
            0.4,
            -0.1,
            1.3
          ],
          "excess_max_dd": [
            0.46,
            0.25,
            0.73
          ],
          "excess_sharpe": [
            0.2,
            -0.4,
            1.1
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.94,
            0.91,
            0.97
          ],
          "holding_p25": [
            6,
            6,
            7
          ],
          "holding_p50": [
            12,
            11,
            13
          ],
          "holding_p75": [
            17,
            16,
            18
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
            -0.01,
            -0.04,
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
            0.02
          ],
          "rank_ic_10": [
            0,
            -0.03,
            0.03
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.03
          ],
          "rank_ic_5": [
            0,
            -0.02,
            0.02
          ],
          "rank_ic_60": [
            0.01,
            -0.04,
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
            0.95,
            0.91,
            0.98
          ],
          "turnover": [
            21.37,
            19.46,
            22.71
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
            0.1
          ],
          "volatility_high": [
            -0.06,
            -0.44,
            0.34
          ],
          "volatility_low": [
            0.42,
            0.06,
            0.9
          ],
          "volatility_mid": [
            -0.09,
            -0.3,
            0.18
          ],
          "volatility_rank": [
            0.7,
            0.64,
            0.75
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 2,
      "trial_id": "a2b38b1f53374ebd86de9e7e85815b4e",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.03,
            -0.48,
            0.37
          ],
          "breadth_low": [
            -0.38,
            -0.76,
            0.08
          ],
          "breadth_mid": [
            0.15,
            -0.13,
            0.44
          ],
          "cluster_hhi": [
            0.96,
            0.92,
            0.98
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            0,
            -0.08,
            0.08
          ],
          "dispersion_high": [
            -0.61,
            -1.04,
            0
          ],
          "dispersion_low": [
            0.05,
            -0.15,
            0.27
          ],
          "dispersion_mid": [
            0.18,
            -0.16,
            0.47
          ],
          "double_cost_delta": [
            -0.05,
            -0.06,
            -0.05
          ],
          "excess_cagr_band": [
            -0.15,
            -0.1,
            -0.3,
            0.1
          ],
          "excess_dd_duration_frac": [
            0.7,
            0.45,
            0.9
          ],
          "excess_gross_sharpe": [
            -0.2,
            -0.8,
            0.6
          ],
          "excess_max_dd": [
            0.74,
            0.37,
            0.9
          ],
          "excess_sharpe": [
            -0.4,
            -1,
            0.3
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.96,
            0.92,
            0.98
          ],
          "holding_p25": [
            6,
            6,
            6
          ],
          "holding_p50": [
            12,
            11,
            12
          ],
          "holding_p75": [
            17,
            16,
            18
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
            -0.01,
            -0.04,
            0.02
          ],
          "rank_ic_20": [
            -0.01,
            -0.05,
            0.02
          ],
          "rank_ic_5": [
            0,
            -0.03,
            0.02
          ],
          "rank_ic_60": [
            0,
            -0.04,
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
            0.96,
            0.92,
            0.99
          ],
          "turnover": [
            21.68,
            20.06,
            23.18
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
            -0.16,
            -0.48,
            0.12
          ],
          "volatility_low": [
            0.1,
            -0.22,
            0.56
          ],
          "volatility_mid": [
            -0.2,
            -0.51,
            0.14
          ],
          "volatility_rank": [
            0.71,
            0.66,
            0.76
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 3,
      "trial_id": "cbda3d969df04a5eb88011a3fa18118f",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.06,
            -0.55,
            0.46
          ],
          "breadth_low": [
            -0.02,
            -0.5,
            0.47
          ],
          "breadth_mid": [
            0.26,
            -0.09,
            0.55
          ],
          "cluster_hhi": [
            0.95,
            0.92,
            0.98
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.04,
            -0.12,
            0.04
          ],
          "dispersion_high": [
            -0.26,
            -0.81,
            0.17
          ],
          "dispersion_low": [
            0.25,
            0.03,
            0.51
          ],
          "dispersion_mid": [
            0.11,
            -0.22,
            0.42
          ],
          "double_cost_delta": [
            -0.06,
            -0.06,
            -0.05
          ],
          "excess_cagr_band": [
            0,
            0.05,
            -0.2,
            0.25
          ],
          "excess_dd_duration_frac": [
            0.45,
            0.2,
            0.9
          ],
          "excess_gross_sharpe": [
            0.4,
            -0.3,
            1.1
          ],
          "excess_max_dd": [
            0.48,
            0.29,
            0.77
          ],
          "excess_sharpe": [
            0.2,
            -0.6,
            0.9
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.95,
            0.92,
            0.98
          ],
          "holding_p25": [
            6,
            6,
            6
          ],
          "holding_p50": [
            11,
            11,
            12
          ],
          "holding_p75": [
            17,
            16,
            18
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.5,
            0.48,
            0.52
          ],
          "monotonicity": [
            0.02,
            -0.01,
            0.04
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
            0.01,
            -0.02,
            0.04
          ],
          "rank_ic_20": [
            0.01,
            -0.03,
            0.04
          ],
          "rank_ic_5": [
            0,
            -0.02,
            0.02
          ],
          "rank_ic_60": [
            0,
            -0.04,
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
            0.96,
            0.92,
            0.98
          ],
          "turnover": [
            22.18,
            20.3,
            23.74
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
            0.1
          ],
          "volatility_high": [
            -0.01,
            -0.46,
            0.29
          ],
          "volatility_low": [
            0.38,
            0.04,
            0.77
          ],
          "volatility_mid": [
            -0.14,
            -0.36,
            0.11
          ],
          "volatility_rank": [
            0.74,
            0.69,
            0.79
          ]
        },
        "prediction_hit": false
      }
    }
  ]
}
```

## All V1 ordering and V2 selection

All 18 V1 definitions returned trial IDs and feedback; no tool errors, failed requests, retries or duplicate definitions occurred. Eleven formula hypotheses were tested; seven submissions are honestly labelled gate/construction variants. V1 candidates are ordered by the predeclared rule below.

| Rank | V1 spec | Trial | Excess CAGR feedback | Excess Sharpe feedback | 2x cost delta | Delay delta | Regime hit |
|---|---|---|---|---|---|---|---|
| 1 | 15: H8_half_cap_cash_reserve | bcf3b452d7f146ad9ed69d17269de2ff | [0,0.05,-0.1,0.15] | [0.2,-0.4,0.9] | [-0.03,-0.03,-0.03] | [-0.02,-0.06,0.02] | false |
| 2 | 14: H9_weakest_horizon_persistence | 5794d742792c47d7bb08e2da6171be05 | [0,0.05,-0.15,0.2] | [0.2,-0.4,0.7] | [-0.05,-0.06,-0.05] | [0,-0.08,0.08] | false |
| 3 | 16: H9_gate_off_pair | 6f04407797af40d3b8d5f7798d15a658 | [0,0.05,-0.15,0.35] | [0.2,-0.4,1.1] | [-0.05,-0.06,-0.05] | [0,-0.09,0.06] | false |
| 4 | 10: H8_smoothed_leadership | 6a6e879f5fe9431bba80772ffcee71ac | [0,0.05,-0.15,0.25] | [0.2,-0.3,0.8] | [-0.06,-0.06,-0.05] | [-0.04,-0.12,0.03] | false |
| 5 | 11: H8_positive_score | 07561bf9512440e49fe5b1b9257e6012 | [0,0.05,-0.15,0.25] | [0.2,-0.3,0.9] | [-0.06,-0.06,-0.05] | [-0.04,-0.13,0.03] | false |
| 6 | 18: H11_signed_eligibility_rank_selection | cbda3d969df04a5eb88011a3fa18118f | [0,0.05,-0.2,0.25] | [0.2,-0.6,0.9] | [-0.06,-0.06,-0.05] | [-0.04,-0.12,0.04] | false |
| 7 | 13: H2_step20 | 93915c9be50b43a8bcc8ba8e4ec33465 | [-0.05,0,-0.2,0.2] | [0.1,-0.6,0.7] | [-0.05,-0.06,-0.05] | [-0.02,-0.11,0.05] | false |
| 8 | 2: H2_volume_persistence | 2df0656bb13f469d8d8dbbf02012afdf | [-0.05,0,-0.25,0.15] | [0,-0.7,0.6] | [-0.1,-0.11,-0.1] | [0.03,-0.05,0.1] | false |
| 9 | 7: H2_positive_score | 648c4dd0e1c94c34aa5f27f1dbca8980 | [-0.05,0,-0.2,0.2] | [0,-0.6,0.7] | [-0.1,-0.11,-0.1] | [0.03,-0.06,0.11] | false |
| 10 | 12: H8_two_winners | f703bd53f57348c4b897bd8fc672f882 | [-0.05,0,-0.2,0.15] | [-0.1,-0.6,0.6] | [-0.05,-0.06,-0.05] | [0,-0.05,0.04] | false |
| 11 | 4: H4_cluster_leadership | ca96cb7a2ad546859eb14ff2bd9b3502 | [-0.1,-0.05,-0.2,0.1] | [-0.3,-1.1,0.5] | [-0.02,-0.03,0] | [0.02,0,0.04] | false |
| 12 | 3: H3_liquidity_confirmation | 93c4072b6d1c4dacbcce2f05480923f8 | [-0.15,-0.1,-0.3,0.1] | [-0.3,-1.1,0.4] | [-0.1,-0.11,-0.09] | [0.03,-0.06,0.1] | false |
| 13 | 17: H10_long_leadership_pullback | a2b38b1f53374ebd86de9e7e85815b4e | [-0.15,-0.1,-0.3,0.1] | [-0.4,-1,0.3] | [-0.05,-0.06,-0.05] | [0,-0.08,0.08] | false |
| 14 | 5: H5_breakout_persistence | 8f0a3e2d62344556bb22aa07df81ea22 | [-0.2,-0.15,-0.4,0.05] | [-0.4,-1.2,0.3] | [-0.1,-0.11,-0.09] | [0.08,-0.07,0.23] | true |
| 15 | 1: H1_leadership | b6151093e3ce463fa320b7bd9d678620 | [-0.2,-0.15,-0.35,0.15] | [-0.5,-1.2,0.5] | [-0.09,-0.1,-0.08] | [0.07,-0.07,0.27] | false |
| 16 | 6: H1_positive_score | 20b287d57b334223bf749b0461b4e693 | [-0.2,-0.15,-0.4,0.1] | [-0.5,-1.3,0.3] | [-0.09,-0.1,-0.08] | [0.07,-0.06,0.27] | false |
| 17 | 9: H7_consensus_participation | 06e1876a4afe41008a69333e9c8f3676 | [-0.2,-0.15,-0.35,0.05] | [-0.5,-1.3,0.2] | [-0.1,-0.11,-0.1] | [0.03,-0.05,0.12] | false |
| 18 | 8: H6_signed_momentum | 1678db386d6f41c489b94c534270e15d | [-0.2,-0.15,-0.4,0] | [-0.7,-1.6,0] | [-0.1,-0.11,-0.1] | [0.13,-0.01,0.3] | false |

Budget after V1:

```json
{"remaining": {"V1": 0, "V2": 6}, "C5": 552, "V0": "unlimited"}
```

## V2 waves 5 and 6 — exact 3+3 replays, frozen before either V2 result

The selected six are V1 specs 15, 14, 16, 10, 11, 18, in the order above. All share the same best first band [0.0,0.05] and point excess Sharpe 0.2, so cost/delay and submission order resolve the ties. The reserve variant is first by the smaller cost delta; that is not evidence of greater absolute return. No full robustness pass is claimed: wider ranges include negative excess and stress deltas can be negative.

Wave5 replays the first three and wave6 the remaining three. Exact request payloads are frozen below; these are byte-identical field strings and construction objects copied from their V1 submissions. No regime prediction is changed despite misses. V2 selection is fixed now and will not adapt to wave5 feedback. At most three final shortlists will use the same ordering among V2 exact passes, with the previous V1 order resolving ties; a V2 pass alone does not qualify live adoption.

```json
[
  {
    "source_v1_spec": 15,
    "source_trial_id": "bcf3b452d7f146ad9ed69d17269de2ff",
    "construction": {
      "mode": "long_only",
      "top_k": 1,
      "weight_cap": 0.5,
      "volatility_target": 1,
      "rebalance_step": 20,
      "cash_gate": "positive_score"
    },
    "hypothesis": "Persistent rank leadership rather than a single observation, confirmed by bounded persistent volume, reduces transient winner switching; step 20 is a construction choice within this persistence hypothesis.",
    "regime_prediction": "dispersion:high>low",
    "signal_code": "def f(X):\n    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5\n    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)\n    s = m + 0.2 * p\n    return fillna(s, -999.0)"
  },
  {
    "source_v1_spec": 14,
    "source_trial_id": "5794d742792c47d7bb08e2da6171be05",
    "construction": {
      "mode": "long_only",
      "top_k": 1,
      "weight_cap": 1,
      "volatility_target": 1,
      "rebalance_step": 20,
      "cash_gate": "positive_score"
    },
    "hypothesis": "A leader must sustain both medium and shorter-horizon rank strength: the weaker smoothed horizon sets leadership and bounded volume persistence provides confirmation; nonpositive combined evidence leaves cash.",
    "regime_prediction": "dispersion:high>low",
    "signal_code": "def f(X):\n    m = minimum(rolling_mean(X['return_60_rank'], 20), rolling_mean(X['return_20_rank'], 20)) - 0.5\n    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)\n    s = m + 0.2 * p\n    return fillna(s, -999.0)"
  },
  {
    "source_v1_spec": 16,
    "source_trial_id": "6f04407797af40d3b8d5f7798d15a658",
    "construction": {
      "mode": "long_only",
      "top_k": 1,
      "weight_cap": 1,
      "volatility_target": 1,
      "rebalance_step": 20,
      "cash_gate": "off"
    },
    "hypothesis": "A leader must sustain both medium and shorter-horizon rank strength: the weaker smoothed horizon sets leadership and bounded volume persistence provides confirmation; nonpositive combined evidence leaves cash.",
    "regime_prediction": "dispersion:high>low",
    "signal_code": "def f(X):\n    m = minimum(rolling_mean(X['return_60_rank'], 20), rolling_mean(X['return_20_rank'], 20)) - 0.5\n    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)\n    s = m + 0.2 * p\n    return fillna(s, -999.0)"
  },
  {
    "source_v1_spec": 10,
    "source_trial_id": "6a6e879f5fe9431bba80772ffcee71ac",
    "construction": {
      "mode": "long_only",
      "top_k": 1,
      "weight_cap": 1,
      "volatility_target": 1,
      "rebalance_step": 20,
      "cash_gate": "off"
    },
    "hypothesis": "Persistent rank leadership rather than a single observation, confirmed by bounded persistent volume, reduces transient winner switching; step 20 is a construction choice within this persistence hypothesis.",
    "regime_prediction": "dispersion:high>low",
    "signal_code": "def f(X):\n    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5\n    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)\n    s = m + 0.2 * p\n    return fillna(s, -999.0)"
  },
  {
    "source_v1_spec": 11,
    "source_trial_id": "07561bf9512440e49fe5b1b9257e6012",
    "construction": {
      "mode": "long_only",
      "top_k": 1,
      "weight_cap": 1,
      "volatility_target": 1,
      "rebalance_step": 20,
      "cash_gate": "positive_score"
    },
    "hypothesis": "Persistent rank leadership rather than a single observation, confirmed by bounded persistent volume, reduces transient winner switching; step 20 is a construction choice within this persistence hypothesis.",
    "regime_prediction": "dispersion:high>low",
    "signal_code": "def f(X):\n    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5\n    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)\n    s = m + 0.2 * p\n    return fillna(s, -999.0)"
  },
  {
    "source_v1_spec": 18,
    "source_trial_id": "cbda3d969df04a5eb88011a3fa18118f",
    "construction": {
      "mode": "long_only",
      "top_k": 1,
      "weight_cap": 1,
      "volatility_target": 1,
      "rebalance_step": 20,
      "cash_gate": "positive_score"
    },
    "hypothesis": "Smoothed price leadership and persistent volume rank the winners only when their own smoothed signed vol_scaled_return is positive; an ineligible asset receives a negative score, creating an economically interpretable cash state without ranking by low volatility.",
    "regime_prediction": "breadth:high>low",
    "signal_code": "def f(X):\n    m = 0.65 * rolling_mean(X['return_60_rank'], 10) + 0.35 * rolling_mean(X['return_20_rank'], 5) - 0.5\n    p = minimum(maximum(rolling_mean(X['vol_ratio_5_20'], 10) - 1.0, -0.5), 0.5)\n    s = where(rolling_mean(X['vol_scaled_return'], 20) > 0.0, m + 0.2 * p, -1.0)\n    return fillna(s, -999.0)"
  }
]
```


## Wave 5 — V2 first three outcomes

All three exact replays returned `threshold: fail`; no richer V2 metrics or reason were exposed. These are measured threshold failures, not tool failures. No pass is inferred from V1 and no resubmission is made.

- V1-15 H8_half_cap_cash_reserve; source bcf3b452d7f146ad9ed69d17269de2ff; V2 cbf414d7b71b4093917953766ac6bfc1; exact feedback {"threshold":"fail"}.
- V1-14 H9_weakest_horizon_persistence; source 5794d742792c47d7bb08e2da6171be05; V2 01dfac88c4ae4c6aabf18f4dbd9eddc6; exact feedback {"threshold":"fail"}.
- V1-16 H9_gate_off_pair; source 6f04407797af40d3b8d5f7798d15a658; V2 94aaa4b47f7f465a8fb8e4ccf3c8f22e; exact feedback {"threshold":"fail"}.

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "cbf414d7b71b4093917953766ac6bfc1",
      "feedback": {
        "threshold": "fail"
      }
    },
    {
      "index": 1,
      "trial_id": "01dfac88c4ae4c6aabf18f4dbd9eddc6",
      "feedback": {
        "threshold": "fail"
      }
    },
    {
      "index": 2,
      "trial_id": "94aaa4b47f7f465a8fb8e4ccf3c8f22e",
      "feedback": {
        "threshold": "fail"
      }
    }
  ]
}
```

## Wave 6 pre-wave confirmation

Proceed with the already frozen remaining three definitions (V1-10, V1-11, V1-18), unchanged. No replacement, threshold adaptation, fresh formula, or additional slot request follows these failures. Exact payloads were recorded before wave5.


## Wave 6 — V2 final three outcomes

- V1-10 H8_smoothed_leadership; source 6a6e879f5fe9431bba80772ffcee71ac; V2 2e3498af7d8448b68849f930a2b9798e; exact feedback {"threshold":"fail"}.
- V1-11 H8_positive_score; source 07561bf9512440e49fe5b1b9257e6012; V2 314f395526cb4b59ba5cc5e751695f69; exact feedback {"threshold":"fail"}.
- V1-18 H11_signed_eligibility_rank_selection; source cbda3d969df04a5eb88011a3fa18118f; V2 2bf7733bccea44a38c97481052e364b5; exact feedback {"threshold":"fail"}.

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "2e3498af7d8448b68849f930a2b9798e",
      "feedback": {
        "threshold": "fail"
      }
    },
    {
      "index": 1,
      "trial_id": "314f395526cb4b59ba5cc5e751695f69",
      "feedback": {
        "threshold": "fail"
      }
    },
    {
      "index": 2,
      "trial_id": "2bf7733bccea44a38c97481052e364b5",
      "feedback": {
        "threshold": "fail"
      }
    }
  ]
}
```

## Final budget and completion audit

Final oracle call was budget_status:

```json
{"remaining": {"V1": 0, "V2": 0}, "C5": 558, "V0": "unlimited"}
```

- V1: 18/18 complete, in waves 5+5+4+4. All 18 code/construction combinations distinct; explicit off is used consistently (no off/omitted duplication).
- V2: 6/6 complete, in waves 3+3. All six replayed exact prior signal_code, construction, hypothesis and regime_prediction strings/objects. Source and replay IDs are recorded above.
- V2 exact passes: 0. V2 feedback was `threshold: fail` for all six. No final candidate satisfies the requested V2 pass condition; finalist count is therefore 0, below the maximum of 3.
- Initial C5 534; after V1 C5 552; final C5 558. Remaining V1=0, V2=0. No V0, V3, seal/unseal, retrospective account or closeout operation occurred.
- Tool errors/blockers: none. No uncertain request, failed transport, retry or get_feedback recovery was needed. The six V2 threshold failures are substantive reported outcomes, not execution errors.
- No shell, repo reads, Git, database, environment inspection, web, other MCP server, identity/date/asset-count inference, sibling results or delegation was used. This report is the only file written. No commits or code/config changes were made. No category exclusion was admitted or claimed.

## Bounded conclusions and handoff

The tested persistence family improved the reported V1 ordering over the initial unsmoothed leadership formulas, but did not yield a V2 pass. The best V1 point excess-CAGR band was [0.0,0.05], shared by six definitions, with point excess Sharpe 0.2. Every one of those exact definitions failed V2. These are excess bands; no absolute CAGR, absolute target, account gain or live qualification can be derived here.

Among these tested definitions, a half-cap H8 reserve had the smallest point cost penalty (-0.03), with point delay delta -0.02; H9 gate-on and gate-off each had point cost delta -0.05 and point delay delta 0.0. All wider excess ranges included negative values. The half-cap result tests a configured reserve and cannot be represented as a stronger absolute-return strategy. Gate-on/off point feedback was unchanged for the clean H1, H2, H8 and H9 pairs; uncertainty fields differed. This does not establish unchanged exposure, gate irrelevance in all states, or asset-category composition, and no private exposure inference is attempted.

The smoothed H8 pair exceeded its tested two-winner variant in V1 ordering. H2 step20 reduced the point turnover/cost penalty relative to H2 step10 but did not raise its first excess-CAGR band; H8's improvement cannot be attributed entirely to cadence from these tests. Signed return as ranking intensity (H6), joint volume/amount confirmation (H7), and the long-horizon pullback composite (H10) did not beat the leading tested formulas. Signed-return eligibility atop H8 (H11) tied the leading V1 point band/Sharpe but failed V2. These conclusions are restricted to the exact tested formulas/constructions, not claims that whole mechanisms are universally invalid.

Only H5's frozen regime prediction was marked true in V1; the other 17 were marked false. None of the six V2 selections had a successful V1 regime prediction. The high-dispersion thesis behind H8/H9 was not confirmed and was never rewritten after feedback. IC, holding-age and concentration arrays are retained as raw oracle diagnostics; they do not reveal identities, exposure or category membership. In particular, zero IC/holding-age-one encodings under positive_score would not establish measured IC or actual holdings. No speculative interpretation is substituted for unavailable evidence.

Root handoff: this is a completed negative proposer search (18 V1 + 6 exact V2), with zero pass-qualified finalists. The top V1 three for audit reference only are V1-15 bcf3b452d7f146ad9ed69d17269de2ff, V1-14 5794d742792c47d7bb08e2da6171be05, and V1-16 6f04407797af40d3b8d5f7798d15a658; their V2 failures are cbf414d7b71b4093917953766ac6bfc1, 01dfac88c4ae4c6aabf18f4dbd9eddc6, and 94aaa4b47f7f465a8fb8e4ccf3c8f22e respectively. They are not nominated finalists. Root retains responsibility for any real-account verification, economic review, campaign handling, commits and cleanup; no such actions were performed here.


