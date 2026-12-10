# r106b-main-compression-cash blind proposer log

The campaign starts with 18 V1 and 6 V2 slots and reports C5 = 534. The oracle advertises a long-only construction with top_k 5, 8, or 10, caps 0.20 or 0.35, volatility targets 0.5 or 1, rebalance steps 5 or 10, and cash gates off or positive_score. V1 ranks by the lower edge of the reported excess CAGR band, then by excess Sharpe. Cost, delay, and exact V2 pass are qualification evidence for this research screen. Excess CAGR bands are relative to Base. The positive_score gate keeps only strictly positive scores and leaves unused seats in cash at the original top_k denominator. A score of −999.0 is the missing-value sentinel.

Construction tuples below follow `(top_k, weight_cap, volatility_target, rebalance_step, mode, cash_gate)`. All submissions specify all six keys explicitly. Hypothesis and regime prediction are the literal submission strings.

## V1 wave 1 plan and specifications

The first wave tests four event definitions across range compression, trend transition, relative leadership changes, and confirmation across several sessions. The first two submissions hold the score and construction fixed except for the gate so they test the effect of score-zero exposure timing directly. Volume and amount ratio inputs are cross-sectional ranks with a midpoint of 0.5. Lagged range and volatility terms measure compression before the trigger.

### 1. Coil release with cash gate off

Construction `(8, 0.35, 1, 5, long_only, off)`

Hypothesis `An unusually quiet recent range and volatility profile precedes stronger entries when current return, amount and cluster-relative ranks jointly improve the release score.`

Regime prediction `dispersion:high>low`

```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    score = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    return fillna(score, -999.0)
```

### 2. Coil release with positive-score cash gate

Construction `(8, 0.35, 1, 5, long_only, positive_score)`

Hypothesis and regime prediction identical to specification 1. Signal code identical to specification 1.

### 3. Twenty-session rank transition

Construction `(8, 0.35, 1, 5, long_only, positive_score)`

Hypothesis `A rising 20-session return rank after a compressed range identifies transition into leadership when supported by current volume and a constructive longer-horizon rank.`

Regime prediction `breadth:high>low`

```python
def f(X):
    medium = X['return_20_rank']
    lift = medium - shift(rolling_mean(medium, 5), 2)
    trend = 0.6 * (medium - 0.50) + 0.4 * (X['return_60_rank'] - 0.45)
    confirm = 0.65 * (X['vol_ratio_5_20'] - 0.50) + 0.35 * (0.53 - shift(rolling_mean(X['intraday_range_rank'], 5), 1))
    score = minimum(lift + 0.35 * trend, confirm + 0.35 * lift)
    return fillna(score, -999.0)
```

### 4. Cluster-relative acceleration and range expansion

Construction `(5, 0.35, 1, 5, long_only, positive_score)`

Hypothesis `A sudden increase in cluster-relative rank after a quiet stretch gains predictive value when range expands upward and trading amount confirms the move.`

Regime prediction `dispersion:high>low`

```python
def f(X):
    relative = X['cluster_rel_return_rank']
    jump = relative - shift(rolling_mean(relative, 5), 1)
    prior_range = shift(rolling_mean(X['intraday_range_rank'], 5), 1)
    expansion = X['intraday_range_rank'] - prior_range
    release = 0.45 * (X['return_rank'] - 0.52) + 0.35 * (X['amount_ratio_5_20'] - 0.50) + 0.20 * expansion
    early = 0.60 * jump + 0.40 * (0.52 - prior_range)
    score = minimum(early + 0.25 * release, release + 0.25 * early)
    return fillna(score, -999.0)
```

### 5. Multi-session confirmation with positive signed return

Construction `(10, 0.20, 1, 5, long_only, positive_score)`

Hypothesis `A compressed setup that sustains elevated return and participation ranks for several sessions has more durable follow-through when the current volatility-scaled return remains positive.`

Regime prediction `volatility:low>high`

```python
def f(X):
    prior_range = shift(rolling_mean(X['intraday_range_rank'], 8), 3)
    impulse = rolling_mean(X['return_rank'], 3) - 0.52
    volume = rolling_mean(X['vol_ratio_5_20'], 3) - 0.50
    signed = X['vol_scaled_return']
    confirm = 0.50 * impulse + 0.30 * volume + 0.20 * (X['return_20_rank'] - 0.50)
    score = minimum(confirm + 0.45 * (0.50 - prior_range), 0.10 * signed)
    return fillna(score, -999.0)
```

