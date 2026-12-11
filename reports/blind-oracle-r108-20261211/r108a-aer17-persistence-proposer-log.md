# R108 C1/A blind proposer log

Campaign: `r108a-aer17-persistence`. Dedicated permitted oracle: `blind-r108a`. Direction: relative leadership persistence and decay. Declared assigned model: ChatGPT gpt-6-astra/xhigh; no model or environment introspection performed. Task date label and output location are supplied by the delegation, not inferred from data.

## Completion and scope

Completed 14 V1 evaluations in waves 5+5+4: one exact supplied parent control and 13 distinct new attack-score candidates. Completed six distinct exact V2 copies in waves 5+1. V1 ceiling 18; four intentionally unspent because no new candidate strictly improved the parent, and further near-variants were not justified. V2 ceiling 6; all six consumed. No V0 or V3. No retries, tool errors, submission errors, or corrected payloads observed. All attempted payloads are below, including the parent and both replay waves. No budget resets.

All historical windows are `contaminated_retest`. The inherited parent is a lead, not proof of novelty or future performance. All 13 new hypotheses failed their frozen strict parent-improvement condition: no point-bin lower edge exceeded the parent. N10 tied both primary ordering metrics; its first advisory rank is only a digest tie-break, not demonstrated superiority. All six V2 results were threshold pass only, with no absolute or comparative return disclosure. No economic qualification, live nomination, independent real-account validation, absolute CAGR, fresh out-of-sample claim, or formal replacement is asserted. Root owns real-account validation, archive adoption and cleanup.

Information access stayed within the five permitted oracle methods of blind-r108a (describe_schema, budget_status, submit_wave and get_feedback actually used; submit was unused). Tool metadata discovery was restricted to those exact server methods. No shell, Python, Git, browser, other server, repository/data/file reads, date/ticker lookup, environment introspection, or subagents. Pure in-memory payload construction, parsing, sorting and digest calculation used existing oracle information only. The sole filesystem operation writes this authorized log via an editing tool; no commit or code changes.

## Timing and boundaries

- Start boundary: first exact-name permitted-tool metadata discovery, followed by schema/budget read; exact timestamp unknown because no approved oracle response exposes it and clock/environment reads are prohibited.
- End boundary: final oracle budget read after six V2 results, followed by in-memory audit and this log write; exact timestamp unknown for the same reason.
- Observed tool-reported foreground execution/wait chunks, seconds: discovery 0.0; initial schema/budget 0.1; V1 W1 31.0+1.0+11.0+0.0=43.0; V1 W2 31.0+1.0+14.3=46.3; V1 W3 31.0+6.7=37.7; pre-replay status 0.0; V2 W1 28.9; V2 W2 3.8; final budget/audit 0.0. Sum through final budget: 159.8 seconds.
- This sum is observed foreground tool waiting, NOT full elapsed wallclock, oracle CPU time, service machine execution, or queue time. Tools can complete during reasoning gaps. Total start-to-end wallclock, precise queue/compute split, and log-write duration are unknown, not zero. Root may attach orchestration timestamps without changing these observations.

## Frozen rules and parent mapping

Every submission keeps long_only, rebalance_step 10, top_k 2, volatility_target 0.95, weight_cap 0.5, cash_gate off. The safe branch, state switch thresholds, allocation, cadence and final `fillna(result,-999.0)` are byte-identical to the supplied parent. Only attack participation changes. No new market-wide timing gate. New rolling lookbacks naturally have their own warm-up missing values, resolved by the unchanged final fill rule; no imputation or missingness gate was introduced. No `where` intermediates were added.

P00 is the exact supplied parent signal, hypothesis and prediction; V1 trial `7013dda9d2a1402f8c9ea146f29abc9e`. All N01-N13 inherit this P00. Historical parent-predecessor and historical N08 absolute-positive-frequency specifications or results were not supplied and were not read, so their comparisons cannot be established here. Local N08_horizon_leadership_erosion is explicitly unrelated to the inherited historical N08 name. Novelty outside this blind set remains unverified; these are distinct proposed variants of the inherited attack branch, not independently certified new mechanisms.

Before the first V1 submission, advisory ordering was fixed: excess_cagr_band[0] descending (point-estimate bin lower, never interval bound index 2); excess_sharpe[0] descending; definition digest ascending; trial ID ascending. Digest tie-break scope: SHA-256 of ASCII/UTF-8 canonical JSON with recursively lexicographically sorted keys, compact separators, of exactly construction,hypothesis,regime_prediction,signal_code; local advisory definition digest, not an oracle-supplied digest. Pure computation only; empty and abc reference-vector checks passed.

Before V2 feedback: V1 stopped at 14/18 after 13 distinct new candidates all failed strict parent-improvement falsifier; four V1 trials intentionally unspent. Successful valid V1 definitions eligible for diagnostic threshold replay irrespective of parent falsifier. Top six unique exact complete specifications selected by frozen ordering before any V2 feedback; parent control included. Identity deduplicated by full canonical payload, not just label; 14 unique full specifications and 14 unique signal_code values.

## Initial schema and budget

```json
[
  {
    "status": "fulfilled",
    "value": {
      "content": [
        {
          "type": "text",
          "text": "{\"features\": [\"amount_ratio_5_20\", \"breadth_percentile\", \"can_buy\", \"can_sell\", \"close_pos_in_range\", \"cluster_id\", \"cluster_rel_return_rank\", \"dispersion_percentile\", \"drawdown_20_rank\", \"drawdown_60_rank\", \"gap_return_rank\", \"halted\", \"intraday_range_rank\", \"limit_down_hit\", \"limit_up_hit\", \"return_20_rank\", \"return_60_rank\", \"return_rank\", \"t_plus_1\", \"turnover_rank\", \"vol_ratio_5_20\", \"vol_scaled_return\", \"volatility_percentile\", \"volatility_rank\"], \"menu\": {\"cash_gate\": [\"off\"], \"mode\": [\"long_only\"], \"rebalance_step\": [10], \"top_k\": [2], \"volatility_target\": [0.95], \"weight_cap\": [0.5]}, \"budgets\": {\"V1\": 18, \"V2\": 6}, \"tags\": {\"asset_class\": \"etf\", \"universe_type\": \"time_series\"}, \"predictions\": [\"volatility:high>low\", \"volatility:low>high\", \"dispersion:high>low\", \"dispersion:low>high\", \"breadth:high>low\", \"breadth:low>high\"], \"vaults\": [\"V0\", \"V1\", \"V2\"], \"V0_counted\": false, \"signal_operators\": {\"cs_mean\": \"cs_mean(x) or x.cs_mean(): T x N input, asset axis=1; ignore NaN, all-NaN row gives NaN, reject infinity; broadcast each row mean to T x N. Sorted reduction is column-permutation invariant. Use fillna explicitly.\", \"mean/std\": \"Rejected on new submissions (including method calls) before reservation: SIGNAL_PermissionError:<line>. Historical definitions retain the original NumPy whole-panel scalar reductions, not per-date cross-sectional statistics.\"}, \"feedback_schema\": {\"excess_cagr_band\": [\"point_estimate_bin_lower\", \"point_estimate_bin_upper\", \"interval_lower\", \"interval_upper\"], \"excess_cagr_band_rank_index\": 0}}"
        }
      ]
    }
  },
  {
    "status": "fulfilled",
    "value": {
      "content": [
        {
          "type": "text",
          "text": "{\"remaining\": {\"V1\": 18, \"V2\": 6}, \"C5\": 655, \"V0\": \"unlimited\"}"
        }
      ]
    }
  }
]
```
## V1 ranking and complete public-metric review

Every tested definition is reviewed below using only anonymous oracle feedback. Numeric values are oracle excess-metric outputs; no units or absolute CAGR are inferred. The excess_max_dd field is recorded as supplied, without converting it to an absolute account drawdown or interpreting an undocumented sign convention. Delay and double-cost deltas are not stand-alone qualification tests. Full metric arrays are preserved in the exact responses.

