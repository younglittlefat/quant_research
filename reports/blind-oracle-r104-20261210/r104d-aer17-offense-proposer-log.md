# Blind proposer log for `r104d-aer17-offense`

Three of six exact V1 definitions passed V2. All three select two holdings with a 0.5 weight cap and 0.95 volatility target. The leading definition combines short and medium return ranks, subtracts volatility rank, and rebalances every 20 steps. Its V1 excess-CAGR band was 15–20% with excess Sharpe 1.0. V2 disclosed only the threshold outcome. Realized V2 excess CAGR, Sharpe and stressed returns are undisclosed.

## Expected finalists and V2 receipts

Rank uses the lower endpoint of the reported V1 excess-CAGR band, then V1 excess Sharpe, among exact definitions that passed V2. Distinct constructions count as distinct definitions. The three passes represent two signal formulas. No sealing operation was performed in the proposer role.

| Expected rank | Definition | V1 trial | V2 trial | V2 | V1 CAGR band | V1 Sharpe |
|---:|---|---|---|---|---:|---:|
| 1 | 16 · risk-adjusted acceleration, step 20, top 2 | `4274cd9b8edc4d8dbb862d24dfe2e284` | `d795f6f1c8c34dc6a932a46861cfcef6` | pass | 15–20% | 1.0 |
| 2 | 18 · risk-adjusted acceleration plus 60-step drawdown rank, step 5, top 2 | `b318a78eb86e477fb4c8b45999e1f71f` | `19f63ad7ff9f4016a6646a3216f2d282` | pass | 10–15% | 0.9 |
| 3 | 07 · risk-adjusted acceleration, step 5, top 2 | `85c893c886864804b0d275ddda2eb393` | `026618f5a8f94411afea648339d00eff` | pass | 10–15% | 0.7 |
| | 11 · risk-adjusted acceleration, step 20, top 3 | `9c595f0f827d4f4ca45196b02d9dc6e9` | `cef9aec87523431383db83d3f16469ad` | fail | 10–15% | 0.7 |
| | 10 · dispersion gate, step 20, top 2 | `32bfda47afca4d36bd343434f0dbc810` | `27e79b360acb4239b62b168a8a69a38f` | fail | 10–15% | 0.6 |
| | 12 · close-confirmed acceleration, step 5, top 2 | `a488003a588848a780ecac68abd1234e` | `074af9cb4b8a4407bca409c91b14cce2` | fail | 10–15% | 0.6 |

## Wave decisions and budget

Only the `blind-r104d` oracle supplied research inputs or results. The schema exposed anonymous ETF time-series features, a long-only menu, and six allowed directional predictions. All definitions use `mode = long_only` and `volatility_target = 0.95`. The definition table gives the other three construction fields. Those settings allow full investment in principle. V1 `top5_weight` for the three finalists was 0.97, 0.94 and 0.95 respectively.

| Wave | Trials | Decision and evidence |
|---|---|---|
| V1 wave 1 | 01–05 | Compared unadjusted acceleration, risk-adjusted momentum, scaled-return persistence, activity/close confirmation and a volatility gate. Risk-adjusted momentum (02) had Sharpe 0.8 versus 0.2 for unadjusted acceleration (01). Both breadth-high predictions missed. |
| V1 wave 2 | 06–10 | Tested a slower, narrower risk-adjusted portfolio, two-horizon acceleration with a volatility penalty, longer persistence, drawdown ranks and a dispersion gate. Trials 07 and 10 reached 10–15%. Trial 08 had the lowest turnover so far, 9.10, with both friction deltas rounding to zero. Trial 09 had negative rank IC at every reported horizon. |
| V1 wave 3 | 11–15 | Changed the acceleration construction and split the two confirmation inputs. Close confirmation (12) reached 10–15% with turnover 45.16. Activity confirmation (13) returned −5–0% using a different construction. Broader risk-adjusted momentum (14) kept turnover under 10 at a 5–10% band. Adding scaled-return persistence to medium-term rank (15) produced a 0–5% band. |
| V1 wave 4 | 16–18 | Isolated rebalance step against 07, tested a breadth gate and tested positive drawdown-rank confirmation. At fixed signal, cap and top two, 16 raised the lower CAGR endpoint by five percentage points and cut turnover from 38.67 to 15.16. Its delay delta deteriorated from +0.01 to −0.04. At fixed construction, adding drawdown rank in 18 retained the band of 07 and raised Sharpe from 0.7 to 0.9. The breadth gate (17) had the highest turnover, 50.93. |
| V2 wave | 16, 18, 07, 11, 10 | Before any V2 feedback, fixed the list at the sole 15–20% definition plus all five 10–15% definitions. Reused the exact V1 source, construction, hypothesis and prediction. The first three passed. |
| V2 follow-up | 12 | Submitted the sixth preselected definition separately because waves hold at most five. It failed. |

