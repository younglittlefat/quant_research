# Blind proposer log for r104a-main-mom

**Outcome.** All six exact V2 replays failed the threshold. Zero definitions qualify for the three available finalist places. V2 returned a threshold decision only, so the magnitude of held-out excess return and the cause of failure are unknown.

## Trial design and selection

The objective was annualized excess return within cross-sectional momentum, near-high persistence, activity confirmation and cluster leadership. All 18 V1 trials used the anonymous long-only menu and a volatility target of 0.95. Realized cash exposure was unavailable in the feedback. The four V1 waves were adaptive and share an evaluation vault. No V0 query was used.

For V2 entry, definitions were ranked by the first value of `excess_cagr_band` (the lower edge of its reported point band), then by the first value of `excess_sharpe`. The other two CAGR values are retained in the full feedback. Construction variants count as separate definitions and share the underlying signal where indicated. All six selections had positive V1 excess Sharpe and mild point-estimate cost and delay deltas relative to their CAGR bands. The finalist rule further requires an exact V2 pass.

## V2 decisions

Every replay reused the saved V1 signal code, construction, hypothesis and regime prediction. The table follows the V1 ranking. Each pair's four submitted fields matched exactly.

| Rank | Definition | V1 trial ID | V2 trial ID | V1 CAGR band | V1 Sharpe | V2 threshold |
|---:|---|---|---|---:|---:|---|
| 1 | 12. Quiet long-horizon breakout, one-step rebalance | `0bbdfa56e9ee4017b3920fff88df7917` | `61fb659856264bd19dee270a456e4300` | 40% to 45% | 1.8 | fail |
| 2 | 16. Daily breakout with stable activity | `6d361cc2b8fa4cbebe941240821cb412` | `c2eca594cc2e4e978c01dd3646d11207` | 40% to 45% | 1.7 | fail |
| 3 | 18. Slow breakout with recent confirmation | `d3f23977d9c34d59ab03749794ffaf39` | `b943d534af3f48e4b1af919f1ee72052` | 35% to 40% | 1.7 | fail |
| 4 | 7. Quiet long-horizon breakout | `a5290236079344fbb0dffd9ef1135d73` | `94b3aea522664d149906412eb18f364f` | 35% to 40% | 1.4 | fail |
| 5 | 15. Steady breakout on low baseline turnover | `7f543443b27f429f883131130eaaf7bf` | `2bde4396aed64197b75c267b8dfe9d98` | 30% to 35% | 1.3 | fail |
| 6 | 14. Persistent highs under a volatility ceiling | `7ef4330c4c39474281712512e271e140` | `89159e4f6f664ccda9bc46f1b35c903c` | 25% to 30% | 1.2 | fail |

The first five decisions triggered the reserved sixth replay. The sixth-ranked definition added the two-horizon near-high signal with a volatility ceiling. It also failed. Expected finalists after V2 screening: **none**.

## V1 wave results

CAGR uses the first two returned values. All other metrics in this table use the first returned value. Rank ICs are ordered by horizons 1, 5, 10, 20 and 60. The trial records below retain the complete metric arrays.

| Wave | ID | Definition | CAGR band | Sharpe | Turnover | Double-cost Δ | Delay Δ | Rank ICs | Prediction hit |
|---|---:|---|---:|---:|---:|---:|---:|---|---|
| 1 | 1 | Multi-horizon continuation | -25% to -20% | -0.7 | 26.11 | -0.01 | 0 | -0.03, -0.05, -0.06, -0.06, -0.06 | false |
| 1 | 2 | Near-high persistence | -15% to -10% | -0.4 | 64.09 | -0.13 | -0.01 | 0.01, 0.01, 0.01, 0.01, 0.03 | false |
| 1 | 3 | Activity-confirmed breakout | -10% to -5% | -0.2 | 21.9 | -0.15 | -0.22 | -0.03, -0.03, -0.04, -0.04, -0.04 | false |
| 1 | 4 | Persistent cluster leadership | -25% to -20% | -0.8 | 36.13 | -0.01 | 0 | -0.03, -0.04, -0.04, -0.05, -0.05 | false |
| 1 | 5 | Orderly advance | 0% to 5% | 0.3 | 57.93 | -0.15 | -0.02 | 0, -0.01, -0.01, -0.01, 0.01 | false |
| 2 | 6 | Smoothed orderly advance | 5% to 10% | 0.4 | 42.76 | -0.11 | -0.02 | 0.02, 0.03, 0.03, 0.04, 0.07 | true |
| 2 | 7 | Quiet long-horizon breakout | 35% to 40% | 1.4 | 21.84 | -0.05 | -0.03 | 0.03, 0.04, 0.05, 0.06, 0.09 | true |
| 2 | 8 | Skip-recent quiet leaders | 5% to 10% | 0.5 | 34.64 | -0.08 | -0.01 | 0.03, 0.04, 0.05, 0.06, 0.08 | true |
| 2 | 9 | Quiet cluster leaders | 20% to 25% | 0.9 | 34.63 | -0.09 | -0.01 | 0.03, 0.05, 0.05, 0.07, 0.1 | true |
| 2 | 10 | Early breakout on a quiet base | 25% to 30% | 1 | 42.04 | -0.11 | 0 | 0.03, 0.04, 0.05, 0.07, 0.1 | false |
| 3 | 11 | Quiet long-horizon breakout, three names | 25% to 30% | 0.9 | 24.85 | -0.06 | -0.03 | 0.03, 0.04, 0.05, 0.06, 0.09 | true |
| 3 | 12 | Quiet long-horizon breakout, one-step rebalance | 40% to 45% | 1.8 | 29.88 | -0.07 | 0 | 0.03, 0.04, 0.05, 0.06, 0.09 | true |
| 3 | 13 | Quiet long-horizon breakout, eight names capped at 20% | 20% to 25% | 1.2 | 19.53 | -0.05 | -0.03 | 0.03, 0.04, 0.05, 0.06, 0.09 | true |
| 3 | 14 | Persistent highs under a volatility ceiling | 25% to 30% | 1.2 | 20.66 | -0.05 | -0.01 | 0.03, 0.05, 0.06, 0.07, 0.1 | true |
| 3 | 15 | Steady breakout on low baseline turnover | 30% to 35% | 1.3 | 21.74 | -0.06 | -0.01 | 0.03, 0.05, 0.06, 0.07, 0.1 | true |
| 4 | 16 | Daily breakout with stable activity | 40% to 45% | 1.7 | 29.4 | -0.07 | 0.02 | 0.03, 0.05, 0.06, 0.07, 0.1 | true |
| 4 | 17 | Breadth-conditioned confirmation | -10% to -5% | -0.2 | 108.83 | -0.13 | 0 | 0.03, 0.05, 0.05, 0.07, 0.1 | true |
| 4 | 18 | Slow breakout with recent confirmation | 35% to 40% | 1.7 | 26.21 | -0.06 | 0 | 0.03, 0.04, 0.05, 0.06, 0.1 | true |

### Decisions between waves

