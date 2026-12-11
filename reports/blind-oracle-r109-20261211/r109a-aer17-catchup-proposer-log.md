# r109a-aer17-catchup 盲提案日志

仅使用 blind-r109a 五个公共接口；仅本日志可写。历史新颖性未知，全部窗口 contaminated_retest。禁止将公开分箱反馈解释为精确收益、私有结果或正式替代资格。

## 固定合同

V1 18 槽（包括原样 P00），V2 6 个不同 V1 定义的原样重放。只研究横截面选择；safe、regime switches、构造、10 步调仓固定。P00 中央定义 SHA（Root 提供）：681ff9c27bdfa8988ebaa355cf70ab74df291f8b7a101a4e2c17381a0b692c14。V1 完成必须暂停；六个 V2 由 Root 按中央 SHA 排序选择。工具未披露时间戳，日志不自行读取时钟。

## 初始 schema 与预算

```json
{
  "schema": {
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
  "budget": {
    "status": "fulfilled",
    "value": {
      "content": [
        {
          "type": "text",
          "text": "{\"remaining\": {\"V1\": 18, \"V2\": 6}, \"C5\": 746, \"V0\": \"unlimited\"}"
        }
      ]
    }
  }
}
```

## 完整可恢复提交

每项 payload 保留 construction、hypothesis、regime_prediction、signal_code 四个字段。signal_code JSON 字符串无末尾换行。

### P00

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add synchronous five-step improvements in cluster-relative return rank and traded-amount change rank, signed by close position. Tests new local relative-strength initiation within a cluster rather than persistent cross-sectional leadership or broad cash timing. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
  "regime_prediction": "dispersion:high>low",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    j = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    a = fillna(maximum(X['amount_ratio_5_20'] - shift(X['amount_ratio_5_20'],5),0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * j * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P01

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Medium-term lag depth times positive five-step market-rank recovery. Replaces the two persistent leadership levels with a signed historical lag exposure activated only by improvement; tests rotation from the lagging half toward peers. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - shift(X['return_20_rank'],5),0.0),0.0)\n    gain = fillna(maximum(X['return_20_rank'] - shift(X['return_20_rank'],5),0.0),0.0)\n    off = 8.0 * lag * gain - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P02

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Sixty-step laggards gaining within their own cluster. Replaces persistent market leadership with medium-term lag times local rank migration, testing sector-local catch-up rather than a broad leader rally. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    off = 8.0 * lag * gain - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P03

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Recovery breadth in time: a previously weak twenty-step rank followed by persistent above-peer daily ranks and positive ten-step rank migration. Tests sustained catch-up participation rather than a single jump; leadership levels are replaced. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - shift(X['return_20_rank'],10),0.0),0.0)\n    gain = fillna(maximum(X['return_20_rank'] - shift(X['return_20_rank'],10),0.0),0.0)\n    persist = fillna(maximum(rolling_mean(2.0 * X['return_rank'] - 1.0,5),0.0),0.0)\n    off = 12.0 * lag * gain * persist - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P04

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Joint price-damage repair and peer-rank recovery in medium-term laggards. Tests rehabilitation of damaged assets, requiring both improving drawdown rank and improving return rank; leadership levels are replaced. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['return_20_rank'] - shift(X['return_20_rank'],5),0.0),0.0)\n    repair = fillna(maximum(X['drawdown_20_rank'] - shift(X['drawdown_20_rank'],5),0.0),0.0)\n    off = 12.0 * lag * minimum(gain,repair) - X['volatility_rank'] + X['drawdown_60_rank'] + p\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

## 公开回执与反馈（增量）

```json
{
  "P00": {
    "trial_id": "bc40e9a85be240cc9a9cee9ba0630427",
    "response": {
      "content": [
        {
          "type": "text",
          "text": "{\"trial_id\": \"bc40e9a85be240cc9a9cee9ba0630427\"}"
        }
      ]
    },
    "feedback": {
      "content": [
        {
          "type": "text",
          "text": "{\"metrics\": {\"breadth_high\": [-0.63, -0.86, -0.47], \"breadth_low\": [0.87, 0.62, 1.07], \"breadth_mid\": [0.23, 0.07, 0.44], \"cluster_hhi\": [0.56, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.11, -0.15, 0.31], \"dispersion_low\": [0.14, 0.05, 0.25], \"dispersion_mid\": [0.24, 0.11, 0.38], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.0, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.6], \"excess_gross_sharpe\": [1.3, 0.4, 1.9], \"excess_max_dd\": [0.14, 0.11, 0.32], \"excess_sharpe\": [1.2, 0.3, 1.8], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [25.0, 21.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, -0.01, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.25, 20.08, 25.33], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.75, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, -0.06, 0.36], \"volatility_low\": [0.22, 0.06, 0.39], \"volatility_mid\": [0.13, -0.01, 0.28], \"volatility_rank\": [0.28, 0.25, 0.3]}, \"prediction_hit\": false}"
        }
      ]
    }
  }
}
```

## Wave 1 结果与 Wave 2 冻结