| Rank | Definition | V1 trial | CAGR point-bin lower | Sharpe point | excess_max_dd point | Delay delta | 2x-cost delta | Prediction hit | Frozen falsifier |
|---:|---|---|---:|---:|---:|---:|---:|---|---|
| 1 | N10_middle_block_consensus | ef5c59e55a74441eb5c5f156c07af6cd | 0.15 | 1.2 | 0.14 | -0.02 | -0.01 | true | Triggered: bin only tied |
| 2 | P00_parent_control | 7013dda9d2a1402f8c9ea146f29abc9e | 0.15 | 1.2 | 0.14 | -0.02 | -0.01 | false | Control; inherited predecessor unavailable |
| 3 | N06_relative_loss_aversion | 474dd1a259ba4dd4ac3401150c915fa5 | 0.15 | 1.1 | 0.14 | -0.01 | -0.01 | false | Triggered: no higher bin; lower Sharpe |
| 4 | N03_predecessor_conviction | 00506c256f724ed49bd390ba0b5ad7f6 | 0.15 | 1.1 | 0.14 | -0.02 | -0.01 | false | Triggered: no higher bin; lower Sharpe |
| 5 | N05_soft_relative_occupancy | 969e0cd909864e5da3f87e1d7a75baa1 | 0.15 | 1.1 | 0.14 | -0.01 | -0.01 | false | Triggered: no higher bin; lower Sharpe |
| 6 | N11_signed_consecutive_runs | b0a788c5d17646aa8b16490b8afa267c | 0.15 | 1.1 | 0.14 | -0.02 | -0.01 | false | Triggered: no higher bin; lower Sharpe |
| 7 | N08_horizon_leadership_erosion | b483891ec48f4361965afe23e520baa9 | 0.15 | 1.1 | 0.14 | -0.02 | -0.01 | false | Triggered: no higher bin; lower Sharpe |
| 8 | N02_rank_path_instability | 723e229b2e664b978bd74eed9f86f773 | 0.15 | 1.1 | 0.17 | -0.01 | -0.01 | false | Triggered: no higher bin; lower Sharpe |
| 9 | N09_cross_horizon_floor | 11ca5e8f9ea2432bb1d1dd6a74aa7404 | 0.1 | 1.1 | 0.15 | -0.02 | -0.01 | false | Triggered: no higher bin; lower Sharpe |
| 10 | N04_asymmetric_leadership_decay | bd40abe5c65d44c2ae3a6a02c39fac65 | 0.1 | 1 | 0.18 | -0.02 | -0.01 | false | Triggered: no higher bin; lower Sharpe |
| 11 | N07_cluster_confirmation | ebeb26b2e694424384ae1231b603a132 | 0.1 | 1 | 0.15 | -0.02 | -0.01 | false | Triggered: no higher bin; lower Sharpe |
| 12 | N12_intermediate_rank_occupancy | bddc4b9d3a5e40dbbf878599cf7c1c2e | 0.1 | 0.9 | 0.15 | -0.02 | -0.01 | true | Triggered: no higher bin; lower Sharpe |
| 13 | N01_weakest_week_confirmation | 85dc60f3158b4b6d81cc61a963585a00 | 0.1 | 0.9 | 0.14 | -0.01 | -0.01 | false | Triggered: no higher bin; lower Sharpe |
| 14 | N13_mature_leadership_ex_recent | 2069cbbda16e4facabcf1517bdabff02 | 0.1 | 0.9 | 0.15 | -0.01 | -0.01 | true | Triggered: no higher bin; lower Sharpe |

Mechanism review: N01's weakest-block veto sacrifices the parent result; N02's rank-path stability penalty neither raises the bin nor preserves Sharpe; N03's predecessor-conviction weighting leaves the bin unchanged and lowers Sharpe; N04's asymmetric recent-decay response lowers both. N05's soft relative occupancy and N06's relative-loss penalty each tie the parent bin but lower Sharpe. N07's simultaneous cluster/global minimum and N09's long-horizon minimum both lower the bin; hard confirmation is not supported here. N08's intermediate rank-erosion penalty ties the bin but lowers Sharpe. N10's trimming of both extreme weekly blocks ties both primary metrics, so it remains a diagnostic candidate, not an improvement. N11's signed run products also tie the bin but lower Sharpe. N12's persistence in intermediate relative standing and N13's deliberately aged leadership both lower the bin and Sharpe. Low-dispersion predictions hit for N10/N12/N13; those predictions were declared only for the third wave after exposure to earlier feedback, and do not restore novelty or holdout status. All other regime predictions missed. No causal attribution of these binned differences is established.

Full local digests and advisory ranking:

```json
[
  {
    "rank": 1,
    "label": "N10_middle_block_consensus",
    "V1_trial_id": "ef5c59e55a74441eb5c5f156c07af6cd",
    "definition_digest": "4aaab15c1527c8c94497e9d8c2b410c2f591000cb067262234cc71eb5834376b"
  },
  {
    "rank": 2,
    "label": "P00_parent_control",
    "V1_trial_id": "7013dda9d2a1402f8c9ea146f29abc9e",
    "definition_digest": "94206e43e882aa2400abcd22518ffeef8ef5e1a9a8b57e25b2aaec6aeff94b35"
  },
  {
    "rank": 3,
    "label": "N06_relative_loss_aversion",
    "V1_trial_id": "474dd1a259ba4dd4ac3401150c915fa5",
    "definition_digest": "15030db3e0dd8c7d97a10c474740629a6b2f94692e9a49bd281cdc64e73aff15"
  },
  {
    "rank": 4,
    "label": "N03_predecessor_conviction",
    "V1_trial_id": "00506c256f724ed49bd390ba0b5ad7f6",
    "definition_digest": "5bf5037d7844ac1337c56697e6d4798aacbd25701555cfd296e5e435636a1ee0"
  },
  {
    "rank": 5,
    "label": "N05_soft_relative_occupancy",
    "V1_trial_id": "969e0cd909864e5da3f87e1d7a75baa1",
    "definition_digest": "5e014013ff0ea97f7a70145861f97287f457cf0bd654d20d1a66d000aa34a144"
  },
  {
    "rank": 6,
    "label": "N11_signed_consecutive_runs",
    "V1_trial_id": "b0a788c5d17646aa8b16490b8afa267c",
    "definition_digest": "6a28625ee319c5999f11f00acdff2f9d9b924abdd448afefc69a3eb1540f84b9"
  },
  {
    "rank": 7,
    "label": "N08_horizon_leadership_erosion",
    "V1_trial_id": "b483891ec48f4361965afe23e520baa9",
    "definition_digest": "c7c4092c64e6688866af51dba8015f9e107f5baff51ad3519ce551768cf749cb"
  },
  {
    "rank": 8,
    "label": "N02_rank_path_instability",
    "V1_trial_id": "723e229b2e664b978bd74eed9f86f773",
    "definition_digest": "df92ed2cdeb4b70b6453eb7bf33a91b2dfa650a6b7cc1d30c68eb355cdc4bca0"
  },
  {
    "rank": 9,
    "label": "N09_cross_horizon_floor",
    "V1_trial_id": "11ca5e8f9ea2432bb1d1dd6a74aa7404",
    "definition_digest": "e73bf834e7e3290b24a9b1e10077a137be9bd43571fdd6d756e62e4b3d39c889"
  },
  {
    "rank": 10,
    "label": "N04_asymmetric_leadership_decay",
    "V1_trial_id": "bd40abe5c65d44c2ae3a6a02c39fac65",
    "definition_digest": "117169ff8933117826800902aa9528dc2a73be1a3b8fef5cd58c869d9ab9e0c9"
  },
  {
    "rank": 11,
    "label": "N07_cluster_confirmation",
    "V1_trial_id": "ebeb26b2e694424384ae1231b603a132",
    "definition_digest": "3a5bc7b38bdf6563a176a39c492712f0f6016c0e244ad6cf901fa0d502a8402c"
  },
  {
    "rank": 12,
    "label": "N12_intermediate_rank_occupancy",
    "V1_trial_id": "bddc4b9d3a5e40dbbf878599cf7c1c2e",
    "definition_digest": "19f2dba30c64dfdbf50cb990d6cb307da2508f876de8c089b654a0a076d6c674"
  },
  {
    "rank": 13,
    "label": "N01_weakest_week_confirmation",
    "V1_trial_id": "85dc60f3158b4b6d81cc61a963585a00",
    "definition_digest": "cfa219af4f43d54e213c210567457ab5013e3a09bb2eda6f659f37940272378f"
  },
  {
    "rank": 14,
    "label": "N13_mature_leadership_ex_recent",
    "V1_trial_id": "2069cbbda16e4facabcf1517bdabff02",
    "definition_digest": "efd25ce4e4158f6f2e0b1c31211cff9ba0b3f010e8374a2e9eda72b2977bfcc6"
  }
]
```
## Exact attempted requests and exact returned feedback