## V1 wave 1 feedback

Arrays preserve the oracle's quantized values. The CAGR lower edge is the lowest value of the supplied band tuple. The Sharpe, cost, and delay cells use the reported three-element arrays.

| Spec | V1 trial ID | Excess CAGR band | Excess Sharpe | 2× cost delta | +1 day delay delta | Prediction hit |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `7f9907babb394abe825a40d69e03910b` | [-0.20, -0.15, -0.30, -0.05] | [-0.8, -1.4, -0.3] | [-0.17, -0.23, -0.12] | [0.02, -0.05, 0.08] | true |
| 2 | `064e2761cb29403ea42f58454613ed0a` | [-0.20, -0.15, -0.30, 0] | [-0.8, -1.5, 0] | [-0.17, -0.21, -0.12] | [0.02, -0.03, 0.07] | true |
| 3 | `a5806d88b3a148e29cf3835174ec4a92` | [-0.25, -0.20, -0.40, -0.05] | [-1.1, -2.2, -0.2] | [-0.09, -0.19, 0.01] | [-0.02, -0.10, 0.07] | true |
| 4 | `fba28f04e68344ab829c73c76745d6f5` | [-0.15, -0.10, -0.30, 0.05] | [-0.6, -1.4, 0.2] | [-0.20, -0.24, -0.16] | [-0.05, -0.15, 0.08] | true |
| 5 | `cd1b92665b97437ead2c2f946b0d3aad` | [-0.25, -0.20, -0.40, -0.10] | [-1.4, -2.4, -0.7] | [-0.07, -0.15, 0.03] | [-0.02, -0.11, 0.05] | false |

Point turnover was 80.1, 80.1, 77.12, 84.21, and 66.01. All five trials had point holding p50 of 3 and point excess drawdown duration fraction of 0.9. The paired coil scores tied on the CAGR lower edge and point excess Sharpe. The cluster jump led on the secondary objective and had the weakest cost and delay point deltas. The coil score retained the highest point IC at 20 sessions, 0.07 for both gates. The multi-session signed-return formulation missed its low-volatility prediction. All submissions returned feedback.

### Feature interpretation corrected after wave 1

The frozen semantics identify `vol_ratio_5_20` as the cross-sectional rank of the short-window to longer-window return-volatility ratio. The rank of short-window to longer-window traded amount is `amount_ratio_5_20`. Both ranks lie in [0, 1]. The exact hypotheses of specifications 3 and 5 use trading-volume wording for the volatility-ratio term. Their feedback therefore tests volatility expansion in that term. The code and submitted hypothesis are preserved above.

## V1 wave 2 plan and specifications

This wave tests cadence on the strongest rank-IC score and follows with a construction-only volatility target comparison. Two new scores test whether multi-session traded-amount participation or a medium-rank transition survives the slower execution schedule. The breadth overlay tests whether allowing entries only with above-normal breadth improves the coil score's downside. Wave 1 showed more favorable high-breadth point readings across all five submissions.

### 6. Coil release with slower rebalancing

Construction `(8, 0.35, 1, 10, long_only, positive_score)`

Signal code, hypothesis and regime prediction identical to specification 2.

### 7. Coil release with lower volatility target

Construction `(8, 0.35, 0.5, 10, long_only, positive_score)`

Signal code, hypothesis and regime prediction identical to specification 2.

### 8. Persistent amount-confirmed release from volatility contraction

Construction `(8, 0.35, 1, 10, long_only, positive_score)`

Hypothesis `A quiet range and contracted relative return volatility followed by sustained traded-amount confirmation and cluster-relative acceleration support a breakout beyond its first session.`

Regime prediction `dispersion:high>low`

```python
def f(X):
    relative = X['cluster_rel_return_rank']
    recent = rolling_mean(relative, 3)
    advance = recent - shift(rolling_mean(relative, 6), 3)
    range_quiet = 0.52 - shift(rolling_mean(X['intraday_range_rank'], 6), 3)
    volatility_quiet = 0.52 - shift(rolling_mean(X['vol_ratio_5_20'], 6), 3)
    setup = 0.60 * range_quiet + 0.40 * volatility_quiet
    participation = rolling_mean(X['amount_ratio_5_20'], 3) - 0.52
    impulse = rolling_mean(X['return_rank'], 3) - 0.52
    release = 0.40 * advance + 0.35 * participation + 0.25 * impulse
    score = minimum(setup + 0.60 * release, release + 0.25 * setup)
    return fillna(score, -999.0)
```