P01–P04 全部低于 P00 的 CAGR 档位下界 0.15 与 Sharpe 首值 1.2。P03 的持续参与相对较好（0.10/1.0），仍未超越继承控制。P02 的离散度预测命中不足以挽救整体退化。直接替换领导水平项未获支持；下一波保留领导水平，只改变追赶增量。amount_ratio_5_20 和 vol_ratio_5_20 均按排名特征解释。

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "31f299cba7c546a08ef34c0a4a76e28e",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.87,
            -0.41
          ],
          "breadth_low": [
            0.78,
            0.6,
            0.99
          ],
          "breadth_mid": [
            0.13,
            -0.06,
            0.27
          ],
          "cluster_hhi": [
            0.56,
            0.53,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.01,
            -0.03,
            0.02
          ],
          "dispersion_high": [
            0.04,
            -0.22,
            0.25
          ],
          "dispersion_low": [
            0.12,
            0.05,
            0.22
          ],
          "dispersion_mid": [
            0.15,
            0.03,
            0.26
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.05,
            0.1,
            -0.05,
            0.2
          ],
          "excess_dd_duration_frac": [
            0.3,
            0.1,
            0.65
          ],
          "excess_gross_sharpe": [
            0.9,
            0.1,
            1.5
          ],
          "excess_max_dd": [
            0.22,
            0.14,
            0.37
          ],
          "excess_sharpe": [
            0.8,
            0,
            1.4
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            5,
            5,
            6
          ],
          "holding_p50": [
            10,
            9,
            12
          ],
          "holding_p75": [
            21,
            18,
            27
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.54,
            0.52,
            0.55
          ],
          "monotonicity": [
            0.05,
            0.02,
            0.08
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            0.02,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0.02,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            0,
            0.11
          ],
          "rank_ic_5": [
            0.05,
            0.01,
            0.08
          ],
          "rank_ic_60": [
            0.07,
            0.01,
            0.13
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            1
          ],
          "turnover": [
            26.05,
            23.22,
            28.92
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
            -0.13,
            0.27
          ],
          "volatility_low": [
            0.19,
            0.02,
            0.38
          ],
          "volatility_mid": [
            0.05,
            -0.1,
            0.2
          ],
          "volatility_rank": [
            0.25,
            0.23,
            0.28
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 1,
      "trial_id": "a9c0e1a1e46a4891aae670c2e8f39311",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.64,
            -0.92,
            -0.42
          ],
          "breadth_low": [
            0.76,
            0.59,
            0.97
          ],
          "breadth_mid": [
            0.12,
            -0.07,
            0.31
          ],
          "cluster_hhi": [
            0.55,
            0.53,
            0.56
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.06,
            0
          ],
          "dispersion_high": [
            0.12,
            -0.1,
            0.35
          ],
          "dispersion_low": [
            0.09,
            -0.03,
            0.15
          ],
          "dispersion_mid": [
            0.06,
            -0.05,
            0.21
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.05,
            0.1,
            -0.05,
            0.25
          ],
          "excess_dd_duration_frac": [
            0.2,
            0.1,
            0.85
          ],
          "excess_gross_sharpe": [
            0.8,
            0.1,
            1.6
          ],
          "excess_max_dd": [
            0.19,
            0.12,
            0.4
          ],
          "excess_sharpe": [
            0.7,
            0,
            1.5
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            5,
            5,
            6
          ],
          "holding_p50": [
            10,
            9,
            11
          ],
          "holding_p75": [
            23,
            19,
            28
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.54,
            0.53,
            0.56
          ],
          "monotonicity": [
            0.05,
            0.03,
            0.08
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            0.03,
            0.01,
            0.05
          ],
          "rank_ic_10": [
            0.06,
            0.01,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            -0.01,
            0.12
          ],
          "rank_ic_5": [
            0.05,
            0.01,
            0.09
          ],
          "rank_ic_60": [
            0.06,
            0,
            0.12
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            1
          ],
          "turnover": [
            26.64,
            23.27,
            29.48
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
            0.1,
            -0.13,
            0.3
          ],
          "volatility_low": [
            0.1,
            -0.04,
            0.28
          ],
          "volatility_mid": [
            0.07,
            -0.08,
            0.24
          ],
          "volatility_rank": [
            0.27,
            0.24,
            0.29
          ]
        },
        "prediction_hit": true
      }
    },
    {
      "index": 2,
      "trial_id": "1b336fb53a2c4d41a2a39c98586bba97",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.94,
            -0.36
          ],
          "breadth_low": [
            0.86,
            0.69,
            1.07
          ],
          "breadth_mid": [
            0.18,
            0.01,
            0.33
          ],
          "cluster_hhi": [
            0.55,
            0.52,
            0.57
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.05,
            0.02
          ],
          "dispersion_high": [
            0.11,
            -0.17,
            0.33
          ],
          "dispersion_low": [
            0.17,
            0.05,
            0.25
          ],
          "dispersion_mid": [
            0.16,
            0.03,
            0.31
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.3
          ],
          "excess_dd_duration_frac": [
            0.3,
            0.1,
            0.9
          ],
          "excess_gross_sharpe": [
            1.1,
            0.3,
            1.8
          ],
          "excess_max_dd": [
            0.2,
            0.13,
            0.36
          ],
          "excess_sharpe": [
            1,
            0.3,
            1.7
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            6
          ],
          "holding_p50": [
            12,
            10,
            14
          ],
          "holding_p75": [
            25,
            21,
            29
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.56
          ],
          "monotonicity": [
            0.05,
            0.03,
            0.07
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            0.02,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0.02,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            0,
            0.11
          ],
          "rank_ic_5": [
            0.05,
            0.02,
            0.08
          ],
          "rank_ic_60": [
            0.07,
            0.01,
            0.14
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            1
          ],
          "turnover": [
            23.26,
            20.89,
            25.72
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
            0.13,
            -0.06,
            0.32
          ],
          "volatility_low": [
            0.2,
            0.05,
            0.38
          ],
          "volatility_mid": [
            0.11,
            -0.02,
            0.24
          ],
          "volatility_rank": [
            0.24,
            0.22,
            0.26
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 3,
      "trial_id": "78b8f03e39464265a26b91513ec82632",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.66,
            -0.87,
            -0.4
          ],
          "breadth_low": [
            0.79,
            0.58,
            1.02
          ],
          "breadth_mid": [
            0.11,
            -0.05,
            0.31
          ],
          "cluster_hhi": [
            0.56,
            0.54,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.01,
            -0.04,
            0.02
          ],
          "dispersion_high": [
            0.06,
            -0.15,
            0.32
          ],
          "dispersion_low": [
            0.11,
            0.03,
            0.18
          ],
          "dispersion_mid": [
            0.11,
            0,
            0.25
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.05,
            0.1,
            0,
            0.25
          ],
          "excess_dd_duration_frac": [
            0.15,
            0.15,
            0.8
          ],
          "excess_gross_sharpe": [
            0.8,
            0.2,
            1.6
          ],
          "excess_max_dd": [
            0.18,
            0.13,
            0.37
          ],
          "excess_sharpe": [
            0.7,
            0.1,
            1.5
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            5,
            5,
            6
          ],
          "holding_p50": [
            10,
            10,
            13
          ],
          "holding_p75": [
            23,
            20,
            28
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.54,
            0.53,
            0.56
          ],
          "monotonicity": [
            0.05,
            0.03,
            0.08
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            0.03,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0.02,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            0.01,
            0.12
          ],
          "rank_ic_5": [
            0.05,
            0.02,
            0.08
          ],
          "rank_ic_60": [
            0.07,
            0.02,
            0.13
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.97,
            1
          ],
          "turnover": [
            24.71,
            22.34,
            27.19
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
            0.12,
            -0.05,
            0.3
          ],
          "volatility_low": [
            0.12,
            -0.04,
            0.29
          ],
          "volatility_mid": [
            0.05,
            -0.08,
            0.19
          ],
          "volatility_rank": [
            0.24,
            0.22,
            0.27
          ]
        },
        "prediction_hit": false
      }
    }
  ]
}
```

### P05

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Lagged accumulation: retain leader levels and replace the P00 increment by medium-term lag depth times cluster-rank improvement, increasing traded-amount ratio rank and a positive close. Tests renewed sponsorship of laggards, not volume leadership alone. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - shift(X['return_20_rank'],5),0.0),0.0)\n    gain = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    flow = fillna(maximum(X['amount_ratio_5_20'] - shift(X['amount_ratio_5_20'],5),0.0),0.0)\n    close = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 16.0 * lag * gain * flow * close\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P06

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Orderly rehabilitation: retain leader levels and replace the P00 increment by medium-term lag times improving market rank while the ranked short-to-long volatility ratio contracts. Tests catch-up as risk normalizes, distinct from expanding-volume sponsorship. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['return_20_rank'] - shift(X['return_20_rank'],5),0.0),0.0)\n    quiet = fillna(maximum(shift(X['vol_ratio_5_20'],5) - X['vol_ratio_5_20'],0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 16.0 * lag * gain * quiet\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P07

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Intraday repair without gap chasing: retain leader levels and replace the P00 increment by medium-term lag times cluster-rank recovery, positive closing strength and a below-median gap-return rank. Tests recovery through the trading session rather than overnight repricing. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    repair = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0) * maximum(0.5 - X['gap_return_rank'],0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 16.0 * lag * gain * repair\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P08

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Accelerating rank migration: retain leader levels and replace the P00 increment by historical medium-term lag, positive recent market-rank gain and positive acceleration versus the preceding five steps. Tests newly accelerating catch-up rather than persistence of an established trend. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - shift(X['return_20_rank'],10),0.0),0.0)\n    now = fillna(X['return_20_rank'] - shift(X['return_20_rank'],5),0.0)\n    prior = fillna(shift(X['return_20_rank'],5) - shift(X['return_20_rank'],10),0.0)\n    catch = maximum(now,0.0) * maximum(now - prior,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 16.0 * lag * catch\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P09

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Closing the contemporaneous peer deficit: retain leader levels and replace the P00 increment by historical underperformance versus the cross-sectional mean and current rank improvement exceeding the mean rank change. Tests relative convergence and removes common movement from the catch-up term. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    old = shift(X['return_20_rank'],5)\n    lag = fillna(maximum(cs_mean(old) - old,0.0),0.0)\n    change = fillna(X['return_20_rank'] - old,0.0)\n    gain = maximum(change,0.0) * maximum(change - cs_mean(change),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 16.0 * lag * gain\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

## Wave 2 结果与 Wave 3 冻结

P05 和 P07 与 P00 同为 0.15/1.2，未达到严格超过；P06 CAGR 同档但 Sharpe 降至 1.1；P08/P09 降至 0.10/1.0。五项均未命中预注册离散度排序。公开分箱不能认定精确相等，也不能用区间端点替代约定排序字段。下一波检验中位数重入、市场与簇双尺度一致、相对下行消退，并为 P07 设置逐项配对的负号反例 P13。

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "aa45becc680b41759943772b12324a46",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.86,
            -0.4
          ],
          "breadth_low": [
            0.87,
            0.67,
            1.03
          ],
          "breadth_mid": [
            0.23,
            0.02,
            0.42
          ],
          "cluster_hhi": [
            0.56,
            0.54,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.05,
            0.02
          ],
          "dispersion_high": [
            0.11,
            -0.16,
            0.43
          ],
          "dispersion_low": [
            0.14,
            0.04,
            0.24
          ],
          "dispersion_mid": [
            0.23,
            0.1,
            0.34
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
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
            0.55
          ],
          "excess_gross_sharpe": [
            1.2,
            0.5,
            2
          ],
          "excess_max_dd": [
            0.14,
            0.11,
            0.3
          ],
          "excess_sharpe": [
            1.2,
            0.4,
            1.9
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            6
          ],
          "holding_p50": [
            12,
            10,
            14
          ],
          "holding_p75": [
            25,
            20,
            29
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.56
          ],
          "monotonicity": [
            0.05,
            0.02,
            0.07
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            0.03,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            -0.01,
            0.12
          ],
          "rank_ic_5": [
            0.04,
            0.01,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            0,
            0.13
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            0.99
          ],
          "turnover": [
            23.11,
            20.11,
            25.87
          ],
          "underwater_1_5": [
            0.05,
            0,
            0.1
          ],
          "underwater_21_plus": [
            0.75,
            0.6,
            0.9
          ],
          "underwater_6_20": [
            0.1,
            0.05,
            0.2
          ],
          "volatility_high": [
            0.16,
            -0.06,
            0.35
          ],
          "volatility_low": [
            0.21,
            0.01,
            0.36
          ],
          "volatility_mid": [
            0.12,
            -0.02,
            0.27
          ],
          "volatility_rank": [
            0.28,
            0.24,
            0.31
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 1,
      "trial_id": "b4347881858b4a62861d244ce93fbcf6",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.83,
            -0.4
          ],
          "breadth_low": [
            0.87,
            0.68,
            1.09
          ],
          "breadth_mid": [
            0.23,
            0.06,
            0.41
          ],
          "cluster_hhi": [
            0.56,
            0.54,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.05,
            0.01
          ],
          "dispersion_high": [
            0.11,
            -0.15,
            0.36
          ],
          "dispersion_low": [
            0.14,
            0.04,
            0.25
          ],
          "dispersion_mid": [
            0.23,
            0.08,
            0.39
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.15,
            0.2,
            0.05,
            0.35
          ],
          "excess_dd_duration_frac": [
            0.15,
            0.05,
            0.45
          ],
          "excess_gross_sharpe": [
            1.2,
            0.5,
            2.1
          ],
          "excess_max_dd": [
            0.14,
            0.11,
            0.28
          ],
          "excess_sharpe": [
            1.1,
            0.4,
            2
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            6
          ],
          "holding_p50": [
            12,
            10,
            14
          ],
          "holding_p75": [
            25,
            22,
            29
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.56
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
            0.02,
            0.01,
            0.05
          ],
          "rank_ic_10": [
            0.06,
            0.01,
            0.1
          ],
          "rank_ic_20": [
            0.06,
            0,
            0.12
          ],
          "rank_ic_5": [
            0.04,
            0.01,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            0.01,
            0.13
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            1
          ],
          "turnover": [
            23.26,
            20.76,
            26.03
          ],
          "underwater_1_5": [
            0.05,
            0,
            0.1
          ],
          "underwater_21_plus": [
            0.8,
            0.55,
            0.9
          ],
          "underwater_6_20": [
            0.1,
            0.05,
            0.2
          ],
          "volatility_high": [
            0.16,
            -0.02,
            0.39
          ],
          "volatility_low": [
            0.21,
            0.05,
            0.44
          ],
          "volatility_mid": [
            0.12,
            -0.02,
            0.24
          ],
          "volatility_rank": [
            0.28,
            0.25,
            0.31
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 2,
      "trial_id": "1d7e5fba10f0480b8d4fa58d5d03048a",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.84,
            -0.4
          ],
          "breadth_low": [
            0.87,
            0.68,
            1.07
          ],
          "breadth_mid": [
            0.23,
            0.04,
            0.42
          ],
          "cluster_hhi": [
            0.56,
            0.53,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.05,
            0.02
          ],
          "dispersion_high": [
            0.11,
            -0.1,
            0.36
          ],
          "dispersion_low": [
            0.14,
            0.04,
            0.22
          ],
          "dispersion_mid": [
            0.23,
            0.06,
            0.36
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.15,
            0.2,
            0.05,
            0.3
          ],
          "excess_dd_duration_frac": [
            0.15,
            0.1,
            0.5
          ],
          "excess_gross_sharpe": [
            1.2,
            0.6,
            1.9
          ],
          "excess_max_dd": [
            0.14,
            0.12,
            0.31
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
            0.49,
            0.47,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            7
          ],
          "holding_p50": [
            12,
            10,
            15
          ],
          "holding_p75": [
            25,
            21,
            30
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.56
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
            0.03,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0.02,
            0.1
          ],
          "rank_ic_20": [
            0.06,
            -0.01,
            0.12
          ],
          "rank_ic_5": [
            0.04,
            0.01,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            0.01,
            0.12
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.95,
            1
          ],
          "turnover": [
            23.11,
            19.59,
            25.65
          ],
          "underwater_1_5": [
            0.05,
            0,
            0.1
          ],
          "underwater_21_plus": [
            0.75,
            0.6,
            0.9
          ],
          "underwater_6_20": [
            0.1,
            0,
            0.2
          ],
          "volatility_high": [
            0.16,
            -0.04,
            0.36
          ],
          "volatility_low": [
            0.21,
            0.06,
            0.41
          ],
          "volatility_mid": [
            0.12,
            -0.01,
            0.23
          ],
          "volatility_rank": [
            0.28,
            0.25,
            0.3
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 3,
      "trial_id": "212bac939e2d4516a9e9242a1e9ab6da",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.89,
            -0.4
          ],
          "breadth_low": [
            0.85,
            0.63,
            1.02
          ],
          "breadth_mid": [
            0.19,
            0.01,
            0.37
          ],
          "cluster_hhi": [
            0.56,
            0.54,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.01,
            -0.05,
            0.02
          ],
          "dispersion_high": [
            0.09,
            -0.22,
            0.32
          ],
          "dispersion_low": [
            0.14,
            0.08,
            0.24
          ],
          "dispersion_mid": [
            0.19,
            0.01,
            0.33
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.3
          ],
          "excess_dd_duration_frac": [
            0.3,
            0.1,
            0.8
          ],
          "excess_gross_sharpe": [
            1.1,
            0.3,
            1.8
          ],
          "excess_max_dd": [
            0.23,
            0.13,
            0.38
          ],
          "excess_sharpe": [
            1,
            0.2,
            1.7
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            6
          ],
          "holding_p50": [
            11,
            10,
            14
          ],
          "holding_p75": [
            24,
            20,
            29
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.56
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
            0.02,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0.02,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            0.01,
            0.13
          ],
          "rank_ic_5": [
            0.05,
            0.02,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            0.01,
            0.13
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            1
          ],
          "turnover": [
            23.98,
            21.34,
            27.33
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
            0.1,
            0,
            0.15
          ],
          "volatility_high": [
            0.16,
            -0.04,
            0.34
          ],
          "volatility_low": [
            0.18,
            0.02,
            0.38
          ],
          "volatility_mid": [
            0.09,
            -0.06,
            0.21
          ],
          "volatility_rank": [
            0.28,
            0.25,
            0.31
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 4,
      "trial_id": "2107bf858b234caf9cf2c3596b80d65e",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.64,
            -0.84,
            -0.43
          ],
          "breadth_low": [
            0.83,
            0.65,
            1.04
          ],
          "breadth_mid": [
            0.19,
            0.05,
            0.37
          ],
          "cluster_hhi": [
            0.56,
            0.54,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.01,
            -0.04,
            0.03
          ],
          "dispersion_high": [
            0.08,
            -0.14,
            0.32
          ],
          "dispersion_low": [
            0.16,
            0.06,
            0.25
          ],
          "dispersion_mid": [
            0.18,
            0.02,
            0.31
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.1,
            0.15,
            0,
            0.25
          ],
          "excess_dd_duration_frac": [
            0.35,
            0.1,
            0.6
          ],
          "excess_gross_sharpe": [
            1.1,
            0.3,
            1.7
          ],
          "excess_max_dd": [
            0.23,
            0.12,
            0.33
          ],
          "excess_sharpe": [
            1,
            0.2,
            1.7
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            5,
            5,
            6
          ],
          "holding_p50": [
            11,
            10,
            13
          ],
          "holding_p75": [
            24,
            20,
            28
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.56
          ],
          "monotonicity": [
            0.05,
            0.02,
            0.08
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            0.02,
            0,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0.01,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            0,
            0.13
          ],
          "rank_ic_5": [
            0.05,
            0.01,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            0,
            0.13
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            1
          ],
          "turnover": [
            24.56,
            21.7,
            27.54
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
            0.1,
            0,
            0.15
          ],
          "volatility_high": [
            0.16,
            -0.03,
            0.35
          ],
          "volatility_low": [
            0.16,
            0.02,
            0.41
          ],
          "volatility_mid": [
            0.09,
            -0.02,
            0.23
          ],
          "volatility_rank": [
            0.29,
            0.26,
            0.32
          ]
        },
        "prediction_hit": false
      }
    }
  ]
}
```

