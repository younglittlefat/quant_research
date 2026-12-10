# r105d AER17 regime-offense proposer log

Campaign `r105d-aer17-regime-offense` tested long-only offensive and defensive rotation using point-in-time breadth, volatility, and dispersion percentiles. The assigned reference was `broad_liquid_20`. The oracle schema exposed the portfolio construction fields and omitted a reference field. The proposer left the reference to the campaign configuration. All 18 V1 trials used `volatility_target=0.95` and returned scores with `fillna(score, -999.0)`.

## Finalists

Candidates were eligible when their V2 pass replayed the exact V1 signal text, construction, hypothesis, and prediction. V2 disclosed the threshold outcome only. Ranking uses the V1 `excess_cagr_band` lower endpoint, followed by the reported `excess_sharpe` point value. The second and third finalists tie on both criteria and appear in V1 submission order.

| Rank | Definition | V1 trial | V2 trial | V1 excess CAGR band, raw | V1 excess Sharpe, raw | V1 excess max DD | V1 2× cost delta | V1 delay delta |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Lagged 20-day rank acceleration | `c5e6d94d94ae46239e13917a4f92dada` | `5ba194d9ae1b47eeb4f5c0fc8c93120f` | `[0.10, 0.15, 0, 0.30]` | `[1.10, 0.30, 1.70]` | 0.20 | -0.01 | -0.03 |
| 2= | Narrow-breadth and high-volatility switch | `62b1fc04e0684ad5ae0657a2494c4205` | `befcf98d040c4cd89c95001303939f4c` | `[0.10, 0.15, 0, 0.30]` | `[1.00, 0.30, 1.70]` | 0.14 | -0.01 | -0.02 |
| 2= | Wider narrow-breadth switch | `2db25d3216ad44139b62ccc426682d17` | `d73c2ba03c38478a87c21f322a2dd97e` | `[0.10, 0.15, 0, 0.30]` | `[1.00, 0.40, 1.90]` | 0.19 | -0.01 | -0.04 |

All three finalists held two assets with a 0.50 cap and a 10-day rebalance. The lagged signal had higher V1 Sharpe with the same CAGR band. Its rank IC point estimates matched the wider narrow-breadth switch across the measured horizons, and its excess drawdown was slightly deeper. The initial narrow-breadth and high-volatility switch had the smallest excess drawdown and delay decay of the three.

## Wave decisions and budget

- **V1 wave 1, five trials.** Tested a narrow-breadth and high-volatility switch, smoothed ranks, dispersion-driven offense, a breadth-first switch, and cluster-relative leadership. The two-asset narrow-breadth and high-volatility switch had the highest CAGR band and Sharpe. All five had stronger low-breadth than high-breadth point estimates. All five also had stronger low-dispersion than high-dispersion point estimates, with overlapping intervals.
- **V1 wave 2, five trials.** Widened the narrow-breadth trigger, tested an earlier volatility trigger, added cluster-relative leadership, and varied rebalance cadence. The wider breadth switch matched the leading CAGR band and Sharpe at turnover 22.66 versus 24.31 for the initial switch. Its delay delta was -0.04 versus -0.02. The reduction in exposure from the 0.35 cap with two holdings reduced turnover and coincided with a lower CAGR band.
- **V1 wave 3, five trials.** Tested a quicker breadth switch, a lower volatility trigger, a dispersion and breadth switch, lagged rank acceleration, and an additional short drawdown rank. Lagged acceleration had Sharpe 1.1 and a leading CAGR band. The faster five-day switch also reached that band with turnover 38.36, a -0.02 cost delta, and Sharpe 0.8. The short drawdown rank variant had the strongest 10-, 20-, and 60-day rank IC point estimates in this wave and a lower CAGR band.
- **V1 wave 4, three trials.** Held the signal formula constant and tested three constructions. The three-asset, 10-day construction had excess drawdown 0.15 and delay delta -0.01 with a lower CAGR band. Both 20-day constructions had lower turnover and Sharpe of 0.5 or below.
- **V2, five submissions and one follow-up.** All six returned `threshold: pass`. Five are exact V1 replays. The initial V2 batch miscopied the cap on the earlier-volatility candidate and allocated a slot to the low-ranked smoothed 20-day candidate. The follow-up correctly replayed the highest-Sharpe V1 candidate. The intended earlier-volatility definition and the three-asset 10-day construction from wave 4 lacked an exact V2 result at closeout.

