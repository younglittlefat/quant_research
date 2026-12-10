# Blind proposer log — r106a-main-steady-cash

Status: complete blind proposal work; 18/18 V1 and 6/6 V2 calls completed. All six exact V2 replays returned `threshold: fail`. Eligible finalists: **0**. No seal, unseal, V3, account verification, integration, commit, or cleanup was performed.

## Scope and evidence boundary

Only the five authorized `blind-r106a` oracle tools were eligible; tools actually invoked were schema, budget, submit_wave, and get_feedback. Tool-name discovery was used only for this server. No shell, repository/source/report reads, Git, database, environment inspection, web, date/ticker/asset-count inference, sibling results, or delegation was used. The only non-oracle mutation is this report. The report path is supplied by the brief; it is not inferred from data.

The assigned family is persistent, low-crowding, multi-horizon steady leadership with cluster-relative agreement. Six mechanism hypotheses were explored: H1 cross-horizon bottleneck agreement; H2 time-persistent leadership floor; H3 signed volatility-scaled direction; H4 rank-path stability; H5 market-participation eligibility; H6 net-to-absolute directional efficiency. Construction controls, paired cash gates, and joint mechanisms are explicitly variants and are not counted as additional independent hypotheses. These are distinctions within this local blind exercise, not claims of historical novelty.

The common initial construction was long_only, top_k=8, rebalance_step=20, volatility_target=1.0, weight_cap=0.2, cash_gate=positive_score. Cash gate off controls were exact-code pairs. Scores use natural directional zero, centered rank leadership, or negative eligibility sentinels; no positive offset was added to bypass gating. Every return ends with `fillna(s,-999.0)`. No future feature, asset identity, calendar branch, all-sample normalization, imports, loops, or disallowed syntax was used. Oracle reported no invalid submissions.

Rank/percentile midpoint 0.5 was a declared modeling convention: schema exposed field names and menu but no unit/scaling documentation. `vol_scaled_return` direction was used according to its anonymous field name; its provider semantics were not independently inspected. This is an interpretation limitation. The fixed independent Base was never changed or gated.

## Public schema and budget receipts

