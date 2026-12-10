# Blind proposer log for r104c-etf1878-rot

## Outcome

Two of six distinct exact V2 replays passed. W2.4 ranked first and W4.2 second by the lower endpoint of the V1 excess CAGR band and then central V1 excess Sharpe. Only W2.4 also had positive central V1 excess Sharpe. Evidence for an economically robust positive excess return is limited. Each passing candidate had a nonpositive lower band endpoint and adverse central friction deltas. V2 returned only a threshold outcome. Its realized excess CAGR, Sharpe, and stressed returns are undisclosed.

| Expected rank | Definition | V1 excess CAGR band | V1 excess Sharpe | Double-cost delta | Delay delta | V2 |
|---:|---|---:|---:|---:|---:|---|
| 1 | W2.4 | 0% to 5% | 0.1 | -0.05 | -0.03 | pass |
| 2 | W4.2 | -5% to 0% | 0 | -0.06 | -0.01 | pass |

## Scope and budget

Only the anonymous r104c schema and feedback were used. The oracle tagged the universe as cross-sectional ETFs. All 18 definitions used long-only construction and a volatility target of 0.95. The menu was explored at 2, 3 and 5 positions, weight caps of 0.35 and 0.5, and rebalance steps of 5, 10 and 20. Top-five weight is reported below for evaluating realized concentration. The oracle did not report a cash balance.

| Checkpoint | V1 remaining | V2 remaining | C5 |
|---|---:|---:|---:|
| Opening | 18 | 6 | 378 |
| Closing | 0 | 0 | 402 |

No V0 queries were used. All V1 and V2 requests returned trials.

## V2 selection and exact replays

W4.3, W3.1 and W2.4 led V1 on CAGR lower endpoint and central Sharpe. Among the candidates tied below them, W2.3 had a smaller double-cost delta and zero central delay delta. W4.2 had a smaller delay penalty than W3.1 and the same positive short-horizon IC pattern. W1.1 was selected before the V2 wave as the reserve for its distinct trend formula and positive central delay delta. Two passes in the first five triggered the reserve replay. All six replay payloads matched their V1 signal code, construction, hypothesis, and prediction exactly.

| Replay | Definition | V1 trial | V2 trial | V2 threshold |
|---:|---|---|---|---|
| 1 | W4.3 | `6388f7b8c99a42e2af606d5b540df124` | `711e93f3786849b18507b899a1a0f9d2` | fail |
| 2 | W3.1 | `f78c2dab7e034dddb835ecd421bc6785` | `7ddce3629a444c98aba4dad80e14330a` | fail |
| 3 | W2.4 | `e7f5a55e66c44940bdfe1c1f9957349d` | `cebd5f86633a4a3bb4595e3c63b8d0c6` | pass |
| 4 | W2.3 | `fcfd2331bbfd442db96473338e9d6455` | `6bef492c053a4fac8944733c3e3a98c3` | fail |
| 5 | W4.2 | `2c338c38fad74936874447e6084211f8` | `4f2ea4b1349f47efafc788f4293b8d5a` | pass |
| 6 | W1.1 | `fce8a13d0f3647dba65cc622f90b4a3a` | `69639dad930042ab960523a5e049a821` | fail |

## V1 experiment record

The two leading entries in each excess CAGR tuple give the reported band. Tables retain every numeric component from the public oracle response in its original order. Other summaries in this log use the first reported value. The sign of a delta describes the change under stress. The oracle did not separately disclose the absolute stressed returns. All V1 results were visible during adaptation of later waves.

### Wave 1

The first five signals tested persistence across horizons, relative strength within a cluster, expansion in trading amount, drawdown resilience, and dispersion-dependent leadership. All five used three positions, a 0.5 cap, and a ten-step rebalance.

#### W1.1

Leaders that rank highly at both trend horizons persist through a ten-step hold.

V1 trial `fce8a13d0f3647dba65cc622f90b4a3a`. The declared prediction was `breadth:high>low` and the oracle returned `prediction_hit=false`. Construction was `{"mode":"long_only","top_k":3,"rebalance_step":10,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = X["return_20_rank"]
    b = X["return_60_rank"]
    return fillna(minimum(a, b) + 0.25 * b, 0)
```

#### W1.2

Within-cluster winners confirmed by a strong recent close outperform when dispersion is wide.

V1 trial `52d34613b8884823bdfa97e984434f62`. The declared prediction was `dispersion:high>low` and the oracle returned `prediction_hit=false`. Construction was `{"mode":"long_only","top_k":3,"rebalance_step":10,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = X["cluster_rel_return_rank"]
    b = rolling_mean(X["close_pos_in_range"], 5)
    return fillna(a + 0.5 * b, 0)
```

#### W1.3

Fresh trading-amount expansion favors emerging medium-horizon leaders with active turnover.

V1 trial `7d6a604a5e544a4096ad0822b4c22c57`. The declared prediction was `breadth:high>low` and the oracle returned `prediction_hit=true`. Construction was `{"mode":"long_only","top_k":3,"rebalance_step":10,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = minimum(X["amount_ratio_5_20"], 2)
    b = X["return_20_rank"]
    return fillna(b + 0.5 * a + 0.25 * X["turnover_rank"], 0)
```

#### W1.4

Drawdown-resilient medium-term leaders retain relative performance in high volatility.