Hypotheses embedded in each request predeclare mechanism, expected regime and falsifier before that request is submitted. The supplied parent hypothesis and prediction are preserved unchanged. Request objects shown below contain every attempted signal_code, construction, hypothesis and regime_prediction without later edits. Successful first attempts were never retried. The logs' between-wave learning text was frozen before the next request.

### V1_W1

Index-to-label mapping: 0=P00_parent_control; 1=N01_weakest_week_confirmation; 2=N02_rank_path_instability; 3=N03_predecessor_conviction; 4=N04_asymmetric_leadership_decay.

Attempt status: returned.

Exact request:

```json
{
  "campaign_id": "r108a-aer17-persistence",
  "vault": "V1",
  "submissions": [
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "hypothesis": "NEW relative daily participation: replace parent mean vol-scaled return with 20-step mean centered cross-sectional single-step return rank. This measures repeated outperformance of peers, including days of negative absolute movement, rather than N08's absolute positive frequency or the parent magnitude mean. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; comparison with N08 distinguishes relative from absolute participation.",
      "regime_prediction": "dispersion:high>low",
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    w = rolling_mean(r,5)\n    p = minimum(minimum(w,shift(w,5)),minimum(shift(w,10),shift(w,15)))\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N01, inherited-parent variant (novelty unverified): relative leadership must persist in every nonoverlapping five-step block of the last 20 steps. Change only the attack participation term from its mean to the minimum of four block means; a single strong burst cannot conceal a weak block. Expected regime: dispersion high greater than low, where durable peer separation matters. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    p = rolling_mean(r,20) - rolling_mean(abs(r - shift(r,1)),20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N02, inherited-parent variant (novelty unverified): sustained relative leadership is more credible when daily peer rank moves smoothly. Change only the attack participation term to mean centered rank minus mean absolute one-step rank change, penalizing unstable alternation independently of average rank. Expected regime: dispersion high greater than low. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    p = rolling_mean(r * abs(shift(r,1)),20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N03, inherited-parent variant (novelty unverified): today's relative direction is more informative following a decisive peer-ranking day than following near-median noise. Change only the attack participation term to mean centered daily rank weighted by absolute previous-day centered rank; repeated leaders remain positive and repeated laggards negative. Expected regime: dispersion high greater than low. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    recent = rolling_mean(r,5)\n    prior = shift(rolling_mean(r,15),5)\n    p = recent - maximum(prior - recent,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N04, inherited-parent variant (novelty unverified): deteriorating peer leadership should lose attack priority before the 20-step mean reverses. Change only the attack participation term to recent five-step mean minus the positive decline from the preceding disjoint 15-step mean; improving leadership receives no extra acceleration bonus. Expected regime: dispersion high greater than low. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    }
  ]
}
```
Exact response content (unmodified oracle JSON text):

