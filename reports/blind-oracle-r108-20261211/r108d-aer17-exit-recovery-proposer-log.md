# R108 C4/D blind proposer log — market-wide exits and recovery

Campaign `r108d-aer17-exit-recovery` · dedicated `blind-r108d` oracle · proposer ChatGPT gpt-6.2-astra, xhigh · `contaminated_retest`.

## Finding

The inherited parent P returned an excess-CAGR point bin of [0.10, 0.15] and excess Sharpe of 0.8 on V1. Two new definitions reached [0.15, 0.20] and 0.9. D3 exits after a previously high market dispersion percentile falls for long enough to confirm contraction. It hit its high-dispersion prediction. E4 retains exposure on a broadening recovery and missed its high-breadth prediction. Its tie with D3 gives no measured incremental gain for the override. Their excess-CAGR uncertainty bounds were both [0.00, 0.35], compared with [−0.05, 0.30] for P. Differences between reported bins do not provide a paired confidence interval.

P, D3 and E4 each had a reported `excess_max_dd` point value of 0.21. Turnover point values were 22.28, 19.91 and 21.69 respectively. Thus two leaders separated in turnover even with the same CAGR and Sharpe bins. Adding a longer recovery requirement to D3 (M4) dropped its CAGR bin to [0.05, 0.10]. Replacing the dispersion measure (A4) tied the parent. Exit/re-entry dates, raw account returns and opportunity costs of individual missed trades are unobserved. These results cannot identify a causal trade or establish account-level superiority.

All six exact V2 replays passed the public threshold, including the parent. Five passes belong to new definitions. No V2 relative ordering or incremental economics are observable. Root owns account comparison, lock, unseal and cleanup.

## Contract and accounting

The only information source was the dedicated oracle. The new signals use its admitted features and causal finite trailing windows. Every gate is computed from a broadcast `cs_mean` market quantity or transformations of such quantities. A closed gate assigns −999 to every asset. An open gate returns the exact finite parent score. P has no gate. Ranking, positive-score eligibility, Top1, weight cap, volatility target and rebalance step are fixed. Realized exposure and turnover can therefore change. No V0 or V3 evaluations.

V1 spent 18 reservations across four waves (5 + 4 + 5 + 4), comprising one inherited control and 17 new gate definitions. D3, M4 and E4 explicitly share the contraction trigger. Other components and hypotheses are identified for each entry below. V2 spent six reservations across waves of five and one. Every trial returned feedback. No tool or submission failures, duplicate reservations, retries or substitutions occurred. “New” denotes a definition in this campaign; global novelty was unavailable to a blind proposer.

### Schema and oracle checkpoints

```json

{
  "schema": {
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
        "positive_score"
      ],
      "mode": [
        "long_only"
      ],
      "rebalance_step": [
        20
      ],
      "top_k": [
        1
      ],
      "volatility_target": [
        1
      ],
      "weight_cap": [
        1
      ]
    },
    "budgets": {
      "V1": 18,
      "V2": 6
    },
    "tags": {
      "asset_class": "etf",
      "universe_type": "time_series"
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
    "V0_counted": false,
    "signal_operators": {
      "cs_mean": "cs_mean(x) or x.cs_mean(): T x N input, asset axis=1; ignore NaN, all-NaN row gives NaN, reject infinity; broadcast each row mean to T x N. Sorted reduction is column-permutation invariant. Use fillna explicitly.",
      "mean/std": "Rejected on new submissions (including method calls) before reservation: SIGNAL_PermissionError:<line>. Historical definitions retain the original NumPy whole-panel scalar reductions, not per-date cross-sectional statistics."
    },
    "feedback_schema": {
      "excess_cagr_band": [
        "point_estimate_bin_lower",
        "point_estimate_bin_upper",
        "interval_lower",
        "interval_upper"
      ],
      "excess_cagr_band_rank_index": 0
    }
  },
  "initial_budget": {
    "remaining": {
      "V1": 18,
      "V2": 6
    },
    "C5": 655,
    "V0": "unlimited"
  },
  "after_W2_budget": {
    "remaining": {
      "V1": 9,
      "V2": 6
    },
    "C5": 664,
    "V0": "unlimited"
  },
  "after_W4_budget": {
    "remaining": {
      "V1": 0,
      "V2": 6
    },
    "C5": 673,
    "V0": "unlimited"
  },
  "final_budget": {
    "remaining": {
      "V1": 0,
      "V2": 0
    },
    "C5": 679,
    "V0": "unlimited"
  }
}

```

### Timing

Offsets start at the first V1 submission. Durations measure the proposer’s observed wait for the entire oracle wave. Per-trial execution, server queue time and account compute time were unavailable.

| Vault | Wave | Start offset (s) | Wave elapsed (s) | Count |
| --- | --- | ---: | ---: | ---: |
| V1 | W1 | 0.000 | 38.137 | 5 |
| V1 | W2 | 64.621 | 46.612 | 4 |
| V1 | W3 | 155.381 | 46.696 | 5 |
| V1 | W4 | 237.249 | 36.561 | 4 |
| V2 | R1 | 305.341 | 22.137 | 5 |
| V2 | R2 | 334.117 | 3.646 | 1 |

Summed submission-call time 193.789 s. First submission to last replay response 337.763 s. C5 advanced from 655 to 679.

## Frozen ranking and replay mapping

Order is descending V1 excess_cagr_band[0], then descending excess_sharpe[0], then ascending definition digest and trial ID. Index 2 of the CAGR band is the uncertainty lower bound. Every V1 identity scored successfully and was distinct. The top six were frozen together before the first V2 call, including P in its matched-control role. Regime prediction and V2 threshold were excluded from ranking.

SHA-256 of compact UTF-8 JSON of the four exact submission fields, recursively sorted object keys, with numeric 1.0 serialized as 1. No trailing newline. The advisory digest is local because the oracle returns no definition digest. Semantic distinctness also checked on signal_code and construction.