1. The first wave held construction fixed at five names, 35% cap and five-step rebalancing. Raw multi-horizon momentum and cluster leadership had negative rank ICs at all five horizons. Activity-confirmed breakout had a delay delta of −0.22. Orderly advance had the strongest net Sharpe at 0.3, while near-high persistence had positive ICs at every horizon. These results motivated smoothing and volatility conditioning in wave 2.
2. The quiet long-horizon breakout led wave 2 with a 35–40% V1 band, Sharpe of 1.4 and turnover of 21.84. It also scored higher in the low-breadth regime than in high breadth, as predicted. Wave 3 varied its construction and tested two related near-high formulas.
3. For the same quiet breakout, a one-step rebalance raised turnover from 21.84 to 29.88 and worsened the double-cost delta from −0.05 to −0.07. The V1 CAGR band rose to 40–45% and Sharpe to 1.8. Concentrating in three names reduced the band to 25–30%. The combined eight-name and 20% cap change yielded 20–25%, so those two effects cannot be estimated separately. Wave 4 tested daily rebalancing with baseline turnover, breadth conditioning and a slower breakout with recent confirmation.
4. Daily breakout with stable activity tied the leading daily quiet breakout on its 40–45% V1 band. The slow breakout with recent confirmation reached 35–40%. Breadth-conditioned turnover reached 108.83 and its CAGR band was negative despite positive rank ICs. The six highest V1 definitions were replayed in rank order across the V2 wave and its follow-up.

## Definition and feedback register

Each code block reproduces the exact `signal_code` string, excluding the Markdown fence newline. Hypotheses and predictions reproduce the submitted fields. Full feedback arrays below preserve the oracle's returned order.

### 1. Multi-horizon continuation

Wave 1, V1 trial `528d8246c5444a64ab28685a6b9332bc`.

**Hypothesis.** Leaders at both medium horizons retain a return advantage over the next rebalance interval.

**Regime prediction.** `dispersion:high>low` (hit: false).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    return fillna(0.65 * X["return_60_rank"] + 0.35 * X["return_20_rank"], 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.21,-0.61,0.16],
  "breadth_low": [-0.26,-0.67,0.22],
  "breadth_mid": [-0.16,-0.41,0.14],
  "cluster_hhi": [0.11,0.09,0.13],
  "commission_tax": [0.0003,0.0003,0.0003],
  "delay_delta": [0,-0.09,0.1],
  "dispersion_high": [-0.54,-0.94,-0.15],
  "dispersion_low": [0.14,-0.24,0.51],
  "dispersion_mid": [-0.05,-0.34,0.24],
  "double_cost_delta": [-0.01,-0.09,0.05],
  "excess_cagr_band": [-0.25,-0.2,-0.4,0],
  "excess_dd_duration_frac": [0.9,0.6,0.9],
  "excess_gross_sharpe": [-0.2,-0.9,0.5],
  "excess_max_dd": [0.87,0.63,0.96],
  "excess_sharpe": [-0.7,-1.4,0],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.07,0.06,0.08],
  "holding_p25": [2,2,3],
  "holding_p50": [4,4,5],
  "holding_p75": [8,8,9],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.2,0.17,0.24],
  "monotonicity": [0,-0.04,0.04],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [-0.03,-0.04,-0.02],
  "rank_ic_10": [-0.06,-0.08,-0.04],
  "rank_ic_20": [-0.06,-0.09,-0.04],
  "rank_ic_5": [-0.05,-0.07,-0.04],
  "rank_ic_60": [-0.06,-0.09,-0.04],
  "size_rank": [0.25,0.21,0.29],
  "slippage": [0.0003,0.0002,0.0003],
  "t1_retention": [0,0,0],
  "top5_weight": [0.42,0.36,0.49],
  "turnover": [26.11,22.94,30.18],
  "underwater_1_5": [0,0,0],
  "underwater_21_plus": [0.9,0.9,0.9],
  "underwater_6_20": [0,0,0.05],
  "volatility_high": [-0.55,-0.93,-0.12],
  "volatility_low": [0.05,-0.28,0.36],
  "volatility_mid": [-0.11,-0.44,0.25],
  "volatility_rank": [0.39,0.34,0.46]
}
```

</details>

### 2. Near-high persistence

Wave 1, V1 trial `c3a74d929eec49a5876a89eb30330573`.

**Hypothesis.** Repeated proximity to the short-window high with confirmation at the longer high identifies persistent leaders.

**Regime prediction.** `breadth:high>low` (hit: false).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    p = rolling_mean(X["drawdown_20_rank"], 5)
    return fillna(0.55 * p + 0.45 * X["drawdown_60_rank"], 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.52,-0.91,-0.03],
  "breadth_low": [0.07,-0.32,0.38],
  "breadth_mid": [0.16,-0.14,0.43],
  "cluster_hhi": [0.24,0.22,0.26],
  "commission_tax": [0.0006,0.0006,0.0007],
  "delay_delta": [-0.01,-0.1,0.06],
  "dispersion_high": [0.07,-0.25,0.39],
  "dispersion_low": [-0.3,-0.65,0.02],
  "dispersion_mid": [-0.16,-0.48,0.1],
  "double_cost_delta": [-0.13,-0.17,-0.08],
  "excess_cagr_band": [-0.15,-0.1,-0.3,0.1],
  "excess_dd_duration_frac": [0.9,0.4,0.9],
  "excess_gross_sharpe": [0.9,0,1.8],
  "excess_max_dd": [0.8,0.39,0.93],
  "excess_sharpe": [-0.4,-1.3,0.4],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.13,0.13,0.14],
  "holding_p25": [2,2,2],
  "holding_p50": [3,3,3],
  "holding_p75": [5,5,5],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.38,0.37,0.4],
  "monotonicity": [0.03,-0.01,0.06],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.01,0,0.01],
  "rank_ic_10": [0.01,-0.01,0.03],
  "rank_ic_20": [0.01,-0.01,0.04],
  "rank_ic_5": [0.01,0,0.02],
  "rank_ic_60": [0.03,0.01,0.04],
  "size_rank": [0.48,0.45,0.51],
  "slippage": [0.0006,0.0006,0.0007],
  "t1_retention": [0,0,0],
  "top5_weight": [0.75,0.72,0.78],
  "turnover": [64.09,61.19,67.13],
  "underwater_1_5": [0,0,0.05],
  "underwater_21_plus": [0.9,0.85,0.9],
  "underwater_6_20": [0,0,0.05],
  "volatility_high": [-0.08,-0.51,0.22],
  "volatility_low": [-0.15,-0.42,0.19],
  "volatility_mid": [-0.07,-0.36,0.27],
  "volatility_rank": [0.18,0.17,0.2]
}
```

</details>

### 3. Activity-confirmed breakout

Wave 1, V1 trial `9b4cc9a7a50f4cf0809ac8fd9e9156f3`.

**Hypothesis.** Accelerating traded activity confirms a strong medium-term advance and a close near the session high.