| Budget snapshot | V1 remaining | V2 remaining | C5 |
| --- | --- | --- | --- |
| Initial | 18 | 6 | 535 |
| Final | 0 | 0 | 559 |

## V1 feedback

The CAGR column reproduces the oracle array in its original order. The other columns use the first value of each corresponding metric array. Rank IC lists horizons 1, 5, 10, 20, and 60 in order. Regime pairs list low then high. The V1 trial IDs retrieve the complete feedback through `oracle_get_feedback`.

| Wave and position | V1 trial ID | CAGR band | Sharpe | Max DD | Turnover | 2× cost delta | Delay delta | Rank IC | Breadth | Volatility | Dispersion | Prediction hit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1.1 | `62b1fc04e0684ad5ae0657a2494c4205` | [0.10, 0.15, 0, 0.30] | 1.0 | 0.14 | 24.31 | -0.01 | -0.02 | .02/.05/.06/.06/.06 | .83/-.70 | .18/.11 | .12/.07 | No |
| 1.2 | `6e84d07791e94b1ab1caad1d3b8df5aa` | [0.05, 0.10, -0.05, 0.15] | 0.5 | 0.13 | 33.20 | -0.02 | 0.03 | .03/.05/.06/.06/.06 | .57/-.60 | .09/.00 | .08/-.03 | Yes |
| 1.3 | `3ba99733ccdc45d4a795623331ce54ac` | [0, 0.05, -0.05, 0.10] | 0.5 | 0.15 | 11.75 | 0 | -0.01 | .03/.04/.05/.05/.05 | .18/-.28 | .10/.02 | .09/-.03 | No |
| 1.4 | `035a7a6348e6447a8912ee4cb5d9c373` | [0.05, 0.10, -0.05, 0.15] | 0.5 | 0.25 | 10.87 | -0.01 | -0.02 | .02/.04/.05/.03/.03 | 1.07/-1.15 | .10/.05 | .11/-.06 | No |
| 1.5 | `5d947bbba55f4044a712bb541358f04c` | [0.05, 0.10, 0, 0.20] | 0.8 | 0.22 | 27.54 | -0.01 | -0.01 | .02/.04/.06/.06/.05 | .44/-.36 | .10/.08 | .12/.06 | Yes |
| 2.1 | `2db25d3216ad44139b62ccc426682d17` | [0.10, 0.15, 0, 0.30] | 1.0 | 0.19 | 22.66 | -0.01 | -0.04 | .02/.04/.05/.06/.06 | .90/-.72 | .14/.15 | .11/.08 | Yes |
| 2.2 | `13b2e043781f46649159c99e9ed16f0d` | [0.05, 0.10, -0.05, 0.20] | 0.6 | 0.19 | 15.95 | -0.01 | -0.02 | .02/.05/.06/.06/.06 | 1.39/-1.40 | .12/.06 | .13/-.06 | No |
| 2.3 | `760514041c4449cc9d6dc96b0c8ceccf` | [0.05, 0.10, 0, 0.20] | 0.7 | 0.18 | 28.42 | -0.01 | 0.01 | .02/.05/.06/.06/.06 | .47/-.40 | .11/.05 | .10/.04 | Yes |
| 2.4 | `4e19f7311a314cb18d9a352d373b1de9` | [0, 0.05, -0.05, 0.15] | 0.3 | 0.25 | 10.05 | -0.01 | -0.01 | .02/.04/.06/.06/.06 | 1.30/-1.44 | .07/.01 | .09/-.11 | Yes |
| 2.5 | `2ade059389304d15be3a1a5cba880d05` | [0.05, 0.10, -0.05, 0.20] | 0.7 | 0.22 | 37.76 | -0.02 | 0.01 | .03/.05/.05/.05/.05 | .65/-.61 | .13/.02 | .16/-.07 | Yes |
| 3.1 | `800721ffe0c54a64bca62c24c2f70dcc` | [0.10, 0.15, 0, 0.30] | 0.8 | 0.19 | 38.36 | -0.02 | 0.03 | .02/.04/.06/.06/.06 | .85/-.82 | .09/.10 | .14/.04 | Yes |
| 3.2 | `bf780c2687df4d44a96cffc34f2d68bf` | [0.10, 0.15, 0, 0.30] | 1.0 | 0.19 | 22.96 | -0.01 | -0.04 | .02/.04/.06/.06/.06 | .90/-.75 | .14/.15 | .12/.08 | Yes |
| 3.3 | `ff8ba80b32c64eceb3b89f2956a219a7` | [0.05, 0.10, -0.05, 0.20] | 0.6 | 0.19 | 26.03 | -0.01 | -0.02 | .02/.04/.05/.05/.05 | .80/-.77 | .13/.03 | .12/-.03 | Yes |
| 3.4 | `c5e6d94d94ae46239e13917a4f92dada` | [0.10, 0.15, 0, 0.30] | 1.1 | 0.20 | 24.12 | -0.01 | -0.03 | .02/.04/.05/.06/.06 | .89/-.71 | .20/.16 | .15/.10 | Yes |
| 3.5 | `db7dd06cea424b8fa5d8738e215dd373` | [0.05, 0.10, -0.05, 0.25] | 0.8 | 0.16 | 22.54 | -0.01 | -0.01 | .02/.05/.07/.07/.07 | .66/-.56 | .16/.09 | .12/.04 | No |
| 4.1 | `815ed7856cab4d378ec3c31e73b8da21` | [0.05, 0.10, -0.05, 0.20] | 0.5 | 0.26 | 13.97 | -0.01 | -0.02 | .02/.04/.05/.06/.06 | .76/-.87 | .10/.05 | .07/-.03 | Yes |
| 4.2 | `da45929c89cb41c6aa46cf1180060045` | [0.05, 0.10, 0, 0.20] | 0.9 | 0.15 | 20.50 | -0.01 | -0.01 | .02/.04/.05/.06/.06 | .67/-.59 | .09/.11 | .12/.04 | Yes |
| 4.3 | `7574cce43d354dd38288439227b3aded` | [0, 0.05, -0.05, 0.10] | 0.4 | 0.15 | 9.75 | 0 | 0 | .02/.04/.05/.06/.06 | .43/-.52 | .08/-.01 | .08/-.01 | Yes |

