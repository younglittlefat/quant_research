# R108 C2/B blind proposer log

Campaign: `r108b-aer17-volume-breakout`. Dedicated information server: `blind-r108b`. Scope: attack-score changes only; supplied parent safe branch, state switch and construction fixed. No V0/V3, other servers, shell, repository reads, external data, subagents or commits used. Historical novelty unconfirmed. All evaluated windows are `contaminated_retest`; V2 is threshold-only.

## Initial live schema and budget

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

## Observations and wave decisions

- Start: first observed dedicated-server describe_schema/budget_status returned V1=18,V2=6,C5=655. No wall-clock timestamp supplied by allowed tools; no external clock used.
- After wave 1: parent excess_cagr_band[0]=0.15, excess_sharpe[0]=1.2. B01/B02/B04=0.10 with Sharpe 1.1/1.0/1.0; B03=0.15/1.1. All four fail preregistered parent test; only B02 regime prediction hit. Thus wave 2 preserves parent's persistence and tests five distinct event/penalty mechanisms. B01 limitation: its signed amount and close product also rewards low-amount/weak-close positive-return cases; retain exact failed definition, do not silently repair it.
- After wave 2: B05/B07/B08 all 0.15/1.1, B06 0.10/0.9, B09 0.15/1.2. No candidate strictly exceeds parent CAGR-bin lower edge; B09 ties both advisory metrics. B07/B08 prediction_hit=true only. Broad climax penalties show contrary evidence. Wave 3 therefore avoids scaling that penalty or a threshold grid, instead tests session demand, absorption, failed follow-through, turnover/amount contrast and amount/return-volatility contrast.

## Submitted specs through wave 3

```json
[
  {
    "label": "PARENT",
    "mechanism": "Matched parent: centered daily relative-participation persistence",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "NEW relative daily participation: replace parent mean vol-scaled return with 20-step mean centered cross-sectional single-step return rank. This measures repeated outperformance of peers, including days of negative absolute movement, rather than N08's absolute positive frequency or the parent magnitude mean. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; comparison with N08 distinguishes relative from absolute participation.",
    "regime_prediction": "dispersion:high>low"
  },
  {
    "label": "B01",
    "mechanism": "Amount-supported strong-close breakout",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    a = fillna(2.0 * X['amount_ratio_5_20'] - 1.0,0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + a * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Replace 20-step relative-return persistence by contemporaneous traded-amount change rank times positive return rank impulse times signed close-position. Strong participation with a strong close confirms a breakout; high participation with a weak close subtracts. Expected stronger broad participation when breadth is high. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "breadth:high>low"
  },
  {
    "label": "B02",
    "mechanism": "Prior range-contraction release",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(1.0 - shift(rolling_mean(X['intraday_range_rank'],5),1),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    a = fillna(X['amount_ratio_5_20'],0.0)\n    c = fillna(X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + 2.0 * q * r * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Replace persistence by current positive return impulse with traded-amount confirmation and strong close, conditional continuously on prior five-step range contraction. Contraction is lagged; no price-high breakout is claimed. Expected stronger under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "volatility:low>high"
  },
  {
    "label": "B03",
    "mechanism": "High-participation failed-breakout rejection",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    a = fillna(X['amount_ratio_5_20'],0.0)\n    g = fillna(maximum(2.0 * X['gap_return_rank'] - 1.0,0.0),0.0)\n    c = fillna(maximum(1.0 - 2.0 * X['close_pos_in_range'],0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * a * g * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Augment parent's unchanged persistence with a penalty for high gap-return rank followed by a weak close when traded-amount change rank is high. Distinguishes opening enthusiasm that fails by the close from supported continuation. Expected larger benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "dispersion:high>low"
  },
  {
    "label": "B04",
    "mechanism": "Amount-acceleration confirmed trend initiation",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    a = fillna(X['amount_ratio_5_20'] - shift(X['amount_ratio_5_20'],5),0.0)\n    j = fillna(rolling_mean(X['return_rank'],3) - shift(rolling_mean(X['return_rank'],10),3),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + 2.0 * maximum(a,0.0) * maximum(j,0.0) * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Replace persistence with an interaction between improving traded-amount change rank and a three-step return-rank upswing relative to the preceding ten-step baseline, confirmed by closing position. This detects new participation acceleration, not stable leadership. Expected larger benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "dispersion:high>low"
  },
  {
    "label": "B05",
    "mechanism": "Price-participation divergence exhaustion",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    d = fillna(maximum(shift(X['amount_ratio_5_20'],5) - X['amount_ratio_5_20'],0.0),0.0)\n    e = fillna(maximum(2.0 * X['return_20_rank'] - 1.0,0.0),0.0)\n    c = fillna(1.0 - X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * d * e * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize an established short trend whose traded-amount change rank has fallen over five steps and whose current close lacks conviction. Tests participation divergence before exhaustion rather than buying amount strength. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "dispersion:high>low"
  },
  {
    "label": "B06",
    "mechanism": "Climactic range-expansion exhaustion",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    a = fillna(X['amount_ratio_5_20'],0.0)\n    w = fillna(X['intraday_range_rank'],0.0)\n    e = fillna(maximum(2.0 * X['return_60_rank'] - 1.0,0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * a * w * e * r\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize a high-participation, wide-range positive impulse after high sixty-step return rank. This tests trend-age-dependent climax risk even when the close is strong; it is separate from gap failure and declining participation. Expected greater benefit under high volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "volatility:high>low"
  },
  {
    "label": "B07",
    "mechanism": "Orderly low-participation pullback",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    d = fillna(maximum(1.0 - 2.0 * X['return_rank'],0.0),0.0)\n    a = fillna(1.0 - X['amount_ratio_5_20'],0.0)\n    q = fillna(1.0 - X['intraday_range_rank'],0.0)\n    c = fillna(X['close_pos_in_range'],0.0)\n    t = fillna(maximum(2.0 * X['return_20_rank'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * d * a * q * c * t\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward relative-return pullbacks inside a positive twenty-step trend when participation and range are low but the close is firm. Hypothesis is temporary supply withdrawal, not an immediate positive-return breakout. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "volatility:low>high"
  },
  {
    "label": "B08",
    "mechanism": "Impulse followed by quiet retest",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    impulse = fillna(X['amount_ratio_5_20'] * maximum(2.0 * X['return_rank'] - 1.0,0.0) * X['close_pos_in_range'],0.0)\n    prior = shift(impulse,2)\n    quiet = fillna((1.0 - X['amount_ratio_5_20']) * (1.0 - X['intraday_range_rank']),0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * fillna(prior,0.0) * quiet * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward a firm close on a quiet narrow-range retest exactly two steps after an amount-supported positive impulse. Tests event ordering and delayed validation, not a rolling leadership statistic. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "volatility:low>high"
  },
  {
    "label": "B09",
    "mechanism": "Cluster-relative participation-led launch",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    j = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    a = fillna(maximum(X['amount_ratio_5_20'] - shift(X['amount_ratio_5_20'],5),0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * j * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add synchronous five-step improvements in cluster-relative return rank and traded-amount change rank, signed by close position. Tests new local relative-strength initiation within a cluster rather than persistent cross-sectional leadership or broad cash timing. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "dispersion:high>low"
  },
  {
    "label": "B10",
    "mechanism": "Session-demand versus opening-gap proxy",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    d = fillna(maximum(X['return_rank'] - X['gap_return_rank'],0.0),0.0)\n    a = fillna(maximum(2.0 * X['amount_ratio_5_20'] - 1.0,0.0),0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * d * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward return-rank strength exceeding gap-return rank, accompanied by high traded-amount change and a firm close. The rank difference is a proxy for session demand, not raw intraday return. Tests confirmation earned after the opening gap. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "volatility:low>high"
  },
  {
    "label": "B11",
    "mechanism": "High-effort narrow-range absorption",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    a = fillna(maximum(2.0 * X['amount_ratio_5_20'] - 1.0,0.0),0.0)\n    q = fillna(1.0 - X['intraday_range_rank'],0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * a * q * c * r\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward high traded-amount change alongside a narrow current range, firm close and positive relative impulse. Hypothesis: concentrated demand can absorb supply without wide price oscillation; it does not require prior contraction or a recent breakout event. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "volatility:low>high"
  },
  {
    "label": "B12",
    "mechanism": "Failed next-step follow-through",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    impulse = fillna(X['amount_ratio_5_20'] * maximum(2.0 * X['return_rank'] - 1.0,0.0) * X['close_pos_in_range'],0.0)\n    prior = fillna(shift(impulse,1),0.0)\n    loss = fillna(maximum(1.0 - 2.0 * X['return_rank'],0.0),0.0)\n    c = fillna(1.0 - X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * prior * loss * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize a strong amount-supported impulse immediately followed by relative-return weakness and a weak close. Tests explicit failed follow-through as a two-event sequence, rather than same-step gap rejection or a slow fading-participation trend. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "dispersion:high>low"
  },
  {
    "label": "B13",
    "mechanism": "Crowded turnover without incremental participation",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    churn = fillna(maximum(X['turnover_rank'] - X['amount_ratio_5_20'],0.0),0.0)\n    age = fillna(maximum(2.0 * X['return_60_rank'] - 1.0,0.0),0.0)\n    c = fillna(1.0 - X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * churn * age * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize high turnover rank relative to traded-amount change rank in an extended long trend with an unconvincing close. Tests recycling/crowding without incremental participation, separate from high amount itself. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "dispersion:high>low"
  },
  {
    "label": "B14",
    "mechanism": "Participation expansion separated from volatility expansion",
    "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    demand = fillna(maximum(X['amount_ratio_5_20'] - X['vol_ratio_5_20'],0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * demand * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
    "construction": {
      "mode": "long_only",
      "rebalance_step": 10,
      "top_k": 2,
      "volatility_target": 0.95,
      "weight_cap": 0.5,
      "cash_gate": "off"
    },
    "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add a positive impulse only to the extent traded-amount ratio rank exceeds RETURN-VOLATILITY ratio rank, signed by close position. Both inputs are ranks; neither is interpreted as raw volume. Tests participation growth distinct from noise growth. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
    "regime_prediction": "volatility:low>high"
  }
]
```

## Completed waves 1–2: exact payloads and complete responses