The initial budget was V1 18 and V2 6, with C5 at 505. Four V1 waves used 5 + 5 + 5 + 3 queries. V2 used 5 + 1. Final budget status returned V1 0 and V2 0, with C5 at 529. There were no V0 submissions or retries.

## Exact definitions

Each row identifies the signal source below. Step is `rebalance_step`, K is `top_k`, and cap is `weight_cap`. Hypothesis and prediction are the submitted strings. Wave-four breadth predictions used information from earlier V1 waves.

| # | Source | Step | K | Cap | `regime_prediction` | `hypothesis` |
|---:|---|---:|---:|---:|---|---|
| 01 | A | 5 | 2 | 0.5 | `breadth:high>low` | Offensive trend acceleration concentrates into assets with simultaneous short and medium horizon leadership. |
| 02 | B | 5 | 3 | 0.5 | `volatility:low>high` | Medium horizon risk adjusted momentum selects durable leaders while avoiding unstable high volatility assets. |
| 03 | C | 20 | 3 | 0.5 | `volatility:low>high` | A rolling mean of volatility scaled returns identifies persistent offensive leadership and reduces one day noise. |
| 04 | D | 5 | 3 | 0.35 | `breadth:high>low` | Short and medium horizon trend leadership confirmed by abnormal activity and strong close location improves offensive selection. |
| 05 | E | 20 | 2 | 0.5 | `volatility:low>high` | A point in time volatility regime switches between aggressive acceleration and risk adjusted medium horizon leadership. |
| 06 | B | 20 | 2 | 0.5 | `volatility:low>high` | The leading V1 risk adjusted momentum definition with slower rebalance and two holdings tests whether concentrated persistence survives lower turnover. |
| 07 | F | 5 | 2 | 0.5 | `breadth:high>low` | Adding short horizon acceleration to risk adjusted medium horizon momentum captures emerging offensive leaders while retaining a volatility penalty. |
| 08 | G | 20 | 5 | 0.35 | `volatility:low>high` | A longer volatility scaled persistence window tests whether stable multi-month leadership improves resilience across concentrated holdings. |
| 09 | H | 20 | 3 | 0.5 | `dispersion:high>low` | Medium horizon leadership combined with shallow recent and medium drawdown favors durable offensive breakouts over damaged leaders. |
| 10 | I | 20 | 2 | 0.5 | `dispersion:high>low` | Dispersion gating allows aggressive trend acceleration when cross asset opportunity is broad and risk adjusted leadership otherwise. |
| 11 | F | 20 | 3 | 0.5 | `breadth:high>low` | The acceleration risk-adjusted blend with slower rebalance tests whether medium-term persistence improves the fast concentrated version. |
| 12 | J | 5 | 2 | 0.5 | `breadth:high>low` | Trend acceleration reinforced by strong close location should favor active breakouts and lift offensive return concentration. |
| 13 | K | 20 | 3 | 0.5 | `breadth:high>low` | Multi-horizon leadership with activity confirmation should distinguish genuine offensive participation from stale rank leadership. |
| 14 | B | 20 | 5 | 0.35 | `volatility:low>high` | Risk-adjusted medium horizon leadership with broader holdings tests whether diversification preserves return while reducing concentration fragility. |
| 15 | L | 5 | 2 | 0.5 | `volatility:low>high` | Volatility-scaled persistence combined with medium horizon rank seeks concentrated leaders with both realized stability and trend strength. |
| 16 | F | 20 | 2 | 0.5 | `breadth:low>high` | Holding the two-asset acceleration and volatility penalty fixed isolates the effect of slower rebalancing on net leadership returns. |
| 17 | M | 5 | 2 | 0.5 | `breadth:low>high` | Breadth conditions the value of breakout leadership while low breadth favors stable medium horizon leaders. |
| 18 | N | 5 | 2 | 0.5 | `breadth:low>high` | Positive medium horizon drawdown rank adds breakout confirmation to risk adjusted acceleration at fixed concentration. |