## V2 receipts

The submitted definitions were distinct by signal and construction. The initial batch's third receipt was the sole mismatch. Its signal, hypothesis, and prediction duplicated V1 3.2, with `weight_cap=0.35` in V2 and `weight_cap=0.5` in V1. The exact V1 3.2 definition received no V2 pass and is ineligible.

| Submission | V1 definition intended | V2 trial ID | Threshold | Exact replay |
| --- | --- | --- | --- | --- |
| 1 | 1.1 | `befcf98d040c4cd89c95001303939f4c` | Pass | Yes |
| 2 | 2.1 | `d73c2ba03c38478a87c21f322a2dd97e` | Pass | Yes |
| 3 | 3.2 | `8e35a69c9b5146aa8db9f7c1c562d8a6` | Pass | No |
| 4 | 3.1 | `7874b88616634b1da9740c59d74b8c16` | Pass | Yes |
| 5 | 2.4 | `7addec3e433e495b8732e17a358c074c` | Pass | Yes |
| 6 | 3.4 | `5ba194d9ae1b47eeb4f5c0fc8c93120f` | Pass | Yes |

## Frozen V1 submissions

All code strings begin with `def f(X):` and end immediately after the final `)`. Each construction has `mode="long_only"` and `volatility_target=0.95`. The construction triples below give `top_k`, `weight_cap`, and `rebalance_step`, respectively. The quoted hypothesis text and prediction are the submitted values.

