# Blind proposer log — r105a-main-lowvol-breakout

## Scope and provenance

All research interactions used only the five allowed oracle methods on MCP server blind-r105a. No other blind server, shell command, repository/report read, Git operation, database, environment-variable read, market-identity inference, ticker inference or market-calendar inference was used. The only filesystem mutation is this explicitly requested proposer log. No commit was made.

Assigned family: quiet/low-volatility steady trend breakout, near-high persistence, uncrowded low-turnover leadership and within-cluster steady leaders. All eighteen definitions stay in this family; no short-term oversold reversal was submitted. Every construction uses volatility_target 0.95. Every final signal uses fillna(score, -999.0), avoiding the missing-zero/negative-score tie hazard.

V1 is an adaptively explored window and must not be relabelled fresh confirmation. V2 is an exact-definition threshold evaluation and discloses only pass/fail. The proposer cannot verify hidden accounts, total invested equity or hidden V2 performance numbers through this interface. No claim of live nomination, production adoption, independent account audit or a known numerical V2 CAGR is made.

## Initial schema and budget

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
      5,
      10,
      20
    ],
    "top_k": [
      5,
      8,
      10,
      15
    ],
    "volatility_target": [
      0.5,
      0.95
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

## Precommitted workflow and adaptations

- V1 wave 1: A01–A05, five distinct mechanisms, spanning top_k 5/8/10/15, caps 0.2/0.35 and rebalance steps 5/10/20.
- V1 wave 2: A06–A10. A04's low-turnover two-horizon leadership led wave 1. Test concentration, stronger turnover preference, slower cluster leadership, a strength/turnover interaction and uncrowded near-high persistence. Use step 20 to address observed friction.
- V1 wave 3: A11–A15. Concentration and the second-wave variants did not improve the leading V1 group. Test short-horizon positive trend persistence, cluster consistency, near-high confirmation, longer smoothing and quiet-close confirmation at top_k 15 / step 20.
- V1 wave 4: A16–A18. Test eight- and ten-position versions of A04 and a stronger trend coefficient. These are construction/parameter variants, not additional independent mechanisms.
- Freeze all six V2 choices before the first V2 call. Query five in the final wave, followed by the previously frozen sixth. Do not change any signal after observing V2.

## Ranking convention and exact-match controls

Ranking uses excess_cagr_band[0] descending (the reported lower endpoint of its first band), then excess_sharpe[0] descending. If both disclosed fields tie, keep earlier V1 submission order. All four CAGR-array values and every other raw feedback field are retained below; the schema does not further document the four-element layout, so no additional interval interpretation is asserted.

The six V2 choices were A04, A12, A14, A06, A09 and A10, in that order. The full serialized signal_code, construction, hypothesis and regime_prediction were reused from saved V1 submissions with equality checks for each field. Deduplication used signal_code plus construction; six of six definitions are distinct. A04 and A06 share a signal but have different portfolio constructions. The sixth choice was fixed before seeing any V2 feedback.

Finalists are the first up to three exact-match V2 passes under the same CAGR-first ranking. Only one definition passed, so the final set contains exactly A12. There is no disclosed V2 numerical ranking; the numerical ranking evidence is V1 and eligibility is V2 pass/fail.

## V1 overview

| Candidate | V1 trial | Full CAGR array | Excess Sharpe array | Turnover | Double cost delta | Delay delta | Top-five weight | Holding HHI | Prediction hit |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| A01-lowvol-persistent-trend | d5d340c5f3f94c70819eb47bf8a094ee | [-0.1,-0.05,-0.2,0.05] | [-0.4,-1.2,0.4] | 27.79 | -0.07 | -0.01 | 0.46 | 0.08 | false |
| A02-nearhigh-persistence | fcd85bef17024e6c9269791d5cfc38d4 | [-0.1,-0.05,-0.2,0.1] | [-0.3,-1,0.4] | 35.87 | -0.1 | -0.01 | 0.6 | 0.11 | true |
| A03-quiet-breakout | 267beac66a8f41d799b673a38fa13a94 | [-0.25,-0.2,-0.35,-0.05] | [-1.3,-2,-0.4] | 63.75 | -0.16 | 0.03 | 0.84 | 0.16 | false |
| A04-uncrowded-leadership | d52dcecb48d4438cbb68d5ff08810bfc | [0.15,0.2,0.05,0.45] | [1.1,0.5,2] | 17.58 | -0.04 | -0.03 | 0.33 | 0.06 | false |
| A05-withincluster-steady-leader | 86f1b7bcdcc346e1a729a41e23762663 | [-0.05,0,-0.2,0.15] | [0,-0.9,0.7] | 37.06 | -0.1 | 0.01 | 0.61 | 0.11 | false |
| A06-concentrated-uncrowded-leadership | fd5dd32f44534deebb53fdd0f0038b57 | [0.15,0.2,-0.1,0.45] | [0.8,-0.1,1.6] | 19.09 | -0.05 | -0.05 | 0.87 | 0.17 | true |
| A07-uncrowded-mediumtrend | d9716cd61b614547933cda5e9e8e5bce | [0,0.05,-0.15,0.25] | [0.3,-0.6,1.3] | 15.75 | -0.04 | -0.03 | 0.48 | 0.09 | true |
| A08-uncrowded-cluster-leaders | 79e37c2993af4743b0dbd2e465981a8a | [0.05,0.1,-0.1,0.35] | [0.6,-0.4,1.6] | 17.87 | -0.05 | -0.01 | 0.49 | 0.09 | true |
| A09-quiet-strength-interaction | 7f7d28b21e4e4739b8b19c2f0854d8eb | [0.1,0.15,-0.1,0.35] | [0.7,-0.2,1.4] | 18.07 | -0.05 | -0.04 | 0.59 | 0.11 | true |
| A10-uncrowded-nearhigh | 88188df3ee5a4dd390e2fd9eff16abe0 | [0.1,0.15,-0.05,0.35] | [0.7,-0.1,1.7] | 14.42 | -0.04 | -0.02 | 0.33 | 0.05 | true |
| A11-uncrowded-shorttrend-persistence | 6345693e61504e13909660a583caba79 | [0.1,0.15,0,0.3] | [0.7,0.1,1.6] | 17.76 | -0.05 | 0.01 | 0.31 | 0.05 | true |
| A12-cluster-consistent-steady-leadership | b222de069ea84052ada5210ded36e10c | [0.15,0.2,0,0.4] | [1,0.3,1.9] | 17.49 | -0.04 | -0.02 | 0.33 | 0.06 | true |
| A13-nearhigh-confirmed-uncrowded-trend | 58370dbb57274548a3e0408f3c6bd579 | [0.05,0.1,-0.1,0.3] | [0.6,-0.4,1.5] | 17.57 | -0.04 | 0 | 0.32 | 0.05 | true |
| A14-long-smoothed-uncrowded-trend | 413eeef656e94528b1bdf1d6d2332aa0 | [0.15,0.2,0,0.35] | [0.9,0.1,1.8] | 16.38 | -0.04 | -0.03 | 0.33 | 0.06 | true |
| A15-quiet-close-confirmed-leadership | acb366a55a5a4a1eb0f34b253003c270 | [0.05,0.1,-0.1,0.3] | [0.6,-0.3,1.5] | 16.75 | -0.04 | 0.01 | 0.32 | 0.05 | true |
| A16-eight-uncrowded-leaders | 5857706953f546a2aa799e1bb4704218 | [0.1,0.15,-0.05,0.35] | [0.7,-0.1,1.5] | 18.09 | -0.04 | 0 | 0.58 | 0.11 | true |
| A17-ten-uncrowded-leaders | 9e7ea1ad7d98430dbec9abad6cb438bf | [0.1,0.15,-0.05,0.4] | [0.7,-0.1,1.6] | 18.36 | -0.05 | 0 | 0.48 | 0.09 | true |
| A18-trend-emphasized-uncrowded-leaders | 9a17439b926a492bba2f1ded6ee45fed | [0.1,0.15,-0.05,0.3] | [0.7,-0.1,1.4] | 17.14 | -0.04 | 0 | 0.32 | 0.05 | true |

## V2 exact matches and result

```json
[
  {
    "label": "A04-uncrowded-leadership",
    "V1_trial_id": "d52dcecb48d4438cbb68d5ff08810bfc",
    "V2_trial_id": "6aea6d41d74d458cae903df0a65dd493",
    "field_equality": {
      "signal_code": true,
      "construction": true,
      "hypothesis": true,
      "regime_prediction": true
    },
    "threshold": "fail"
  },
  {
    "label": "A12-cluster-consistent-steady-leadership",
    "V1_trial_id": "b222de069ea84052ada5210ded36e10c",
    "V2_trial_id": "da4e2c24002b416397aaa607965f269c",
    "field_equality": {
      "signal_code": true,
      "construction": true,
      "hypothesis": true,
      "regime_prediction": true
    },
    "threshold": "pass"
  },
  {
    "label": "A14-long-smoothed-uncrowded-trend",
    "V1_trial_id": "413eeef656e94528b1bdf1d6d2332aa0",
    "V2_trial_id": "e4595475009c40a9b3bd86f7b9013ad2",
    "field_equality": {
      "signal_code": true,
      "construction": true,
      "hypothesis": true,
      "regime_prediction": true
    },
    "threshold": "fail"
  },
  {
    "label": "A06-concentrated-uncrowded-leadership",
    "V1_trial_id": "fd5dd32f44534deebb53fdd0f0038b57",
    "V2_trial_id": "e0864e3a376e4a878af8af7efee015fe",
    "field_equality": {
      "signal_code": true,
      "construction": true,
      "hypothesis": true,
      "regime_prediction": true
    },
    "threshold": "fail"
  },
  {
    "label": "A09-quiet-strength-interaction",
    "V1_trial_id": "7f7d28b21e4e4739b8b19c2f0854d8eb",
    "V2_trial_id": "9cd2fdbfae42469c8d4894bcc36e4c81",
    "field_equality": {
      "signal_code": true,
      "construction": true,
      "hypothesis": true,
      "regime_prediction": true
    },
    "threshold": "fail"
  },
  {
    "label": "A10-uncrowded-nearhigh",
    "V1_trial_id": "88188df3ee5a4dd390e2fd9eff16abe0",
    "V2_trial_id": "3c236230c0884c1e9028c487c0a5f3f3",
    "field_equality": {
      "signal_code": true,
      "construction": true,
      "hypothesis": true,
      "regime_prediction": true
    },
    "threshold": "fail"
  }
]
```

## Finalist

```json
[
  {
    "label": "A12-cluster-consistent-steady-leadership",
    "V1_trial_id": "b222de069ea84052ada5210ded36e10c",
    "V2_trial_id": "da4e2c24002b416397aaa607965f269c",
    "field_equality": {
      "signal_code": true,
      "construction": true,
      "hypothesis": true,
      "regime_prediction": true
    },
    "threshold": "pass"
  }
]
```

A12 construction: long_only, top_k 15, weight_cap 0.2, rebalance_step 20, volatility_target 0.95. Its exact source and hypothesis appear in the complete candidate record below. V1 raw feedback: CAGR [0.15,0.20,0.00,0.40]; excess Sharpe [1.0,0.3,1.9]; double_cost_delta [-0.04,-0.05,-0.04]; delay_delta [-0.02,-0.05,0.03]; top5_weight [0.33,0.32,0.34]; holding_hhi [0.06,0.05,0.06]. V2 threshold: pass.

Nondegeneracy: all eighteen V1 candidates report substantive top-five weights and holding HHIs, with no near-zero cash-collapse signature. For A12, the top-five and HHI values are consistent with a substantially invested diversified portfolio. They are proxies, not a directly reported total-equity fraction. V2 provides no exposure fields. All raw regime results remain below; low-breadth weakness persists across the selected family.

## Complete candidate definitions, feedback and economic reviews

Each submission JSON below contains the exact four submitted fields. JSON escaped newlines decode to the original signal_code characters; no signal reformulation occurred between V1 and V2. Raw V1 result objects retain the within-wave index, trial ID and complete feedback.

### A01-lowvol-persistent-trend

V1 wave 1; sequential candidate 1.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(X[\"return_60_rank\"], 5)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = r - 1.25 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 10,
    "weight_cap": 0.2,
    "rebalance_step": 10,
    "volatility_target": 0.95
  },
  "hypothesis": "Persistent medium-horizon relative strength combined with low volatility identifies steady trend leaders whose gains survive slow rebalancing and trading frictions.",
  "regime_prediction": "volatility:low>high"
}
```

Raw V1 result:
```json
{
  "index": 0,
  "trial_id": "d5d340c5f3f94c70819eb47bf8a094ee",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.23,
        0.91,
        1.57
      ],
      "breadth_low": [
        -1.54,
        -1.83,
        -1.27
      ],
      "breadth_mid": [
        0.09,
        -0.05,
        0.22
      ],
      "cluster_hhi": [
        0.23,
        0.21,
        0.25
      ],
      "commission_tax": [
        0.0002,
        0.0002,
        0.0002
      ],
      "delay_delta": [
        -0.01,
        -0.05,
        0.03
      ],
      "dispersion_high": [
        -0.29,
        -0.55,
        -0.04
      ],
      "dispersion_low": [
        0.02,
        -0.15,
        0.23
      ],
      "dispersion_mid": [
        0.18,
        -0.01,
        0.36
      ],
      "double_cost_delta": [
        -0.07,
        -0.08,
        -0.06
      ],
      "excess_cagr_band": [
        -0.1,
        -0.05,
        -0.2,
        0.05
      ],
      "excess_dd_duration_frac": [
        0.9,
        0.3,
        0.9
      ],
      "excess_gross_sharpe": [
        0.3,
        -0.5,
        1.1
      ],
      "excess_max_dd": [
        0.52,
        0.27,
        0.78
      ],
      "excess_sharpe": [
        -0.4,
        -1.2,
        0.4
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.08,
        0.07,
        0.08
      ],
      "holding_p25": [
        4,
        4,
        4
      ],
      "holding_p50": [
        8,
        8,
        8
      ],
      "holding_p75": [
        14,
        13,
        16
      ],
      "limit_rejection": [
        0,
        0,
        0
      ],
      "momentum_rank": [
        0.42,
        0.38,
        0.44
      ],
      "monotonicity": [
        0.02,
        -0.02,
        0.06
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.03,
        0.02,
        0.03
      ],
      "rank_ic_10": [
        0.04,
        0.02,
        0.06
      ],
      "rank_ic_20": [
        0.05,
        0.03,
        0.08
      ],
      "rank_ic_5": [
        0.04,
        0.02,
        0.05
      ],
      "rank_ic_60": [
        0.08,
        0.05,
        0.11
      ],
      "size_rank": [
        0.55,
        0.51,
        0.59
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
        0.46,
        0.44,
        0.48
      ],
      "turnover": [
        27.79,
        25.35,
        29.96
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
        -0.03,
        -0.25,
        0.25
      ],
      "volatility_low": [
        -0.18,
        -0.29,
        -0.05
      ],
      "volatility_mid": [
        0,
        -0.18,
        0.2
      ],
      "volatility_rank": [
        0.13,
        0.11,
        0.14
      ]
    },
    "prediction_hit": false
  }
}
```

Economic review:
Rejected for negative net excess performance: CAGR band begins -0.10 and excess Sharpe is -0.4 despite positive IC through horizon 60. Turnover 27.79 and double-cost delta -0.07 accompany gross-to-net erosion. Nonzero weights do not indicate a cash collapse. The volatility prediction missed; low breadth is adverse.

### A02-nearhigh-persistence

V1 wave 1; sequential candidate 2.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    h = rolling_mean(minimum(X[\"drawdown_60_rank\"], X[\"drawdown_20_rank\"]), 10)\n    r = rolling_mean(X[\"return_20_rank\"], 5)\n    v = rolling_mean(X[\"volatility_rank\"], 5)\n    s = 1.5 * h + 0.5 * r - 0.5 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 8,
    "weight_cap": 0.2,
    "rebalance_step": 10,
    "volatility_target": 0.95
  },
  "hypothesis": "Persistence near both medium- and short-horizon highs identifies orderly leadership, with a volatility penalty filtering unstable breakouts.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 1,
  "trial_id": "fcd85bef17024e6c9269791d5cfc38d4",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.46,
        1.21,
        1.76
      ],
      "breadth_low": [
        -1.8,
        -2.1,
        -1.52
      ],
      "breadth_mid": [
        0.17,
        0.02,
        0.31
      ],
      "cluster_hhi": [
        0.28,
        0.26,
        0.3
      ],
      "commission_tax": [
        0.0002,
        0.0002,
        0.0003
      ],
      "delay_delta": [
        -0.01,
        -0.04,
        0.03
      ],
      "dispersion_high": [
        -0.31,
        -0.55,
        -0.11
      ],
      "dispersion_low": [
        0.13,
        -0.06,
        0.35
      ],
      "dispersion_mid": [
        0.16,
        -0.03,
        0.36
      ],
      "double_cost_delta": [
        -0.1,
        -0.11,
        -0.09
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
        0.6,
        -0.1,
        1.2
      ],
      "excess_max_dd": [
        0.49,
        0.25,
        0.73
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
        0.11,
        0.1,
        0.11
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
        10,
        10,
        10
      ],
      "limit_rejection": [
        0,
        0,
        0
      ],
      "momentum_rank": [
        0.46,
        0.45,
        0.47
      ],
      "monotonicity": [
        0.02,
        -0.04,
        0.06
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.01,
        0.01,
        0.02
      ],
      "rank_ic_10": [
        0.02,
        0,
        0.04
      ],
      "rank_ic_20": [
        0.03,
        0.01,
        0.05
      ],
      "rank_ic_5": [
        0.02,
        0.01,
        0.03
      ],
      "rank_ic_60": [
        0.05,
        0.02,
        0.07
      ],
      "size_rank": [
        0.6,
        0.57,
        0.64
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
        0.6,
        0.59,
        0.61
      ],
      "turnover": [
        35.87,
        34.63,
        37.3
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
        -0.02,
        -0.26,
        0.18
      ],
      "volatility_low": [
        -0.09,
        -0.22,
        0.04
      ],
      "volatility_mid": [
        -0.04,
        -0.17,
        0.17
      ],
      "volatility_rank": [
        0.14,
        0.13,
        0.15
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Rejected for negative net excess performance: CAGR band begins -0.10 and excess Sharpe is -0.3. Near-high persistence alone has turnover 35.87 and double-cost delta -0.10. Breadth prediction hit, but that does not rescue aggregate economics.

### A03-quiet-breakout

V1 wave 1; sequential candidate 3.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(X[\"return_60_rank\"], 5)\n    p = rolling_mean(X[\"close_pos_in_range\"], 5)\n    q = rolling_mean(X[\"vol_ratio_5_20\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 5)\n    s = r + 0.75 * p - 0.5 * minimum(q, 3.0) - 0.75 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 5,
    "weight_cap": 0.35,
    "rebalance_step": 5,
    "volatility_target": 0.95
  },
  "hypothesis": "Medium-horizon leaders closing persistently high in their ranges while recent volume remains quiet represent uncrowded durable breakouts.",
  "regime_prediction": "dispersion:high>low"
}
```