### Signal source

Each block is one `signal_code` string. Each starts with `def f(X):`, uses four spaces per body line, and ends at the last `)` without a trailing newline.

**A**

```python
def f(X):
    trend = X["return_20_rank"] + X["return_60_rank"]
    return fillna(trend, 0)
```

**B**

```python
def f(X):
    signal = X["return_60_rank"] - X["volatility_rank"]
    return fillna(signal, 0)
```

**C**

```python
def f(X):
    persistence = rolling_mean(X["vol_scaled_return"], 20)
    return fillna(persistence, 0)
```

**D**

```python
def f(X):
    trend = X["return_20_rank"] + X["return_60_rank"]
    confirmation = X["amount_ratio_5_20"] + X["close_pos_in_range"]
    signal = trend + confirmation
    return fillna(signal, 0)
```

**E**

```python
def f(X):
    trend = X["return_20_rank"] + X["return_60_rank"]
    defensive = X["return_60_rank"] - X["volatility_rank"]
    signal = where(X["volatility_percentile"] > 0.5, trend, defensive)
    return fillna(signal, 0)
```

**F**

```python
def f(X):
    signal = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"]
    return fillna(signal, 0)
```

**G**

```python
def f(X):
    persistence = rolling_mean(X["vol_scaled_return"], 60)
    return fillna(persistence, 0)
```

**H**

```python
def f(X):
    signal = X["return_60_rank"] - X["drawdown_20_rank"] - X["drawdown_60_rank"]
    return fillna(signal, 0)
```

**I**

```python
def f(X):
    trend = X["return_20_rank"] + X["return_60_rank"]
    risk_adjusted = X["return_60_rank"] - X["volatility_rank"]
    signal = where(X["dispersion_percentile"] > 0.5, trend, risk_adjusted)
    return fillna(signal, 0)
```

**J**

```python
def f(X):
    signal = X["return_20_rank"] + X["return_60_rank"] + X["close_pos_in_range"]
    return fillna(signal, 0)
```

**K**

```python
def f(X):
    signal = X["return_20_rank"] + X["return_60_rank"] + X["amount_ratio_5_20"]
    return fillna(signal, 0)
```

**L**

```python
def f(X):
    persistence = rolling_mean(X["vol_scaled_return"], 20)
    signal = persistence + X["return_60_rank"]
    return fillna(signal, 0)
```

**M**

```python
def f(X):
    offensive = X["return_20_rank"] + X["drawdown_20_rank"] + X["drawdown_60_rank"]
    defensive = X["return_60_rank"] - X["volatility_rank"]
    signal = where(X["breadth_percentile"] > 0.5, offensive, defensive)
    return fillna(signal, 0)
```

**N**

```python
def f(X):
    trend = X["return_20_rank"] + X["return_60_rank"] - X["volatility_rank"]
    signal = trend + X["drawdown_60_rank"]
    return fillna(signal, 0)
```

## V1 feedback by trial