### 9. Coil release with a breadth gate

Construction `(8, 0.35, 1, 10, long_only, positive_score)`

Hypothesis `Requiring above-normal market breadth concentrates amount-confirmed releases from quiet ranges in conditions supportive of follow-through.`

Regime prediction `breadth:high>low`

```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    score = where(X['breadth_percentile'] > 0.58, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 10. Early medium-rank crossover with conviction

Construction `(5, 0.35, 1, 10, long_only, positive_score)`

Hypothesis `An improving medium-horizon rank approaching leadership after a compressed range persists when recent traded amount and cluster-relative strength confirm the change.`

Regime prediction `breadth:high>low`

```python
def f(X):
    medium = X['return_20_rank']
    prior = shift(rolling_mean(medium, 5), 5)
    transition = minimum(medium - 0.50, 0.60 - prior) + 0.55 * (medium - prior)
    compression = 0.50 - shift(rolling_mean(X['intraday_range_rank'], 7), 3)
    amount = rolling_mean(X['amount_ratio_5_20'], 3) - 0.52
    relative = rolling_mean(X['cluster_rel_return_rank'], 3) - 0.50
    confirmation = 0.45 * amount + 0.30 * relative + 0.25 * compression
    score = minimum(transition, confirmation + 0.20 * transition)
    return fillna(score, -999.0)