```json
[
  {
    "wave": 1,
    "labels": [
      "PARENT",
      "B01",
      "B02",
      "B03",
      "B04"
    ],
    "payload": {
      "campaign_id": "r108b-aer17-volume-breakout",
      "vault": "V1",
      "submissions": [
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "NEW relative daily participation: replace parent mean vol-scaled return with 20-step mean centered cross-sectional single-step return rank. This measures repeated outperformance of peers, including days of negative absolute movement, rather than N08's absolute positive frequency or the parent magnitude mean. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; comparison with N08 distinguishes relative from absolute participation.",
          "regime_prediction": "dispersion:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    a = fillna(2.0 * X['amount_ratio_5_20'] - 1.0,0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + a * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Replace 20-step relative-return persistence by contemporaneous traded-amount change rank times positive return rank impulse times signed close-position. Strong participation with a strong close confirms a breakout; high participation with a weak close subtracts. Expected stronger broad participation when breadth is high. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "breadth:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    q = fillna(1.0 - shift(rolling_mean(X['intraday_range_rank'],5),1),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    a = fillna(X['amount_ratio_5_20'],0.0)\n    c = fillna(X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + 2.0 * q * r * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Replace persistence by current positive return impulse with traded-amount confirmation and strong close, conditional continuously on prior five-step range contraction. Contraction is lagged; no price-high breakout is claimed. Expected stronger under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    a = fillna(X['amount_ratio_5_20'],0.0)\n    g = fillna(maximum(2.0 * X['gap_return_rank'] - 1.0,0.0),0.0)\n    c = fillna(maximum(1.0 - 2.0 * X['close_pos_in_range'],0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * a * g * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Augment parent's unchanged persistence with a penalty for high gap-return rank followed by a weak close when traded-amount change rank is high. Distinguishes opening enthusiasm that fails by the close from supported continuation. Expected larger benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "dispersion:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    a = fillna(X['amount_ratio_5_20'] - shift(X['amount_ratio_5_20'],5),0.0)\n    j = fillna(rolling_mean(X['return_rank'],3) - shift(rolling_mean(X['return_rank'],10),3),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + 2.0 * maximum(a,0.0) * maximum(j,0.0) * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Replace persistence with an interaction between improving traded-amount change rank and a three-step return-rank upswing relative to the preceding ten-step baseline, confirmed by closing position. This detects new participation acceleration, not stable leadership. Expected larger benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "dispersion:high>low"
        }
      ]
    },
    "result": {
      "content": [
        {
          "type": "text",
          "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"cca2591e2776413ca01394659ba90e8f\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.65, -0.85, -0.47], \"breadth_low\": [0.87, 0.63, 1.07], \"breadth_mid\": [0.23, 0.08, 0.4], \"cluster_hhi\": [0.56, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.02], \"dispersion_high\": [0.11, -0.11, 0.33], \"dispersion_low\": [0.14, 0.04, 0.23], \"dispersion_mid\": [0.23, 0.07, 0.38], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.0, 0.35], \"excess_dd_duration_frac\": [0.15, 0.1, 0.5], \"excess_gross_sharpe\": [1.2, 0.5, 2.1], \"excess_max_dd\": [0.14, 0.11, 0.31], \"excess_sharpe\": [1.2, 0.4, 2.0], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [25.0, 22.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.05], \"rank_ic_10\": [0.06, 0.01, 0.1], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.11, 20.62, 26.05], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.75, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, -0.02, 0.37], \"volatility_low\": [0.21, 0.04, 0.42], \"volatility_mid\": [0.12, 0.01, 0.25], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": false}}, {\"index\": 1, \"trial_id\": \"b2b76f7498794d95ba3fbf4256617e4f\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.7, -0.85, -0.51], \"breadth_low\": [0.85, 0.68, 1.07], \"breadth_mid\": [0.25, 0.06, 0.4], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.09, -0.12, 0.35], \"dispersion_low\": [0.12, 0.02, 0.22], \"dispersion_mid\": [0.22, 0.08, 0.36], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.05, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.6], \"excess_gross_sharpe\": [1.2, 0.6, 1.8], \"excess_max_dd\": [0.14, 0.12, 0.31], \"excess_sharpe\": [1.1, 0.5, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.49, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [25.0, 21.0, 30.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, -0.01, 0.12], \"rank_ic_5\": [0.05, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.99, 0.97, 1.0], \"turnover\": [23.43, 20.2, 26.4], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.55, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.12, -0.01, 0.3], \"volatility_low\": [0.22, 0.06, 0.39], \"volatility_mid\": [0.11, -0.01, 0.25], \"volatility_rank\": [0.28, 0.25, 0.3]}, \"prediction_hit\": false}}, {\"index\": 2, \"trial_id\": \"7b91183f039f4cefa00780fb9729a20f\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.73, -0.89, -0.56], \"breadth_low\": [0.85, 0.65, 1.03], \"breadth_mid\": [0.25, 0.04, 0.45], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.04, 0.01], \"dispersion_high\": [0.07, -0.2, 0.31], \"dispersion_low\": [0.12, 0.01, 0.21], \"dispersion_mid\": [0.2, 0.07, 0.31], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.2, 0.1, 0.6], \"excess_gross_sharpe\": [1.1, 0.5, 1.7], \"excess_max_dd\": [0.15, 0.12, 0.33], \"excess_sharpe\": [1.0, 0.4, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [26.0, 21.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.05, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.02, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.13], \"rank_ic_5\": [0.05, 0.02, 0.08], \"rank_ic_60\": [0.06, 0.01, 0.14], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.97, 1.0], \"turnover\": [23.43, 21.08, 26.4], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.05, 0.0, 0.15], \"volatility_high\": [0.12, -0.04, 0.3], \"volatility_low\": [0.18, -0.01, 0.34], \"volatility_mid\": [0.11, -0.03, 0.25], \"volatility_rank\": [0.28, 0.25, 0.3]}, \"prediction_hit\": true}}, {\"index\": 3, \"trial_id\": \"0e157f6662c743ad83e22efb4fe355b1\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.65, -0.89, -0.34], \"breadth_low\": [0.87, 0.67, 1.06], \"breadth_mid\": [0.23, 0.07, 0.39], \"cluster_hhi\": [0.56, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.11, -0.14, 0.35], \"dispersion_low\": [0.13, 0.03, 0.23], \"dispersion_mid\": [0.23, 0.1, 0.38], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.05, 0.35], \"excess_dd_duration_frac\": [0.15, 0.1, 0.5], \"excess_gross_sharpe\": [1.2, 0.6, 2.1], \"excess_max_dd\": [0.14, 0.11, 0.31], \"excess_sharpe\": [1.1, 0.5, 2.0], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [25.0, 21.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.05, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.02, 0.11], \"rank_ic_20\": [0.06, 0.01, 0.11], \"rank_ic_5\": [0.04, 0.01, 0.09], \"rank_ic_60\": [0.06, 0.0, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.27, 19.73, 25.9], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.55, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, 0.0, 0.41], \"volatility_low\": [0.21, 0.04, 0.37], \"volatility_mid\": [0.12, -0.02, 0.25], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": false}}, {\"index\": 4, \"trial_id\": \"67e51ef21f9f496bbe91b90ba76233a7\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.7, -0.88, -0.51], \"breadth_low\": [0.86, 0.67, 1.04], \"breadth_mid\": [0.23, 0.07, 0.42], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.07, -0.14, 0.29], \"dispersion_low\": [0.13, 0.02, 0.24], \"dispersion_mid\": [0.22, 0.1, 0.38], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.05, 0.25], \"excess_dd_duration_frac\": [0.15, 0.1, 0.55], \"excess_gross_sharpe\": [1.1, 0.5, 1.8], \"excess_max_dd\": [0.14, 0.11, 0.29], \"excess_sharpe\": [1.0, 0.4, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [26.0, 22.0, 31.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.05, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.02, 0.1], \"rank_ic_20\": [0.06, 0.02, 0.12], \"rank_ic_5\": [0.05, 0.02, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.97, 0.99], \"turnover\": [22.7, 20.02, 25.16], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.55, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.11, -0.05, 0.26], \"volatility_low\": [0.21, 0.05, 0.38], \"volatility_mid\": [0.12, 0.01, 0.25], \"volatility_rank\": [0.28, 0.26, 0.31]}, \"prediction_hit\": false}}]}"
        }
      ]
    }
  },
  {
    "wave": 2,
    "labels": [
      "B05",
      "B06",
      "B07",
      "B08",
      "B09"
    ],
    "payload": {
      "campaign_id": "r108b-aer17-volume-breakout",
      "vault": "V1",
      "submissions": [
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    d = fillna(maximum(shift(X['amount_ratio_5_20'],5) - X['amount_ratio_5_20'],0.0),0.0)\n    e = fillna(maximum(2.0 * X['return_20_rank'] - 1.0,0.0),0.0)\n    c = fillna(1.0 - X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * d * e * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize an established short trend whose traded-amount change rank has fallen over five steps and whose current close lacks conviction. Tests participation divergence before exhaustion rather than buying amount strength. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "dispersion:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    a = fillna(X['amount_ratio_5_20'],0.0)\n    w = fillna(X['intraday_range_rank'],0.0)\n    e = fillna(maximum(2.0 * X['return_60_rank'] - 1.0,0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * a * w * e * r\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize a high-participation, wide-range positive impulse after high sixty-step return rank. This tests trend-age-dependent climax risk even when the close is strong; it is separate from gap failure and declining participation. Expected greater benefit under high volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    d = fillna(maximum(1.0 - 2.0 * X['return_rank'],0.0),0.0)\n    a = fillna(1.0 - X['amount_ratio_5_20'],0.0)\n    q = fillna(1.0 - X['intraday_range_rank'],0.0)\n    c = fillna(X['close_pos_in_range'],0.0)\n    t = fillna(maximum(2.0 * X['return_20_rank'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * d * a * q * c * t\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward relative-return pullbacks inside a positive twenty-step trend when participation and range are low but the close is firm. Hypothesis is temporary supply withdrawal, not an immediate positive-return breakout. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    impulse = fillna(X['amount_ratio_5_20'] * maximum(2.0 * X['return_rank'] - 1.0,0.0) * X['close_pos_in_range'],0.0)\n    prior = shift(impulse,2)\n    quiet = fillna((1.0 - X['amount_ratio_5_20']) * (1.0 - X['intraday_range_rank']),0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * fillna(prior,0.0) * quiet * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward a firm close on a quiet narrow-range retest exactly two steps after an amount-supported positive impulse. Tests event ordering and delayed validation, not a rolling leadership statistic. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    j = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    a = fillna(maximum(X['amount_ratio_5_20'] - shift(X['amount_ratio_5_20'],5),0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * j * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add synchronous five-step improvements in cluster-relative return rank and traded-amount change rank, signed by close position. Tests new local relative-strength initiation within a cluster rather than persistent cross-sectional leadership or broad cash timing. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "dispersion:high>low"
        }
      ]
    },
    "result": {
      "content": [
        {
          "type": "text",
          "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"c0a62d9fe7fd493d996cd1ab4cb4e97e\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.69, -0.87, -0.49], \"breadth_low\": [0.85, 0.66, 1.1], \"breadth_mid\": [0.25, 0.06, 0.42], \"cluster_hhi\": [0.56, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.08, -0.12, 0.32], \"dispersion_low\": [0.14, 0.02, 0.22], \"dispersion_mid\": [0.23, 0.1, 0.33], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.0, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.5], \"excess_gross_sharpe\": [1.2, 0.5, 1.8], \"excess_max_dd\": [0.14, 0.1, 0.28], \"excess_sharpe\": [1.1, 0.4, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [24.0, 20.0, 28.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, -0.01, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, -0.02, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.12, 20.61, 26.25], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.75, 0.55, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.13, -0.07, 0.31], \"volatility_low\": [0.19, 0.05, 0.38], \"volatility_mid\": [0.14, -0.01, 0.28], \"volatility_rank\": [0.29, 0.26, 0.31]}, \"prediction_hit\": false}}, {\"index\": 1, \"trial_id\": \"ae2a33a7eeb84dcc924f6910ad05a028\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.67, -0.86, -0.41], \"breadth_low\": [0.84, 0.65, 1.0], \"breadth_mid\": [0.17, 0.01, 0.35], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [0.0, -0.03, 0.03], \"dispersion_high\": [0.05, -0.26, 0.3], \"dispersion_low\": [0.15, 0.06, 0.25], \"dispersion_mid\": [0.18, 0.05, 0.32], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.25], \"excess_dd_duration_frac\": [0.15, 0.1, 0.8], \"excess_gross_sharpe\": [1.0, 0.3, 1.6], \"excess_max_dd\": [0.18, 0.13, 0.32], \"excess_sharpe\": [0.9, 0.3, 1.6], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 20.0, 30.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.01, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.0, 0.05], \"rank_ic_10\": [0.06, 0.0, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.04, 0.0, 0.08], \"rank_ic_60\": [0.06, -0.01, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.12, 20.45, 25.94], \"underwater_1_5\": [0.05, 0.0, 0.05], \"underwater_21_plus\": [0.8, 0.65, 0.9], \"underwater_6_20\": [0.1, 0.0, 0.15], \"volatility_high\": [0.14, -0.07, 0.36], \"volatility_low\": [0.18, 0.02, 0.37], \"volatility_mid\": [0.06, -0.08, 0.2], \"volatility_rank\": [0.27, 0.24, 0.29]}, \"prediction_hit\": false}}, {\"index\": 2, \"trial_id\": \"295ee1edc423410aaf9510ff5d1b260a\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.63, -0.87, -0.38], \"breadth_low\": [0.86, 0.65, 1.1], \"breadth_mid\": [0.21, 0.02, 0.37], \"cluster_hhi\": [0.56, 0.53, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.04, 0.02], \"dispersion_high\": [0.1, -0.14, 0.37], \"dispersion_low\": [0.15, 0.05, 0.23], \"dispersion_mid\": [0.22, 0.07, 0.34], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.0, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.5], \"excess_gross_sharpe\": [1.2, 0.4, 2.0], \"excess_max_dd\": [0.15, 0.1, 0.33], \"excess_sharpe\": [1.1, 0.3, 1.9], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [11.0, 10.0, 14.0], \"holding_p75\": [24.0, 20.0, 28.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.02, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.05, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.01, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.55, 20.16, 26.08], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, -0.01, 0.37], \"volatility_low\": [0.21, 0.05, 0.39], \"volatility_mid\": [0.11, -0.03, 0.27], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": true}}, {\"index\": 3, \"trial_id\": \"f898845d5dce40aabac6cb550e1926b6\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.63, -0.87, -0.38], \"breadth_low\": [0.86, 0.65, 1.08], \"breadth_mid\": [0.22, 0.04, 0.41], \"cluster_hhi\": [0.56, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.1, -0.14, 0.36], \"dispersion_low\": [0.14, 0.04, 0.22], \"dispersion_mid\": [0.23, 0.1, 0.36], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.05, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.55], \"excess_gross_sharpe\": [1.2, 0.6, 1.9], \"excess_max_dd\": [0.14, 0.1, 0.31], \"excess_sharpe\": [1.1, 0.6, 1.9], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 20.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, -0.01, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, -0.02, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.25, 20.63, 25.93], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, -0.03, 0.36], \"volatility_low\": [0.21, -0.01, 0.36], \"volatility_mid\": [0.12, 0.0, 0.26], \"volatility_rank\": [0.28, 0.26, 0.31]}, \"prediction_hit\": true}}, {\"index\": 4, \"trial_id\": \"44512f818d1640fc8b04cf82167bd1d4\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.63, -0.84, -0.36], \"breadth_low\": [0.87, 0.67, 1.06], \"breadth_mid\": [0.23, 0.01, 0.41], \"cluster_hhi\": [0.56, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.04, 0.01], \"dispersion_high\": [0.11, -0.16, 0.35], \"dispersion_low\": [0.14, 0.05, 0.23], \"dispersion_mid\": [0.24, 0.12, 0.38], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.0, 0.35], \"excess_dd_duration_frac\": [0.15, 0.1, 0.5], \"excess_gross_sharpe\": [1.3, 0.4, 2.0], \"excess_max_dd\": [0.14, 0.12, 0.33], \"excess_sharpe\": [1.2, 0.3, 1.9], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 20.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.57], \"monotonicity\": [0.04, 0.02, 0.08], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.05], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.11], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.25, 20.67, 25.77], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.75, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, -0.06, 0.37], \"volatility_low\": [0.22, 0.04, 0.4], \"volatility_mid\": [0.13, -0.01, 0.27], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": false}}]}"
        }
      ]
    }
  },
  {
    "wave": 3,
    "labels": [
      "B10",
      "B11",
      "B12",
      "B13",
      "B14"
    ],
    "payload": {
      "campaign_id": "r108b-aer17-volume-breakout",
      "vault": "V1",
      "submissions": [
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    d = fillna(maximum(X['return_rank'] - X['gap_return_rank'],0.0),0.0)\n    a = fillna(maximum(2.0 * X['amount_ratio_5_20'] - 1.0,0.0),0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * d * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward return-rank strength exceeding gap-return rank, accompanied by high traded-amount change and a firm close. The rank difference is a proxy for session demand, not raw intraday return. Tests confirmation earned after the opening gap. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    a = fillna(maximum(2.0 * X['amount_ratio_5_20'] - 1.0,0.0),0.0)\n    q = fillna(1.0 - X['intraday_range_rank'],0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * a * q * c * r\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward high traded-amount change alongside a narrow current range, firm close and positive relative impulse. Hypothesis: concentrated demand can absorb supply without wide price oscillation; it does not require prior contraction or a recent breakout event. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    impulse = fillna(X['amount_ratio_5_20'] * maximum(2.0 * X['return_rank'] - 1.0,0.0) * X['close_pos_in_range'],0.0)\n    prior = fillna(shift(impulse,1),0.0)\n    loss = fillna(maximum(1.0 - 2.0 * X['return_rank'],0.0),0.0)\n    c = fillna(1.0 - X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * prior * loss * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize a strong amount-supported impulse immediately followed by relative-return weakness and a weak close. Tests explicit failed follow-through as a two-event sequence, rather than same-step gap rejection or a slow fading-participation trend. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "dispersion:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    churn = fillna(maximum(X['turnover_rank'] - X['amount_ratio_5_20'],0.0),0.0)\n    age = fillna(maximum(2.0 * X['return_60_rank'] - 1.0,0.0),0.0)\n    c = fillna(1.0 - X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * churn * age * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize high turnover rank relative to traded-amount change rank in an extended long trend with an unconvincing close. Tests recycling/crowding without incremental participation, separate from high amount itself. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "dispersion:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    demand = fillna(maximum(X['amount_ratio_5_20'] - X['vol_ratio_5_20'],0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * demand * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add a positive impulse only to the extent traded-amount ratio rank exceeds RETURN-VOLATILITY ratio rank, signed by close position. Both inputs are ranks; neither is interpreted as raw volume. Tests participation growth distinct from noise growth. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        }
      ]
    },
    "result": {
      "content": [
        {
          "type": "text",
          "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"8d60347339844945883d8c74d2cea832\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.71, -0.88, -0.52], \"breadth_low\": [0.87, 0.66, 1.06], \"breadth_mid\": [0.24, 0.02, 0.42], \"cluster_hhi\": [0.56, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.02], \"dispersion_high\": [0.07, -0.19, 0.35], \"dispersion_low\": [0.14, 0.03, 0.23], \"dispersion_mid\": [0.23, 0.08, 0.38], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.05, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.55], \"excess_gross_sharpe\": [1.1, 0.5, 1.8], \"excess_max_dd\": [0.14, 0.12, 0.3], \"excess_sharpe\": [1.1, 0.4, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 22.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.01, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.12], \"rank_ic_20\": [0.06, -0.01, 0.14], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.01, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 0.99], \"turnover\": [22.68, 20.31, 25.75], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.75, 0.55, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.13, -0.06, 0.32], \"volatility_low\": [0.19, 0.04, 0.37], \"volatility_mid\": [0.12, -0.02, 0.25], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": true}}, {\"index\": 1, \"trial_id\": \"ddeffbbb04704d1fa9322c39bc2666bc\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.72, -0.89, -0.54], \"breadth_low\": [0.88, 0.67, 1.08], \"breadth_mid\": [0.25, 0.07, 0.41], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.07, -0.14, 0.32], \"dispersion_low\": [0.14, 0.03, 0.24], \"dispersion_mid\": [0.22, 0.06, 0.36], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.05, 0.25], \"excess_dd_duration_frac\": [0.2, 0.1, 0.5], \"excess_gross_sharpe\": [1.1, 0.5, 1.7], \"excess_max_dd\": [0.14, 0.12, 0.27], \"excess_sharpe\": [1.1, 0.5, 1.6], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 22.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.04, 0.01, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [22.67, 19.92, 25.46], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.13, -0.04, 0.3], \"volatility_low\": [0.21, 0.0, 0.4], \"volatility_mid\": [0.11, -0.03, 0.25], \"volatility_rank\": [0.28, 0.25, 0.3]}, \"prediction_hit\": true}}, {\"index\": 2, \"trial_id\": \"9297763f748d4594b2020df23fd1caf1\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.66, -0.86, -0.41], \"breadth_low\": [0.86, 0.68, 1.06], \"breadth_mid\": [0.22, 0.06, 0.39], \"cluster_hhi\": [0.56, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.1, -0.11, 0.33], \"dispersion_low\": [0.13, 0.05, 0.23], \"dispersion_mid\": [0.22, 0.11, 0.35], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.0, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.55], \"excess_gross_sharpe\": [1.2, 0.5, 1.8], \"excess_max_dd\": [0.14, 0.11, 0.3], \"excess_sharpe\": [1.1, 0.4, 1.8], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 20.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.05, 0.02, 0.08], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.05], \"rank_ic_10\": [0.06, 0.01, 0.1], \"rank_ic_20\": [0.06, 0.0, 0.11], \"rank_ic_5\": [0.04, 0.01, 0.09], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.41, 20.32, 26.52], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, -0.01, 0.35], \"volatility_low\": [0.18, 0.01, 0.35], \"volatility_mid\": [0.11, -0.03, 0.26], \"volatility_rank\": [0.28, 0.25, 0.3]}, \"prediction_hit\": false}}, {\"index\": 3, \"trial_id\": \"3ebc184185984fb1bf612d11415061ff\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.7, -0.87, -0.49], \"breadth_low\": [0.86, 0.62, 1.0], \"breadth_mid\": [0.23, 0.03, 0.37], \"cluster_hhi\": [0.56, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.0], \"dispersion_high\": [0.06, -0.18, 0.27], \"dispersion_low\": [0.14, 0.04, 0.26], \"dispersion_mid\": [0.22, 0.1, 0.32], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.05, 0.25], \"excess_dd_duration_frac\": [0.15, 0.1, 0.5], \"excess_gross_sharpe\": [1.1, 0.5, 1.8], \"excess_max_dd\": [0.15, 0.11, 0.29], \"excess_sharpe\": [1.0, 0.4, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 21.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.05, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.02, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.05, 0.02, 0.08], \"rank_ic_60\": [0.06, -0.01, 0.11], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.13, 20.5, 25.88], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.15], \"volatility_high\": [0.13, -0.03, 0.3], \"volatility_low\": [0.18, 0.05, 0.37], \"volatility_mid\": [0.12, -0.02, 0.26], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": false}}, {\"index\": 4, \"trial_id\": \"2e2826aa3ec049e1b7cff01494b7d696\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.66, -0.88, -0.41], \"breadth_low\": [0.86, 0.68, 1.06], \"breadth_mid\": [0.23, 0.03, 0.4], \"cluster_hhi\": [0.56, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.02], \"dispersion_high\": [0.1, -0.11, 0.38], \"dispersion_low\": [0.14, 0.06, 0.23], \"dispersion_mid\": [0.22, 0.11, 0.35], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.05, 0.3], \"excess_dd_duration_frac\": [0.2, 0.1, 0.5], \"excess_gross_sharpe\": [1.2, 0.5, 1.9], \"excess_max_dd\": [0.14, 0.11, 0.29], \"excess_sharpe\": [1.1, 0.4, 1.8], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 20.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.05, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.0, 0.11], \"rank_ic_20\": [0.06, -0.01, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, -0.02, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.4, 20.01, 26.43], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.0, 0.15], \"volatility_high\": [0.16, -0.02, 0.37], \"volatility_low\": [0.2, 0.03, 0.41], \"volatility_mid\": [0.11, -0.03, 0.25], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": true}}]}"
        }
      ]
    }
  }
]
```