Schema:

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
    "cash_gate": [
      "off",
      "positive_score"
    ],
    "mode": [
      "long_only"
    ],
    "rebalance_step": [
      10,
      20
    ],
    "top_k": [
      5,
      8,
      10
    ],
    "volatility_target": [
      0.5,
      1
    ],
    "weight_cap": [
      0.2,
      0.35
    ]
  },
  "budgets": {
    "V1": 18,
    "V2": 6
  },
  "tags": {
    "asset_class": "equity",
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

Initial:

```json
{
  "remaining": {
    "V1": 18,
    "V2": 6
  },
  "C5": 534,
  "V0": "unlimited"
}
```

After 10 V1:

```json
{
  "remaining": {
    "V1": 8,
    "V2": 6
  },
  "C5": 544,
  "V0": "unlimited"
}
```

After 18 V1:

```json
{
  "remaining": {
    "V1": 0,
    "V2": 6
  },
  "C5": 552,
  "V0": "unlimited"
}
```

Final:

```json
{
  "remaining": {
    "V1": 0,
    "V2": 0
  },
  "C5": 558,
  "V0": "unlimited"
}
```

Local completed attempts reconcile as 18 V1 + 6 V2. C5 is recorded exactly as returned; no interpretation of unseen history is attempted. No V0 submissions, retries, duplicate-definition resubmissions, timeouts, or operational errors occurred. Running async calls were resumed with the same cell rather than resubmitted. Elapsed research/machine time is unavailable from these public receipts and is not filled with zero.

## Feedback notation and selection

`excess_cagr_band` arrays are reproduced exactly. The first two entries are used as the public bucket bounds for the brief's lower-edge ordering; the remaining returned bounds are kept separate. No exact CAGR, absolute strategy CAGR, confidence level, dates, exposure, private counts, or account path is inferred. Other metric tuples are also preserved verbatim; reported centers are coarse public feedback, not exact estimates. Cost and delay deltas do not alone prove stressed net returns remain above Base. V2 provides only `threshold: fail`, without failure decomposition or public V2 financial metrics.

V2 selection was frozen before the first V2 response: H6_breadth_joint, H3_breadth_cluster_confirm, H3_breadth_joint_off, H3_breadth_joint, H3_breadth_top10, H3_direction. Ranking used V1 bucket lower edge, then public excess-Sharpe center. In the remaining tied [0.10,0.15]/0.6 set, H3_direction was retained for its lower returned drawdown center and as a direction-without-breadth control; this is not a claim of statistically significant superiority. Off versus positive_score are distinct construction choices, and no absent/off equivalent was duplicated. Six V2 calls were submitted as 3+3, with all code, construction, hypothesis, and prediction replayed exactly from V1.

## Pre-wave decision record

### Wave 1 — V1

Definitions: H1_consensus, H2_endurance, H3_direction, H4_stability, H5_breadth.

Five mechanism hypotheses at common construction: cross-horizon bottleneck consensus; temporal endurance; signed volatility-scaled directional persistence; rank-path stability; broad participation gating. Rank/percentile neutral 0.5 is a declared modeling convention because schema supplies names but no scaling documentation.

### Wave 2 — V1

Definitions: H3_direction_off, H5_breadth_off, H6_directional_efficiency, H3_rank_after_direction, H5_persistent_breadth.

H3 and H5 led first wave with excess-CAGR public bucket [0.10,0.15], versus [0,0.05] for H1/H2/H4. Both had excess-Sharpe reported center 0.6, with wide intervals; H5 prediction failed. Test paired cash-gate off definitions, directional efficiency, direction-gated consensus ranking, and persistent breadth. These are paired controls or explicitly labeled variants except H6's net/path direction-efficiency hypothesis.

### Wave 3 — V1

Definitions: H3_top5, H6_top5, H3_step10, H3_breadth_joint.

H3/H5 gate on/off pairs share public primary centers and buckets, so no measured gate advantage is claimed. H6 matched leading [0.10,0.15] bucket; stricter persistent breadth dropped to [0.05,0.10], and rank-after-direction to [0,0.05]. Test a single top-5 concentration variant for each directional leader, one H3 step-10 responsiveness variant, and a joint H3/breadth eligibility formula. Construction changes are variants, not mechanisms.

### Wave 4 — V1

Definitions: H3_breadth_joint_off, H6_breadth_joint, H3_breadth_top10, H3_breadth_cluster_confirm.

H3 plus breadth advanced to public CAGR bucket [0.20,0.25], wider returned bounds [0.05,0.45], Sharpe [1.2,0.5,1.8], double-cost delta [-0.02,-0.03,-0.01], delay [0.04,0.01,0.08]. Its declared breadth prediction failed, so no explanatory success is claimed. Concentration and step-10 variants declined to [0.05,0.10]. Final four slots test a paired off control, path efficiency plus breadth, top-10 diversification, and strict cluster confirmation, all labeled variants rather than new independent mechanisms.

### Wave 5 — V2

Definitions: H6_breadth_joint, H3_breadth_cluster_confirm, H3_breadth_joint_off.

Freeze all six V2 choices before any V2 feedback: H6_breadth_joint, H3_breadth_cluster_confirm, H3_breadth_joint_off, H3_breadth_joint, H3_breadth_top10, H3_direction. Ordered first by V1 bucket lower edge then public excess-Sharpe center. H3_direction wins the remaining tied [0.10,0.15]/0.6 group on lower returned drawdown center and directional control interpretability; no statistically significant superiority is claimed. Gate off versus positive_score are distinct full definitions; no absent/off duplicate exists. Submit first three exactly.

### Wave 6 — V2

Definitions: H3_breadth_joint, H3_breadth_top10, H3_direction.

First V2 batch returned threshold: fail for H6_breadth_joint, H3_breadth_cluster_confirm and H3_breadth_joint_off, with no decomposition. Execute the remaining three definitions already frozen before V2; no adaptive substitution, formula edit or prediction change.

## V1 attempt index

| # | Definition | Trial ID | CAGR band (raw) | Excess Sharpe (raw) | Prediction hit |
| --- | --- | --- | --- | --- | --- |
| 1 | H1_consensus | `582e438dc3c14d03958a887378799df8` | [0,0.05,-0.15,0.2] | [0.2,-0.5,0.9] | false |
| 2 | H2_endurance | `30adb4d8b9bd4d49be81137f5e38077a` | [0,0.05,-0.15,0.25] | [0.2,-0.4,1] | false |
| 3 | H3_direction | `eb262716e2e845128784377356c3ff32` | [0.1,0.15,-0.05,0.35] | [0.6,-0.1,1.3] | true |
| 4 | H4_stability | `83082643a01947819392dd619607c27f` | [0,0.05,-0.15,0.25] | [0.3,-0.5,0.9] | false |
| 5 | H5_breadth | `5d6871db86ac4fe5b1ca1ff97272b2ec` | [0.1,0.15,-0.05,0.3] | [0.6,0,1.3] | false |
| 6 | H3_direction_off | `3ee6fa116a924cf08f85265007a08ffb` | [0.1,0.15,-0.1,0.35] | [0.6,-0.2,1.4] | true |
| 7 | H5_breadth_off | `2af6e2d420c44bef95ddf90585a29b46` | [0.1,0.15,-0.05,0.3] | [0.6,-0.1,1.3] | false |
| 8 | H6_directional_efficiency | `584f9b5e490d446e9236959de1a1dd8f` | [0.1,0.15,-0.1,0.4] | [0.6,-0.2,1.5] | true |
| 9 | H3_rank_after_direction | `ae81e65351134f45b99adb42fc79620c` | [0,0.05,-0.2,0.25] | [0.1,-0.7,1] | true |
| 10 | H5_persistent_breadth | `f5cc026e35fa4b23aebe446576aff8a5` | [0.05,0.1,-0.1,0.3] | [0.5,-0.2,1.3] | false |
| 11 | H3_top5 | `e36f5e298baf4b93bfc49bf40382cf30` | [0.05,0.1,-0.15,0.25] | [0.4,-0.3,1] | true |
| 12 | H6_top5 | `d6e26faceb6e49bab5175d2daf99522d` | [0.05,0.1,-0.1,0.3] | [0.5,-0.1,1.2] | false |
| 13 | H3_step10 | `b7a1193e897d404e951b93192569c686` | [0.05,0.1,-0.15,0.25] | [0.4,-0.4,1] | true |
| 14 | H3_breadth_joint | `e0f994f38fe44e29b0650dc9bf608949` | [0.2,0.25,0.05,0.45] | [1.2,0.5,1.8] | false |
| 15 | H3_breadth_joint_off | `f3177decb6644c36944017636ef7ba29` | [0.2,0.25,0.1,0.45] | [1.2,0.6,1.8] | false |
| 16 | H6_breadth_joint | `3f0843005b3346bd87c05128b06663ee` | [0.25,0.3,0.1,0.5] | [1.3,0.6,2] | false |
| 17 | H3_breadth_top10 | `66da5f90bf5243a9950663135a418d0a` | [0.2,0.25,0,0.35] | [1.1,0.3,1.6] | false |
| 18 | H3_breadth_cluster_confirm | `0fb1f59aafb84431ab85a257655974a8` | [0.25,0.3,0.1,0.45] | [1.2,0.6,1.8] | true |

## V2 exact replay index

| # | Definition | V1 # | V2 trial ID | Exact public outcome |
| --- | --- | --- | --- | --- |
| 1 | H6_breadth_joint | 16 | `d2b99f9b9e1c44f29aa54be3b738f1f7` | fail |
| 2 | H3_breadth_cluster_confirm | 18 | `0e0f750592ba4dcb89b6b88533653a4b` | fail |
| 3 | H3_breadth_joint_off | 15 | `226bcfbf751242e5984a24f6fdb3bed0` | fail |
| 4 | H3_breadth_joint | 14 | `6b259b4725cd4c88b864899ecefcd734` | fail |
| 5 | H3_breadth_top10 | 17 | `492ea603d9f04446b54dc2747e603d03` | fail |
| 6 | H3_direction | 3 | `11faa851450b496ba82a60f1f0374de9` | fail |

## Attempt records — complete definitions and public feedback

The oracle did not expose a separate `spec_id` in schema, submission replies, or the queried H3 feedback. For every attempt below, **spec ID: not supplied by oracle**. Local labels are not invented oracle spec IDs. Trial IDs and the complete submitted definitions provide the available mapping for Root; Root can resolve registered spec identifiers through its authorized integration process.

### V1-01 — H1_consensus

Trial ID: `582e438dc3c14d03958a887378799df8`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Weakest-link multi-horizon leadership: require slow 20/60 return-rank and cluster-relative agreement, penalizing crowded turnover above its rank midpoint. Sustained consensus is the mechanism; positive score means all leadership components clear a common neutral threshold after crowding.

Regime prediction (exact submitted string): `dispersion:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],10)
    t = rolling_mean(X['turnover_rank'],20)
    s = minimum(minimum(a,b),c) - 0.5 - 0.15 * maximum(t - 0.5,0.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      0.69,
      0.38,
      1.03
    ],
    "breadth_low": [
      -0.66,
      -0.94,
      -0.3
    ],
    "breadth_mid": [
      0.07,
      -0.19,
      0.42
    ],
    "cluster_hhi": [
      0.2,
      0.19,
      0.21
    ],
    "commission_tax": [
      0.0001,
      0.0001,
      0.0001
    ],
    "delay_delta": [
      0.02,
      -0.03,
      0.08
    ],
    "dispersion_high": [
      -0.19,
      -0.4,
      0.09
    ],
    "dispersion_low": [
      0.04,
      -0.17,
      0.28
    ],
    "dispersion_mid": [
      0.34,
      0.1,
      0.65
    ],
    "double_cost_delta": [
      -0.05,
      -0.07,
      -0.02
    ],
    "excess_cagr_band": [
      0,
      0.05,
      -0.15,
      0.2
    ],
    "excess_dd_duration_frac": [
      0.5,
      0.2,
      0.9
    ],
    "excess_gross_sharpe": [
      0.5,
      -0.1,
      1.3
    ],
    "excess_max_dd": [
      0.37,
      0.29,
      0.73
    ],
    "excess_sharpe": [
      0.2,
      -0.5,
      0.9
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.09,
      0.09,
      0.1
    ],
    "holding_p25": [
      6,
      6,
      6
    ],
    "holding_p50": [
      11,
      11,
      11
    ],
    "holding_p75": [
      16,
      16,
      16
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.41,
      0.4,
      0.43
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
      -0.01,
      -0.01,
      0
    ],
    "rank_ic_10": [
      -0.02,
      -0.03,
      0
    ],
    "rank_ic_20": [
      -0.02,
      -0.04,
      0
    ],
    "rank_ic_5": [
      -0.01,
      -0.02,
      0
    ],
    "rank_ic_60": [
      -0.01,
      -0.03,
      0.01
    ],
    "size_rank": [
      0.42,
      0.4,
      0.44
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
      0.58,
      0.57,
      0.6
    ],
    "turnover": [
      20.05,
      19.38,
      20.64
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
      0,
      0,
      0.1
    ],
    "volatility_high": [
      0.01,
      -0.3,
      0.32
    ],
    "volatility_low": [
      0.01,
      -0.27,
      0.23
    ],
    "volatility_mid": [
      0.08,
      -0.18,
      0.42
    ],
    "volatility_rank": [
      0.61,
      0.58,
      0.64
    ]
  },
  "prediction_hit": false
}
```

Assessment: Cross-horizon/cluster bottleneck consensus stayed in [0.00,0.05]. Double-cost drag is wholly negative and delay bounds cross zero. Declared high-dispersion preference failed; do not treat a neutral neighbor tuple as proof of robustness.

### V1-02 — H2_endurance

Trial ID: `30adb4d8b9bd4d49be81137f5e38077a`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Leadership endurance: the weakest current versus ten-observation-lagged slow return ranking is rewarded, with slow cluster confirmation and crowding discount. This tests survival of leadership rather than its instantaneous level or a breakout event.

Regime prediction (exact submitted string): `volatility:low>high`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    p = minimum(minimum(a,shift(a,10)),minimum(b,shift(b,10)))
    s = p - 0.5 + 0.2 * (c - 0.5) - 0.15 * maximum(t - 0.5,0.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      0.63,
      0.27,
      1.04
    ],
    "breadth_low": [
      -0.75,
      -1.13,
      -0.28
    ],
    "breadth_mid": [
      0.27,
      -0.06,
      0.58
    ],
    "cluster_hhi": [
      0.2,
      0.19,
      0.22
    ],
    "commission_tax": [
      0.0001,
      0.0001,
      0.0001
    ],
    "delay_delta": [
      -0.04,
      -0.11,
      0.03
    ],
    "dispersion_high": [
      -0.03,
      -0.32,
      0.32
    ],
    "dispersion_low": [
      0.04,
      -0.18,
      0.34
    ],
    "dispersion_mid": [
      0.19,
      -0.06,
      0.43
    ],
    "double_cost_delta": [
      -0.04,
      -0.06,
      -0.01
    ],
    "excess_cagr_band": [
      0,
      0.05,
      -0.15,
      0.25
    ],
    "excess_dd_duration_frac": [
      0.6,
      0.2,
      0.9
    ],
    "excess_gross_sharpe": [
      0.5,
      -0.1,
      1.3
    ],
    "excess_max_dd": [
      0.59,
      0.28,
      0.74
    ],
    "excess_sharpe": [
      0.2,
      -0.4,
      1
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.09,
      0.09,
      0.1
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
      0.41,
      0.39,
      0.43
    ],
    "monotonicity": [
      0,
      -0.04,
      0.05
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
      0
    ],
    "rank_ic_20": [
      -0.01,
      -0.03,
      0.01
    ],
    "rank_ic_5": [
      -0.01,
      -0.02,
      0
    ],
    "rank_ic_60": [
      0,
      -0.02,
      0.02
    ],
    "size_rank": [
      0.45,
      0.42,
      0.48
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
      0.57,
      0.55,
      0.59
    ],
    "turnover": [
      18.7,
      17.74,
      19.61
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
      0.23,
      -0.1,
      0.59
    ],
    "volatility_low": [
      -0.12,
      -0.32,
      0.15
    ],
    "volatility_mid": [
      0.03,
      -0.25,
      0.36
    ],
    "volatility_rank": [
      0.64,
      0.61,
      0.67
    ]
  },
  "prediction_hit": false
}
```

Assessment: Temporal endurance stayed in [0.00,0.05]. Delay center is negative and its interval crosses zero; double-cost drag is negative. Low-volatility prediction failed. Persistence alone did not improve the primary public ordering.

### V1-03 — H3_direction

Trial ID: `eb262716e2e845128784377356c3ff32`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Persistent volatility-scaled direction: the weakest 20/60-window average volatility-scaled return supplies an economically directional zero, with cluster agreement and low crowding scaling its strength; slow rank leadership must also exceed neutral. This distinguishes positive directional persistence from merely winning relative ranks in falling markets.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      0.24,
      -0.08,
      0.6
    ],
    "breadth_low": [
      -0.09,
      -0.41,
      0.24
    ],
    "breadth_mid": [
      0.22,
      -0.05,
      0.56
    ],
    "cluster_hhi": [
      0.2,
      0.19,
      0.21
    ],
    "commission_tax": [
      0.0001,
      0.0001,
      0.0001
    ],
    "delay_delta": [
      0.03,
      -0.02,
      0.09
    ],
    "dispersion_high": [
      -0.02,
      -0.27,
      0.31
    ],
    "dispersion_low": [
      0.19,
      -0.13,
      0.47
    ],
    "dispersion_mid": [
      0.28,
      0.06,
      0.63
    ],
    "double_cost_delta": [
      -0.04,
      -0.06,
      -0.03
    ],
    "excess_cagr_band": [
      0.1,
      0.15,
      -0.05,
      0.35
    ],
    "excess_dd_duration_frac": [
      0.2,
      0.1,
      0.9
    ],
    "excess_gross_sharpe": [
      0.9,
      0.2,
      1.6
    ],
    "excess_max_dd": [
      0.29,
      0.22,
      0.68
    ],
    "excess_sharpe": [
      0.6,
      -0.1,
      1.3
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
      17,
      18
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.42,
      0.4,
      0.44
    ],
    "monotonicity": [
      0.04,
      0.02,
      0.08
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.02,
      -0.02,
      -0.01
    ],
    "rank_ic_10": [
      -0.04,
      -0.05,
      -0.02
    ],
    "rank_ic_20": [
      -0.04,
      -0.06,
      -0.02
    ],
    "rank_ic_5": [
      -0.03,
      -0.04,
      -0.02
    ],
    "rank_ic_60": [
      -0.04,
      -0.06,
      -0.02
    ],
    "size_rank": [
      0.36,
      0.33,
      0.38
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
      0.57,
      0.55,
      0.6
    ],
    "turnover": [
      18.51,
      17.43,
      19.66
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.7,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.15
    ],
    "volatility_high": [
      0.13,
      -0.16,
      0.4
    ],
    "volatility_low": [
      0.25,
      -0.09,
      0.57
    ],
    "volatility_mid": [
      0.02,
      -0.24,
      0.35
    ],
    "volatility_rank": [
      0.57,
      0.54,
      0.61
    ]
  },
  "prediction_hit": true
}
```