V1 trial `31b80ea3c27944d7b3b4184928b53f47`. The declared prediction was `volatility:high>low` and the oracle returned `prediction_hit=true`. Construction was `{"mode":"long_only","top_k":3,"rebalance_step":10,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = minimum(X["drawdown_20_rank"], X["drawdown_60_rank"])
    return fillna(a + 0.5 * X["return_60_rank"], 0)
```

#### W1.5

Wide dispersion favors recent risk-adjusted leaders while low dispersion favors established trends.

V1 trial `e0f9420c18324a8696aacf3ddee87c7d`. The declared prediction was `dispersion:high>low` and the oracle returned `prediction_hit=false`. Construction was `{"mode":"long_only","top_k":3,"rebalance_step":10,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = rolling_mean(X["vol_scaled_return"], 5)
    b = X["return_60_rank"]
    return fillna(where(X["dispersion_percentile"] > 0.5, a + 0.25 * X["cluster_rel_return_rank"], b), 0)
```

#### Complete V1 feedback

| Metric | W1.1 | W1.2 | W1.3 | W1.4 | W1.5 |
|---|---|---|---|---|---|
| `breadth_high` | [-0.12,-0.53,0.34] | [-0.26,-0.65,0.1] | [0.72,0.31,1.1] | [-0.64,-1.08,-0.26] | [-0.02,-0.52,0.38] |
| `breadth_low` | [0.1,-0.18,0.43] | [0.09,-0.19,0.34] | [-0.79,-1.11,-0.46] | [0.59,0.3,0.88] | [-0.1,-0.42,0.29] |
| `breadth_mid` | [0.04,-0.23,0.29] | [-0.03,-0.18,0.17] | [0.09,-0.19,0.42] | [-0.05,-0.31,0.26] | [-0.03,-0.36,0.25] |
| `cluster_hhi` | [0.46,0.43,0.48] | [0.48,0.46,0.51] | [0.63,0.6,0.67] | [0.57,0.53,0.62] | [0.62,0.59,0.66] |
| `commission_tax` | [0,0,0] | [0.0001,0.0001,0.0001] | [0.0001,0.0001,0.0001] | [0,0,0] | [0,0,0.0001] |
| `delay_delta` | [0.02,-0.03,0.07] | [0.1,0.03,0.17] | [0.02,-0.05,0.08] | [0.08,0.02,0.15] | [0.08,0,0.17] |
| `dispersion_high` | [-0.16,-0.58,0.32] | [-0.24,-0.58,0.07] | [-0.19,-0.64,0.28] | [-0.19,-0.69,0.26] | [-0.32,-0.75,0.06] |
| `dispersion_low` | [0.02,-0.15,0.18] | [-0.03,-0.14,0.08] | [-0.03,-0.18,0.14] | [0.02,-0.1,0.14] | [-0.02,-0.18,0.09] |
| `dispersion_mid` | [0.12,-0.13,0.38] | [0.05,-0.15,0.26] | [0.17,-0.09,0.38] | [0.08,-0.13,0.3] | [0.16,-0.11,0.43] |
| `double_cost_delta` | [-0.07,-0.09,-0.05] | [-0.08,-0.09,-0.07] | [-0.11,-0.11,-0.1] | [-0.09,-0.09,-0.08] | [-0.09,-0.09,-0.08] |
| `excess_cagr_band` | [-0.05,0,-0.15,0.15] | [-0.1,-0.05,-0.2,0.05] | [-0.05,0,-0.2,0.2] | [-0.05,0,-0.2,0.15] | [-0.1,-0.05,-0.2,0.1] |
| `excess_dd_duration_frac` | [0.9,0.25,0.9] | [0.9,0.35,0.9] | [0.9,0.25,0.9] | [0.9,0.2,0.9] | [0.9,0.4,0.9] |
| `excess_gross_sharpe` | [0.4,-0.3,1.1] | [0.2,-0.5,0.8] | [0.5,-0.2,1.3] | [0.4,-0.3,1.2] | [0.2,-0.4,0.9] |
| `excess_max_dd` | [0.55,0.25,0.71] | [0.51,0.26,0.79] | [0.51,0.3,0.78] | [0.41,0.25,0.78] | [0.61,0.32,0.87] |
| `excess_sharpe` | [0,-0.7,0.7] | [-0.4,-1.1,0.2] | [0,-0.7,0.9] | [-0.1,-1,0.7] | [-0.2,-0.8,0.5] |
| `halt_fraction` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `holding_hhi` | [0.27,0.26,0.27] | [0.32,0.31,0.32] | [0.32,0.31,0.32] | [0.3,0.3,0.31] | [0.31,0.3,0.31] |
| `holding_p25` | [5,5,5] | [4,4,4] | [3,3,4] | [4,4,4] | [4,4,4] |
| `holding_p50` | [10,9,10] | [7,7,7] | [6,6,7] | [7,7,7] | [7,7,7] |
| `holding_p75` | [32,25,43] | [10,10,10] | [9,9,10] | [10,10,13] | [10,10,12] |
| `limit_rejection` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `momentum_rank` | [0.36,0.35,0.37] | [0.37,0.34,0.4] | [0.5,0.49,0.51] | [0.45,0.43,0.47] | [0.49,0.48,0.5] |
| `monotonicity` | [0.01,-0.03,0.04] | [-0.02,-0.05,0.01] | [0,-0.03,0.03] | [0.01,-0.02,0.04] | [-0.01,-0.04,0.02] |
| `neighbor_delta` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `rank_ic_1` | [0,-0.01,0.02] | [-0.03,-0.04,-0.02] | [0,-0.01,0.02] | [0.01,-0.01,0.02] | [-0.01,-0.03,0] |
| `rank_ic_10` | [0.01,-0.02,0.04] | [0,-0.02,0.01] | [0.01,-0.02,0.05] | [0.02,-0.01,0.05] | [0,-0.03,0.03] |
| `rank_ic_20` | [0,-0.04,0.05] | [0,-0.02,0.01] | [0,-0.05,0.04] | [0.03,-0.01,0.07] | [0,-0.03,0.03] |
| `rank_ic_5` | [0,-0.02,0.03] | [-0.01,-0.03,0] | [0.01,-0.02,0.03] | [0.01,-0.01,0.03] | [-0.01,-0.03,0.01] |
| `rank_ic_60` | [0.01,-0.05,0.06] | [-0.01,-0.02,0.01] | [-0.01,-0.07,0.03] | [0.03,-0.02,0.07] | [-0.02,-0.05,0.02] |
| `slippage` | [0.0002,0.0002,0.0003] | [0.0003,0.0003,0.0004] | [0.0004,0.0004,0.0004] | [0.0004,0.0003,0.0004] | [0.0004,0.0003,0.0004] |
| `t1_retention` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `top5_weight` | [0.99,0.98,0.99] | [0.97,0.96,0.99] | [0.98,0.97,0.99] | [0.96,0.95,0.98] | [0.95,0.94,0.97] |
| `turnover` | [25.12,23.63,26.89] | [34.73,32.06,36.92] | [41.23,39.85,42.73] | [36.54,34.02,38.8] | [36.43,34.59,38.85] |
| `underwater_1_5` | [0,0,0.05] | [0,0,0] | [0,0,0.05] | [0,0,0.05] | [0,0,0] |
| `underwater_21_plus` | [0.9,0.85,0.9] | [0.9,0.9,0.9] | [0.9,0.85,0.9] | [0.9,0.85,0.9] | [0.9,0.9,0.9] |
| `underwater_6_20` | [0,0,0.05] | [0,0,0.05] | [0,0,0.05] | [0,0,0.05] | [0,0,0.05] |
| `volatility_high` | [0.02,-0.22,0.34] | [-0.09,-0.29,0.11] | [-0.09,-0.36,0.17] | [0.06,-0.28,0.32] | [0.14,-0.12,0.4] |
| `volatility_low` | [0.08,-0.18,0.33] | [-0.03,-0.22,0.18] | [0.15,-0.13,0.48] | [-0.01,-0.27,0.19] | [-0.12,-0.43,0.23] |
| `volatility_mid` | [-0.07,-0.32,0.18] | [-0.08,-0.28,0.11] | [-0.05,-0.3,0.27] | [-0.12,-0.38,0.16] | [-0.19,-0.47,0.03] |
| `volatility_rank` | [0.54,0.51,0.57] | [0.47,0.43,0.5] | [0.73,0.68,0.76] | [0.37,0.33,0.42] | [0.62,0.57,0.66] |