| Rank | Definition | V1 trial | CAGR point bin | CAGR uncertainty bounds | Sharpe point | Prediction hit | Definition digest | V2 trial / threshold |
| ---: | --- | --- | --- | --- | ---: | --- | --- | --- |
| 1 | E4 | `fa94abe89c6f43afb478b6fd603bc2e3` | 0.15 to 0.2 | 0 to 0.35 | 0.9 | false | `83f48f5918f6160a45525c90cb3944b7d7a829c851fa6b300a633f1da96671ba` | `73b3248d4eae4a06ba41392298441db1` / pass |
| 2 | D3 | `9cf580fa77a14bf7aec5184e74219246` | 0.15 to 0.2 | 0 to 0.35 | 0.9 | true | `d1bdfe2c7c09fe0e50ec3c049804749b699cf0226a81d9ca5a378c44ab2e3a47` | `0ba0d219d3cd4584877d3a79ca195c68` / pass |
| 3 | P (inherited control) | `1f19cd84759c45d9b4c726af65250642` | 0.1 to 0.15 | -0.05 to 0.3 | 0.8 | false | `06ad059de4274958703975a62232d47ddddf9cc4337db414d99183ca3429eb55` | `0b0494fd1bc94ee38d44da3e79df1e85` / pass |
| 4 | H2 | `c5dbb50e51004f3fb9eccc7c660932df` | 0.1 to 0.15 | -0.05 to 0.35 | 0.8 | true | `62684dd92097a512a76d4465792610bd9b579e0a569759e85c33ba119040b859` | `075f08e768d74c44b90cacda8dbb5254` / pass |
| 5 | A4 | `3bc44199277f4956b4d1d8ce01c4668a` | 0.1 to 0.15 | 0 to 0.35 | 0.8 | true | `a207e9b42aa829db5b28c2d3ed8c336a6f37ab499ef680f1081981d84a2e27ff` | `5411d9d116fc47739084101e515fba17` / pass |
| 6 | I3 | `d4873993c26c48a8ad815333df338a3a` | 0.1 to 0.15 | -0.05 to 0.3 | 0.8 | false | `cef78f0f138215ca7fec11c71eaab6201e0637d7a176944b68382b87b96b53f1` | `bf32de3884a94615b695a28a048951ae` / pass |
| 7 | Q1 | `336554f5080848e299a0650a9e2b478f` | 0.1 to 0.15 | 0 to 0.35 | 0.8 | false | `e790bb55471c9bdf6c33492c11581b5c0773bc0d52de970a97ea9d905402106a` | — |
| 8 | C2 | `61398383737049a8894e4e4302df7603` | 0.1 to 0.15 | -0.05 to 0.25 | 0.7 | true | `26007ad1ebb893480f255466ab69489fe4d2f711a7243aa16fc4b1f9e08536e6` | — |
| 9 | T2 | `12eb0c9248dd40e886af4d291922a80b` | 0.1 to 0.15 | -0.1 to 0.3 | 0.7 | true | `4386bd4b262eb5ae8be2dd9ef3e4f26594cf4387170f92321368e490b08b1b7b` | — |
| 10 | L3 | `2ed17f036901427097d07a72dc935cc6` | 0.1 to 0.15 | -0.05 to 0.3 | 0.7 | true | `e41cfdcaa06f05d45a8757255efc34d8231f4a76dd9dd236cec121f4bb7a8022` | — |
| 11 | U4 | `c080946f7951404bb1f061a15ff2730a` | 0.1 to 0.15 | 0 to 0.25 | 0.7 | false | `e8fa256aaf3171d05252bc88fbdf8220448e3b9f09f5213fa96b5ebf17019169` | — |
| 12 | J1 | `5fab32dcaabf42cea2e1ec63ea215ae8` | 0.1 to 0.15 | -0.05 to 0.3 | 0.6 | false | `5066bfcae2ef1e2d26ab86dada99f3ab2233cba0ea864f7bb3adbeec9ecc33f6` | — |
| 13 | R2 | `a3cb9108d1dc4c699305827fc9b253aa` | 0.05 to 0.1 | -0.05 to 0.3 | 0.6 | true | `3736aa77c1f0469371def8e5d0b7b718416853373fb61b8bee34d1ad0a47bf95` | — |
| 14 | B1 | `8e1bbaa6be7d4d8ab1d10d317e0ebace` | 0.05 to 0.1 | -0.1 to 0.25 | 0.6 | false | `3aff98c14999796976e70754ea76ec11c1cc6ba21bc9b74bb3a2fbac53dea65a` | — |
| 15 | V1 | `08e86938dabe44aaa61ad002e9105061` | 0.05 to 0.1 | -0.05 to 0.25 | 0.5 | false | `46550cb1f073dc2c949ae358bc0b3a901eb7a187bc306c526eb6c316f2acd211` | — |
| 16 | F3 | `0f1b6adf2ab04e8cbfb5fcbdb54578eb` | 0.05 to 0.1 | -0.1 to 0.3 | 0.5 | true | `4a9ccc5b82ce367ec97efea094ec959ab7cefa79424c3a4e02b0cabbea1a91d3` | — |
| 17 | M4 | `cf4abd4e47544f46b67effe06823dfd5` | 0.05 to 0.1 | -0.05 to 0.25 | 0.5 | true | `cf9cd3fc68d3d50504c29e02a11ec63185f4fe37e2e1743225c4bdfa16f2a48a` | — |
| 18 | N3 | `3e63db086a3a48feaec4bf76db5baf6b` | -0.05 to 0 | -0.15 to 0.15 | -0.1 | true | `7d928748b7db401e540b0953d0d4fb12ceca0e3c8fb8c325b5e6f1e07e755689` | — |

## Submission ledger

Each wave records its pre-submission rationale, exact JSON request as sent and full public response in original order. Candidate metadata lists the predeclared falsifier. The submitted hypothesis identifies the mechanism delta, and the prediction in the request is the frozen regime claim. Ordinary JSON numeric representations of 1 and 1.0 denote the same construction value. The first exact entry is P. Wave labels and candidate labels are scoped by their columns.

### V1 wave W1

First experiment compares breadth persistence, joint stress, volatility deceleration and breadth of parent eligibility against the exact parent. Freeze advisory order for all eligible distinct V1 definitions: descending excess_cagr_band[0], descending excess_sharpe[0], ascending definition digest then trial ID. Replay at most six unchanged. No V2-guided changes.

| Index | Definition | Predeclared falsifier |
| ---: | --- | --- |
| 0 | P | Control only. A scored parent is required for point-bin comparisons. |
| 1 | B1 | Reject incremental value if V1 excess-CAGR point bin is no higher than the matched parent; assess Sharpe and prediction separately. |
| 2 | J1 | Reject incremental value if V1 excess-CAGR point bin is no higher than the matched parent; inspect predicted dispersion ordering. |
| 3 | V1 | Reject incremental value if V1 excess-CAGR point bin is no higher than the matched parent; inspect predicted volatility ordering. |
| 4 | Q1 | Reject incremental value if V1 excess-CAGR point bin is no higher than the matched parent; inspect breadth prediction. Availability uses the parent's -999 guard as a lower sentinel. |

**Exact request**

```json

{
  "campaign_id": "r108d-aer17-exit-recovery",
  "vault": "V1",
  "submissions": [
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = minimum(s, s - rolling_mean(s, 20))\n    return fillna(q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Inherited matched control: frozen parent ranking and q-positive eligibility, with no market gate. Reference only; not a new candidate.",
      "regime_prediction": "breadth:high>low"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    b = cs_mean(X['breadth_percentile'])\n    weak = where(fillna(b, 0.5) < 0.35, 1.0, 0.0)\n    gate = fillna(rolling_mean(weak, 6), 0.0) < 0.66\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Exit when weak market breadth occupies at least four of the last six dates. Isolated weak readings should not interrupt the parent; clearing the persistence threshold restores exposure.",
      "regime_prediction": "breadth:high>low"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    b = fillna(cs_mean(X['breadth_percentile']), 0.5)\n    d = fillna(cs_mean(X['dispersion_percentile']), 0.5)\n    joint = where(b < 0.45, where(d > 0.65, 1.0, 0.0), 0.0)\n    gate = fillna(rolling_mean(joint, 3), 0.0) < 0.66\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Weak breadth with high dispersion on two of three dates confirms a fragmented selloff. Reopening after joint stress subsides should screen fragile leaders without exiting on breadth noise alone.",
      "regime_prediction": "dispersion:low>high"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    v = fillna(cs_mean(X['volatility_percentile']), 0.5)\n    short = fillna(rolling_mean(v, 3), v)\n    anchor = fillna(rolling_mean(shift(v, 3), 10), v)\n    elevated = fillna(rolling_mean(v, 10), 0.5)\n    gate = where(elevated > 0.65, short < anchor, 1.0)\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Sustained high market volatility calls for cash until recent volatility falls below its preceding ten-date level. Deceleration should reopen before the absolute volatility regime normalizes.",
      "regime_prediction": "volatility:low>high"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    z = minimum(s, s - rolling_mean(s, 20))\n    pos = where(q > 0.0, 1.0, 0.0)\n    avail = where(fillna(z, -999.0) > -999.0, 1.0, 0.0)\n    frac = cs_mean(pos) / maximum(cs_mean(avail), 0.000001)\n    gate = fillna(rolling_mean(frac, 5), 0.0) > 0.15\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Require sustained participation by positive parent scores across the market. A scarcity of eligible peers should identify isolated leaders and recovery of peer participation should justify re-entry.",
      "regime_prediction": "breadth:high>low"
    }
  ]
}

```

**Complete returned results**