```json
{"results": [{"index": 0, "trial_id": "7013dda9d2a1402f8c9ea146f29abc9e", "feedback": {"metrics": {"breadth_high": [-0.65, -0.88, -0.46], "breadth_low": [0.87, 0.69, 1.09], "breadth_mid": [0.23, 0.08, 0.41], "cluster_hhi": [0.56, 0.53, 0.58], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.02, -0.05, 0.01], "dispersion_high": [0.11, -0.13, 0.36], "dispersion_low": [0.14, 0.05, 0.22], "dispersion_mid": [0.23, 0.06, 0.34], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.15, 0.2, 0.05, 0.3], "excess_dd_duration_frac": [0.15, 0.1, 0.5], "excess_gross_sharpe": [1.2, 0.7, 1.9], "excess_max_dd": [0.14, 0.12, 0.26], "excess_sharpe": [1.2, 0.6, 1.8], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.47, 0.5], "holding_p25": [6.0, 5.0, 7.0], "holding_p50": [12.0, 10.0, 15.0], "holding_p75": [25.0, 22.0, 29.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.53, 0.56], "monotonicity": [0.04, 0.02, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.03, 0.01, 0.04], "rank_ic_10": [0.06, 0.0, 0.1], "rank_ic_20": [0.06, -0.01, 0.13], "rank_ic_5": [0.04, 0.01, 0.09], "rank_ic_60": [0.06, 0.0, 0.13], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.95, 1.0], "turnover": [23.11, 20.11, 25.41], "underwater_1_5": [0.05, 0.05, 0.1], "underwater_21_plus": [0.75, 0.6, 0.9], "underwater_6_20": [0.1, 0.05, 0.2], "volatility_high": [0.16, -0.04, 0.33], "volatility_low": [0.21, 0.08, 0.38], "volatility_mid": [0.12, 0.0, 0.29], "volatility_rank": [0.28, 0.25, 0.31]}, "prediction_hit": false}}, {"index": 1, "trial_id": "85dc60f3158b4b6d81cc61a963585a00", "feedback": {"metrics": {"breadth_high": [-0.61, -0.85, -0.37], "breadth_low": [0.78, 0.52, 0.98], "breadth_mid": [0.19, -0.01, 0.35], "cluster_hhi": [0.56, 0.54, 0.59], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.01, -0.04, 0.02], "dispersion_high": [0.09, -0.18, 0.32], "dispersion_low": [0.12, 0.03, 0.2], "dispersion_mid": [0.18, 0.04, 0.32], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.1, 0.15, 0.0, 0.25], "excess_dd_duration_frac": [0.25, 0.1, 0.7], "excess_gross_sharpe": [1.0, 0.3, 1.6], "excess_max_dd": [0.14, 0.13, 0.33], "excess_sharpe": [0.9, 0.2, 1.5], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 6.0], "holding_p50": [11.0, 9.0, 14.0], "holding_p75": [24.0, 19.0, 28.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.54, 0.53, 0.56], "monotonicity": [0.05, 0.02, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.03, 0.01, 0.04], "rank_ic_10": [0.06, 0.01, 0.11], "rank_ic_20": [0.06, 0.0, 0.13], "rank_ic_5": [0.05, 0.01, 0.08], "rank_ic_60": [0.06, -0.01, 0.12], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.97, 1.0], "turnover": [24.13, 21.21, 27.53], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.85, 0.65, 0.9], "underwater_6_20": [0.05, 0.0, 0.15], "volatility_high": [0.15, -0.04, 0.38], "volatility_low": [0.13, -0.06, 0.35], "volatility_mid": [0.1, -0.06, 0.22], "volatility_rank": [0.29, 0.26, 0.33]}, "prediction_hit": false}}, {"index": 2, "trial_id": "723e229b2e664b978bd74eed9f86f773", "feedback": {"metrics": {"breadth_high": [-0.6, -0.8, -0.35], "breadth_low": [0.83, 0.68, 1.01], "breadth_mid": [0.19, -0.02, 0.36], "cluster_hhi": [0.56, 0.54, 0.59], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.01, -0.03, 0.01], "dispersion_high": [0.08, -0.18, 0.34], "dispersion_low": [0.13, 0.05, 0.22], "dispersion_mid": [0.23, 0.1, 0.34], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.15, 0.2, 0.0, 0.3], "excess_dd_duration_frac": [0.15, 0.1, 0.7], "excess_gross_sharpe": [1.2, 0.3, 1.9], "excess_max_dd": [0.17, 0.11, 0.33], "excess_sharpe": [1.1, 0.2, 1.8], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 6.0], "holding_p50": [11.0, 10.0, 13.0], "holding_p75": [23.0, 19.0, 27.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.53, 0.56], "monotonicity": [0.04, 0.02, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.02, 0.01, 0.04], "rank_ic_10": [0.06, 0.01, 0.1], "rank_ic_20": [0.06, 0.0, 0.13], "rank_ic_5": [0.04, 0.01, 0.08], "rank_ic_60": [0.06, -0.01, 0.13], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.96, 1.0], "turnover": [24.31, 21.49, 27.04], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.8, 0.65, 0.9], "underwater_6_20": [0.05, 0.0, 0.15], "volatility_high": [0.17, -0.04, 0.34], "volatility_low": [0.18, -0.01, 0.34], "volatility_mid": [0.11, -0.05, 0.28], "volatility_rank": [0.28, 0.25, 0.31]}, "prediction_hit": false}}, {"index": 3, "trial_id": "00506c256f724ed49bd390ba0b5ad7f6", "feedback": {"metrics": {"breadth_high": [-0.7, -0.89, -0.48], "breadth_low": [0.88, 0.69, 1.06], "breadth_mid": [0.24, 0.04, 0.44], "cluster_hhi": [0.56, 0.53, 0.59], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.02, -0.06, 0.01], "dispersion_high": [0.07, -0.21, 0.31], "dispersion_low": [0.15, 0.07, 0.26], "dispersion_mid": [0.24, 0.11, 0.38], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.15, 0.2, 0.0, 0.3], "excess_dd_duration_frac": [0.15, 0.1, 0.5], "excess_gross_sharpe": [1.2, 0.4, 1.9], "excess_max_dd": [0.14, 0.11, 0.31], "excess_sharpe": [1.1, 0.4, 1.8], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 7.0], "holding_p50": [12.0, 10.0, 15.0], "holding_p75": [25.0, 20.0, 30.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.54, 0.56], "monotonicity": [0.04, 0.01, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.03, 0.01, 0.04], "rank_ic_10": [0.06, 0.01, 0.11], "rank_ic_20": [0.06, -0.01, 0.12], "rank_ic_5": [0.04, 0.01, 0.08], "rank_ic_60": [0.06, 0.0, 0.12], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.96, 1.0], "turnover": [22.55, 19.18, 25.69], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.75, 0.6, 0.9], "underwater_6_20": [0.1, 0.0, 0.2], "volatility_high": [0.12, -0.1, 0.29], "volatility_low": [0.22, 0.05, 0.39], "volatility_mid": [0.13, 0.0, 0.29], "volatility_rank": [0.28, 0.25, 0.3]}, "prediction_hit": false}}, {"index": 4, "trial_id": "bd40abe5c65d44c2ae3a6a02c39fac65", "feedback": {"metrics": {"breadth_high": [-0.7, -0.89, -0.5], "breadth_low": [0.84, 0.66, 1.08], "breadth_mid": [0.23, 0.06, 0.43], "cluster_hhi": [0.56, 0.53, 0.58], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.02, -0.06, 0.01], "dispersion_high": [0.06, -0.13, 0.35], "dispersion_low": [0.15, 0.06, 0.24], "dispersion_mid": [0.2, 0.07, 0.34], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.1, 0.15, 0.0, 0.3], "excess_dd_duration_frac": [0.3, 0.1, 0.65], "excess_gross_sharpe": [1.1, 0.5, 1.9], "excess_max_dd": [0.18, 0.11, 0.35], "excess_sharpe": [1.0, 0.4, 1.8], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [5.0, 5.0, 6.0], "holding_p50": [10.0, 9.0, 12.0], "holding_p75": [22.0, 19.0, 27.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.53, 0.56], "monotonicity": [0.04, 0.02, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.02, 0.01, 0.04], "rank_ic_10": [0.06, 0.01, 0.11], "rank_ic_20": [0.06, 0.01, 0.12], "rank_ic_5": [0.05, 0.02, 0.08], "rank_ic_60": [0.06, -0.01, 0.12], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.96, 1.0], "turnover": [25.48, 22.99, 28.87], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.8, 0.6, 0.9], "underwater_6_20": [0.05, 0.05, 0.2], "volatility_high": [0.12, -0.07, 0.29], "volatility_low": [0.16, -0.01, 0.36], "volatility_mid": [0.14, 0.0, 0.29], "volatility_rank": [0.28, 0.25, 0.31]}, "prediction_hit": false}}]}
```
### V1_W2

W1: parent lower point-bin edge 0.15 and Sharpe point 1.2; all four new candidates fail strict parent-improvement falsifier; prediction_hit false for all five. Weakest-block and recent-decay formulations both lower point-bin edge 0.10. No retrospective change to predictions.

Index-to-label mapping: 0=N05_soft_relative_occupancy; 1=N06_relative_loss_aversion; 2=N07_cluster_confirmation; 3=N08_horizon_leadership_erosion; 4=N09_cross_horizon_floor.

Attempt status: returned.

Exact request:

```json
{
  "campaign_id": "r108a-aer17-persistence",
  "vault": "V1",
  "submissions": [
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    p = rolling_mean(r / (abs(r) + 0.1),20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N05, inherited-parent variant (novelty unverified): repeated relative wins matter more than the distance from median rank. Replace only attack participation with mean softly saturated centered rank, approximating relative win-minus-loss occupancy without using absolute return sign. Expected regime: dispersion high greater than low, retained as a mechanism prediction despite first-wave failures. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    p = rolling_mean(r,20) - rolling_mean(maximum(-r,0.0),20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N06, inherited-parent variant (novelty unverified): relative leadership with fewer or shallower laggard days should persist. Replace only attack participation with mean centered rank minus mean negative rank shortfall; this penalizes laggard exposure rather than all rank changes. Expected regime: dispersion high greater than low, retained as a mechanism prediction despite first-wave failures. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    c = 2.0 * X['cluster_rel_return_rank'] - 1.0\n    p = rolling_mean(minimum(r,c),20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N07, inherited-parent variant (novelty unverified): a durable leader should outperform both the full peer set and its own cluster. Replace only attack participation with the mean daily minimum of centered full-universe and cluster-relative rank, requiring simultaneous local and global confirmation. Expected regime: dispersion high greater than low, retained as a mechanism prediction despite first-wave failures. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    p = rolling_mean(r,20) - maximum(shift(X['return_20_rank'],10) - X['return_20_rank'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N08, inherited-parent variant (novelty unverified): daily relative participation is stale when the asset has lost its intermediate-horizon leadership position over a full rebalance interval. Replace only attack participation with parent mean minus positive erosion in 20-step return rank since ten steps ago. This N08 is a local label, distinct from the inherited historical N08 absolute-positive-frequency control, which is unavailable in this blind round. Expected regime: dispersion high greater than low, retained as a mechanism prediction despite first-wave failures. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    p = minimum(rolling_mean(r,20),rolling_mean(r,60))\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N09, inherited-parent variant (novelty unverified): sustained daily peer leadership should survive both intermediate and long horizons, rather than rely on one recent episode. Replace only attack participation with the lesser of 20- and 60-step centered-rank means; this tests long-history confirmation rather than a smoothing grid. Expected regime: dispersion high greater than low, retained as a mechanism prediction despite first-wave failures. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    }
  ]
}
```
Exact response content (unmodified oracle JSON text):