**Regime prediction.** `breadth:high>low` (hit: false).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    a = minimum(X["amount_ratio_5_20"], 2)
    b = minimum(X["vol_ratio_5_20"], 2)
    return fillna((0.7 * X["return_20_rank"] + 0.3 * X["close_pos_in_range"]) * (0.5 * a + 0.5 * b), 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.96,-1.38,-0.54],
  "breadth_low": [0.77,0.29,1.3],
  "breadth_mid": [0.03,-0.26,0.26],
  "cluster_hhi": [0.08,0.06,0.09],
  "commission_tax": [0.0002,0.0001,0.0002],
  "delay_delta": [-0.22,-0.41,-0.03],
  "dispersion_high": [0.2,-0.2,0.62],
  "dispersion_low": [-0.46,-0.85,-0.12],
  "dispersion_mid": [-0.06,-0.38,0.21],
  "double_cost_delta": [-0.15,-0.24,-0.07],
  "excess_cagr_band": [-0.1,-0.05,-0.3,0.15],
  "excess_dd_duration_frac": [0.85,0.25,0.9],
  "excess_gross_sharpe": [0.2,-0.6,0.9],
  "excess_max_dd": [0.7,0.38,0.93],
  "excess_sharpe": [-0.2,-1,0.5],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.05,0.04,0.06],
  "holding_p25": [2,2,2],
  "holding_p50": [3,3,4],
  "holding_p75": [5,5,5],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.1,0.08,0.13],
  "monotonicity": [-0.03,-0.07,0.01],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [-0.03,-0.04,-0.02],
  "rank_ic_10": [-0.04,-0.05,-0.02],
  "rank_ic_20": [-0.04,-0.06,-0.03],
  "rank_ic_5": [-0.03,-0.05,-0.02],
  "rank_ic_60": [-0.04,-0.05,-0.02],
  "size_rank": [0.11,0.09,0.13],
  "slippage": [0.0002,0.0002,0.0003],
  "t1_retention": [0,0,0],
  "top5_weight": [0.26,0.21,0.3],
  "turnover": [21.9,18,26.25],
  "underwater_1_5": [0,0,0.05],
  "underwater_21_plus": [0.9,0.85,0.9],
  "underwater_6_20": [0,0,0.05],
  "volatility_high": [-0.21,-0.71,0.32],
  "volatility_low": [-0.11,-0.36,0.14],
  "volatility_mid": [0.15,-0.11,0.42],
  "volatility_rank": [0.19,0.16,0.23]
}
```

</details>

### 4. Persistent cluster leadership

Wave 1, V1 trial `cdf8320ece4845438059b6c4f1da5b61`.

**Hypothesis.** Sustained outperformance of cluster peers identifies leaders when the longer cross-sectional trend agrees.

**Regime prediction.** `dispersion:high>low` (hit: false).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    r = rolling_mean(X["cluster_rel_return_rank"], 10)
    return fillna(0.7 * r + 0.3 * X["return_60_rank"], 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.34,-0.75,0.1],
  "breadth_low": [-0.25,-0.63,0.15],
  "breadth_mid": [-0.09,-0.41,0.24],
  "cluster_hhi": [0.12,0.09,0.15],
  "commission_tax": [0.0004,0.0004,0.0005],
  "delay_delta": [0,-0.13,0.11],
  "dispersion_high": [-0.39,-0.71,-0.04],
  "dispersion_low": [-0.2,-0.56,0.2],
  "dispersion_mid": [-0.04,-0.34,0.21],
  "double_cost_delta": [-0.01,-0.06,0.05],
  "excess_cagr_band": [-0.25,-0.2,-0.4,-0.05],
  "excess_dd_duration_frac": [0.9,0.55,0.9],
  "excess_gross_sharpe": [-0.1,-0.9,0.7],
  "excess_max_dd": [0.9,0.64,0.97],
  "excess_sharpe": [-0.8,-1.6,-0.1],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.07,0.06,0.09],
  "holding_p25": [2,2,2],
  "holding_p50": [3,3,3],
  "holding_p75": [5,5,5],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.2,0.16,0.23],
  "monotonicity": [0.01,-0.03,0.05],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [-0.03,-0.03,-0.02],
  "rank_ic_10": [-0.04,-0.06,-0.03],
  "rank_ic_20": [-0.05,-0.07,-0.03],
  "rank_ic_5": [-0.04,-0.05,-0.03],
  "rank_ic_60": [-0.05,-0.07,-0.03],
  "size_rank": [0.23,0.2,0.28],
  "slippage": [0.0004,0.0003,0.0004],
  "t1_retention": [0,0,0],
  "top5_weight": [0.42,0.35,0.49],
  "turnover": [36.13,30.86,42.39],
  "underwater_1_5": [0,0,0],
  "underwater_21_plus": [0.9,0.9,0.9],
  "underwater_6_20": [0,0,0.05],
  "volatility_high": [-0.42,-0.8,-0.02],
  "volatility_low": [-0.05,-0.28,0.24],
  "volatility_mid": [-0.2,-0.55,0.16],
  "volatility_rank": [0.34,0.28,0.39]
}
```

</details>

### 5. Orderly advance

Wave 1, V1 trial `940922d90ab04d539f98503441a34286`.

**Hypothesis.** Among names leading at both horizons, lower volatility favors orderly advances that persist.