## Parent feedback reread and post-wave-1 budget

```json
[
  {
    "status": "fulfilled",
    "value": {
      "content": [
        {
          "type": "text",
          "text": "{\"metrics\": {\"breadth_high\": [-0.65, -0.85, -0.47], \"breadth_low\": [0.87, 0.63, 1.07], \"breadth_mid\": [0.23, 0.08, 0.4], \"cluster_hhi\": [0.56, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.02], \"dispersion_high\": [0.11, -0.11, 0.33], \"dispersion_low\": [0.14, 0.04, 0.23], \"dispersion_mid\": [0.23, 0.07, 0.38], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.0, 0.35], \"excess_dd_duration_frac\": [0.15, 0.1, 0.5], \"excess_gross_sharpe\": [1.2, 0.5, 2.1], \"excess_max_dd\": [0.14, 0.11, 0.31], \"excess_sharpe\": [1.2, 0.4, 2.0], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 15.0], \"holding_p75\": [25.0, 22.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.05], \"rank_ic_10\": [0.06, 0.01, 0.1], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.11, 20.62, 26.05], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.75, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, -0.02, 0.37], \"volatility_low\": [0.21, 0.04, 0.42], \"volatility_mid\": [0.12, 0.01, 0.25], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": false}"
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
          "text": "{\"remaining\": {\"V1\": 13, \"V2\": 6}, \"C5\": 660, \"V0\": \"unlimited\"}"
        }
      ]
    }
  }
]
```

