# Strictly blind proposer log: r107a-aer17-selection

Completed the relative-asset-selection family within the authorized 18 V1 / 6 V2 ceilings. There were 17 accepted V1 definitions (16 new mechanisms plus one inherited matched control) and one rejected request. All six exact, distinct V2 definitions returned `threshold: pass`. Final remaining budgets: V1=0, V2=0. C5 inherited 595 and ended 619; no reset.

Advisory V1 leaders are N15 (persistent daily relative rank support), N16 (consecutive positive support), then N08 (positive participation frequency). N15 and N16 improve the disclosed V1 CAGR band lower edge; both miss their frozen regime prediction. V2 supplies threshold-only feedback, so it does not establish comparative outperformance or replacement eligibility.

## Scope and invariants

- Used only the allowed blind-r107a oracle methods for this campaign, plus the explicitly permitted one-file write. No shell or filesystem read; no repository/history/DB/environment, named-market, ticker, date, or absolute-return inference. No subagents, other server, V0, V3, or commits.
- Construction fixed exactly to `{"top_k":2,"volatility_target":0.95,"weight_cap":0.5,"rebalance_step":10,"mode":"long_only","cash_gate":"off"}`.
- Every attempted signal retains the safe formula and nested parent switch verbatim. The parent is labeled inherited/control, never new discovery.
- Every candidate hypothesis, prediction, and full signal was fixed before its submission. No parameter grids, construction edits, exit additions, or rank-preserving rescalings.
- `vol_ratio_5_20` and `amount_ratio_5_20` were used only as ranks in [0,1]. `cluster_id` was not used.

## Selection method and exact V2 lineage

Sort `excess_cagr_band[0]` descending, `excess_sharpe[0]` descending, definition digest ascending, then trial ID ascending. Preserve the complete public arrays rather than guessing hidden precision. The public schema does not describe all four CAGR array positions; the first entry is used as the reported band's lower edge. This convention and full arrays are exposed for central audit.

The oracle did not disclose definition digests. The proposer digest is SHA-256 of compact, recursively key-sorted ASCII JSON containing exactly `{construction,signal_code}`. A separate payload digest covers all four submission fields. The implementation passed the standard SHA-256 `abc` test. These digests are explicitly local/advisory; the central owner retains final ranking authority. All 17 accepted V1 definitions have different digests. All six V2 payloads reuse original `signal_code`, `construction`, `hypothesis`, and `regime_prediction` exactly; no feedback-driven V2 reselection.

| V1 order | Label | V1 trial ID | V2 trial ID | V2 public feedback |
| --- | --- | --- | --- | --- |
| 1 | N15 | bcba1b176e164684980551c3244393ba | 7152c8c22a204ae7ada2ea21e3caf580 | threshold: pass |
| 2 | N16 | 5d77fb6aaf1845fd882c8fbb0c498f6e | d47e587828af44b9a385c1408903f7e3 | threshold: pass |
| 3 | N08 | 705d1293f1b74c509011942af5df2493 | 03b2a569fe034243837c2e362369dfee | threshold: pass |
| 4 | N11 | f7bb61809e4c424093e22c577dd0623b | b80538af17c74ccf8e891e5701a1081f | threshold: pass |
| 5 | N10 | 33463dbba54244ce925b446a6284aaa1 | 8f8293f971314d2cad0d6c085d5a38a7 | threshold: pass |
| 6 | P00 | b4220241027f4db48c5c4dfb32f05788 | 9b75811cd573433fb8258ce63c240409 | threshold: pass |

## All-candidate economic review

- **P00** — Inherited matched control only. V1 band [0.10,0.15,0.00,0.25], Sharpe 1.0. Regime prediction missed; baseline is not a discovery. Exact V2 threshold pass.
- **N01** — No band improvement, Sharpe 0.9 versus parent 1.0; sustained-horizon bottleneck superiority falsified at disclosed precision. Prediction missed; drawdown field 0.21 versus parent 0.14.
- **N02** — No band improvement, Sharpe 0.9; acceleration superiority falsified. High-dispersion prediction hit, but turnover 26.52 versus parent 24.31 and drawdown field 0.17 do not rescue economics.
- **N03** — No band improvement, Sharpe 0.8. Smoothing lowers turnover to 22.82 but weakens performance; hypothesis falsified, prediction missed.
- **N04** — No band improvement, Sharpe 0.9. Low-dispersion prediction hit but jump-discount superiority falsified. Turnover 23.43, drawdown field 0.14.
- **N05** — Band drops to [0.05,0.10,-0.05,0.25], Sharpe 0.6, drawdown field 0.22. Tenure threshold loses useful rank information; superiority falsified, prediction missed.
- **N06** — No band improvement, Sharpe 0.8. Turnover 25.16 improves on N02 26.52 but remains above parent 24.31; efficiency mechanism fails economic falsifier and prediction.
- **N07** — Band and point Sharpe tie parent; drawdown field 0.16. No demonstrated gain, high-dispersion prediction missed; strict improvement criterion fails.
- **N08** — Band lower edge unchanged; Sharpe improves to 1.1 and turnover falls to 22.68. Strict lower-edge improvement criterion fails; participation is promising but not superiority evidence. Prediction missed. Exact V2 threshold pass.
- **N09** — Invalid request SIGNAL_PermissionError:3, no trial_id or economic feedback. Consumed V1 budget and one C5. The server did not identify the forbidden operation; std is a suspected cause, not established. Retained invalid payload, replaced estimator once in N09r.
- **N09r** — Band and Sharpe tie parent, drawdown field 0.14, turnover 24.58. Low-dispersion prediction hit but strict improvement criterion fails. Accepted correction uses rolling mean absolute deviations, not std.
- **N10** — Band lower edge unchanged, Sharpe 1.0, turnover 22.53. Low-volatility prediction hit; strict improvement fails, magnitude balance does not exceed N08 point Sharpe. Exact V2 threshold pass.
- **N11** — Band and point Sharpe tie parent, turnover 22.54. Low-volatility prediction hit; clipping does not exceed N08 point Sharpe and strict improvement fails. Exact V2 threshold pass.
- **N12** — Band lower edge unchanged, Sharpe 0.9, turnover 22.83; replicated subperiod support superiority falsified. Prediction missed.
- **N13** — Band lower edge unchanged, Sharpe 0.9, turnover 24.89; participation-confirmed peer-strength superiority falsified, prediction missed. Amount feature used as percentile rank only.
- **N14** — Band and point Sharpe tie parent; turnover 24.57 below N02 but above parent. Low-volatility prediction hit, strict improvement criterion fails. Volatility-ratio feature used as percentile rank only.
- **N15** — V1 band [0.15,0.20,0.05,0.30], Sharpe 1.2, drawdown field 0.14, turnover 23.11. Best advisory V1 ordering and economic improvement over parent at disclosed precision; high-dispersion prediction missed, so proposed regime explanation is not confirmed. Exact V2 threshold pass only; no numerical V2 or dominance inference.
- **N16** — V1 band [0.15,0.20,0.00,0.30], Sharpe 1.1, drawdown field 0.15, turnover 23.13. Improves lower band edge over parent and N08, but does not exceed N08 point Sharpe and has a higher drawdown field than parent. Breadth prediction missed. Exact V2 threshold pass only.

All completed V1 candidates disclose double_cost_delta point -0.01 and delay_delta point between -0.01 and -0.02. These are oracle fields, not independently reconstructed stress-account returns. Full intervals, rank ICs, concentration, holding durations, cost, turnover, drawdown and regime fields are preserved below. Prediction hits do not override the economic selection rule; rounded ties are not evidence of superiority.

## Definitions, hashes and full payloads

Rejected N09 is retained and does not count as an accepted candidate. N09r is its one corrected estimator, not an additional independent mechanism for counting purposes.

### P00

Definition digest: `462d2bb789f5ae6fd19ef3e84d76392c5fb624c53ef94d60da8032accc55e405`  
Four-field payload digest: `50213f77685f5a21c14ef1c6ad78df88bd15118d67966b5522b4de726fe89168`  
V1 trial: `b4220241027f4db48c5c4dfb32f05788`
V2 trial: `9b75811cd573433fb8258ce63c240409`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "INHERITED/CONTROL, not a new discovery. Exact mathematical parent and fixed construction/switch; safe formula unchanged. This matched control measures the inherited offense baseline. The inherited advantage is falsified in this vault if public excess_cagr_band is nonpositive or excess_sharpe is nonpositive. No new mechanism claimed.",
  "regime_prediction": "breadth:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N01

Definition digest: `699e92f069d3cce1fb45df4aae9189d813d69c5d6392a09244d4d53485395418`  
Four-field payload digest: `4cfafbbbca2125a38907365c3cf3b720ab96d3d6c9ea2129afd8f361c36c9c66`  
V1 trial: `b55d61d4b5824f5897a2ff0a56cbe896`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW sustained leadership bottleneck: replace the parent's additive 20/60-day ranks with their minimum, keeping other offense terms, safe formula, switch and construction fixed. Strong selection requires leadership at both horizons instead of compensation by one. Falsified if its public excess_cagr_band lower edge does not exceed matched parent, or excess_sharpe deteriorates.",
  "regime_prediction": "breadth:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = minimum(X['return_20_rank'],X['return_60_rank']) - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N02

Definition digest: `5a9c1ea15d1795e182cbfa266e3946ab911847068ab54c209149c7bce8732e17`  
Four-field payload digest: `53988258a807c86d5b02de0745ea39dbc8f91d829838594a6de3c1a2722070a1`  
V1 trial: `c0d1d30dec4e4b77ad7739899209b2b6`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW cross-sectional relative acceleration: replace parent 60-day rank with 10-step change in 20-day rank plus contemporaneous cluster-relative return rank. Other offense terms, safe formula, switch and construction fixed. Improving relative rank with peer leadership should identify leadership rotation. Falsified if excess_cagr_band lower edge fails to improve over parent or excess_sharpe is lower; predicted advantage is greater in high dispersion.",
  "regime_prediction": "dispersion:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + (X['return_20_rank'] - shift(X['return_20_rank'],10)) + X['cluster_rel_return_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N03

Definition digest: `03d52eddd4f033515591cd5665b29470b5d4a4d3dc85a6137caee6579bb98156`  
Four-field payload digest: `cd0a3bc64d1da97b8324520cfb6fbd1f5fc3c2fb7e294bdc9f0f912b5da0fcf6`  
V1 trial: `2e0aff03f50a4a438b233cfb8e5d32cd`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW persistent rank level: replace both instantaneous parent momentum ranks with their 20-step rolling means; retain other offense terms and unchanged safe/switch/construction. Durable relative leadership should outperform a single formation-day rank observation. Falsified if excess_cagr_band lower edge is not above parent or excess_sharpe deteriorates; predicts stronger performance with high breadth.",
  "regime_prediction": "breadth:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = rolling_mean(X['return_20_rank'],20) + rolling_mean(X['return_60_rank'],20) - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N04