```json

{"results":[
{"index":0,"trial_id":"1f19cd84759c45d9b4c726af65250642","feedback":{"metrics":{"breadth_high":[-0.17,-0.47,0.14],"breadth_low":[0.42,0.05,0.73],"breadth_mid":[0.19,-0.05,0.4],"cluster_hhi":[0.92,0.86,0.97],"commission_tax":[0,0,0],"delay_delta":[0,-0.05,0.05],"dispersion_high":[0.38,0.01,0.68],"dispersion_low":[0.02,-0.13,0.14],"dispersion_mid":[0.01,-0.18,0.18],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,-0.05,0.3],"excess_dd_duration_frac":[0.25,0.1,0.9],"excess_gross_sharpe":[0.9,-0.1,1.5],"excess_max_dd":[0.21,0.18,0.5],"excess_sharpe":[0.8,-0.1,1.5],"halt_fraction":[0,0,0],"holding_hhi":[0.92,0.86,0.97],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,16,17],"limit_rejection":[0,0,0],"momentum_rank":[0.5,0.47,0.53],"monotonicity":[0.02,-0.01,0.06],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.03],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.02,0,0.03],"rank_ic_5":[0.01,-0.01,0.02],"rank_ic_60":[0,-0.02,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.93,0.86,0.97],"turnover":[22.28,20.92,23.72],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.8,0.65,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.3,0.01,0.53],"volatility_low":[0.09,-0.14,0.27],"volatility_mid":[0.05,-0.15,0.26],"volatility_rank":[0.48,0.42,0.54]},"prediction_hit":false}},
{"index":1,"trial_id":"8e1bbaa6be7d4d8ab1d10d317e0ebace","feedback":{"metrics":{"breadth_high":[-0.42,-0.74,-0.18],"breadth_low":[0.57,0.16,0.88],"breadth_mid":[0.16,-0.04,0.34],"cluster_hhi":[0.83,0.76,0.89],"commission_tax":[0,0,0],"delay_delta":[0,-0.04,0.05],"dispersion_high":[0.3,-0.04,0.54],"dispersion_low":[0,-0.13,0.14],"dispersion_mid":[-0.01,-0.17,0.14],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.05,0.1,-0.1,0.25],"excess_dd_duration_frac":[0.25,0.15,0.9],"excess_gross_sharpe":[0.7,-0.1,1.2],"excess_max_dd":[0.25,0.19,0.5],"excess_sharpe":[0.6,-0.2,1.2],"halt_fraction":[0,0,0],"holding_hhi":[0.83,0.76,0.89],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,15,17],"limit_rejection":[0,0,0],"momentum_rank":[0.45,0.41,0.49],"monotonicity":[0.02,0,0.04],"neighbor_delta":[0,0,0],"rank_ic_1":[0.02,0,0.03],"rank_ic_10":[0.01,0,0.03],"rank_ic_20":[0.02,0,0.03],"rank_ic_5":[0.01,-0.01,0.02],"rank_ic_60":[0,-0.02,0.01],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.83,0.76,0.9],"turnover":[20.21,18.78,21.65],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.85,0.75,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.21,-0.03,0.42],"volatility_low":[0.1,-0.11,0.28],"volatility_mid":[0.01,-0.2,0.19],"volatility_rank":[0.43,0.37,0.49]},"prediction_hit":false}},
{"index":2,"trial_id":"5fab32dcaabf42cea2e1ec63ea215ae8","feedback":{"metrics":{"breadth_high":[-0.42,-0.72,-0.15],"breadth_low":[0.57,0.3,0.96],"breadth_mid":[0.17,-0.01,0.36],"cluster_hhi":[0.83,0.77,0.87],"commission_tax":[0,0,0],"delay_delta":[-0.01,-0.05,0.04],"dispersion_high":[0.32,0,0.61],"dispersion_low":[-0.01,-0.17,0.13],"dispersion_mid":[-0.01,-0.21,0.17],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,-0.05,0.3],"excess_dd_duration_frac":[0.25,0.1,0.9],"excess_gross_sharpe":[0.7,-0.1,1.4],"excess_max_dd":[0.31,0.17,0.57],"excess_sharpe":[0.6,-0.2,1.3],"halt_fraction":[0,0,0],"holding_hhi":[0.83,0.77,0.87],"holding_p25":[6,5,6],"holding_p50":[11,10,12],"holding_p75":[16,15,17],"limit_rejection":[0,0,0],"momentum_rank":[0.45,0.41,0.48],"monotonicity":[0.02,0,0.05],"neighbor_delta":[0,0,0],"rank_ic_1":[0.02,0,0.03],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.02,0.01,0.04],"rank_ic_5":[0.01,0,0.03],"rank_ic_60":[0,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.83,0.77,0.88],"turnover":[19.92,18.12,21.11],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.8,0.7,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.24,0,0.56],"volatility_low":[0.05,-0.11,0.24],"volatility_mid":[0.04,-0.17,0.25],"volatility_rank":[0.43,0.38,0.48]},"prediction_hit":false}},
{"index":3,"trial_id":"08e86938dabe44aaa61ad002e9105061","feedback":{"metrics":{"breadth_high":[-0.72,-1.04,-0.33],"breadth_low":[0.81,0.46,1.15],"breadth_mid":[0.13,-0.07,0.4],"cluster_hhi":[0.71,0.65,0.79],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.03,0.06],"dispersion_high":[0.25,-0.03,0.57],"dispersion_low":[0.01,-0.11,0.12],"dispersion_mid":[-0.02,-0.21,0.17],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.05,0.1,-0.05,0.25],"excess_dd_duration_frac":[0.3,0.1,0.9],"excess_gross_sharpe":[0.5,-0.1,1.3],"excess_max_dd":[0.27,0.17,0.51],"excess_sharpe":[0.5,-0.1,1.3],"halt_fraction":[0,0,0],"holding_hhi":[0.71,0.65,0.79],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,15,17],"limit_rejection":[0,0,0],"momentum_rank":[0.39,0.35,0.43],"monotonicity":[0.01,-0.02,0.04],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,-0.01,0.03],"rank_ic_10":[0,-0.01,0.02],"rank_ic_20":[0.01,-0.01,0.02],"rank_ic_5":[0,-0.02,0.02],"rank_ic_60":[0.01,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.71,0.65,0.79],"turnover":[17.27,15.68,19.02],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.7,0.9],"underwater_6_20":[0.05,0,0.15],"volatility_high":[0.13,-0.08,0.43],"volatility_low":[0.06,-0.12,0.28],"volatility_mid":[0.06,-0.18,0.31],"volatility_rank":[0.4,0.34,0.45]},"prediction_hit":false}},
{"index":4,"trial_id":"336554f5080848e299a0650a9e2b478f","feedback":{"metrics":{"breadth_high":[-0.17,-0.45,0.19],"breadth_low":[0.42,0.1,0.78],"breadth_mid":[0.19,0.02,0.43],"cluster_hhi":[0.92,0.88,0.97],"commission_tax":[0,0,0],"delay_delta":[0,-0.05,0.04],"dispersion_high":[0.38,0.14,0.71],"dispersion_low":[0.02,-0.11,0.16],"dispersion_mid":[0.01,-0.15,0.19],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,0,0.35],"excess_dd_duration_frac":[0.25,0.1,0.7],"excess_gross_sharpe":[0.9,0.3,1.7],"excess_max_dd":[0.21,0.15,0.48],"excess_sharpe":[0.8,0.2,1.6],"halt_fraction":[0,0,0],"holding_hhi":[0.92,0.88,0.97],"holding_p25":[6,5,6],"holding_p50":[11,11,11],"holding_p75":[16,16,17],"limit_rejection":[0,0,0],"momentum_rank":[0.5,0.48,0.53],"monotonicity":[0.02,-0.01,0.05],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.03],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.02,0,0.03],"rank_ic_5":[0.01,-0.01,0.03],"rank_ic_60":[0,-0.02,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.93,0.88,0.97],"turnover":[22.28,21.14,23.69],"underwater_1_5":[0,0,0.1],"underwater_21_plus":[0.8,0.65,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.3,0.07,0.55],"volatility_low":[0.09,-0.13,0.32],"volatility_mid":[0.05,-0.17,0.25],"volatility_rank":[0.48,0.43,0.55]},"prediction_hit":false}}
]}

```

### V1 wave W2

W1 P .10/.8, B1 .05/.6, J1 .10/.6, V1 .05/.5, Q1 .10/.8 (CAGR point-bin lower/Sharpe point). All predictions missed. Do not tune the low-breadth, high-volatility, or peer floor levels. Retain the observation that P did better in low breadth and high dispersion, then test different exhaustion and recovery paths. These directions are adaptive on contaminated V1.

| Index | Definition | Predeclared falsifier |
| ---: | --- | --- |
| 0 | H2 | V1 excess-CAGR point bin must strictly exceed the parent for incremental support; inspect breadth order. |
| 1 | T2 | Reject incremental value for a V1 excess-CAGR point bin no higher than the parent; inspect breadth order. |
| 2 | C2 | V1 excess-CAGR point bin must exceed the parent; inspect dispersion ordering. |
| 3 | R2 | V1 excess-CAGR point bin must exceed the parent; inspect dispersion ordering. A tie with a simple persistence gate does not isolate recovery value. |