**Regime prediction.** `volatility:low>high` (hit: false).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    r = minimum(X["return_20_rank"], X["return_60_rank"])
    return fillna(r - 0.55 * X["volatility_rank"], 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.29,-0.7,0.02],
  "breadth_low": [0.25,-0.09,0.69],
  "breadth_mid": [0.26,-0.04,0.62],
  "cluster_hhi": [0.27,0.26,0.29],
  "commission_tax": [0.0004,0.0003,0.0004],
  "delay_delta": [-0.02,-0.09,0.06],
  "dispersion_high": [0.19,-0.2,0.53],
  "dispersion_low": [-0.23,-0.56,0.12],
  "dispersion_mid": [0.15,-0.18,0.48],
  "double_cost_delta": [-0.15,-0.18,-0.12],
  "excess_cagr_band": [0,0.05,-0.15,0.25],
  "excess_dd_duration_frac": [0.5,0.2,0.9],
  "excess_gross_sharpe": [1.2,0.5,1.9],
  "excess_max_dd": [0.41,0.32,0.78],
  "excess_sharpe": [0.3,-0.4,1],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.16,0.15,0.17],
  "holding_p25": [2,2,2],
  "holding_p50": [4,4,4],
  "holding_p75": [7,6,8],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.42,0.4,0.45],
  "monotonicity": [0,-0.03,0.04],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0,-0.01,0.01],
  "rank_ic_10": [-0.01,-0.02,0.01],
  "rank_ic_20": [-0.01,-0.03,0.01],
  "rank_ic_5": [-0.01,-0.02,0.01],
  "rank_ic_60": [0.01,-0.01,0.03],
  "size_rank": [0.52,0.48,0.55],
  "slippage": [0.0006,0.0005,0.0006],
  "t1_retention": [0,0,0],
  "top5_weight": [0.84,0.8,0.88],
  "turnover": [57.93,54.52,61.71],
  "underwater_1_5": [0,0,0.05],
  "underwater_21_plus": [0.9,0.75,0.9],
  "underwater_6_20": [0.05,0,0.1],
  "volatility_high": [0.09,-0.38,0.54],
  "volatility_low": [0.01,-0.22,0.31],
  "volatility_mid": [0.11,-0.2,0.37],
  "volatility_rank": [0.18,0.16,0.2]
}
```

</details>

### 6. Smoothed orderly advance

Wave 2, V1 trial `246940dfd3024f76be462173c3ee635e`.

**Hypothesis.** Slowly changing two-horizon leadership with persistently low volatility can retain more of its gross return after costs.

**Regime prediction.** `dispersion:high>low` (hit: true).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    m = rolling_mean(minimum(X["return_20_rank"], X["return_60_rank"]), 15)
    v = rolling_mean(X["volatility_rank"], 15)
    return fillna(m - 1.25 * v, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.19,-0.58,0.21],
  "breadth_low": [0.11,-0.26,0.5],
  "breadth_mid": [0.4,0.09,0.79],
  "cluster_hhi": [0.32,0.31,0.34],
  "commission_tax": [0.0003,0.0003,0.0003],
  "delay_delta": [-0.02,-0.07,0.05],
  "dispersion_high": [0.29,-0.09,0.76],
  "dispersion_low": [-0.31,-0.6,0.03],
  "dispersion_mid": [0.19,-0.17,0.47],
  "double_cost_delta": [-0.11,-0.12,-0.09],
  "excess_cagr_band": [0.05,0.1,-0.15,0.35],
  "excess_dd_duration_frac": [0.45,0.15,0.9],
  "excess_gross_sharpe": [1.1,0.3,1.9],
  "excess_max_dd": [0.38,0.27,0.71],
  "excess_sharpe": [0.4,-0.4,1.2],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.17,0.17,0.18],
  "holding_p25": [3,3,3],
  "holding_p50": [6,6,7],
  "holding_p75": [11,10,12],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.46,0.45,0.48],
  "monotonicity": [-0.02,-0.06,0.02],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.02,0.01,0.03],
  "rank_ic_10": [0.03,0.01,0.05],
  "rank_ic_20": [0.04,0.02,0.06],
  "rank_ic_5": [0.03,0.01,0.04],
  "rank_ic_60": [0.07,0.05,0.1],
  "size_rank": [0.58,0.55,0.62],
  "slippage": [0.0004,0.0004,0.0004],
  "t1_retention": [0,0,0],
  "top5_weight": [0.92,0.89,0.93],
  "turnover": [42.76,40.46,44.63],
  "underwater_1_5": [0.05,0,0.05],
  "underwater_21_plus": [0.9,0.7,0.9],
  "underwater_6_20": [0.05,0,0.15],
  "volatility_high": [0.25,-0.26,0.72],
  "volatility_low": [-0.01,-0.28,0.26],
  "volatility_mid": [0.07,-0.19,0.35],
  "volatility_rank": [0.14,0.12,0.15]
}
```

</details>

### 7. Quiet long-horizon breakout

Wave 2, V1 trial `a5290236079344fbb0dffd9ef1135d73`.

**Hypothesis.** Persistent long-window near-high status in quieter names can retain the breakout premium with slower turnover.

**Regime prediction.** `breadth:low>high` (hit: true).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    h = rolling_mean(X["drawdown_60_rank"], 20)
    v = rolling_mean(X["volatility_rank"], 20)
    return fillna(h - 1.5 * v, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.43,-0.73,-0.05],
  "breadth_low": [0.96,0.46,1.36],
  "breadth_mid": [0.45,0.2,0.7],
  "cluster_hhi": [0.36,0.33,0.39],
  "commission_tax": [0.0001,0.0001,0.0002],
  "delay_delta": [-0.03,-0.06,-0.01],
  "dispersion_high": [0.75,0.39,1.11],
  "dispersion_low": [-0.24,-0.56,0.1],
  "dispersion_mid": [0.2,-0.04,0.44],
  "double_cost_delta": [-0.05,-0.06,-0.05],
  "excess_cagr_band": [0.35,0.4,0.1,0.65],
  "excess_dd_duration_frac": [0.1,0.1,0.45],
  "excess_gross_sharpe": [1.8,1,2.7],
  "excess_max_dd": [0.3,0.2,0.53],
  "excess_sharpe": [1.4,0.6,2.3],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.17,0.16,0.18],
  "holding_p25": [6,5,6],
  "holding_p50": [14,12,15],
  "holding_p75": [30,26,35],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.44,0.41,0.48],
  "monotonicity": [-0.01,-0.06,0.03],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.02,0.04],
  "rank_ic_10": [0.05,0.02,0.07],
  "rank_ic_20": [0.06,0.04,0.08],
  "rank_ic_5": [0.04,0.02,0.06],
  "rank_ic_60": [0.09,0.06,0.11],
  "size_rank": [0.69,0.64,0.73],
  "slippage": [0.0002,0.0002,0.0002],
  "t1_retention": [0,0,0],
  "top5_weight": [0.88,0.82,0.93],
  "turnover": [21.84,19.51,24.43],
  "underwater_1_5": [0.05,0,0.1],
  "underwater_21_plus": [0.6,0.55,0.85],
  "underwater_6_20": [0.2,0.05,0.2],
  "volatility_high": [0.44,0.04,0.84],
  "volatility_low": [0.2,-0.02,0.48],
  "volatility_mid": [0.33,0.06,0.72],
  "volatility_rank": [0.04,0.03,0.04]
}
```

</details>

### 8. Skip-recent quiet leaders

Wave 2, V1 trial `903b7f337cbe4334bf2fb3a89557bd66`.

**Hypothesis.** Earlier medium-horizon leadership can persist in quiet names after allowing recent price and activity shocks to fade.

**Regime prediction.** `dispersion:high>low` (hit: true).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    m = shift(rolling_mean(X["return_60_rank"], 10), 20)
    v = rolling_mean(X["volatility_rank"], 20)
    return fillna(m - 1.2 * v, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.21,-0.55,0.1],
  "breadth_low": [0.26,-0.22,0.71],
  "breadth_mid": [0.29,0,0.54],
  "cluster_hhi": [0.32,0.3,0.33],
  "commission_tax": [0.0002,0.0002,0.0002],
  "delay_delta": [-0.01,-0.11,0.06],
  "dispersion_high": [0.34,0,0.71],
  "dispersion_low": [-0.25,-0.62,0.07],
  "dispersion_mid": [0.1,-0.18,0.39],
  "double_cost_delta": [-0.08,-0.09,-0.07],
  "excess_cagr_band": [0.05,0.1,-0.1,0.4],
  "excess_dd_duration_frac": [0.75,0.1,0.9],
  "excess_gross_sharpe": [1.1,0.3,2.1],
  "excess_max_dd": [0.41,0.24,0.76],
  "excess_sharpe": [0.5,-0.3,1.5],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.17,0.16,0.17],
  "holding_p25": [4,3,4],
  "holding_p50": [8,7,8],
  "holding_p75": [15,14,17],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.44,0.42,0.46],
  "monotonicity": [0.02,-0.03,0.06],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.02,0.04],
  "rank_ic_10": [0.05,0.03,0.07],
  "rank_ic_20": [0.06,0.03,0.08],
  "rank_ic_5": [0.04,0.03,0.06],
  "rank_ic_60": [0.08,0.05,0.11],
  "size_rank": [0.59,0.56,0.63],
  "slippage": [0.0003,0.0003,0.0004],
  "t1_retention": [0,0,0],
  "top5_weight": [0.88,0.85,0.91],
  "turnover": [34.64,32.25,37.4],
  "underwater_1_5": [0,0,0.05],
  "underwater_21_plus": [0.9,0.7,0.9],
  "underwater_6_20": [0.05,0,0.15],
  "volatility_high": [0.26,-0.17,0.67],
  "volatility_low": [0.03,-0.29,0.36],
  "volatility_mid": [0.05,-0.27,0.38],
  "volatility_rank": [0.1,0.09,0.12]
}
```