```json
{"results": [{"index": 0, "trial_id": "969e0cd909864e5da3f87e1d7a75baa1", "feedback": {"metrics": {"breadth_high": [-0.65, -0.89, -0.41], "breadth_low": [0.87, 0.68, 1.04], "breadth_mid": [0.21, 0.04, 0.38], "cluster_hhi": [0.55, 0.53, 0.58], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.01, -0.04, 0.02], "dispersion_high": [0.09, -0.12, 0.32], "dispersion_low": [0.14, 0.01, 0.25], "dispersion_mid": [0.24, 0.11, 0.38], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.15, 0.2, 0.05, 0.3], "excess_dd_duration_frac": [0.2, 0.1, 0.55], "excess_gross_sharpe": [1.2, 0.6, 2.0], "excess_max_dd": [0.14, 0.11, 0.3], "excess_sharpe": [1.1, 0.5, 1.9], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 7.0], "holding_p50": [12.0, 10.0, 14.0], "holding_p75": [25.0, 20.0, 28.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.53, 0.56], "monotonicity": [0.04, 0.02, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.03, 0.01, 0.04], "rank_ic_10": [0.06, 0.01, 0.1], "rank_ic_20": [0.06, -0.01, 0.11], "rank_ic_5": [0.04, 0.01, 0.08], "rank_ic_60": [0.06, 0.0, 0.12], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.97, 1.0], "turnover": [22.67, 19.79, 26.01], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.8, 0.6, 0.9], "underwater_6_20": [0.1, 0.05, 0.15], "volatility_high": [0.15, -0.02, 0.35], "volatility_low": [0.19, 0.03, 0.37], "volatility_mid": [0.13, -0.01, 0.24], "volatility_rank": [0.27, 0.25, 0.3]}, "prediction_hit": false}}, {"index": 1, "trial_id": "474dd1a259ba4dd4ac3401150c915fa5", "feedback": {"metrics": {"breadth_high": [-0.62, -0.85, -0.42], "breadth_low": [0.83, 0.67, 1.04], "breadth_mid": [0.22, 0.05, 0.39], "cluster_hhi": [0.56, 0.54, 0.59], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.01, -0.04, 0.01], "dispersion_high": [0.09, -0.14, 0.31], "dispersion_low": [0.14, 0.05, 0.23], "dispersion_mid": [0.23, 0.1, 0.35], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.15, 0.2, 0.0, 0.3], "excess_dd_duration_frac": [0.3, 0.1, 0.5], "excess_gross_sharpe": [1.2, 0.5, 1.8], "excess_max_dd": [0.14, 0.12, 0.32], "excess_sharpe": [1.1, 0.4, 1.8], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 6.0], "holding_p50": [11.0, 10.0, 13.0], "holding_p75": [24.0, 20.0, 28.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.53, 0.56], "monotonicity": [0.05, 0.02, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.03, 0.01, 0.04], "rank_ic_10": [0.06, 0.01, 0.1], "rank_ic_20": [0.06, 0.0, 0.11], "rank_ic_5": [0.05, 0.01, 0.07], "rank_ic_60": [0.06, 0.0, 0.12], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.96, 1.0], "turnover": [23.7, 20.62, 25.61], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.8, 0.6, 0.9], "underwater_6_20": [0.1, 0.05, 0.2], "volatility_high": [0.15, -0.07, 0.33], "volatility_low": [0.15, -0.03, 0.33], "volatility_mid": [0.15, 0.05, 0.3], "volatility_rank": [0.28, 0.26, 0.31]}, "prediction_hit": false}}, {"index": 2, "trial_id": "ebeb26b2e694424384ae1231b603a132", "feedback": {"metrics": {"breadth_high": [-0.66, -0.88, -0.44], "breadth_low": [0.81, 0.6, 1.03], "breadth_mid": [0.23, 0.02, 0.4], "cluster_hhi": [0.57, 0.55, 0.59], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.02, -0.05, 0.01], "dispersion_high": [0.07, -0.13, 0.3], "dispersion_low": [0.13, 0.04, 0.23], "dispersion_mid": [0.22, 0.06, 0.34], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.1, 0.15, 0.05, 0.25], "excess_dd_duration_frac": [0.15, 0.1, 0.5], "excess_gross_sharpe": [1.1, 0.6, 1.8], "excess_max_dd": [0.15, 0.11, 0.26], "excess_sharpe": [1.0, 0.5, 1.7], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 6.0], "holding_p50": [11.0, 10.0, 13.0], "holding_p75": [23.0, 19.0, 28.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.53, 0.56], "monotonicity": [0.04, 0.01, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.02, 0.01, 0.04], "rank_ic_10": [0.06, 0.01, 0.1], "rank_ic_20": [0.06, 0.01, 0.12], "rank_ic_5": [0.04, 0.02, 0.07], "rank_ic_60": [0.06, -0.01, 0.12], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.96, 1.0], "turnover": [23.99, 21.17, 27.03], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.8, 0.6, 0.9], "underwater_6_20": [0.05, 0.05, 0.2], "volatility_high": [0.13, -0.03, 0.3], "volatility_low": [0.16, -0.04, 0.33], "volatility_mid": [0.14, 0.03, 0.27], "volatility_rank": [0.3, 0.27, 0.34]}, "prediction_hit": false}}, {"index": 3, "trial_id": "b483891ec48f4361965afe23e520baa9", "feedback": {"metrics": {"breadth_high": [-0.62, -0.89, -0.39], "breadth_low": [0.83, 0.62, 1.04], "breadth_mid": [0.22, 0.06, 0.36], "cluster_hhi": [0.56, 0.54, 0.58], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.02, -0.06, 0.01], "dispersion_high": [0.09, -0.22, 0.35], "dispersion_low": [0.14, 0.05, 0.24], "dispersion_mid": [0.23, 0.1, 0.39], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.15, 0.2, 0.0, 0.3], "excess_dd_duration_frac": [0.3, 0.1, 0.65], "excess_gross_sharpe": [1.2, 0.3, 1.8], "excess_max_dd": [0.14, 0.11, 0.3], "excess_sharpe": [1.1, 0.3, 1.7], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 6.0], "holding_p50": [11.0, 10.0, 13.0], "holding_p75": [23.0, 20.0, 27.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.53, 0.56], "monotonicity": [0.05, 0.02, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.02, 0.0, 0.04], "rank_ic_10": [0.06, 0.01, 0.11], "rank_ic_20": [0.06, 0.0, 0.12], "rank_ic_5": [0.05, 0.01, 0.08], "rank_ic_60": [0.06, 0.0, 0.14], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.96, 1.0], "turnover": [24.29, 21.78, 26.62], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.75, 0.6, 0.9], "underwater_6_20": [0.1, 0.0, 0.2], "volatility_high": [0.16, -0.01, 0.34], "volatility_low": [0.18, -0.02, 0.36], "volatility_mid": [0.13, -0.02, 0.27], "volatility_rank": [0.29, 0.26, 0.32]}, "prediction_hit": false}}, {"index": 4, "trial_id": "11ca5e8f9ea2432bb1d1dd6a74aa7404", "feedback": {"metrics": {"breadth_high": [-0.64, -0.89, -0.37], "breadth_low": [0.85, 0.64, 1.04], "breadth_mid": [0.2, 0.02, 0.39], "cluster_hhi": [0.56, 0.53, 0.58], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.02, -0.05, 0.01], "dispersion_high": [0.07, -0.18, 0.26], "dispersion_low": [0.13, 0.05, 0.24], "dispersion_mid": [0.24, 0.09, 0.39], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.1, 0.15, 0.0, 0.3], "excess_dd_duration_frac": [0.15, 0.1, 0.5], "excess_gross_sharpe": [1.1, 0.5, 1.8], "excess_max_dd": [0.15, 0.11, 0.31], "excess_sharpe": [1.1, 0.4, 1.7], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 7.0], "holding_p50": [12.0, 10.0, 15.0], "holding_p75": [26.0, 23.0, 30.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.53, 0.57], "monotonicity": [0.04, 0.02, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.03, 0.01, 0.04], "rank_ic_10": [0.06, 0.01, 0.1], "rank_ic_20": [0.06, 0.0, 0.12], "rank_ic_5": [0.04, 0.01, 0.08], "rank_ic_60": [0.06, 0.0, 0.13], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.96, 1.0], "turnover": [22.53, 19.62, 25.28], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.8, 0.6, 0.9], "underwater_6_20": [0.1, 0.05, 0.2], "volatility_high": [0.14, -0.04, 0.32], "volatility_low": [0.19, 0.0, 0.37], "volatility_mid": [0.12, -0.02, 0.27], "volatility_rank": [0.28, 0.26, 0.32]}, "prediction_hit": false}}]}
```
### V1_W3