## Pending wave 3

```json
{
  "wave": 3,
  "labels": [
    "B10",
    "B11",
    "B12",
    "B13",
    "B14"
  ],
  "payload": {
    "campaign_id": "r108b-aer17-volume-breakout",
    "vault": "V1",
    "submissions": [
      {
        "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    d = fillna(maximum(X['return_rank'] - X['gap_return_rank'],0.0),0.0)\n    a = fillna(maximum(2.0 * X['amount_ratio_5_20'] - 1.0,0.0),0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * d * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
        "construction": {
          "mode": "long_only",
          "rebalance_step": 10,
          "top_k": 2,
          "volatility_target": 0.95,
          "weight_cap": 0.5,
          "cash_gate": "off"
        },
        "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward return-rank strength exceeding gap-return rank, accompanied by high traded-amount change and a firm close. The rank difference is a proxy for session demand, not raw intraday return. Tests confirmation earned after the opening gap. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
        "regime_prediction": "volatility:low>high"
      },
      {
        "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    a = fillna(maximum(2.0 * X['amount_ratio_5_20'] - 1.0,0.0),0.0)\n    q = fillna(1.0 - X['intraday_range_rank'],0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * a * q * c * r\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
        "construction": {
          "mode": "long_only",
          "rebalance_step": 10,
          "top_k": 2,
          "volatility_target": 0.95,
          "weight_cap": 0.5,
          "cash_gate": "off"
        },
        "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward high traded-amount change alongside a narrow current range, firm close and positive relative impulse. Hypothesis: concentrated demand can absorb supply without wide price oscillation; it does not require prior contraction or a recent breakout event. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
        "regime_prediction": "volatility:low>high"
      },
      {
        "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    impulse = fillna(X['amount_ratio_5_20'] * maximum(2.0 * X['return_rank'] - 1.0,0.0) * X['close_pos_in_range'],0.0)\n    prior = fillna(shift(impulse,1),0.0)\n    loss = fillna(maximum(1.0 - 2.0 * X['return_rank'],0.0),0.0)\n    c = fillna(1.0 - X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * prior * loss * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
        "construction": {
          "mode": "long_only",
          "rebalance_step": 10,
          "top_k": 2,
          "volatility_target": 0.95,
          "weight_cap": 0.5,
          "cash_gate": "off"
        },
        "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize a strong amount-supported impulse immediately followed by relative-return weakness and a weak close. Tests explicit failed follow-through as a two-event sequence, rather than same-step gap rejection or a slow fading-participation trend. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
        "regime_prediction": "dispersion:high>low"
      },
      {
        "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    churn = fillna(maximum(X['turnover_rank'] - X['amount_ratio_5_20'],0.0),0.0)\n    age = fillna(maximum(2.0 * X['return_60_rank'] - 1.0,0.0),0.0)\n    c = fillna(1.0 - X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * churn * age * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
        "construction": {
          "mode": "long_only",
          "rebalance_step": 10,
          "top_k": 2,
          "volatility_target": 0.95,
          "weight_cap": 0.5,
          "cash_gate": "off"
        },
        "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize high turnover rank relative to traded-amount change rank in an extended long trend with an unconvincing close. Tests recycling/crowding without incremental participation, separate from high amount itself. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
        "regime_prediction": "dispersion:high>low"
      },
      {
        "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    demand = fillna(maximum(X['amount_ratio_5_20'] - X['vol_ratio_5_20'],0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * demand * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
        "construction": {
          "mode": "long_only",
          "rebalance_step": 10,
          "top_k": 2,
          "volatility_target": 0.95,
          "weight_cap": 0.5,
          "cash_gate": "off"
        },
        "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add a positive impulse only to the extent traded-amount ratio rank exceeds RETURN-VOLATILITY ratio rank, signed by close position. Both inputs are ranks; neither is interpreted as raw volume. Tests participation growth distinct from noise growth. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
        "regime_prediction": "volatility:low>high"
      }
    ]
  }
}
```

Timing: allowed information tools do not return timestamps. Start/end wall-clock timestamps and complete elapsed time are not observed; no date or environment lookup performed. Tool-reported execution/wait wall time will be recorded at completion as a lower bound only.

## V1 completion and pre-V2 identity lock

V1: 18 successful submissions = 17 new candidates + 1 matched parent. Four waves of 5, 5, 5, 3. No failed payloads, rejected submissions or retries observed. All new candidates fail the predeclared strict parent-superiority test. B09 ties parent at the disclosed metric bins; a digest tie-break is not economic evidence.

- After wave 2: B05/B07/B08 all 0.15/1.1, B06 0.10/0.9, B09 0.15/1.2. No candidate strictly exceeds parent CAGR-bin lower edge; B09 ties both advisory metrics. B07/B08 prediction_hit=true only. Broad climax penalties show contrary evidence. Wave 3 therefore avoids scaling that penalty or a threshold grid, instead tests session demand, absorption, failed follow-through, turnover/amount contrast and amount/return-volatility contrast.
- After wave 3: B10/B11=0.10/1.1, B12/B14=0.15/1.1, B13=0.10/1.0. None exceeds parent; B10/B11/B14 regime predictions hit without economic superiority. Last wave tests three remaining mechanistic distinctions (asset-specific versus common participation shock, recent drawdown repair, signed-return reversal sequence), not parameter adjustments or combinations chosen from a V2 result.
- After wave 4: B15=0.10/1.1, B16/B17=0.15/1.1. All 17 new candidates fail the predeclared strict parent-superiority test. No new candidate exceeds the parent's 0.15 CAGR-bin lower edge; B09 alone ties parent Sharpe 1.2. Continue the authorized six V2 threshold-only replays without claiming improvement. Select top six of ALL V1 definitions including parent under exact advisory order: excess_cagr_band[0] descending, excess_sharpe[0] descending, locally defined canonical-spec SHA256 ascending, trial_id ascending. Never use interval index 2 for ranking.

### Exact waves 3 and 4, with complete feedback