Definition digest: `07337b6f3ad49ab4e099d3998313a541d2e8ce0ecf6447489e7f25e62f9ee7e5`  
Four-field payload digest: `9a5e92591bb4b62ef937fa8f7d49e331dac08298522c0557b0fc4ff1a83bf47d`  
V1 trial: `39f396aa54ea437794c99f5d36ece0b8`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW transient leadership discount: retain parent offense but subtract only the positive 5-step jump in 20-day cross-sectional rank, avoiding reward for sudden rank bursts while allowing sustained leaders. Safe/switch/construction unchanged. Falsified if public excess_cagr_band lower edge is not above parent or excess_sharpe deteriorates; predicts stronger results in low dispersion.",
  "regime_prediction": "dispersion:low>high",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) - maximum(0.0,X['return_20_rank'] - shift(X['return_20_rank'],5))\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N05

Definition digest: `26f2f7452b7d1802a01f52cd6e802327e3032ebae8e00b0ca5b37e8eeffeaf76`  
Four-field payload digest: `ddf1d0698a4d6adc50ae7368d820b3a6468dabd27ad7f58229d83f60565a6756`  
V1 trial: `042750f3f2534a458112e64db9236171`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW leadership tenure: replace parent 20/60-day rank levels with fractions of the previous 20 observations spent above rank 0.75 at each horizon. Other offense terms and safe/switch/construction fixed. Sustained top-quartile membership should discriminate persistent leadership without the stale level averaging seen in N03. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; high-breadth prediction must also hold.",
  "regime_prediction": "breadth:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = rolling_mean(where(X['return_20_rank'] > 0.75,1.0,0.0),20) + rolling_mean(where(X['return_60_rank'] > 0.75,1.0,0.0),20) - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N06

Definition digest: `ca3ea0f9c9dd183a17a78d9623c6bbf8b1ea9a02b594a0e432b72f9b82eb3c09`  
Four-field payload digest: `f792ccf8e4fe68211305622d1a5d803dd7643fcf7af74b13347baee66f520612`  
V1 trial: `f1f7c69dfc674cabbd4f05e6b7ea63ce`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW directional efficiency of relative acceleration: add net 20-step change of 20-day rank divided by its 20-step absolute rank movement plus 0.05 to parent offense. This favors orderly improving relative leadership over oscillating rank, addressing N02's higher turnover. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to improve over parent, excess_sharpe deteriorates, or turnover is not below N02.",
  "regime_prediction": "dispersion:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    dr = X['return_20_rank'] - shift(X['return_20_rank'],1)\n    efficiency = (X['return_20_rank'] - shift(X['return_20_rank'],20)) / (20.0 * rolling_mean(abs(dr),20) + 0.05)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) + efficiency\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N07

Definition digest: `ece9cb1631a7b77da54249fea211011e57579ed98f7e3ec90b4132fecf61f8eb`  
Four-field payload digest: `01d6d725f9a53ccd445af13238c06330cb3ed9d4dc74720ca3e5d0bf089a3199`  
V1 trial: `9b62018547e44e2e9cc183c2f86ee26b`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW peer-confirmed leader: replace parent 20-day rank by minimum of that rank and cluster-relative return rank, preserving 60-day rank and all other terms. Unlike N01's horizon bottleneck, this asks whether leadership survives a peer-relative comparison. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not beat parent or excess_sharpe deteriorates; high-dispersion prediction must hold.",
  "regime_prediction": "dispersion:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = minimum(X['return_20_rank'],X['cluster_rel_return_rank']) + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N08

Definition digest: `f37da5db15c2ab459a2503cd08b573febf51f9b732eba9a56f8ee78827a2f94c`  
Four-field payload digest: `55d2bb4202dc6a1e1c0f2be0d2512577b21b125edac04d16af3019021c72c27e`  
V1 trial: `705d1293f1b74c509011942af5df2493`
V2 trial: `03b2a569fe034243837c2e362369dfee`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW participation consistency: replace parent mean vol-scaled return term with the 20-step fraction of positive vol-scaled returns, retaining current 20/60 ranks and risk terms. Frequent positive participation should distinguish persistent leaders from isolated large moves without smoothing current rank levels. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates.",
  "regime_prediction": "breadth:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(where(s > 0.0,1.0,0.0),20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N09

Definition digest: `991f5939f44ee5896f3f139932bbe81d3dd450af6593bad6c71742abf07bf266`  
Four-field payload digest: `3afd9e591088c8ab86f30171a1c155fec090c9c1899e761e71130d5daeab1a93`  
V1 trial: `NONE — rejected SIGNAL_PermissionError:3`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW rank instability penalty: subtract the 20-step standard deviations of both parent momentum ranks from unchanged parent offense. Retaining current levels but penalizing unstable rank histories separates persistence from N03's lagged mean and N04's one-sided jump penalty. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; lower turnover alone is insufficient.",
  "regime_prediction": "dispersion:low>high",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) - std(X['return_20_rank'],20) - std(X['return_60_rank'],20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N09r

Definition digest: `ecd6e469e0406fcdb18bbe4f4aaa666e00a969c1407e5fd1413255543e3af1f6`  
Four-field payload digest: `3a2132fb62afeefb14a1b63f1380e9b3f93072a67eb558d07fa41e1c356aa530`  
V1 trial: `63535157ec684e18ad95c300145b9d90`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW rank instability penalty, corrected estimator after rejected N09: subtract 20-step mean absolute deviations of 20/60-day ranks from their contemporaneous rolling means, retaining all parent offense terms. Unlike smoothing levels or discounting one positive jump, this penalizes temporal instability in either direction. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates; lower turnover alone is insufficient.",
  "regime_prediction": "dispersion:low>high",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    m20 = rolling_mean(X['return_20_rank'],20)\n    m60 = rolling_mean(X['return_60_rank'],20)\n    instability = rolling_mean(abs(X['return_20_rank'] - m20),20) + rolling_mean(abs(X['return_60_rank'] - m60),20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) - instability\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N10

Definition digest: `2a43d416e56f77fb7b307ed684c9723a64d7c1763e060ca51da519f30ff4ac1c`  
Four-field payload digest: `c558fc64a1669857a246d14bae95b38bc2489dce1893e37f0cf8d40d6dbc2550`  
V1 trial: `33463dbba54244ce925b446a6284aaa1`
V2 trial: `8f8293f971314d2cad0d6c085d5a38a7`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW positive-negative participation balance: replace parent's mean vol-scaled return with its 20-step signed sum divided by absolute movement, stabilized by 0.05. Unlike N08 positive-frequency counting, magnitude of adverse participation now offsets positive support. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates; comparison to N08 tests whether magnitude balance adds value.",
  "regime_prediction": "volatility:low>high",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,20) / (rolling_mean(abs(s),20) + 0.05)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N11