Assessment: Signed slow direction reached [0.10,0.15], with wider bounds crossing zero. Delay bounds cross zero, cost drag is negative, and breadth prediction hit. Negative returned rank-IC tuples limit a stock-selection interpretation; no absolute return claim follows.

### V1-04 — H4_stability

Trial ID: `83082643a01947819392dd619607c27f`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Stable leadership path: penalize repeated short-lag changes in medium-term return ranking while rewarding slow multi-horizon and cluster agreement and avoiding crowding. Rank-path stability, rather than a single lagged minimum, identifies steady leaders.

Regime prediction (exact submitted string): `volatility:low>high`.

Signal code (exact submitted string):

```python
def f(X):
    r = X['return_20_rank']
    a = rolling_mean(r,20)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    q = rolling_mean(abs(r - shift(r,5)),20)
    s = 0.5 * (a + b) - 0.5 + 0.2 * (c - 0.5) - 0.5 * q - 0.15 * maximum(t - 0.5,0.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      0.47,
      0.18,
      0.85
    ],
    "breadth_low": [
      -0.44,
      -0.79,
      -0.07
    ],
    "breadth_mid": [
      0.16,
      -0.13,
      0.45
    ],
    "cluster_hhi": [
      0.19,
      0.18,
      0.2
    ],
    "commission_tax": [
      0.0001,
      0.0001,
      0.0001
    ],
    "delay_delta": [
      0,
      -0.07,
      0.06
    ],
    "dispersion_high": [
      0,
      -0.34,
      0.29
    ],
    "dispersion_low": [
      0.1,
      -0.17,
      0.38
    ],
    "dispersion_mid": [
      0.15,
      -0.17,
      0.39
    ],
    "double_cost_delta": [
      -0.05,
      -0.07,
      -0.03
    ],
    "excess_cagr_band": [
      0,
      0.05,
      -0.15,
      0.25
    ],
    "excess_dd_duration_frac": [
      0.6,
      0.2,
      0.9
    ],
    "excess_gross_sharpe": [
      0.6,
      -0.2,
      1.2
    ],
    "excess_max_dd": [
      0.65,
      0.28,
      0.72
    ],
    "excess_sharpe": [
      0.3,
      -0.5,
      0.9
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.09,
      0.09,
      0.09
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
      17,
      17
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.4,
      0.38,
      0.42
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
      -0.01,
      -0.02,
      0
    ],
    "rank_ic_10": [
      -0.03,
      -0.04,
      -0.01
    ],
    "rank_ic_20": [
      -0.03,
      -0.06,
      0
    ],
    "rank_ic_5": [
      -0.02,
      -0.03,
      -0.01
    ],
    "rank_ic_60": [
      -0.02,
      -0.05,
      0
    ],
    "size_rank": [
      0.41,
      0.39,
      0.43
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
      0.57,
      0.55,
      0.58
    ],
    "turnover": [
      18.14,
      17.34,
      18.96
    ],
    "underwater_1_5": [
      0.05,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.85,
      0.75,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.1
    ],
    "volatility_high": [
      0.25,
      -0.17,
      0.57
    ],
    "volatility_low": [
      -0.05,
      -0.35,
      0.21
    ],
    "volatility_mid": [
      0,
      -0.29,
      0.26
    ],
    "volatility_rank": [
      0.64,
      0.6,
      0.66
    ]
  },
  "prediction_hit": false
}
```

Assessment: Rank-path stability stayed in [0.00,0.05]. Both delay and Sharpe uncertainty span zero; cost drag remains negative. Low-volatility prediction failed, so path smoothing was not supported as an improvement.

### V1-05 — H5_breadth

Trial ID: `5d6871db86ac4fe5b1ca1ff97272b2ec`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Participation-dependent steady leadership: invest only when smoothed market breadth is above its neutral percentile and slow medium/long-horizon leadership agrees with cluster-relative strength. The cash decision tests whether broad participation makes sustained leadership economically investable.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    m = rolling_mean(X['breadth_percentile'],20)
    r = minimum(a,b) - 0.5 + 0.2 * (c - 0.5) - 0.15 * maximum(t - 0.5,0.0)
    s = where(m > 0.5,r,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      -0.5,
      -0.86,
      -0.16
    ],
    "breadth_low": [
      0.66,
      0.19,
      1.02
    ],
    "breadth_mid": [
      0.22,
      0,
      0.42
    ],
    "cluster_hhi": [
      0.09,
      0.08,
      0.12
    ],
    "commission_tax": [
      0.0001,
      0,
      0.0001
    ],
    "delay_delta": [
      0.01,
      -0.03,
      0.06
    ],
    "dispersion_high": [
      0.23,
      -0.03,
      0.5
    ],
    "dispersion_low": [
      -0.08,
      -0.4,
      0.2
    ],
    "dispersion_mid": [
      0.15,
      -0.07,
      0.38
    ],
    "double_cost_delta": [
      -0.04,
      -0.05,
      -0.02
    ],
    "excess_cagr_band": [
      0.1,
      0.15,
      -0.05,
      0.3
    ],
    "excess_dd_duration_frac": [
      0.6,
      0.1,
      0.9
    ],
    "excess_gross_sharpe": [
      0.8,
      0.2,
      1.4
    ],
    "excess_max_dd": [
      0.43,
      0.2,
      0.53
    ],
    "excess_sharpe": [
      0.6,
      0,
      1.3
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.04,
      0.04,
      0.05
    ],
    "holding_p25": [
      6,
      5,
      6
    ],
    "holding_p50": [
      11,
      10,
      12
    ],
    "holding_p75": [
      16,
      15,
      16
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.19,
      0.16,
      0.23
    ],
    "monotonicity": [
      0,
      -0.02,
      0.02
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.01,
      -0.01,
      0
    ],
    "rank_ic_10": [
      -0.01,
      -0.03,
      0
    ],
    "rank_ic_20": [
      -0.01,
      -0.02,
      0.01
    ],
    "rank_ic_5": [
      -0.01,
      -0.02,
      0
    ],
    "rank_ic_60": [
      0,
      -0.01,
      0.01
    ],
    "size_rank": [
      0.19,
      0.16,
      0.23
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
      0.26,
      0.22,
      0.31
    ],
    "turnover": [
      9.23,
      8.04,
      11.21
    ],
    "underwater_1_5": [
      0.05,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.8,
      0.65,
      0.9
    ],
    "underwater_6_20": [
      0.1,
      0,
      0.15
    ],
    "volatility_high": [
      0.18,
      -0.11,
      0.44
    ],
    "volatility_low": [
      0.16,
      -0.02,
      0.32
    ],
    "volatility_mid": [
      0.05,
      -0.17,
      0.31
    ],
    "volatility_rank": [
      0.31,
      0.26,
      0.37
    ]
  },
  "prediction_hit": false
}
```

Assessment: Breadth-gated rank leadership reached [0.10,0.15], but the declared breadth-high preference failed and returned breadth-low behavior is stronger. Cost drag remains negative and delay spans zero. This cannot establish the hypothesized economic attribution.

### V1-06 — H3_direction_off

Trial ID: `3ee6fa116a924cf08f85265007a08ffb`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "off"
}
```

Hypothesis (exact submitted string):

Persistent volatility-scaled direction: the weakest 20/60-window average volatility-scaled return supplies an economically directional zero, with cluster agreement and low crowding scaling its strength; slow rank leadership must also exceed neutral. This distinguishes positive directional persistence from merely winning relative ranks in falling markets.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      0.24,
      -0.12,
      0.58
    ],
    "breadth_low": [
      -0.09,
      -0.45,
      0.2
    ],
    "breadth_mid": [
      0.22,
      -0.09,
      0.57
    ],
    "cluster_hhi": [
      0.2,
      0.19,
      0.21
    ],
    "commission_tax": [
      0.0001,
      0.0001,
      0.0001
    ],
    "delay_delta": [
      0.03,
      -0.03,
      0.09
    ],
    "dispersion_high": [
      -0.02,
      -0.28,
      0.27
    ],
    "dispersion_low": [
      0.19,
      -0.13,
      0.49
    ],
    "dispersion_mid": [
      0.28,
      0.04,
      0.61
    ],
    "double_cost_delta": [
      -0.04,
      -0.06,
      -0.03
    ],
    "excess_cagr_band": [
      0.1,
      0.15,
      -0.1,
      0.35
    ],
    "excess_dd_duration_frac": [
      0.2,
      0.15,
      0.9
    ],
    "excess_gross_sharpe": [
      0.9,
      0.2,
      1.7
    ],
    "excess_max_dd": [
      0.29,
      0.23,
      0.65
    ],
    "excess_sharpe": [
      0.6,
      -0.2,
      1.4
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
      17,
      18
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.42,
      0.39,
      0.44
    ],
    "monotonicity": [
      0.04,
      0.02,
      0.08
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.02,
      -0.02,
      -0.01
    ],
    "rank_ic_10": [
      -0.04,
      -0.05,
      -0.02
    ],
    "rank_ic_20": [
      -0.04,
      -0.06,
      -0.02
    ],
    "rank_ic_5": [
      -0.03,
      -0.04,
      -0.02
    ],
    "rank_ic_60": [
      -0.05,
      -0.07,
      -0.03
    ],
    "size_rank": [
      0.36,
      0.33,
      0.38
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
      0.57,
      0.54,
      0.59
    ],
    "turnover": [
      18.51,
      17.13,
      19.5
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.9,
      0.7,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.15
    ],
    "volatility_high": [
      0.13,
      -0.13,
      0.4
    ],
    "volatility_low": [
      0.25,
      -0.05,
      0.58
    ],
    "volatility_mid": [
      0.02,
      -0.28,
      0.35
    ],
    "volatility_rank": [
      0.57,
      0.53,
      0.59
    ]
  },
  "prediction_hit": true
}
```

Assessment: Exact H3 code with explicit gate off shares H3's primary public bucket and reported centers. Wider feedback differs. No advantage from cash_gate is demonstrated at public precision, and negative IC persists; do not infer identical private accounts.

### V1-07 — H5_breadth_off

Trial ID: `2af6e2d420c44bef95ddf90585a29b46`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "off"
}
```