```

## V1 wave 2 feedback

| Spec | V1 trial ID | Excess CAGR band | Excess Sharpe | 2× cost delta | +1 day delay delta | Prediction hit |
| --- | --- | --- | --- | --- | --- | --- |
| 6 | `e21ef0ca75cb4c0c926142289824b3cc` | [0, 0.05, -0.15, 0.20] | [0.2, -0.6, 1] | [-0.12, -0.13, -0.11] | [0, -0.06, 0.04] | true |
| 7 | `fcead6631341445e84d58a3e5eaa3e16` | [0, 0.05, -0.15, 0.20] | [0.2, -0.5, 1] | [-0.12, -0.13, -0.11] | [0, -0.05, 0.05] | true |
| 8 | `760120ba285c4f36a932b0aecb263e92` | [-0.05, 0, -0.20, 0.15] | [0, -0.8, 0.8] | [-0.12, -0.15, -0.09] | [0.06, -0.03, 0.14] | true |
| 9 | `61d609ef4a88477fb4c286c3ccac0976` | [0.05, 0.10, -0.10, 0.30] | [0.6, -0.3, 1.5] | [-0.05, -0.06, -0.04] | [-0.01, -0.06, 0.03] | false |
| 10 | `9255f9084a5347db8d17621e40eef1a8` | [-0.15, -0.10, -0.30, 0.10] | [-0.3, -1.1, 0.5] | [-0.12, -0.16, -0.08] | [0, -0.08, 0.09] | true |

Point turnover was 45.62, 45.53, 38.6, 22.06, and 43.69, with point holding p50 of 6 for all five. Changing the coil from step 5 to 10 improved its CAGR lower edge from -0.30 to -0.15 and lowered point turnover from 80.1 to 45.62. Lowering the volatility target yielded the same quantized objective and double-cost tuples. The breadth gate raised the leading lower edge to -0.10 and improved the point cost delta to -0.05. Its excess breadth-regime prediction missed: breadth-high and breadth-low point readings were -0.57 and 0.83. Its dispersion-high and dispersion-low point readings were 0.51 and -0.28. The persistent amount-confirmation signal had the best point delay delta of the wave, 0.06, with a lower CAGR edge of -0.20. All submissions returned feedback.

## V1 wave 3 plan and specifications

Keep step 10 and test five specifications that control entry timing. Specifications 11 and 12 retain the original event and change the market support rule. The first raises the breadth requirement and the second allows dispersion to contribute independently to the support score. Their dispersion predictions concern cross-sectional separability of releases. The other three scores test joint range and participation confirmation at setup, confirmation after the initial impulse, and a turn in relative return volatility.

### 11. Coil release with stronger breadth support

Construction `(8, 0.35, 1, 10, long_only, positive_score)`

Hypothesis `A higher breadth threshold reduces exposure to weakly supported coil releases while the surviving amount-confirmed releases benefit from wider cross-sectional dispersion.`

Regime prediction `dispersion:high>low`

```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    score = where(X['breadth_percentile'] > 0.72, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 12. Coil release with joint breadth and dispersion support

Construction `(8, 0.35, 1, 10, long_only, positive_score)`

Hypothesis `The combination of broad participation and widely differentiated returns identifies supportive conditions for selecting amount-confirmed coil releases.`

Regime prediction `dispersion:high>low`

```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    support = 0.65 * X['breadth_percentile'] + 0.35 * X['dispersion_percentile']
    score = where(support > 0.60, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 13. Joint compression, amount surge and positive impulse

Construction `(5, 0.20, 1, 10, long_only, positive_score)`

Hypothesis `Selectivity on independently positive compression, traded-amount surge and upward impulse margins improves the quality of narrow breakout entries.`

Regime prediction `dispersion:high>low`

```python
def f(X):
    tight = 0.50 - shift(rolling_mean(X['intraday_range_rank'], 8), 1)
    calm = 0.43 - shift(rolling_mean(X['volatility_rank'], 8), 1)
    compression = 0.6 * tight + 0.4 * calm
    amount = X['amount_ratio_5_20'] - 0.63
    relative = X['cluster_rel_return_rank']
    impulse = 0.55 * (X['return_rank'] - 0.57) + 0.45 * (relative - shift(rolling_mean(relative, 4), 1))
    event = minimum(compression, minimum(amount, impulse))
    score = where(X['vol_scaled_return'] > 0.0, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 14. Follow-through after a completed impulse

Construction `(8, 0.35, 1, 10, long_only, positive_score)`

Hypothesis `A completed amount-confirmed impulse from a narrow range remains actionable when relative strength and recent traded-amount participation survive the confirmation interval.`

Regime prediction `dispersion:high>low`

```python
def f(X):
    prior_range = shift(rolling_mean(X['intraday_range_rank'], 7), 4)
    prior_volatility = shift(rolling_mean(X['volatility_rank'], 7), 4)
    quiet = 0.65 * (0.53 - prior_range) + 0.35 * (0.53 - prior_volatility)
    amount = X['amount_ratio_5_20']
    impulse = 0.55 * (shift(rolling_mean(X['return_rank'], 2), 1) - 0.53) + 0.45 * (shift(rolling_mean(amount, 2), 1) - 0.52)
    relative = X['cluster_rel_return_rank']
    follow = 0.65 * (rolling_mean(relative, 2) - shift(rolling_mean(relative, 6), 3)) + 0.35 * (rolling_mean(amount, 2) - 0.51)
    score = minimum(quiet + 0.50 * impulse, minimum(impulse + 0.30 * follow, follow + 0.30 * quiet))
    return fillna(score, -999.0)
```

### 15. Sustained turn in relative return volatility

Construction `(8, 0.35, 1, 10, long_only, positive_score)`

Hypothesis `An upswing in the relative return-volatility rank after a quiet setup marks a transition when positive returns and elevated traded-amount ranks confirm an upward release.`

Regime prediction `volatility:high>low`

```python
def f(X):
    volatility = X['vol_ratio_5_20']
    prior = shift(rolling_mean(volatility, 5), 3)
    range_quiet = 0.53 - shift(rolling_mean(X['intraday_range_rank'], 5), 3)
    transition = 0.45 * (rolling_mean(volatility, 3) - prior) + 0.30 * (0.50 - prior) + 0.25 * range_quiet
    confirm = 0.45 * (rolling_mean(X['amount_ratio_5_20'], 3) - 0.52) + 0.35 * (rolling_mean(X['return_rank'], 3) - 0.52) + 0.20 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(transition, confirm)
    score = where(X['breadth_percentile'] > 0.52, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

## V1 wave 3 feedback

| Spec | V1 trial ID | Excess CAGR band | Excess Sharpe | 2× cost delta | +1 day delay delta | Prediction hit |
| --- | --- | --- | --- | --- | --- | --- |
| 11 | `a73a964d830141c98e81a97196c3a1e4` | [0.15, 0.20, 0, 0.30] | [0.9, 0.3, 1.6] | [-0.03, -0.04, -0.03] | [-0.01, -0.06, 0.03] | true |
| 12 | `1e1f92d445da47ecad08f1e43059c6b7` | [0.10, 0.15, 0, 0.35] | [0.7, 0.2, 1.7] | [-0.05, -0.06, -0.04] | [-0.01, -0.06, 0.04] | true |
| 13 | `d868fbc80821467091a8e0fbc3131598` | [-0.05, 0, -0.20, 0.15] | [-0.1, -0.7, 0.6] | [-0.11, -0.12, -0.10] | [-0.01, -0.08, 0.06] | true |
| 14 | `66a569f45a4441f3a05f808d3290ffa8` | [0, 0.05, -0.15, 0.20] | [0.2, -0.6, 1] | [-0.11, -0.13, -0.10] | [0.03, -0.05, 0.11] | true |
| 15 | `7c0ff038ad8448b6857ec12c1b1e13db` | [0.05, 0.10, -0.10, 0.25] | [0.4, -0.4, 1.2] | [-0.06, -0.07, -0.05] | [-0.01, -0.07, 0.05] | true |

Point turnover was 14.1, 20.48, 45.32, 44.37, and 25.16, with point holding p50 of 6 in all five. Specifications 11 and 12 tied on the CAGR lower edge of 0. Specification 11 led on excess Sharpe and had a smaller cost penalty. Its high- and low-dispersion point readings were 0.65 and -0.33. Its high- and low-breadth point readings were -0.91 and 1.3, which describe regime excess returns against the independent Base. The completed-impulse signal improved the delay point delta to 0.03 at a lower CAGR edge of -0.15. The joint confirmation rule in specification 13 produced the weakest lower edge in the wave despite separate compression and amount checks. All submissions returned feedback.

## V1 wave 4 plan and specifications

The final three V1 slots test how much of the leading result survives alternative event selection. The first retains the coil event and raises the breadth entry threshold, which is expected to reduce turnover and double-cost sensitivity. The second requires sustained breadth to reduce single-session regime switches. The third requires alignment between short-horizon compression release and improving medium-horizon rank, then requires broad market support. The strongest new candidates still need exact V2 replays under the selection rule.

### 16. Coil release in the upper breadth range

Construction `(8, 0.35, 1, 10, long_only, positive_score)`

Hypothesis `Confining amount-confirmed coil releases to the upper range of past-state breadth reduces costly exposure changes and retains dispersion-sensitive follow-through.`

Regime prediction `dispersion:high>low`

```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    score = where(X['breadth_percentile'] > 0.82, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 17. Coil release with sustained breadth

Construction `(8, 0.35, 1, 10, long_only, positive_score)`

Hypothesis `Sustained above-normal breadth reduces sensitivity to one-session breadth spikes while preserving dispersion-sensitive selection of amount-confirmed coil releases.`

Regime prediction `dispersion:high>low`

```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.45 * (X['return_rank'] - 0.53) + 0.30 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    breadth = X['breadth_percentile']
    support = 0.40 * breadth + 0.60 * rolling_mean(breadth, 4)
    score = where(support > 0.72, event, -0.10 - abs(event))
    return fillna(score, -999.0)
```

### 18. Broad-market coil release with trend confirmation

Construction `(8, 0.35, 1, 10, long_only, positive_score)`

Hypothesis `A compression release supported by traded amount and accelerating medium-horizon rank sustains follow-through when market breadth is elevated and returns are differentiated.`

Regime prediction `dispersion:high>low`

```python
def f(X):
    quiet = 0.6 * (0.52 - shift(rolling_mean(X['intraday_range_rank'], 5), 1)) + 0.4 * (0.52 - shift(rolling_mean(X['volatility_rank'], 5), 1))
    release = 0.40 * (X['return_rank'] - 0.53) + 0.35 * (X['amount_ratio_5_20'] - 0.50) + 0.25 * (X['cluster_rel_return_rank'] - 0.50)
    event = minimum(quiet + 0.4 * release, release + 0.3 * quiet)
    medium = X['return_20_rank']
    trend = 0.60 * (medium - shift(rolling_mean(medium, 5), 2)) + 0.40 * (medium - 0.48)
    confirmed = minimum(event, trend + 0.40 * event)
    score = where(X['breadth_percentile'] > 0.72, confirmed, -0.10 - abs(confirmed))
    return fillna(score, -999.0)
```

## V1 wave 4 feedback

| Spec | V1 trial ID | Excess CAGR band | Excess Sharpe | 2× cost delta | +1 day delay delta | Prediction hit |
| --- | --- | --- | --- | --- | --- | --- |
| 16 | `6a9c499033ae4cc09d31fc0d95a2b388` | [0.10, 0.15, 0, 0.30] | [0.9, 0.2, 1.5] | [-0.03, -0.03, -0.02] | [0, -0.03, 0.04] | true |
| 17 | `92226a0fc1e045ad85d6241db1fd6e5a` | [0.10, 0.15, 0, 0.30] | [0.8, 0.1, 1.6] | [-0.01, -0.02, -0.01] | [-0.03, -0.05, 0] | true |
| 18 | `8c4a1e76dd7f4f1a9956fea34f8e4613` | [0.10, 0.15, -0.05, 0.35] | [0.9, 0.1, 1.7] | [-0.03, -0.04, -0.03] | [0.01, -0.03, 0.05] | true |

Point turnover was 10.46, 5.09, and 13.79. Point holding p50 was 6 and point 20-session rank IC was 0.06 across the three. The upper-breadth gate tied specification 11 on both frozen objectives and improved its point delay delta from -0.01 to 0. Sustained breadth gave the mildest point cost delta of all V1 trials and a negative delay tuple up to 0. The trend confirmation produced a positive point delay delta of 0.01 and a CAGR lower edge of -0.05. All submissions returned feedback.

## V2 replay plan

Rank the 18 distinct V1 specifications by CAGR lower edge and then point excess Sharpe. Break the tie between 16 and 11 using the delay and cost feedback, which favors 16. The five-specification wave will replay 16, 11, 17, 12, and 18 in that order. The second wave will replay 9, which beats 15 on excess Sharpe at the same lower edge. Each replay uses the exact V1 code, all six construction keys, and the original hypothesis and regime prediction. Specification 9 retains its original `breadth:high>low` prediction despite the V1 miss. This ordering and selection were fixed before opening V2.

| Replay order | Spec | V1 CAGR lower edge | V1 point excess Sharpe | V1 point cost delta | V1 point delay delta |
| --- | --- | --- | --- | --- | --- |
| 1 | 16 | 0 | 0.9 | -0.03 | 0 |
| 2 | 11 | 0 | 0.9 | -0.03 | -0.01 |
| 3 | 17 | 0 | 0.8 | -0.01 | -0.03 |
| 4 | 12 | 0 | 0.7 | -0.05 | -0.01 |
| 5 | 18 | -0.05 | 0.9 | -0.03 | 0.01 |
| 6 | 9 | -0.10 | 0.6 | -0.05 | -0.01 |

## V2 feedback

V2 exposes the threshold result only. Both replay waves returned feedback for every submission.

| Wave | Spec | V1 trial ID | V2 trial ID | Threshold |
| --- | --- | --- | --- | --- | --- |
| 1 | 16 | `6a9c499033ae4cc09d31fc0d95a2b388` | `617349bb3fbd4e96a9bb0d0964bcef2f` | fail |
| 1 | 11 | `a73a964d830141c98e81a97196c3a1e4` | `319fd19f712a460188dbaf2e27c06eb4` | fail |
| 1 | 17 | `92226a0fc1e045ad85d6241db1fd6e5a` | `96242542db9348a28a38edd1ae3c4d62` | fail |
| 1 | 12 | `1e1f92d445da47ecad08f1e43059c6b7` | `29a8959d926c427c9ab431b282b150d7` | fail |
| 1 | 18 | `8c4a1e76dd7f4f1a9956fea34f8e4613` | `b98ee3f413e644919a9af33a4a71aaf0` | fail |
| 2 | 9 | `61d609ef4a88477fb4c286c3ccac0976` | `e718af41da48449a9ab59786f9225319` | fail |

## Final budget and findings

The final oracle budget status was V1 0, V2 0, and C5 = 558. All 18 V1 and 6 V2 submissions returned trial IDs and feedback. V1 prediction misses were specifications 5 and 9. All six V2 threshold results were `fail`, yielding zero qualifying replays. The threshold responses give no breakdown of failure causes.

The strongest V1 lower edge was 0 across specifications 11, 12, 16, and 17. Specifications 11 and 16 tied on point excess Sharpe at 0.9. Specification 16 was ranked first on the stress tie-break, with double-cost delta `[-0.03, -0.03, -0.02]` and one-day delay delta `[0, -0.03, 0.04]`. Specification 11 had the higher first reported CAGR-band element, 0.15 versus 0.10. The comparison of specifications 2, 6, 9, 11, and 16 associates the improvement in V1 with slower rebalancing and progressively tighter breadth requirements. The breadth rules change cash exposure as well as the eligible entries, so the comparison does not isolate security selection from market exposure. All 18 V1 point double-cost deltas were negative. These figures describe frozen excess performance relative to Base. Absolute net CAGR and any live qualification require separate evidence.