Raw V1 result:
```json
{
  "index": 2,
  "trial_id": "267beac66a8f41d799b673a38fa13a94",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.27,
        1.01,
        1.61
      ],
      "breadth_low": [
        -1.94,
        -2.2,
        -1.67
      ],
      "breadth_mid": [
        -0.07,
        -0.23,
        0.11
      ],
      "cluster_hhi": [
        0.27,
        0.26,
        0.29
      ],
      "commission_tax": [
        0.0004,
        0.0004,
        0.0004
      ],
      "delay_delta": [
        0.03,
        -0.03,
        0.1
      ],
      "dispersion_high": [
        -0.53,
        -0.87,
        -0.22
      ],
      "dispersion_low": [
        0.07,
        -0.12,
        0.28
      ],
      "dispersion_mid": [
        -0.09,
        -0.31,
        0.17
      ],
      "double_cost_delta": [
        -0.16,
        -0.21,
        -0.1
      ],
      "excess_cagr_band": [
        -0.25,
        -0.2,
        -0.35,
        -0.05
      ],
      "excess_dd_duration_frac": [
        0.9,
        0.7,
        0.9
      ],
      "excess_gross_sharpe": [
        0.2,
        -0.5,
        1.1
      ],
      "excess_max_dd": [
        0.85,
        0.64,
        0.94
      ],
      "excess_sharpe": [
        -1.3,
        -2,
        -0.4
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.16,
        0.15,
        0.16
      ],
      "holding_p25": [
        2,
        2,
        2
      ],
      "holding_p50": [
        4,
        4,
        4
      ],
      "holding_p75": [
        5,
        5,
        6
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
        0.01,
        -0.03,
        0.06
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.02,
        0.01,
        0.02
      ],
      "rank_ic_10": [
        0.03,
        0.01,
        0.05
      ],
      "rank_ic_20": [
        0.03,
        0.01,
        0.06
      ],
      "rank_ic_5": [
        0.02,
        0.01,
        0.04
      ],
      "rank_ic_60": [
        0.04,
        0.02,
        0.07
      ],
      "size_rank": [
        0.45,
        0.42,
        0.48
      ],
      "slippage": [
        0.0006,
        0.0006,
        0.0007
      ],
      "t1_retention": [
        0,
        0,
        0
      ],
      "top5_weight": [
        0.84,
        0.8,
        0.87
      ],
      "turnover": [
        63.75,
        60.25,
        66.91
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
        -0.52,
        0.23
      ],
      "volatility_low": [
        -0.35,
        -0.53,
        -0.18
      ],
      "volatility_mid": [
        -0.22,
        -0.45,
        -0.01
      ],
      "volatility_rank": [
        0.12,
        0.11,
        0.14
      ]
    },
    "prediction_hit": false
  }
}
```