Hypothesis (exact submitted string):

Participation-dependent steady leadership: invest only when smoothed market breadth is above its neutral percentile and slow medium/long-horizon leadership agrees with cluster-relative strength. The cash decision tests whether broad participation makes sustained leadership economically investable.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    m = rolling_mean(X['breadth_percentile'],20)
    r = minimum(a,b) - 0.5 + 0.2 * (c - 0.5) - 0.15 * maximum(t - 0.5,0.0)
    s = where(m > 0.5,r,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      -0.5,
      -0.87,
      -0.18
    ],
    "breadth_low": [
      0.66,
      0.28,
      1.09
    ],
    "breadth_mid": [
      0.22,
      -0.08,
      0.48
    ],
    "cluster_hhi": [
      0.09,
      0.08,
      0.12
    ],
    "commission_tax": [
      0.0001,
      0,
      0.0001
    ],
    "delay_delta": [
      0.01,
      -0.03,
      0.05
    ],
    "dispersion_high": [
      0.23,
      -0.01,
      0.52
    ],
    "dispersion_low": [
      -0.08,
      -0.4,
      0.15
    ],
    "dispersion_mid": [
      0.15,
      -0.11,
      0.36
    ],
    "double_cost_delta": [
      -0.04,
      -0.05,
      -0.02
    ],
    "excess_cagr_band": [
      0.1,
      0.15,
      -0.05,
      0.3
    ],
    "excess_dd_duration_frac": [
      0.6,
      0.15,
      0.8
    ],
    "excess_gross_sharpe": [
      0.8,
      0.1,
      1.5
    ],
    "excess_max_dd": [
      0.43,
      0.21,
      0.51
    ],
    "excess_sharpe": [
      0.6,
      -0.1,
      1.3
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.04,
      0.03,
      0.05
    ],
    "holding_p25": [
      6,
      5,
      7
    ],
    "holding_p50": [
      11,
      10,
      12
    ],
    "holding_p75": [
      16,
      15,
      17
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.19,
      0.15,
      0.23
    ],
    "monotonicity": [
      0,
      -0.05,
      0.06
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.02,
      -0.03,
      -0.01
    ],
    "rank_ic_10": [
      -0.03,
      -0.05,
      0
    ],
    "rank_ic_20": [
      -0.02,
      -0.05,
      0.01
    ],
    "rank_ic_5": [
      -0.03,
      -0.05,
      -0.01
    ],
    "rank_ic_60": [
      -0.01,
      -0.03,
      0.02
    ],
    "size_rank": [
      0.19,
      0.16,
      0.24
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
      0.26,
      0.22,
      0.32
    ],
    "turnover": [
      9.23,
      7.5,
      10.89
    ],
    "underwater_1_5": [
      0.05,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.8,
      0.65,
      0.9
    ],
    "underwater_6_20": [
      0.1,
      0,
      0.15
    ],
    "volatility_high": [
      0.18,
      -0.11,
      0.45
    ],
    "volatility_low": [
      0.16,
      -0.05,
      0.31
    ],
    "volatility_mid": [
      0.05,
      -0.2,
      0.33
    ],
    "volatility_rank": [
      0.31,
      0.25,
      0.38
    ]
  },
  "prediction_hit": false
}
```

Assessment: Exact H5 code with gate off likewise shares primary public bucket and centers. Broad-state prediction still failed. Gate behavior and causal cash attribution cannot be established from these coarse outputs.

### V1-08 — H6_directional_efficiency

Trial ID: `584f9b5e490d446e9236959de1a1dd8f`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Directional efficiency of persistent leadership: normalize 20/60-window net volatility-scaled direction by absolute movement over the same windows, take the weaker horizon, then scale by slow cluster agreement and low crowding while requiring medium/long rank leadership. This tests persistent direction per unit path travel rather than raw drift amplitude.

Regime prediction (exact submitted string): `volatility:low>high`.

Signal code (exact submitted string):

```python
def f(X):
    v = X['vol_scaled_return']
    a = rolling_mean(v,20) / (0.01 + rolling_mean(abs(v),20))
    b = rolling_mean(v,60) / (0.01 + rolling_mean(abs(v),60))
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      0.16,
      -0.23,
      0.51
    ],
    "breadth_low": [
      0.17,
      -0.2,
      0.58
    ],
    "breadth_mid": [
      0.11,
      -0.27,
      0.39
    ],
    "cluster_hhi": [
      0.2,
      0.18,
      0.21
    ],
    "commission_tax": [
      0.0001,
      0.0001,
      0.0001
    ],
    "delay_delta": [
      0.02,
      -0.03,
      0.07
    ],
    "dispersion_high": [
      0.13,
      -0.19,
      0.47
    ],
    "dispersion_low": [
      0.12,
      -0.14,
      0.38
    ],
    "dispersion_mid": [
      0.19,
      -0.14,
      0.44
    ],
    "double_cost_delta": [
      -0.04,
      -0.05,
      -0.03
    ],
    "excess_cagr_band": [
      0.1,
      0.15,
      -0.1,
      0.4
    ],
    "excess_dd_duration_frac": [
      0.2,
      0.1,
      0.9
    ],
    "excess_gross_sharpe": [
      1,
      0.2,
      1.8
    ],
    "excess_max_dd": [
      0.31,
      0.23,
      0.65
    ],
    "excess_sharpe": [
      0.6,
      -0.2,
      1.5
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
      17,
      18
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.42,
      0.39,
      0.44
    ],
    "monotonicity": [
      0.04,
      0.01,
      0.07
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.02,
      -0.03,
      -0.01
    ],
    "rank_ic_10": [
      -0.04,
      -0.05,
      -0.02
    ],
    "rank_ic_20": [
      -0.04,
      -0.06,
      -0.02
    ],
    "rank_ic_5": [
      -0.03,
      -0.04,
      -0.02
    ],
    "rank_ic_60": [
      -0.04,
      -0.06,
      -0.02
    ],
    "size_rank": [
      0.35,
      0.31,
      0.38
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
      0.57,
      0.54,
      0.59
    ],
    "turnover": [
      18.25,
      17.05,
      19.38
    ],
    "underwater_1_5": [
      0.05,
      0,
      0.1
    ],
    "underwater_21_plus": [
      0.85,
      0.65,
      0.9
    ],
    "underwater_6_20": [
      0.05,
      0,
      0.15
    ],
    "volatility_high": [
      0.11,
      -0.23,
      0.43
    ],
    "volatility_low": [
      0.19,
      -0.09,
      0.48
    ],
    "volatility_mid": [
      0.14,
      -0.18,
      0.39
    ],
    "volatility_rank": [
      0.52,
      0.48,
      0.55
    ]
  },
  "prediction_hit": true
}
```

Assessment: Net-to-absolute direction efficiency matched [0.10,0.15]. Low-volatility prediction hit, but broad bounds still cross zero and rank-IC remains negative. Efficiency did not yet improve the public primary bucket over raw direction.

### V1-09 — H3_rank_after_direction

Trial ID: `ae81e65351134f45b99adb42fc79620c`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Variant of signed-direction persistence: use positive multi-horizon volatility-scaled direction as an eligibility condition, then rank eligible assets by weakest-link slow medium/long and cluster-relative leadership with a crowding penalty. This separates directional cash timing from drift-amplitude ranking.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    v = minimum(rolling_mean(X['vol_scaled_return'],20),rolling_mean(X['vol_scaled_return'],60))
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(minimum(a,b),c) - 0.5 - 0.15 * maximum(t - 0.5,0.0)
    s = where(v > 0.0,r,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      0.35,
      0,
      0.65
    ],
    "breadth_low": [
      -0.4,
      -0.71,
      -0.03
    ],
    "breadth_mid": [
      0.13,
      -0.11,
      0.41
    ],
    "cluster_hhi": [
      0.18,
      0.17,
      0.19
    ],
    "commission_tax": [
      0.0001,
      0.0001,
      0.0001
    ],
    "delay_delta": [
      0.04,
      -0.05,
      0.12
    ],
    "dispersion_high": [
      -0.05,
      -0.29,
      0.31
    ],
    "dispersion_low": [
      0.01,
      -0.25,
      0.32
    ],
    "dispersion_mid": [
      0.15,
      -0.11,
      0.42
    ],
    "double_cost_delta": [
      -0.02,
      -0.04,
      0.01
    ],
    "excess_cagr_band": [
      0,
      0.05,
      -0.2,
      0.25
    ],
    "excess_dd_duration_frac": [
      0.5,
      0.2,
      0.9
    ],
    "excess_gross_sharpe": [
      0.5,
      -0.3,
      1.4
    ],
    "excess_max_dd": [
      0.41,
      0.28,
      0.76
    ],
    "excess_sharpe": [
      0.1,
      -0.7,
      1
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.09,
      0.08,
      0.09
    ],
    "holding_p25": [
      6,
      6,
      6
    ],
    "holding_p50": [
      11,
      11,
      11
    ],
    "holding_p75": [
      16,
      16,
      16
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.4,
      0.37,
      0.42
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
      -0.02,
      -0.03,
      -0.02
    ],
    "rank_ic_10": [
      -0.04,
      -0.04,
      -0.02
    ],
    "rank_ic_20": [
      -0.04,
      -0.05,
      -0.02
    ],
    "rank_ic_5": [
      -0.03,
      -0.04,
      -0.02
    ],
    "rank_ic_60": [
      -0.04,
      -0.06,
      -0.02
    ],
    "size_rank": [
      0.38,
      0.34,
      0.4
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
      0.56,
      0.53,
      0.58
    ],
    "turnover": [
      19.39,
      18.45,
      20.03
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
      -0.08,
      -0.36,
      0.28
    ],
    "volatility_low": [
      0.18,
      -0.15,
      0.45
    ],
    "volatility_mid": [
      0.01,
      -0.27,
      0.3
    ],
    "volatility_rank": [
      0.56,
      0.52,
      0.58
    ]
  },
  "prediction_hit": true
}
```