### P10

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Peer-median re-entry: retain leader levels and replace the P00 increment by a medium-term laggard crossing from below to above its cluster median, weighted by positive market-rank recovery. Tests a discrete restoration of competitive position rather than the magnitude of ordinary rank drift. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['return_20_rank'] - shift(X['return_20_rank'],5),0.0),0.0)\n    crossed = where(shift(X['cluster_rel_return_rank'],5) < 0.5,where(X['cluster_rel_return_rank'] > 0.5,1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 8.0 * lag * gain * crossed\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P11

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Two-scale catch-up agreement: retain leader levels and replace the P00 increment by medium-term lag times the smaller of positive market-rank and cluster-rank gains. Tests broad and local recovery occurring together and rejects rotations explained only by a rising cluster. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - shift(X['return_20_rank'],5),0.0),0.0)\n    market = fillna(maximum(X['return_20_rank'] - shift(X['return_20_rank'],5),0.0),0.0)\n    local = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 8.0 * lag * minimum(market,local)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P12

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Fading relative downside: retain leader levels and replace the P00 increment by medium-term lag and improving market rank, confirmed by a decrease in five-step average below-peer daily-rank shortfall. Tests selling exhaustion rather than upside burst strength. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['return_20_rank'] - shift(X['return_20_rank'],5),0.0),0.0)\n    downside = rolling_mean(maximum(0.5 - X['return_rank'],0.0),5)\n    heal = fillna(maximum(shift(downside,5) - downside,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 16.0 * lag * gain * heal\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P13

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Directional falsifier paired exactly to P07: subtract instead of add the same medium-term-lag, improving-cluster-rank, positive-close and weak-gap catch-up term. Tests whether avoiding apparent intraday repair is as good as rewarding it; equality or superiority contradicts the claimed selection mechanism. This is a falsifier control, not an additional independent mechanism. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    repair = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0) * maximum(0.5 - X['gap_return_rank'],0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 16.0 * lag * gain * repair\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

## Wave 3 结果与 Wave 4 冻结

P10/P12 同 P00 为 0.15/1.2；P11 Sharpe 降至 1.1。P13 负号反例也为 0.15/1.2，与 P07 同公开档，因而反馈分辨率内没有支持盘中修复方向的证据。最后四槽覆盖长短周期恢复、连续阶梯追赶、低日内分歧下的追赶，以及完全保留 P00 后的兼容增量；P17 明确为组合变体，不冒充独立机制。预注册排序不改。

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "795e5c5f686e45d2aa6039f6324c6824",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.88,
            -0.45
          ],
          "breadth_low": [
            0.88,
            0.71,
            1.1
          ],
          "breadth_mid": [
            0.22,
            0.03,
            0.41
          ],
          "cluster_hhi": [
            0.56,
            0.53,
            0.59
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.05,
            0.02
          ],
          "dispersion_high": [
            0.12,
            -0.09,
            0.36
          ],
          "dispersion_low": [
            0.14,
            0.03,
            0.24
          ],
          "dispersion_mid": [
            0.22,
            0.08,
            0.36
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.15,
            0.2,
            0.05,
            0.3
          ],
          "excess_dd_duration_frac": [
            0.15,
            0.1,
            0.45
          ],
          "excess_gross_sharpe": [
            1.2,
            0.6,
            1.9
          ],
          "excess_max_dd": [
            0.14,
            0.11,
            0.32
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
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            7
          ],
          "holding_p50": [
            12,
            10,
            14
          ],
          "holding_p75": [
            25,
            21,
            29
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.56
          ],
          "monotonicity": [
            0.05,
            0.02,
            0.08
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            0.02,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0.01,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            0,
            0.14
          ],
          "rank_ic_5": [
            0.04,
            0.02,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            0,
            0.13
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            1
          ],
          "turnover": [
            23.27,
            19.85,
            25.81
          ],
          "underwater_1_5": [
            0.05,
            0,
            0.1
          ],
          "underwater_21_plus": [
            0.75,
            0.6,
            0.9
          ],
          "underwater_6_20": [
            0.1,
            0,
            0.2
          ],
          "volatility_high": [
            0.16,
            -0.03,
            0.34
          ],
          "volatility_low": [
            0.21,
            0.05,
            0.42
          ],
          "volatility_mid": [
            0.12,
            -0.01,
            0.26
          ],
          "volatility_rank": [
            0.28,
            0.25,
            0.3
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 1,
      "trial_id": "22f84c5693d14e2fa6b3ee20bee2b097",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.82,
            -0.49
          ],
          "breadth_low": [
            0.88,
            0.64,
            1.09
          ],
          "breadth_mid": [
            0.21,
            0.04,
            0.39
          ],
          "cluster_hhi": [
            0.55,
            0.53,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.05,
            0.01
          ],
          "dispersion_high": [
            0.09,
            -0.11,
            0.32
          ],
          "dispersion_low": [
            0.14,
            0.04,
            0.21
          ],
          "dispersion_mid": [
            0.24,
            0.11,
            0.38
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.15,
            0.2,
            0.05,
            0.3
          ],
          "excess_dd_duration_frac": [
            0.15,
            0.1,
            0.55
          ],
          "excess_gross_sharpe": [
            1.2,
            0.5,
            1.9
          ],
          "excess_max_dd": [
            0.14,
            0.11,
            0.29
          ],
          "excess_sharpe": [
            1.1,
            0.5,
            1.8
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            6
          ],
          "holding_p50": [
            12,
            10,
            14
          ],
          "holding_p75": [
            25,
            21,
            28
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.56
          ],
          "monotonicity": [
            0.05,
            0.02,
            0.07
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            0.02,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0.02,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            0.01,
            0.13
          ],
          "rank_ic_5": [
            0.05,
            0.01,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            0.01,
            0.12
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            1
          ],
          "turnover": [
            23.26,
            20.34,
            25.88
          ],
          "underwater_1_5": [
            0.05,
            0,
            0.1
          ],
          "underwater_21_plus": [
            0.8,
            0.6,
            0.9
          ],
          "underwater_6_20": [
            0.1,
            0.05,
            0.2
          ],
          "volatility_high": [
            0.16,
            -0.02,
            0.37
          ],
          "volatility_low": [
            0.21,
            0.02,
            0.38
          ],
          "volatility_mid": [
            0.11,
            -0.04,
            0.24
          ],
          "volatility_rank": [
            0.27,
            0.25,
            0.3
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 2,
      "trial_id": "6164f25daa1f4f56843173ffea16ac8f",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.89,
            -0.39
          ],
          "breadth_low": [
            0.87,
            0.64,
            1.1
          ],
          "breadth_mid": [
            0.23,
            0.03,
            0.39
          ],
          "cluster_hhi": [
            0.56,
            0.53,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.05,
            0.01
          ],
          "dispersion_high": [
            0.11,
            -0.15,
            0.39
          ],
          "dispersion_low": [
            0.14,
            0.05,
            0.24
          ],
          "dispersion_mid": [
            0.23,
            0.09,
            0.37
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.15,
            0.2,
            0.05,
            0.3
          ],
          "excess_dd_duration_frac": [
            0.15,
            0.1,
            0.5
          ],
          "excess_gross_sharpe": [
            1.2,
            0.6,
            1.9
          ],
          "excess_max_dd": [
            0.14,
            0.13,
            0.29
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
            0.49,
            0.47,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            6
          ],
          "holding_p50": [
            12,
            10,
            14
          ],
          "holding_p75": [
            25,
            21,
            31
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.57
          ],
          "monotonicity": [
            0.05,
            0.01,
            0.07
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            0.03,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0.01,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            0,
            0.13
          ],
          "rank_ic_5": [
            0.04,
            0.01,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            -0.01,
            0.13
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.95,
            1
          ],
          "turnover": [
            23.11,
            20.66,
            25.98
          ],
          "underwater_1_5": [
            0.05,
            0,
            0.1
          ],
          "underwater_21_plus": [
            0.75,
            0.6,
            0.9
          ],
          "underwater_6_20": [
            0.1,
            0.05,
            0.2
          ],
          "volatility_high": [
            0.16,
            -0.04,
            0.35
          ],
          "volatility_low": [
            0.21,
            0.02,
            0.38
          ],
          "volatility_mid": [
            0.12,
            -0.02,
            0.26
          ],
          "volatility_rank": [
            0.28,
            0.25,
            0.3
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 3,
      "trial_id": "5e0968b5ea824857bc50a80512c39677",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.89,
            -0.38
          ],
          "breadth_low": [
            0.87,
            0.74,
            1.09
          ],
          "breadth_mid": [
            0.23,
            0.04,
            0.39
          ],
          "cluster_hhi": [
            0.56,
            0.53,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.05,
            0.01
          ],
          "dispersion_high": [
            0.11,
            -0.1,
            0.3
          ],
          "dispersion_low": [
            0.14,
            0.06,
            0.24
          ],
          "dispersion_mid": [
            0.23,
            0.1,
            0.38
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.15,
            0.2,
            0.05,
            0.3
          ],
          "excess_dd_duration_frac": [
            0.15,
            0.1,
            0.45
          ],
          "excess_gross_sharpe": [
            1.2,
            0.5,
            2
          ],
          "excess_max_dd": [
            0.14,
            0.11,
            0.3
          ],
          "excess_sharpe": [
            1.2,
            0.4,
            1.9
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.47,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            6
          ],
          "holding_p50": [
            12,
            10,
            14
          ],
          "holding_p75": [
            25,
            21,
            29
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.56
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
            0.03,
            0.01,
            0.05
          ],
          "rank_ic_10": [
            0.06,
            0.01,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            0,
            0.13
          ],
          "rank_ic_5": [
            0.04,
            0.01,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            0,
            0.13
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.95,
            1
          ],
          "turnover": [
            23.11,
            19.98,
            26.03
          ],
          "underwater_1_5": [
            0.05,
            0,
            0.1
          ],
          "underwater_21_plus": [
            0.75,
            0.6,
            0.9
          ],
          "underwater_6_20": [
            0.1,
            0.05,
            0.2
          ],
          "volatility_high": [
            0.16,
            -0.05,
            0.37
          ],
          "volatility_low": [
            0.21,
            0.02,
            0.4
          ],
          "volatility_mid": [
            0.12,
            0,
            0.28
          ],
          "volatility_rank": [
            0.28,
            0.25,
            0.31
          ]
        },
        "prediction_hit": false
      }
    }
  ]
}
```

### P14

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Inter-horizon recovery: retain leader levels and replace the P00 increment by lagging sixty-step rank, a positive twenty-versus-sixty rank spread and positive five-step twenty-rank migration. Tests a short horizon overtaking a still-weak medium horizon, not merely today's strongest short return. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    spread = fillna(maximum(X['return_20_rank'] - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['return_20_rank'] - shift(X['return_20_rank'],5),0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 12.0 * lag * minimum(spread,gain)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P15

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Staircase recovery from prior medium-term weakness: retain leader levels and replace the P00 increment by historical lag times the minimum of two consecutive positive cluster-rank migrations. Tests uninterrupted stepwise catch-up; a one-period rebound or a retracement gives no increment. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - shift(X['return_20_rank'],10),0.0),0.0)\n    recent = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    earlier = fillna(maximum(shift(X['cluster_rel_return_rank'],5) - shift(X['cluster_rel_return_rank'],10),0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 12.0 * lag * minimum(recent,earlier)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P16

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Efficient intraday catch-up: retain leader levels and replace the P00 increment by medium-term lag, improving cluster rank, strong closes and below-peer intraday range. Tests orderly positive repricing with limited intraday disagreement rather than the no-gap repair channel in P07. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    efficiency = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0) * maximum(0.5 - X['intraday_range_rank'],0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 16.0 * lag * gain * efficiency\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

### P17

```json
{
  "construction": {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5
  },
  "regime_prediction": "dispersion:high>low",
  "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Incremental compatibility variant: preserve the entire P00 attack and add historical medium-term lag times joint positive market and cluster rank migration. Tests whether catch-up complements the exact inherited local initiation term. This is a composition variant, not a new independent mechanism. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
  "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    j = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    a = fillna(maximum(X['amount_ratio_5_20'] - shift(X['amount_ratio_5_20'],5),0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    lag = fillna(maximum(0.5 - shift(X['return_20_rank'],5),0.0),0.0)\n    gain = fillna(maximum(X['return_20_rank'] - shift(X['return_20_rank'],5),0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * j * a * c + 8.0 * lag * minimum(gain,j)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
}
```

## Wave 4 公开反馈

```json
{
  "results": [
    {
      "index": 0,
      "trial_id": "5bd25e7412e4412ba1dc1ce23a3343b1",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.57,
            -0.85,
            -0.26
          ],
          "breadth_low": [
            0.85,
            0.63,
            1.07
          ],
          "breadth_mid": [
            0.19,
            0.01,
            0.36
          ],
          "cluster_hhi": [
            0.56,
            0.53,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.05,
            0.02
          ],
          "dispersion_high": [
            0.17,
            -0.09,
            0.46
          ],
          "dispersion_low": [
            0.13,
            0.02,
            0.23
          ],
          "dispersion_mid": [
            0.19,
            0.05,
            0.29
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.15,
            0.2,
            0.05,
            0.3
          ],
          "excess_dd_duration_frac": [
            0.15,
            0.1,
            0.5
          ],
          "excess_gross_sharpe": [
            1.3,
            0.5,
            2
          ],
          "excess_max_dd": [
            0.16,
            0.12,
            0.28
          ],
          "excess_sharpe": [
            1.2,
            0.5,
            1.9
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            6
          ],
          "holding_p50": [
            11,
            10,
            14
          ],
          "holding_p75": [
            24,
            20,
            28
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.56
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
            0.02,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0.01,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            0,
            0.13
          ],
          "rank_ic_5": [
            0.05,
            0.01,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            0,
            0.13
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            1
          ],
          "turnover": [
            24.16,
            20.6,
            26.97
          ],
          "underwater_1_5": [
            0.05,
            0,
            0.1
          ],
          "underwater_21_plus": [
            0.8,
            0.6,
            0.9
          ],
          "underwater_6_20": [
            0.1,
            0.05,
            0.2
          ],
          "volatility_high": [
            0.16,
            -0.02,
            0.35
          ],
          "volatility_low": [
            0.21,
            0.04,
            0.41
          ],
          "volatility_mid": [
            0.14,
            -0.01,
            0.3
          ],
          "volatility_rank": [
            0.28,
            0.25,
            0.31
          ]
        },
        "prediction_hit": true
      }
    },
    {
      "index": 1,
      "trial_id": "5c3a75d2dfaf48949f8f203fc5f2d01d",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.87,
            -0.43
          ],
          "breadth_low": [
            0.88,
            0.68,
            1.05
          ],
          "breadth_mid": [
            0.23,
            0.07,
            0.39
          ],
          "cluster_hhi": [
            0.55,
            0.53,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.04,
            0.02
          ],
          "dispersion_high": [
            0.11,
            -0.17,
            0.33
          ],
          "dispersion_low": [
            0.15,
            0.04,
            0.24
          ],
          "dispersion_mid": [
            0.23,
            0.11,
            0.37
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.15,
            0.2,
            0.05,
            0.3
          ],
          "excess_dd_duration_frac": [
            0.15,
            0.1,
            0.45
          ],
          "excess_gross_sharpe": [
            1.3,
            0.6,
            1.8
          ],
          "excess_max_dd": [
            0.14,
            0.12,
            0.29
          ],
          "excess_sharpe": [
            1.2,
            0.5,
            1.7
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            7
          ],
          "holding_p50": [
            12,
            10,
            15
          ],
          "holding_p75": [
            25,
            21,
            30
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.54,
            0.56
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
            0.03,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            -0.01,
            0.12
          ],
          "rank_ic_5": [
            0.04,
            0.01,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            0,
            0.13
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.97,
            1
          ],
          "turnover": [
            23.11,
            20.61,
            25.95
          ],
          "underwater_1_5": [
            0.05,
            0,
            0.1
          ],
          "underwater_21_plus": [
            0.75,
            0.6,
            0.9
          ],
          "underwater_6_20": [
            0.1,
            0,
            0.2
          ],
          "volatility_high": [
            0.16,
            -0.02,
            0.32
          ],
          "volatility_low": [
            0.22,
            0.03,
            0.4
          ],
          "volatility_mid": [
            0.12,
            0.02,
            0.26
          ],
          "volatility_rank": [
            0.28,
            0.25,
            0.31
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 2,
      "trial_id": "c0b1d92ed7b145ed906b8011cd537ea0",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.65,
            -0.9,
            -0.43
          ],
          "breadth_low": [
            0.87,
            0.71,
            1.05
          ],
          "breadth_mid": [
            0.23,
            0.08,
            0.42
          ],
          "cluster_hhi": [
            0.56,
            0.53,
            0.58
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.05,
            0.01
          ],
          "dispersion_high": [
            0.11,
            -0.12,
            0.37
          ],
          "dispersion_low": [
            0.14,
            0.04,
            0.24
          ],
          "dispersion_mid": [
            0.23,
            0.12,
            0.35
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.15,
            0.2,
            0.05,
            0.35
          ],
          "excess_dd_duration_frac": [
            0.15,
            0.1,
            0.5
          ],
          "excess_gross_sharpe": [
            1.2,
            0.6,
            2
          ],
          "excess_max_dd": [
            0.14,
            0.11,
            0.29
          ],
          "excess_sharpe": [
            1.2,
            0.5,
            1.9
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            7
          ],
          "holding_p50": [
            12,
            10,
            14
          ],
          "holding_p75": [
            25,
            22,
            29
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.54,
            0.57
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
            0.03,
            0.01,
            0.05
          ],
          "rank_ic_10": [
            0.06,
            0.01,
            0.11
          ],
          "rank_ic_20": [
            0.06,
            -0.01,
            0.12
          ],
          "rank_ic_5": [
            0.04,
            0.01,
            0.08
          ],
          "rank_ic_60": [
            0.06,
            0.01,
            0.14
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            1
          ],
          "turnover": [
            23.11,
            19.89,
            25.41
          ],
          "underwater_1_5": [
            0.05,
            0,
            0.1
          ],
          "underwater_21_plus": [
            0.75,
            0.6,
            0.85
          ],
          "underwater_6_20": [
            0.1,
            0.05,
            0.2
          ],
          "volatility_high": [
            0.16,
            -0.01,
            0.39
          ],
          "volatility_low": [
            0.21,
            0.03,
            0.42
          ],
          "volatility_mid": [
            0.12,
            0,
            0.26
          ],
          "volatility_rank": [
            0.28,
            0.25,
            0.31
          ]
        },
        "prediction_hit": false
      }
    },
    {
      "index": 3,
      "trial_id": "77e04a25295e4d8fa2bf0cee4cd83554",
      "feedback": {
        "metrics": {
          "breadth_high": [
            -0.63,
            -0.86,
            -0.4
          ],
          "breadth_low": [
            0.85,
            0.64,
            1.05
          ],
          "breadth_mid": [
            0.22,
            0.07,
            0.37
          ],
          "cluster_hhi": [
            0.56,
            0.53,
            0.59
          ],
          "commission_tax": [
            0,
            0,
            0
          ],
          "delay_delta": [
            -0.02,
            -0.04,
            0.02
          ],
          "dispersion_high": [
            0.09,
            -0.12,
            0.32
          ],
          "dispersion_low": [
            0.15,
            0.05,
            0.24
          ],
          "dispersion_mid": [
            0.23,
            0.12,
            0.37
          ],
          "double_cost_delta": [
            -0.01,
            -0.01,
            -0.01
          ],
          "excess_cagr_band": [
            0.15,
            0.2,
            0.05,
            0.3
          ],
          "excess_dd_duration_frac": [
            0.15,
            0.1,
            0.5
          ],
          "excess_gross_sharpe": [
            1.2,
            0.6,
            1.9
          ],
          "excess_max_dd": [
            0.14,
            0.11,
            0.29
          ],
          "excess_sharpe": [
            1.1,
            0.5,
            1.8
          ],
          "halt_fraction": [
            0,
            0,
            0
          ],
          "holding_hhi": [
            0.49,
            0.48,
            0.5
          ],
          "holding_p25": [
            6,
            5,
            6
          ],
          "holding_p50": [
            11,
            10,
            14
          ],
          "holding_p75": [
            25,
            20,
            29
          ],
          "limit_rejection": [
            0,
            0,
            0
          ],
          "momentum_rank": [
            0.55,
            0.53,
            0.56
          ],
          "monotonicity": [
            0.05,
            0.02,
            0.07
          ],
          "neighbor_delta": [
            0,
            0,
            0
          ],
          "rank_ic_1": [
            0.02,
            0.01,
            0.04
          ],
          "rank_ic_10": [
            0.06,
            0.01,
            0.1
          ],
          "rank_ic_20": [
            0.06,
            -0.01,
            0.12
          ],
          "rank_ic_5": [
            0.05,
            0.01,
            0.07
          ],
          "rank_ic_60": [
            0.06,
            0,
            0.12
          ],
          "slippage": [
            0,
            0,
            0
          ],
          "t1_retention": [
            0,
            0,
            0
          ],
          "top5_weight": [
            0.98,
            0.96,
            1
          ],
          "turnover": [
            23.71,
            20.84,
            26.79
          ],
          "underwater_1_5": [
            0.05,
            0,
            0.1
          ],
          "underwater_21_plus": [
            0.8,
            0.6,
            0.9
          ],
          "underwater_6_20": [
            0.1,
            0.05,
            0.2
          ],
          "volatility_high": [
            0.16,
            0,
            0.34
          ],
          "volatility_low": [
            0.21,
            0.06,
            0.4
          ],
          "volatility_mid": [
            0.11,
            -0.03,
            0.24
          ],
          "volatility_rank": [
            0.28,
            0.25,
            0.31
          ]
        },
        "prediction_hit": false
      }
    }
  ]
}
```

## V1 完成，V2 强制暂停

18/18 成功，未发生提交、解析或工具失败；无额外重试、V0 或 V3 调用。V1 预算用尽，不属提前停止。所有十八项的原样四字段 payload 与公开反馈均已保存。V2 尚未调用，必须等待 Root 提供六个不同且合格的 V1 trial ID。排序为 excess_cagr_band[0] 降序、excess_sharpe[0] 降序、实际中央 definition SHA 升序、trial ID 升序；本提案者未计算或替代中央 SHA。

```json
{
  "budget": {
    "content": [
      {
        "type": "text",
        "text": "{\"remaining\": {\"V1\": 0, \"V2\": 6}, \"C5\": 764, \"V0\": \"unlimited\"}"
      }
    ]
  },
  "selection_handoff": [
    {
      "label": "P00",
      "trial_id": "bc40e9a85be240cc9a9cee9ba0630427",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.2,
      "prediction_hit": false,
      "central_definition_sha": "681ff9c27bdfa8988ebaa355cf70ab74df291f8b7a101a4e2c17381a0b692c14"
    },
    {
      "label": "P01",
      "trial_id": "31f299cba7c546a08ef34c0a4a76e28e",
      "excess_cagr_band_0": 0.05,
      "excess_sharpe_0": 0.8,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P02",
      "trial_id": "a9c0e1a1e46a4891aae670c2e8f39311",
      "excess_cagr_band_0": 0.05,
      "excess_sharpe_0": 0.7,
      "prediction_hit": true,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P03",
      "trial_id": "1b336fb53a2c4d41a2a39c98586bba97",
      "excess_cagr_band_0": 0.1,
      "excess_sharpe_0": 1,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P04",
      "trial_id": "78b8f03e39464265a26b91513ec82632",
      "excess_cagr_band_0": 0.05,
      "excess_sharpe_0": 0.7,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P05",
      "trial_id": "aa45becc680b41759943772b12324a46",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.2,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P06",
      "trial_id": "b4347881858b4a62861d244ce93fbcf6",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.1,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P07",
      "trial_id": "1d7e5fba10f0480b8d4fa58d5d03048a",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.2,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P08",
      "trial_id": "212bac939e2d4516a9e9242a1e9ab6da",
      "excess_cagr_band_0": 0.1,
      "excess_sharpe_0": 1,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P09",
      "trial_id": "2107bf858b234caf9cf2c3596b80d65e",
      "excess_cagr_band_0": 0.1,
      "excess_sharpe_0": 1,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P10",
      "trial_id": "795e5c5f686e45d2aa6039f6324c6824",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.2,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P11",
      "trial_id": "22f84c5693d14e2fa6b3ee20bee2b097",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.1,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P12",
      "trial_id": "6164f25daa1f4f56843173ffea16ac8f",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.2,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P13",
      "trial_id": "5e0968b5ea824857bc50a80512c39677",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.2,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P14",
      "trial_id": "5bd25e7412e4412ba1dc1ce23a3343b1",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.2,
      "prediction_hit": true,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P15",
      "trial_id": "5c3a75d2dfaf48949f8f203fc5f2d01d",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.2,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P16",
      "trial_id": "c0b1d92ed7b145ed906b8011cd537ea0",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.2,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    },
    {
      "label": "P17",
      "trial_id": "77e04a25295e4d8fa2bf0cee4cd83554",
      "excess_cagr_band_0": 0.15,
      "excess_sharpe_0": 1.1,
      "prediction_hit": false,
      "central_definition_sha": "Root central ledger required"
    }
  ]
}
```

## V1 经济复盘（全覆盖）

excess_* 仅按接口暴露的 matched Base 超额口径记录；接口未暴露 Base 账户明细、真实资产、时点或独立基准定义，未读取其他来源。所有候选 CAGR 档位下界为正，但不少区间下界为零或负值，不能据此宣称显著优于 Base。无候选在预注册 CAGR 档位下界上严格超过 P00 的 0.15。公开分箱相同不代表账户或精确收益相同。P02、P14 的离散度预测命中，其余不命中；收益门未通过，不能仅凭 regime_hit 提名。

| 标签 | 相对 P00 经济判断 | CAGR 档位下界 | Sharpe 首值 | excess_max_dd 首值（原始口径） | turnover 首值 | delay_delta 首值 | double_cost_delta 首值 | 预测命中 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| P00 | 继承控制；新颖性未确认 | 0.15 | 1.2 | 0.14 | 23.25 | -0.02 | -0.01 | false |
| P01 | 市场追赶替换领导项后双指标退化 | 0.05 | 0.8 | 0.22 | 26.05 | -0.01 | -0.01 | false |
| P02 | 簇内追赶双指标退化；预测命中不改变结果 | 0.05 | 0.7 | 0.19 | 26.64 | -0.02 | -0.01 | true |
| P03 | 持续参与较首波其他项好，仍双指标退化 | 0.1 | 1 | 0.2 | 23.26 | -0.02 | -0.01 | false |
| P04 | 损伤修复双确认双指标退化 | 0.05 | 0.7 | 0.18 | 24.71 | -0.01 | -0.01 | false |
| P05 | 成交额确认同档；未严格胜出 | 0.15 | 1.2 | 0.14 | 23.11 | -0.02 | -0.01 | false |
| P06 | 波动收缩同 CAGR 档，Sharpe 退化 | 0.15 | 1.1 | 0.14 | 23.26 | -0.02 | -0.01 | false |
| P07 | 盘中修复同档；负号反例不支持方向 | 0.15 | 1.2 | 0.14 | 23.11 | -0.02 | -0.01 | false |
| P08 | 加速追赶双指标退化 | 0.1 | 1 | 0.23 | 23.98 | -0.01 | -0.01 | false |
| P09 | 同业差距收窄双指标退化 | 0.1 | 1 | 0.23 | 24.56 | -0.01 | -0.01 | false |
| P10 | 簇中位数重入同档；未严格胜出 | 0.15 | 1.2 | 0.14 | 23.27 | -0.02 | -0.01 | false |
| P11 | 双尺度一致同 CAGR 档，Sharpe 退化 | 0.15 | 1.1 | 0.14 | 23.26 | -0.02 | -0.01 | false |
| P12 | 相对下行消退同档；未严格胜出 | 0.15 | 1.2 | 0.14 | 23.11 | -0.02 | -0.01 | false |
| P13 | 配对负号反例同 P07；未证实方向 | 0.15 | 1.2 | 0.14 | 23.11 | -0.02 | -0.01 | false |
| P14 | 长短周期恢复同档；预测命中仍未严格胜出 | 0.15 | 1.2 | 0.16 | 24.16 | -0.02 | -0.01 | true |
| P15 | 阶梯追赶同档；未严格胜出 | 0.15 | 1.2 | 0.14 | 23.11 | -0.02 | -0.01 | false |
| P16 | 低日内分歧追赶同档；未严格胜出 | 0.15 | 1.2 | 0.14 | 23.11 | -0.02 | -0.01 | false |
| P17 | 完整 P00 加追赶同 CAGR 档，Sharpe 退化；组合变体 | 0.15 | 1.1 | 0.14 | 23.71 | -0.02 | -0.01 | false |

所有候选的成本与延迟 delta 均为负，不能把 nominal 超额描述为无摩擦收益。详细集中度、持仓期、换手、回撤时长与各 regime 分箱保留于逐项完整反馈。schema 未定义 excess_max_dd 的符号解释，故不擅自把正号解释为更好或更坏。没有原始订单、账户和暴露可读，不伪造此类审核。

机制覆盖：市场排名回升、簇内回升、持续参与、回撤修复、成交额确认、波动收缩、盘中修复、加速追赶、同业差距收窄、簇中位数重入、双尺度一致、相对下行消退、跨周期恢复、阶梯恢复、低日内分歧；其中近缘变体不宣称历史独立新颖性，P13 为反例、P17 为组合变体。至少五种经济假设有实质差异，均显式包含中期落后与当前相对位置改善；P13 仅翻转奖励方向。

工具未暴露时间戳。当前状态：等待 Root 中央排序选择，绝不自行开始 V2。


## Root 中央排序返回与 V2 恢复

Root 已指定六个不同 V1 trial ID：P16、P14、P13、P00、P10、P15，按原序分 3+3 两波重放。恢复时发现工具内存未跨轮保留，内存预检报错 Original in-memory payloads unavailable; no replay submitted.；该错误发生在任何 oracle 调用之前，未消耗槽位。原四字段从本对话中实际 V1 提交调用的原文恢复，未读取文件、历史、shell 或其他数据源。以下逐字保存将提交的完整四字段，signal_code 无末尾换行；无新假设，无参数变更，无自行 SHA 排序。

```json
{
  "pre_v2_budget": {
    "content": [
      {
        "type": "text",
        "text": "{\"remaining\": {\"V1\": 0, \"V2\": 6}, \"C5\": 764, \"V0\": \"unlimited\"}"
      }
    ]
  },
  "selected": [
    {
      "label": "P16",
      "v1_trial_id": "c0b1d92ed7b145ed906b8011cd537ea0",
      "payload": {
        "construction": {
          "mode": "long_only",
          "rebalance_step": 10,
          "top_k": 2,
          "volatility_target": 0.95,
          "weight_cap": 0.5
        },
        "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Efficient intraday catch-up: retain leader levels and replace the P00 increment by medium-term lag, improving cluster rank, strong closes and below-peer intraday range. Tests orderly positive repricing with limited intraday disagreement rather than the no-gap repair channel in P07. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
        "regime_prediction": "dispersion:high>low",
        "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    efficiency = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0) * maximum(0.5 - X['intraday_range_rank'],0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 16.0 * lag * gain * efficiency\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
      }
    },
    {
      "label": "P14",
      "v1_trial_id": "5bd25e7412e4412ba1dc1ce23a3343b1",
      "payload": {
        "construction": {
          "mode": "long_only",
          "rebalance_step": 10,
          "top_k": 2,
          "volatility_target": 0.95,
          "weight_cap": 0.5
        },
        "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Inter-horizon recovery: retain leader levels and replace the P00 increment by lagging sixty-step rank, a positive twenty-versus-sixty rank spread and positive five-step twenty-rank migration. Tests a short horizon overtaking a still-weak medium horizon, not merely today's strongest short return. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
        "regime_prediction": "dispersion:high>low",
        "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    spread = fillna(maximum(X['return_20_rank'] - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['return_20_rank'] - shift(X['return_20_rank'],5),0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 12.0 * lag * minimum(spread,gain)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
      }
    },
    {
      "label": "P13",
      "v1_trial_id": "5e0968b5ea824857bc50a80512c39677",
      "payload": {
        "construction": {
          "mode": "long_only",
          "rebalance_step": 10,
          "top_k": 2,
          "volatility_target": 0.95,
          "weight_cap": 0.5
        },
        "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Directional falsifier paired exactly to P07: subtract instead of add the same medium-term-lag, improving-cluster-rank, positive-close and weak-gap catch-up term. Tests whether avoiding apparent intraday repair is as good as rewarding it; equality or superiority contradicts the claimed selection mechanism. This is a falsifier control, not an additional independent mechanism. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
        "regime_prediction": "dispersion:high>low",
        "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    repair = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0) * maximum(0.5 - X['gap_return_rank'],0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 16.0 * lag * gain * repair\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
      }
    },
    {
      "label": "P00",
      "v1_trial_id": "bc40e9a85be240cc9a9cee9ba0630427",
      "payload": {
        "construction": {
          "mode": "long_only",
          "rebalance_step": 10,
          "top_k": 2,
          "volatility_target": 0.95,
          "weight_cap": 0.5
        },
        "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add synchronous five-step improvements in cluster-relative return rank and traded-amount change rank, signed by close position. Tests new local relative-strength initiation within a cluster rather than persistent cross-sectional leadership or broad cash timing. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
        "regime_prediction": "dispersion:high>low",
        "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    j = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    a = fillna(maximum(X['amount_ratio_5_20'] - shift(X['amount_ratio_5_20'],5),0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * j * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
      }
    },
    {
      "label": "P10",
      "v1_trial_id": "795e5c5f686e45d2aa6039f6324c6824",
      "payload": {
        "construction": {
          "mode": "long_only",
          "rebalance_step": 10,
          "top_k": 2,
          "volatility_target": 0.95,
          "weight_cap": 0.5
        },
        "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Peer-median re-entry: retain leader levels and replace the P00 increment by a medium-term laggard crossing from below to above its cluster median, weighted by positive market-rank recovery. Tests a discrete restoration of competitive position rather than the magnitude of ordinary rank drift. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
        "regime_prediction": "dispersion:high>low",
        "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - X['return_60_rank'],0.0),0.0)\n    gain = fillna(maximum(X['return_20_rank'] - shift(X['return_20_rank'],5),0.0),0.0)\n    crossed = where(shift(X['cluster_rel_return_rank'],5) < 0.5,where(X['cluster_rel_return_rank'] > 0.5,1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 8.0 * lag * gain * crossed\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
      }
    },
    {
      "label": "P15",
      "v1_trial_id": "5c3a75d2dfaf48949f8f203fc5f2d01d",
      "payload": {
        "construction": {
          "mode": "long_only",
          "rebalance_step": 10,
          "top_k": 2,
          "volatility_target": 0.95,
          "weight_cap": 0.5
        },
        "hypothesis": "Inheritance: supplied leader baseline, safe branch, switches and construction fixed; historical novelty unknown. Tested delta: Staircase recovery from prior medium-term weakness: retain leader levels and replace the P00 increment by historical lag times the minimum of two consecutive positive cluster-rank migrations. Tests uninterrupted stepwise catch-up; a one-period rebound or a retracement gives no increment. Compare broad matched Base through public excess metrics and exact P00 on V1 excess_cagr_band[0] then excess_sharpe[0]. Falsifier: CAGR lower-bound bin fails to exceed P00 or Sharpe deteriorates; absence of predicted regime ordering is contrary evidence. All windows contaminated_retest.",
        "regime_prediction": "dispersion:high>low",
        "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    lag = fillna(maximum(0.5 - shift(X['return_20_rank'],10),0.0),0.0)\n    recent = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    earlier = fillna(maximum(shift(X['cluster_rel_return_rank'],5) - shift(X['cluster_rel_return_rank'],10),0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 12.0 * lag * minimum(recent,earlier)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)"
      }
    }
  ]
}
```

V2 描述性门槛沿用严格优于同一 V2 P00 的 excess_cagr_band[0]、excess_sharpe[0] 不退化，以及预注册 dispersion:high>low；待 P00 回执到达后逐项计算。V2 仍为 contaminated_retest。C3 噪声余量、精确年化收益、私有账户未公开，不能推断。工具未暴露时间戳。


## V2 第一波：P16、P14、P13

```json
{
  "raw_response": {
    "content": [
      {
        "type": "text",
        "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"482b5c05acae4d63b287cf31b1b71da4\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 1, \"trial_id\": \"7e3a2d465f254b4594a8ffaae49dea8c\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 2, \"trial_id\": \"22e7ef1ac1a04e929b966f58dd577a9f\", \"feedback\": {\"threshold\": \"pass\"}}]}"
      }
    ]
  },
  "mappings": [
    {
      "label": "P16",
      "v1_trial_id": "c0b1d92ed7b145ed906b8011cd537ea0",
      "v2_trial_id": "482b5c05acae4d63b287cf31b1b71da4",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "label": "P14",
      "v1_trial_id": "5bd25e7412e4412ba1dc1ce23a3343b1",
      "v2_trial_id": "7e3a2d465f254b4594a8ffaae49dea8c",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "label": "P13",
      "v1_trial_id": "5e0968b5ea824857bc50a80512c39677",
      "v2_trial_id": "22e7ef1ac1a04e929b966f58dd577a9f",
      "feedback": {
        "threshold": "pass"
      }
    }
  ]
}
```


### V2 第一波公共反馈读回

提交波次返回 trial ID 与 threshold=pass，未返回 metrics 数值；oracle_get_feedback 读回亦仅有同一门槛标记。不重新提交、不重复占槽。不能从 pass 推断严格超过 P00、Sharpe 不退化或 regime 排序命中；门槛内部定义未由本接口披露。

```json
[
  {
    "label": "P16",
    "result": {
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
    "label": "P14",
    "result": {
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
    "label": "P13",
    "result": {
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
  }
]
```


## V2 第二波：P00、P10、P15

```json
{
  "raw_response": {
    "content": [
      {
        "type": "text",
        "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"df5200e1b08f4129a7d25b6bef2d98fd\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 1, \"trial_id\": \"4d3b518a83814913883c5f128097d6cf\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 2, \"trial_id\": \"8986c33e5fa549e0bba05eff3dc0f8b6\", \"feedback\": {\"threshold\": \"pass\"}}]}"
      }
    ]
  },
  "mappings": [
    {
      "label": "P00",
      "v1_trial_id": "bc40e9a85be240cc9a9cee9ba0630427",
      "v2_trial_id": "df5200e1b08f4129a7d25b6bef2d98fd",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "label": "P10",
      "v1_trial_id": "795e5c5f686e45d2aa6039f6324c6824",
      "v2_trial_id": "4d3b518a83814913883c5f128097d6cf",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "label": "P15",
      "v1_trial_id": "5c3a75d2dfaf48949f8f203fc5f2d01d",
      "v2_trial_id": "8986c33e5fa549e0bba05eff3dc0f8b6",
      "feedback": {
        "threshold": "pass"
      }
    }
  ]
}
```


## V2 最终映射、门槛与结案

六个 Root 指定的不同 V1 定义按原序完成 V2 3+3 重放；没有新增定义或自行换选。下表按实际公共回执记录。

| 顺序 | 标签 | 原 V1 trial ID | V2 trial ID | V2 公开门槛 |
|---:|---|---|---|---|
| 1 | P16 | c0b1d92ed7b145ed906b8011cd537ea0 | 482b5c05acae4d63b287cf31b1b71da4 | pass |
| 2 | P14 | 5bd25e7412e4412ba1dc1ce23a3343b1 | 7e3a2d465f254b4594a8ffaae49dea8c | pass |
| 3 | P13 | 5e0968b5ea824857bc50a80512c39677 | 22e7ef1ac1a04e929b966f58dd577a9f | pass |
| 4 | P00 | bc40e9a85be240cc9a9cee9ba0630427 | df5200e1b08f4129a7d25b6bef2d98fd | pass |
| 5 | P10 | 795e5c5f686e45d2aa6039f6324c6824 | 4d3b518a83814913883c5f128097d6cf | pass |
| 6 | P15 | 5c3a75d2dfaf48949f8f203fc5f2d01d | 8986c33e5fa549e0bba05eff3dc0f8b6 | pass |

六项 threshold 全为 pass。V2 未暴露 excess_cagr_band、excess_sharpe、regime 分组或 prediction_hit，因此恢复前拟做的 V2 数值比较无法执行，明确记为不可观测；不能把服务 pass 写成 CAGR 严格胜出、Sharpe 不退化或离散度预测命中。P00 与负号反例 P13 也同为 pass，不支持从本门槛结果推断追赶方向有效。

六项在 V1 的公开排序首二字段全部为 0.15/1.2，与 P00 同档；V1 全十八项没有任何 CAGR 档位下界严格超过 P00。P14 的 V1 regime 预测命中不改变上述结论。与 broad matched Base 的比较仍仅限已暴露 excess_* 字段，未读任何私有结果。所有窗口继续标记 contaminated_retest，历史新颖性未知，不宣称新的样本外确认或实盘替代资格。

### 最终预算与异常保留

```json
{
  "initial_budget": {
    "remaining": {
      "V1": 18,
      "V2": 6
    },
    "C5": 746
  },
  "before_v2": {
    "content": [
      {
        "type": "text",
        "text": "{\"remaining\": {\"V1\": 0, \"V2\": 6}, \"C5\": 764, \"V0\": \"unlimited\"}"
      }
    ]
  },
  "final_budget": {
    "content": [
      {
        "type": "text",
        "text": "{\"remaining\": {\"V1\": 0, \"V2\": 0}, \"C5\": 770, \"V0\": \"unlimited\"}"
      }
    ]
  },
  "v2_mappings": [
    {
      "label": "P16",
      "v1_trial_id": "c0b1d92ed7b145ed906b8011cd537ea0",
      "v2_trial_id": "482b5c05acae4d63b287cf31b1b71da4",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "label": "P14",
      "v1_trial_id": "5bd25e7412e4412ba1dc1ce23a3343b1",
      "v2_trial_id": "7e3a2d465f254b4594a8ffaae49dea8c",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "label": "P13",
      "v1_trial_id": "5e0968b5ea824857bc50a80512c39677",
      "v2_trial_id": "22e7ef1ac1a04e929b966f58dd577a9f",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "label": "P00",
      "v1_trial_id": "bc40e9a85be240cc9a9cee9ba0630427",
      "v2_trial_id": "df5200e1b08f4129a7d25b6bef2d98fd",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "label": "P10",
      "v1_trial_id": "795e5c5f686e45d2aa6039f6324c6824",
      "v2_trial_id": "4d3b518a83814913883c5f128097d6cf",
      "feedback": {
        "threshold": "pass"
      }
    },
    {
      "label": "P15",
      "v1_trial_id": "5c3a75d2dfaf48949f8f203fc5f2d01d",
      "v2_trial_id": "8986c33e5fa549e0bba05eff3dc0f8b6",
      "feedback": {
        "threshold": "pass"
      }
    }
  ]
}
```

V1 用满 18 槽，V2 用满 6 槽，共 24 次账户定义提交。没有 V0/V3、额外候选、重试占槽或提前停止。oracle 提交均成功；唯一恢复异常为跨轮内存预检失败，发生在 oracle 调用前，已保留原错误和从对话原提交恢复的方法。首波三次 oracle_get_feedback 属只读复核，均与波次回执一致。第一波叙述曾误写为只返回 trial ID，已改正为返回 trial ID 与 threshold=pass、未返回数值 metrics；原始回执始终保留。

未执行 shell、文件读取、历史检索、数据访问、子 agent、调度器、Git 或私有端点。只写本日志，恢复与提交均来自本对话公开原文和五个授权 oracle 公共接口。未读取外部日期或时钟，接口未披露时间戳，不填造起止时间。最终状态：盲提案任务完成，交付唯一 proposer log。