The CAGR and Sharpe arrays preserve the oracle's values and ordering. The first two CAGR entries are the reported band endpoints. The remaining columns show the first returned value of their respective metrics. The oracle reports `double_cost_delta` and `delay_delta` separately. The largest adverse finalist delta was −0.04 for a delay in definition 16. Each V1 trial ID identifies the raw feedback, including the remaining diagnostics and interval entries.

| # | V1 trial ID | `excess_cagr_band` | `excess_sharpe` | Turnover | Double-cost delta | Delay delta | Excess max DD | Prediction hit |
|---:|---|---|---|---:|---:|---:|---:|---|
| 01 | `91ce8f04e6ea4ad9bf49fb3a145d8ea4` | [0,.05,-.15,.20] | [.2,-.6,.9] | 38.95 | -.02 | -.03 | .38 | false |
| 02 | `29224b67287e4d569903c3394c5e61ce` | [.05,.10,0,.25] | [.8,.3,1.5] | 29.31 | -.01 | -.02 | .22 | true |
| 03 | `3cc6ded6d064460284ce7d16502d889d` | [.05,.10,-.10,.25] | [.4,-.2,1.3] | 18.23 | -.01 | -.02 | .33 | true |
| 04 | `2ac137c73e844d68911db7e551126e91` | [.05,.10,-.05,.20] | [.5,-.2,1.2] | 49.36 | -.02 | -.02 | .24 | false |
| 05 | `17c2263c7a564a8cbd021760ccbe3406` | [.05,.10,-.10,.20] | [.4,-.2,1] | 15.61 | -.01 | +.01 | .28 | true |
| 06 | `96d2fa8dbf8c4d3aa37f23c0a0a28673` | [.05,.10,-.10,.30] | [.6,-.2,1.5] | 13.10 | -.01 | -.01 | .28 | true |
| 07 | `85c893c886864804b0d275ddda2eb393` | [.10,.15,0,.30] | [.7,.2,1.4] | 38.67 | -.02 | +.01 | .27 | false |
| 08 | `b8771fe347ae431c9e00eabd12844557` | [.05,.10,-.05,.20] | [.6,-.3,1.3] | 9.10 | 0 | 0 | .20 | true |
| 09 | `a3f0bdffa3474eb99dc052ba7505d963` | [0,.05,-.10,.15] | [.2,-.6,1] | 14.92 | -.01 | +.01 | .25 | false |
| 10 | `32bfda47afca4d36bd343434f0dbc810` | [.10,.15,-.05,.25] | [.6,-.1,1.4] | 15.57 | -.01 | -.01 | .23 | false |
| 11 | `9c595f0f827d4f4ca45196b02d9dc6e9` | [.10,.15,0,.25] | [.7,.1,1.5] | 14.35 | -.01 | -.02 | .30 | false |
| 12 | `a488003a588848a780ecac68abd1234e` | [.10,.15,-.05,.25] | [.6,-.1,1.1] | 45.16 | -.02 | -.02 | .24 | false |
| 13 | `5c7c5482e1594f019c0bf32c15ad0ff3` | [-.05,0,-.15,.10] | [0,-.7,.7] | 17.56 | -.01 | 0 | .44 | false |
| 14 | `b6c9b244e04b403b9eb79b01f5ebe540` | [.05,.10,-.05,.20] | [.7,0,1.4] | 9.70 | 0 | -.01 | .18 | true |
| 15 | `822b5a19d96b45afa1ff189fdf38b78d` | [0,.05,-.10,.20] | [.2,-.4,1] | 33.94 | -.02 | -.02 | .34 | true |
| 16 | `4274cd9b8edc4d8dbb862d24dfe2e284` | [.15,.20,.05,.35] | [1,.4,1.7] | 15.16 | -.01 | -.04 | .24 | true |
| 17 | `e36c6640f5cf4c8ea164d0e188ca5f25` | [.05,.10,-.05,.20] | [.4,-.2,.9] | 50.93 | -.03 | -.01 | .29 | true |
| 18 | `b318a78eb86e477fb4c8b45999e1f71f` | [.10,.15,0,.30] | [.9,.1,1.6] | 38.57 | -.02 | +.02 | .20 | true |