</details>

### 9. Quiet cluster leaders

Wave 2, V1 trial `8f15c10118714740b94cdcd1d2e4bbd7`.

**Hypothesis.** Quiet names with sustained leadership among cluster peers and repeated near-high readings can carry their relative advantage forward.

**Regime prediction.** `breadth:low>high` (hit: true).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    c = rolling_mean(X["cluster_rel_return_rank"], 20)
    h = rolling_mean(X["drawdown_20_rank"], 15)
    v = rolling_mean(X["volatility_rank"], 20)
    return fillna(0.5 * c + 0.5 * h - 1.5 * v, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.53,-0.88,-0.21],
  "breadth_low": [0.79,0.28,1.22],
  "breadth_mid": [0.39,0.1,0.58],
  "cluster_hhi": [0.36,0.33,0.39],
  "commission_tax": [0.0002,0.0002,0.0003],
  "delay_delta": [-0.01,-0.03,0.02],
  "dispersion_high": [0.59,0.19,0.94],
  "dispersion_low": [-0.3,-0.61,0.03],
  "dispersion_mid": [0.13,-0.16,0.38],
  "double_cost_delta": [-0.09,-0.09,-0.08],
  "excess_cagr_band": [0.2,0.25,-0.05,0.45],
  "excess_dd_duration_frac": [0.4,0.1,0.75],
  "excess_gross_sharpe": [1.6,0.7,2.3],
  "excess_max_dd": [0.32,0.22,0.63],
  "excess_sharpe": [0.9,0.1,1.7],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.17,0.16,0.18],
  "holding_p25": [4,3,4],
  "holding_p50": [8,7,8],
  "holding_p75": [15,14,17],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.44,0.39,0.47],
  "monotonicity": [-0.02,-0.06,0.02],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.02,0.04],
  "rank_ic_10": [0.05,0.03,0.08],
  "rank_ic_20": [0.07,0.04,0.09],
  "rank_ic_5": [0.05,0.03,0.06],
  "rank_ic_60": [0.1,0.07,0.12],
  "size_rank": [0.65,0.59,0.69],
  "slippage": [0.0003,0.0003,0.0004],
  "t1_retention": [0,0,0],
  "top5_weight": [0.87,0.8,0.91],
  "turnover": [34.63,30.85,38.05],
  "underwater_1_5": [0.05,0,0.1],
  "underwater_21_plus": [0.75,0.6,0.9],
  "underwater_6_20": [0.1,0,0.15],
  "volatility_high": [0.33,-0.11,0.79],
  "volatility_low": [0.09,-0.15,0.34],
  "volatility_mid": [0.22,-0.08,0.5],
  "volatility_rank": [0.03,0.03,0.04]
}
```

</details>

### 10. Early breakout on a quiet base

Wave 2, V1 trial `e7f7cdf3a5a1430d847a3ee1bfe03d9a`.

**Hypothesis.** Activity acceleration near longer highs can identify emerging leadership among names with low baseline volatility and turnover.

**Regime prediction.** `breadth:low>high` (hit: false).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    a = rolling_mean(minimum(X["amount_ratio_5_20"], 2), 5)
    h = rolling_mean(X["drawdown_60_rank"], 15)
    v = rolling_mean(X["volatility_rank"], 20)
    t = rolling_mean(X["turnover_rank"], 20)
    return fillna(h + 0.25 * a - v - 0.75 * t, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [0.51,0.12,0.9],
  "breadth_low": [-0.32,-0.72,0.1],
  "breadth_mid": [0.57,0.24,0.8],
  "cluster_hhi": [0.37,0.36,0.39],
  "commission_tax": [0.0003,0.0003,0.0003],
  "delay_delta": [0,-0.05,0.04],
  "dispersion_high": [0.46,0.1,0.84],
  "dispersion_low": [-0.17,-0.52,0.11],
  "dispersion_mid": [0.32,0.06,0.65],
  "double_cost_delta": [-0.11,-0.11,-0.1],
  "excess_cagr_band": [0.25,0.3,0.05,0.55],
  "excess_dd_duration_frac": [0.15,0.1,0.65],
  "excess_gross_sharpe": [1.7,1.1,2.6],
  "excess_max_dd": [0.33,0.2,0.56],
  "excess_sharpe": [1,0.4,1.9],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.19,0.18,0.19],
  "holding_p25": [3,3,4],
  "holding_p50": [7,6,7],
  "holding_p75": [13,13,14],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.49,0.48,0.51],
  "monotonicity": [0.02,-0.02,0.06],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.02,0.04],
  "rank_ic_10": [0.05,0.03,0.08],
  "rank_ic_20": [0.07,0.04,0.11],
  "rank_ic_5": [0.04,0.03,0.06],
  "rank_ic_60": [0.1,0.07,0.13],
  "size_rank": [0.36,0.34,0.39],
  "slippage": [0.0004,0.0004,0.0004],
  "t1_retention": [0,0,0],
  "top5_weight": [0.96,0.94,0.97],
  "turnover": [42.04,40.12,43.84],
  "underwater_1_5": [0.05,0,0.1],
  "underwater_21_plus": [0.75,0.55,0.9],
  "underwater_6_20": [0.1,0,0.2],
  "volatility_high": [0.35,-0.05,0.82],
  "volatility_low": [0.08,-0.21,0.38],
  "volatility_mid": [0.3,0.02,0.61],
  "volatility_rank": [0.1,0.1,0.11]
}
```

</details>

### 11. Quiet long-horizon breakout, three names

Wave 3, V1 trial `2e4267afa8904f6ba9cc247108f7b6b6`.

**Hypothesis.** Persistent long-window near-high status in quieter names can retain the breakout premium with slower turnover.

**Regime prediction.** `breadth:low>high` (hit: true).