Definition digest: `20716c2afbaedf1f21130337c4d405862625cddc2bb953691544348740b01aa7`  
Four-field payload digest: `28714b91fa3c5d8e05a52357b5308f07e184e5de8dc77796e75cbd91ab960b05`  
V1 trial: `f7bb61809e4c424093e22c577dd0623b`
V2 trial: `b80538af17c74ccf8e891e5701a1081f`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW impulse-robust leadership support: replace parent mean vol-scaled return with 20-step mean of individual observations clipped to [-1,1]. This directly limits isolated positive and negative impulses, unlike N08's sign frequency and N10's magnitude ratio. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates; N08 comparison asks whether bounded magnitude beats sign-only support.",
  "regime_prediction": "volatility:low>high",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(minimum(maximum(s,-1.0),1.0),20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N12

Definition digest: `aa02bbf08dbc5cdfc90517ad16ef607168ecea22a84ba816e6bea2a0aa7fd497`  
Four-field payload digest: `f7441abe943b7c492f70940a361657b396abbbbe42343ecb9c5bc94fa227dcc4`  
V1 trial: `85cfff5502ce4521b6587457f3345817`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW replicated leadership support: replace parent mean vol-scaled return with minimum of the most recent 10-step mean and preceding disjoint 10-step mean. Leadership must have return support in both subperiods, unlike sign counting, clipping, or contemporaneous horizon rank agreement. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates; a turnover reduction alone is not confirmation.",
  "regime_prediction": "breadth:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + minimum(rolling_mean(s,10),shift(rolling_mean(s,10),10))\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N13

Definition digest: `674c24d1aa401253f3ed9ee4356c084b3eef1301f76a72e3949bc96bb005e6ee`  
Four-field payload digest: `e8f99fca6eafdd091047188c8684cbae0eefdc0535c31d63dfcbbae9afda708e`  
V1 trial: `6add63a1360041a9bd935330c599ce4b`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW participation-confirmed peer leadership: add the 10-step average of centered cluster-relative return rank times centered turnover-amount 5/20 rank to parent offense. The interaction rewards peer strength supported by expanding participation and penalizes strength on relatively weak participation. amount_ratio_5_20 is a percentile rank, not a raw ratio. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to beat parent or excess_sharpe deteriorates; compare N07 to distinguish confirmation from peer strength alone.",
  "regime_prediction": "dispersion:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) + rolling_mean((X['cluster_rel_return_rank'] - 0.5) * (X['amount_ratio_5_20'] - 0.5),10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N14

Definition digest: `e3eae73cfb507c47cc3144e022945a828fb175c98e1182ad094e9ccf95b70656`  
Four-field payload digest: `3696bf5da45c38ba93abd63e5a267f8d8425eaac07274fc5356711b8e9a769e5`  
V1 trial: `b76158adcdea4fd0b9eaf09723313a84`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW orderly relative acceleration: add 20-step accumulated daily 20-day-rank changes weighted by one minus the return-volatility 5/20 percentile rank to parent offense. Unlike N02 unweighted acceleration or N06 path efficiency, acceleration receives more weight when short-versus-long volatility is relatively subdued. vol_ratio_5_20 is used strictly as rank in [0,1]. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to beat parent or excess_sharpe deteriorates; turnover exceeding N02 also rejects its orderly-selection claim.",
  "regime_prediction": "volatility:low>high",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) + 20.0 * rolling_mean((X['return_20_rank'] - shift(X['return_20_rank'],1)) * (1.0 - X['vol_ratio_5_20']),20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N15

Definition digest: `aee694c570255c0373ccd7bfaa85158619bb6b36c5df0afd35ec0b99d9331d19`  
Four-field payload digest: `94206e43e882aa2400abcd22518ffeef8ef5e1a9a8b57e25b2aaec6aeff94b35`  
V1 trial: `bcba1b176e164684980551c3244393ba`
V2 trial: `7152c8c22a204ae7ada2ea21e3caf580`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW relative daily participation: replace parent mean vol-scaled return with 20-step mean centered cross-sectional single-step return rank. This measures repeated outperformance of peers, including days of negative absolute movement, rather than N08's absolute positive frequency or the parent magnitude mean. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; comparison with N08 distinguishes relative from absolute participation.",
  "regime_prediction": "dispersion:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### N16

Definition digest: `6fa2bbff4738a9fcced4ecd97af0f16277e38c4f26bd619a5b288123edea9907`  
Four-field payload digest: `6831c3ad0a24b9bba15840f850fd67ba18e333f3fba9adde437c46cb95d524a5`  
V1 trial: `5d77fb6aaf1845fd882c8fbb0c498f6e`
V2 trial: `d47e587828af44b9a385c1408903f7e3`

```json
{
  "construction": {
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
    "rebalance_step": 10,
    "mode": "long_only",
    "cash_gate": "off"
  },
  "hypothesis": "NEW consecutive positive support: replace parent mean vol-scaled return with 20-step frequency of two consecutive positive vol-scaled observations. Unlike N08 marginal positive frequency, temporal adjacency distinguishes sustained runs from alternating transient moves. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; failure to improve on N08 rejects added value of adjacency.",
  "regime_prediction": "breadth:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(where(s > 0.0,where(shift(s,1) > 0.0,1.0,0.0),0.0),20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

## Full V1 ordering

```json
[
  {
    "rank": 1,
    "id": "N15",
    "trial_id": "bcba1b176e164684980551c3244393ba",
    "definition_digest": "aee694c570255c0373ccd7bfaa85158619bb6b36c5df0afd35ec0b99d9331d19",
    "excess_cagr_band": [
      0.15,
      0.2,
      0.05,
      0.3
    ],
    "excess_sharpe": [
      1.2,
      0.5,
      1.9
    ],
    "prediction_hit": false
  },
  {
    "rank": 2,
    "id": "N16",
    "trial_id": "5d77fb6aaf1845fd882c8fbb0c498f6e",
    "definition_digest": "6fa2bbff4738a9fcced4ecd97af0f16277e38c4f26bd619a5b288123edea9907",
    "excess_cagr_band": [
      0.15,
      0.2,
      0,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.4,
      1.9
    ],
    "prediction_hit": false
  },
  {
    "rank": 3,
    "id": "N08",
    "trial_id": "705d1293f1b74c509011942af5df2493",
    "definition_digest": "f37da5db15c2ab459a2503cd08b573febf51f9b732eba9a56f8ee78827a2f94c",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.4,
      1.9
    ],
    "prediction_hit": false
  },
  {
    "rank": 4,
    "id": "N11",
    "trial_id": "f7bb61809e4c424093e22c577dd0623b",
    "definition_digest": "20716c2afbaedf1f21130337c4d405862625cddc2bb953691544348740b01aa7",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      1,
      0.3,
      1.6
    ],
    "prediction_hit": true
  },
  {
    "rank": 5,
    "id": "N10",
    "trial_id": "33463dbba54244ce925b446a6284aaa1",
    "definition_digest": "2a43d416e56f77fb7b307ed684c9723a64d7c1763e060ca51da519f30ff4ac1c",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.3
    ],
    "excess_sharpe": [
      1,
      0.3,
      1.6
    ],
    "prediction_hit": true
  },
  {
    "rank": 6,
    "id": "P00",
    "trial_id": "b4220241027f4db48c5c4dfb32f05788",
    "definition_digest": "462d2bb789f5ae6fd19ef3e84d76392c5fb624c53ef94d60da8032accc55e405",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      1,
      0.3,
      1.7
    ],
    "prediction_hit": false
  },
  {
    "rank": 7,
    "id": "N14",
    "trial_id": "b76158adcdea4fd0b9eaf09723313a84",
    "definition_digest": "e3eae73cfb507c47cc3144e022945a828fb175c98e1182ad094e9ccf95b70656",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      1,
      0.2,
      1.7
    ],
    "prediction_hit": true
  },
  {
    "rank": 8,
    "id": "N09r",
    "trial_id": "63535157ec684e18ad95c300145b9d90",
    "definition_digest": "ecd6e469e0406fcdb18bbe4f4aaa666e00a969c1407e5fd1413255543e3af1f6",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      1,
      0.3,
      1.6
    ],
    "prediction_hit": true
  },
  {
    "rank": 9,
    "id": "N07",
    "trial_id": "9b62018547e44e2e9cc183c2f86ee26b",
    "definition_digest": "ece9cb1631a7b77da54249fea211011e57579ed98f7e3ec90b4132fecf61f8eb",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      1,
      0.4,
      1.5
    ],
    "prediction_hit": false
  },
  {
    "rank": 10,
    "id": "N04",
    "trial_id": "39f396aa54ea437794c99f5d36ece0b8",
    "definition_digest": "07337b6f3ad49ab4e099d3998313a541d2e8ce0ecf6447489e7f25e62f9ee7e5",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      0.9,
      0.2,
      1.5
    ],
    "prediction_hit": true
  },
  {
    "rank": 11,
    "id": "N02",
    "trial_id": "c0d1d30dec4e4b77ad7739899209b2b6",
    "definition_digest": "5a9c1ea15d1795e182cbfa266e3946ab911847068ab54c209149c7bce8732e17",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      0.9,
      0.2,
      1.5
    ],
    "prediction_hit": true
  },
  {
    "rank": 12,
    "id": "N13",
    "trial_id": "6add63a1360041a9bd935330c599ce4b",
    "definition_digest": "674c24d1aa401253f3ed9ee4356c084b3eef1301f76a72e3949bc96bb005e6ee",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      0.9,
      0.2,
      1.6
    ],
    "prediction_hit": false
  },
  {
    "rank": 13,
    "id": "N01",
    "trial_id": "b55d61d4b5824f5897a2ff0a56cbe896",
    "definition_digest": "699e92f069d3cce1fb45df4aae9189d813d69c5d6392a09244d4d53485395418",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      0.9,
      0.2,
      1.7
    ],
    "prediction_hit": false
  },
  {
    "rank": 14,
    "id": "N12",
    "trial_id": "85cfff5502ce4521b6587457f3345817",
    "definition_digest": "aa02bbf08dbc5cdfc90517ad16ef607168ecea22a84ba816e6bea2a0aa7fd497",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.3
    ],
    "excess_sharpe": [
      0.9,
      0.4,
      1.7
    ],
    "prediction_hit": false
  },
  {
    "rank": 15,
    "id": "N03",
    "trial_id": "2e0aff03f50a4a438b233cfb8e5d32cd",
    "definition_digest": "03d52eddd4f033515591cd5665b29470b5d4a4d3dc85a6137caee6579bb98156",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      0.8,
      0.3,
      1.6
    ],
    "prediction_hit": false
  },
  {
    "rank": 16,
    "id": "N06",
    "trial_id": "f1f7c69dfc674cabbd4f05e6b7ea63ce",
    "definition_digest": "ca3ea0f9c9dd183a17a78d9623c6bbf8b1ea9a02b594a0e432b72f9b82eb3c09",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      0.8,
      0.1,
      1.4
    ],
    "prediction_hit": false
  },
  {
    "rank": 17,
    "id": "N05",
    "trial_id": "042750f3f2534a458112e64db9236171",
    "definition_digest": "26f2f7452b7d1802a01f52cd6e802327e3032ebae8e00b0ca5b37e8eeffeaf76",
    "excess_cagr_band": [
      0.05,
      0.1,
      -0.05,
      0.25
    ],
    "excess_sharpe": [
      0.6,
      -0.1,
      1.4
    ],
    "prediction_hit": false
  }
]
```

## Complete request / response transcript

Responses below retain all MCP content blocks and exact public feedback, including the rejected request and every budget snapshot. Each wave's positional labels map one-to-one to request submissions and response indices. Async execution cell IDs are transport details; exact oracle trial IDs are retained in responses and the lineage above.

```json
{
  "campaign": "r107a-aer17-selection",
  "entries": [
    {
      "operation": "oracle_describe_schema",
      "request": {
        "campaign_id": "r107a-aer17-selection"
      },
      "response": {
        "status": "fulfilled",
        "value": {
          "content": [
            {
              "type": "text",
              "text": "{\"features\": [\"amount_ratio_5_20\", \"breadth_percentile\", \"can_buy\", \"can_sell\", \"close_pos_in_range\", \"cluster_id\", \"cluster_rel_return_rank\", \"dispersion_percentile\", \"drawdown_20_rank\", \"drawdown_60_rank\", \"gap_return_rank\", \"halted\", \"intraday_range_rank\", \"limit_down_hit\", \"limit_up_hit\", \"return_20_rank\", \"return_60_rank\", \"return_rank\", \"t_plus_1\", \"turnover_rank\", \"vol_ratio_5_20\", \"vol_scaled_return\", \"volatility_percentile\", \"volatility_rank\"], \"menu\": {\"cash_gate\": [\"off\"], \"mode\": [\"long_only\"], \"rebalance_step\": [10], \"top_k\": [2], \"volatility_target\": [0.95], \"weight_cap\": [0.5]}, \"budgets\": {\"V1\": 18, \"V2\": 6}, \"tags\": {\"asset_class\": \"etf\", \"universe_type\": \"time_series\"}, \"predictions\": [\"volatility:high>low\", \"volatility:low>high\", \"dispersion:high>low\", \"dispersion:low>high\", \"breadth:high>low\", \"breadth:low>high\"], \"vaults\": [\"V0\", \"V1\", \"V2\"], \"V0_counted\": false}"
            }
          ]
        }
      }
    },
    {
      "operation": "oracle_budget_status",
      "request": {
        "campaign_id": "r107a-aer17-selection"
      },
      "response": {
        "status": "fulfilled",
        "value": {
          "content": [
            {
              "type": "text",
              "text": "{\"remaining\": {\"V1\": 18, \"V2\": 6}, \"C5\": 595, \"V0\": \"unlimited\"}"
            }
          ]
        }
      }
    },
    {
      "operation": "decision",
      "text": "Planned family: one inherited matched control plus 17 distinct offense-only mechanisms in waves 5/5/4/4. Six distinct existing V1 definitions selected by public lower-edge CAGR, Sharpe, definition digest, trial ID for exact V2; no V3, no C5 reset."
    },
    {
      "operation": "oracle_submit_wave",
      "labels": [
        "P00",
        "N01",
        "N02",
        "N03",
        "N04"
      ],
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "vault": "V1",
        "submissions": [
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "INHERITED/CONTROL, not a new discovery. Exact mathematical parent and fixed construction/switch; safe formula unchanged. This matched control measures the inherited offense baseline. The inherited advantage is falsified in this vault if public excess_cagr_band is nonpositive or excess_sharpe is nonpositive. No new mechanism claimed.",
            "regime_prediction": "breadth:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW sustained leadership bottleneck: replace the parent's additive 20/60-day ranks with their minimum, keeping other offense terms, safe formula, switch and construction fixed. Strong selection requires leadership at both horizons instead of compensation by one. Falsified if its public excess_cagr_band lower edge does not exceed matched parent, or excess_sharpe deteriorates.",
            "regime_prediction": "breadth:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = minimum(X['return_20_rank'],X['return_60_rank']) - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW cross-sectional relative acceleration: replace parent 60-day rank with 10-step change in 20-day rank plus contemporaneous cluster-relative return rank. Other offense terms, safe formula, switch and construction fixed. Improving relative rank with peer leadership should identify leadership rotation. Falsified if excess_cagr_band lower edge fails to improve over parent or excess_sharpe is lower; predicted advantage is greater in high dispersion.",
            "regime_prediction": "dispersion:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + (X['return_20_rank'] - shift(X['return_20_rank'],10)) + X['cluster_rel_return_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW persistent rank level: replace both instantaneous parent momentum ranks with their 20-step rolling means; retain other offense terms and unchanged safe/switch/construction. Durable relative leadership should outperform a single formation-day rank observation. Falsified if excess_cagr_band lower edge is not above parent or excess_sharpe deteriorates; predicts stronger performance with high breadth.",
            "regime_prediction": "breadth:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = rolling_mean(X['return_20_rank'],20) + rolling_mean(X['return_60_rank'],20) - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW transient leadership discount: retain parent offense but subtract only the positive 5-step jump in 20-day cross-sectional rank, avoiding reward for sudden rank bursts while allowing sustained leaders. Safe/switch/construction unchanged. Falsified if public excess_cagr_band lower edge is not above parent or excess_sharpe deteriorates; predicts stronger results in low dispersion.",
            "regime_prediction": "dispersion:low>high",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) - maximum(0.0,X['return_20_rank'] - shift(X['return_20_rank'],5))\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          }
        ]
      },
      "status": "returned",
      "response": {
        "content": [
          {
            "type": "text",
            "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"b4220241027f4db48c5c4dfb32f05788\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.7, -0.87, -0.51], \"breadth_low\": [0.83, 0.62, 1.01], \"breadth_mid\": [0.22, 0.03, 0.41], \"cluster_hhi\": [0.56, 0.55, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.07, -0.15, 0.29], \"dispersion_low\": [0.12, 0.02, 0.22], \"dispersion_mid\": [0.2, 0.08, 0.34], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.2, 0.1, 0.5], \"excess_gross_sharpe\": [1.0, 0.4, 1.8], \"excess_max_dd\": [0.14, 0.11, 0.31], \"excess_sharpe\": [1.0, 0.3, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.49, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [11.0, 10.0, 13.0], \"holding_p75\": [24.0, 20.0, 28.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.05, 0.03, 0.08], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.02, 0.1], \"rank_ic_20\": [0.06, 0.01, 0.12], \"rank_ic_5\": [0.05, 0.02, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.14], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.99, 0.98, 1.0], \"turnover\": [24.31, 21.64, 26.65], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.11, -0.04, 0.29], \"volatility_low\": [0.18, 0.03, 0.37], \"volatility_mid\": [0.11, -0.03, 0.26], \"volatility_rank\": [0.29, 0.26, 0.32]}, \"prediction_hit\": false}}, {\"index\": 1, \"trial_id\": \"b55d61d4b5824f5897a2ff0a56cbe896\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.7, -0.92, -0.5], \"breadth_low\": [0.84, 0.69, 1.06], \"breadth_mid\": [0.2, 0.0, 0.36], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.01, -0.04, 0.02], \"dispersion_high\": [0.07, -0.16, 0.28], \"dispersion_low\": [0.12, 0.04, 0.21], \"dispersion_mid\": [0.18, 0.05, 0.32], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.3, 0.1, 0.7], \"excess_gross_sharpe\": [1.0, 0.3, 1.8], \"excess_max_dd\": [0.21, 0.12, 0.4], \"excess_sharpe\": [0.9, 0.2, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.49, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [11.0, 10.0, 14.0], \"holding_p75\": [24.0, 19.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.05, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.02, 0.11], \"rank_ic_20\": [0.06, 0.01, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.01, 0.11], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.99, 0.98, 1.0], \"turnover\": [23.85, 21.05, 26.61], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.65, 0.9], \"underwater_6_20\": [0.1, 0.0, 0.15], \"volatility_high\": [0.12, -0.07, 0.31], \"volatility_low\": [0.18, 0.02, 0.37], \"volatility_mid\": [0.08, -0.05, 0.22], \"volatility_rank\": [0.27, 0.24, 0.29]}, \"prediction_hit\": false}}, {\"index\": 2, \"trial_id\": \"c0d1d30dec4e4b77ad7739899209b2b6\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.63, -0.8, -0.41], \"breadth_low\": [0.79, 0.56, 1.01], \"breadth_mid\": [0.18, 0.01, 0.34], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.01, -0.04, 0.02], \"dispersion_high\": [0.12, -0.11, 0.35], \"dispersion_low\": [0.11, 0.02, 0.19], \"dispersion_mid\": [0.15, 0.03, 0.3], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.15, 0.1, 0.75], \"excess_gross_sharpe\": [1.0, 0.3, 1.6], \"excess_max_dd\": [0.17, 0.12, 0.33], \"excess_sharpe\": [0.9, 0.2, 1.5], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.49, 0.5], \"holding_p25\": [5.0, 5.0, 6.0], \"holding_p50\": [10.0, 9.0, 11.0], \"holding_p75\": [20.0, 18.0, 25.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.05, 0.02, 0.08], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.0, 0.04], \"rank_ic_10\": [0.06, 0.0, 0.11], \"rank_ic_20\": [0.06, -0.02, 0.13], \"rank_ic_5\": [0.05, 0.0, 0.09], \"rank_ic_60\": [0.06, -0.02, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.99, 0.98, 1.0], \"turnover\": [26.52, 23.7, 29.03], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.75, 0.65, 0.9], \"underwater_6_20\": [0.1, 0.0, 0.2], \"volatility_high\": [0.09, -0.06, 0.25], \"volatility_low\": [0.15, -0.03, 0.34], \"volatility_mid\": [0.13, -0.02, 0.29], \"volatility_rank\": [0.29, 0.26, 0.32]}, \"prediction_hit\": true}}, {\"index\": 3, \"trial_id\": \"2e0aff03f50a4a438b233cfb8e5d32cd\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.78, -0.95, -0.57], \"breadth_low\": [0.86, 0.65, 1.07], \"breadth_mid\": [0.22, 0.09, 0.39], \"cluster_hhi\": [0.57, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.04, -0.17, 0.28], \"dispersion_low\": [0.12, 0.02, 0.23], \"dispersion_mid\": [0.18, 0.04, 0.31], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.3, 0.1, 0.55], \"excess_gross_sharpe\": [0.9, 0.4, 1.6], \"excess_max_dd\": [0.15, 0.13, 0.35], \"excess_sharpe\": [0.8, 0.3, 1.6], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [25.0, 21.0, 30.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.05, 0.02, 0.08], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.05, 0.0, 0.1], \"rank_ic_20\": [0.06, -0.01, 0.11], \"rank_ic_5\": [0.04, 0.0, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [22.82, 19.63, 25.44], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.85, 0.65, 0.9], \"underwater_6_20\": [0.05, 0.05, 0.15], \"volatility_high\": [0.1, 0.0, 0.26], \"volatility_low\": [0.17, 0.0, 0.32], \"volatility_mid\": [0.08, -0.05, 0.25], \"volatility_rank\": [0.27, 0.24, 0.3]}, \"prediction_hit\": false}}, {\"index\": 4, \"trial_id\": \"39f396aa54ea437794c99f5d36ece0b8\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.7, -0.93, -0.49], \"breadth_low\": [0.82, 0.65, 1.06], \"breadth_mid\": [0.22, 0.04, 0.37], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.05, -0.17, 0.28], \"dispersion_low\": [0.11, 0.01, 0.2], \"dispersion_mid\": [0.2, 0.06, 0.36], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.2, 0.1, 0.65], \"excess_gross_sharpe\": [1.0, 0.3, 1.6], \"excess_max_dd\": [0.14, 0.12, 0.33], \"excess_sharpe\": [0.9, 0.2, 1.5], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.49, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 21.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.04, 0.01, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.0, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.1], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.11], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.99, 0.98, 1.0], \"turnover\": [23.43, 21.27, 26.04], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.65, 0.9], \"underwater_6_20\": [0.1, 0.0, 0.15], \"volatility_high\": [0.1, -0.06, 0.27], \"volatility_low\": [0.15, -0.02, 0.35], \"volatility_mid\": [0.12, -0.02, 0.23], \"volatility_rank\": [0.29, 0.26, 0.32]}, \"prediction_hit\": true}}]}"
          }
        ]
      }
    },
    {
      "operation": "oracle_get_feedback",
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "trial_id": "b4220241027f4db48c5c4dfb32f05788"
      },
      "response": {
        "status": "fulfilled",
        "value": {
          "content": [
            {
              "type": "text",
              "text": "{\"metrics\": {\"breadth_high\": [-0.7, -0.87, -0.51], \"breadth_low\": [0.83, 0.62, 1.01], \"breadth_mid\": [0.22, 0.03, 0.41], \"cluster_hhi\": [0.56, 0.55, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.07, -0.15, 0.29], \"dispersion_low\": [0.12, 0.02, 0.22], \"dispersion_mid\": [0.2, 0.08, 0.34], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.2, 0.1, 0.5], \"excess_gross_sharpe\": [1.0, 0.4, 1.8], \"excess_max_dd\": [0.14, 0.11, 0.31], \"excess_sharpe\": [1.0, 0.3, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.49, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [11.0, 10.0, 13.0], \"holding_p75\": [24.0, 20.0, 28.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.05, 0.03, 0.08], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.02, 0.1], \"rank_ic_20\": [0.06, 0.01, 0.12], \"rank_ic_5\": [0.05, 0.02, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.14], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.99, 0.98, 1.0], \"turnover\": [24.31, 21.64, 26.65], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.11, -0.04, 0.29], \"volatility_low\": [0.18, 0.03, 0.37], \"volatility_mid\": [0.11, -0.03, 0.26], \"volatility_rank\": [0.29, 0.26, 0.32]}, \"prediction_hit\": false}"
            }
          ]
        }
      }
    },
    {
      "operation": "oracle_budget_status",
      "request": {
        "campaign_id": "r107a-aer17-selection"
      },
      "response": {
        "status": "fulfilled",
        "value": {
          "content": [
            {
              "type": "text",
              "text": "{\"remaining\": {\"V1\": 13, \"V2\": 6}, \"C5\": 600, \"V0\": \"unlimited\"}"
            }
          ]
        }
      }
    },
    {
      "operation": "decision",
      "text": "Wave 1: all CAGR bands identical [0.1,0.15,0.0,0.25]; parent Sharpe 1.0 versus N01/N02/N04 0.9 and N03 0.8. N03 turnover 22.82 versus parent 24.31 but weaker Sharpe; N02 turnover 26.52. Economic superiority claims unconfirmed/falsified at public precision. Wave 2 distinguishes tenure, efficient acceleration, peer confirmation, positive participation and rank instability; no threshold/parameter sweep."
    },
    {
      "operation": "oracle_submit_wave",
      "labels": [
        "N05",
        "N06",
        "N07",
        "N08",
        "N09"
      ],
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "vault": "V1",
        "submissions": [
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW leadership tenure: replace parent 20/60-day rank levels with fractions of the previous 20 observations spent above rank 0.75 at each horizon. Other offense terms and safe/switch/construction fixed. Sustained top-quartile membership should discriminate persistent leadership without the stale level averaging seen in N03. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; high-breadth prediction must also hold.",
            "regime_prediction": "breadth:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = rolling_mean(where(X['return_20_rank'] > 0.75,1.0,0.0),20) + rolling_mean(where(X['return_60_rank'] > 0.75,1.0,0.0),20) - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW directional efficiency of relative acceleration: add net 20-step change of 20-day rank divided by its 20-step absolute rank movement plus 0.05 to parent offense. This favors orderly improving relative leadership over oscillating rank, addressing N02's higher turnover. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to improve over parent, excess_sharpe deteriorates, or turnover is not below N02.",
            "regime_prediction": "dispersion:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    dr = X['return_20_rank'] - shift(X['return_20_rank'],1)\n    efficiency = (X['return_20_rank'] - shift(X['return_20_rank'],20)) / (20.0 * rolling_mean(abs(dr),20) + 0.05)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) + efficiency\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW peer-confirmed leader: replace parent 20-day rank by minimum of that rank and cluster-relative return rank, preserving 60-day rank and all other terms. Unlike N01's horizon bottleneck, this asks whether leadership survives a peer-relative comparison. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not beat parent or excess_sharpe deteriorates; high-dispersion prediction must hold.",
            "regime_prediction": "dispersion:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = minimum(X['return_20_rank'],X['cluster_rel_return_rank']) + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW participation consistency: replace parent mean vol-scaled return term with the 20-step fraction of positive vol-scaled returns, retaining current 20/60 ranks and risk terms. Frequent positive participation should distinguish persistent leaders from isolated large moves without smoothing current rank levels. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates.",
            "regime_prediction": "breadth:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(where(s > 0.0,1.0,0.0),20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW rank instability penalty: subtract the 20-step standard deviations of both parent momentum ranks from unchanged parent offense. Retaining current levels but penalizing unstable rank histories separates persistence from N03's lagged mean and N04's one-sided jump penalty. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; lower turnover alone is insufficient.",
            "regime_prediction": "dispersion:low>high",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) - std(X['return_20_rank'],20) - std(X['return_60_rank'],20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          }
        ]
      },
      "status": "returned",
      "response": {
        "content": [
          {
            "type": "text",
            "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"042750f3f2534a458112e64db9236171\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.77, -1.03, -0.54], \"breadth_low\": [0.81, 0.62, 1.06], \"breadth_mid\": [0.21, 0.03, 0.4], \"cluster_hhi\": [0.55, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.01, -0.04, 0.01], \"dispersion_high\": [-0.03, -0.26, 0.21], \"dispersion_low\": [0.12, 0.02, 0.21], \"dispersion_mid\": [0.19, 0.06, 0.33], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.05, 0.1, -0.05, 0.25], \"excess_dd_duration_frac\": [0.25, 0.15, 0.85], \"excess_gross_sharpe\": [0.7, 0.0, 1.5], \"excess_max_dd\": [0.22, 0.15, 0.42], \"excess_sharpe\": [0.6, -0.1, 1.4], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 21.0, 32.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.0, 0.04], \"rank_ic_10\": [0.04, 0.0, 0.08], \"rank_ic_20\": [0.05, -0.01, 0.1], \"rank_ic_5\": [0.03, 0.0, 0.06], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [22.66, 20.13, 25.0], \"underwater_1_5\": [0.05, 0.0, 0.05], \"underwater_21_plus\": [0.85, 0.7, 0.9], \"underwater_6_20\": [0.05, 0.0, 0.15], \"volatility_high\": [0.03, -0.18, 0.22], \"volatility_low\": [0.14, -0.03, 0.35], \"volatility_mid\": [0.11, -0.04, 0.24], \"volatility_rank\": [0.31, 0.27, 0.35]}, \"prediction_hit\": false}}, {\"index\": 1, \"trial_id\": \"f1f7c69dfc674cabbd4f05e6b7ea63ce\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.71, -0.92, -0.53], \"breadth_low\": [0.8, 0.57, 1.01], \"breadth_mid\": [0.22, 0.03, 0.37], \"cluster_hhi\": [0.56, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.01, -0.05, 0.02], \"dispersion_high\": [0.04, -0.19, 0.27], \"dispersion_low\": [0.13, 0.03, 0.24], \"dispersion_mid\": [0.17, 0.02, 0.3], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.3, 0.1, 0.85], \"excess_gross_sharpe\": [0.9, 0.2, 1.5], \"excess_max_dd\": [0.19, 0.11, 0.36], \"excess_sharpe\": [0.8, 0.1, 1.4], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [5.0, 5.0, 6.0], \"holding_p50\": [10.0, 9.0, 12.0], \"holding_p75\": [22.0, 19.0, 27.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.54, 0.53, 0.56], \"monotonicity\": [0.05, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.0, 0.04], \"rank_ic_10\": [0.06, 0.02, 0.1], \"rank_ic_20\": [0.06, 0.01, 0.12], \"rank_ic_5\": [0.05, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.01, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.97, 1.0], \"turnover\": [25.16, 22.46, 28.09], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.65, 0.9], \"underwater_6_20\": [0.1, 0.0, 0.15], \"volatility_high\": [0.11, -0.06, 0.3], \"volatility_low\": [0.15, -0.03, 0.33], \"volatility_mid\": [0.08, -0.04, 0.26], \"volatility_rank\": [0.3, 0.28, 0.33]}, \"prediction_hit\": false}}, {\"index\": 2, \"trial_id\": \"9b62018547e44e2e9cc183c2f86ee26b\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.68, -0.84, -0.5], \"breadth_low\": [0.83, 0.63, 1.04], \"breadth_mid\": [0.21, 0.05, 0.41], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.06, 0.01], \"dispersion_high\": [0.08, -0.15, 0.33], \"dispersion_low\": [0.12, 0.03, 0.21], \"dispersion_mid\": [0.19, 0.07, 0.33], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.2, 0.1, 0.5], \"excess_gross_sharpe\": [1.0, 0.5, 1.6], \"excess_max_dd\": [0.16, 0.12, 0.33], \"excess_sharpe\": [1.0, 0.4, 1.5], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.49, 0.5], \"holding_p25\": [5.0, 5.0, 6.0], \"holding_p50\": [10.0, 9.0, 13.0], \"holding_p75\": [24.0, 20.0, 28.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.02, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.99, 0.98, 1.0], \"turnover\": [24.9, 22.08, 27.97], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.65, 0.9], \"underwater_6_20\": [0.05, 0.0, 0.15], \"volatility_high\": [0.11, -0.05, 0.27], \"volatility_low\": [0.17, -0.01, 0.36], \"volatility_mid\": [0.12, -0.02, 0.25], \"volatility_rank\": [0.29, 0.26, 0.31]}, \"prediction_hit\": false}}, {\"index\": 3, \"trial_id\": \"705d1293f1b74c509011942af5df2493\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.69, -0.89, -0.49], \"breadth_low\": [0.87, 0.68, 1.1], \"breadth_mid\": [0.22, 0.06, 0.41], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.06, 0.01], \"dispersion_high\": [0.06, -0.18, 0.31], \"dispersion_low\": [0.15, 0.06, 0.24], \"dispersion_mid\": [0.23, 0.1, 0.36], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.3], \"excess_dd_duration_frac\": [0.15, 0.05, 0.5], \"excess_gross_sharpe\": [1.1, 0.4, 2.0], \"excess_max_dd\": [0.15, 0.12, 0.31], \"excess_sharpe\": [1.1, 0.4, 1.9], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [25.0, 20.0, 31.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.01, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.0, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.13], \"rank_ic_5\": [0.04, 0.0, 0.08], \"rank_ic_60\": [0.06, 0.01, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [22.68, 20.23, 25.71], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.0, 0.2], \"volatility_high\": [0.12, -0.05, 0.31], \"volatility_low\": [0.21, 0.03, 0.39], \"volatility_mid\": [0.12, -0.03, 0.27], \"volatility_rank\": [0.28, 0.26, 0.31]}, \"prediction_hit\": false}}, {\"index\": 4, \"error\": \"SIGNAL_PermissionError:3\"}]}"
          }
        ]
      }
    },
    {
      "operation": "oracle_budget_status",
      "request": {
        "campaign_id": "r107a-aer17-selection"
      },
      "response": {
        "content": [
          {
            "type": "text",
            "text": "{\"remaining\": {\"V1\": 8, \"V2\": 6}, \"C5\": 605, \"V0\": \"unlimited\"}"
          }
        ]
      }
    },
    {
      "operation": "invalid_request_analysis",
      "label": "N09",
      "error": "SIGNAL_PermissionError:3",
      "text": "No trial_id returned. Request was inside the supplied grammar but used std. Server did not state the exact forbidden operation. Treat as candidate-level rejection, not irrecoverable server failure: other wave candidates completed. Do not retry std; replace temporal instability estimator by explicit rolling mean absolute deviation, preserving the instability mechanism. Keep the original invalid payload and response."
    },
    {
      "operation": "decision",
      "text": "After wave 2, remaining V1=8, V2=6, C5=605. Rejected N09 consumed one V1 and C5. Revise count to 18 V1 attempts, 17 expected accepted definitions (one control +16 new), rather than overrun budget. N08 Sharpe=1.1, turnover=22.68, CAGR lower edge unchanged; N07 Sharpe=1.0, others weaker. Wave 3 tests magnitude balance, impulse clipping and disjoint temporal support to explain N08, plus one corrected instability estimator. No data-driven threshold tuning."
    },
    {
      "operation": "oracle_submit_wave",
      "labels": [
        "N09r",
        "N10",
        "N11",
        "N12"
      ],
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "vault": "V1",
        "submissions": [
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW rank instability penalty, corrected estimator after rejected N09: subtract 20-step mean absolute deviations of 20/60-day ranks from their contemporaneous rolling means, retaining all parent offense terms. Unlike smoothing levels or discounting one positive jump, this penalizes temporal instability in either direction. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates; lower turnover alone is insufficient.",
            "regime_prediction": "dispersion:low>high",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    m20 = rolling_mean(X['return_20_rank'],20)\n    m60 = rolling_mean(X['return_60_rank'],20)\n    instability = rolling_mean(abs(X['return_20_rank'] - m20),20) + rolling_mean(abs(X['return_60_rank'] - m60),20)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) - instability\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW positive-negative participation balance: replace parent's mean vol-scaled return with its 20-step signed sum divided by absolute movement, stabilized by 0.05. Unlike N08 positive-frequency counting, magnitude of adverse participation now offsets positive support. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates; comparison to N08 tests whether magnitude balance adds value.",
            "regime_prediction": "volatility:low>high",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,20) / (rolling_mean(abs(s),20) + 0.05)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW impulse-robust leadership support: replace parent mean vol-scaled return with 20-step mean of individual observations clipped to [-1,1]. This directly limits isolated positive and negative impulses, unlike N08's sign frequency and N10's magnitude ratio. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates; N08 comparison asks whether bounded magnitude beats sign-only support.",
            "regime_prediction": "volatility:low>high",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(minimum(maximum(s,-1.0),1.0),20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW replicated leadership support: replace parent mean vol-scaled return with minimum of the most recent 10-step mean and preceding disjoint 10-step mean. Leadership must have return support in both subperiods, unlike sign counting, clipping, or contemporaneous horizon rank agreement. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates; a turnover reduction alone is not confirmation.",
            "regime_prediction": "breadth:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + minimum(rolling_mean(s,10),shift(rolling_mean(s,10),10))\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          }
        ]
      },
      "status": "returned",
      "response": {
        "content": [
          {
            "type": "text",
            "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"63535157ec684e18ad95c300145b9d90\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.66, -0.87, -0.45], \"breadth_low\": [0.84, 0.65, 1.03], \"breadth_mid\": [0.19, 0.03, 0.37], \"cluster_hhi\": [0.57, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.06, 0.01], \"dispersion_high\": [0.08, -0.12, 0.3], \"dispersion_low\": [0.14, 0.06, 0.24], \"dispersion_mid\": [0.2, 0.06, 0.34], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.2, 0.1, 0.6], \"excess_gross_sharpe\": [1.1, 0.4, 1.7], \"excess_max_dd\": [0.14, 0.12, 0.35], \"excess_sharpe\": [1.0, 0.3, 1.6], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [5.0, 5.0, 6.0], \"holding_p50\": [10.0, 10.0, 13.0], \"holding_p75\": [23.0, 20.0, 27.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.1], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.05, -0.01, 0.1], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [24.58, 21.52, 27.04], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.85, 0.65, 0.9], \"underwater_6_20\": [0.05, 0.0, 0.15], \"volatility_high\": [0.13, -0.03, 0.33], \"volatility_low\": [0.17, -0.01, 0.36], \"volatility_mid\": [0.11, -0.04, 0.25], \"volatility_rank\": [0.28, 0.26, 0.31]}, \"prediction_hit\": true}}, {\"index\": 1, \"trial_id\": \"33463dbba54244ce925b446a6284aaa1\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.71, -0.9, -0.47], \"breadth_low\": [0.86, 0.66, 1.09], \"breadth_mid\": [0.22, 0.05, 0.4], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.03, -0.25, 0.26], \"dispersion_low\": [0.14, 0.04, 0.25], \"dispersion_mid\": [0.23, 0.11, 0.37], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.65], \"excess_gross_sharpe\": [1.1, 0.4, 1.7], \"excess_max_dd\": [0.16, 0.11, 0.31], \"excess_sharpe\": [1.0, 0.3, 1.6], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [25.0, 21.0, 30.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.05, 0.02, 0.08], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.1], \"rank_ic_20\": [0.06, 0.01, 0.11], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, -0.01, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [22.53, 19.69, 25.34], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.0, 0.2], \"volatility_high\": [0.11, -0.07, 0.27], \"volatility_low\": [0.2, -0.02, 0.36], \"volatility_mid\": [0.11, -0.05, 0.27], \"volatility_rank\": [0.29, 0.26, 0.32]}, \"prediction_hit\": true}}, {\"index\": 2, \"trial_id\": \"f7bb61809e4c424093e22c577dd0623b\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.68, -0.9, -0.51], \"breadth_low\": [0.85, 0.69, 1.06], \"breadth_mid\": [0.23, 0.01, 0.43], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.0], \"dispersion_high\": [0.05, -0.18, 0.27], \"dispersion_low\": [0.14, 0.04, 0.23], \"dispersion_mid\": [0.24, 0.08, 0.39], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.15, 0.1, 0.8], \"excess_gross_sharpe\": [1.1, 0.4, 1.7], \"excess_max_dd\": [0.15, 0.12, 0.32], \"excess_sharpe\": [1.0, 0.3, 1.6], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [26.0, 22.0, 31.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.0, 0.1], \"rank_ic_20\": [0.06, -0.01, 0.12], \"rank_ic_5\": [0.04, 0.0, 0.07], \"rank_ic_60\": [0.06, -0.01, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [22.54, 19.77, 26.04], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.0, 0.2], \"volatility_high\": [0.12, -0.08, 0.31], \"volatility_low\": [0.2, 0.01, 0.36], \"volatility_mid\": [0.12, -0.02, 0.25], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": true}}, {\"index\": 3, \"trial_id\": \"85cfff5502ce4521b6587457f3345817\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.69, -0.91, -0.53], \"breadth_low\": [0.82, 0.62, 1.05], \"breadth_mid\": [0.21, 0.03, 0.39], \"cluster_hhi\": [0.56, 0.53, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.06, 0.0], \"dispersion_high\": [0.02, -0.17, 0.3], \"dispersion_low\": [0.12, 0.01, 0.19], \"dispersion_mid\": [0.23, 0.04, 0.35], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.6], \"excess_gross_sharpe\": [1.0, 0.4, 1.8], \"excess_max_dd\": [0.16, 0.12, 0.32], \"excess_sharpe\": [0.9, 0.4, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [26.0, 20.0, 31.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.06], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.0, 0.1], \"rank_ic_20\": [0.06, -0.01, 0.12], \"rank_ic_5\": [0.04, 0.0, 0.08], \"rank_ic_60\": [0.06, -0.01, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [22.83, 19.79, 25.19], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.15], \"volatility_high\": [0.12, -0.03, 0.31], \"volatility_low\": [0.14, -0.04, 0.28], \"volatility_mid\": [0.12, -0.01, 0.25], \"volatility_rank\": [0.29, 0.27, 0.32]}, \"prediction_hit\": false}}]}"
          }
        ]
      }
    },
    {
      "operation": "decision",
      "text": "Wave 3: N09r/N10/N11 Sharpe=1.0, N12=0.9; no CAGR lower-edge improvement. N08 remains best Sharpe=1.1 but strict superiority is unconfirmed. Finish four orthogonal remaining mechanisms: participation-confirmed peer leadership; volatility-conditioned relative acceleration; relative daily participation; consecutive positive runs. These are selection-score tests, with no added account exit or market regime rule."
    },
    {
      "operation": "oracle_submit_wave",
      "labels": [
        "N13",
        "N14",
        "N15",
        "N16"
      ],
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "vault": "V1",
        "submissions": [
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW participation-confirmed peer leadership: add the 10-step average of centered cluster-relative return rank times centered turnover-amount 5/20 rank to parent offense. The interaction rewards peer strength supported by expanding participation and penalizes strength on relatively weak participation. amount_ratio_5_20 is a percentile rank, not a raw ratio. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to beat parent or excess_sharpe deteriorates; compare N07 to distinguish confirmation from peer strength alone.",
            "regime_prediction": "dispersion:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) + rolling_mean((X['cluster_rel_return_rank'] - 0.5) * (X['amount_ratio_5_20'] - 0.5),10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW orderly relative acceleration: add 20-step accumulated daily 20-day-rank changes weighted by one minus the return-volatility 5/20 percentile rank to parent offense. Unlike N02 unweighted acceleration or N06 path efficiency, acceleration receives more weight when short-versus-long volatility is relatively subdued. vol_ratio_5_20 is used strictly as rank in [0,1]. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to beat parent or excess_sharpe deteriorates; turnover exceeding N02 also rejects its orderly-selection claim.",
            "regime_prediction": "volatility:low>high",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10) + 20.0 * rolling_mean((X['return_20_rank'] - shift(X['return_20_rank'],1)) * (1.0 - X['vol_ratio_5_20']),20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW relative daily participation: replace parent mean vol-scaled return with 20-step mean centered cross-sectional single-step return rank. This measures repeated outperformance of peers, including days of negative absolute movement, rather than N08's absolute positive frequency or the parent magnitude mean. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; comparison with N08 distinguishes relative from absolute participation.",
            "regime_prediction": "dispersion:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW consecutive positive support: replace parent mean vol-scaled return with 20-step frequency of two consecutive positive vol-scaled observations. Unlike N08 marginal positive frequency, temporal adjacency distinguishes sustained runs from alternating transient moves. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; failure to improve on N08 rejects added value of adjacency.",
            "regime_prediction": "breadth:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(where(s > 0.0,where(shift(s,1) > 0.0,1.0,0.0),0.0),20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          }
        ]
      },
      "status": "returned",
      "response": {
        "content": [
          {
            "type": "text",
            "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"6add63a1360041a9bd935330c599ce4b\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.69, -0.88, -0.48], \"breadth_low\": [0.82, 0.6, 1.06], \"breadth_mid\": [0.22, 0.07, 0.39], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.07, -0.15, 0.31], \"dispersion_low\": [0.12, 0.04, 0.21], \"dispersion_mid\": [0.19, 0.08, 0.37], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.3, 0.1, 0.75], \"excess_gross_sharpe\": [1.0, 0.3, 1.7], \"excess_max_dd\": [0.15, 0.12, 0.32], \"excess_sharpe\": [0.9, 0.2, 1.6], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.49, 0.5], \"holding_p25\": [5.0, 5.0, 6.0], \"holding_p50\": [10.0, 10.0, 13.0], \"holding_p75\": [23.0, 19.0, 28.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.05, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.1], \"rank_ic_20\": [0.06, -0.02, 0.11], \"rank_ic_5\": [0.05, 0.01, 0.08], \"rank_ic_60\": [0.06, -0.01, 0.11], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.99, 0.98, 1.0], \"turnover\": [24.89, 21.41, 27.4], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.65, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.15], \"volatility_high\": [0.11, -0.04, 0.27], \"volatility_low\": [0.17, 0.0, 0.41], \"volatility_mid\": [0.11, -0.02, 0.26], \"volatility_rank\": [0.29, 0.26, 0.32]}, \"prediction_hit\": false}}, {\"index\": 1, \"trial_id\": \"b76158adcdea4fd0b9eaf09723313a84\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.71, -0.9, -0.48], \"breadth_low\": [0.83, 0.65, 1.01], \"breadth_mid\": [0.25, 0.07, 0.4], \"cluster_hhi\": [0.56, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.05, -0.16, 0.26], \"dispersion_low\": [0.14, 0.04, 0.22], \"dispersion_mid\": [0.22, 0.1, 0.36], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.3, 0.1, 0.55], \"excess_gross_sharpe\": [1.1, 0.3, 1.8], \"excess_max_dd\": [0.16, 0.12, 0.32], \"excess_sharpe\": [1.0, 0.2, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [5.0, 5.0, 6.0], \"holding_p50\": [10.0, 9.0, 12.0], \"holding_p75\": [22.0, 19.0, 26.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.05, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.02, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.05, 0.01, 0.09], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [24.57, 22.46, 27.23], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.0, 0.2], \"volatility_high\": [0.11, -0.1, 0.27], \"volatility_low\": [0.22, 0.07, 0.39], \"volatility_mid\": [0.09, -0.07, 0.22], \"volatility_rank\": [0.29, 0.26, 0.33]}, \"prediction_hit\": true}}, {\"index\": 2, \"trial_id\": \"bcba1b176e164684980551c3244393ba\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.65, -0.86, -0.45], \"breadth_low\": [0.87, 0.66, 1.08], \"breadth_mid\": [0.23, 0.03, 0.42], \"cluster_hhi\": [0.56, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.02], \"dispersion_high\": [0.11, -0.12, 0.38], \"dispersion_low\": [0.14, 0.04, 0.23], \"dispersion_mid\": [0.23, 0.1, 0.37], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.05, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.65], \"excess_gross_sharpe\": [1.2, 0.5, 2.0], \"excess_max_dd\": [0.14, 0.1, 0.31], \"excess_sharpe\": [1.2, 0.5, 1.9], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 21.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.05], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.14], \"rank_ic_5\": [0.04, 0.01, 0.09], \"rank_ic_60\": [0.06, 0.0, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.11, 20.18, 25.85], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.75, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, -0.03, 0.36], \"volatility_low\": [0.21, 0.04, 0.42], \"volatility_mid\": [0.12, -0.02, 0.26], \"volatility_rank\": [0.28, 0.25, 0.3]}, \"prediction_hit\": false}}, {\"index\": 3, \"trial_id\": \"5d77fb6aaf1845fd882c8fbb0c498f6e\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.65, -0.85, -0.45], \"breadth_low\": [0.86, 0.66, 1.04], \"breadth_mid\": [0.23, 0.08, 0.4], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.08, -0.18, 0.34], \"dispersion_low\": [0.14, 0.05, 0.23], \"dispersion_mid\": [0.24, 0.11, 0.38], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.0, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.5], \"excess_gross_sharpe\": [1.2, 0.5, 1.9], \"excess_max_dd\": [0.15, 0.1, 0.3], \"excess_sharpe\": [1.1, 0.4, 1.9], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [24.0, 20.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.57], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, 0.01, 0.13], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.97, 1.0], \"turnover\": [23.13, 20.18, 25.79], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.05, 0.05, 0.2], \"volatility_high\": [0.13, -0.03, 0.34], \"volatility_low\": [0.19, 0.03, 0.38], \"volatility_mid\": [0.15, -0.02, 0.29], \"volatility_rank\": [0.28, 0.26, 0.32]}, \"prediction_hit\": false}}]}"
          }
        ]
      }
    },
    {
      "operation": "selection_decision",
      "text": "All 18 V1 attempts consumed; 17 accepted, 16 new accepted mechanisms plus inherited parent. Deduplicated exact signal_code + construction before selection: 17 distinct accepted definitions. Sort public excess_cagr_band[0] descending, excess_sharpe[0] descending, definition_digest ascending, trial_id ascending. Server provides no definition digest, so proposer digest is SHA-256 of ASCII compact recursively key-sorted JSON of {construction,signal_code}; full four-field payload digest separately retained. SHA-256 tested against standard abc vector. This digest tie-break is explicit/advisory; central owner can independently recompute. V2 candidates preserve all four original fields byte-for-byte. Parent may be absent if below deterministic cutoff; do not override ranking.",
      "ranking": [
        {
          "rank": 1,
          "id": "N15",
          "trial_id": "bcba1b176e164684980551c3244393ba",
          "definition_digest": "aee694c570255c0373ccd7bfaa85158619bb6b36c5df0afd35ec0b99d9331d19",
          "excess_cagr_band": [
            0.15,
            0.2,
            0.05,
            0.3
          ],
          "excess_sharpe": [
            1.2,
            0.5,
            1.9
          ],
          "prediction_hit": false
        },
        {
          "rank": 2,
          "id": "N16",
          "trial_id": "5d77fb6aaf1845fd882c8fbb0c498f6e",
          "definition_digest": "6fa2bbff4738a9fcced4ecd97af0f16277e38c4f26bd619a5b288123edea9907",
          "excess_cagr_band": [
            0.15,
            0.2,
            0,
            0.3
          ],
          "excess_sharpe": [
            1.1,
            0.4,
            1.9
          ],
          "prediction_hit": false
        },
        {
          "rank": 3,
          "id": "N08",
          "trial_id": "705d1293f1b74c509011942af5df2493",
          "definition_digest": "f37da5db15c2ab459a2503cd08b573febf51f9b732eba9a56f8ee78827a2f94c",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.3
          ],
          "excess_sharpe": [
            1.1,
            0.4,
            1.9
          ],
          "prediction_hit": false
        },
        {
          "rank": 4,
          "id": "N11",
          "trial_id": "f7bb61809e4c424093e22c577dd0623b",
          "definition_digest": "20716c2afbaedf1f21130337c4d405862625cddc2bb953691544348740b01aa7",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_sharpe": [
            1,
            0.3,
            1.6
          ],
          "prediction_hit": true
        },
        {
          "rank": 5,
          "id": "N10",
          "trial_id": "33463dbba54244ce925b446a6284aaa1",
          "definition_digest": "2a43d416e56f77fb7b307ed684c9723a64d7c1763e060ca51da519f30ff4ac1c",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.3
          ],
          "excess_sharpe": [
            1,
            0.3,
            1.6
          ],
          "prediction_hit": true
        },
        {
          "rank": 6,
          "id": "P00",
          "trial_id": "b4220241027f4db48c5c4dfb32f05788",
          "definition_digest": "462d2bb789f5ae6fd19ef3e84d76392c5fb624c53ef94d60da8032accc55e405",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_sharpe": [
            1,
            0.3,
            1.7
          ],
          "prediction_hit": false
        },
        {
          "rank": 7,
          "id": "N14",
          "trial_id": "b76158adcdea4fd0b9eaf09723313a84",
          "definition_digest": "e3eae73cfb507c47cc3144e022945a828fb175c98e1182ad094e9ccf95b70656",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_sharpe": [
            1,
            0.2,
            1.7
          ],
          "prediction_hit": true
        },
        {
          "rank": 8,
          "id": "N09r",
          "trial_id": "63535157ec684e18ad95c300145b9d90",
          "definition_digest": "ecd6e469e0406fcdb18bbe4f4aaa666e00a969c1407e5fd1413255543e3af1f6",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_sharpe": [
            1,
            0.3,
            1.6
          ],
          "prediction_hit": true
        },
        {
          "rank": 9,
          "id": "N07",
          "trial_id": "9b62018547e44e2e9cc183c2f86ee26b",
          "definition_digest": "ece9cb1631a7b77da54249fea211011e57579ed98f7e3ec90b4132fecf61f8eb",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_sharpe": [
            1,
            0.4,
            1.5
          ],
          "prediction_hit": false
        },
        {
          "rank": 10,
          "id": "N04",
          "trial_id": "39f396aa54ea437794c99f5d36ece0b8",
          "definition_digest": "07337b6f3ad49ab4e099d3998313a541d2e8ce0ecf6447489e7f25e62f9ee7e5",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_sharpe": [
            0.9,
            0.2,
            1.5
          ],
          "prediction_hit": true
        },
        {
          "rank": 11,
          "id": "N02",
          "trial_id": "c0d1d30dec4e4b77ad7739899209b2b6",
          "definition_digest": "5a9c1ea15d1795e182cbfa266e3946ab911847068ab54c209149c7bce8732e17",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_sharpe": [
            0.9,
            0.2,
            1.5
          ],
          "prediction_hit": true
        },
        {
          "rank": 12,
          "id": "N13",
          "trial_id": "6add63a1360041a9bd935330c599ce4b",
          "definition_digest": "674c24d1aa401253f3ed9ee4356c084b3eef1301f76a72e3949bc96bb005e6ee",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_sharpe": [
            0.9,
            0.2,
            1.6
          ],
          "prediction_hit": false
        },
        {
          "rank": 13,
          "id": "N01",
          "trial_id": "b55d61d4b5824f5897a2ff0a56cbe896",
          "definition_digest": "699e92f069d3cce1fb45df4aae9189d813d69c5d6392a09244d4d53485395418",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_sharpe": [
            0.9,
            0.2,
            1.7
          ],
          "prediction_hit": false
        },
        {
          "rank": 14,
          "id": "N12",
          "trial_id": "85cfff5502ce4521b6587457f3345817",
          "definition_digest": "aa02bbf08dbc5cdfc90517ad16ef607168ecea22a84ba816e6bea2a0aa7fd497",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.3
          ],
          "excess_sharpe": [
            0.9,
            0.4,
            1.7
          ],
          "prediction_hit": false
        },
        {
          "rank": 15,
          "id": "N03",
          "trial_id": "2e0aff03f50a4a438b233cfb8e5d32cd",
          "definition_digest": "03d52eddd4f033515591cd5665b29470b5d4a4d3dc85a6137caee6579bb98156",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_sharpe": [
            0.8,
            0.3,
            1.6
          ],
          "prediction_hit": false
        },
        {
          "rank": 16,
          "id": "N06",
          "trial_id": "f1f7c69dfc674cabbd4f05e6b7ea63ce",
          "definition_digest": "ca3ea0f9c9dd183a17a78d9623c6bbf8b1ea9a02b594a0e432b72f9b82eb3c09",
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_sharpe": [
            0.8,
            0.1,
            1.4
          ],
          "prediction_hit": false
        },
        {
          "rank": 17,
          "id": "N05",
          "trial_id": "042750f3f2534a458112e64db9236171",
          "definition_digest": "26f2f7452b7d1802a01f52cd6e802327e3032ebae8e00b0ca5b37e8eeffeaf76",
          "excess_cagr_band": [
            0.05,
            0.1,
            -0.05,
            0.25
          ],
          "excess_sharpe": [
            0.6,
            -0.1,
            1.4
          ],
          "prediction_hit": false
        }
      ],
      "selected": [
        "N15",
        "N16",
        "N08",
        "N11",
        "N10",
        "P00"
      ]
    },
    {
      "operation": "oracle_budget_status",
      "request": {
        "campaign_id": "r107a-aer17-selection"
      },
      "response": {
        "content": [
          {
            "type": "text",
            "text": "{\"remaining\": {\"V1\": 0, \"V2\": 6}, \"C5\": 613, \"V0\": \"unlimited\"}"
          }
        ]
      }
    },
    {
      "operation": "oracle_submit_wave",
      "labels": [
        "N15",
        "N16",
        "N08"
      ],
      "source_v1_trials": [
        "bcba1b176e164684980551c3244393ba",
        "5d77fb6aaf1845fd882c8fbb0c498f6e",
        "705d1293f1b74c509011942af5df2493"
      ],
      "exact_payload_reuse": true,
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "vault": "V2",
        "submissions": [
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW relative daily participation: replace parent mean vol-scaled return with 20-step mean centered cross-sectional single-step return rank. This measures repeated outperformance of peers, including days of negative absolute movement, rather than N08's absolute positive frequency or the parent magnitude mean. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; comparison with N08 distinguishes relative from absolute participation.",
            "regime_prediction": "dispersion:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW consecutive positive support: replace parent mean vol-scaled return with 20-step frequency of two consecutive positive vol-scaled observations. Unlike N08 marginal positive frequency, temporal adjacency distinguishes sustained runs from alternating transient moves. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; failure to improve on N08 rejects added value of adjacency.",
            "regime_prediction": "breadth:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(where(s > 0.0,where(shift(s,1) > 0.0,1.0,0.0),0.0),20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW participation consistency: replace parent mean vol-scaled return term with the 20-step fraction of positive vol-scaled returns, retaining current 20/60 ranks and risk terms. Frequent positive participation should distinguish persistent leaders from isolated large moves without smoothing current rank levels. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates.",
            "regime_prediction": "breadth:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(where(s > 0.0,1.0,0.0),20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          }
        ]
      },
      "status": "returned",
      "response": {
        "content": [
          {
            "type": "text",
            "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"7152c8c22a204ae7ada2ea21e3caf580\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 1, \"trial_id\": \"d47e587828af44b9a385c1408903f7e3\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 2, \"trial_id\": \"03b2a569fe034243837c2e362369dfee\", \"feedback\": {\"threshold\": \"pass\"}}]}"
          }
        ]
      }
    },
    {
      "operation": "decision",
      "text": "V2 first three exact definitions returned threshold pass only, no numeric metric disclosure. Remaining three finalists were frozen before this feedback; no reselection."
    },
    {
      "operation": "oracle_submit_wave",
      "labels": [
        "N11",
        "N10",
        "P00"
      ],
      "source_v1_trials": [
        "f7bb61809e4c424093e22c577dd0623b",
        "33463dbba54244ce925b446a6284aaa1",
        "b4220241027f4db48c5c4dfb32f05788"
      ],
      "exact_payload_reuse": true,
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "vault": "V2",
        "submissions": [
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW impulse-robust leadership support: replace parent mean vol-scaled return with 20-step mean of individual observations clipped to [-1,1]. This directly limits isolated positive and negative impulses, unlike N08's sign frequency and N10's magnitude ratio. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates; N08 comparison asks whether bounded magnitude beats sign-only support.",
            "regime_prediction": "volatility:low>high",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(minimum(maximum(s,-1.0),1.0),20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "NEW positive-negative participation balance: replace parent's mean vol-scaled return with its 20-step signed sum divided by absolute movement, stabilized by 0.05. Unlike N08 positive-frequency counting, magnitude of adverse participation now offsets positive support. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge does not exceed parent or excess_sharpe deteriorates; comparison to N08 tests whether magnitude balance adds value.",
            "regime_prediction": "volatility:low>high",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,20) / (rolling_mean(abs(s),20) + 0.05)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          },
          {
            "construction": {
              "top_k": 2,
              "volatility_target": 0.95,
              "weight_cap": 0.5,
              "rebalance_step": 10,
              "mode": "long_only",
              "cash_gate": "off"
            },
            "hypothesis": "INHERITED/CONTROL, not a new discovery. Exact mathematical parent and fixed construction/switch; safe formula unchanged. This matched control measures the inherited offense baseline. The inherited advantage is falsified in this vault if public excess_cagr_band is nonpositive or excess_sharpe is nonpositive. No new mechanism claimed.",
            "regime_prediction": "breadth:high>low",
            "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(s,10)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
          }
        ]
      },
      "status": "returned",
      "response": {
        "content": [
          {
            "type": "text",
            "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"b80538af17c74ccf8e891e5701a1081f\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 1, \"trial_id\": \"8f8293f971314d2cad0d6c085d5a38a7\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 2, \"trial_id\": \"9b75811cd573433fb8258ce63c240409\", \"feedback\": {\"threshold\": \"pass\"}}]}"
          }
        ]
      }
    },
    {
      "operation": "oracle_get_feedback",
      "label": "N15",
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "trial_id": "7152c8c22a204ae7ada2ea21e3caf580"
      },
      "response": {
        "status": "fulfilled",
        "value": {
          "content": [
            {
              "type": "text",
              "text": "{\"threshold\": \"pass\"}"
            }
          ]
        }
      }
    },
    {
      "operation": "oracle_get_feedback",
      "label": "N16",
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "trial_id": "d47e587828af44b9a385c1408903f7e3"
      },
      "response": {
        "status": "fulfilled",
        "value": {
          "content": [
            {
              "type": "text",
              "text": "{\"threshold\": \"pass\"}"
            }
          ]
        }
      }
    },
    {
      "operation": "oracle_get_feedback",
      "label": "N08",
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "trial_id": "03b2a569fe034243837c2e362369dfee"
      },
      "response": {
        "status": "fulfilled",
        "value": {
          "content": [
            {
              "type": "text",
              "text": "{\"threshold\": \"pass\"}"
            }
          ]
        }
      }
    },
    {
      "operation": "oracle_get_feedback",
      "label": "N11",
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "trial_id": "b80538af17c74ccf8e891e5701a1081f"
      },
      "response": {
        "status": "fulfilled",
        "value": {
          "content": [
            {
              "type": "text",
              "text": "{\"threshold\": \"pass\"}"
            }
          ]
        }
      }
    },
    {
      "operation": "oracle_get_feedback",
      "label": "N10",
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "trial_id": "8f8293f971314d2cad0d6c085d5a38a7"
      },
      "response": {
        "status": "fulfilled",
        "value": {
          "content": [
            {
              "type": "text",
              "text": "{\"threshold\": \"pass\"}"
            }
          ]
        }
      }
    },
    {
      "operation": "oracle_get_feedback",
      "label": "P00",
      "request": {
        "campaign_id": "r107a-aer17-selection",
        "trial_id": "9b75811cd573433fb8258ce63c240409"
      },
      "response": {
        "status": "fulfilled",
        "value": {
          "content": [
            {
              "type": "text",
              "text": "{\"threshold\": \"pass\"}"
            }
          ]
        }
      }
    },
    {
      "operation": "oracle_budget_status",
      "request": {
        "campaign_id": "r107a-aer17-selection"
      },
      "response": {
        "content": [
          {
            "type": "text",
            "text": "{\"remaining\": {\"V1\": 0, \"V2\": 0}, \"C5\": 619, \"V0\": \"unlimited\"}"
          }
        ]
      }
    },
    {
      "operation": "closeout",
      "summary": {
        "completed": true,
        "scope": "Relative asset selection only; strictly blind.",
        "v1_attempts": 18,
        "v1_accepted": 17,
        "v1_new_accepted": 16,
        "v1_inherited_controls": 1,
        "v1_invalid": 1,
        "v2_attempts": 6,
        "v2_distinct_definitions": 6,
        "v2_threshold_pass": 6,
        "remaining": {
          "V1": 0,
          "V2": 0
        },
        "C5_start": 595,
        "C5_final": 619,
        "C5_reset": false,
        "finalists": [
          {
            "id": "N15",
            "v1_trial_id": "bcba1b176e164684980551c3244393ba",
            "v2_trial_id": "7152c8c22a204ae7ada2ea21e3caf580",
            "definition_digest": "aee694c570255c0373ccd7bfaa85158619bb6b36c5df0afd35ec0b99d9331d19",
            "payload_digest": "94206e43e882aa2400abcd22518ffeef8ef5e1a9a8b57e25b2aaec6aeff94b35",
            "v2_feedback": {
              "threshold": "pass"
            }
          },
          {
            "id": "N16",
            "v1_trial_id": "5d77fb6aaf1845fd882c8fbb0c498f6e",
            "v2_trial_id": "d47e587828af44b9a385c1408903f7e3",
            "definition_digest": "6fa2bbff4738a9fcced4ecd97af0f16277e38c4f26bd619a5b288123edea9907",
            "payload_digest": "6831c3ad0a24b9bba15840f850fd67ba18e333f3fba9adde437c46cb95d524a5",
            "v2_feedback": {
              "threshold": "pass"
            }
          },
          {
            "id": "N08",
            "v1_trial_id": "705d1293f1b74c509011942af5df2493",
            "v2_trial_id": "03b2a569fe034243837c2e362369dfee",
            "definition_digest": "f37da5db15c2ab459a2503cd08b573febf51f9b732eba9a56f8ee78827a2f94c",
            "payload_digest": "55d2bb4202dc6a1e1c0f2be0d2512577b21b125edac04d16af3019021c72c27e",
            "v2_feedback": {
              "threshold": "pass"
            }
          },
          {
            "id": "N11",
            "v1_trial_id": "f7bb61809e4c424093e22c577dd0623b",
            "v2_trial_id": "b80538af17c74ccf8e891e5701a1081f",
            "definition_digest": "20716c2afbaedf1f21130337c4d405862625cddc2bb953691544348740b01aa7",
            "payload_digest": "28714b91fa3c5d8e05a52357b5308f07e184e5de8dc77796e75cbd91ab960b05",
            "v2_feedback": {
              "threshold": "pass"
            }
          },
          {
            "id": "N10",
            "v1_trial_id": "33463dbba54244ce925b446a6284aaa1",
            "v2_trial_id": "8f8293f971314d2cad0d6c085d5a38a7",
            "definition_digest": "2a43d416e56f77fb7b307ed684c9723a64d7c1763e060ca51da519f30ff4ac1c",
            "payload_digest": "c558fc64a1669857a246d14bae95b38bc2489dce1893e37f0cf8d40d6dbc2550",
            "v2_feedback": {
              "threshold": "pass"
            }
          },
          {
            "id": "P00",
            "v1_trial_id": "b4220241027f4db48c5c4dfb32f05788",
            "v2_trial_id": "9b75811cd573433fb8258ce63c240409",
            "definition_digest": "462d2bb789f5ae6fd19ef3e84d76392c5fb624c53ef94d60da8032accc55e405",
            "payload_digest": "50213f77685f5a21c14ef1c6ad78df88bd15118d67966b5522b4de726fe89168",
            "v2_feedback": {
              "threshold": "pass"
            }
          }
        ],
        "limits": [
          "V2 public feedback exposes threshold only; no numerical comparative claims are possible.",
          "No V3 accessed; no market identity, absolute-return, date, ticker or hidden-data inference.",
          "No repository/history/DB/environment reads, shell calls, other blind server, subagents or commits.",
          "One invalid request retained; suspected std incompatibility is not established by the server.",
          "Digest tie-break is proposer-computed and explicit, not server-issued; central selection remains authoritative."
        ]
      },
      "checks": {
        "construction_identical_all_attempts": true,
        "safe_formula_and_nested_switch_identical_all_attempts": true,
        "v2_payloads_exactly_reused": true,
        "accepted_v1_definition_digests_unique": 17,
        "v2_dedup_before_submission": true,
        "all_public_feedback_retained": true
      }
    }
  ],
  "scope": "Strictly blind relative asset selection; no repository, history, DB, environment, identity, or external source access."
}
```