Economic review:
Worst first-wave account: CAGR band begins -0.25, excess Sharpe -1.3, turnover 63.75, double-cost delta -0.16. Five-step concentrated quiet breakout has materially larger friction and drawdown; top-five weight 0.84 is nondegenerate. Dispersion prediction missed. Do not repeat the fast construction.

### A04-uncrowded-leadership

V1 wave 1; sequential candidate 4.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(minimum(X[\"return_60_rank\"], X[\"return_20_rank\"]), 10)\n    t = rolling_mean(X[\"turnover_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = 1.5 * r - t - 0.5 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 15,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Consistent strength across two horizons with low turnover and low volatility captures uncrowded leadership that persists through infrequent rebalancing.",
  "regime_prediction": "volatility:low>high"
}
```

Raw V1 result:
```json
{
  "index": 3,
  "trial_id": "d52dcecb48d4438cbb68d5ff08810bfc",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.81,
        1.55,
        2.1
      ],
      "breadth_low": [
        -1.62,
        -1.88,
        -1.31
      ],
      "breadth_mid": [
        0.35,
        0.22,
        0.51
      ],
      "cluster_hhi": [
        0.21,
        0.19,
        0.22
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        -0.03,
        -0.08,
        0.01
      ],
      "dispersion_high": [
        -0.14,
        -0.4,
        0.13
      ],
      "dispersion_low": [
        0.3,
        0.08,
        0.53
      ],
      "dispersion_mid": [
        0.55,
        0.33,
        0.85
      ],
      "double_cost_delta": [
        -0.04,
        -0.05,
        -0.04
      ],
      "excess_cagr_band": [
        0.15,
        0.2,
        0.05,
        0.45
      ],
      "excess_dd_duration_frac": [
        0.15,
        0.1,
        0.6
      ],
      "excess_gross_sharpe": [
        1.5,
        0.9,
        2.5
      ],
      "excess_max_dd": [
        0.26,
        0.14,
        0.47
      ],
      "excess_sharpe": [
        1.1,
        0.5,
        2
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.06,
        0.05,
        0.06
      ],
      "holding_p25": [
        7,
        6,
        7
      ],
      "holding_p50": [
        13,
        12,
        13
      ],
      "holding_p75": [
        19,
        18,
        19
      ],
      "limit_rejection": [
        0,
        0,
        0
      ],
      "momentum_rank": [
        0.44,
        0.42,
        0.46
      ],
      "monotonicity": [
        0.07,
        0.04,
        0.12
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.02,
        0.02,
        0.03
      ],
      "rank_ic_10": [
        0.04,
        0.02,
        0.06
      ],
      "rank_ic_20": [
        0.05,
        0.02,
        0.07
      ],
      "rank_ic_5": [
        0.03,
        0.02,
        0.05
      ],
      "rank_ic_60": [
        0.08,
        0.06,
        0.11
      ],
      "size_rank": [
        0.25,
        0.23,
        0.26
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
        0.33,
        0.32,
        0.34
      ],
      "turnover": [
        17.58,
        16.7,
        18.7
      ],
      "underwater_1_5": [
        0.05,
        0,
        0.1
      ],
      "underwater_21_plus": [
        0.75,
        0.55,
        0.85
      ],
      "underwater_6_20": [
        0.1,
        0.05,
        0.2
      ],
      "volatility_high": [
        0.24,
        -0.05,
        0.51
      ],
      "volatility_low": [
        0.09,
        -0.06,
        0.29
      ],
      "volatility_mid": [
        0.23,
        0.08,
        0.45
      ],
      "volatility_rank": [
        0.31,
        0.28,
        0.33
      ]
    },
    "prediction_hit": false
  }
}
```

Economic review:
Best V1 primary ranking: CAGR band [0.15,0.20,0.05,0.45], excess Sharpe 1.1, turnover 17.58, double-cost delta -0.04, delay -0.03. Top-five weight 0.33 and HHI 0.06 are consistent with substantial diversified equity investment. Low-breadth weakness and missed volatility prediction remain. Exact submitted V2 definition failed, so it is not a finalist.

V2 exact-match result:
```json
{
  "label": "A04-uncrowded-leadership",
  "V1_trial_id": "d52dcecb48d4438cbb68d5ff08810bfc",
  "V2_trial_id": "6aea6d41d74d458cae903df0a65dd493",
  "field_equality": {
    "signal_code": true,
    "construction": true,
    "hypothesis": true,
    "regime_prediction": true
  },
  "threshold": "fail"
}
```

### A05-withincluster-steady-leader

V1 wave 1; sequential candidate 5.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    c = rolling_mean(X[\"cluster_rel_return_rank\"], 10)\n    r = rolling_mean(X[\"return_60_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    t = rolling_mean(X[\"turnover_rank\"], 5)\n    s = c + 0.5 * r - v - 0.25 * t\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 8,
    "weight_cap": 0.35,
    "rebalance_step": 10,
    "volatility_target": 0.95
  },
  "hypothesis": "Low-volatility stocks showing sustained leadership within their own anonymous clusters offer persistent relative gains beyond broad medium-horizon strength.",
  "regime_prediction": "dispersion:high>low"
}
```

Raw V1 result:
```json
{
  "index": 4,
  "trial_id": "86f1b7bcdcc346e1a729a41e23762663",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.87,
        1.6,
        2.12
      ],
      "breadth_low": [
        -2.09,
        -2.29,
        -1.81
      ],
      "breadth_mid": [
        0.16,
        -0.02,
        0.32
      ],
      "cluster_hhi": [
        0.29,
        0.28,
        0.31
      ],
      "commission_tax": [
        0.0002,
        0.0002,
        0.0003
      ],
      "delay_delta": [
        0.01,
        -0.03,
        0.07
      ],
      "dispersion_high": [
        -0.32,
        -0.59,
        -0.04
      ],
      "dispersion_low": [
        0.09,
        -0.1,
        0.31
      ],
      "dispersion_mid": [
        0.34,
        0.04,
        0.58
      ],
      "double_cost_delta": [
        -0.1,
        -0.11,
        -0.09
      ],
      "excess_cagr_band": [
        -0.05,
        0,
        -0.2,
        0.15
      ],
      "excess_dd_duration_frac": [
        0.6,
        0.25,
        0.9
      ],
      "excess_gross_sharpe": [
        0.8,
        -0.1,
        1.6
      ],
      "excess_max_dd": [
        0.43,
        0.28,
        0.76
      ],
      "excess_sharpe": [
        0,
        -0.9,
        0.7
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.11,
        0.11,
        0.11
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
        10,
        10,
        10
      ],
      "limit_rejection": [
        0,
        0,
        0
      ],
      "momentum_rank": [
        0.47,
        0.46,
        0.48
      ],
      "monotonicity": [
        0.06,
        0.03,
        0.1
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.04,
        0.03,
        0.05
      ],
      "rank_ic_10": [
        0.07,
        0.05,
        0.09
      ],
      "rank_ic_20": [
        0.08,
        0.06,
        0.11
      ],
      "rank_ic_5": [
        0.06,
        0.04,
        0.07
      ],
      "rank_ic_60": [
        0.11,
        0.08,
        0.14
      ],
      "size_rank": [
        0.43,
        0.4,
        0.46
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
        0.61,
        0.59,
        0.61
      ],
      "turnover": [
        37.06,
        35.79,
        38.34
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
        -0.28,
        0.36
      ],
      "volatility_low": [
        -0.19,
        -0.33,
        -0.04
      ],
      "volatility_mid": [
        0.09,
        -0.13,
        0.27
      ],
      "volatility_rank": [
        0.14,
        0.13,
        0.15
      ]
    },
    "prediction_hit": false
  }
}
```