```json
[
  {
    "wave": 3,
    "labels": [
      "B10",
      "B11",
      "B12",
      "B13",
      "B14"
    ],
    "payload": {
      "campaign_id": "r108b-aer17-volume-breakout",
      "vault": "V1",
      "submissions": [
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    d = fillna(maximum(X['return_rank'] - X['gap_return_rank'],0.0),0.0)\n    a = fillna(maximum(2.0 * X['amount_ratio_5_20'] - 1.0,0.0),0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * d * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward return-rank strength exceeding gap-return rank, accompanied by high traded-amount change and a firm close. The rank difference is a proxy for session demand, not raw intraday return. Tests confirmation earned after the opening gap. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    a = fillna(maximum(2.0 * X['amount_ratio_5_20'] - 1.0,0.0),0.0)\n    q = fillna(1.0 - X['intraday_range_rank'],0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * a * q * c * r\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward high traded-amount change alongside a narrow current range, firm close and positive relative impulse. Hypothesis: concentrated demand can absorb supply without wide price oscillation; it does not require prior contraction or a recent breakout event. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    impulse = fillna(X['amount_ratio_5_20'] * maximum(2.0 * X['return_rank'] - 1.0,0.0) * X['close_pos_in_range'],0.0)\n    prior = fillna(shift(impulse,1),0.0)\n    loss = fillna(maximum(1.0 - 2.0 * X['return_rank'],0.0),0.0)\n    c = fillna(1.0 - X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * prior * loss * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize a strong amount-supported impulse immediately followed by relative-return weakness and a weak close. Tests explicit failed follow-through as a two-event sequence, rather than same-step gap rejection or a slow fading-participation trend. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "dispersion:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    churn = fillna(maximum(X['turnover_rank'] - X['amount_ratio_5_20'],0.0),0.0)\n    age = fillna(maximum(2.0 * X['return_60_rank'] - 1.0,0.0),0.0)\n    c = fillna(1.0 - X['close_pos_in_range'],0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p - 2.0 * churn * age * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and penalize high turnover rank relative to traded-amount change rank in an extended long trend with an unconvincing close. Tests recycling/crowding without incremental participation, separate from high amount itself. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "dispersion:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    demand = fillna(maximum(X['amount_ratio_5_20'] - X['vol_ratio_5_20'],0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * demand * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add a positive impulse only to the extent traded-amount ratio rank exceeds RETURN-VOLATILITY ratio rank, signed by close position. Both inputs are ranks; neither is interpreted as raw volume. Tests participation growth distinct from noise growth. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        }
      ]
    },
    "result": {
      "content": [
        {
          "type": "text",
          "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"8d60347339844945883d8c74d2cea832\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.71, -0.88, -0.52], \"breadth_low\": [0.87, 0.66, 1.06], \"breadth_mid\": [0.24, 0.02, 0.42], \"cluster_hhi\": [0.56, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.02], \"dispersion_high\": [0.07, -0.19, 0.35], \"dispersion_low\": [0.14, 0.03, 0.23], \"dispersion_mid\": [0.23, 0.08, 0.38], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.05, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.55], \"excess_gross_sharpe\": [1.1, 0.5, 1.8], \"excess_max_dd\": [0.14, 0.12, 0.3], \"excess_sharpe\": [1.1, 0.4, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 22.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.01, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.12], \"rank_ic_20\": [0.06, -0.01, 0.14], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.01, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 0.99], \"turnover\": [22.68, 20.31, 25.75], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.75, 0.55, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.13, -0.06, 0.32], \"volatility_low\": [0.19, 0.04, 0.37], \"volatility_mid\": [0.12, -0.02, 0.25], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": true}}, {\"index\": 1, \"trial_id\": \"ddeffbbb04704d1fa9322c39bc2666bc\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.72, -0.89, -0.54], \"breadth_low\": [0.88, 0.67, 1.08], \"breadth_mid\": [0.25, 0.07, 0.41], \"cluster_hhi\": [0.56, 0.54, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.07, -0.14, 0.32], \"dispersion_low\": [0.14, 0.03, 0.24], \"dispersion_mid\": [0.22, 0.06, 0.36], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.05, 0.25], \"excess_dd_duration_frac\": [0.2, 0.1, 0.5], \"excess_gross_sharpe\": [1.1, 0.5, 1.7], \"excess_max_dd\": [0.14, 0.12, 0.27], \"excess_sharpe\": [1.1, 0.5, 1.6], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 22.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.04, 0.01, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [22.67, 19.92, 25.46], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.13, -0.04, 0.3], \"volatility_low\": [0.21, 0.0, 0.4], \"volatility_mid\": [0.11, -0.03, 0.25], \"volatility_rank\": [0.28, 0.25, 0.3]}, \"prediction_hit\": true}}, {\"index\": 2, \"trial_id\": \"9297763f748d4594b2020df23fd1caf1\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.66, -0.86, -0.41], \"breadth_low\": [0.86, 0.68, 1.06], \"breadth_mid\": [0.22, 0.06, 0.39], \"cluster_hhi\": [0.56, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.1, -0.11, 0.33], \"dispersion_low\": [0.13, 0.05, 0.23], \"dispersion_mid\": [0.22, 0.11, 0.35], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.0, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.55], \"excess_gross_sharpe\": [1.2, 0.5, 1.8], \"excess_max_dd\": [0.14, 0.11, 0.3], \"excess_sharpe\": [1.1, 0.4, 1.8], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 20.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.05, 0.02, 0.08], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.05], \"rank_ic_10\": [0.06, 0.01, 0.1], \"rank_ic_20\": [0.06, 0.0, 0.11], \"rank_ic_5\": [0.04, 0.01, 0.09], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.41, 20.32, 26.52], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, -0.01, 0.35], \"volatility_low\": [0.18, 0.01, 0.35], \"volatility_mid\": [0.11, -0.03, 0.26], \"volatility_rank\": [0.28, 0.25, 0.3]}, \"prediction_hit\": false}}, {\"index\": 3, \"trial_id\": \"3ebc184185984fb1bf612d11415061ff\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.7, -0.87, -0.49], \"breadth_low\": [0.86, 0.62, 1.0], \"breadth_mid\": [0.23, 0.03, 0.37], \"cluster_hhi\": [0.56, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.0], \"dispersion_high\": [0.06, -0.18, 0.27], \"dispersion_low\": [0.14, 0.04, 0.26], \"dispersion_mid\": [0.22, 0.1, 0.32], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.05, 0.25], \"excess_dd_duration_frac\": [0.15, 0.1, 0.5], \"excess_gross_sharpe\": [1.1, 0.5, 1.8], \"excess_max_dd\": [0.15, 0.11, 0.29], \"excess_sharpe\": [1.0, 0.4, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 21.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.54, 0.56], \"monotonicity\": [0.05, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.02, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.05, 0.02, 0.08], \"rank_ic_60\": [0.06, -0.01, 0.11], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.13, 20.5, 25.88], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.15], \"volatility_high\": [0.13, -0.03, 0.3], \"volatility_low\": [0.18, 0.05, 0.37], \"volatility_mid\": [0.12, -0.02, 0.26], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": false}}, {\"index\": 4, \"trial_id\": \"2e2826aa3ec049e1b7cff01494b7d696\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.66, -0.88, -0.41], \"breadth_low\": [0.86, 0.68, 1.06], \"breadth_mid\": [0.23, 0.03, 0.4], \"cluster_hhi\": [0.56, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.02], \"dispersion_high\": [0.1, -0.11, 0.38], \"dispersion_low\": [0.14, 0.06, 0.23], \"dispersion_mid\": [0.22, 0.11, 0.35], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.05, 0.3], \"excess_dd_duration_frac\": [0.2, 0.1, 0.5], \"excess_gross_sharpe\": [1.2, 0.5, 1.9], \"excess_max_dd\": [0.14, 0.11, 0.29], \"excess_sharpe\": [1.1, 0.4, 1.8], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 20.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.05, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.0, 0.11], \"rank_ic_20\": [0.06, -0.01, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, -0.02, 0.13], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.4, 20.01, 26.43], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.0, 0.15], \"volatility_high\": [0.16, -0.02, 0.37], \"volatility_low\": [0.2, 0.03, 0.41], \"volatility_mid\": [0.11, -0.03, 0.25], \"volatility_rank\": [0.28, 0.25, 0.31]}, \"prediction_hit\": true}}]}"
        }
      ]
    }
  },
  {
    "wave": 4,
    "labels": [
      "B15",
      "B16",
      "B17"
    ],
    "payload": {
      "campaign_id": "r108b-aer17-volume-breakout",
      "vault": "V1",
      "submissions": [
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    change = X['amount_ratio_5_20'] - shift(X['amount_ratio_5_20'],5)\n    common = fillna(cs_mean(change),0.0)\n    shock = fillna(maximum(change - common,0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * shock * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and isolate five-step traded-amount change-rank acceleration above its same-step asset-axis mean, interacting with a current positive relative impulse and signed closing position. This separates asset-specific initiation from common participation shifts solely inside asset scoring; no cash or allocation timing. Explicit fill handles all-NaN cs_mean. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "dispersion:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    repair = fillna(maximum(X['drawdown_60_rank'] - X['drawdown_20_rank'],0.0),0.0)\n    a = fillna(X['amount_ratio_5_20'],0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * repair * a * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward an amount-supported positive impulse with firm close where recent twenty-step drawdown rank is weaker than sixty-step drawdown rank. Tests repair of a recent dislocation within a less-damaged longer context, rather than extension of mature return leadership. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    finite_s = fillna(s,0.0)\n    now = where(finite_s > 0.0,1.0,0.0)\n    before = where(shift(finite_s,1) < 0.0,1.0,0.0)\n    earlier = where(shift(finite_s,2) < 0.0,1.0,0.0)\n    a = fillna(X['amount_ratio_5_20'],0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + now * before * earlier * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add an event bonus for the first positive signed volatility-scaled return after two consecutive negative signed returns when traded-amount change rank and close position confirm demand. This is an ordered reversal trigger, not average persistent leadership or a change to market-wide safe switching. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        }
      ]
    },
    "result": {
      "content": [
        {
          "type": "text",
          "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"5e136c9183f1423aa73e1de29b17e7b4\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.7, -0.87, -0.53], \"breadth_low\": [0.85, 0.68, 1.1], \"breadth_mid\": [0.25, 0.07, 0.41], \"cluster_hhi\": [0.56, 0.54, 0.59], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.01], \"dispersion_high\": [0.08, -0.13, 0.29], \"dispersion_low\": [0.15, 0.05, 0.24], \"dispersion_mid\": [0.22, 0.08, 0.33], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.1, 0.15, 0.0, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.55], \"excess_gross_sharpe\": [1.2, 0.5, 1.8], \"excess_max_dd\": [0.14, 0.1, 0.31], \"excess_sharpe\": [1.1, 0.4, 1.8], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 7.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 21.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.05, 0.02, 0.08], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.05], \"rank_ic_10\": [0.06, 0.0, 0.11], \"rank_ic_20\": [0.06, -0.03, 0.13], \"rank_ic_5\": [0.04, 0.01, 0.09], \"rank_ic_60\": [0.06, -0.03, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.97, 1.0], \"turnover\": [23.29, 19.96, 25.91], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.55, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.13, -0.04, 0.31], \"volatility_low\": [0.21, 0.06, 0.37], \"volatility_mid\": [0.11, -0.03, 0.22], \"volatility_rank\": [0.28, 0.25, 0.32]}, \"prediction_hit\": false}}, {\"index\": 1, \"trial_id\": \"bb37a8bebe1c41ac88712852eb4ec541\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.65, -0.85, -0.4], \"breadth_low\": [0.86, 0.69, 1.08], \"breadth_mid\": [0.23, 0.06, 0.39], \"cluster_hhi\": [0.56, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.05, 0.02], \"dispersion_high\": [0.1, -0.13, 0.34], \"dispersion_low\": [0.14, 0.04, 0.23], \"dispersion_mid\": [0.23, 0.07, 0.36], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.05, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.5], \"excess_gross_sharpe\": [1.2, 0.5, 1.8], \"excess_max_dd\": [0.14, 0.12, 0.3], \"excess_sharpe\": [1.1, 0.5, 1.7], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [26.0, 20.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.12], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.01, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [22.99, 20.51, 26.21], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, 0.01, 0.34], \"volatility_low\": [0.19, 0.02, 0.34], \"volatility_mid\": [0.13, 0.02, 0.26], \"volatility_rank\": [0.28, 0.26, 0.31]}, \"prediction_hit\": true}}, {\"index\": 2, \"trial_id\": \"fb4e48f1f7f5488daef0ee7879a0f915\", \"feedback\": {\"metrics\": {\"breadth_high\": [-0.64, -0.84, -0.4], \"breadth_low\": [0.85, 0.69, 1.03], \"breadth_mid\": [0.23, 0.06, 0.42], \"cluster_hhi\": [0.56, 0.53, 0.58], \"commission_tax\": [0.0, 0.0, 0.0], \"delay_delta\": [-0.02, -0.04, 0.01], \"dispersion_high\": [0.09, -0.14, 0.36], \"dispersion_low\": [0.14, 0.06, 0.25], \"dispersion_mid\": [0.22, 0.04, 0.36], \"double_cost_delta\": [-0.01, -0.01, -0.01], \"excess_cagr_band\": [0.15, 0.2, 0.05, 0.3], \"excess_dd_duration_frac\": [0.15, 0.1, 0.55], \"excess_gross_sharpe\": [1.2, 0.5, 1.9], \"excess_max_dd\": [0.15, 0.11, 0.29], \"excess_sharpe\": [1.1, 0.4, 1.8], \"halt_fraction\": [0.0, 0.0, 0.0], \"holding_hhi\": [0.49, 0.48, 0.5], \"holding_p25\": [6.0, 5.0, 6.0], \"holding_p50\": [12.0, 10.0, 14.0], \"holding_p75\": [25.0, 20.0, 29.0], \"limit_rejection\": [0.0, 0.0, 0.0], \"momentum_rank\": [0.55, 0.53, 0.56], \"monotonicity\": [0.04, 0.02, 0.07], \"neighbor_delta\": [0.0, 0.0, 0.0], \"rank_ic_1\": [0.03, 0.01, 0.04], \"rank_ic_10\": [0.06, 0.01, 0.11], \"rank_ic_20\": [0.06, 0.0, 0.13], \"rank_ic_5\": [0.04, 0.01, 0.08], \"rank_ic_60\": [0.06, 0.0, 0.12], \"slippage\": [0.0, 0.0, 0.0], \"t1_retention\": [0.0, 0.0, 0.0], \"top5_weight\": [0.98, 0.96, 1.0], \"turnover\": [23.25, 20.4, 26.48], \"underwater_1_5\": [0.05, 0.0, 0.1], \"underwater_21_plus\": [0.8, 0.6, 0.9], \"underwater_6_20\": [0.1, 0.05, 0.2], \"volatility_high\": [0.16, -0.04, 0.39], \"volatility_low\": [0.19, 0.02, 0.37], \"volatility_mid\": [0.11, 0.0, 0.26], \"volatility_rank\": [0.28, 0.25, 0.32]}, \"prediction_hit\": true}}]}"
        }
      ]
    }
  }
]
```