### Wave 2

The first wave produced no positive central excess Sharpe. W1.3 and W1.4 had opposite breadth profiles, and W1.2 had negative one-step rank IC. The second wave tested switching between the breadth-sensitive signals, buying a pullback in a leader, quieter defensive leaders, delayed trend inputs, and smoothed volume information. It also expanded the range of concentration and holding periods.

#### W2.1

Across broad advances, rotate to volume-backed leaders. Across weak breadth, rotate to drawdown-resilient leaders.

V1 trial `ad66ca8ca2bb4c90b8f826d4992318d5`. The declared prediction was `breadth:high>low` and the oracle returned `prediction_hit=false`. Construction was `{"mode":"long_only","top_k":3,"rebalance_step":20,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = X["return_20_rank"] + 0.5 * minimum(X["amount_ratio_5_20"], 2) + 0.25 * X["turnover_rank"]
    b = minimum(X["drawdown_20_rank"], X["drawdown_60_rank"]) + 0.5 * X["return_60_rank"]
    return fillna(where(X["breadth_percentile"] > 0.5, a, b), 0)
```

#### W2.2

Long-horizon leaders briefly lagging their cluster offer better entry prices for the next holding period.

V1 trial `8a6bbd0d46a44b72ac132c636b6a2fa8`. The declared prediction was `breadth:low>high` and the oracle returned `prediction_hit=false`. Construction was `{"mode":"long_only","top_k":2,"rebalance_step":5,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = X["return_60_rank"] - X["cluster_rel_return_rank"]
    return fillna(a - 0.4 * X["return_rank"], 0)
```

#### W2.3

Persistent drawdown resilience with quiet participation identifies durable defensive leaders.

V1 trial `fcfd2331bbfd442db96473338e9d6455`. The declared prediction was `breadth:low>high` and the oracle returned `prediction_hit=true`. Construction was `{"mode":"long_only","top_k":5,"rebalance_step":20,"weight_cap":0.35,"volatility_target":0.95}`.

```python
def f(X):
    a = rolling_mean(X["drawdown_60_rank"], 15)
    return fillna(a - X["turnover_rank"] - 0.5 * X["volatility_rank"], 0)
```

#### W2.4

Look through the latest five steps to hold established leaders whose short-term price has softened.