**Exact request**

```json

{
  "campaign_id": "r108d-aer17-exit-recovery",
  "vault": "V1",
  "submissions": [
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    b = fillna(cs_mean(X['breadth_percentile']), 0.5)\n    hot = where(b > 0.65, 1.0, 0.0)\n    gate = fillna(rolling_mean(hot, 5), 0.0) < 0.79\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Persistent broad participation may mark exhaustion of the leader trade. Close on four of five elevated breadth observations, then restore exposure as that cluster clears.",
      "regime_prediction": "breadth:low>high"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    b = fillna(cs_mean(X['breadth_percentile']), 0.5)\n    prior = fillna(rolling_mean(shift(b, 3), 7), 0.5)\n    now = fillna(rolling_mean(b, 3), b)\n    gate = where(prior > 0.65, now > prior - 0.12, 1.0)\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Exit on a confirmed reversal after broad strength, rather than during intact strength. Exposure resumes on a rebound or when the old high-breadth episode leaves the finite window.",
      "regime_prediction": "breadth:low>high"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    v = fillna(cs_mean(X['volatility_percentile']), 0.5)\n    d = fillna(cs_mean(X['dispersion_percentile']), 0.5)\n    quiet = where(v < 0.45, where(d < 0.45, 1.0, 0.0), 0.0)\n    gate = fillna(rolling_mean(quiet, 5), 0.0) < 0.59\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "When low volatility and low dispersion persist together, few leaders may compensate for risk. Exit on three quiet dates in five and resume when the joint compression unwinds.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    b = fillna(cs_mean(X['breadth_percentile']), 0.5)\n    d = fillna(cs_mean(X['dispersion_percentile']), 0.5)\n    hot = fillna(rolling_mean(b, 8), 0.5)\n    reset = fillna(rolling_mean(shift(b, 2), 5), b) - fillna(rolling_mean(b, 2), b)\n    renew = fillna(rolling_mean(d, 2), d) - fillna(rolling_mean(shift(d, 2), 5), d)\n    recovery = where(reset > 0.10, renew > 0.0, 0.0)\n    gate = where(hot > 0.60, recovery, 1.0)\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "A hot breadth backdrop can persist after new cross-sectional opportunities emerge. Allow an early reopening when breadth resets and dispersion expands during the same recent window.",
      "regime_prediction": "dispersion:high>low"
    }
  ]
}

```

**Complete returned results**

```json

{"results":[
{"index":0,"trial_id":"c5dbb50e51004f3fb9eccc7c660932df","feedback":{"metrics":{"breadth_high":[-0.18,-0.51,0.14],"breadth_low":[0.42,0.05,0.72],"breadth_mid":[0.18,-0.04,0.38],"cluster_hhi":[0.91,0.86,0.95],"commission_tax":[0,0,0],"delay_delta":[0,-0.05,0.06],"dispersion_high":[0.37,0.03,0.64],"dispersion_low":[0.02,-0.13,0.14],"dispersion_mid":[0,-0.2,0.18],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,-0.05,0.35],"excess_dd_duration_frac":[0.25,0.1,0.8],"excess_gross_sharpe":[0.8,0,1.6],"excess_max_dd":[0.21,0.17,0.46],"excess_sharpe":[0.8,-0.1,1.5],"halt_fraction":[0,0,0],"holding_hhi":[0.91,0.86,0.95],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,16,17],"limit_rejection":[0,0,0],"momentum_rank":[0.5,0.46,0.52],"monotonicity":[0.02,-0.01,0.05],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,-0.01,0.03],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.02,0,0.04],"rank_ic_5":[0.01,-0.01,0.02],"rank_ic_60":[0,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.91,0.86,0.96],"turnover":[21.98,20.52,23.16],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.8,0.65,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.29,0.03,0.53],"volatility_low":[0.09,-0.16,0.33],"volatility_mid":[0.05,-0.18,0.23],"volatility_rank":[0.48,0.43,0.53]},"prediction_hit":true}},
{"index":1,"trial_id":"12eb0c9248dd40e886af4d291922a80b","feedback":{"metrics":{"breadth_high":[-0.26,-0.58,0.02],"breadth_low":[0.45,0.13,0.76],"breadth_mid":[0.14,-0.06,0.35],"cluster_hhi":[0.88,0.82,0.93],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.04,0.05],"dispersion_high":[0.33,-0.01,0.6],"dispersion_low":[0.02,-0.14,0.14],"dispersion_mid":[-0.03,-0.19,0.16],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,-0.1,0.3],"excess_dd_duration_frac":[0.25,0.15,0.85],"excess_gross_sharpe":[0.7,-0.2,1.5],"excess_max_dd":[0.24,0.17,0.54],"excess_sharpe":[0.7,-0.3,1.4],"halt_fraction":[0,0,0],"holding_hhi":[0.88,0.82,0.93],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,16,17],"limit_rejection":[0,0,0],"momentum_rank":[0.48,0.44,0.51],"monotonicity":[0.02,-0.01,0.05],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.03],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.01,0,0.03],"rank_ic_5":[0.01,-0.01,0.02],"rank_ic_60":[0,-0.02,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.88,0.82,0.93],"turnover":[21.1,19.46,22.42],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.85,0.7,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.25,0,0.49],"volatility_low":[0.06,-0.17,0.24],"volatility_mid":[0.04,-0.2,0.29],"volatility_rank":[0.46,0.41,0.52]},"prediction_hit":true}},
{"index":2,"trial_id":"61398383737049a8894e4e4302df7603","feedback":{"metrics":{"breadth_high":[-0.69,-1.05,-0.29],"breadth_low":[0.84,0.51,1.13],"breadth_mid":[0.19,-0.02,0.36],"cluster_hhi":[0.71,0.63,0.79],"commission_tax":[0,0,0],"delay_delta":[0,-0.04,0.06],"dispersion_high":[0.31,-0.07,0.62],"dispersion_low":[0.04,-0.12,0.18],"dispersion_mid":[-0.01,-0.2,0.14],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,-0.05,0.25],"excess_dd_duration_frac":[0.3,0.1,0.9],"excess_gross_sharpe":[0.7,-0.1,1.3],"excess_max_dd":[0.31,0.18,0.53],"excess_sharpe":[0.7,-0.2,1.3],"halt_fraction":[0,0,0],"holding_hhi":[0.71,0.63,0.79],"holding_p25":[6,5,6],"holding_p50":[11,10,12],"holding_p75":[16,15,17],"limit_rejection":[0,0,0],"momentum_rank":[0.39,0.34,0.43],"monotonicity":[0.02,0,0.05],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.03],"rank_ic_10":[0.01,-0.01,0.02],"rank_ic_20":[0.01,0,0.02],"rank_ic_5":[0.01,-0.01,0.02],"rank_ic_60":[0,-0.02,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.71,0.63,0.79],"turnover":[16.97,14.52,18.63],"underwater_1_5":[0.05,0,0.05],"underwater_21_plus":[0.85,0.7,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.24,-0.01,0.47],"volatility_low":[0.15,-0.05,0.31],"volatility_mid":[-0.02,-0.29,0.17],"volatility_rank":[0.37,0.31,0.45]},"prediction_hit":true}},
{"index":3,"trial_id":"a3cb9108d1dc4c699305827fc9b253aa","feedback":{"metrics":{"breadth_high":[-0.42,-0.75,-0.08],"breadth_low":[0.54,0.2,0.84],"breadth_mid":[0.17,0,0.39],"cluster_hhi":[0.85,0.78,0.91],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.04,0.06],"dispersion_high":[0.27,-0.06,0.61],"dispersion_low":[0.03,-0.07,0.16],"dispersion_mid":[-0.02,-0.19,0.14],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.05,0.1,-0.05,0.3],"excess_dd_duration_frac":[0.4,0.15,0.9],"excess_gross_sharpe":[0.6,-0.1,1.5],"excess_max_dd":[0.24,0.18,0.53],"excess_sharpe":[0.6,-0.2,1.4],"halt_fraction":[0,0,0],"holding_hhi":[0.85,0.78,0.91],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,15,17],"limit_rejection":[0,0,0],"momentum_rank":[0.47,0.42,0.5],"monotonicity":[0.01,-0.02,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,-0.01,0.02],"rank_ic_10":[0.01,-0.01,0.02],"rank_ic_20":[0.01,0,0.03],"rank_ic_5":[0,-0.01,0.02],"rank_ic_60":[0.01,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.85,0.78,0.92],"turnover":[20.8,19.17,22.23],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.85,0.7,0.9],"underwater_6_20":[0.05,0,0.15],"volatility_high":[0.25,0.01,0.58],"volatility_low":[0.03,-0.19,0.25],"volatility_mid":[0.02,-0.2,0.19],"volatility_rank":[0.45,0.39,0.51]},"prediction_hit":true}}
]}

```