### Advisory ranking

Digest convention: SHA256 over compact, recursively key-sorted ASCII JSON of exactly `signal_code`, `construction`, `hypothesis`, `regime_prediction`. This is a proposer-defined spec digest, not an oracle-returned identifier. Implementation passed the standard SHA256(abc) known-answer check. All stored specs contain ASCII text. Order: excess_cagr_band[0] descending, excess_sharpe[0] descending, definition digest ascending, trial ID ascending. Index 0 is point-estimate-bin lower, not confidence-interval lower.

```json
[
  {
    "rank": 1,
    "label": "B09",
    "mechanism": "Cluster-relative participation-led launch",
    "trial_id": "44512f818d1640fc8b04cf82167bd1d4",
    "definition_digest": "52e35608343dfd2ef7555e12cd2aa2dea558506cefb767d2069a0debddd5f892",
    "excess_cagr_band": [
      0.15,
      0.2,
      0,
      0.35
    ],
    "excess_sharpe": [
      1.2,
      0.3,
      1.9
    ],
    "prediction_hit": false,
    "error": null
  },
  {
    "rank": 2,
    "label": "PARENT",
    "mechanism": "Matched parent: centered daily relative-participation persistence",
    "trial_id": "cca2591e2776413ca01394659ba90e8f",
    "definition_digest": "94206e43e882aa2400abcd22518ffeef8ef5e1a9a8b57e25b2aaec6aeff94b35",
    "excess_cagr_band": [
      0.15,
      0.2,
      0,
      0.35
    ],
    "excess_sharpe": [
      1.2,
      0.4,
      2
    ],
    "prediction_hit": false,
    "error": null
  },
  {
    "rank": 3,
    "label": "B07",
    "mechanism": "Orderly low-participation pullback",
    "trial_id": "295ee1edc423410aaf9510ff5d1b260a",
    "definition_digest": "021ec085bcab46fbd38e1d615340928d6ddf6b0551a07ade833902b92a156dbd",
    "excess_cagr_band": [
      0.15,
      0.2,
      0,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.3,
      1.9
    ],
    "prediction_hit": true,
    "error": null
  },
  {
    "rank": 4,
    "label": "B08",
    "mechanism": "Impulse followed by quiet retest",
    "trial_id": "f898845d5dce40aabac6cb550e1926b6",
    "definition_digest": "0a11693b5ea4396b5ca1d4b5c3f9d19960e257b97052f6826e551ea3975a8371",
    "excess_cagr_band": [
      0.15,
      0.2,
      0.05,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.6,
      1.9
    ],
    "prediction_hit": true,
    "error": null
  },
  {
    "rank": 5,
    "label": "B16",
    "mechanism": "Recent drawdown repair with participation",
    "trial_id": "bb37a8bebe1c41ac88712852eb4ec541",
    "definition_digest": "19e0637c938e6d4ff7679137fcfb38d4df2a7df6fdd3036c7957d73bc2edef7c",
    "excess_cagr_band": [
      0.15,
      0.2,
      0.05,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.5,
      1.7
    ],
    "prediction_hit": true,
    "error": null
  },
  {
    "rank": 6,
    "label": "B14",
    "mechanism": "Participation expansion separated from volatility expansion",
    "trial_id": "2e2826aa3ec049e1b7cff01494b7d696",
    "definition_digest": "62d98a7435d0de1dc3bd66626381930046efdac5527f8cf09cea19428d3a7f82",
    "excess_cagr_band": [
      0.15,
      0.2,
      0.05,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.4,
      1.8
    ],
    "prediction_hit": true,
    "error": null
  },
  {
    "rank": 7,
    "label": "B12",
    "mechanism": "Failed next-step follow-through",
    "trial_id": "9297763f748d4594b2020df23fd1caf1",
    "definition_digest": "91dc0a350aced6595e0409f6fc56dbcfde4b6dca74c2050ff2103e82936ab927",
    "excess_cagr_band": [
      0.15,
      0.2,
      0,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.4,
      1.8
    ],
    "prediction_hit": false,
    "error": null
  },
  {
    "rank": 8,
    "label": "B03",
    "mechanism": "High-participation failed-breakout rejection",
    "trial_id": "0e157f6662c743ad83e22efb4fe355b1",
    "definition_digest": "d18a190b19b82e6bc5bfdaa70e7a9f322d4c9edc6fc8340565a151a63dbca539",
    "excess_cagr_band": [
      0.15,
      0.2,
      0.05,
      0.35
    ],
    "excess_sharpe": [
      1.1,
      0.5,
      2
    ],
    "prediction_hit": false,
    "error": null
  },
  {
    "rank": 9,
    "label": "B17",
    "mechanism": "Demand-confirmed first positive return after adverse sequence",
    "trial_id": "fb4e48f1f7f5488daef0ee7879a0f915",
    "definition_digest": "ed71e3397e504b053e395db7c166d78b77cfa4872ef121d88bba16096981de3f",
    "excess_cagr_band": [
      0.15,
      0.2,
      0.05,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.4,
      1.8
    ],
    "prediction_hit": true,
    "error": null
  },
  {
    "rank": 10,
    "label": "B05",
    "mechanism": "Price-participation divergence exhaustion",
    "trial_id": "c0a62d9fe7fd493d996cd1ab4cb4e97e",
    "definition_digest": "f3f803ae1e41e8a89c5dc6cbc87aae5841988b33d2b245f43a9dea471766e1d4",
    "excess_cagr_band": [
      0.15,
      0.2,
      0,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.4,
      1.7
    ],
    "prediction_hit": false,
    "error": null
  },
  {
    "rank": 11,
    "label": "B11",
    "mechanism": "High-effort narrow-range absorption",
    "trial_id": "ddeffbbb04704d1fa9322c39bc2666bc",
    "definition_digest": "1549dbc970886e31a2417cfc87559bbede827525b9aaa928ac14a661fa37e2d4",
    "excess_cagr_band": [
      0.1,
      0.15,
      0.05,
      0.25
    ],
    "excess_sharpe": [
      1.1,
      0.5,
      1.6
    ],
    "prediction_hit": true,
    "error": null
  },
  {
    "rank": 12,
    "label": "B01",
    "mechanism": "Amount-supported strong-close breakout",
    "trial_id": "b2b76f7498794d95ba3fbf4256617e4f",
    "definition_digest": "71f3e0acab777d328f1e6a3e559d297e955ff52a863a6999894e9feb295ff073",
    "excess_cagr_band": [
      0.1,
      0.15,
      0.05,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.5,
      1.7
    ],
    "prediction_hit": false,
    "error": null
  },
  {
    "rank": 13,
    "label": "B15",
    "mechanism": "Idiosyncratic participation shock",
    "trial_id": "5e136c9183f1423aa73e1de29b17e7b4",
    "definition_digest": "c42313145562e2a76af69751336418b9b1b174d3d99a8968201d01eaaddd0793",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.4,
      1.8
    ],
    "prediction_hit": false,
    "error": null
  },
  {
    "rank": 14,
    "label": "B10",
    "mechanism": "Session-demand versus opening-gap proxy",
    "trial_id": "8d60347339844945883d8c74d2cea832",
    "definition_digest": "da45171aa406c29f4f5c83ccf2f114f645e2ba15844b596ae99a15f6e4ea2a73",
    "excess_cagr_band": [
      0.1,
      0.15,
      0.05,
      0.3
    ],
    "excess_sharpe": [
      1.1,
      0.4,
      1.7
    ],
    "prediction_hit": true,
    "error": null
  },
  {
    "rank": 15,
    "label": "B04",
    "mechanism": "Amount-acceleration confirmed trend initiation",
    "trial_id": "67e51ef21f9f496bbe91b90ba76233a7",
    "definition_digest": "a00ed895c77d609b41038a0a1b436d102ab001190c78f49f2d36eb7c852998a6",
    "excess_cagr_band": [
      0.1,
      0.15,
      0.05,
      0.25
    ],
    "excess_sharpe": [
      1,
      0.4,
      1.7
    ],
    "prediction_hit": false,
    "error": null
  },
  {
    "rank": 16,
    "label": "B13",
    "mechanism": "Crowded turnover without incremental participation",
    "trial_id": "3ebc184185984fb1bf612d11415061ff",
    "definition_digest": "afd92505450de19ca84cc814b1452471dcae87fbf28e7f7fbdb051058e9582db",
    "excess_cagr_band": [
      0.1,
      0.15,
      0.05,
      0.25
    ],
    "excess_sharpe": [
      1,
      0.4,
      1.7
    ],
    "prediction_hit": false,
    "error": null
  },
  {
    "rank": 17,
    "label": "B02",
    "mechanism": "Prior range-contraction release",
    "trial_id": "7b91183f039f4cefa00780fb9729a20f",
    "definition_digest": "b8b626bee75ace7e81852b7bbbf14cb342613d3abb6083248d63190fd543ed0d",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      1,
      0.4,
      1.7
    ],
    "prediction_hit": true,
    "error": null
  },
  {
    "rank": 18,
    "label": "B06",
    "mechanism": "Climactic range-expansion exhaustion",
    "trial_id": "ae2a33a7eeb84dcc924f6910ad05a028",
    "definition_digest": "2047341583395f42eb61160eba6e4abf4a21df798fad2d4fef0cc24e4e0a182d",
    "excess_cagr_band": [
      0.1,
      0.15,
      0,
      0.25
    ],
    "excess_sharpe": [
      0.9,
      0.3,
      1.6
    ],
    "prediction_hit": false,
    "error": null
  }
]
```