W2: all five new candidates fail strict parent improvement. N05,N06,N08 tie P00 point-bin edge 0.15 but Sharpe point 1.1 vs 1.2; N07 and N09 fall to edge 0.10. All regime predictions false. W3 tests robust consensus, signed runs, intermediate standing and aged information; no smoothing grid.

Index-to-label mapping: 0=N10_middle_block_consensus; 1=N11_signed_consecutive_runs; 2=N12_intermediate_rank_occupancy; 3=N13_mature_leadership_ex_recent.

Attempt status: returned.

Exact request:

```json
{
  "campaign_id": "r108a-aer17-persistence",
  "vault": "V1",
  "submissions": [
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    a = rolling_mean(r,5)\n    b = shift(a,5)\n    c = shift(a,10)\n    d = shift(a,15)\n    lo = minimum(minimum(a,b),minimum(c,d))\n    hi = maximum(maximum(a,b),maximum(c,d))\n    p = (a + b + c + d - lo - hi) / 2.0\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N10, inherited-parent variant (novelty unverified): durable relative leadership is represented by the middle two of four disjoint five-step blocks; deleting both best and worst blocks rejects isolated bursts and shocks without the weakest-block veto that failed in N01. Change only attack participation to this trimmed block consensus. Expected regime: dispersion low greater than high, since robustness to isolated ranks may help when peer gaps are small; this is a new predeclared prediction following W1-W2, not a revision of them. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:low>high"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    lag = shift(r,1)\n    wins = maximum(r,0.0) * maximum(lag,0.0)\n    losses = maximum(-r,0.0) * maximum(-lag,0.0)\n    p = rolling_mean(wins - losses,20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N11, inherited-parent variant (novelty unverified): same-direction consecutive peer wins versus losses distinguish persistent leadership from rank reversal. Change only attack participation to mean adjacent positive-rank products minus adjacent negative-rank products; sign reversals contribute zero, unlike predecessor-magnitude weighting N03. Expected regime: dispersion high greater than low. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    p = rolling_mean(2.0 * X['return_20_rank'] - 1.0,20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N12, inherited-parent variant (novelty unverified): persistence in the intermediate-horizon leadership table is more informative than frequency of daily peer wins. Change only attack participation to the 20-step mean of centered 20-step return rank; the statistic measures sustained relative standing, not daily-return averaging or a window-length grid. Expected regime: dispersion low greater than high, where accumulated relative standing can be clearer than daily rank noise. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:low>high"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    p = shift(rolling_mean(r,20),10)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N13, inherited-parent variant (novelty unverified): relative leadership that predates the latest full rebalance interval persists better than newly crowded leadership. Change only attack participation to the 20-step centered daily-rank mean ending ten steps ago, excluding the latest interval while retaining the observation count. This tests information aging, not execution delay or an allocation change. Expected regime: dispersion low greater than high, when slower persistent ordering may dominate fresh shocks. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:low>high"
    }
  ]
}
```
Exact response content (unmodified oracle JSON text):

```json
{"results": [{"index": 0, "trial_id": "ef5c59e55a74441eb5c5f156c07af6cd", "feedback": {"metrics": {"breadth_high": [-0.64, -0.91, -0.34], "breadth_low": [0.87, 0.66, 1.07], "breadth_mid": [0.23, 0.05, 0.43], "cluster_hhi": [0.56, 0.54, 0.59], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.02, -0.05, 0.01], "dispersion_high": [0.11, -0.15, 0.37], "dispersion_low": [0.13, 0.04, 0.22], "dispersion_mid": [0.24, 0.11, 0.38], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.15, 0.2, 0.0, 0.3], "excess_dd_duration_frac": [0.15, 0.1, 0.5], "excess_gross_sharpe": [1.2, 0.5, 1.9], "excess_max_dd": [0.14, 0.11, 0.28], "excess_sharpe": [1.2, 0.4, 1.9], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 6.0], "holding_p50": [12.0, 10.0, 14.0], "holding_p75": [26.0, 20.0, 30.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.53, 0.56], "monotonicity": [0.05, 0.02, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.03, 0.01, 0.04], "rank_ic_10": [0.06, 0.01, 0.11], "rank_ic_20": [0.06, 0.0, 0.12], "rank_ic_5": [0.04, 0.02, 0.09], "rank_ic_60": [0.06, 0.02, 0.12], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.96, 1.0], "turnover": [23.28, 20.67, 26.59], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.75, 0.6, 0.9], "underwater_6_20": [0.1, 0.05, 0.2], "volatility_high": [0.16, -0.06, 0.36], "volatility_low": [0.2, 0.0, 0.4], "volatility_mid": [0.13, 0.02, 0.3], "volatility_rank": [0.28, 0.25, 0.32]}, "prediction_hit": true}}, {"index": 1, "trial_id": "b0a788c5d17646aa8b16490b8afa267c", "feedback": {"metrics": {"breadth_high": [-0.69, -0.89, -0.48], "breadth_low": [0.87, 0.71, 1.09], "breadth_mid": [0.25, 0.07, 0.44], "cluster_hhi": [0.56, 0.54, 0.59], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.02, -0.05, 0.01], "dispersion_high": [0.07, -0.17, 0.29], "dispersion_low": [0.15, 0.06, 0.24], "dispersion_mid": [0.24, 0.12, 0.37], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.15, 0.2, 0.0, 0.3], "excess_dd_duration_frac": [0.15, 0.1, 0.55], "excess_gross_sharpe": [1.2, 0.5, 1.8], "excess_max_dd": [0.14, 0.11, 0.31], "excess_sharpe": [1.1, 0.4, 1.8], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 7.0], "holding_p50": [12.0, 10.0, 14.0], "holding_p75": [26.0, 22.0, 30.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.54, 0.56], "monotonicity": [0.04, 0.02, 0.06], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.03, 0.01, 0.04], "rank_ic_10": [0.06, 0.01, 0.1], "rank_ic_20": [0.06, 0.0, 0.12], "rank_ic_5": [0.04, 0.01, 0.07], "rank_ic_60": [0.06, 0.0, 0.11], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.96, 1.0], "turnover": [22.7, 19.5, 25.19], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.75, 0.6, 0.9], "underwater_6_20": [0.1, 0.05, 0.2], "volatility_high": [0.13, -0.07, 0.31], "volatility_low": [0.22, 0.06, 0.41], "volatility_mid": [0.13, 0.01, 0.26], "volatility_rank": [0.28, 0.26, 0.31]}, "prediction_hit": false}}, {"index": 2, "trial_id": "bddc4b9d3a5e40dbbf878599cf7c1c2e", "feedback": {"metrics": {"breadth_high": [-0.65, -0.87, -0.48], "breadth_low": [0.8, 0.61, 1.0], "breadth_mid": [0.18, 0.01, 0.38], "cluster_hhi": [0.57, 0.55, 0.6], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.02, -0.04, 0.01], "dispersion_high": [0.04, -0.2, 0.28], "dispersion_low": [0.11, 0.01, 0.21], "dispersion_mid": [0.21, 0.11, 0.36], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.1, 0.15, 0.0, 0.25], "excess_dd_duration_frac": [0.25, 0.1, 0.65], "excess_gross_sharpe": [0.9, 0.2, 1.6], "excess_max_dd": [0.15, 0.11, 0.3], "excess_sharpe": [0.9, 0.1, 1.5], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 6.0], "holding_p50": [11.0, 10.0, 14.0], "holding_p75": [24.0, 20.0, 28.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.53, 0.56], "monotonicity": [0.04, 0.02, 0.06], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.02, 0.0, 0.04], "rank_ic_10": [0.05, -0.01, 0.09], "rank_ic_20": [0.05, -0.03, 0.11], "rank_ic_5": [0.03, 0.0, 0.06], "rank_ic_60": [0.05, 0.0, 0.11], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.96, 1.0], "turnover": [24.15, 20.79, 26.8], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.8, 0.65, 0.9], "underwater_6_20": [0.1, 0.0, 0.2], "volatility_high": [0.11, -0.09, 0.33], "volatility_low": [0.15, -0.02, 0.37], "volatility_mid": [0.1, -0.04, 0.28], "volatility_rank": [0.31, 0.28, 0.34]}, "prediction_hit": true}}, {"index": 3, "trial_id": "2069cbbda16e4facabcf1517bdabff02", "feedback": {"metrics": {"breadth_high": [-0.67, -0.88, -0.45], "breadth_low": [0.83, 0.6, 1.01], "breadth_mid": [0.18, -0.03, 0.37], "cluster_hhi": [0.56, 0.54, 0.59], "commission_tax": [0.0, 0.0, 0.0], "delay_delta": [-0.01, -0.04, 0.01], "dispersion_high": [0.04, -0.21, 0.25], "dispersion_low": [0.13, 0.02, 0.23], "dispersion_mid": [0.21, 0.09, 0.36], "double_cost_delta": [-0.01, -0.01, -0.01], "excess_cagr_band": [0.1, 0.15, 0.0, 0.25], "excess_dd_duration_frac": [0.4, 0.1, 0.65], "excess_gross_sharpe": [1.0, 0.2, 1.6], "excess_max_dd": [0.15, 0.11, 0.36], "excess_sharpe": [0.9, 0.1, 1.5], "halt_fraction": [0.0, 0.0, 0.0], "holding_hhi": [0.49, 0.48, 0.5], "holding_p25": [6.0, 5.0, 7.0], "holding_p50": [12.0, 10.0, 15.0], "holding_p75": [27.0, 22.0, 32.0], "limit_rejection": [0.0, 0.0, 0.0], "momentum_rank": [0.55, 0.53, 0.56], "monotonicity": [0.04, 0.01, 0.07], "neighbor_delta": [0.0, 0.0, 0.0], "rank_ic_1": [0.03, 0.01, 0.05], "rank_ic_10": [0.05, 0.0, 0.1], "rank_ic_20": [0.06, -0.01, 0.11], "rank_ic_5": [0.04, 0.0, 0.08], "rank_ic_60": [0.06, -0.01, 0.13], "slippage": [0.0, 0.0, 0.0], "t1_retention": [0.0, 0.0, 0.0], "top5_weight": [0.98, 0.96, 1.0], "turnover": [22.54, 19.91, 25.58], "underwater_1_5": [0.05, 0.0, 0.1], "underwater_21_plus": [0.85, 0.65, 0.9], "underwater_6_20": [0.05, 0.0, 0.15], "volatility_high": [0.12, -0.1, 0.29], "volatility_low": [0.16, 0.0, 0.3], "volatility_mid": [0.11, -0.02, 0.26], "volatility_rank": [0.29, 0.26, 0.32]}, "prediction_hit": true}}]}
```
### V2_W1