Economic review:
Long-horizon IC 0.11 did not translate into strong net performance: CAGR band starts -0.05, excess Sharpe 0.0, turnover 37.06, double-cost delta -0.10. Used only to motivate a slower low-turnover cluster variant. Dispersion prediction missed.

### A06-concentrated-uncrowded-leadership

V1 wave 2; sequential candidate 6.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(minimum(X[\"return_60_rank\"], X[\"return_20_rank\"]), 10)\n    t = rolling_mean(X[\"turnover_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = 1.5 * r - t - 0.5 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 5,
    "weight_cap": 0.35,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Concentrating the persistent two-horizon, low-turnover leadership signal in five positions increases exposure to its strongest steady leaders while retaining slow rebalancing.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 0,
  "trial_id": "fd5dd32f44534deebb53fdd0f0038b57",
  "feedback": {
    "metrics": {
      "breadth_high": [
        2.07,
        1.77,
        2.37
      ],
      "breadth_low": [
        -2.03,
        -2.44,
        -1.68
      ],
      "breadth_mid": [
        0.46,
        0.27,
        0.71
      ],
      "cluster_hhi": [
        0.3,
        0.28,
        0.32
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        -0.05,
        -0.12,
        0.03
      ],
      "dispersion_high": [
        -0.17,
        -0.62,
        0.24
      ],
      "dispersion_low": [
        0.25,
        -0.08,
        0.53
      ],
      "dispersion_mid": [
        0.6,
        0.36,
        0.92
      ],
      "double_cost_delta": [
        -0.05,
        -0.05,
        -0.04
      ],
      "excess_cagr_band": [
        0.15,
        0.2,
        -0.1,
        0.45
      ],
      "excess_dd_duration_frac": [
        0.2,
        0.15,
        0.9
      ],
      "excess_gross_sharpe": [
        1.1,
        0.2,
        1.9
      ],
      "excess_max_dd": [
        0.36,
        0.24,
        0.7
      ],
      "excess_sharpe": [
        0.8,
        -0.1,
        1.6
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
        6,
        6,
        7
      ],
      "holding_p50": [
        12,
        11,
        12
      ],
      "holding_p75": [
        18,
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
        0.07,
        0.03,
        0.13
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.02,
        0.02,
        0.03
      ],
      "rank_ic_10": [
        0.04,
        0.02,
        0.06
      ],
      "rank_ic_20": [
        0.05,
        0.03,
        0.07
      ],
      "rank_ic_5": [
        0.03,
        0.02,
        0.05
      ],
      "rank_ic_60": [
        0.08,
        0.06,
        0.1
      ],
      "size_rank": [
        0.23,
        0.21,
        0.26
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
        0.83,
        0.91
      ],
      "turnover": [
        19.09,
        17.56,
        20.21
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
        0,
        0,
        0.15
      ],
      "volatility_high": [
        0.26,
        -0.17,
        0.6
      ],
      "volatility_low": [
        -0.03,
        -0.29,
        0.24
      ],
      "volatility_mid": [
        0.29,
        -0.06,
        0.66
      ],
      "volatility_rank": [
        0.32,
        0.3,
        0.34
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Construction variant of A04, not a new independent mechanism. Five-position concentration keeps the 0.15 lower CAGR band but reduces excess Sharpe to 0.8 and worsens excess maximum drawdown to 0.36. Top-five weight 0.87 and HHI 0.17 indicate substantive exposure. Exact V2 failed.

V2 exact-match result:
```json
{
  "label": "A06-concentrated-uncrowded-leadership",
  "V1_trial_id": "fd5dd32f44534deebb53fdd0f0038b57",
  "V2_trial_id": "e0864e3a376e4a878af8af7efee015fe",
  "field_equality": {
    "signal_code": true,
    "construction": true,
    "hypothesis": true,
    "regime_prediction": true
  },
  "threshold": "fail"
}
```

### A07-uncrowded-mediumtrend

V1 wave 2; sequential candidate 7.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(X[\"return_60_rank\"], 20)\n    t = rolling_mean(X[\"turnover_rank\"], 20)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = r - 1.5 * t - 0.25 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 10,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "A long-smoothed medium-horizon trend combined with a stronger low-turnover preference identifies uncrowded durable leaders and reduces signal switching.",
  "regime_prediction": "dispersion:low>high"
}
```

Raw V1 result:
```json
{
  "index": 1,
  "trial_id": "d9716cd61b614547933cda5e9e8e5bce",
  "feedback": {
    "metrics": {
      "breadth_high": [
        2,
        1.78,
        2.32
      ],
      "breadth_low": [
        -2.06,
        -2.37,
        -1.78
      ],
      "breadth_mid": [
        0.22,
        0,
        0.38
      ],
      "cluster_hhi": [
        0.24,
        0.22,
        0.26
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        -0.03,
        -0.08,
        0.02
      ],
      "dispersion_high": [
        -0.3,
        -0.64,
        0.03
      ],
      "dispersion_low": [
        0.15,
        -0.04,
        0.38
      ],
      "dispersion_mid": [
        0.48,
        0.27,
        0.77
      ],
      "double_cost_delta": [
        -0.04,
        -0.05,
        -0.04
      ],
      "excess_cagr_band": [
        0,
        0.05,
        -0.15,
        0.25
      ],
      "excess_dd_duration_frac": [
        0.3,
        0.15,
        0.9
      ],
      "excess_gross_sharpe": [
        0.7,
        -0.2,
        1.7
      ],
      "excess_max_dd": [
        0.32,
        0.25,
        0.72
      ],
      "excess_sharpe": [
        0.3,
        -0.6,
        1.3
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
        7,
        7,
        8
      ],
      "holding_p50": [
        14,
        14,
        15
      ],
      "holding_p75": [
        24,
        21,
        26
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
        0.11,
        0.06,
        0.15
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.03,
        0.03,
        0.04
      ],
      "rank_ic_10": [
        0.06,
        0.04,
        0.08
      ],
      "rank_ic_20": [
        0.08,
        0.06,
        0.1
      ],
      "rank_ic_5": [
        0.05,
        0.04,
        0.07
      ],
      "rank_ic_60": [
        0.11,
        0.08,
        0.14
      ],
      "size_rank": [
        0.21,
        0.19,
        0.22
      ],
      "slippage": [
        0.0002,
        0.0001,
        0.0002
      ],
      "t1_retention": [
        0,
        0,
        0
      ],
      "top5_weight": [
        0.48,
        0.47,
        0.5
      ],
      "turnover": [
        15.75,
        14.88,
        16.72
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
        0.11,
        -0.23,
        0.45
      ],
      "volatility_low": [
        -0.04,
        -0.25,
        0.15
      ],
      "volatility_mid": [
        0.1,
        -0.11,
        0.38
      ],
      "volatility_rank": [
        0.3,
        0.28,
        0.32
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Long-smoothed medium-horizon strength with stronger turnover penalty gives CAGR band beginning 0.00 and excess Sharpe 0.3. Lower turnover 15.75 and positive long IC 0.11 do not overcome weak realized portfolio growth. Dispersion prediction hit; not selected.

### A08-uncrowded-cluster-leaders

V1 wave 2; sequential candidate 8.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    c = rolling_mean(X[\"cluster_rel_return_rank\"], 20)\n    r = rolling_mean(X[\"return_60_rank\"], 10)\n    t = rolling_mean(X[\"turnover_rank\"], 20)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = c + 0.5 * r - 1.25 * t - 0.5 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 10,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Sustained within-cluster leadership combined with low turnover and moderate volatility aversion should retain the cluster signal's long-horizon information while reducing friction.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 2,
  "trial_id": "79e37c2993af4743b0dbd2e465981a8a",
  "feedback": {
    "metrics": {
      "breadth_high": [
        2.21,
        1.94,
        2.45
      ],
      "breadth_low": [
        -2.24,
        -2.56,
        -1.92
      ],
      "breadth_mid": [
        0.32,
        0.13,
        0.46
      ],
      "cluster_hhi": [
        0.28,
        0.26,
        0.31
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        -0.01,
        -0.05,
        0.03
      ],
      "dispersion_high": [
        -0.25,
        -0.65,
        0.09
      ],
      "dispersion_low": [
        0.28,
        0.04,
        0.51
      ],
      "dispersion_mid": [
        0.45,
        0.17,
        0.73
      ],
      "double_cost_delta": [
        -0.05,
        -0.05,
        -0.04
      ],
      "excess_cagr_band": [
        0.05,
        0.1,
        -0.1,
        0.35
      ],
      "excess_dd_duration_frac": [
        0.3,
        0.15,
        0.9
      ],
      "excess_gross_sharpe": [
        0.9,
        0,
        2
      ],
      "excess_max_dd": [
        0.3,
        0.23,
        0.68
      ],
      "excess_sharpe": [
        0.6,
        -0.4,
        1.6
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
        7,
        7,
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
        0.48
      ],
      "monotonicity": [
        0.1,
        0.05,
        0.15
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.04,
        0.03,
        0.05
      ],
      "rank_ic_10": [
        0.07,
        0.05,
        0.09
      ],
      "rank_ic_20": [
        0.09,
        0.06,
        0.11
      ],
      "rank_ic_5": [
        0.06,
        0.04,
        0.07
      ],
      "rank_ic_60": [
        0.13,
        0.1,
        0.15
      ],
      "size_rank": [
        0.24,
        0.22,
        0.26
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
        0.49,
        0.47,
        0.5
      ],
      "turnover": [
        17.87,
        16.73,
        18.98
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
        0.05,
        0,
        0.1
      ],
      "volatility_high": [
        0.13,
        -0.28,
        0.56
      ],
      "volatility_low": [
        0.05,
        -0.15,
        0.25
      ],
      "volatility_mid": [
        0.14,
        -0.08,
        0.39
      ],
      "volatility_rank": [
        0.24,
        0.22,
        0.26
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Low-turnover cluster variant improves the faster cluster account but remains below the leading V1 group: CAGR band starts 0.05 and excess Sharpe 0.6. IC60 0.13 is strong, turnover 17.87 and double-cost delta -0.05 are moderate; IC ranking alone is insufficient for the objective.

### A09-quiet-strength-interaction

V1 wave 2; sequential candidate 9.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(minimum(X[\"return_60_rank\"], X[\"return_20_rank\"]), 15)\n    t = rolling_mean(X[\"turnover_rank\"], 15)\n    h = rolling_mean(X[\"drawdown_60_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = 2.0 * r * (1.0 - t) + 0.25 * h - 0.25 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 8,
    "weight_cap": 0.35,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Multiplying persistent two-horizon strength by low turnover favors leaders jointly satisfying uncrowded and durable-trend conditions, with near-high persistence reinforcing orderly trends.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 3,
  "trial_id": "7f7d28b21e4e4739b8b19c2f0854d8eb",
  "feedback": {
    "metrics": {
      "breadth_high": [
        2.16,
        1.85,
        2.43
      ],
      "breadth_low": [
        -2.13,
        -2.44,
        -1.77
      ],
      "breadth_mid": [
        0.35,
        0.11,
        0.53
      ],
      "cluster_hhi": [
        0.25,
        0.23,
        0.26
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        -0.04,
        -0.1,
        0.01
      ],
      "dispersion_high": [
        -0.34,
        -0.65,
        -0.05
      ],
      "dispersion_low": [
        0.34,
        0.05,
        0.6
      ],
      "dispersion_mid": [
        0.61,
        0.33,
        0.85
      ],
      "double_cost_delta": [
        -0.05,
        -0.06,
        -0.05
      ],
      "excess_cagr_band": [
        0.1,
        0.15,
        -0.1,
        0.35
      ],
      "excess_dd_duration_frac": [
        0.15,
        0.15,
        0.9
      ],
      "excess_gross_sharpe": [
        1,
        0.1,
        1.7
      ],
      "excess_max_dd": [
        0.32,
        0.22,
        0.59
      ],
      "excess_sharpe": [
        0.7,
        -0.2,
        1.4
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.11,
        0.1,
        0.11
      ],
      "holding_p25": [
        7,
        6,
        7
      ],
      "holding_p50": [
        13,
        12,
        13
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
        0.45,
        0.42,
        0.47
      ],
      "monotonicity": [
        0.08,
        0.03,
        0.11
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.03,
        0.02,
        0.03
      ],
      "rank_ic_10": [
        0.05,
        0.03,
        0.06
      ],
      "rank_ic_20": [
        0.06,
        0.04,
        0.08
      ],
      "rank_ic_5": [
        0.04,
        0.03,
        0.05
      ],
      "rank_ic_60": [
        0.09,
        0.07,
        0.12
      ],
      "size_rank": [
        0.23,
        0.21,
        0.24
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
        0.59,
        0.56,
        0.61
      ],
      "turnover": [
        18.07,
        16.69,
        19.07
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
        0.21,
        -0.11,
        0.55
      ],
      "volatility_low": [
        0.07,
        -0.14,
        0.25
      ],
      "volatility_mid": [
        0.13,
        -0.1,
        0.41
      ],
      "volatility_rank": [
        0.36,
        0.34,
        0.38
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Multiplicative quiet-strength variant yields CAGR band beginning 0.10 and excess Sharpe 0.7, turnover 18.07, cost delta -0.05 and delay -0.04. Nondegenerate top-five weight 0.59 and HHI 0.11. Selected in a tied V1 group using submission order; exact V2 failed.

V2 exact-match result:
```json
{
  "label": "A09-quiet-strength-interaction",
  "V1_trial_id": "7f7d28b21e4e4739b8b19c2f0854d8eb",
  "V2_trial_id": "9cd2fdbfae42469c8d4894bcc36e4c81",
  "field_equality": {
    "signal_code": true,
    "construction": true,
    "hypothesis": true,
    "regime_prediction": true
  },
  "threshold": "fail"
}
```

### A10-uncrowded-nearhigh

V1 wave 2; sequential candidate 10.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    h = rolling_mean(minimum(X[\"drawdown_60_rank\"], X[\"drawdown_20_rank\"]), 20)\n    t = rolling_mean(X[\"turnover_rank\"], 20)\n    r = rolling_mean(X[\"return_60_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = h + 0.5 * r - 1.5 * t - 0.25 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 15,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Long-smoothed proximity to both recent highs and medium-horizon highs, conditioned on low turnover, should capture quiet leadership without chasing rapidly changing breakouts.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 4,
  "trial_id": "88188df3ee5a4dd390e2fd9eff16abe0",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.81,
        1.59,
        2.07
      ],
      "breadth_low": [
        -1.82,
        -2.13,
        -1.53
      ],
      "breadth_mid": [
        0.33,
        0.19,
        0.5
      ],
      "cluster_hhi": [
        0.24,
        0.22,
        0.26
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        -0.02,
        -0.06,
        0.02
      ],
      "dispersion_high": [
        -0.15,
        -0.45,
        0.08
      ],
      "dispersion_low": [
        0.19,
        0.04,
        0.39
      ],
      "dispersion_mid": [
        0.42,
        0.25,
        0.67
      ],
      "double_cost_delta": [
        -0.04,
        -0.04,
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
        0.85
      ],
      "excess_gross_sharpe": [
        1.1,
        0.2,
        2.1
      ],
      "excess_max_dd": [
        0.24,
        0.19,
        0.49
      ],
      "excess_sharpe": [
        0.7,
        -0.1,
        1.7
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.05,
        0.05,
        0.06
      ],
      "holding_p25": [
        8,
        7,
        8
      ],
      "holding_p50": [
        15,
        15,
        16
      ],
      "holding_p75": [
        28,
        25,
        31
      ],
      "limit_rejection": [
        0,
        0,
        0
      ],
      "momentum_rank": [
        0.44,
        0.42,
        0.46
      ],
      "monotonicity": [
        0.08,
        0.04,
        0.12
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.04,
        0.03,
        0.04
      ],
      "rank_ic_10": [
        0.06,
        0.04,
        0.08
      ],
      "rank_ic_20": [
        0.08,
        0.05,
        0.1
      ],
      "rank_ic_5": [
        0.05,
        0.04,
        0.06
      ],
      "rank_ic_60": [
        0.11,
        0.09,
        0.14
      ],
      "size_rank": [
        0.27,
        0.24,
        0.29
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
        0.33,
        0.32,
        0.34
      ],
      "turnover": [
        14.42,
        13.52,
        15.38
      ],
      "underwater_1_5": [
        0.05,
        0,
        0.1
      ],
      "underwater_21_plus": [
        0.8,
        0.65,
        0.9
      ],
      "underwater_6_20": [
        0.05,
        0,
        0.15
      ],
      "volatility_high": [
        0.22,
        -0.02,
        0.46
      ],
      "volatility_low": [
        -0.04,
        -0.2,
        0.13
      ],
      "volatility_mid": [
        0.15,
        -0.02,
        0.33
      ],
      "volatility_rank": [
        0.22,
        0.19,
        0.23
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Low-turnover near-high variant yields CAGR band beginning 0.10 and excess Sharpe 0.7. Turnover 14.42, cost delta -0.04, delay -0.02 and excess maximum drawdown 0.24 are relatively restrained. Selected before V2 as the sixth distinct definition; the precommitted follow-up failed.

V2 exact-match result:
```json
{
  "label": "A10-uncrowded-nearhigh",
  "V1_trial_id": "88188df3ee5a4dd390e2fd9eff16abe0",
  "V2_trial_id": "3c236230c0884c1e9028c487c0a5f3f3",
  "field_equality": {
    "signal_code": true,
    "construction": true,
    "hypothesis": true,
    "regime_prediction": true
  },
  "threshold": "fail"
}
```

### A11-uncrowded-shorttrend-persistence

V1 wave 3; sequential candidate 11.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(X[\"return_20_rank\"], 10)\n    t = rolling_mean(X[\"turnover_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = 1.5 * r - t - 0.5 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 15,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Persistent positive short-horizon relative strength, low turnover and low volatility may identify developing steady leadership earlier than a two-horizon minimum while remaining a trend-following signal.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 0,
  "trial_id": "6345693e61504e13909660a583caba79",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.62,
        1.36,
        1.89
      ],
      "breadth_low": [
        -1.64,
        -2,
        -1.3
      ],
      "breadth_mid": [
        0.34,
        0.22,
        0.49
      ],
      "cluster_hhi": [
        0.2,
        0.18,
        0.22
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        0.01,
        -0.04,
        0.05
      ],
      "dispersion_high": [
        -0.15,
        -0.45,
        0.09
      ],
      "dispersion_low": [
        0.23,
        0.03,
        0.48
      ],
      "dispersion_mid": [
        0.39,
        0.19,
        0.63
      ],
      "double_cost_delta": [
        -0.05,
        -0.05,
        -0.04
      ],
      "excess_cagr_band": [
        0.1,
        0.15,
        0,
        0.3
      ],
      "excess_dd_duration_frac": [
        0.2,
        0.1,
        0.9
      ],
      "excess_gross_sharpe": [
        1.2,
        0.5,
        2.1
      ],
      "excess_max_dd": [
        0.27,
        0.18,
        0.51
      ],
      "excess_sharpe": [
        0.7,
        0.1,
        1.6
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.05,
        0.05,
        0.05
      ],
      "holding_p25": [
        6,
        6,
        7
      ],
      "holding_p50": [
        12,
        11,
        12
      ],
      "holding_p75": [
        18,
        17,
        18
      ],
      "limit_rejection": [
        0,
        0,
        0
      ],
      "momentum_rank": [
        0.41,
        0.38,
        0.44
      ],
      "monotonicity": [
        0.07,
        0.03,
        0.1
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.02,
        0.01,
        0.03
      ],
      "rank_ic_10": [
        0.03,
        0.01,
        0.05
      ],
      "rank_ic_20": [
        0.04,
        0.02,
        0.07
      ],
      "rank_ic_5": [
        0.03,
        0.01,
        0.04
      ],
      "rank_ic_60": [
        0.08,
        0.05,
        0.1
      ],
      "size_rank": [
        0.21,
        0.19,
        0.23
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
        0.31,
        0.29,
        0.33
      ],
      "turnover": [
        17.76,
        16.44,
        19
      ],
      "underwater_1_5": [
        0.05,
        0,
        0.05
      ],
      "underwater_21_plus": [
        0.85,
        0.7,
        0.9
      ],
      "underwater_6_20": [
        0.05,
        0,
        0.15
      ],
      "volatility_high": [
        0.23,
        -0.06,
        0.47
      ],
      "volatility_low": [
        0.02,
        -0.14,
        0.23
      ],
      "volatility_mid": [
        0.1,
        -0.09,
        0.29
      ],
      "volatility_rank": [
        0.29,
        0.26,
        0.31
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Positive short-horizon trend persistence, not oversold reversal. CAGR band begins 0.10, excess Sharpe 0.7, turnover 17.76 and delay +0.01. It ties the selected fifth/sixth candidates on the declared two ranking fields but loses the submission-order tie resolution. Not queried on V2.

### A12-cluster-consistent-steady-leadership

V1 wave 3; sequential candidate 12.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(minimum(X[\"return_60_rank\"], X[\"return_20_rank\"]), 10)\n    c = rolling_mean(X[\"cluster_rel_return_rank\"], 10)\n    t = rolling_mean(X[\"turnover_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = r + 0.75 * c - t - 0.5 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 15,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Combining persistent two-horizon market leadership with sustained within-cluster leadership should distinguish steady uncrowded winners from strength driven only by their cluster.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 1,
  "trial_id": "b222de069ea84052ada5210ded36e10c",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.89,
        1.71,
        2.11
      ],
      "breadth_low": [
        -1.73,
        -2.07,
        -1.44
      ],
      "breadth_mid": [
        0.34,
        0.18,
        0.47
      ],
      "cluster_hhi": [
        0.23,
        0.21,
        0.25
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        -0.02,
        -0.05,
        0.03
      ],
      "dispersion_high": [
        -0.14,
        -0.44,
        0.17
      ],
      "dispersion_low": [
        0.29,
        0.09,
        0.59
      ],
      "dispersion_mid": [
        0.51,
        0.25,
        0.71
      ],
      "double_cost_delta": [
        -0.04,
        -0.05,
        -0.04
      ],
      "excess_cagr_band": [
        0.15,
        0.2,
        0,
        0.4
      ],
      "excess_dd_duration_frac": [
        0.15,
        0.1,
        0.75
      ],
      "excess_gross_sharpe": [
        1.4,
        0.7,
        2.4
      ],
      "excess_max_dd": [
        0.23,
        0.17,
        0.48
      ],
      "excess_sharpe": [
        1,
        0.3,
        1.9
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.06,
        0.05,
        0.06
      ],
      "holding_p25": [
        7,
        6,
        7
      ],
      "holding_p50": [
        13,
        12,
        13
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
        0.45,
        0.42,
        0.47
      ],
      "monotonicity": [
        0.09,
        0.05,
        0.14
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.03,
        0.02,
        0.04
      ],
      "rank_ic_10": [
        0.06,
        0.04,
        0.08
      ],
      "rank_ic_20": [
        0.07,
        0.05,
        0.09
      ],
      "rank_ic_5": [
        0.05,
        0.03,
        0.06
      ],
      "rank_ic_60": [
        0.1,
        0.08,
        0.12
      ],
      "size_rank": [
        0.24,
        0.23,
        0.26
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
        0.33,
        0.32,
        0.34
      ],
      "turnover": [
        17.49,
        16.54,
        18.73
      ],
      "underwater_1_5": [
        0.05,
        0,
        0.1
      ],
      "underwater_21_plus": [
        0.75,
        0.55,
        0.9
      ],
      "underwater_6_20": [
        0.1,
        0,
        0.2
      ],
      "volatility_high": [
        0.25,
        -0.02,
        0.58
      ],
      "volatility_low": [
        0.03,
        -0.15,
        0.18
      ],
      "volatility_mid": [
        0.23,
        0.02,
        0.48
      ],
      "volatility_rank": [
        0.27,
        0.25,
        0.29
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Only exact-match V2 threshold pass. V1 CAGR band [0.15,0.20,0.00,0.40], excess Sharpe [1.0,0.3,1.9], turnover 17.49, cost delta -0.04 and delay -0.02. Top-five weight 0.33, HHI 0.06 and cluster HHI 0.23 show no near-zero investment collapse. IC rises from 0.03 at horizon 1 to 0.10 at horizon 60. Breadth prediction hit, but low-breadth feedback remains negative. V2 exposes no return, Sharpe, exposure or friction metrics, so these numbers are V1 only.

V2 exact-match result:
```json
{
  "label": "A12-cluster-consistent-steady-leadership",
  "V1_trial_id": "b222de069ea84052ada5210ded36e10c",
  "V2_trial_id": "da4e2c24002b416397aaa607965f269c",
  "field_equality": {
    "signal_code": true,
    "construction": true,
    "hypothesis": true,
    "regime_prediction": true
  },
  "threshold": "pass"
}
```

### A13-nearhigh-confirmed-uncrowded-trend

V1 wave 3; sequential candidate 13.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(minimum(X[\"return_60_rank\"], X[\"return_20_rank\"]), 10)\n    h = rolling_mean(minimum(X[\"drawdown_60_rank\"], X[\"drawdown_20_rank\"]), 10)\n    t = rolling_mean(X[\"turnover_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = 1.5 * r + 0.75 * h - t - 0.5 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 15,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Near-high persistence confirms uncrowded two-horizon leaders and should reject noisy trend rankings without sacrificing a diversified high-exposure portfolio.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 2,
  "trial_id": "58370dbb57274548a3e0408f3c6bd579",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.73,
        1.46,
        2.04
      ],
      "breadth_low": [
        -1.76,
        -2.15,
        -1.42
      ],
      "breadth_mid": [
        0.31,
        0.1,
        0.47
      ],
      "cluster_hhi": [
        0.21,
        0.2,
        0.23
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        0,
        -0.06,
        0.06
      ],
      "dispersion_high": [
        -0.26,
        -0.57,
        0.01
      ],
      "dispersion_low": [
        0.29,
        0.12,
        0.47
      ],
      "dispersion_mid": [
        0.44,
        0.21,
        0.65
      ],
      "double_cost_delta": [
        -0.04,
        -0.05,
        -0.04
      ],
      "excess_cagr_band": [
        0.05,
        0.1,
        -0.1,
        0.3
      ],
      "excess_dd_duration_frac": [
        0.2,
        0.15,
        0.85
      ],
      "excess_gross_sharpe": [
        1,
        0.1,
        1.9
      ],
      "excess_max_dd": [
        0.26,
        0.22,
        0.64
      ],
      "excess_sharpe": [
        0.6,
        -0.4,
        1.5
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.05,
        0.05,
        0.06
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
        0.43,
        0.4,
        0.45
      ],
      "monotonicity": [
        0.06,
        0.02,
        0.09
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.02,
        0.02,
        0.03
      ],
      "rank_ic_10": [
        0.04,
        0.02,
        0.05
      ],
      "rank_ic_20": [
        0.05,
        0.02,
        0.06
      ],
      "rank_ic_5": [
        0.03,
        0.02,
        0.04
      ],
      "rank_ic_60": [
        0.07,
        0.05,
        0.09
      ],
      "size_rank": [
        0.28,
        0.26,
        0.3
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
        0.32,
        0.31,
        0.34
      ],
      "turnover": [
        17.57,
        16.36,
        18.59
      ],
      "underwater_1_5": [
        0.05,
        0,
        0.05
      ],
      "underwater_21_plus": [
        0.85,
        0.7,
        0.9
      ],
      "underwater_6_20": [
        0.05,
        0,
        0.1
      ],
      "volatility_high": [
        0.09,
        -0.3,
        0.4
      ],
      "volatility_low": [
        0.04,
        -0.12,
        0.21
      ],
      "volatility_mid": [
        0.17,
        -0.01,
        0.35
      ],
      "volatility_rank": [
        0.28,
        0.25,
        0.3
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Adding near-high confirmation to A04 weakens account economics: CAGR band begins 0.05 and excess Sharpe 0.6 at turnover 17.57. IC60 0.07 and cost delta -0.04 do not justify selecting this added feature.

### A14-long-smoothed-uncrowded-trend

V1 wave 3; sequential candidate 14.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(minimum(X[\"return_60_rank\"], X[\"return_20_rank\"]), 20)\n    t = rolling_mean(X[\"turnover_rank\"], 20)\n    v = rolling_mean(X[\"volatility_rank\"], 20)\n    s = 1.5 * r - t - 0.5 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 15,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Longer smoothing of consistent two-horizon strength, turnover and volatility should preserve durable trend leadership and reduce churn relative to shorter-smoothed leadership.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 3,
  "trial_id": "413eeef656e94528b1bdf1d6d2332aa0",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.88,
        1.67,
        2.11
      ],
      "breadth_low": [
        -1.79,
        -2.08,
        -1.51
      ],
      "breadth_mid": [
        0.36,
        0.21,
        0.53
      ],
      "cluster_hhi": [
        0.22,
        0.2,
        0.23
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        -0.03,
        -0.09,
        0.02
      ],
      "dispersion_high": [
        -0.19,
        -0.47,
        0.08
      ],
      "dispersion_low": [
        0.24,
        0,
        0.44
      ],
      "dispersion_mid": [
        0.57,
        0.36,
        0.79
      ],
      "double_cost_delta": [
        -0.04,
        -0.04,
        -0.03
      ],
      "excess_cagr_band": [
        0.15,
        0.2,
        0,
        0.35
      ],
      "excess_dd_duration_frac": [
        0.15,
        0.1,
        0.75
      ],
      "excess_gross_sharpe": [
        1.3,
        0.5,
        2.2
      ],
      "excess_max_dd": [
        0.32,
        0.18,
        0.54
      ],
      "excess_sharpe": [
        0.9,
        0.1,
        1.8
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.06,
        0.05,
        0.06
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
        20,
        22
      ],
      "limit_rejection": [
        0,
        0,
        0
      ],
      "momentum_rank": [
        0.44,
        0.42,
        0.46
      ],
      "monotonicity": [
        0.07,
        0.03,
        0.11
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.03,
        0.02,
        0.03
      ],
      "rank_ic_10": [
        0.04,
        0.02,
        0.06
      ],
      "rank_ic_20": [
        0.05,
        0.03,
        0.08
      ],
      "rank_ic_5": [
        0.03,
        0.02,
        0.05
      ],
      "rank_ic_60": [
        0.08,
        0.06,
        0.11
      ],
      "size_rank": [
        0.25,
        0.24,
        0.27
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
        0.33,
        0.32,
        0.34
      ],
      "turnover": [
        16.38,
        15.3,
        17.26
      ],
      "underwater_1_5": [
        0.05,
        0,
        0.1
      ],
      "underwater_21_plus": [
        0.75,
        0.65,
        0.9
      ],
      "underwater_6_20": [
        0.1,
        0,
        0.15
      ],
      "volatility_high": [
        0.19,
        -0.08,
        0.5
      ],
      "volatility_low": [
        0.06,
        -0.11,
        0.24
      ],
      "volatility_mid": [
        0.22,
        -0.03,
        0.42
      ],
      "volatility_rank": [
        0.32,
        0.29,
        0.34
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Longer smoothing variant of A04 retains the 0.15 lower CAGR band but excess Sharpe drops to 0.9; turnover falls to 16.38 and cost delta is -0.04. Actual account evidence does not establish domination. Exact V2 failed.

V2 exact-match result:
```json
{
  "label": "A14-long-smoothed-uncrowded-trend",
  "V1_trial_id": "413eeef656e94528b1bdf1d6d2332aa0",
  "V2_trial_id": "e4595475009c40a9b3bd86f7b9013ad2",
  "field_equality": {
    "signal_code": true,
    "construction": true,
    "hypothesis": true,
    "regime_prediction": true
  },
  "threshold": "fail"
}
```

### A15-quiet-close-confirmed-leadership

V1 wave 3; sequential candidate 15.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(minimum(X[\"return_60_rank\"], X[\"return_20_rank\"]), 10)\n    t = rolling_mean(X[\"turnover_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    p = rolling_mean(X[\"close_pos_in_range\"], 10)\n    q = rolling_mean(X[\"vol_ratio_5_20\"], 10)\n    s = 1.5 * r - t - 0.5 * v + 0.25 * p - 0.25 * minimum(q, 3.0)\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 15,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Quiet recent volume and sustained strong closes provide secondary confirmation for low-turnover two-horizon leaders, preserving their durable trend while filtering crowded breakouts.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 4,
  "trial_id": "acb366a55a5a4a1eb0f34b253003c270",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.64,
        1.36,
        1.9
      ],
      "breadth_low": [
        -1.68,
        -2.05,
        -1.37
      ],
      "breadth_mid": [
        0.29,
        0.14,
        0.47
      ],
      "cluster_hhi": [
        0.2,
        0.18,
        0.22
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        0.01,
        -0.05,
        0.07
      ],
      "dispersion_high": [
        -0.32,
        -0.62,
        0.02
      ],
      "dispersion_low": [
        0.29,
        0.08,
        0.51
      ],
      "dispersion_mid": [
        0.49,
        0.3,
        0.71
      ],
      "double_cost_delta": [
        -0.04,
        -0.05,
        -0.04
      ],
      "excess_cagr_band": [
        0.05,
        0.1,
        -0.1,
        0.3
      ],
      "excess_dd_duration_frac": [
        0.2,
        0.1,
        0.9
      ],
      "excess_gross_sharpe": [
        1,
        0.1,
        2
      ],
      "excess_max_dd": [
        0.26,
        0.19,
        0.61
      ],
      "excess_sharpe": [
        0.6,
        -0.3,
        1.5
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.05,
        0.05,
        0.06
      ],
      "holding_p25": [
        7,
        6,
        7
      ],
      "holding_p50": [
        13,
        12,
        13
      ],
      "holding_p75": [
        19,
        18,
        19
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
        0.07,
        0.03,
        0.11
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.03,
        0.02,
        0.03
      ],
      "rank_ic_10": [
        0.05,
        0.03,
        0.07
      ],
      "rank_ic_20": [
        0.06,
        0.04,
        0.08
      ],
      "rank_ic_5": [
        0.04,
        0.02,
        0.06
      ],
      "rank_ic_60": [
        0.09,
        0.07,
        0.11
      ],
      "size_rank": [
        0.24,
        0.23,
        0.26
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
        0.32,
        0.31,
        0.33
      ],
      "turnover": [
        16.75,
        15.76,
        17.8
      ],
      "underwater_1_5": [
        0.05,
        0,
        0.05
      ],
      "underwater_21_plus": [
        0.85,
        0.7,
        0.9
      ],
      "underwater_6_20": [
        0.05,
        0,
        0.15
      ],
      "volatility_high": [
        0.08,
        -0.22,
        0.4
      ],
      "volatility_low": [
        0.05,
        -0.11,
        0.22
      ],
      "volatility_mid": [
        0.15,
        -0.03,
        0.34
      ],
      "volatility_rank": [
        0.28,
        0.26,
        0.3
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Adding strong-close and quiet-volume confirmation does not improve the durable leadership signal: CAGR band begins 0.05, excess Sharpe 0.6, turnover 16.75 and cost delta -0.04. Delay +0.01 is insufficient to offset weaker total growth; not selected.

### A16-eight-uncrowded-leaders

V1 wave 4; sequential candidate 16.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(minimum(X[\"return_60_rank\"], X[\"return_20_rank\"]), 10)\n    t = rolling_mean(X[\"turnover_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = 1.5 * r - t - 0.5 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 8,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Eight diversified positions in persistent two-horizon low-turnover leaders may balance stronger signal exposure with the instability seen in very concentrated leadership portfolios.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 0,
  "trial_id": "5857706953f546a2aa799e1bb4704218",
  "feedback": {
    "metrics": {
      "breadth_high": [
        2.03,
        1.69,
        2.38
      ],
      "breadth_low": [
        -2.06,
        -2.33,
        -1.73
      ],
      "breadth_mid": [
        0.41,
        0.25,
        0.61
      ],
      "cluster_hhi": [
        0.25,
        0.23,
        0.27
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        0,
        -0.06,
        0.07
      ],
      "dispersion_high": [
        -0.3,
        -0.61,
        -0.01
      ],
      "dispersion_low": [
        0.35,
        0.1,
        0.63
      ],
      "dispersion_mid": [
        0.56,
        0.29,
        0.83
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
        0.35
      ],
      "excess_dd_duration_frac": [
        0.2,
        0.15,
        0.9
      ],
      "excess_gross_sharpe": [
        1,
        0.2,
        1.8
      ],
      "excess_max_dd": [
        0.33,
        0.21,
        0.62
      ],
      "excess_sharpe": [
        0.7,
        -0.1,
        1.5
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.11,
        0.1,
        0.11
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
        0.44,
        0.42,
        0.47
      ],
      "monotonicity": [
        0.07,
        0.04,
        0.12
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.02,
        0.02,
        0.03
      ],
      "rank_ic_10": [
        0.04,
        0.02,
        0.06
      ],
      "rank_ic_20": [
        0.05,
        0.03,
        0.07
      ],
      "rank_ic_5": [
        0.03,
        0.02,
        0.05
      ],
      "rank_ic_60": [
        0.08,
        0.06,
        0.1
      ],
      "size_rank": [
        0.23,
        0.21,
        0.25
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
        0.55,
        0.6
      ],
      "turnover": [
        18.09,
        16.64,
        19.37
      ],
      "underwater_1_5": [
        0.05,
        0,
        0.05
      ],
      "underwater_21_plus": [
        0.85,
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
        -0.24,
        0.49
      ],
      "volatility_low": [
        0.08,
        -0.12,
        0.26
      ],
      "volatility_mid": [
        0.21,
        -0.08,
        0.51
      ],
      "volatility_rank": [
        0.31,
        0.28,
        0.34
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Eight-position construction variant of A04 gives CAGR band beginning 0.10 and excess Sharpe 0.7, below its broader original. Turnover 18.09, top-five weight 0.58 and HHI 0.11 are nondegenerate. No V2 budget spent on this lower-ranking construction.

### A17-ten-uncrowded-leaders

V1 wave 4; sequential candidate 17.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(minimum(X[\"return_60_rank\"], X[\"return_20_rank\"]), 10)\n    t = rolling_mean(X[\"turnover_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = 1.5 * r - t - 0.5 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 10,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Ten positions in persistent two-horizon low-turnover leaders may retain broad leadership diversification while increasing exposure to the strongest steady trends.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 1,
  "trial_id": "9e7ea1ad7d98430dbec9abad6cb438bf",
  "feedback": {
    "metrics": {
      "breadth_high": [
        2.11,
        1.86,
        2.45
      ],
      "breadth_low": [
        -2.04,
        -2.41,
        -1.83
      ],
      "breadth_mid": [
        0.33,
        0.12,
        0.55
      ],
      "cluster_hhi": [
        0.24,
        0.22,
        0.25
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        0,
        -0.06,
        0.05
      ],
      "dispersion_high": [
        -0.3,
        -0.72,
        0.02
      ],
      "dispersion_low": [
        0.33,
        0.1,
        0.57
      ],
      "dispersion_mid": [
        0.6,
        0.31,
        0.86
      ],
      "double_cost_delta": [
        -0.05,
        -0.05,
        -0.04
      ],
      "excess_cagr_band": [
        0.1,
        0.15,
        -0.05,
        0.4
      ],
      "excess_dd_duration_frac": [
        0.15,
        0.1,
        0.9
      ],
      "excess_gross_sharpe": [
        1.1,
        0.3,
        2
      ],
      "excess_max_dd": [
        0.32,
        0.22,
        0.61
      ],
      "excess_sharpe": [
        0.7,
        -0.1,
        1.6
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
        7,
        6,
        7
      ],
      "holding_p50": [
        13,
        12,
        13
      ],
      "holding_p75": [
        19,
        18,
        19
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
        0.07,
        0.04,
        0.11
      ],
      "neighbor_delta": [
        0,
        0,
        0
      ],
      "rank_ic_1": [
        0.02,
        0.02,
        0.03
      ],
      "rank_ic_10": [
        0.04,
        0.02,
        0.06
      ],
      "rank_ic_20": [
        0.05,
        0.03,
        0.07
      ],
      "rank_ic_5": [
        0.03,
        0.02,
        0.04
      ],
      "rank_ic_60": [
        0.08,
        0.06,
        0.11
      ],
      "size_rank": [
        0.24,
        0.23,
        0.26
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
        0.48,
        0.47,
        0.5
      ],
      "turnover": [
        18.36,
        17.12,
        19.22
      ],
      "underwater_1_5": [
        0.05,
        0,
        0.05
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
        0.15,
        -0.17,
        0.49
      ],
      "volatility_low": [
        0.04,
        -0.12,
        0.24
      ],
      "volatility_mid": [
        0.23,
        -0.02,
        0.48
      ],
      "volatility_rank": [
        0.32,
        0.29,
        0.34
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Ten-position construction variant of A04 gives CAGR band beginning 0.10 and excess Sharpe 0.7, turnover 18.36, top-five weight 0.48 and HHI 0.09. Concentration does not improve the declared objective over the fifteen-position original; not selected.

### A18-trend-emphasized-uncrowded-leaders

V1 wave 4; sequential candidate 18.

Exact submission:
```json
{
  "signal_code": "def f(X):\n    r = rolling_mean(minimum(X[\"return_60_rank\"], X[\"return_20_rank\"]), 10)\n    t = rolling_mean(X[\"turnover_rank\"], 10)\n    v = rolling_mean(X[\"volatility_rank\"], 10)\n    s = 2.5 * r - t - 0.5 * v\n    return fillna(s, -999.0)",
  "construction": {
    "mode": "long_only",
    "top_k": 15,
    "weight_cap": 0.2,
    "rebalance_step": 20,
    "volatility_target": 0.95
  },
  "hypothesis": "Giving persistent two-horizon strength greater weight while retaining low-turnover and low-volatility preferences may improve growth capture without reducing portfolio breadth or increasing rebalance frequency.",
  "regime_prediction": "breadth:high>low"
}
```

Raw V1 result:
```json
{
  "index": 2,
  "trial_id": "9a17439b926a492bba2f1ded6ee45fed",
  "feedback": {
    "metrics": {
      "breadth_high": [
        1.62,
        1.41,
        1.85
      ],
      "breadth_low": [
        -1.57,
        -1.87,
        -1.3
      ],
      "breadth_mid": [
        0.3,
        0.12,
        0.49
      ],
      "cluster_hhi": [
        0.17,
        0.16,
        0.19
      ],
      "commission_tax": [
        0.0001,
        0.0001,
        0.0001
      ],
      "delay_delta": [
        0,
        -0.07,
        0.08
      ],
      "dispersion_high": [
        -0.18,
        -0.48,
        0.06
      ],
      "dispersion_low": [
        0.22,
        -0.02,
        0.45
      ],
      "dispersion_mid": [
        0.45,
        0.26,
        0.66
      ],
      "double_cost_delta": [
        -0.04,
        -0.05,
        -0.04
      ],
      "excess_cagr_band": [
        0.1,
        0.15,
        -0.05,
        0.3
      ],
      "excess_dd_duration_frac": [
        0.25,
        0.15,
        0.85
      ],
      "excess_gross_sharpe": [
        1.1,
        0.3,
        1.8
      ],
      "excess_max_dd": [
        0.3,
        0.17,
        0.5
      ],
      "excess_sharpe": [
        0.7,
        -0.1,
        1.4
      ],
      "halt_fraction": [
        0,
        0,
        0
      ],
      "holding_hhi": [
        0.05,
        0.05,
        0.06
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
        0.41,
        0.39,
        0.45
      ],
      "monotonicity": [
        0.04,
        0,
        0.07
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
        0,
        0.04
      ],
      "rank_ic_5": [
        0.01,
        0,
        0.02
      ],
      "rank_ic_60": [
        0.04,
        0.01,
        0.06
      ],
      "size_rank": [
        0.25,
        0.23,
        0.27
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
        0.32,
        0.31,
        0.33
      ],
      "turnover": [
        17.14,
        15.97,
        18.51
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
        0.05,
        0,
        0.15
      ],
      "volatility_high": [
        0.16,
        -0.18,
        0.43
      ],
      "volatility_low": [
        0.05,
        -0.16,
        0.19
      ],
      "volatility_mid": [
        0.16,
        -0.01,
        0.4
      ],
      "volatility_rank": [
        0.38,
        0.35,
        0.41
      ]
    },
    "prediction_hit": true
  }
}
```

Economic review:
Higher trend coefficient is a parameter variant, not an independent mechanism. CAGR band begins 0.10 and excess Sharpe 0.7, turnover 17.14 and cost delta -0.04. IC60 falls to 0.04, and no improvement in account economics justifies selecting it.

## Raw V2 wave receipts

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "6aea6d41d74d458cae903df0a65dd493",
      "feedback": {
        "threshold": "fail"
      }
    },
    {
      "index": 1,
      "trial_id": "da4e2c24002b416397aaa607965f269c",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "index": 2,
      "trial_id": "e4595475009c40a9b3bd86f7b9013ad2",
      "feedback": {
        "threshold": "fail"
      }
    },
    {
      "index": 3,
      "trial_id": "e0864e3a376e4a878af8af7efee015fe",
      "feedback": {
        "threshold": "fail"
      }
    },
    {
      "index": 4,
      "trial_id": "9cd2fdbfae42469c8d4894bcc36e4c81",
      "feedback": {
        "threshold": "fail"
      }
    }
  ]
}
```

## Raw precommitted sixth-candidate receipt

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "3c236230c0884c1e9028c487c0a5f3f3",
      "feedback": {
        "threshold": "fail"
      }
    }
  ]
}
```

## Final budget and closeout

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

Completed four V1 waves of 5 + 5 + 5 + 3 = 18 queries, then one V2 wave of 5 plus the precommitted follow-up of 1 = 6 queries. V1 remaining 0; V2 remaining 0. C5 changed from 454 to 478, a difference of 24 matching the submitted query count. No V0 query, duplicate V2 definition, repair retry or signal syntax rejection occurred. All 18 tested candidates have an economic review above. Elapsed research wall time is not supplied by the allowed oracle responses and is not fabricated.

Completed deliverable: one eligible finalist, A12, with V1 trial b222de069ea84052ada5210ded36e10c and exact-match V2 trial da4e2c24002b416397aaa607965f269c. A04/A14/A06/A09/A10 failed V2 and are explicitly excluded. Further confirmation or deployment is outside this proposer assignment.