### 1.1 Narrow-breadth and high-volatility switch

Construction `(2, 0.5, 10)`. Prediction `volatility:high>low`.

> Risk-adjusted trend acceleration should concentrate in favorable breadth and volatility regimes, while a drawdown-resilient low-volatility score should protect the portfolio during high-volatility or narrow-breadth regimes.

```python
def f(X):
    off = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"] + rolling_mean(X["vol_scaled_return"], 10)
    safe = X["drawdown_60_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 20)
    score = where(X["volatility_percentile"] > 0.65, safe, where(X["breadth_percentile"] < 0.35, safe, off))
    return fillna(score, -999.0)
```

### 1.2 Smoothed rank and persistence switch

Construction `(3, 0.35, 5)`. Prediction `breadth:low>high`.

> Smoothing rank momentum and volatility-scaled persistence should reduce noisy leadership changes, with defensive drawdown and low-volatility leadership activated when breadth narrows or volatility rises.

```python
def f(X):
    momentum = rolling_mean(X["return_20_rank"], 5) + rolling_mean(X["return_60_rank"], 5) - X["volatility_rank"] + X["drawdown_60_rank"]
    persistence = rolling_mean(X["vol_scaled_return"], 15)
    safe = X["drawdown_60_rank"] - X["volatility_rank"] + persistence
    score = where(X["breadth_percentile"] < 0.4, safe, where(X["volatility_percentile"] > 0.7, safe, momentum + persistence))
    return fillna(score, -999.0)
```

### 1.3 High-dispersion offense

Construction `(5, 0.35, 20)`. Prediction `dispersion:high>low`.

> High cross-asset dispersion should reward concentrated risk-adjusted acceleration, while elevated volatility should redirect selection toward persistent drawdown-resilient and low-volatility assets.

```python
def f(X):
    acceleration = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"]
    persistence = rolling_mean(X["vol_scaled_return"], 20)
    offense = acceleration + persistence
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 30)
    score = where(X["dispersion_percentile"] > 0.65, offense, where(X["volatility_percentile"] > 0.6, defense, offense))
    return fillna(score, -999.0)
```

### 1.4 Breadth-first smoothed trend

Construction `(2, 0.35, 20)`. Prediction `breadth:high>low`.

> A smoothed double-horizon trend score should capture broad offensive participation, while low breadth or compressed dispersion should favor persistent defensive leaders and avoid fragile concentration.

```python
def f(X):
    trend = X["return_20_rank"] + X["return_60_rank"] + rolling_mean(X["return_20_rank"], 10) + rolling_mean(X["return_60_rank"], 10)
    risk = X["volatility_rank"] - X["drawdown_60_rank"]
    offense = trend - risk + rolling_mean(X["vol_scaled_return"], 10)
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 25)
    score = where(X["breadth_percentile"] > 0.6, offense, where(X["dispersion_percentile"] < 0.35, defense, offense))
    return fillna(score, -999.0)
```

### 1.5 Cluster-relative leadership

Construction `(3, 0.5, 10)`. Prediction `dispersion:low>high`.

> Combining risk-adjusted acceleration with relative cluster leadership should improve offensive concentration, with volatility and low-dispersion switches favoring stable leaders when cross-sectional opportunity is weak.

```python
def f(X):
    core = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"]
    cluster = X["cluster_rel_return_rank"] + X["return_rank"]
    offense = core + cluster + rolling_mean(X["vol_scaled_return"], 10)
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + X["cluster_rel_return_rank"] + rolling_mean(X["vol_scaled_return"], 20)
    score = where(X["volatility_percentile"] > 0.75, defense, where(X["dispersion_percentile"] < 0.3, defense, offense))
    return fillna(score, -999.0)
```