Assessment: Direction eligibility followed by rank-consensus scoring fell to [0.00,0.05]. Cost-delta bounds cross zero, but this does not rescue weak relative performance. Breadth prediction hit without improving the objective.

### V1-10 — H5_persistent_breadth

Trial ID: `f5cc026e35fa4b23aebe446576aff8a5`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Variant of participation-dependent leadership: require smoothed breadth above neutral both now and ten observations earlier before accepting slow medium/long leader scores with cluster confirmation and a crowding penalty. This tests sustained market participation and does not introduce breakout timing.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['return_20_rank'],10)
    b = rolling_mean(X['return_60_rank'],20)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    m = rolling_mean(X['breadth_percentile'],20)
    p = minimum(m,shift(m,10))
    r = minimum(a,b) - 0.5 + 0.2 * (c - 0.5) - 0.15 * maximum(t - 0.5,0.0)
    s = where(p > 0.5,r,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      -0.92,
      -1.24,
      -0.57
    ],
    "breadth_low": [
      1.03,
      0.64,
      1.4
    ],
    "breadth_mid": [
      0.19,
      0.01,
      0.42
    ],
    "cluster_hhi": [
      0.06,
      0.04,
      0.08
    ],
    "commission_tax": [
      0,
      0,
      0
    ],
    "delay_delta": [
      0.02,
      -0.02,
      0.06
    ],
    "dispersion_high": [
      0.33,
      0.1,
      0.57
    ],
    "dispersion_low": [
      -0.13,
      -0.46,
      0.11
    ],
    "dispersion_mid": [
      -0.05,
      -0.28,
      0.19
    ],
    "double_cost_delta": [
      -0.02,
      -0.03,
      -0.01
    ],
    "excess_cagr_band": [
      0.05,
      0.1,
      -0.1,
      0.3
    ],
    "excess_dd_duration_frac": [
      0.35,
      0.15,
      0.9
    ],
    "excess_gross_sharpe": [
      0.6,
      -0.1,
      1.4
    ],
    "excess_max_dd": [
      0.5,
      0.2,
      0.62
    ],
    "excess_sharpe": [
      0.5,
      -0.2,
      1.3
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.03,
      0.02,
      0.04
    ],
    "holding_p25": [
      6,
      5,
      7
    ],
    "holding_p50": [
      11,
      9,
      12
    ],
    "holding_p75": [
      16,
      14,
      16
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.13,
      0.09,
      0.16
    ],
    "monotonicity": [
      0.01,
      -0.01,
      0.03
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.01,
      -0.01,
      0
    ],
    "rank_ic_10": [
      -0.01,
      -0.02,
      0
    ],
    "rank_ic_20": [
      0,
      -0.01,
      0.01
    ],
    "rank_ic_5": [
      -0.01,
      -0.02,
      0
    ],
    "rank_ic_60": [
      0,
      -0.01,
      0.01
    ],
    "size_rank": [
      0.13,
      0.09,
      0.17
    ],
    "slippage": [
      0.0001,
      0,
      0.0001
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.18,
      0.13,
      0.22
    ],
    "turnover": [
      6.23,
      4.8,
      7.57
    ],
    "underwater_1_5": [
      0.05,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.8,
      0.7,
      0.9
    ],
    "underwater_6_20": [
      0.1,
      0,
      0.15
    ],
    "volatility_high": [
      0.16,
      -0.11,
      0.46
    ],
    "volatility_low": [
      0.2,
      0.03,
      0.38
    ],
    "volatility_mid": [
      -0.05,
      -0.35,
      0.15
    ],
    "volatility_rank": [
      0.21,
      0.15,
      0.26
    ]
  },
  "prediction_hit": false
}
```

Assessment: Persistent breadth eligibility fell to [0.05,0.10]. Broad-state prediction failed again. The lower returned turnover tuple and cost drag cannot establish an economic advantage, and no private exposure is inferred.

### V1-11 — H3_top5

Trial ID: `e36f5e298baf4b93bfc49bf40382cf30`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 5,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Persistent volatility-scaled direction: the weakest 20/60-window average volatility-scaled return supplies an economically directional zero, with cluster agreement and low crowding scaling its strength; slow rank leadership must also exceed neutral. This distinguishes positive directional persistence from merely winning relative ranks in falling markets.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      0.13,
      -0.23,
      0.58
    ],
    "breadth_low": [
      0.06,
      -0.42,
      0.57
    ],
    "breadth_mid": [
      0.12,
      -0.22,
      0.46
    ],
    "cluster_hhi": [
      0.26,
      0.25,
      0.28
    ],
    "commission_tax": [
      0.0001,
      0.0001,
      0.0001
    ],
    "delay_delta": [
      0.04,
      -0.03,
      0.12
    ],
    "dispersion_high": [
      0.05,
      -0.33,
      0.35
    ],
    "dispersion_low": [
      0.23,
      -0.1,
      0.53
    ],
    "dispersion_mid": [
      0.08,
      -0.28,
      0.38
    ],
    "double_cost_delta": [
      -0.05,
      -0.06,
      -0.03
    ],
    "excess_cagr_band": [
      0.05,
      0.1,
      -0.15,
      0.25
    ],
    "excess_dd_duration_frac": [
      0.4,
      0.15,
      0.9
    ],
    "excess_gross_sharpe": [
      0.7,
      0,
      1.3
    ],
    "excess_max_dd": [
      0.36,
      0.3,
      0.73
    ],
    "excess_sharpe": [
      0.4,
      -0.3,
      1
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.16,
      0.16,
      0.17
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
      17,
      17
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.44,
      0.41,
      0.46
    ],
    "monotonicity": [
      0.04,
      0.01,
      0.07
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.02,
      -0.02,
      -0.01
    ],
    "rank_ic_10": [
      -0.04,
      -0.05,
      -0.02
    ],
    "rank_ic_20": [
      -0.04,
      -0.06,
      -0.02
    ],
    "rank_ic_5": [
      -0.03,
      -0.04,
      -0.02
    ],
    "rank_ic_60": [
      -0.04,
      -0.06,
      -0.02
    ],
    "size_rank": [
      0.37,
      0.33,
      0.4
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
      0.86,
      0.81,
      0.9
    ],
    "turnover": [
      19.33,
      17.87,
      20.46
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
      0,
      -0.39,
      0.31
    ],
    "volatility_low": [
      0.23,
      -0.12,
      0.58
    ],
    "volatility_mid": [
      0.09,
      -0.31,
      0.51
    ],
    "volatility_rank": [
      0.59,
      0.55,
      0.63
    ]
  },
  "prediction_hit": true
}
```

Assessment: Top-5 H3 concentration fell to [0.05,0.10] with higher returned concentration diagnostics and negative cost drag. Breadth prediction hit. This limited concentration test did not support concentrating the leading direction signal.

### V1-12 — H6_top5

Trial ID: `d6e26faceb6e49bab5175d2daf99522d`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 5,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Directional efficiency of persistent leadership: normalize 20/60-window net volatility-scaled direction by absolute movement over the same windows, take the weaker horizon, then scale by slow cluster agreement and low crowding while requiring medium/long rank leadership. This tests persistent direction per unit path travel rather than raw drift amplitude.

Regime prediction (exact submitted string): `volatility:low>high`.

Signal code (exact submitted string):

```python
def f(X):
    v = X['vol_scaled_return']
    a = rolling_mean(v,20) / (0.01 + rolling_mean(abs(v),20))
    b = rolling_mean(v,60) / (0.01 + rolling_mean(abs(v),60))
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      0.13,
      -0.24,
      0.55
    ],
    "breadth_low": [
      0.16,
      -0.16,
      0.54
    ],
    "breadth_mid": [
      0.08,
      -0.3,
      0.4
    ],
    "cluster_hhi": [
      0.27,
      0.25,
      0.29
    ],
    "commission_tax": [
      0.0001,
      0.0001,
      0.0001
    ],
    "delay_delta": [
      0.02,
      -0.05,
      0.1
    ],
    "dispersion_high": [
      0.14,
      -0.2,
      0.51
    ],
    "dispersion_low": [
      0.02,
      -0.27,
      0.28
    ],
    "dispersion_mid": [
      0.18,
      -0.12,
      0.49
    ],
    "double_cost_delta": [
      -0.05,
      -0.06,
      -0.04
    ],
    "excess_cagr_band": [
      0.05,
      0.1,
      -0.1,
      0.3
    ],
    "excess_dd_duration_frac": [
      0.4,
      0.15,
      0.9
    ],
    "excess_gross_sharpe": [
      0.8,
      0.2,
      1.5
    ],
    "excess_max_dd": [
      0.33,
      0.27,
      0.7
    ],
    "excess_sharpe": [
      0.5,
      -0.1,
      1.2
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.17,
      0.16,
      0.17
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
      17,
      18
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.44,
      0.41,
      0.47
    ],
    "monotonicity": [
      0.04,
      0.01,
      0.07
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.02,
      -0.02,
      -0.01
    ],
    "rank_ic_10": [
      -0.04,
      -0.05,
      -0.02
    ],
    "rank_ic_20": [
      -0.04,
      -0.06,
      -0.02
    ],
    "rank_ic_5": [
      -0.03,
      -0.04,
      -0.02
    ],
    "rank_ic_60": [
      -0.04,
      -0.06,
      -0.02
    ],
    "size_rank": [
      0.34,
      0.32,
      0.37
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
      0.87,
      0.82,
      0.9
    ],
    "turnover": [
      19.05,
      17.86,
      20.04
    ],
    "underwater_1_5": [
      0,
      0,
      0.05
    ],
    "underwater_21_plus": [
      0.85,
      0.7,
      0.9
    ],
    "underwater_6_20": [
      0.1,
      0,
      0.15
    ],
    "volatility_high": [
      0.12,
      -0.19,
      0.39
    ],
    "volatility_low": [
      0.12,
      -0.16,
      0.4
    ],
    "volatility_mid": [
      0.13,
      -0.23,
      0.47
    ],
    "volatility_rank": [
      0.54,
      0.51,
      0.57
    ]
  },
  "prediction_hit": false
}
```