V1 trial `e7f5a55e66c44940bdfe1c1f9957349d`. The declared prediction was `dispersion:low>high` and the oracle returned `prediction_hit=true`. Construction was `{"mode":"long_only","top_k":3,"rebalance_step":20,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = shift(X["return_60_rank"], 5)
    b = shift(X["return_20_rank"], 5)
    return fillna(minimum(a, b) - 0.5 * X["return_rank"], 0)
```

#### W2.5

Smooth liquidity expansion and favor long trends with shrinking short-run volume variability.

V1 trial `8c979b75d1e84cb3bf3d0173ec49d5bb`. The declared prediction was `breadth:high>low` and the oracle returned `prediction_hit=false`. Construction was `{"mode":"long_only","top_k":5,"rebalance_step":20,"weight_cap":0.35,"volatility_target":0.95}`.

```python
def f(X):
    a = rolling_mean(minimum(X["amount_ratio_5_20"], 2), 10)
    b = rolling_mean(minimum(X["vol_ratio_5_20"], 2), 10)
    return fillna(a - b + 0.5 * X["return_60_rank"] + 0.5 * X["drawdown_60_rank"], 0)
```

#### Complete V1 feedback

| Metric | W2.1 | W2.2 | W2.3 | W2.4 | W2.5 |
|---|---|---|---|---|---|
| `breadth_high` | [-0.18,-0.54,0.24] | [0.67,0.23,1.18] | [-1.67,-2.1,-1.39] | [0.32,-0.04,0.72] | [-0.63,-1.04,-0.29] |
| `breadth_low` | [0.11,-0.28,0.44] | [-0.9,-1.33,-0.58] | [1.56,1.26,1.89] | [-0.29,-0.62,0.1] | [0.57,0.3,0.87] |
| `breadth_mid` | [0.02,-0.18,0.27] | [-0.17,-0.51,0.11] | [0.05,-0.09,0.19] | [0.06,-0.14,0.29] | [-0.02,-0.2,0.14] |
| `cluster_hhi` | [0.52,0.49,0.56] | [0.72,0.69,0.75] | [0.36,0.33,0.39] | [0.65,0.61,0.68] | [0.44,0.41,0.47] |
| `commission_tax` | [0,0,0] | [0.0001,0.0001,0.0001] | [0,0,0] | [0,0,0] | [0,0,0] |
| `delay_delta` | [0.02,-0.04,0.07] | [0.03,-0.07,0.1] | [0,-0.02,0.01] | [-0.03,-0.08,0.01] | [0,-0.02,0.04] |
| `dispersion_high` | [-0.14,-0.47,0.21] | [-0.38,-0.84,0.14] | [-0.12,-0.43,0.14] | [-0.17,-0.49,0.22] | [-0.27,-0.57,0.02] |
| `dispersion_low` | [0.08,-0.04,0.22] | [-0.06,-0.24,0.13] | [0.07,-0.04,0.18] | [-0.07,-0.17,0.07] | [0.05,-0.07,0.16] |
| `dispersion_mid` | [0.01,-0.23,0.18] | [-0.01,-0.23,0.28] | [0.02,-0.1,0.18] | [0.27,-0.01,0.47] | [0.13,-0.02,0.26] |
| `double_cost_delta` | [-0.04,-0.05,-0.04] | [-0.25,-0.26,-0.23] | [-0.03,-0.03,-0.03] | [-0.05,-0.06,-0.05] | [-0.05,-0.05,-0.05] |
| `excess_cagr_band` | [-0.05,0,-0.15,0.15] | [-0.2,-0.15,-0.3,0.05] | [-0.05,0,-0.15,0.1] | [0,0.05,-0.15,0.2] | [-0.05,0,-0.15,0.1] |
| `excess_dd_duration_frac` | [0.45,0.25,0.9] | [0.5,0.45,0.9] | [0.6,0.3,0.9] | [0.5,0.15,0.9] | [0.45,0.2,0.9] |
| `excess_gross_sharpe` | [0.2,-0.4,0.9] | [0.4,-0.2,1.1] | [0.2,-0.5,0.8] | [0.4,-0.3,1.3] | [0.3,-0.4,1.1] |
| `excess_max_dd` | [0.38,0.24,0.69] | [0.71,0.38,0.91] | [0.31,0.2,0.65] | [0.37,0.22,0.72] | [0.32,0.2,0.69] |
| `excess_sharpe` | [-0.1,-0.6,0.6] | [-0.6,-1.2,0.1] | [0,-0.7,0.6] | [0.1,-0.7,0.9] | [-0.1,-0.8,0.6] |
| `halt_fraction` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `holding_hhi` | [0.31,0.3,0.31] | [0.48,0.48,0.49] | [0.16,0.15,0.16] | [0.31,0.31,0.32] | [0.17,0.16,0.18] |
| `holding_p25` | [7,6,7] | [2,2,2] | [10,10,11] | [6,6,6] | [6,6,6] |
| `holding_p50` | [13,12,13] | [3,3,3] | [20,19,25] | [12,11,12] | [11,11,11] |
| `holding_p75` | [19,18,19] | [5,5,5] | [52,43,59] | [17,16,18] | [17,16,17] |
| `limit_rejection` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `momentum_rank` | [0.39,0.37,0.42] | [0.49,0.48,0.51] | [0.43,0.41,0.44] | [0.48,0.46,0.49] | [0.46,0.45,0.48] |
| `monotonicity` | [0,-0.03,0.03] | [0.08,0.04,0.1] | [0.03,0,0.06] | [0.07,0.04,0.1] | [0.01,-0.02,0.04] |
| `neighbor_delta` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `rank_ic_1` | [0,-0.01,0.02] | [0.04,0.03,0.05] | [0.02,0.01,0.03] | [0.04,0.03,0.05] | [0.01,0,0.01] |
| `rank_ic_10` | [0.02,-0.01,0.05] | [0.01,-0.02,0.03] | [0.03,0,0.06] | [0.01,-0.02,0.05] | [0.01,-0.02,0.03] |
| `rank_ic_20` | [0.01,-0.02,0.06] | [0,-0.03,0.03] | [0.03,0,0.06] | [-0.01,-0.04,0.03] | [0,-0.03,0.05] |
| `rank_ic_5` | [0,-0.02,0.03] | [0.01,0,0.03] | [0.02,0,0.04] | [0.02,0,0.05] | [0,-0.01,0.02] |
| `rank_ic_60` | [0.01,-0.03,0.05] | [0,-0.03,0.03] | [0.05,-0.01,0.09] | [0.01,-0.04,0.05] | [0,-0.03,0.03] |
| `slippage` | [0.0002,0.0002,0.0002] | [0.0009,0.0009,0.0009] | [0.0001,0.0001,0.0001] | [0.0002,0.0002,0.0002] | [0.0002,0.0002,0.0002] |
| `t1_retention` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `top5_weight` | [0.97,0.96,0.98] | [0.98,0.97,0.99] | [0.85,0.82,0.88] | [0.97,0.96,0.99] | [0.9,0.87,0.92] |
| `turnover` | [18.09,16.79,19.51] | [88.84,86.04,91.21] | [11.47,10.38,12.6] | [22.05,21.05,23.15] | [21.24,20.28,21.99] |
| `underwater_1_5` | [0,0,0.05] | [0,0,0] | [0,0,0.05] | [0,0,0.05] | [0,0,0.05] |
| `underwater_21_plus` | [0.9,0.85,0.9] | [0.9,0.9,0.9] | [0.9,0.85,0.9] | [0.9,0.8,0.9] | [0.9,0.85,0.9] |
| `underwater_6_20` | [0,0,0.05] | [0,0,0.05] | [0,0,0.05] | [0,0,0.1] | [0,0,0.05] |
| `volatility_high` | [-0.03,-0.28,0.23] | [-0.14,-0.43,0.16] | [-0.01,-0.22,0.17] | [0.02,-0.2,0.33] | [-0.04,-0.29,0.18] |
| `volatility_low` | [0.11,-0.07,0.29] | [-0.01,-0.37,0.33] | [-0.04,-0.24,0.12] | [0.02,-0.26,0.21] | [-0.01,-0.17,0.17] |
| `volatility_mid` | [-0.09,-0.28,0.07] | [-0.24,-0.49,0.01] | [0.02,-0.14,0.17] | [0.03,-0.15,0.21] | [0,-0.19,0.2] |
| `volatility_rank` | [0.46,0.41,0.51] | [0.7,0.66,0.73] | [0.12,0.1,0.13] | [0.62,0.58,0.67] | [0.35,0.32,0.39] |