### 2.1 Wider narrow-breadth switch

Construction `(2, 0.5, 10)`. Prediction `breadth:low>high`.

> A slightly wider narrow-breadth trigger should capture the observed defensive advantage in weak participation, while a moderate volatility trigger preserves offensive acceleration when conditions are benign.

```python
def f(X):
    acceleration = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"]
    persistence = rolling_mean(X["vol_scaled_return"], 15)
    offense = acceleration + persistence
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 25)
    score = where(X["breadth_percentile"] < 0.45, defense, where(X["volatility_percentile"] > 0.65, defense, offense))
    return fillna(score, -999.0)
```

### 2.2 Earlier volatility switch and lower cap

Construction `(2, 0.35, 10)`. Prediction `volatility:high>low`.

> Earlier defensive switching should reduce high-volatility drawdowns, and longer persistence should stabilize the safe-haven ranking while the capped two-asset portfolio retains concentration.

```python
def f(X):
    acceleration = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"]
    persistence = rolling_mean(X["vol_scaled_return"], 20)
    offense = acceleration + persistence
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 35)
    score = where(X["volatility_percentile"] > 0.55, defense, where(X["breadth_percentile"] < 0.35, defense, offense))
    return fillna(score, -999.0)
```

### 2.3 Cluster leadership with dispersion and breadth gating

Construction `(3, 0.5, 10)`. Prediction `dispersion:low>high`.

> Cluster-relative leadership should make both offensive and defensive rankings more coherent, with low dispersion and narrow breadth directing selection toward resilient cluster leaders.

```python
def f(X):
    acceleration = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"]
    persistence = rolling_mean(X["vol_scaled_return"], 10)
    offense = acceleration + persistence + X["cluster_rel_return_rank"]
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + persistence + X["cluster_rel_return_rank"]
    score = where(X["dispersion_percentile"] < 0.4, defense, where(X["breadth_percentile"] < 0.35, defense, offense))
    return fillna(score, -999.0)
```

### 2.4 Smoothed acceleration with slower rebalancing

Construction `(2, 0.35, 20)`. Prediction `breadth:low>high`.

> Smoothed acceleration with slower rebalancing should retain the high-CAGR concentrated signal while limiting turnover, using a selective defensive switch only in the most adverse breadth and volatility regimes.

```python
def f(X):
    trend = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"]
    smooth = rolling_mean(trend, 5)
    offense = trend + smooth + rolling_mean(X["vol_scaled_return"], 10)
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 30)
    score = where(X["breadth_percentile"] < 0.3, defense, where(X["volatility_percentile"] > 0.7, defense, offense))
    return fillna(score, -999.0)
```

### 2.5 Fast and slow scores with dispersion and volatility gating

Construction `(2, 0.5, 5)`. Prediction `dispersion:low>high`.

> A fast-plus-slow offensive score may improve persistence, while low dispersion or high volatility should favor the slow drawdown-resilient score; frequent rebalancing tests whether concentration benefits from timely switching.

```python
def f(X):
    fast = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"]
    slow = rolling_mean(X["vol_scaled_return"], 20) + rolling_mean(X["return_60_rank"], 10)
    offense = fast + slow
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + slow
    score = where(X["dispersion_percentile"] < 0.35, defense, where(X["volatility_percentile"] > 0.65, defense, offense))
    return fillna(score, -999.0)
```

### 3.1 Wider breadth switch with faster rebalancing

Construction `(2, 0.5, 5)`. Prediction `breadth:low>high`.

> The strongest moderate-switch score should gain from faster response to narrow breadth while retaining concentrated offensive exposure in broad, calm regimes.

```python
def f(X):
    acceleration = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"]
    persistence = rolling_mean(X["vol_scaled_return"], 15)
    offense = acceleration + persistence
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 25)
    score = where(X["breadth_percentile"] < 0.5, defense, where(X["volatility_percentile"] > 0.65, defense, offense))
    return fillna(score, -999.0)
```