Assessment: Top-5 H6 concentration also fell to [0.05,0.10]. Low-volatility prediction failed; cost drag is wholly negative. It did not improve the top-8 efficiency hypothesis.

### V1-13 — H3_step10

Trial ID: `b7a1193e897d404e951b93192569c686`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 10,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Persistent volatility-scaled direction: the weakest 20/60-window average volatility-scaled return supplies an economically directional zero, with cluster agreement and low crowding scaling its strength; slow rank leadership must also exceed neutral. This distinguishes positive directional persistence from merely winning relative ranks in falling markets.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      0.27,
      -0.04,
      0.61
    ],
    "breadth_low": [
      -0.08,
      -0.43,
      0.33
    ],
    "breadth_mid": [
      0.06,
      -0.22,
      0.34
    ],
    "cluster_hhi": [
      0.2,
      0.19,
      0.22
    ],
    "commission_tax": [
      0.0002,
      0.0002,
      0.0002
    ],
    "delay_delta": [
      0.01,
      -0.07,
      0.08
    ],
    "dispersion_high": [
      0.09,
      -0.24,
      0.37
    ],
    "dispersion_low": [
      -0.12,
      -0.35,
      0.14
    ],
    "dispersion_mid": [
      0.24,
      -0.04,
      0.59
    ],
    "double_cost_delta": [
      -0.08,
      -0.1,
      -0.06
    ],
    "excess_cagr_band": [
      0.05,
      0.1,
      -0.15,
      0.25
    ],
    "excess_dd_duration_frac": [
      0.45,
      0.15,
      0.9
    ],
    "excess_gross_sharpe": [
      0.9,
      0.2,
      1.5
    ],
    "excess_max_dd": [
      0.35,
      0.24,
      0.65
    ],
    "excess_sharpe": [
      0.4,
      -0.4,
      1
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
      4
    ],
    "holding_p50": [
      7,
      7,
      7
    ],
    "holding_p75": [
      11,
      10,
      12
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.42,
      0.39,
      0.44
    ],
    "monotonicity": [
      0.04,
      0.02,
      0.07
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.02,
      -0.02,
      -0.01
    ],
    "rank_ic_10": [
      -0.04,
      -0.05,
      -0.02
    ],
    "rank_ic_20": [
      -0.04,
      -0.06,
      -0.02
    ],
    "rank_ic_5": [
      -0.03,
      -0.04,
      -0.02
    ],
    "rank_ic_60": [
      -0.04,
      -0.06,
      -0.02
    ],
    "size_rank": [
      0.36,
      0.33,
      0.39
    ],
    "slippage": [
      0.0003,
      0.0003,
      0.0003
    ],
    "t1_retention": [
      0,
      0,
      0
    ],
    "top5_weight": [
      0.57,
      0.54,
      0.6
    ],
    "turnover": [
      31.09,
      29.07,
      33.14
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
      0.09,
      -0.25,
      0.32
    ],
    "volatility_low": [
      0.04,
      -0.22,
      0.28
    ],
    "volatility_mid": [
      0.12,
      -0.16,
      0.35
    ],
    "volatility_rank": [
      0.56,
      0.52,
      0.61
    ]
  },
  "prediction_hit": true
}
```

Assessment: Step-10 H3 fell to [0.05,0.10]. Returned turnover [31.09,29.07,33.14] and double-cost delta [-0.08,-0.10,-0.06] are worse than slower H3 feedback; delay bounds still cross zero. No further frequency sweep was justified.

### V1-14 — H3_breadth_joint

Trial ID: `e0f994f38fe44e29b0650dc9bf608949`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Joint variant of directional persistence and broad participation: rank by the weakest 20/60-window volatility-scaled drift scaled by slow cluster leadership and low crowding, require slow medium/long rank leadership, and accept it only under positive smoothed market breadth. This combines two economically distinct cash conditions without adding offsets.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      -0.64,
      -0.92,
      -0.31
    ],
    "breadth_low": [
      1.06,
      0.78,
      1.37
    ],
    "breadth_mid": [
      0.3,
      0.05,
      0.53
    ],
    "cluster_hhi": [
      0.09,
      0.07,
      0.11
    ],
    "commission_tax": [
      0.0001,
      0,
      0.0001
    ],
    "delay_delta": [
      0.04,
      0.01,
      0.08
    ],
    "dispersion_high": [
      0.44,
      0.19,
      0.69
    ],
    "dispersion_low": [
      -0.04,
      -0.24,
      0.18
    ],
    "dispersion_mid": [
      0.18,
      -0.04,
      0.4
    ],
    "double_cost_delta": [
      -0.02,
      -0.03,
      -0.01
    ],
    "excess_cagr_band": [
      0.2,
      0.25,
      0.05,
      0.45
    ],
    "excess_dd_duration_frac": [
      0.2,
      0.1,
      0.45
    ],
    "excess_gross_sharpe": [
      1.3,
      0.7,
      1.9
    ],
    "excess_max_dd": [
      0.18,
      0.16,
      0.4
    ],
    "excess_sharpe": [
      1.2,
      0.5,
      1.8
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.05,
      0.04,
      0.06
    ],
    "holding_p25": [
      6,
      5,
      7
    ],
    "holding_p50": [
      11,
      10,
      12
    ],
    "holding_p75": [
      16,
      16,
      17
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.19,
      0.15,
      0.23
    ],
    "monotonicity": [
      0.03,
      0.01,
      0.05
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.01,
      -0.02,
      -0.01
    ],
    "rank_ic_10": [
      -0.02,
      -0.03,
      -0.01
    ],
    "rank_ic_20": [
      -0.02,
      -0.03,
      0
    ],
    "rank_ic_5": [
      -0.02,
      -0.03,
      -0.01
    ],
    "rank_ic_60": [
      -0.02,
      -0.03,
      0
    ],
    "size_rank": [
      0.16,
      0.12,
      0.19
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
      0.26,
      0.21,
      0.31
    ],
    "turnover": [
      8.85,
      7.09,
      10.43
    ],
    "underwater_1_5": [
      0.05,
      0,
      0.1
    ],
    "underwater_21_plus": [
      0.7,
      0.6,
      0.9
    ],
    "underwater_6_20": [
      0.15,
      0.05,
      0.2
    ],
    "volatility_high": [
      0.21,
      -0.07,
      0.4
    ],
    "volatility_low": [
      0.3,
      0.08,
      0.5
    ],
    "volatility_mid": [
      0.2,
      -0.11,
      0.45
    ],
    "volatility_rank": [
      0.26,
      0.2,
      0.32
    ]
  },
  "prediction_hit": false
}
```

Assessment: Joint signed direction and breadth improved to [0.20,0.25], with wider returned bounds [0.05,0.45]. Delay bounds are positive, double-cost drag negative but smaller than original H3. Breadth prediction failed, so promising relative results did not validate the original regime story. Subsequent exact V2 failed.

### V1-15 — H3_breadth_joint_off

Trial ID: `f3177decb6644c36944017636ef7ba29`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "off"
}
```

Hypothesis (exact submitted string):

Joint variant of directional persistence and broad participation: rank by the weakest 20/60-window volatility-scaled drift scaled by slow cluster leadership and low crowding, require slow medium/long rank leadership, and accept it only under positive smoothed market breadth. This combines two economically distinct cash conditions without adding offsets.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      -0.64,
      -0.9,
      -0.32
    ],
    "breadth_low": [
      1.06,
      0.72,
      1.36
    ],
    "breadth_mid": [
      0.3,
      0.08,
      0.5
    ],
    "cluster_hhi": [
      0.09,
      0.08,
      0.12
    ],
    "commission_tax": [
      0.0001,
      0,
      0.0001
    ],
    "delay_delta": [
      0.04,
      0,
      0.08
    ],
    "dispersion_high": [
      0.44,
      0.18,
      0.66
    ],
    "dispersion_low": [
      -0.04,
      -0.23,
      0.23
    ],
    "dispersion_mid": [
      0.18,
      0,
      0.36
    ],
    "double_cost_delta": [
      -0.02,
      -0.02,
      -0.01
    ],
    "excess_cagr_band": [
      0.2,
      0.25,
      0.1,
      0.45
    ],
    "excess_dd_duration_frac": [
      0.2,
      0.1,
      0.35
    ],
    "excess_gross_sharpe": [
      1.3,
      0.8,
      2
    ],
    "excess_max_dd": [
      0.18,
      0.16,
      0.36
    ],
    "excess_sharpe": [
      1.2,
      0.6,
      1.8
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.05,
      0.04,
      0.05
    ],
    "holding_p25": [
      6,
      5,
      7
    ],
    "holding_p50": [
      11,
      10,
      12
    ],
    "holding_p75": [
      16,
      15,
      17
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.19,
      0.16,
      0.23
    ],
    "monotonicity": [
      0.06,
      0.02,
      0.1
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.02,
      -0.03,
      -0.02
    ],
    "rank_ic_10": [
      -0.04,
      -0.07,
      -0.03
    ],
    "rank_ic_20": [
      -0.04,
      -0.06,
      -0.01
    ],
    "rank_ic_5": [
      -0.04,
      -0.06,
      -0.02
    ],
    "rank_ic_60": [
      -0.04,
      -0.06,
      -0.01
    ],
    "size_rank": [
      0.16,
      0.12,
      0.19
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
      0.26,
      0.21,
      0.3
    ],
    "turnover": [
      8.85,
      7.42,
      10.46
    ],
    "underwater_1_5": [
      0.05,
      0,
      0.1
    ],
    "underwater_21_plus": [
      0.7,
      0.55,
      0.85
    ],
    "underwater_6_20": [
      0.15,
      0.05,
      0.2
    ],
    "volatility_high": [
      0.21,
      -0.03,
      0.45
    ],
    "volatility_low": [
      0.3,
      0.09,
      0.54
    ],
    "volatility_mid": [
      0.2,
      -0.02,
      0.42
    ],
    "volatility_rank": [
      0.26,
      0.21,
      0.31
    ]
  },
  "prediction_hit": false
}
```