Replay selection mapping:

```json
[
  {
    "label": "N10_middle_block_consensus",
    "source_V1_trial": "ef5c59e55a74441eb5c5f156c07af6cd",
    "definition_digest": "4aaab15c1527c8c94497e9d8c2b410c2f591000cb067262234cc71eb5834376b"
  },
  {
    "label": "P00_parent_control",
    "source_V1_trial": "7013dda9d2a1402f8c9ea146f29abc9e",
    "definition_digest": "94206e43e882aa2400abcd22518ffeef8ef5e1a9a8b57e25b2aaec6aeff94b35"
  },
  {
    "label": "N06_relative_loss_aversion",
    "source_V1_trial": "474dd1a259ba4dd4ac3401150c915fa5",
    "definition_digest": "15030db3e0dd8c7d97a10c474740629a6b2f94692e9a49bd281cdc64e73aff15"
  },
  {
    "label": "N03_predecessor_conviction",
    "source_V1_trial": "00506c256f724ed49bd390ba0b5ad7f6",
    "definition_digest": "5bf5037d7844ac1337c56697e6d4798aacbd25701555cfd296e5e435636a1ee0"
  },
  {
    "label": "N05_soft_relative_occupancy",
    "source_V1_trial": "969e0cd909864e5da3f87e1d7a75baa1",
    "definition_digest": "5e014013ff0ea97f7a70145861f97287f457cf0bd654d20d1a66d000aa34a144"
  },
  {
    "label": "N11_signed_consecutive_runs",
    "source_V1_trial": "b0a788c5d17646aa8b16490b8afa267c",
    "definition_digest": "6a28625ee319c5999f11f00acdff2f9d9b924abdd448afefc69a3eb1540f84b9"
  }
]
```
Attempt status: returned.

Exact request:

```json
{
  "campaign_id": "r108a-aer17-persistence",
  "vault": "V2",
  "submissions": [
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    a = rolling_mean(r,5)\n    b = shift(a,5)\n    c = shift(a,10)\n    d = shift(a,15)\n    lo = minimum(minimum(a,b),minimum(c,d))\n    hi = maximum(maximum(a,b),maximum(c,d))\n    p = (a + b + c + d - lo - hi) / 2.0\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N10, inherited-parent variant (novelty unverified): durable relative leadership is represented by the middle two of four disjoint five-step blocks; deleting both best and worst blocks rejects isolated bursts and shocks without the weakest-block veto that failed in N01. Change only attack participation to this trimmed block consensus. Expected regime: dispersion low greater than high, since robustness to isolated ranks may help when peer gaps are small; this is a new predeclared prediction following W1-W2, not a revision of them. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:low>high"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "hypothesis": "NEW relative daily participation: replace parent mean vol-scaled return with 20-step mean centered cross-sectional single-step return rank. This measures repeated outperformance of peers, including days of negative absolute movement, rather than N08's absolute positive frequency or the parent magnitude mean. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; comparison with N08 distinguishes relative from absolute participation.",
      "regime_prediction": "dispersion:high>low",
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    p = rolling_mean(r,20) - rolling_mean(maximum(-r,0.0),20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N06, inherited-parent variant (novelty unverified): relative leadership with fewer or shallower laggard days should persist. Replace only attack participation with mean centered rank minus mean negative rank shortfall; this penalizes laggard exposure rather than all rank changes. Expected regime: dispersion high greater than low, retained as a mechanism prediction despite first-wave failures. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    p = rolling_mean(r * abs(shift(r,1)),20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N03, inherited-parent variant (novelty unverified): today's relative direction is more informative following a decisive peer-ranking day than following near-median noise. Change only the attack participation term to mean centered daily rank weighted by absolute previous-day centered rank; repeated leaders remain positive and repeated laggards negative. Expected regime: dispersion high greater than low. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    },
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    p = rolling_mean(r / (abs(r) + 0.1),20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N05, inherited-parent variant (novelty unverified): repeated relative wins matter more than the distance from median rank. Replace only attack participation with mean softly saturated centered rank, approximating relative win-minus-loss occupancy without using absolute return sign. Expected regime: dispersion high greater than low, retained as a mechanism prediction despite first-wave failures. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    }
  ]
}
```
Exact response content (unmodified oracle JSON text):

```json
{"results": [{"index": 0, "trial_id": "1e7823754b8e46c5abc3987953dafcb0", "feedback": {"threshold": "pass"}}, {"index": 1, "trial_id": "15e26e65e826461cac5ccda5668a0621", "feedback": {"threshold": "pass"}}, {"index": 2, "trial_id": "3eedfe32c2854c54a6487182addea437", "feedback": {"threshold": "pass"}}, {"index": 3, "trial_id": "941a1f2d8fcf4e91aa14547df93cba52", "feedback": {"threshold": "pass"}}, {"index": 4, "trial_id": "69b036341c054290a1e34a6a6a84b5b2", "feedback": {"threshold": "pass"}}]}
```
### V2_W2