### 3.2 Earlier volatility switch at the 0.5 cap

Construction `(2, 0.5, 10)`. Prediction `volatility:high>low`.

> Moderate breadth and volatility triggers should balance the observed defensive benefit in narrow markets with sufficient offensive participation, preserving the low-friction concentrated profile.

```python
def f(X):
    acceleration = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"]
    persistence = rolling_mean(X["vol_scaled_return"], 15)
    offense = acceleration + persistence
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 25)
    score = where(X["breadth_percentile"] < 0.45, defense, where(X["volatility_percentile"] > 0.6, defense, offense))
    return fillna(score, -999.0)
```

### 3.3 Dispersion and breadth defense

Construction `(2, 0.5, 10)`. Prediction `dispersion:low>high`.

> The low-dispersion state is a useful defensive warning alongside narrow breadth; a two-stage switch should preserve offensive acceleration during differentiated markets.

```python
def f(X):
    acceleration = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"]
    persistence = rolling_mean(X["vol_scaled_return"], 15)
    offense = acceleration + persistence
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 25)
    score = where(X["dispersion_percentile"] < 0.45, defense, where(X["breadth_percentile"] < 0.4, defense, offense))
    return fillna(score, -999.0)
```

### 3.4 Lagged 20-day rank acceleration

Construction `(2, 0.5, 10)`. Prediction `breadth:low>high`.

> Lagged short-horizon rank acceleration should favor leaders whose momentum is improving, while the proven moderate regime switch manages narrow-breadth and high-volatility exposure.

```python
def f(X):
    momentum = X["return_20_rank"] + X["return_60_rank"] - shift(X["return_20_rank"], 5) + X["drawdown_60_rank"] - X["volatility_rank"]
    persistence = rolling_mean(X["vol_scaled_return"], 15)
    offense = momentum + persistence
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 25)
    score = where(X["breadth_percentile"] < 0.4, defense, where(X["volatility_percentile"] > 0.65, defense, offense))
    return fillna(score, -999.0)
```

### 3.5 Short and long drawdown ranks

Construction `(3, 0.5, 10)`. Prediction `volatility:high>low`.

> Adding short-horizon drawdown resilience should improve defensive selection and reduce fragile leaders, while three holdings test whether a little breadth improves robustness without abandoning concentration.

```python
def f(X):
    acceleration = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"] + X["drawdown_20_rank"]
    persistence = rolling_mean(X["vol_scaled_return"], 15)
    offense = acceleration + persistence
    defense = X["drawdown_60_rank"] + X["drawdown_20_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 25)
    score = where(X["breadth_percentile"] < 0.4, defense, where(X["volatility_percentile"] > 0.65, defense, offense))
    return fillna(score, -999.0)
```

### 4.1, 4.2, and 4.3 Construction variants

The following code string was identical across the three submissions.

```python
def f(X):
    acceleration = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"] + X["drawdown_60_rank"]
    persistence = rolling_mean(X["vol_scaled_return"], 15)
    offense = acceleration + persistence
    defense = X["drawdown_60_rank"] - X["volatility_rank"] + rolling_mean(X["vol_scaled_return"], 25)
    score = where(X["breadth_percentile"] < 0.4, defense, where(X["volatility_percentile"] > 0.65, defense, offense))
    return fillna(score, -999.0)
```

**4.1** Construction `(2, 0.5, 20)`. Prediction `breadth:low>high`.

> The robust moderate breadth and volatility switch should retain offensive acceleration while slower rebalancing tests whether reduced turnover improves friction-adjusted excess return.

**4.2** Construction `(3, 0.35, 10)`. Prediction `volatility:high>low`.

> The same regime-adaptive score with three capped holdings tests whether modest diversification preserves the strong two-asset signal while reducing concentration drawdown.

**4.3** Construction `(5, 0.35, 20)`. Prediction `dispersion:low>high`.

> A wider defensive and offensive basket tests whether the same proven regime switch transfers its return advantage to a lower concentration profile with slower turnover.
