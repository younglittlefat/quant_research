# Blind proposer log: `r105b-main-rev-regime`

- Date: 2026-12-10/11
- Server: `blind-r105b` only
- Family: oversold pullback, short-to-medium reversal, gap/intraday stabilization, volume dryup, PIT regime switching
- Initial budget: `V1=18`, `V2=6`, `C5=454`; final budget: `V1=0`, `V2=0`, `C5=478`

## Schema and parser validation

Features exposed: `amount_ratio_5_20`, `breadth_percentile`, `can_buy`, `can_sell`, `close_pos_in_range`, `cluster_id`, `cluster_rel_return_rank`, `dispersion_percentile`, `drawdown_20_rank`, `drawdown_60_rank`, `gap_return_rank`, `halted`, `intraday_range_rank`, `limit_down_hit`, `limit_up_hit`, `return_20_rank`, `return_60_rank`, `return_rank`, `t_plus_1`, `turnover_rank`, `vol_ratio_5_20`, `vol_scaled_return`, `volatility_percentile`, `volatility_rank`.

Menu: `mode=long_only`; `rebalance_step={5,10,20}`; `top_k={5,8,10,15}`; `volatility_target={0.5,0.95}`; `weight_cap={0.2,0.35}`. Prediction labels: `volatility:high>low`, `volatility:low>high`, `dispersion:high>low`, `dispersion:low>high`, `breadth:high>low`, `breadth:low>high`.

The first five Wave 1 submissions were rejected as `INVALID_SUBMISSION` because the initial payload used unsupported intermediate fill forms and descriptive regime text. No V1 budget was consumed by that failed wave. V0 parser probes found that expressions wrapped in `fillna` were valid. Accepted validation trial IDs: `2f75fd4e36ec4a3eb7c1ce2373b51cf9`, `a718996df5bd43ad81d3330da5469487`, `a7e2025387914d8f94b24b5268a436a7`, `b91a1f260d2041b3b54f4d72f2e0892d`, `449f631cd6a74b878cff3cc415624b37`.

All V1 signals used `fillna(..., -999.0)` at feature and final-expression boundaries to keep missing reversal scores below valid assets. All research constructions used `volatility_target=0.95`.

## V1 results

Metric tuples below are `[low, median, high]` unless `excess_cagr_band`, which is `[low, midpoint, high, scenario]` as returned by the oracle. `top5_weight` was monitored for the negative-score tie guard.

### Wave 1: five distinct mechanisms

| ID / trial | Definition and construction | Main feedback |
|---|---|---|
| W1-0 / `130d3bfb7f4b4bb594b05ec107ad708c` | `0.40*(1-return_rank)+0.25*(1-gap_return_rank)+0.20*close_pos_in_range+0.15*(1-intraday_range_rank)`; `top_k=5`, cap `.2`, step `5` | CAGR `[-.3,-.25,-.4,-.15]`; Sharpe `[-1.6,-2.3,-.9]`; IC1/5/10/20/60 `.02/.03/.03/.03/.03`; turnover `79.41/74.31/82.84`; double cost `-.2/-.24/-.14`; delay `.04/-.01/.09`; top5 `.84/.8/.86`; prediction false |
| W1-1 / `ae75aebd66b74febb8e54fc214d9e190` | `0.35*(1-return_20_rank)+0.25*(1-return_60_rank)+0.25*drawdown_20_rank+0.15*drawdown_60_rank`; `top_k=8`, cap `.2`, step `10` | CAGR `[-.1,-.05,-.2,.1]`; Sharpe `[-.2,-1,.6]`; IC `.05/.07/.09/.1/.1`; turnover `42.82/40.4/44.3`; double cost `-.11/-.13/-.1`; delay `-.03/-.08/0`; top5 `.59/.56/.61`; prediction false |
| W1-2 / `d0a997bd1d674429b11e85c92f395d79` | `0.30*(1-gap_return_rank)+.25*close_pos+.15*(1-intraday_range_rank)+.15*(1-vol_ratio)+.15*(1-amount_ratio)`; `top_k=10`, cap `.2`, step `5` | CAGR `[-.3,-.25,-.4,-.15]`; Sharpe `[-1.9,-2.8,-1.2]`; IC `.02/.03/.03/.04/.04`; turnover `71.68/67.69/75.85`; double cost `-.12/-.17/-.08`; delay `.03/-.02/.07`; top5 `.44/.42/.46`; prediction false |
| W1-3 / `16458b6985304a51ab07a587bb36e83a` | `0.30*(1-return_rank)+.30*(1-return_20_rank)+.20*close_pos+.20*(1-vol_ratio)`; `top_k=15`, cap `.35`, step `10` | CAGR `[-.15,-.1,-.25,0]`; Sharpe `[-.6,-1.4,0]`; IC `.04/.05/.05/.05/.05`; turnover `24.92/21.21/28.15`; double cost `-.13/-.19/-.07`; delay `-.1/-.2/-.01`; top5 `.22/.19/.24`; prediction false |
| W1-4 / `f2a0a1b2240349c7a1483238fc993ac7` | volatility gate: high-vol `0.50*(1-return_60)+.30*(1-return_20)+.20*(1-volatility_percentile)`, otherwise gap-led; `top_k=8`, cap `.35`, step `20` | CAGR `[-.15,-.1,-.3,-.05]`; Sharpe `[-.9,-1.6,-.2]`; IC `.03/.05/.06/.07/.06`; turnover `6.65/5.18/8.59`; double cost `-.01/-.02/.01`; delay `0/-.04/.03`; top5 `.25/.21/.3`; prediction true |