### Frozen six exact replay identities (before any V2 call)

```json
[
  {
    "selection_order": 1,
    "label": "B09",
    "V1_trial_id": "44512f818d1640fc8b04cf82167bd1d4",
    "definition_digest": "52e35608343dfd2ef7555e12cd2aa2dea558506cefb767d2069a0debddd5f892",
    "submission": {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    j = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    a = fillna(maximum(X['amount_ratio_5_20'] - shift(X['amount_ratio_5_20'],5),0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * j * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add synchronous five-step improvements in cluster-relative return rank and traded-amount change rank, signed by close position. Tests new local relative-strength initiation within a cluster rather than persistent cross-sectional leadership or broad cash timing. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
      "regime_prediction": "dispersion:high>low"
    }
  },
  {
    "selection_order": 2,
    "label": "PARENT",
    "V1_trial_id": "cca2591e2776413ca01394659ba90e8f",
    "definition_digest": "94206e43e882aa2400abcd22518ffeef8ef5e1a9a8b57e25b2aaec6aeff94b35",
    "submission": {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "hypothesis": "NEW relative daily participation: replace parent mean vol-scaled return with 20-step mean centered cross-sectional single-step return rank. This measures repeated outperformance of peers, including days of negative absolute movement, rather than N08's absolute positive frequency or the parent magnitude mean. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; comparison with N08 distinguishes relative from absolute participation.",
      "regime_prediction": "dispersion:high>low"
    }
  },
  {
    "selection_order": 3,
    "label": "B07",
    "V1_trial_id": "295ee1edc423410aaf9510ff5d1b260a",
    "definition_digest": "021ec085bcab46fbd38e1d615340928d6ddf6b0551a07ade833902b92a156dbd",
    "submission": {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    d = fillna(maximum(1.0 - 2.0 * X['return_rank'],0.0),0.0)\n    a = fillna(1.0 - X['amount_ratio_5_20'],0.0)\n    q = fillna(1.0 - X['intraday_range_rank'],0.0)\n    c = fillna(X['close_pos_in_range'],0.0)\n    t = fillna(maximum(2.0 * X['return_20_rank'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * d * a * q * c * t\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward relative-return pullbacks inside a positive twenty-step trend when participation and range are low but the close is firm. Hypothesis is temporary supply withdrawal, not an immediate positive-return breakout. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
      "regime_prediction": "volatility:low>high"
    }
  },
  {
    "selection_order": 4,
    "label": "B08",
    "V1_trial_id": "f898845d5dce40aabac6cb550e1926b6",
    "definition_digest": "0a11693b5ea4396b5ca1d4b5c3f9d19960e257b97052f6826e551ea3975a8371",
    "submission": {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    impulse = fillna(X['amount_ratio_5_20'] * maximum(2.0 * X['return_rank'] - 1.0,0.0) * X['close_pos_in_range'],0.0)\n    prior = shift(impulse,2)\n    quiet = fillna((1.0 - X['amount_ratio_5_20']) * (1.0 - X['intraday_range_rank']),0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * fillna(prior,0.0) * quiet * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward a firm close on a quiet narrow-range retest exactly two steps after an amount-supported positive impulse. Tests event ordering and delayed validation, not a rolling leadership statistic. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
      "regime_prediction": "volatility:low>high"
    }
  },
  {
    "selection_order": 5,
    "label": "B16",
    "V1_trial_id": "bb37a8bebe1c41ac88712852eb4ec541",
    "definition_digest": "19e0637c938e6d4ff7679137fcfb38d4df2a7df6fdd3036c7957d73bc2edef7c",
    "submission": {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    repair = fillna(maximum(X['drawdown_60_rank'] - X['drawdown_20_rank'],0.0),0.0)\n    a = fillna(X['amount_ratio_5_20'],0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * repair * a * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward an amount-supported positive impulse with firm close where recent twenty-step drawdown rank is weaker than sixty-step drawdown rank. Tests repair of a recent dislocation within a less-damaged longer context, rather than extension of mature return leadership. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
      "regime_prediction": "volatility:low>high"
    }
  },
  {
    "selection_order": 6,
    "label": "B14",
    "V1_trial_id": "2e2826aa3ec049e1b7cff01494b7d696",
    "definition_digest": "62d98a7435d0de1dc3bd66626381930046efdac5527f8cf09cea19428d3a7f82",
    "submission": {
      "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    demand = fillna(maximum(X['amount_ratio_5_20'] - X['vol_ratio_5_20'],0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * demand * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
      "construction": {
        "mode": "long_only",
        "rebalance_step": 10,
        "top_k": 2,
        "volatility_target": 0.95,
        "weight_cap": 0.5,
        "cash_gate": "off"
      },
      "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add a positive impulse only to the extent traded-amount ratio rank exceeds RETURN-VOLATILITY ratio rank, signed by close position. Both inputs are ranks; neither is interpreted as raw volume. Tests participation growth distinct from noise growth. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
      "regime_prediction": "volatility:low>high"
    }
  }
]
```

### Budget immediately before V2

```json
{
  "content": [
    {
      "type": "text",
      "text": "{\"remaining\": {\"V1\": 0, \"V2\": 6}, \"C5\": 673, \"V0\": \"unlimited\"}"
    }
  ]
}
```

Six identities are distinct. V2 will replay first five and then the sixth using the stored four-field submission objects unchanged. All windows remain contaminated_retest. A V2 pass establishes only the oracle threshold outcome, not superiority, independent confirmation or live eligibility.

## Final completion record

Completed: 17 new candidate comparisons plus one exact parent V1 control; 18/18 V1 slots spent. Six distinct exact V1-spec V2 replays (five new candidates plus parent); 6/6 V2 slots spent. V2 batch sizes 5+1 are the requested replay exception to V1 wave sizes 5+5+5+3. All 24 submissions returned trial IDs and feedback. No oracle errors, failed submissions, retries or refunds observed. No V0 or V3 calls. No further tuning follows V2.

All six V2 responses are threshold pass; independent feedback rereads agree. This is threshold-only on contaminated_retest windows. No candidate clears the predeclared V1 strict-parent-superiority test. B09 is first in advisory ordering solely because its definition digest sorts before the tied parent; that tie-break has no economic meaning. No absolute return, live nomination, uncontaminated out-of-sample claim, original-discovery claim or unseen real-account verification is made.

### Economic review of every V1 definition

These are disclosed excess-metric bins/point fields in oracle units, not absolute returns. Full intervals and all other metrics remain preserved in raw wave records. All 17 new candidates were reviewed against the same matched parent. Regime hits do not rescue failure of the main falsifier. Root retains responsibility for actual accounts and executable adoption checks.

| Label | Mechanism | CAGR bin | Sharpe[0] | Excess max DD[0] | Turnover[0] | 2x-cost delta[0] | Delay delta[0] | Regime hit | Parent test |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| PARENT | Matched parent: centered daily relative-participation persistence | [0.15, 0.2] | 1.2 | 0.14 | 23.11 | -0.01 | -0.02 | false | Matched control |
| B01 | Amount-supported strong-close breakout | [0.1, 0.15] | 1.1 | 0.14 | 23.43 | -0.01 | -0.02 | false | Fails: lower CAGR bin and Sharpe |
| B02 | Prior range-contraction release | [0.1, 0.15] | 1 | 0.15 | 23.43 | -0.01 | -0.02 | true | Fails: lower CAGR bin and Sharpe |
| B03 | High-participation failed-breakout rejection | [0.15, 0.2] | 1.1 | 0.14 | 23.27 | -0.01 | -0.02 | false | Fails: CAGR tie, lower Sharpe |
| B04 | Amount-acceleration confirmed trend initiation | [0.1, 0.15] | 1 | 0.14 | 22.7 | -0.01 | -0.02 | false | Fails: lower CAGR bin and Sharpe |
| B05 | Price-participation divergence exhaustion | [0.15, 0.2] | 1.1 | 0.14 | 23.12 | -0.01 | -0.02 | false | Fails: CAGR tie, lower Sharpe |
| B06 | Climactic range-expansion exhaustion | [0.1, 0.15] | 0.9 | 0.18 | 23.12 | -0.01 | 0 | false | Fails: lower CAGR bin and Sharpe |
| B07 | Orderly low-participation pullback | [0.15, 0.2] | 1.1 | 0.15 | 23.55 | -0.01 | -0.02 | true | Fails: CAGR tie, lower Sharpe |
| B08 | Impulse followed by quiet retest | [0.15, 0.2] | 1.1 | 0.14 | 23.25 | -0.01 | -0.02 | true | Fails: CAGR tie, lower Sharpe |
| B09 | Cluster-relative participation-led launch | [0.15, 0.2] | 1.2 | 0.14 | 23.25 | -0.01 | -0.02 | false | Fails: CAGR not strictly higher; Sharpe tie |
| B10 | Session-demand versus opening-gap proxy | [0.1, 0.15] | 1.1 | 0.14 | 22.68 | -0.01 | -0.02 | true | Fails: lower CAGR bin and Sharpe |
| B11 | High-effort narrow-range absorption | [0.1, 0.15] | 1.1 | 0.14 | 22.67 | -0.01 | -0.02 | true | Fails: lower CAGR bin and Sharpe |
| B12 | Failed next-step follow-through | [0.15, 0.2] | 1.1 | 0.14 | 23.41 | -0.01 | -0.02 | false | Fails: CAGR tie, lower Sharpe |
| B13 | Crowded turnover without incremental participation | [0.1, 0.15] | 1 | 0.15 | 23.13 | -0.01 | -0.02 | false | Fails: lower CAGR bin and Sharpe |
| B14 | Participation expansion separated from volatility expansion | [0.15, 0.2] | 1.1 | 0.14 | 23.4 | -0.01 | -0.02 | true | Fails: CAGR tie, lower Sharpe |
| B15 | Idiosyncratic participation shock | [0.1, 0.15] | 1.1 | 0.14 | 23.29 | -0.01 | -0.02 | false | Fails: lower CAGR bin and Sharpe |
| B16 | Recent drawdown repair with participation | [0.15, 0.2] | 1.1 | 0.14 | 22.99 | -0.01 | -0.02 | true | Fails: CAGR tie, lower Sharpe |
| B17 | Demand-confirmed first positive return after adverse sequence | [0.15, 0.2] | 1.1 | 0.15 | 23.25 | -0.01 | -0.02 | true | Fails: CAGR tie, lower Sharpe |

Direct replacement mechanisms B01/B02/B04 failed visibly; event augmentations mostly tied the parent CAGR bin while lowering Sharpe. B06's climax penalty has the weakest disclosed Sharpe and largest disclosed excess-max-DD point among this batch. The reported cost and delay deltas alone cannot establish absolute stressed-return ordering. B09's tied bins do not prove exact economic equality or improvement; intervals and discretization constrain inference. B01's signed interaction limitation is retained in the wave-1 note. Tests rely only on admitted ranks/positions/returns, not observed raw prices or highs. B14 correctly uses vol_ratio_5_20 as RETURN-VOLATILITY ratio rank.