### Wave 3

W2.4 reached a 0–5% V1 band with positive excess Sharpe. W2.2 had one-step IC of 0.04, turnover of 88.84 and a double-cost delta of −0.25. W2.3 had longer-horizon IC of 0.05 at 60 steps and turnover of 11.47. The third wave kept a twenty-step rebalance and tested different combinations of entry prices, participation, and medium-horizon leadership.

#### W3.1

A persistent prior leader with a temporary cluster-relative pullback can recover over a twenty-step hold.

V1 trial `f78c2dab7e034dddb835ecd421bc6785`. The declared prediction was `breadth:high>low` and the oracle returned `prediction_hit=true`. Construction was `{"mode":"long_only","top_k":2,"rebalance_step":20,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = rolling_mean(shift(X["return_60_rank"], 5), 10)
    b = rolling_mean(shift(X["return_20_rank"], 5), 10)
    return fillna(a + b - 0.8 * X["cluster_rel_return_rank"] - 0.5 * X["return_rank"], 0)
```

#### W3.2

Persistent long-horizon leaders that attract durable trading interest retain upside beyond short-lived bursts.

V1 trial `cf4e57f3b3ab4787ac1812d533bbc184`. The declared prediction was `breadth:high>low` and the oracle returned `prediction_hit=true`. Construction was `{"mode":"long_only","top_k":3,"rebalance_step":20,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = rolling_mean(X["turnover_rank"], 20)
    b = rolling_mean(shift(X["return_60_rank"], 5), 10)
    return fillna(a + 0.6 * b - 0.2 * X["return_rank"], 0)
```

#### W3.3

In narrow breadth favor quiet resilient leaders and in broad breadth favor prior leaders entering on a pullback.

V1 trial `5c5371a931a7440791e5807f8c009718`. The declared prediction was `breadth:low>high` and the oracle returned `prediction_hit=true`. Construction was `{"mode":"long_only","top_k":5,"rebalance_step":20,"weight_cap":0.35,"volatility_target":0.95}`.