Assessment: Joint H3 with gate off ties the gate-on primary bucket and Sharpe center, with different returned uncertainty bounds. No exact account equivalence or cash-gate benefit is inferred. Subsequent exact V2 failed.

### V1-16 — H6_breadth_joint

Trial ID: `3f0843005b3346bd87c05128b06663ee`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Joint variant of directional path efficiency and broad participation: take the weakest 20/60-window signed net-to-absolute volatility-scaled movement ratio, scale by slow cluster strength and low crowding, and require both slow rank leadership and above-neutral smoothed breadth. This tests whether path efficiency improves the successful joint directional/breadth mechanism.

Regime prediction (exact submitted string): `volatility:low>high`.

Signal code (exact submitted string):

```python
def f(X):
    v = X['vol_scaled_return']
    a = rolling_mean(v,20) / (0.01 + rolling_mean(abs(v),20))
    b = rolling_mean(v,60) / (0.01 + rolling_mean(abs(v),60))
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      -0.64,
      -0.95,
      -0.34
    ],
    "breadth_low": [
      1.21,
      0.83,
      1.51
    ],
    "breadth_mid": [
      0.22,
      -0.02,
      0.43
    ],
    "cluster_hhi": [
      0.09,
      0.07,
      0.11
    ],
    "commission_tax": [
      0.0001,
      0,
      0.0001
    ],
    "delay_delta": [
      0.05,
      0.01,
      0.09
    ],
    "dispersion_high": [
      0.51,
      0.26,
      0.81
    ],
    "dispersion_low": [
      -0.08,
      -0.35,
      0.13
    ],
    "dispersion_mid": [
      0.18,
      -0.06,
      0.47
    ],
    "double_cost_delta": [
      -0.02,
      -0.03,
      -0.01
    ],
    "excess_cagr_band": [
      0.25,
      0.3,
      0.1,
      0.5
    ],
    "excess_dd_duration_frac": [
      0.15,
      0.1,
      0.35
    ],
    "excess_gross_sharpe": [
      1.5,
      0.8,
      2.2
    ],
    "excess_max_dd": [
      0.22,
      0.14,
      0.4
    ],
    "excess_sharpe": [
      1.3,
      0.6,
      2
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.05,
      0.03,
      0.06
    ],
    "holding_p25": [
      6,
      5,
      7
    ],
    "holding_p50": [
      11,
      10,
      13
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
      0.19,
      0.15,
      0.23
    ],
    "monotonicity": [
      0.03,
      0,
      0.05
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.01,
      -0.02,
      -0.01
    ],
    "rank_ic_10": [
      -0.02,
      -0.03,
      -0.01
    ],
    "rank_ic_20": [
      -0.02,
      -0.03,
      0
    ],
    "rank_ic_5": [
      -0.02,
      -0.03,
      -0.01
    ],
    "rank_ic_60": [
      -0.02,
      -0.03,
      0
    ],
    "size_rank": [
      0.15,
      0.12,
      0.19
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
      0.25,
      0.2,
      0.31
    ],
    "turnover": [
      8.71,
      6.87,
      10.24
    ],
    "underwater_1_5": [
      0.05,
      0.05,
      0.15
    ],
    "underwater_21_plus": [
      0.6,
      0.5,
      0.85
    ],
    "underwater_6_20": [
      0.2,
      0.05,
      0.2
    ],
    "volatility_high": [
      0.26,
      0.03,
      0.5
    ],
    "volatility_low": [
      0.23,
      0.03,
      0.45
    ],
    "volatility_mid": [
      0.28,
      0.03,
      0.5
    ],
    "volatility_rank": [
      0.23,
      0.18,
      0.28
    ]
  },
  "prediction_hit": false
}
```

Assessment: Joint directional efficiency and breadth led V1 at [0.25,0.30], wider returned bounds [0.10,0.50], Sharpe tuple [1.3,0.6,2.0]. Cost delta is negative and delay bounds positive; low-volatility prediction failed. Subsequent exact V2 failed, excluding it from finalists.

### V1-17 — H3_breadth_top10

Trial ID: `66da5f90bf5243a9950663135a418d0a`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 10,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Joint variant of directional persistence and broad participation: rank by the weakest 20/60-window volatility-scaled drift scaled by slow cluster leadership and low crowding, require slow medium/long rank leadership, and accept it only under positive smoothed market breadth. This combines two economically distinct cash conditions without adding offsets.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      -0.68,
      -0.96,
      -0.36
    ],
    "breadth_low": [
      1.05,
      0.67,
      1.41
    ],
    "breadth_mid": [
      0.26,
      0.02,
      0.45
    ],
    "cluster_hhi": [
      0.08,
      0.06,
      0.1
    ],
    "commission_tax": [
      0.0001,
      0,
      0.0001
    ],
    "delay_delta": [
      0.05,
      0,
      0.09
    ],
    "dispersion_high": [
      0.41,
      0.15,
      0.63
    ],
    "dispersion_low": [
      -0.08,
      -0.33,
      0.14
    ],
    "dispersion_mid": [
      0.16,
      -0.05,
      0.36
    ],
    "double_cost_delta": [
      -0.02,
      -0.03,
      -0.01
    ],
    "excess_cagr_band": [
      0.2,
      0.25,
      0,
      0.35
    ],
    "excess_dd_duration_frac": [
      0.35,
      0.1,
      0.5
    ],
    "excess_gross_sharpe": [
      1.3,
      0.5,
      1.8
    ],
    "excess_max_dd": [
      0.23,
      0.15,
      0.4
    ],
    "excess_sharpe": [
      1.1,
      0.3,
      1.6
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.03,
      0.03,
      0.04
    ],
    "holding_p25": [
      6,
      5,
      7
    ],
    "holding_p50": [
      11,
      10,
      12
    ],
    "holding_p75": [
      16,
      15,
      17
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.19,
      0.14,
      0.22
    ],
    "monotonicity": [
      0.03,
      0.01,
      0.05
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.01,
      -0.02,
      -0.01
    ],
    "rank_ic_10": [
      -0.02,
      -0.03,
      -0.01
    ],
    "rank_ic_20": [
      -0.02,
      -0.03,
      -0.01
    ],
    "rank_ic_5": [
      -0.02,
      -0.03,
      -0.01
    ],
    "rank_ic_60": [
      -0.02,
      -0.03,
      -0.01
    ],
    "size_rank": [
      0.15,
      0.12,
      0.19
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
      0.21,
      0.16,
      0.25
    ],
    "turnover": [
      8.64,
      7,
      10.17
    ],
    "underwater_1_5": [
      0.05,
      0,
      0.1
    ],
    "underwater_21_plus": [
      0.65,
      0.6,
      0.9
    ],
    "underwater_6_20": [
      0.15,
      0.05,
      0.2
    ],
    "volatility_high": [
      0.18,
      -0.04,
      0.39
    ],
    "volatility_low": [
      0.25,
      0.06,
      0.43
    ],
    "volatility_mid": [
      0.2,
      -0.07,
      0.45
    ],
    "volatility_rank": [
      0.25,
      0.19,
      0.31
    ]
  },
  "prediction_hit": false
}
```

Assessment: Top-10 joint H3 remained [0.20,0.25] with lower reported Sharpe center than top-8 joint H3 and wider bounds touching zero. Prediction failed; subsequent exact V2 failed. Diversification did not improve the frozen ordering.

### V1-18 — H3_breadth_cluster_confirm

Trial ID: `0fb1f59aafb84431ab85a257655974a8`. Spec ID: not supplied by oracle.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Strict cluster-confirmation variant of joint directional persistence and broad participation: in addition to medium/long rank leadership and positive breadth, require slow cluster-relative leadership above neutral. This tests whether within-cluster agreement provides incremental protection beyond its continuous score scaling.

Regime prediction (exact submitted string): `volatility:low>high`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    q = where(c > 0.5,p,-1.0)
    s = where(m > 0.5,q,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "metrics": {
    "breadth_high": [
      -0.63,
      -0.97,
      -0.31
    ],
    "breadth_low": [
      1.08,
      0.8,
      1.39
    ],
    "breadth_mid": [
      0.3,
      0.08,
      0.55
    ],
    "cluster_hhi": [
      0.09,
      0.07,
      0.11
    ],
    "commission_tax": [
      0.0001,
      0,
      0.0001
    ],
    "delay_delta": [
      0.04,
      -0.01,
      0.07
    ],
    "dispersion_high": [
      0.46,
      0.2,
      0.74
    ],
    "dispersion_low": [
      -0.05,
      -0.3,
      0.19
    ],
    "dispersion_mid": [
      0.19,
      -0.02,
      0.38
    ],
    "double_cost_delta": [
      -0.02,
      -0.03,
      -0.02
    ],
    "excess_cagr_band": [
      0.25,
      0.3,
      0.1,
      0.45
    ],
    "excess_dd_duration_frac": [
      0.2,
      0.1,
      0.45
    ],
    "excess_gross_sharpe": [
      1.4,
      0.8,
      2
    ],
    "excess_max_dd": [
      0.2,
      0.16,
      0.41
    ],
    "excess_sharpe": [
      1.2,
      0.6,
      1.8
    ],
    "halt_fraction": [
      0,
      0,
      0
    ],
    "holding_hhi": [
      0.05,
      0.04,
      0.05
    ],
    "holding_p25": [
      6,
      5,
      7
    ],
    "holding_p50": [
      11,
      10,
      12
    ],
    "holding_p75": [
      16,
      16,
      17
    ],
    "limit_rejection": [
      0,
      0,
      0
    ],
    "momentum_rank": [
      0.19,
      0.15,
      0.23
    ],
    "monotonicity": [
      0.03,
      0,
      0.05
    ],
    "neighbor_delta": [
      0,
      0,
      0
    ],
    "rank_ic_1": [
      -0.01,
      -0.01,
      -0.01
    ],
    "rank_ic_10": [
      -0.02,
      -0.03,
      -0.01
    ],
    "rank_ic_20": [
      -0.01,
      -0.02,
      0
    ],
    "rank_ic_5": [
      -0.02,
      -0.02,
      -0.01
    ],
    "rank_ic_60": [
      -0.01,
      -0.02,
      0
    ],
    "size_rank": [
      0.16,
      0.13,
      0.19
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
      0.26,
      0.2,
      0.3
    ],
    "turnover": [
      8.88,
      7.28,
      10.26
    ],
    "underwater_1_5": [
      0.05,
      0,
      0.1
    ],
    "underwater_21_plus": [
      0.65,
      0.55,
      0.85
    ],
    "underwater_6_20": [
      0.2,
      0.05,
      0.25
    ],
    "volatility_high": [
      0.23,
      0,
      0.44
    ],
    "volatility_low": [
      0.31,
      0.08,
      0.55
    ],
    "volatility_mid": [
      0.21,
      -0.04,
      0.47
    ],
    "volatility_rank": [
      0.26,
      0.2,
      0.31
    ]
  },
  "prediction_hit": true
}
```