### V1 wave W3

W2 H2 tied P at .10/.8, T2 and C2 tied P on the CAGR bin but trailed on Sharpe, and early reopening R2 trailed on both. All regime signs hit, none established incremental value. Discard parameter tuning of these level tests. Examine directionless swings, finite post-shock recovery, quiet-market interactions, closing-pressure persistence and the loss of dispersion.

| Index | Definition | Predeclared falsifier |
| ---: | --- | --- |
| 0 | N3 | V1 excess-CAGR point bin must exceed the parent; inspect breadth ordering. No pathwise whipsaw counts are observable. |
| 1 | L3 | V1 excess-CAGR point bin must exceed the parent; inspect breadth ordering. Recovery may reopen and close within the same shock window. |
| 2 | F3 | V1 excess-CAGR point bin must exceed the parent; inspect volatility ordering. No threshold sweep. |
| 3 | I3 | V1 excess-CAGR point bin must exceed the parent; inspect breadth ordering. |
| 4 | D3 | V1 excess-CAGR point bin must exceed the parent; inspect dispersion ordering. |

**Exact request**

```json

{
  "campaign_id": "r108d-aer17-exit-recovery",
  "vault": "V1",
  "submissions": [
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    b = fillna(cs_mean(X['breadth_percentile']), 0.5)\n    u = b - shift(b, 1)\n    travel = fillna(rolling_mean(abs(u), 8), 0.0)\n    net = fillna(abs(b - shift(b, 8)), 0.0)\n    gate = where(travel > 0.10, net > 2.0 * travel, 1.0)\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Swinging breadth with little net movement indicates a noisy market for fixed-cadence leadership. Exit during large directionless swings, reopen when breadth becomes directional or swing size shrinks.",
      "regime_prediction": "breadth:low>high"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    v = fillna(cs_mean(X['volatility_percentile']), 0.5)\n    b = fillna(cs_mean(X['breadth_percentile']), 0.5)\n    shock = where(v > 0.75, where(b < 0.35, 1.0, 0.0), 0.0)\n    memory = fillna(rolling_mean(shock, 10), 0.0)\n    better = where(b > shift(b, 1), 1.0, 0.0)\n    recover = fillna(rolling_mean(better, 3), 0.0) > 0.66\n    gate = where(memory > 0.19, recover, 1.0)\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Two breadth-and-volatility shocks in ten sessions leave finite stress memory. Improving breadth on two of three dates allows re-entry while past shocks are still in memory.",
      "regime_prediction": "breadth:low>high"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    b = fillna(cs_mean(X['breadth_percentile']), 0.5)\n    v = fillna(cs_mean(X['volatility_percentile']), 0.5)\n    calm = where(v < 0.5, 1.0, 0.0)\n    broad = where(b > 0.5, 1.0, 0.0)\n    a = fillna(rolling_mean(calm, 10), 0.0)\n    h = fillna(rolling_mean(broad, 3), 0.0)\n    gate = where(a > 0.69, h < 0.66, 1.0)\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Broad strength is adverse only against a persistently quiet market lacking repricing opportunities. Exit when current breadth confirms that backdrop; reopen if either timescale clears.",
      "regime_prediction": "volatility:high>low"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    c = fillna(cs_mean(X['close_pos_in_range']), 0.5)\n    prior = fillna(rolling_mean(shift(c, 3), 12), c)\n    soft = where(c < prior, 1.0, 0.0)\n    gate = fillna(rolling_mean(soft, 4), 0.0) < 0.74\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Repeated market-wide weak closes relative to the prior closing-location baseline can confirm selling pressure without an absolute breadth cutoff. Reopen when that pressure ceases to persist.",
      "regime_prediction": "breadth:high>low"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    d = fillna(cs_mean(X['dispersion_percentile']), 0.5)\n    old = fillna(rolling_mean(shift(d, 4), 8), d)\n    recent = fillna(rolling_mean(d, 4), d)\n    collapse = where(old > 0.60, where(recent < old - 0.15, 1.0, 0.0), 0.0)\n    gate = fillna(rolling_mean(collapse, 3), 0.0) < 0.66\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "A collapse of dispersion after a differentiated market may signal the end of leader opportunities. Exit only after contraction persists and reopen once the contraction sequence breaks.",
      "regime_prediction": "dispersion:high>low"
    }
  ]
}

```

**Complete returned results**