```python
def f(X):
    a = rolling_mean(X["drawdown_60_rank"] - X["turnover_rank"], 15)
    b = minimum(shift(X["return_60_rank"], 5), shift(X["return_20_rank"], 5)) - 0.5 * X["return_rank"]
    return fillna(where(rolling_mean(X["breadth_percentile"], 10) < 0.45, a, b), 0)
```

#### W3.4

Recent leaders emerging from a weak long-horizon base capture recovery sooner than mature winners.

V1 trial `7b021f81453a435cb2585d7451f7bda0`. The declared prediction was `breadth:high>low` and the oracle returned `prediction_hit=true`. Construction was `{"mode":"long_only","top_k":3,"rebalance_step":20,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = X["return_20_rank"] - X["return_60_rank"]
    b = X["drawdown_20_rank"] - X["drawdown_60_rank"]
    return fillna(rolling_mean(a + 0.5 * b, 5) - 0.3 * X["return_rank"], 0)
```

#### W3.5

Stable long-horizon leaders with low trading intensity retain more excess return through reduced crowding.

V1 trial `0d006db2021a4b1ea518930551e8f519`. The declared prediction was `breadth:low>high` and the oracle returned `prediction_hit=false`. Construction was `{"mode":"long_only","top_k":3,"rebalance_step":20,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = rolling_mean(shift(X["return_60_rank"], 5) - X["turnover_rank"], 20)
    return fillna(a - 0.3 * X["return_rank"], 0)
```

#### Complete V1 feedback

| Metric | W3.1 | W3.2 | W3.3 | W3.4 | W3.5 |
|---|---|---|---|---|---|
| `breadth_high` | [0.75,0.39,1.17] | [0.32,-0.1,0.81] | [-0.12,-0.43,0.27] | [0.61,0.21,0.97] | [0.12,-0.27,0.4] |
| `breadth_low` | [-0.69,-0.99,-0.41] | [-0.57,-0.89,-0.22] | [-0.03,-0.39,0.24] | [-0.64,-1.05,-0.2] | [-0.18,-0.5,0.13] |
| `breadth_mid` | [0.15,-0.1,0.41] | [0.02,-0.18,0.27] | [0.06,-0.14,0.28] | [-0.09,-0.34,0.12] | [0.1,-0.06,0.27] |
| `cluster_hhi` | [0.72,0.68,0.76] | [0.59,0.56,0.63] | [0.54,0.5,0.57] | [0.71,0.67,0.75] | [0.59,0.56,0.63] |
| `commission_tax` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `delay_delta` | [-0.03,-0.09,0.04] | [0.01,-0.01,0.05] | [-0.03,-0.07,0.01] | [0.01,-0.02,0.06] | [-0.03,-0.06,0] |
| `dispersion_high` | [0.01,-0.3,0.35] | [-0.55,-0.97,-0.18] | [-0.3,-0.59,0.03] | [0.15,-0.26,0.57] | [-0.13,-0.37,0.07] |
| `dispersion_low` | [-0.11,-0.3,0.05] | [-0.07,-0.19,0.07] | [-0.02,-0.12,0.09] | [-0.19,-0.35,-0.06] | [0,-0.12,0.13] |
| `dispersion_mid` | [0.26,0.02,0.49] | [0.29,0.07,0.55] | [0.19,-0.02,0.41] | [-0.07,-0.26,0.11] | [0.13,-0.02,0.26] |
| `double_cost_delta` | [-0.06,-0.06,-0.05] | [-0.04,-0.04,-0.03] | [-0.05,-0.05,-0.05] | [-0.06,-0.06,-0.06] | [-0.04,-0.05,-0.04] |
| `excess_cagr_band` | [0,0.05,-0.1,0.2] | [-0.15,-0.1,-0.25,0.1] | [-0.05,0,-0.15,0.1] | [-0.1,-0.05,-0.2,0.05] | [-0.05,0,-0.15,0.1] |
| `excess_dd_duration_frac` | [0.45,0.15,0.9] | [0.5,0.25,0.9] | [0.5,0.3,0.9] | [0.5,0.35,0.9] | [0.5,0.25,0.9] |
| `excess_gross_sharpe` | [0.5,0,1.1] | [-0.2,-0.9,0.6] | [0.2,-0.5,1] | [0.1,-0.5,0.6] | [0.3,-0.4,0.9] |
| `excess_max_dd` | [0.4,0.24,0.65] | [0.69,0.29,0.82] | [0.44,0.27,0.69] | [0.51,0.31,0.77] | [0.35,0.19,0.61] |
| `excess_sharpe` | [0.3,-0.3,0.8] | [-0.4,-1.1,0.4] | [-0.2,-0.9,0.6] | [-0.2,-0.8,0.3] | [0,-0.7,0.6] |
| `halt_fraction` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `holding_hhi` | [0.48,0.46,0.49] | [0.31,0.3,0.32] | [0.18,0.18,0.18] | [0.32,0.31,0.33] | [0.31,0.3,0.32] |
| `holding_p25` | [6,6,6] | [8,8,9] | [6,6,6] | [6,5,6] | [8,7,8] |
| `holding_p50` | [11,11,12] | [16,15,18] | [12,12,12] | [11,11,11] | [15,14,15] |
| `holding_p75` | [17,16,18] | [32,27,37] | [18,17,18] | [16,16,16] | [24,21,27] |
| `limit_rejection` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `momentum_rank` | [0.48,0.45,0.5] | [0.48,0.46,0.5] | [0.47,0.46,0.48] | [0.48,0.46,0.5] | [0.48,0.46,0.49] |
| `monotonicity` | [0.05,0.02,0.08] | [0.03,-0.02,0.06] | [0.05,0.03,0.08] | [0.01,-0.02,0.03] | [0.02,0,0.05] |
| `neighbor_delta` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `rank_ic_1` | [0.03,0.02,0.04] | [0,0,0.01] | [0.03,0.02,0.04] | [0,-0.01,0.01] | [0.02,0.01,0.02] |
| `rank_ic_10` | [-0.01,-0.04,0.02] | [-0.01,-0.03,0.01] | [0.01,-0.02,0.03] | [0.01,-0.02,0.04] | [0,-0.03,0.03] |
| `rank_ic_20` | [-0.02,-0.06,0.02] | [-0.02,-0.04,0.01] | [0,-0.04,0.03] | [0,-0.05,0.04] | [0,-0.04,0.04] |
| `rank_ic_5` | [0,-0.02,0.02] | [-0.01,-0.02,0.01] | [0.01,-0.01,0.03] | [0.01,-0.02,0.03] | [0.01,-0.01,0.03] |
| `rank_ic_60` | [0,-0.04,0.05] | [-0.01,-0.04,0.02] | [0.02,-0.03,0.06] | [0,-0.04,0.05] | [0.02,-0.02,0.06] |
| `slippage` | [0.0002,0.0002,0.0002] | [0.0001,0.0001,0.0002] | [0.0002,0.0002,0.0002] | [0.0002,0.0002,0.0002] | [0.0002,0.0002,0.0002] |
| `t1_retention` | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] | [0,0,0] |
| `top5_weight` | [0.98,0.95,0.99] | [0.94,0.91,0.97] | [0.93,0.91,0.94] | [0.98,0.95,0.99] | [0.98,0.95,0.99] |
| `turnover` | [22.14,20.85,23.37] | [14.81,13.5,16.3] | [20.81,19.67,21.68] | [23.91,23.06,24.5] | [17.16,15.96,18.47] |
| `underwater_1_5` | [0,0,0.05] | [0,0,0] | [0,0,0.05] | [0,0,0.05] | [0,0,0.05] |
| `underwater_21_plus` | [0.9,0.8,0.9] | [0.9,0.85,0.9] | [0.9,0.85,0.9] | [0.9,0.9,0.9] | [0.9,0.85,0.9] |
| `underwater_6_20` | [0.05,0,0.1] | [0,0,0.05] | [0,0,0.05] | [0,0,0.05] | [0,0,0.05] |
| `volatility_high` | [0.1,-0.12,0.32] | [-0.17,-0.41,0.04] | [-0.06,-0.27,0.12] | [0.02,-0.3,0.23] | [0.04,-0.15,0.24] |
| `volatility_low` | [-0.01,-0.24,0.29] | [-0.05,-0.36,0.31] | [0.04,-0.17,0.31] | [-0.15,-0.3,0.02] | [0.11,-0.07,0.24] |
| `volatility_mid` | [0.07,-0.17,0.3] | [-0.03,-0.22,0.19] | [-0.06,-0.27,0.15] | [-0.03,-0.2,0.15] | [-0.11,-0.26,0.03] |
| `volatility_rank` | [0.66,0.61,0.7] | [0.59,0.53,0.65] | [0.53,0.49,0.58] | [0.6,0.56,0.64] | [0.48,0.45,0.53] |