Assessment: Strict cluster confirmation reached [0.25,0.30], wider returned bounds [0.10,0.45]. Low-volatility prediction hit, but delay bounds cross zero and cost delta is negative. Subsequent exact V2 failed; a successful regime prediction did not establish qualification.

### V2-01 — H6_breadth_joint

Trial ID: `d2b99f9b9e1c44f29aa54be3b738f1f7`. Spec ID: not supplied by oracle.

Exact replay of V1-16; all four submitted fields below were retained unchanged. Outcome: **fail**.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Joint variant of directional path efficiency and broad participation: take the weakest 20/60-window signed net-to-absolute volatility-scaled movement ratio, scale by slow cluster strength and low crowding, and require both slow rank leadership and above-neutral smoothed breadth. This tests whether path efficiency improves the successful joint directional/breadth mechanism.

Regime prediction (exact submitted string): `volatility:low>high`.

Signal code (exact submitted string):

```python
def f(X):
    v = X['vol_scaled_return']
    a = rolling_mean(v,20) / (0.01 + rolling_mean(abs(v),20))
    b = rolling_mean(v,60) / (0.01 + rolling_mean(abs(v),60))
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "threshold": "fail"
}
```

Assessment: The oracle returned only threshold: fail. This exact definition is ineligible under the task's required V2-pass condition. No specific economic, cost, delay, noise or threshold failure cause can be identified from the public result; do not substitute V1 metrics for unreported V2 metrics.

### V2-02 — H3_breadth_cluster_confirm

Trial ID: `0e0f750592ba4dcb89b6b88533653a4b`. Spec ID: not supplied by oracle.

Exact replay of V1-18; all four submitted fields below were retained unchanged. Outcome: **fail**.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Strict cluster-confirmation variant of joint directional persistence and broad participation: in addition to medium/long rank leadership and positive breadth, require slow cluster-relative leadership above neutral. This tests whether within-cluster agreement provides incremental protection beyond its continuous score scaling.

Regime prediction (exact submitted string): `volatility:low>high`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    q = where(c > 0.5,p,-1.0)
    s = where(m > 0.5,q,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "threshold": "fail"
}
```

Assessment: The oracle returned only threshold: fail. This exact definition is ineligible under the task's required V2-pass condition. No specific economic, cost, delay, noise or threshold failure cause can be identified from the public result; do not substitute V1 metrics for unreported V2 metrics.

### V2-03 — H3_breadth_joint_off

Trial ID: `226bcfbf751242e5984a24f6fdb3bed0`. Spec ID: not supplied by oracle.

Exact replay of V1-15; all four submitted fields below were retained unchanged. Outcome: **fail**.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "off"
}
```

Hypothesis (exact submitted string):

Joint variant of directional persistence and broad participation: rank by the weakest 20/60-window volatility-scaled drift scaled by slow cluster leadership and low crowding, require slow medium/long rank leadership, and accept it only under positive smoothed market breadth. This combines two economically distinct cash conditions without adding offsets.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "threshold": "fail"
}
```

Assessment: The oracle returned only threshold: fail. This exact definition is ineligible under the task's required V2-pass condition. No specific economic, cost, delay, noise or threshold failure cause can be identified from the public result; do not substitute V1 metrics for unreported V2 metrics.

### V2-04 — H3_breadth_joint

Trial ID: `6b259b4725cd4c88b864899ecefcd734`. Spec ID: not supplied by oracle.

Exact replay of V1-14; all four submitted fields below were retained unchanged. Outcome: **fail**.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Joint variant of directional persistence and broad participation: rank by the weakest 20/60-window volatility-scaled drift scaled by slow cluster leadership and low crowding, require slow medium/long rank leadership, and accept it only under positive smoothed market breadth. This combines two economically distinct cash conditions without adding offsets.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "threshold": "fail"
}
```

Assessment: The oracle returned only threshold: fail. This exact definition is ineligible under the task's required V2-pass condition. No specific economic, cost, delay, noise or threshold failure cause can be identified from the public result; do not substitute V1 metrics for unreported V2 metrics.

### V2-05 — H3_breadth_top10

Trial ID: `492ea603d9f04446b54dc2747e603d03`. Spec ID: not supplied by oracle.

Exact replay of V1-17; all four submitted fields below were retained unchanged. Outcome: **fail**.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 10,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Joint variant of directional persistence and broad participation: rank by the weakest 20/60-window volatility-scaled drift scaled by slow cluster leadership and low crowding, require slow medium/long rank leadership, and accept it only under positive smoothed market breadth. This combines two economically distinct cash conditions without adding offsets.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    m = rolling_mean(X['breadth_percentile'],20)
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    p = where(r > 0.5,d,-1.0)
    s = where(m > 0.5,p,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "threshold": "fail"
}
```

Assessment: The oracle returned only threshold: fail. This exact definition is ineligible under the task's required V2-pass condition. No specific economic, cost, delay, noise or threshold failure cause can be identified from the public result; do not substitute V1 metrics for unreported V2 metrics.

### V2-06 — H3_direction

Trial ID: `11faa851450b496ba82a60f1f0374de9`. Spec ID: not supplied by oracle.

Exact replay of V1-03; all four submitted fields below were retained unchanged. Outcome: **fail**.

Construction:

```json
{
  "mode": "long_only",
  "top_k": 8,
  "rebalance_step": 20,
  "volatility_target": 1,
  "weight_cap": 0.2,
  "cash_gate": "positive_score"
}
```

Hypothesis (exact submitted string):

Persistent volatility-scaled direction: the weakest 20/60-window average volatility-scaled return supplies an economically directional zero, with cluster agreement and low crowding scaling its strength; slow rank leadership must also exceed neutral. This distinguishes positive directional persistence from merely winning relative ranks in falling markets.

Regime prediction (exact submitted string): `breadth:high>low`.

Signal code (exact submitted string):

```python
def f(X):
    a = rolling_mean(X['vol_scaled_return'],20)
    b = rolling_mean(X['vol_scaled_return'],60)
    c = rolling_mean(X['cluster_rel_return_rank'],20)
    t = rolling_mean(X['turnover_rank'],20)
    r = minimum(rolling_mean(X['return_20_rank'],10),rolling_mean(X['return_60_rank'],20))
    d = minimum(a,b) * (0.5 + c) / (0.5 + t)
    s = where(r > 0.5,d,-1.0)
    return fillna(s,-999.0)
```

Public feedback (complete):

```json
{
  "threshold": "fail"
}
```

Assessment: The oracle returned only threshold: fail. This exact definition is ineligible under the task's required V2-pass condition. No specific economic, cost, delay, noise or threshold failure cause can be identified from the public result; do not substitute V1 metrics for unreported V2 metrics.

## Shortlist and limitations

**Finalist shortlist: empty.** All six replayed definitions failed exact V2. No definition should be represented as V2-qualified, promoted, sealed as an eligible finalist, or a deployable replacement on the strength of this report.

For diagnostic comparison only, the strongest V1 definition was H6_breadth_joint (V1 trial `3f0843005b3346bd87c05128b06663ee`, V2 trial `d2b99f9b9e1c44f29aa54be3b738f1f7`): bucket [0.25,0.30], remaining returned bounds [0.10,0.50], Sharpe tuple [1.3,0.6,2.0], double-cost delta [-0.02,-0.03,-0.01], delay delta [0.05,0.01,0.09], prediction_hit=false, V2 fail. H3_breadth_cluster_confirm tied its bucket but had a lower returned Sharpe center and also failed V2. These are failed research results, not finalists.

The best apparent V1 improvement came from combining slow signed direction or directional efficiency with breadth eligibility. The regime story was inconsistent: the leading efficiency/breadth definition failed its declared low-volatility prediction; the broad-state predictions also failed in the leading joint H3 variants. Many IC tuples were negative. On/off pairs shared primary reported buckets and centers, so the public interface did not establish the gate's separate causal effect or exact account equivalence. Those observations must be retained rather than explained away by inferring hidden dates, exposures or private Base behavior.

All V1 feedback was adaptively exposed during this search; no exposed window is relabeled as new out-of-sample. Eighteen adaptive V1 attempts, mechanism combinations and tie-breaking create selection risk. V2 is only the specified frozen threshold/noise check, and here none passed. Positive_score IC=0 or holding-age=1, if encountered in later Root work, may encode undefined/no-holding diagnostics rather than observed zero IC or one-day holding behavior. No counts or exact exposure were inferred here from diagnostics.

Absolute target, real-account order/holding/cash/NAV verification, frozen input/provider semantics, costs/delay non-inversion, Base alignment, spec-ID resolution, service receipts, archive integrity, seal/unseal and any subsequent integration remain solely Root's authorized work. No retrospective financial calculation was conducted by this proposer. There are no remaining authorized V1/V2 slots and no operational blockers to account for; the substantive blocker is six failed exact V2 outcomes.