```json

{"results":[
{"index":0,"trial_id":"3e63db086a3a48feaec4bf76db5baf6b","feedback":{"metrics":{"breadth_high":[-2.3,-2.62,-1.95],"breadth_low":[2.14,1.89,2.39],"breadth_mid":[0.04,-0.05,0.13],"cluster_hhi":[0.13,0.07,0.18],"commission_tax":[0,0,0],"delay_delta":[-0.01,-0.03,0.01],"dispersion_high":[-0.09,-0.32,0.23],"dispersion_low":[0.11,0.02,0.22],"dispersion_mid":[-0.01,-0.19,0.13],"double_cost_delta":[0,0,0],"excess_cagr_band":[-0.05,0,-0.15,0.15],"excess_dd_duration_frac":[0.85,0.25,0.9],"excess_gross_sharpe":[-0.1,-0.7,0.7],"excess_max_dd":[0.32,0.2,0.68],"excess_sharpe":[-0.1,-0.7,0.7],"halt_fraction":[0,0,0],"holding_hhi":[0.13,0.07,0.18],"holding_p25":[6,4,7],"holding_p50":[10,9,12],"holding_p75":[15,13,17],"limit_rejection":[0,0,0],"momentum_rank":[0.07,0.04,0.1],"monotonicity":[0,-0.01,0.01],"neighbor_delta":[0,0,0],"rank_ic_1":[0,-0.01,0.01],"rank_ic_10":[0,0,0.01],"rank_ic_20":[0.01,0,0.01],"rank_ic_5":[0,-0.01,0],"rank_ic_60":[0,0,0.01],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.13,0.07,0.18],"turnover":[3.25,1.94,4.29],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.85,0.9],"underwater_6_20":[0,0,0.05],"volatility_high":[0.05,-0.23,0.33],"volatility_low":[0.01,-0.19,0.16],"volatility_mid":[-0.09,-0.23,0.08],"volatility_rank":[0.07,0.03,0.1]},"prediction_hit":true}},
{"index":1,"trial_id":"2ed17f036901427097d07a72dc935cc6","feedback":{"metrics":{"breadth_high":[-0.54,-0.91,-0.19],"breadth_low":[0.74,0.44,1.1],"breadth_mid":[0.17,-0.05,0.37],"cluster_hhi":[0.78,0.7,0.86],"commission_tax":[0,0,0],"delay_delta":[-0.01,-0.04,0.03],"dispersion_high":[0.39,0.11,0.68],"dispersion_low":[-0.01,-0.16,0.12],"dispersion_mid":[-0.03,-0.23,0.15],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,-0.05,0.3],"excess_dd_duration_frac":[0.5,0.1,0.85],"excess_gross_sharpe":[0.8,0,1.6],"excess_max_dd":[0.3,0.15,0.49],"excess_sharpe":[0.7,0,1.5],"halt_fraction":[0,0,0],"holding_hhi":[0.78,0.7,0.86],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,15,16],"limit_rejection":[0,0,0],"momentum_rank":[0.43,0.38,0.47],"monotonicity":[0.02,-0.01,0.04],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.03],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.02,0,0.03],"rank_ic_5":[0.01,-0.01,0.02],"rank_ic_60":[0.01,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.79,0.7,0.86],"turnover":[19.18,17.09,20.91],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.85,0.7,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.32,0.07,0.59],"volatility_low":[0.09,-0.13,0.31],"volatility_mid":[-0.02,-0.23,0.19],"volatility_rank":[0.42,0.37,0.5]},"prediction_hit":true}},
{"index":2,"trial_id":"0f1b6adf2ab04e8cbfb5fcbdb54578eb","feedback":{"metrics":{"breadth_high":[-0.75,-1.04,-0.37],"breadth_low":[0.86,0.46,1.24],"breadth_mid":[0.15,-0.02,0.33],"cluster_hhi":[0.72,0.65,0.79],"commission_tax":[0,0,0],"delay_delta":[-0.01,-0.05,0.04],"dispersion_high":[0.27,-0.1,0.56],"dispersion_low":[0.01,-0.1,0.14],"dispersion_mid":[-0.02,-0.18,0.19],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.05,0.1,-0.1,0.3],"excess_dd_duration_frac":[0.55,0.1,0.9],"excess_gross_sharpe":[0.6,-0.3,1.3],"excess_max_dd":[0.31,0.2,0.57],"excess_sharpe":[0.5,-0.4,1.3],"halt_fraction":[0,0,0],"holding_hhi":[0.72,0.65,0.79],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,15,16],"limit_rejection":[0,0,0],"momentum_rank":[0.4,0.35,0.44],"monotonicity":[0.01,-0.02,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0,-0.01,0.02],"rank_ic_10":[0,-0.01,0.02],"rank_ic_20":[0.01,0,0.03],"rank_ic_5":[0,-0.01,0.02],"rank_ic_60":[0,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.73,0.65,0.8],"turnover":[17.87,16.25,19.2],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.75,0.9],"underwater_6_20":[0.05,0,0.15],"volatility_high":[0.32,0.02,0.55],"volatility_low":[0.05,-0.13,0.23],"volatility_mid":[-0.08,-0.38,0.18],"volatility_rank":[0.38,0.32,0.44]},"prediction_hit":true}},
{"index":3,"trial_id":"d4873993c26c48a8ad815333df338a3a","feedback":{"metrics":{"breadth_high":[-0.99,-1.3,-0.63],"breadth_low":[1.23,0.83,1.58],"breadth_mid":[0.18,0.04,0.39],"cluster_hhi":[0.6,0.52,0.65],"commission_tax":[0,0,0],"delay_delta":[-0.01,-0.04,0.04],"dispersion_high":[0.29,0,0.6],"dispersion_low":[0.09,-0.07,0.2],"dispersion_mid":[0.06,-0.14,0.21],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,-0.05,0.3],"excess_dd_duration_frac":[0.1,0.1,0.75],"excess_gross_sharpe":[0.9,0.1,1.5],"excess_max_dd":[0.19,0.17,0.47],"excess_sharpe":[0.8,0.1,1.4],"halt_fraction":[0,0,0],"holding_hhi":[0.6,0.52,0.65],"holding_p25":[6,5,7],"holding_p50":[11,10,12],"holding_p75":[16,15,18],"limit_rejection":[0,0,0],"momentum_rank":[0.33,0.29,0.37],"monotonicity":[0.02,0,0.05],"neighbor_delta":[0,0,0],"rank_ic_1":[0.02,0.01,0.03],"rank_ic_10":[0.01,0,0.03],"rank_ic_20":[0.01,0,0.03],"rank_ic_5":[0.01,0,0.02],"rank_ic_60":[0,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.6,0.52,0.66],"turnover":[14.03,12.11,15.49],"underwater_1_5":[0.05,0,0.05],"underwater_21_plus":[0.8,0.65,0.9],"underwater_6_20":[0.1,0,0.2],"volatility_high":[0.31,0.05,0.61],"volatility_low":[0.14,-0.02,0.35],"volatility_mid":[0,-0.16,0.14],"volatility_rank":[0.32,0.27,0.38]},"prediction_hit":false}},
{"index":4,"trial_id":"9cf580fa77a14bf7aec5184e74219246","feedback":{"metrics":{"breadth_high":[-0.36,-0.73,-0.1],"breadth_low":[0.68,0.4,0.95],"breadth_mid":[0.15,-0.05,0.33],"cluster_hhi":[0.83,0.75,0.89],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.03,0.06],"dispersion_high":[0.38,0.09,0.61],"dispersion_low":[0.03,-0.08,0.14],"dispersion_mid":[0.04,-0.17,0.19],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.15,0.2,0,0.35],"excess_dd_duration_frac":[0.2,0.1,0.65],"excess_gross_sharpe":[1,0.3,1.7],"excess_max_dd":[0.21,0.14,0.41],"excess_sharpe":[0.9,0.2,1.7],"halt_fraction":[0,0,0],"holding_hhi":[0.83,0.75,0.89],"holding_p25":[6,5,6],"holding_p50":[11,10,12],"holding_p75":[16,16,17],"limit_rejection":[0,0,0],"momentum_rank":[0.46,0.41,0.49],"monotonicity":[0.01,-0.02,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,-0.01,0.03],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.02,0,0.03],"rank_ic_5":[0,-0.02,0.02],"rank_ic_60":[0,-0.02,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.83,0.75,0.89],"turnover":[19.91,18.19,21.24],"underwater_1_5":[0.05,0,0.05],"underwater_21_plus":[0.75,0.65,0.9],"underwater_6_20":[0.15,0,0.2],"volatility_high":[0.33,0.09,0.58],"volatility_low":[0.01,-0.15,0.23],"volatility_mid":[0.12,-0.04,0.29],"volatility_rank":[0.43,0.37,0.47]},"prediction_hit":true}}
]}

```

### V1 wave W4

W3 D3 .15/.9 versus P .10/.8, L3 .10/.7, I3 .10/.8, F3 .05/.5, N3 -.05/-.1. Retain collapse in dispersion; discard broad noise exit and weak closes as independent signals of improvement. The final four vary the recovery rule, add breadth corroboration, replace dispersion measurement, or test common-shock divergence. No search over D3 cutoffs. Freeze after this wave.

| Index | Definition | Predeclared falsifier |
| ---: | --- | --- |
| 0 | M4 | If M4 fails to improve the V1 excess-CAGR bin versus both D3 and parent, its extra recovery memory lacks incremental support. |
| 1 | E4 | If E4 fails to improve the V1 excess-CAGR bin versus both D3 and parent, breadth confirmation has no demonstrated incremental value. |
| 2 | A4 | If A4 fails to beat the parent's V1 excess-CAGR bin, direct opportunity width has no incremental support; compare with D3 to test proxy sensitivity. |
| 3 | U4 | If U4 fails to exceed the parent's V1 excess-CAGR bin the common-shock proxy lacks incremental support; check the volatility prediction separately. |

**Exact request**

```json

{
  "campaign_id": "r108d-aer17-exit-recovery",
  "vault": "V1",
  "submissions": [
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    d = fillna(cs_mean(X['dispersion_percentile']), 0.5)\n    old = fillna(rolling_mean(shift(d, 4), 8), d)\n    recent = fillna(rolling_mean(d, 4), d)\n    collapse = where(old > 0.60, where(recent < old - 0.15, 1.0, 0.0), 0.0)\n    exit_signal = where(fillna(rolling_mean(collapse, 3), 0.0) > 0.66, 1.0, 0.0)\n    memory = fillna(rolling_mean(exit_signal, 8), 0.0)\n    restore = where(d > recent, 1.0, 0.0)\n    gate = where(memory > 0.0, fillna(rolling_mean(restore, 3), 0.0) > 0.66, 1.0)\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Keep a finite eight-date memory of a confirmed dispersion collapse. During that memory allow exposure only after dispersion is above its recent average twice in three dates; outside memory expire the exit.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    d = fillna(cs_mean(X['dispersion_percentile']), 0.5)\n    b = fillna(cs_mean(X['breadth_percentile']), 0.5)\n    old = fillna(rolling_mean(shift(d, 4), 8), d)\n    recent = fillna(rolling_mean(d, 4), d)\n    collapse = where(old > 0.60, where(recent < old - 0.15, 1.0, 0.0), 0.0)\n    risk = fillna(rolling_mean(collapse, 3), 0.0)\n    breadth_firm = fillna(rolling_mean(b, 3), b) > fillna(rolling_mean(shift(b, 3), 8), b)\n    gate = where(risk > 0.66, breadth_firm, 1.0)\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Dispersion can also collapse in a broad rally. Keep the confirmed collapse exit only when near-term breadth fails to improve versus the preceding window, restoring the parent on a broadening recovery.",
      "regime_prediction": "breadth:high>low"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    mid = cs_mean(s)\n    spread = fillna(cs_mean(abs(s - mid)), 0.0)\n    base = fillna(rolling_mean(shift(spread, 4), 8), spread)\n    now = fillna(rolling_mean(spread, 4), spread)\n    contract = where(now < 0.70 * base, 1.0, 0.0)\n    gate = fillna(rolling_mean(contract, 3), 0.0) < 0.66\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Measure opportunity width directly using the market-wide mean absolute deviation of per-asset volatility-scaled returns. Persistent contraction relative to its own preceding window calls for cash until width recovers.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    d = fillna(cs_mean(X['dispersion_percentile']), 0.5)\n    v = fillna(cs_mean(X['volatility_percentile']), 0.5)\n    d0 = fillna(rolling_mean(shift(d, 4), 8), d)\n    v0 = fillna(rolling_mean(shift(v, 4), 8), v)\n    dl = fillna(rolling_mean(d, 4), d) - d0\n    vl = fillna(rolling_mean(v, 4), v) - v0\n    common = where(dl < 0.0, where(vl > 0.0, 1.0, 0.0), 0.0)\n    gate = fillna(rolling_mean(common, 5), 0.0) < 0.79\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "When dispersion falls while market volatility rises, common shocks may dominate asset-specific trends. Exit on persistent divergence and restore exposure when the two components cease diverging.",
      "regime_prediction": "volatility:low>high"
    }
  ]
}

```