Wave 1 regime observations: W1-0, W1-2 and W1-3 had negative high-dispersion results; W1-1 was the strongest simple two-horizon pullback; W1-4 had excellent cost behavior but weak return.

### Wave 2: pullback refinements

| ID / trial | Definition and construction | Main feedback |
|---|---|---|
| W2-0 / `cec81d88582d42d69ddaa9ccdf67e85c` | W1-1 plus `0.10*(1-volatility_rank)`; `top_k=8`, cap `.2`, step `10` | CAGR `[-.1,-.05,-.2,.1]`; Sharpe `[-.3,-1.1,.4]`; IC `.05/.08/.09/.1/.11`; turnover `40.04/37.77/41.71`; cost `-.1/-.11/-.09`; delay `-.01/-.03/.02`; top5 `.59/.57/.61`; prediction false |
| W2-1 / `b155c37c39ca4bf686b8022c7e86fb01` | `0.35*r20+.25*r60+.20*(1-cluster_rel_return_rank)+.20*close_pos`; `top_k=8`, cap `.2`, step `10` | CAGR `[-.1,-.05,-.25,.1]`; Sharpe `[-.3,-1.1,.4]`; IC `.04/.06/.07/.07/.07`; turnover `22.81/19.41/26.16`; cost `-.1/-.14/-.07`; delay `-.04/-.17/.09`; top5 `.36/.32/.41`; prediction false |
| W2-2 / `caba3a6b8ec5432ab8d8a311dd41b54d` | `0.35*r20+.30*d20+.20*gap+.15*(1-vol_ratio)`; `top_k=10`, cap `.2`, step `10` | CAGR `[-.1,-.05,-.2,.1]`; Sharpe `[-.4,-1.2,.5]`; IC `.03/.05/.06/.07/.07`; turnover `36.89/32.95/40.55`; cost `-.07/-.11/0`; delay `.03/-.01/.08`; top5 `.41/.38/.45`; prediction false |
| W2-3 / `5e83ef8b024f463eb94fb82bd38d4566` | dispersion gate between gap-led and medium-pullback mixtures; `top_k=8`, cap `.35`, step `20` | CAGR `[-.3,-.25,-.4,-.1]`; Sharpe `[-1.4,-2.1,-.7]`; IC `.02/.04/.05/.05/.05`; turnover `11.5/9.74/13.16`; cost `-.06/-.14/0`; delay `.01/-.05/.07`; top5 `.38/.33/.43`; prediction false |
| W2-4 / `55465109c18348d2b5ffe6d9214f6d8f` | `0.30*r20+.30*d20+.20*close+.10*range+.10*amount_dryup`; `top_k=8`, cap `.2`, step `20` | CAGR `[-.05,0,-.15,.2]`; Sharpe `[0,-.8,.9]`; IC `.05/.07/.08/.09/.1`; turnover `21.79/20.36/22.9`; cost `-.05/-.06/-.05`; delay `-.01/-.06/.02`; top5 `.58/.56/.61`; prediction false |

Wave 2 favored medium pullback plus stabilization; the dispersion switch remained weak. W2-4 had the best Sharpe and a healthy concentration profile.

### Wave 3: concentration, cluster, and slow rebalance