### Wave 4

W3.1 matched the 0–5% V1 band of W2.4 and raised central Sharpe to 0.3. The last wave tested a longer pullback, a volatility adjustment, and persistent overnight leadership. These formulas and their construction choices changed together, which limits attribution of differences to any single input.

#### W4.1

Prior winners experiencing a broad pullback in both current trend and cluster rank can regain their lead.

V1 trial `74b25e843e174ff18189ae3d37215fd2`. The declared prediction was `breadth:high>low` and the oracle returned `prediction_hit=true`. Construction was `{"mode":"long_only","top_k":2,"rebalance_step":20,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = rolling_mean(shift(X["return_60_rank"], 20), 15)
    b = rolling_mean(shift(X["return_20_rank"], 20), 15)
    c = X["return_20_rank"] + X["cluster_rel_return_rank"]
    return fillna(a + b - c - 0.25 * X["return_rank"], 0)
```

#### W4.2

A leader's established trend has more room to persist when its short-run repricing and volatility are contained.

V1 trial `2c338c38fad74936874447e6084211f8`. The declared prediction was `breadth:high>low` and the oracle returned `prediction_hit=true`. Construction was `{"mode":"long_only","top_k":3,"rebalance_step":20,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = rolling_mean(shift(X["return_60_rank"], 5) + shift(X["return_20_rank"], 5), 10)
    b = X["cluster_rel_return_rank"] + 0.5 * X["return_rank"]
    return fillna(a - b - 0.5 * X["volatility_rank"], 0)
```

#### W4.3

Overnight leadership that persists across several rebalances can identify durable demand despite a recent cluster-relative pullback.

V1 trial `6388f7b8c99a42e2af606d5b540df124`. The declared prediction was `breadth:high>low` and the oracle returned `prediction_hit=false`. Construction was `{"mode":"long_only","top_k":2,"rebalance_step":20,"weight_cap":0.5,"volatility_target":0.95}`.