**Complete returned results**

```json

{"results":[
{"index":0,"trial_id":"cf4abd4e47544f46b67effe06823dfd5","feedback":{"metrics":{"breadth_high":[-0.52,-0.8,-0.21],"breadth_low":[0.71,0.34,1.02],"breadth_mid":[0.08,-0.1,0.27],"cluster_hhi":[0.82,0.75,0.88],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.04,0.06],"dispersion_high":[0.2,-0.07,0.48],"dispersion_low":[0,-0.14,0.13],"dispersion_mid":[0.06,-0.1,0.27],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.05,0.1,-0.05,0.25],"excess_dd_duration_frac":[0.2,0.1,0.9],"excess_gross_sharpe":[0.6,0,1.3],"excess_max_dd":[0.26,0.19,0.51],"excess_sharpe":[0.5,0,1.2],"halt_fraction":[0,0,0],"holding_hhi":[0.82,0.75,0.88],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,15,17],"limit_rejection":[0,0,0],"momentum_rank":[0.44,0.4,0.48],"monotonicity":[0.02,-0.01,0.05],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,-0.01,0.03],"rank_ic_10":[0.01,-0.01,0.02],"rank_ic_20":[0.01,0,0.03],"rank_ic_5":[0,-0.01,0.02],"rank_ic_60":[0,-0.02,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.82,0.76,0.88],"turnover":[19.91,18.6,21.38],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.9,0.75,0.9],"underwater_6_20":[0.05,0,0.15],"volatility_high":[0.24,0.01,0.44],"volatility_low":[0.03,-0.17,0.2],"volatility_mid":[0.01,-0.21,0.2],"volatility_rank":[0.41,0.34,0.47]},"prediction_hit":true}},
{"index":1,"trial_id":"fa94abe89c6f43afb478b6fd603bc2e3","feedback":{"metrics":{"breadth_high":[-0.23,-0.5,0.06],"breadth_low":[0.51,0.24,0.83],"breadth_mid":[0.18,0,0.41],"cluster_hhi":[0.9,0.84,0.95],"commission_tax":[0,0,0],"delay_delta":[0.01,-0.03,0.06],"dispersion_high":[0.42,0.18,0.71],"dispersion_low":[0.02,-0.1,0.16],"dispersion_mid":[-0.01,-0.18,0.14],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.15,0.2,0,0.35],"excess_dd_duration_frac":[0.25,0.1,0.75],"excess_gross_sharpe":[1,0.3,1.6],"excess_max_dd":[0.21,0.14,0.42],"excess_sharpe":[0.9,0.2,1.6],"halt_fraction":[0,0,0],"holding_hhi":[0.9,0.84,0.95],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,16,17],"limit_rejection":[0,0,0],"momentum_rank":[0.49,0.46,0.52],"monotonicity":[0.01,-0.01,0.04],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,-0.01,0.03],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.02,0,0.03],"rank_ic_5":[0,-0.01,0.02],"rank_ic_60":[0,-0.01,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.9,0.84,0.96],"turnover":[21.69,20.34,22.99],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.8,0.65,0.9],"underwater_6_20":[0.1,0.05,0.15],"volatility_high":[0.28,0.07,0.49],"volatility_low":[0.08,-0.15,0.3],"volatility_mid":[0.11,-0.07,0.27],"volatility_rank":[0.47,0.41,0.52]},"prediction_hit":false}},
{"index":2,"trial_id":"3bc44199277f4956b4d1d8ce01c4668a","feedback":{"metrics":{"breadth_high":[-0.3,-0.53,0.04],"breadth_low":[0.57,0.33,0.83],"breadth_mid":[0.17,0,0.35],"cluster_hhi":[0.88,0.83,0.94],"commission_tax":[0,0,0],"delay_delta":[-0.01,-0.06,0.04],"dispersion_high":[0.36,0.07,0.67],"dispersion_low":[0.03,-0.11,0.14],"dispersion_mid":[0.03,-0.13,0.21],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,0,0.35],"excess_dd_duration_frac":[0.25,0.1,0.75],"excess_gross_sharpe":[0.9,0.2,1.7],"excess_max_dd":[0.2,0.17,0.43],"excess_sharpe":[0.8,0.2,1.6],"halt_fraction":[0,0,0],"holding_hhi":[0.88,0.83,0.94],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,15,16],"limit_rejection":[0,0,0],"momentum_rank":[0.48,0.45,0.51],"monotonicity":[0.01,-0.01,0.04],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,-0.01,0.02],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.02,0,0.04],"rank_ic_5":[0.01,-0.01,0.02],"rank_ic_60":[0.01,-0.01,0.03],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.88,0.83,0.94],"turnover":[21.39,19.93,22.85],"underwater_1_5":[0.05,0,0.05],"underwater_21_plus":[0.8,0.65,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.32,0.08,0.61],"volatility_low":[0.08,-0.13,0.27],"volatility_mid":[0.05,-0.18,0.25],"volatility_rank":[0.46,0.41,0.52]},"prediction_hit":true}},
{"index":3,"trial_id":"c080946f7951404bb1f061a15ff2730a","feedback":{"metrics":{"breadth_high":[-0.53,-0.84,-0.26],"breadth_low":[0.73,0.41,1.02],"breadth_mid":[0.17,-0.02,0.35],"cluster_hhi":[0.77,0.67,0.85],"commission_tax":[0,0,0],"delay_delta":[0.02,-0.02,0.07],"dispersion_high":[0.39,0.11,0.64],"dispersion_low":[0,-0.12,0.13],"dispersion_mid":[-0.04,-0.23,0.12],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,0,0.25],"excess_dd_duration_frac":[0.25,0.1,0.7],"excess_gross_sharpe":[0.8,0.2,1.3],"excess_max_dd":[0.2,0.16,0.43],"excess_sharpe":[0.7,0.2,1.3],"halt_fraction":[0,0,0],"holding_hhi":[0.77,0.67,0.85],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,15,16],"limit_rejection":[0,0,0],"momentum_rank":[0.42,0.37,0.46],"monotonicity":[0.01,-0.02,0.03],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,-0.01,0.02],"rank_ic_10":[0,-0.01,0.02],"rank_ic_20":[0.01,-0.01,0.02],"rank_ic_5":[0,-0.02,0.02],"rank_ic_60":[0,-0.02,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.77,0.67,0.85],"turnover":[19.18,17,20.66],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.85,0.7,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.26,0.04,0.49],"volatility_low":[0.07,-0.16,0.23],"volatility_mid":[0.05,-0.09,0.22],"volatility_rank":[0.41,0.35,0.47]},"prediction_hit":false}}
]}

```

### V2 wave R1