**Construction.** `{"mode":"long_only","top_k":3,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    h = rolling_mean(X["drawdown_60_rank"], 20)
    v = rolling_mean(X["volatility_rank"], 20)
    return fillna(h - 1.5 * v, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.83,-1.22,-0.4],
  "breadth_low": [1.33,0.88,1.7],
  "breadth_mid": [0.34,-0.06,0.72],
  "cluster_hhi": [0.46,0.43,0.5],
  "commission_tax": [0.0002,0.0002,0.0002],
  "delay_delta": [-0.03,-0.07,0],
  "dispersion_high": [0.72,0.35,1.05],
  "dispersion_low": [-0.27,-0.76,0.08],
  "dispersion_mid": [0.13,-0.23,0.47],
  "double_cost_delta": [-0.06,-0.07,-0.05],
  "excess_cagr_band": [0.25,0.3,0,0.65],
  "excess_dd_duration_frac": [0.35,0.1,0.8],
  "excess_gross_sharpe": [1.3,0.5,2],
  "excess_max_dd": [0.37,0.25,0.65],
  "excess_sharpe": [0.9,0.2,1.7],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.29,0.28,0.31],
  "holding_p25": [5,5,6],
  "holding_p50": [12,10,13],
  "holding_p75": [24,21,30],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.44,0.4,0.48],
  "monotonicity": [-0.01,-0.05,0.03],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.02,0.04],
  "rank_ic_10": [0.05,0.02,0.07],
  "rank_ic_20": [0.06,0.04,0.09],
  "rank_ic_5": [0.04,0.02,0.06],
  "rank_ic_60": [0.09,0.06,0.12],
  "size_rank": [0.73,0.68,0.77],
  "slippage": [0.0002,0.0002,0.0003],
  "t1_retention": [0,0,0],
  "top5_weight": [0.9,0.85,0.94],
  "turnover": [24.85,21.5,28.28],
  "underwater_1_5": [0.05,0,0.1],
  "underwater_21_plus": [0.75,0.6,0.9],
  "underwater_6_20": [0.1,0,0.2],
  "volatility_high": [0.32,-0.2,0.71],
  "volatility_low": [0.21,-0.08,0.51],
  "volatility_mid": [0.31,-0.08,0.75],
  "volatility_rank": [0.03,0.02,0.04]
}
```

</details>

### 12. Quiet long-horizon breakout, one-step rebalance

Wave 3, V1 trial `0bbdfa56e9ee4017b3920fff88df7917`.

**Hypothesis.** Persistent long-window near-high status in quieter names can retain the breakout premium with slower turnover.

**Regime prediction.** `breadth:low>high` (hit: true).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":1,"volatility_target":0.95}`

```python
def f(X):
    h = rolling_mean(X["drawdown_60_rank"], 20)
    v = rolling_mean(X["volatility_rank"], 20)
    return fillna(h - 1.5 * v, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.01,-0.47,0.36],
  "breadth_low": [0.68,0.36,0.98],
  "breadth_mid": [0.44,0.21,0.64],
  "cluster_hhi": [0.36,0.33,0.39],
  "commission_tax": [0.0002,0.0002,0.0002],
  "delay_delta": [0,-0.03,0.02],
  "dispersion_high": [0.69,0.34,0.99],
  "dispersion_low": [0.1,-0.32,0.41],
  "dispersion_mid": [0.16,-0.09,0.43],
  "double_cost_delta": [-0.07,-0.08,-0.06],
  "excess_cagr_band": [0.4,0.45,0.15,0.65],
  "excess_dd_duration_frac": [0.2,0.05,0.35],
  "excess_gross_sharpe": [2.4,1.6,3.2],
  "excess_max_dd": [0.18,0.14,0.37],
  "excess_sharpe": [1.8,1,2.6],
  "halt_fraction": [0,0,0.05],
  "holding_hhi": [0.17,0.16,0.18],
  "holding_p25": [5,5,6],
  "holding_p50": [13,11,15],
  "holding_p75": [29,25,34],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.45,0.41,0.48],
  "monotonicity": [-0.01,-0.06,0.02],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.02,0.04],
  "rank_ic_10": [0.05,0.02,0.07],
  "rank_ic_20": [0.06,0.04,0.09],
  "rank_ic_5": [0.04,0.02,0.06],
  "rank_ic_60": [0.09,0.06,0.12],
  "size_rank": [0.69,0.65,0.73],
  "slippage": [0.0003,0.0003,0.0003],
  "t1_retention": [0,0,0],
  "top5_weight": [0.88,0.83,0.93],
  "turnover": [29.88,25.52,33.96],
  "underwater_1_5": [0.1,0.05,0.1],
  "underwater_21_plus": [0.65,0.5,0.85],
  "underwater_6_20": [0.15,0.05,0.2],
  "volatility_high": [0.5,0.16,0.85],
  "volatility_low": [0.37,0.17,0.64],
  "volatility_mid": [0.24,-0.01,0.53],
  "volatility_rank": [0.03,0.02,0.03]
}
```

</details>

### 13. Quiet long-horizon breakout, eight names capped at 20%

Wave 3, V1 trial `dba3a125ddcd427999c284ddd5a007eb`.

**Hypothesis.** Persistent long-window near-high status in quieter names can retain the breakout premium with slower turnover.

**Regime prediction.** `breadth:low>high` (hit: true).

**Construction.** `{"mode":"long_only","top_k":8,"weight_cap":0.2,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    h = rolling_mean(X["drawdown_60_rank"], 20)
    v = rolling_mean(X["volatility_rank"], 20)
    return fillna(h - 1.5 * v, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.38,-0.68,-0.1],
  "breadth_low": [0.78,0.42,1.08],
  "breadth_mid": [0.32,0.15,0.61],
  "cluster_hhi": [0.3,0.27,0.33],
  "commission_tax": [0.0001,0.0001,0.0002],
  "delay_delta": [-0.03,-0.05,-0.01],
  "dispersion_high": [0.63,0.31,0.96],
  "dispersion_low": [-0.14,-0.41,0.16],
  "dispersion_mid": [0.03,-0.18,0.23],
  "double_cost_delta": [-0.05,-0.05,-0.04],
  "excess_cagr_band": [0.2,0.25,0.05,0.55],
  "excess_dd_duration_frac": [0.1,0.05,0.55],
  "excess_gross_sharpe": [1.7,1,2.7],
  "excess_max_dd": [0.27,0.17,0.48],
  "excess_sharpe": [1.2,0.6,2.3],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.1,0.1,0.11],
  "holding_p25": [6,6,7],
  "holding_p50": [15,13,17],
  "holding_p75": [35,30,40],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.43,0.4,0.46],
  "monotonicity": [-0.01,-0.06,0.02],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.02,0.04],
  "rank_ic_10": [0.05,0.03,0.07],
  "rank_ic_20": [0.06,0.03,0.09],
  "rank_ic_5": [0.04,0.02,0.06],
  "rank_ic_60": [0.09,0.06,0.12],
  "size_rank": [0.65,0.6,0.7],
  "slippage": [0.0002,0.0002,0.0002],
  "t1_retention": [0,0,0],
  "top5_weight": [0.55,0.51,0.58],
  "turnover": [19.53,17.39,21.9],
  "underwater_1_5": [0.05,0,0.1],
  "underwater_21_plus": [0.7,0.55,0.9],
  "underwater_6_20": [0.15,0.05,0.2],
  "volatility_high": [0.37,0.01,0.71],
  "volatility_low": [0.11,-0.12,0.32],
  "volatility_mid": [0.23,0.02,0.51],
  "volatility_rank": [0.04,0.04,0.05]
}
```

</details>

### 14. Persistent highs under a volatility ceiling