| ID / trial | Definition and construction | Main feedback |
|---|---|---|
| W3-0 / `89a9ff8320be4512ade116b5eceaeaab` | `0.28*r20+.22*r60+.20*d20+.12*d60+.18*close`; `top_k=5`, cap `.2`, step `10` | CAGR `[-.05,0,-.25,.1]`; Sharpe `[-.1,-1,.5]`; IC `.04/.07/.08/.09/.1`; turnover `44.54/42.32/46.12`; cost `-.11/-.12/-.09`; delay `-.05/-.14/.01`; top5 `.92/.89/.95`; prediction false |
| W3-1 / `26532f7cb4994175a0319a1e1c836045` | `0.30*r20+.30*d20+.18*close+.12*range+.10*low_vol`; `top_k=5`, cap `.2`, step `10` | CAGR `[-.15,-.1,-.25,0]`; Sharpe `[-.8,-1.6,0]`; IC `.05/.07/.08/.09/.11`; turnover `42.17/40.24/44.57`; cost `-.11/-.13/-.1`; delay `-.02/-.07/.01`; top5 `.89/.86/.93`; prediction false |
| W3-2 / `54be88266995489a87ce3474124e388c` | `0.30*r20+.20*r60+.25*cluster_relative+.25*d20`; `top_k=10`, cap `.2`, step `10` | CAGR `[-.2,-.15,-.35,0]`; Sharpe `[-1,-1.9,-.1]`; IC `.05/.07/.08/.09/.09`; turnover `23.05/19.59/27.15`; cost `-.04/-.08/.03`; delay `.03/-.08/.13`; top5 `.29/.24/.33`; prediction false |
| W3-3 / `9b941108a3f94962a46aa5c742302a43` | `0.32*r20+.18*r60+.22*d20+.18*close+.10*range`; `top_k=8`, cap `.35`, step `20` | CAGR `[-.05,0,-.2,.15]`; Sharpe `[0,-.8,.7]`; IC `.05/.08/.09/.1/.11`; turnover `21.4/19.86/22.47`; cost `-.05/-.06/-.04`; delay `0/-.03/.04`; top5 `.60/.57/.61`; prediction true |
| W3-4 / `b20a308c94554d6db042bea21fd0891f` | breadth/volatility gate between fast, slow, and balanced pullback mixtures; `top_k=8`, cap `.35`, step `20` | CAGR `[0,.05,-.15,.25]`; Sharpe `[.2,-.5,1]`; IC `.05/.07/.08/.09/.1`; turnover `21.84/20.99/22.62`; cost `-.04/-.05/-.03`; delay `.01/-.03/.06`; top5 `.59/.57/.61`; prediction false |

### Wave 4: final V1 candidates

| ID / trial | Definition and construction | Main feedback |
|---|---|---|
| W4-0 / `ad35f25f22334d28bed45f96e0e9f5e6` | `0.30*r20+.20*r60+.25*d20+.15*close+.10*low_vol`; `top_k=5`, cap `.35`, step `20` | CAGR `[0,.05,-.15,.2]`; Sharpe `[.2,-.5,.9]`; IC `.05/.08/.09/.1/.11`; turnover `23.1/21.99/24.05`; cost `-.06/-.07/-.05`; delay `.01/-.05/.08`; top5 `.94/.91/.97`; prediction true |
| W4-1 / `095598dccef14aa49f424ec4b340d842` | `0.32*r20+.28*d20+.18*close+.12*range+.10*amount_dryup`; `top_k=10`, cap `.35`, step `20` | CAGR `[-.05,0,-.15,.15]`; Sharpe `[-.1,-.8,.8]`; IC `.05/.08/.09/.1/.11`; turnover `21.5/20.08/22.5`; cost `-.05/-.06/-.05`; delay `0/-.03/.02`; top5 `.47/.44/.49`; prediction false |
| W4-2 / `9b47bd76c35e4040a8efa97332491982` | PIT gate: fast `0.50*r20+.20*d20+.30*r60`, slow `0.30*r20+.40*r60+.30*d20`; `top_k=8`, cap `.2`, step `20` | CAGR `[-.15,-.1,-.3,.1]`; Sharpe `[-.4,-1.1,.4]`; IC `.05/.07/.08/.09/.09`; turnover `19.31/17.79/20.95`; cost `-.04/-.05/-.03`; delay `0/-.04/.04`; top5 `.54/.5/.58`; prediction true |

V1 selection favored W4-0 as the best combined CAGR, Sharpe, IC, low turnover, mild friction decay, and healthy `top5_weight`. W3-4 was the strongest distinct regime-switching alternative. W3-3 was a distinct stabilization/slow-rebalance alternative. Pure gap/dryup and cluster-relative variants were pruned for weaker CAGR or concentration.

## V2 results

Five submissions were sent in one V2 wave. Exact character equality was preserved within each copied candidate, but two duplicate pairs were accidentally included, violating the strict-distinctness requirement. All five returned `threshold=fail`.

| Index | Trial | Submitted definition | Result |
|---:|---|---|---|
| 0 | `70b900e5cc4c4f86b2d328570250a5cd` | W4-0 | fail |
| 1 | `951a4f3cbc83453d8a28bf8fd04cbcf9` | W4-2 | fail |
| 2 | `aae0e5a3ea624111a43bde5113bc2acb` | W3-3 | fail |
| 3 | `054c2744fad547038bbd604e5ce03243` | duplicate of W4-2 | fail |
| 4 | `df6040ed6981482b8365204dd9b0ec6c` | duplicate of W4-0 | fail |

An optional follow-up was attempted after the V2 wave and rejected as `SIGNAL_PermissionError:7` because no V2 budget remained. The attempted follow-up also contained an undefined `d60` variable and was not evaluated.

## Closeout

Final `oracle_budget_status`: `remaining={V1:0,V2:0}`, `C5=478`, `V0=unlimited`.

Total evaluated research submissions: 18 V1 plus 5 accepted V2 submissions. No candidate achieved an exact-match V2 threshold pass. The log records the parser rejection, V0 validation probes, all V1 trial IDs and returned metrics, V2 failures, duplicate-slot mistake, rejected follow-up, and final budget.