V1 is closed. Freeze six replay identities before seeing any V2 feedback: E4, D3, P, H2, A4, I3. P is the inherited reference. D3 and E4 alone exceeded P's V1 CAGR bin; E4's breadth override did not improve D3's bin and missed its predicted regime. M4 sharply weakened. A4 did not reproduce the D3 advantage. Selection uses advisory order with no extra regime-hit filter. Replay exact originals, five then the already frozen sixth.

| Index | Definition | Predeclared falsifier |
| ---: | --- | --- |
| 0 | E4 | If E4 fails to improve the V1 excess-CAGR bin versus both D3 and parent, breadth confirmation has no demonstrated incremental value. |
| 1 | D3 | V1 excess-CAGR point bin must exceed the parent; inspect dispersion ordering. |
| 2 | P | Control only. A scored parent is required for point-bin comparisons. |
| 3 | H2 | V1 excess-CAGR point bin must strictly exceed the parent for incremental support; inspect breadth order. |
| 4 | A4 | If A4 fails to beat the parent's V1 excess-CAGR bin, direct opportunity width has no incremental support; compare with D3 to test proxy sensitivity. |

**Exact request**

```json

{
  "campaign_id": "r108d-aer17-exit-recovery",
  "vault": "V2",
  "submissions": [
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    d = fillna(cs_mean(X['dispersion_percentile']), 0.5)\n    b = fillna(cs_mean(X['breadth_percentile']), 0.5)\n    old = fillna(rolling_mean(shift(d, 4), 8), d)\n    recent = fillna(rolling_mean(d, 4), d)\n    collapse = where(old > 0.60, where(recent < old - 0.15, 1.0, 0.0), 0.0)\n    risk = fillna(rolling_mean(collapse, 3), 0.0)\n    breadth_firm = fillna(rolling_mean(b, 3), b) > fillna(rolling_mean(shift(b, 3), 8), b)\n    gate = where(risk > 0.66, breadth_firm, 1.0)\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Dispersion can also collapse in a broad rally. Keep the confirmed collapse exit only when near-term breadth fails to improve versus the preceding window, restoring the parent on a broadening recovery.",
      "regime_prediction": "breadth:high>low"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    d = fillna(cs_mean(X['dispersion_percentile']), 0.5)\n    old = fillna(rolling_mean(shift(d, 4), 8), d)\n    recent = fillna(rolling_mean(d, 4), d)\n    collapse = where(old > 0.60, where(recent < old - 0.15, 1.0, 0.0), 0.0)\n    gate = fillna(rolling_mean(collapse, 3), 0.0) < 0.66\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "A collapse of dispersion after a differentiated market may signal the end of leader opportunities. Exit only after contraction persists and reopen once the contraction sequence breaks.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = minimum(s, s - rolling_mean(s, 20))\n    return fillna(q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Inherited matched control: frozen parent ranking and q-positive eligibility, with no market gate. Reference only; not a new candidate.",
      "regime_prediction": "breadth:high>low"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    b = fillna(cs_mean(X['breadth_percentile']), 0.5)\n    hot = where(b > 0.65, 1.0, 0.0)\n    gate = fillna(rolling_mean(hot, 5), 0.0) < 0.79\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Persistent broad participation may mark exhaustion of the leader trade. Close on four of five elevated breadth observations, then restore exposure as that cluster clears.",
      "regime_prediction": "breadth:low>high"
    },
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    mid = cs_mean(s)\n    spread = fillna(cs_mean(abs(s - mid)), 0.0)\n    base = fillna(rolling_mean(shift(spread, 4), 8), spread)\n    now = fillna(rolling_mean(spread, 4), spread)\n    contract = where(now < 0.70 * base, 1.0, 0.0)\n    gate = fillna(rolling_mean(contract, 3), 0.0) < 0.66\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Measure opportunity width directly using the market-wide mean absolute deviation of per-asset volatility-scaled returns. Persistent contraction relative to its own preceding window calls for cash until width recovers.",
      "regime_prediction": "dispersion:high>low"
    }
  ]
}

```

**Complete returned results**

```json

{"results":[
{"index":0,"trial_id":"73b3248d4eae4a06ba41392298441db1","feedback":{"threshold":"pass"}},
{"index":1,"trial_id":"0ba0d219d3cd4584877d3a79ca195c68","feedback":{"threshold":"pass"}},
{"index":2,"trial_id":"0b0494fd1bc94ee38d44da3e79df1e85","feedback":{"threshold":"pass"}},
{"index":3,"trial_id":"075f08e768d74c44b90cacda8dbb5254","feedback":{"threshold":"pass"}},
{"index":4,"trial_id":"5411d9d116fc47739084101e515fba17","feedback":{"threshold":"pass"}}
]}

```

### V2 wave R2

One remaining slot for the sixth identity frozen before V2 opened; no V2-driven substitutions.

| Index | Definition | Predeclared falsifier |
| ---: | --- | --- |
| 0 | I3 | V1 excess-CAGR point bin must exceed the parent; inspect breadth ordering. |

**Exact request**

```json

{
  "campaign_id": "r108d-aer17-exit-recovery",
  "vault": "V2",
  "submissions": [
    {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(minimum(s, s - rolling_mean(s, 20)), -999.0)\n    c = fillna(cs_mean(X['close_pos_in_range']), 0.5)\n    prior = fillna(rolling_mean(shift(c, 3), 12), c)\n    soft = where(c < prior, 1.0, 0.0)\n    gate = fillna(rolling_mean(soft, 4), 0.0) < 0.74\n    return where(gate, q, -999.0)",
      "construction": {
        "cash_gate": "positive_score",
        "mode": "long_only",
        "rebalance_step": 20,
        "top_k": 1,
        "volatility_target": 1,
        "weight_cap": 1
      },
      "hypothesis": "Repeated market-wide weak closes relative to the prior closing-location baseline can confirm selling pressure without an absolute breadth cutoff. Reopen when that pressure ceases to persist.",
      "regime_prediction": "breadth:high>low"
    }
  ]
}

```

**Complete returned results**

```json

{"results":[
{"index":0,"trial_id":"bf32de3884a94615b695a28a048951ae","feedback":{"threshold":"pass"}}
]}

```

### Independent feedback retrieval within the same oracle

After W2, `oracle_get_feedback` returned the following public feedback for V1 parent `1f19cd84759c45d9b4c726af65250642`. This query used no reservation.

```json

{"metrics":{"breadth_high":[-0.17,-0.47,0.14],"breadth_low":[0.42,0.05,0.73],"breadth_mid":[0.19,-0.05,0.4],"cluster_hhi":[0.92,0.86,0.97],"commission_tax":[0,0,0],"delay_delta":[0,-0.05,0.05],"dispersion_high":[0.38,0.01,0.68],"dispersion_low":[0.02,-0.13,0.14],"dispersion_mid":[0.01,-0.18,0.18],"double_cost_delta":[-0.01,-0.01,-0.01],"excess_cagr_band":[0.1,0.15,-0.05,0.3],"excess_dd_duration_frac":[0.25,0.1,0.9],"excess_gross_sharpe":[0.9,-0.1,1.5],"excess_max_dd":[0.21,0.18,0.5],"excess_sharpe":[0.8,-0.1,1.5],"halt_fraction":[0,0,0],"holding_hhi":[0.92,0.86,0.97],"holding_p25":[6,5,6],"holding_p50":[11,10,11],"holding_p75":[16,16,17],"limit_rejection":[0,0,0],"momentum_rank":[0.5,0.47,0.53],"monotonicity":[0.02,-0.01,0.06],"neighbor_delta":[0,0,0],"rank_ic_1":[0.01,0,0.03],"rank_ic_10":[0.01,-0.01,0.03],"rank_ic_20":[0.02,0,0.03],"rank_ic_5":[0.01,-0.01,0.02],"rank_ic_60":[0,-0.02,0.02],"slippage":[0,0,0],"t1_retention":[0,0,0],"top5_weight":[0.93,0.86,0.97],"turnover":[22.28,20.92,23.72],"underwater_1_5":[0,0,0.05],"underwater_21_plus":[0.8,0.65,0.9],"underwater_6_20":[0.1,0,0.15],"volatility_high":[0.3,0.01,0.53],"volatility_low":[0.09,-0.14,0.27],"volatility_mid":[0.05,-0.15,0.26],"volatility_rank":[0.48,0.42,0.54]},"prediction_hit":false}

```