Wave 3, V1 trial `7ef4330c4c39474281712512e271e140`.

**Hypothesis.** Names holding near both highs through repeated observations while avoiding a volatility flare can sustain relative performance.

**Regime prediction.** `dispersion:high>low` (hit: true).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    h = minimum(rolling_mean(X["drawdown_20_rank"], 30), rolling_mean(X["drawdown_60_rank"], 30))
    v = maximum(rolling_mean(X["volatility_rank"], 10), rolling_mean(X["volatility_rank"], 40))
    return fillna(h - 2 * v, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.43,-0.73,-0.07],
  "breadth_low": [0.83,0.45,1.19],
  "breadth_mid": [0.4,0.12,0.61],
  "cluster_hhi": [0.39,0.37,0.42],
  "commission_tax": [0.0001,0.0001,0.0002],
  "delay_delta": [-0.01,-0.03,0.02],
  "dispersion_high": [0.63,0.26,0.95],
  "dispersion_low": [-0.17,-0.52,0.12],
  "dispersion_mid": [0.13,-0.14,0.34],
  "double_cost_delta": [-0.05,-0.06,-0.05],
  "excess_cagr_band": [0.25,0.3,0.05,0.5],
  "excess_dd_duration_frac": [0.2,0.1,0.75],
  "excess_gross_sharpe": [1.6,0.8,2.3],
  "excess_max_dd": [0.35,0.19,0.58],
  "excess_sharpe": [1.2,0.4,1.9],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.18,0.18,0.19],
  "holding_p25": [6,6,7],
  "holding_p50": [15,14,17],
  "holding_p75": [33,29,37],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.48,0.45,0.5],
  "monotonicity": [-0.01,-0.06,0.02],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.02,0.04],
  "rank_ic_10": [0.06,0.03,0.07],
  "rank_ic_20": [0.07,0.05,0.09],
  "rank_ic_5": [0.05,0.03,0.06],
  "rank_ic_60": [0.1,0.07,0.13],
  "size_rank": [0.73,0.69,0.76],
  "slippage": [0.0002,0.0002,0.0002],
  "t1_retention": [0,0,0],
  "top5_weight": [0.93,0.89,0.97],
  "turnover": [20.66,18.41,23.3],
  "underwater_1_5": [0.05,0,0.1],
  "underwater_21_plus": [0.7,0.6,0.9],
  "underwater_6_20": [0.15,0,0.2],
  "volatility_high": [0.36,-0.13,0.72],
  "volatility_low": [0.15,-0.17,0.37],
  "volatility_mid": [0.29,0.07,0.54],
  "volatility_rank": [0.03,0.02,0.03]
}
```

</details>

### 15. Steady breakout on low baseline turnover

Wave 3, V1 trial `7f543443b27f429f883131130eaaf7bf`.

**Hypothesis.** A persistent longer-window breakout with quiet trading and stable volatility can continue without requiring fresh bursts of volume.

**Regime prediction.** `dispersion:high>low` (hit: true).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":5,"volatility_target":0.95}`

```python
def f(X):
    h = rolling_mean(X["drawdown_60_rank"], 30)
    v = rolling_mean(X["volatility_rank"], 30)
    t = rolling_mean(X["turnover_rank"], 40)
    return fillna(h - 1.25 * v - 0.65 * t, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [0.39,0.07,0.8],
  "breadth_low": [-0.11,-0.61,0.27],
  "breadth_mid": [0.64,0.37,0.88],
  "cluster_hhi": [0.39,0.36,0.41],
  "commission_tax": [0.0001,0.0001,0.0002],
  "delay_delta": [-0.01,-0.05,0.02],
  "dispersion_high": [0.51,0.06,0.82],
  "dispersion_low": [-0.11,-0.38,0.16],
  "dispersion_mid": [0.36,0.06,0.64],
  "double_cost_delta": [-0.06,-0.06,-0.05],
  "excess_cagr_band": [0.3,0.35,0.05,0.6],
  "excess_dd_duration_frac": [0.15,0.1,0.5],
  "excess_gross_sharpe": [1.7,0.7,2.5],
  "excess_max_dd": [0.32,0.21,0.58],
  "excess_sharpe": [1.3,0.4,2.2],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.19,0.18,0.19],
  "holding_p25": [6,6,7],
  "holding_p50": [15,14,17],
  "holding_p75": [32,29,36],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.49,0.47,0.51],
  "monotonicity": [0.02,-0.02,0.05],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.02,0.04],
  "rank_ic_10": [0.06,0.04,0.08],
  "rank_ic_20": [0.07,0.05,0.1],
  "rank_ic_5": [0.05,0.03,0.06],
  "rank_ic_60": [0.1,0.07,0.13],
  "size_rank": [0.41,0.38,0.43],
  "slippage": [0.0002,0.0002,0.0002],
  "t1_retention": [0,0,0],
  "top5_weight": [0.95,0.92,0.98],
  "turnover": [21.74,20.08,23.55],
  "underwater_1_5": [0.1,0,0.15],
  "underwater_21_plus": [0.7,0.55,0.9],
  "underwater_6_20": [0.1,0.05,0.2],
  "volatility_high": [0.35,-0.16,0.74],
  "volatility_low": [0.17,-0.14,0.39],
  "volatility_mid": [0.38,0.13,0.7],
  "volatility_rank": [0.08,0.07,0.09]
}
```

</details>

### 16. Daily breakout with stable activity

Wave 4, V1 trial `6d361cc2b8fa4cbebe941240821cb412`.

**Hypothesis.** A persistent longer-window breakout with quiet trading and stable volatility can continue without requiring fresh bursts of volume.

**Regime prediction.** `dispersion:high>low` (hit: true).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":1,"volatility_target":0.95}`

```python
def f(X):
    h = rolling_mean(X["drawdown_60_rank"], 30)
    v = rolling_mean(X["volatility_rank"], 30)
    t = rolling_mean(X["turnover_rank"], 40)
    return fillna(h - 1.25 * v - 0.65 * t, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [0.85,0.46,1.26],
  "breadth_low": [-0.39,-0.73,0],
  "breadth_mid": [0.67,0.44,0.88],
  "cluster_hhi": [0.39,0.37,0.41],
  "commission_tax": [0.0002,0.0002,0.0002],
  "delay_delta": [0.02,-0.03,0.05],
  "dispersion_high": [0.44,0.13,0.86],
  "dispersion_low": [0.28,-0.08,0.59],
  "dispersion_mid": [0.36,0.06,0.63],
  "double_cost_delta": [-0.07,-0.08,-0.06],
  "excess_cagr_band": [0.4,0.45,0.15,0.8],
  "excess_dd_duration_frac": [0.05,0.05,0.3],
  "excess_gross_sharpe": [2.3,1.5,3.2],
  "excess_max_dd": [0.25,0.17,0.42],
  "excess_sharpe": [1.7,0.9,2.6],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.19,0.18,0.19],
  "holding_p25": [6,5,6],
  "holding_p50": [14,12,15],
  "holding_p75": [30,27,33],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.49,0.47,0.51],
  "monotonicity": [0.02,-0.02,0.06],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.02,0.04],
  "rank_ic_10": [0.06,0.04,0.08],
  "rank_ic_20": [0.07,0.05,0.09],
  "rank_ic_5": [0.05,0.03,0.06],
  "rank_ic_60": [0.1,0.08,0.13],
  "size_rank": [0.4,0.38,0.43],
  "slippage": [0.0003,0.0003,0.0003],
  "t1_retention": [0,0,0],
  "top5_weight": [0.95,0.92,0.97],
  "turnover": [29.4,27.07,33.2],
  "underwater_1_5": [0.05,0.05,0.1],
  "underwater_21_plus": [0.65,0.45,0.85],
  "underwater_6_20": [0.15,0.05,0.25],
  "volatility_high": [0.5,0.16,0.94],
  "volatility_low": [0.38,0.03,0.62],
  "volatility_mid": [0.26,0,0.56],
  "volatility_rank": [0.06,0.06,0.07]
}
```