```python
def f(X):
    a = rolling_mean(X["gap_return_rank"], 60)
    b = rolling_mean(shift(X["return_60_rank"], 5), 10)
    return fillna(5 * a + 0.5 * b - 0.5 * X["cluster_rel_return_rank"] - 0.25 * X["return_rank"], 0)
```

#### Complete V1 feedback

| Metric | W4.1 | W4.2 | W4.3 |
|---|---|---|---|
| `breadth_high` | [0.51,0.08,1.06] | [0.09,-0.23,0.42] | [-0.35,-0.68,0.06] |
| `breadth_low` | [-0.48,-1.04,-0.02] | [-0.1,-0.34,0.23] | [0.47,0.05,0.84] |
| `breadth_mid` | [-0.06,-0.36,0.13] | [0.04,-0.13,0.26] | [0.1,-0.03,0.26] |
| `cluster_hhi` | [0.76,0.71,0.8] | [0.59,0.55,0.63] | [0.56,0.51,0.6] |
| `commission_tax` | [0,0,0] | [0,0,0] | [0,0,0] |
| `delay_delta` | [0.02,-0.03,0.07] | [-0.01,-0.06,0.03] | [-0.02,-0.04,0] |
| `dispersion_high` | [0,-0.44,0.51] | [-0.22,-0.5,0.05] | [0.04,-0.22,0.37] |
| `dispersion_low` | [-0.17,-0.36,0.02] | [-0.09,-0.21,0.01] | [0.01,-0.12,0.12] |
| `dispersion_mid` | [0.11,-0.14,0.33] | [0.29,0.11,0.5] | [0.18,0,0.33] |
| `double_cost_delta` | [-0.06,-0.06,-0.05] | [-0.06,-0.06,-0.05] | [-0.03,-0.03,-0.02] |
| `excess_cagr_band` | [-0.05,0,-0.2,0.15] | [-0.05,0,-0.1,0.15] | [0.05,0.1,-0.05,0.25] |
| `excess_dd_duration_frac` | [0.5,0.3,0.9] | [0.5,0.2,0.9] | [0.4,0.15,0.9] |
| `excess_gross_sharpe` | [0.2,-0.5,0.9] | [0.4,-0.2,1] | [0.7,0,1.4] |
| `excess_max_dd` | [0.68,0.33,0.83] | [0.32,0.22,0.6] | [0.28,0.17,0.46] |
| `excess_sharpe` | [-0.1,-0.8,0.6] | [0,-0.5,0.7] | [0.5,-0.2,1.2] |
| `halt_fraction` | [0,0,0] | [0,0,0] | [0,0,0] |
| `holding_hhi` | [0.47,0.45,0.48] | [0.31,0.3,0.32] | [0.43,0.41,0.45] |
| `holding_p25` | [6,6,6] | [6,6,6] | [9,9,10] |
| `holding_p50` | [11,11,12] | [11,11,12] | [18,17,20] |
| `holding_p75` | [17,16,17] | [17,16,18] | [120,62,120] |
| `limit_rejection` | [0,0,0] | [0,0,0] | [0,0,0] |
| `momentum_rank` | [0.46,0.43,0.48] | [0.47,0.45,0.49] | [0.38,0.35,0.41] |
| `monotonicity` | [0.04,0,0.07] | [0.06,0.03,0.09] | [0,-0.04,0.04] |
| `neighbor_delta` | [0,0,0] | [0,0,0] | [0,0,0] |
| `rank_ic_1` | [0.02,0.01,0.03] | [0.04,0.03,0.05] | [0.01,0,0.02] |
| `rank_ic_10` | [-0.01,-0.05,0.03] | [0,-0.03,0.02] | [0,-0.02,0.02] |
| `rank_ic_20` | [0,-0.04,0.04] | [-0.01,-0.05,0.03] | [0,-0.02,0.02] |
| `rank_ic_5` | [0,-0.02,0.03] | [0.01,-0.01,0.03] | [0,-0.01,0.02] |
| `rank_ic_60` | [0.02,-0.04,0.07] | [0.01,-0.04,0.06] | [0.02,-0.01,0.05] |
| `slippage` | [0.0002,0.0002,0.0002] | [0.0002,0.0002,0.0002] | [0.0001,0.0001,0.0001] |
| `t1_retention` | [0,0,0] | [0,0,0] | [0,0,0] |
| `top5_weight` | [0.97,0.93,0.99] | [0.96,0.93,0.98] | [0.96,0.92,0.99] |
| `turnover` | [22.06,20.82,23.29] | [21.87,20.5,22.88] | [12.78,11.05,14.61] |
| `underwater_1_5` | [0,0,0.05] | [0,0,0.05] | [0.05,0,0.05] |
| `underwater_21_plus` | [0.9,0.85,0.9] | [0.9,0.85,0.9] | [0.9,0.75,0.9] |
| `underwater_6_20` | [0,0,0.05] | [0,0,0.05] | [0.05,0,0.15] |
| `volatility_high` | [0.2,-0.08,0.48] | [0.05,-0.17,0.23] | [0.14,-0.02,0.37] |
| `volatility_low` | [-0.18,-0.48,0.07] | [0.05,-0.17,0.28] | [0.02,-0.16,0.19] |
| `volatility_mid` | [-0.11,-0.4,0.16] | [-0.07,-0.21,0.15] | [0.06,-0.1,0.24] |
| `volatility_rank` | [0.58,0.54,0.63] | [0.52,0.47,0.57] | [0.32,0.27,0.36] |