### Rank IC and regime feedback

Rank IC columns give the five point estimates in horizon order 1, 5, 10, 20, 60. Each regime column gives low / mid / high point estimates on the oracle scale. In V1 the low-minus-high breadth differences for finalists 16, 18 and 07 were +1.82, +2.11 and +2.05. Definition 07 predicted the opposite direction. Definitions 16 and 18 predicted low breadth after exposure to earlier V1 results. The joint V2 threshold does not report a regime-specific validation.

| # | Rank IC (1 / 5 / 10 / 20 / 60) | Breadth (L / M / H) | Dispersion (L / M / H) | Volatility (L / M / H) |
|---:|---|---|---|---|
| 01 | .02 / .02 / .02 / 0 / -.02 | .55 / .11 / -.58 | .11 / .25 / -.23 | .28 / -.05 / -.09 |
| 02 | .03 / .03 / .03 / .03 / .04 | 1.12 / .20 / -1.05 | .21 / .17 / -.04 | .13 / .16 / .03 |
| 03 | .02 / .03 / .05 / .02 / .03 | .38 / .27 / -.44 | .11 / .15 / -.02 | .20 / .05 / 0 |
| 04 | .02 / .02 / .02 / 0 / -.01 | .30 / .13 / -.21 | .12 / .15 / -.03 | .17 / .10 / -.03 |
| 05 | .02 / .01 / .01 / 0 / .02 | .69 / .31 / -.83 | .13 / .23 / -.13 | .19 / .04 / .01 |
| 06 | .03 / .03 / .03 / .03 / .04 | 1.23 / .25 / -1.24 | .17 / .21 / -.06 | .19 / .09 / .03 |
| 07 | .03 / .04 / .05 / .03 / .02 | 1.06 / .24 / -.99 | .20 / .24 / -.05 | .20 / .07 / .10 |
| 08 | .02 / .01 / .01 / .02 / .04 | .51 / .21 / -.53 | .16 / .12 / -.04 | .15 / .06 / .02 |
| 09 | -.02 / -.05 / -.08 / -.08 / -.08 | -.26 / -.06 / .42 | .03 / .05 / .01 | -.02 / .08 / .02 |
| 10 | .03 / .03 / .02 / .01 / .01 | .71 / .24 / -.64 | .20 / .26 / -.09 | .25 / .04 / .08 |
| 11 | .03 / .04 / .05 / .03 / .02 | .88 / .27 / -.85 | .24 / .22 / -.08 | .22 / .10 / .05 |
| 12 | .02 / .02 / .03 / 0 / -.01 | .34 / .28 / -.30 | .14 / .28 / -.06 | .28 / .08 / .01 |
| 13 | .02 / .02 / .02 / 0 / -.02 | .21 / .19 / -.42 | .13 / .14 / -.24 | .08 / .05 / -.12 |
| 14 | .03 / .03 / .03 / .03 / .04 | .86 / .28 / -.93 | .15 / .15 / -.03 | .11 / .12 / .02 |
| 15 | .02 / .01 / 0 / -.01 / -.01 | .39 / .12 / -.38 | .18 / .17 / -.16 | .28 / -.07 / -.02 |
| 16 | .03 / .04 / .05 / .03 / .02 | .99 / .34 / -.83 | .24 / .29 / .03 | .31 / .09 / .17 |
| 17 | .02 / .03 / .05 / .04 / .04 | 1.14 / .12 / -1.11 | .14 / .21 / -.13 | .14 / .04 / .02 |
| 18 | .03 / .05 / .06 / .05 / .04 | 1.13 / .25 / -.98 | .21 / .24 / .02 | .24 / .14 / .09 |