First five preselected exact V2 copies returned threshold pass only. Selection of the sixth was frozen before this feedback and remains unchanged. No inference of comparative absolute returns or economic qualification.

Replay selection mapping:

```json
[
  {
    "label": "N11_signed_consecutive_runs",
    "source_V1_trial": "b0a788c5d17646aa8b16490b8afa267c",
    "definition_digest": "6a28625ee319c5999f11f00acdff2f9d9b924abdd448afefc69a3eb1540f84b9"
  }
]
```
Attempt status: returned.

Exact request:

```json
{
  "campaign_id": "r108a-aer17-persistence",
  "vault": "V2",
  "submissions": [
    {
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    r = 2.0 * X['return_rank'] - 1.0\n    lag = shift(r,1)\n    wins = maximum(r,0.0) * maximum(lag,0.0)\n    losses = maximum(-r,0.0) * maximum(-lag,0.0)\n    p = rolling_mean(wins - losses,20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "hypothesis": "NEW hypothesis N11, inherited-parent variant (novelty unverified): same-direction consecutive peer wins versus losses distinguish persistent leadership from rank reversal. Change only attack participation to mean adjacent positive-rank products minus adjacent negative-rank products; sign reversals contribute zero, unlike predecessor-magnitude weighting N03. Expected regime: dispersion high greater than low. Falsifier: V1 excess_cagr_band[0] does not strictly exceed P00 or excess_sharpe[0] is below P00. Safe branch, state switch, construction, cadence and final missing-value handling fixed.",
      "regime_prediction": "dispersion:high>low"
    }
  ]
}
```
Exact response content (unmodified oracle JSON text):

```json
{"results": [{"index": 0, "trial_id": "5048f9409eaa4b2ab401d6ff4bc0df1e", "feedback": {"threshold": "pass"}}]}
```
## Readback and budget checks

After V1, budget and parent feedback were read back via the permitted server; this repeated read did not submit another account:

```json
[
  {
    "status": "fulfilled",
    "value": {
      "content": [
        {
          "type": "text",
          "text": "{\"remaining\": {\"V1\": 4, \"V2\": 6}, \"C5\": 669, \"V0\": \"unlimited\"}"
        }
      ]
    }
  },
  {
    "status": "fulfilled",
    "value": {
      "content": [
        {
          "type": "text",
          "text": "{\"metrics\": {\"breadth_high\": [-0.65, -0.88, -0.46], \"breadth_low\": [0.87, 0.69, 1.09], \"breadth_mid\": [0.23, 0.08, 0.41], \"cluster_hhi\": [0.56, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.11, -0.13, 0.36], \"dispersion_low\": [0.14, 0.05, 0.22], \"dispersion_mid\": [0.23, 0.06, 0.34], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.05, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.5], \"excess_gross_sharpe\": [1.2, 0.7, 1.9], \"excess_max_dd\": [0.14, 0.12, 0.26], \"excess_sharpe\": [1.2, 0.6, 1.8], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.47, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [25.0, 22.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.0, 0.1], \"rank_ic_20\": [0.06, -0.01, 0.13], \"rank_ic_5\": [0.04, 0.01, 0.09], \"rank_ic_60\": [0.06, 0.0, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.95, 1.0], \"turnover\": [23.11, 20.11, 25.41], \"underwater_1_5\": [0.05, 0.05, 0.1], \"underwater_21_plus\": [0.75, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, -0.04, 0.33], \"volatility_low\": [0.21, 0.08, 0.38], \"volatility_mid\": [0.12, 0.0, 0.29], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": false}"
        }
      ]
    }
  }
]
```
Final budget:

```json
{"remaining": {"V1": 4, "V2": 0}, "C5": 675, "V0": "unlimited"}
```
Observed budget trajectory: V1 18 -> 4; V2 6 -> 6 -> 0. Initial C5 655; post-V1 C5 669; final C5 675, matching 14+6 actual submissions in these observed snapshots. No assumption is made about C5 history outside this campaign. No pending submissions remain in the five returned wave calls.

## V1-to-V2 exact replay mapping and invariants

```json
[
  {
    "label": "N10_middle_block_consensus",
    "definition_digest": "4aaab15c1527c8c94497e9d8c2b410c2f591000cb067262234cc71eb5834376b",
    "V1_trial_id": "ef5c59e55a74441eb5c5f156c07af6cd",
    "V2_trial_id": "1e7823754b8e46c5abc3987953dafcb0",
    "exact_payload_match": true,
    "feedback": {
      "threshold": "pass"
    }
  },
  {
    "label": "P00_parent_control",
    "definition_digest": "94206e43e882aa2400abcd22518ffeef8ef5e1a9a8b57e25b2aaec6aeff94b35",
    "V1_trial_id": "7013dda9d2a1402f8c9ea146f29abc9e",
    "V2_trial_id": "15e26e65e826461cac5ccda5668a0621",
    "exact_payload_match": true,
    "feedback": {
      "threshold": "pass"
    }
  },
  {
    "label": "N06_relative_loss_aversion",
    "definition_digest": "15030db3e0dd8c7d97a10c474740629a6b2f94692e9a49bd281cdc64e73aff15",
    "V1_trial_id": "474dd1a259ba4dd4ac3401150c915fa5",
    "V2_trial_id": "3eedfe32c2854c54a6487182addea437",
    "exact_payload_match": true,
    "feedback": {
      "threshold": "pass"
    }
  },
  {
    "label": "N03_predecessor_conviction",
    "definition_digest": "5bf5037d7844ac1337c56697e6d4798aacbd25701555cfd296e5e435636a1ee0",
    "V1_trial_id": "00506c256f724ed49bd390ba0b5ad7f6",
    "V2_trial_id": "941a1f2d8fcf4e91aa14547df93cba52",
    "exact_payload_match": true,
    "feedback": {
      "threshold": "pass"
    }
  },
  {
    "label": "N05_soft_relative_occupancy",
    "definition_digest": "5e014013ff0ea97f7a70145861f97287f457cf0bd654d20d1a66d000aa34a144",
    "V1_trial_id": "969e0cd909864e5da3f87e1d7a75baa1",
    "V2_trial_id": "69b036341c054290a1e34a6a6a84b5b2",
    "exact_payload_match": true,
    "feedback": {
      "threshold": "pass"
    }
  },
  {
    "label": "N11_signed_consecutive_runs",
    "definition_digest": "6a28625ee319c5999f11f00acdff2f9d9b924abdd448afefc69a3eb1540f84b9",
    "V1_trial_id": "b0a788c5d17646aa8b16490b8afa267c",
    "V2_trial_id": "5048f9409eaa4b2ab401d6ff4bc0df1e",
    "exact_payload_match": true,
    "feedback": {
      "threshold": "pass"
    }
  }
]
```
All six replay payloads were reused from the original successful V1 objects; JSON.stringify equality checks passed before recording the mapping. No text, whitespace, construction value, hypothesis or prediction was changed. Fourteen V1 full-definition identities and fourteen signal_code strings are distinct; six selected replay identities are distinct. Parent included once in V1 and once in V2. Control and V2 copies do not count toward the 13 new candidates.

```json
{
  "safe_switch_final_fill_exact": true,
  "construction_exact": true,
  "all_V1_returned": true,
  "unique_full_definitions": 14,
  "unique_signal_codes": 14,
  "V1_evaluations": 14,
  "new_candidate_comparisons": 13,
  "V2_exact_copy_count": 6,
  "V2_unique_definitions": 6,
  "errors_observed": 0,
  "retries": 0,
  "V0_calls": 0,
  "V3_calls": 0
}
```
## Handoff

Status: completed blind proposer assignment; no economic winner established. Parent remains the comparison reference. N10's advisory first place is an exact tie resolved by local digest only. Six threshold passes are available for Root's separate real-account review if appropriate. Exact start/end timestamps and full elapsed wallclock remain unavailable within permitted observations; they are the only timing fields not populated numerically. Authorized log path: `reports/blind-oracle-r108-20261211/r108a-aer17-persistence-proposer-log.md`.