</details>

### 17. Breadth-conditioned confirmation

Wave 4, V1 trial `8cfd36c5190d48f4a839fec5b43bcf94`.

**Hypothesis.** When participation broadens, a quiet turnover baseline can help distinguish sustained near-high leadership from transient activity.

**Regime prediction.** `dispersion:high>low` (hit: true).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":1,"volatility_target":0.95}`

```python
def f(X):
    h = rolling_mean(X["drawdown_60_rank"], 20)
    v = rolling_mean(X["volatility_rank"], 20)
    t = rolling_mean(X["turnover_rank"], 30)
    return fillna(h - 1.5 * v - 0.65 * X["breadth_percentile"] * t, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.08,-0.45,0.22],
  "breadth_low": [-0.24,-0.66,0.08],
  "breadth_mid": [0.21,0.02,0.42],
  "cluster_hhi": [0.3,0.28,0.33],
  "commission_tax": [0.0009,0.0008,0.001],
  "delay_delta": [0,-0.09,0.06],
  "dispersion_high": [0.2,-0.15,0.52],
  "dispersion_low": [-0.23,-0.55,0.11],
  "dispersion_mid": [-0.19,-0.44,0.11],
  "double_cost_delta": [-0.13,-0.2,-0.06],
  "excess_cagr_band": [-0.1,-0.05,-0.2,0.15],
  "excess_dd_duration_frac": [0.8,0.25,0.9],
  "excess_gross_sharpe": [2.3,1.6,3.3],
  "excess_max_dd": [0.66,0.31,0.8],
  "excess_sharpe": [-0.2,-0.9,0.7],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.15,0.14,0.16],
  "holding_p25": [1,1,2],
  "holding_p50": [4,4,5],
  "holding_p75": [12,10,14],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.42,0.4,0.44],
  "monotonicity": [0,-0.03,0.05],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.03,0.04],
  "rank_ic_10": [0.05,0.03,0.07],
  "rank_ic_20": [0.07,0.04,0.09],
  "rank_ic_5": [0.05,0.03,0.06],
  "rank_ic_60": [0.1,0.07,0.13],
  "size_rank": [0.42,0.4,0.45],
  "slippage": [0.0011,0.001,0.0012],
  "t1_retention": [0,0,0],
  "top5_weight": [0.82,0.78,0.86],
  "turnover": [108.83,100.15,120.47],
  "underwater_1_5": [0,0,0.05],
  "underwater_21_plus": [0.9,0.8,0.9],
  "underwater_6_20": [0.05,0,0.05],
  "volatility_high": [0.06,-0.29,0.41],
  "volatility_low": [-0.09,-0.38,0.26],
  "volatility_mid": [-0.08,-0.31,0.26],
  "volatility_rank": [0.04,0.03,0.04]
}
```

</details>

### 18. Slow breakout with recent confirmation

Wave 4, V1 trial `d3f23977d9c34d59ab03749794ffaf39`.

**Hypothesis.** A slow breakout with a smaller recent near-high confirmation term can keep a daily portfolio responsive while preserving stable leadership.

**Regime prediction.** `breadth:low>high` (hit: true).

**Construction.** `{"mode":"long_only","top_k":5,"weight_cap":0.35,"rebalance_step":1,"volatility_target":0.95}`

```python
def f(X):
    h = rolling_mean(X["drawdown_60_rank"], 45)
    s = rolling_mean(X["drawdown_20_rank"], 10)
    v = rolling_mean(X["volatility_rank"], 35)
    return fillna(0.75 * h + 0.25 * s - 1.75 * v, 0)
```

<details><summary>Complete V1 metric arrays</summary>

```json
{
  "breadth_high": [-0.06,-0.42,0.28],
  "breadth_low": [0.64,0.26,1.01],
  "breadth_mid": [0.43,0.22,0.7],
  "cluster_hhi": [0.38,0.36,0.41],
  "commission_tax": [0.0002,0.0002,0.0002],
  "delay_delta": [0,-0.03,0.04],
  "dispersion_high": [0.58,0.31,0.86],
  "dispersion_low": [0.18,-0.09,0.52],
  "dispersion_mid": [0.14,-0.16,0.45],
  "double_cost_delta": [-0.06,-0.07,-0.06],
  "excess_cagr_band": [0.35,0.4,0.15,0.65],
  "excess_dd_duration_frac": [0.3,0.05,0.35],
  "excess_gross_sharpe": [2.2,1.4,3],
  "excess_max_dd": [0.2,0.16,0.35],
  "excess_sharpe": [1.7,0.8,2.4],
  "halt_fraction": [0,0,0],
  "holding_hhi": [0.18,0.17,0.19],
  "holding_p25": [6,6,7],
  "holding_p50": [17,14,19],
  "holding_p75": [41,35,47],
  "limit_rejection": [0,0,0],
  "momentum_rank": [0.48,0.45,0.5],
  "monotonicity": [-0.01,-0.05,0.03],
  "neighbor_delta": [0,0,0],
  "rank_ic_1": [0.03,0.02,0.04],
  "rank_ic_10": [0.05,0.03,0.07],
  "rank_ic_20": [0.06,0.04,0.09],
  "rank_ic_5": [0.04,0.03,0.06],
  "rank_ic_60": [0.1,0.06,0.12],
  "size_rank": [0.74,0.71,0.77],
  "slippage": [0.0003,0.0002,0.0003],
  "t1_retention": [0,0,0],
  "top5_weight": [0.93,0.89,0.97],
  "turnover": [26.21,23.18,29.75],
  "underwater_1_5": [0.05,0,0.1],
  "underwater_21_plus": [0.7,0.55,0.85],
  "underwater_6_20": [0.1,0.05,0.2],
  "volatility_high": [0.46,0.21,0.75],
  "volatility_low": [0.33,0.13,0.54],
  "volatility_mid": [0.22,-0.08,0.51],
  "volatility_rank": [0.03,0.02,0.03]
}
```

</details>

## Budget reconciliation

| Reading | V1 remaining | V2 remaining | C5 |
|---|---:|---:|---:|
| Opening | 18 | 6 | 378 |
| Closing | 0 | 0 | 402 |

The campaign consumed 18 V1 queries and six V2 queries. C5 increased by 24. All 24 trial IDs are distinct.