### V2 exact mapping and identity verification

```json
[
  {
    "label": "B09",
    "V1_trial_id": "44512f818d1640fc8b04cf82167bd1d4",
    "V2_trial_id": "885e1ce8193f439283b545089835cd0b",
    "definition_digest": "52e35608343dfd2ef7555e12cd2aa2dea558506cefb767d2069a0debddd5f892",
    "all_four_fields_exact": true,
    "feedback": {
      "threshold": "pass"
    }
  },
  {
    "label": "PARENT",
    "V1_trial_id": "cca2591e2776413ca01394659ba90e8f",
    "V2_trial_id": "575c37971d3a493b8e667ca125486940",
    "definition_digest": "94206e43e882aa2400abcd22518ffeef8ef5e1a9a8b57e25b2aaec6aeff94b35",
    "all_four_fields_exact": true,
    "feedback": {
      "threshold": "pass"
    }
  },
  {
    "label": "B07",
    "V1_trial_id": "295ee1edc423410aaf9510ff5d1b260a",
    "V2_trial_id": "8dff1dd451e54410aaa9d11b2cad9b21",
    "definition_digest": "021ec085bcab46fbd38e1d615340928d6ddf6b0551a07ade833902b92a156dbd",
    "all_four_fields_exact": true,
    "feedback": {
      "threshold": "pass"
    }
  },
  {
    "label": "B08",
    "V1_trial_id": "f898845d5dce40aabac6cb550e1926b6",
    "V2_trial_id": "69ded09f7ef44f39b4791dddb5b44d6b",
    "definition_digest": "0a11693b5ea4396b5ca1d4b5c3f9d19960e257b97052f6826e551ea3975a8371",
    "all_four_fields_exact": true,
    "feedback": {
      "threshold": "pass"
    }
  },
  {
    "label": "B16",
    "V1_trial_id": "bb37a8bebe1c41ac88712852eb4ec541",
    "V2_trial_id": "4d643c407a4f4e229e535678a46c7b0f",
    "definition_digest": "19e0637c938e6d4ff7679137fcfb38d4df2a7df6fdd3036c7957d73bc2edef7c",
    "all_four_fields_exact": true,
    "feedback": {
      "threshold": "pass"
    }
  },
  {
    "label": "B14",
    "V1_trial_id": "2e2826aa3ec049e1b7cff01494b7d696",
    "V2_trial_id": "8c273e1c707a48dbaeed8a025bc11630",
    "definition_digest": "62d98a7435d0de1dc3bd66626381930046efdac5527f8cf09cea19428d3a7f82",
    "all_four_fields_exact": true,
    "feedback": {
      "threshold": "pass"
    }
  }
]
```

### V2 exact payloads and complete responses

```json
[
  {
    "wave": 5,
    "labels": [
      "B09",
      "PARENT",
      "B07",
      "B08",
      "B16"
    ],
    "payload": {
      "campaign_id": "r108b-aer17-volume-breakout",
      "vault": "V2",
      "submissions": [
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    j = fillna(maximum(X['cluster_rel_return_rank'] - shift(X['cluster_rel_return_rank'],5),0.0),0.0)\n    a = fillna(maximum(X['amount_ratio_5_20'] - shift(X['amount_ratio_5_20'],5),0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * j * a * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add synchronous five-step improvements in cluster-relative return rank and traded-amount change rank, signed by close position. Tests new local relative-strength initiation within a cluster rather than persistent cross-sectional leadership or broad cash timing. Expected greater benefit under high dispersion. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "dispersion:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "NEW relative daily participation: replace parent mean vol-scaled return with 20-step mean centered cross-sectional single-step return rank. This measures repeated outperformance of peers, including days of negative absolute movement, rather than N08's absolute positive frequency or the parent magnitude mean. Safe/switch/construction fixed. Falsified if excess_cagr_band lower edge fails to exceed parent or excess_sharpe deteriorates; comparison with N08 distinguishes relative from absolute participation.",
          "regime_prediction": "dispersion:high>low"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    d = fillna(maximum(1.0 - 2.0 * X['return_rank'],0.0),0.0)\n    a = fillna(1.0 - X['amount_ratio_5_20'],0.0)\n    q = fillna(1.0 - X['intraday_range_rank'],0.0)\n    c = fillna(X['close_pos_in_range'],0.0)\n    t = fillna(maximum(2.0 * X['return_20_rank'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * d * a * q * c * t\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward relative-return pullbacks inside a positive twenty-step trend when participation and range are low but the close is firm. Hypothesis is temporary supply withdrawal, not an immediate positive-return breakout. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    impulse = fillna(X['amount_ratio_5_20'] * maximum(2.0 * X['return_rank'] - 1.0,0.0) * X['close_pos_in_range'],0.0)\n    prior = shift(impulse,2)\n    quiet = fillna((1.0 - X['amount_ratio_5_20']) * (1.0 - X['intraday_range_rank']),0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * fillna(prior,0.0) * quiet * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward a firm close on a quiet narrow-range retest exactly two steps after an amount-supported positive impulse. Tests event ordering and delayed validation, not a rolling leadership statistic. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        },
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    repair = fillna(maximum(X['drawdown_60_rank'] - X['drawdown_20_rank'],0.0),0.0)\n    a = fillna(X['amount_ratio_5_20'],0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(maximum(2.0 * X['close_pos_in_range'] - 1.0,0.0),0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * repair * a * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and reward an amount-supported positive impulse with firm close where recent twenty-step drawdown rank is weaker than sixty-step drawdown rank. Tests repair of a recent dislocation within a less-damaged longer context, rather than extension of mature return leadership. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        }
      ]
    },
    "result": {
      "content": [
        {
          "type": "text",
          "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"885e1ce8193f439283b545089835cd0b\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 1, \"trial_id\": \"575c37971d3a493b8e667ca125486940\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 2, \"trial_id\": \"8dff1dd451e54410aaa9d11b2cad9b21\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 3, \"trial_id\": \"69ded09f7ef44f39b4791dddb5b44d6b\", \"feedback\": {\"threshold\": \"pass\"}}, {\"index\": 4, \"trial_id\": \"4d643c407a4f4e229e535678a46c7b0f\", \"feedback\": {\"threshold\": \"pass\"}}]}"
        }
      ]
    }
  },
  {
    "wave": 6,
    "labels": [
      "B14"
    ],
    "payload": {
      "campaign_id": "r108b-aer17-volume-breakout",
      "vault": "V2",
      "submissions": [
        {
          "signal_code": "def f(X):\n    s = X['vol_scaled_return']\n    p = rolling_mean(2.0 * X['return_rank'] - 1.0,20)\n    demand = fillna(maximum(X['amount_ratio_5_20'] - X['vol_ratio_5_20'],0.0),0.0)\n    r = fillna(maximum(2.0 * X['return_rank'] - 1.0,0.0),0.0)\n    c = fillna(2.0 * X['close_pos_in_range'] - 1.0,0.0)\n    off = X['return_20_rank'] + X['return_60_rank'] - X['volatility_rank'] + X['drawdown_60_rank'] + p + 2.0 * demand * r * c\n    safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)\n    result = where(X['volatility_percentile'] > 0.65,safe,where(X['breadth_percentile'] < 0.35,safe,off))\n    return fillna(result,-999.0)",
          "construction": {
            "mode": "long_only",
            "rebalance_step": 10,
            "top_k": 2,
            "volatility_target": 0.95,
            "weight_cap": 0.5,
            "cash_gate": "off"
          },
          "hypothesis": "Inheritance: supplied parent trend baseline, safe branch, switches and construction; historical novelty unconfirmed. Tested delta: Retain parent attack and add a positive impulse only to the extent traded-amount ratio rank exceeds RETURN-VOLATILITY ratio rank, signed by close position. Both inputs are ranks; neither is interpreted as raw volume. Tests participation growth distinct from noise growth. Expected greater benefit under low volatility. Falsifier: V1 excess_cagr_band[0] does not exceed matched parent, or excess_sharpe[0] deteriorates; predicted regime ordering absent is contrary evidence. All windows contaminated_retest.",
          "regime_prediction": "volatility:low>high"
        }
      ]
    },
    "result": {
      "content": [
        {
          "type": "text",
          "text": "{\"results\": [{\"index\": 0, \"trial_id\": \"8c273e1c707a48dbaeed8a025bc11630\", \"feedback\": {\"threshold\": \"pass\"}}]}"
        }
      ]
    }
  }
]
```

### All V2 feedback rereads

```json
[
  {
    "label": "B09",
    "trial_id": "885e1ce8193f439283b545089835cd0b",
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
    "label": "PARENT",
    "trial_id": "575c37971d3a493b8e667ca125486940",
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
    "label": "B07",
    "trial_id": "8dff1dd451e54410aaa9d11b2cad9b21",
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
    "label": "B08",
    "trial_id": "69ded09f7ef44f39b4791dddb5b44d6b",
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
    "label": "B16",
    "trial_id": "4d643c407a4f4e229e535678a46c7b0f",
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
    "label": "B14",
    "trial_id": "8c273e1c707a48dbaeed8a025bc11630",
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

### Final budget and spend reconciliation

```json
{
  "content": [
    {
      "type": "text",
      "text": "{\"remaining\": {\"V1\": 0, \"V2\": 0}, \"C5\": 679, \"V0\": \"unlimited\"}"
    }
  ]
}
```

Initial V1/V2 remaining 18/6; final 0/0. C5 increased 655 -> 679, exactly 24 submissions. V1 matched control mapping: PARENT -> cca2591e2776413ca01394659ba90e8f. V2 parent mapping: cca2591e2776413ca01394659ba90e8f -> 575c37971d3a493b8e667ca125486940. Controls do not count as new candidates.

### Observed timing and limits

Start observation: the dedicated-server live schema and initial budget response, before wave 1 (V1=18,V2=6,C5=655). End observation: final budget response after the sixth exact V2 replay (V1=0,V2=0,C5=679), followed by six feedback rereads and this log write. These event boundaries are observed; their wall-clock timestamps are not supplied by the permitted server.

Tool-reported wall time through final feedback rereads sums to approximately 147.2 seconds of observed tool execution/wait time: initial live reads 0.1s; V1 wave 1 initial execution plus waits 33.0s; parent reread/budget 0.1s; V1 wave 2 initial execution 31.0s; V1 wave 3 initial execution 31.0s; V1 wave 4 30.0s; V2 first five plus lock-file write 18.7s; V2 sixth plus final budget 3.1s; six feedback rereads 0.2s. Other displayed calls rounded to 0.0s. This is an approximate lower bound, NOT full campaign elapsed time: yielded jobs continued while proposer work occurred. Start timestamp, end timestamp and full elapsed duration are unobserved, not zero; Root may attach its orchestration-clock metadata. No environment/clock lookup was used under the strict information boundary.

No additional files changed or commits requested by this proposer. Only the authorized proposer log was written. Earlier pending sections are historical checkpoints, superseded by this completion record.



