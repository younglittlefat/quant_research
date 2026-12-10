# Blind reversal campaign `r104b-main-rev`

**Finalists: 0.** All five distinct definitions submitted to V2 failed its threshold. The sixth V2 call accidentally repeated the fifth definition and also failed. The intended remaining candidate, W2.5, has no V2 result. There are no eligible first, second, or third places. V2 released only a threshold verdict, so realized V2 CAGR, Sharpe, and the cause of each failure are unknown.

## Scope and budget

The sole research input was `blind-r104b` for this campaign. The oracle identified an anonymous cross-sectional equity universe. All submissions used `mode="long_only"` and `volatility_target=0.95`. The tables give the other three construction fields for each trial. No V0 calls were made. Opening budgets were V1 18 and V2 6 with C5 378. Closing `oracle_budget_status` returned V1 0 and V2 0 with C5 402.

The selection rule ranks distinct definitions with an exact-match V2 pass by the lower edge of the V1 excess CAGR band, then excess Sharpe. The oracle returned four values for `excess_cagr_band`. All four are preserved below in their original order. The first two entries form the narrow band. The last two are reported as supplied, without assigning a confidence level. The two V1 leaders tie on the narrow band and central Sharpe. W1.1 has the higher lower endpoint of the wider range (0.20 versus 0.15). The earlier characterization of W3.1 as a standalone leader was incorrect.

The construction requested aggressive investment, but the oracle provided no direct cash fraction. In particular, the central `top5_weight` was 0.01 for each of the two V1 leaders despite `top_k=5`. Their strong V1 results therefore do not verify near-zero cash drag or full investment. Rounded friction readings of zero are recorded at oracle precision.

## V1 definitions

Each expression below was submitted as the single line `    return fillna(EXPRESSION, 0)` following `def f(X):` and a newline. In the expression column, each feature symbol expands to `X["feature_name"]`. Coefficient literals and operand order match the submission. `R` = `return_rank`, `G` = `gap_return_rank`, `C` = `close_pos_in_range`, `V` = `volatility_rank`, `T` = `turnover_rank`, `I` = `intraday_range_rank`, `Q` = `vol_ratio_5_20`, `P` = `cluster_rel_return_rank`, `S` = `vol_scaled_return`, `D20` = `drawdown_20_rank`, `D60` = `drawdown_60_rank`, `DP` = `dispersion_percentile`, `BP` = `breadth_percentile`, `VP` = `volatility_percentile`. Drawdown signs shown here are the signs actually tested. The public schema did not specify the rank direction.

| Trial | Exact V1 ID | Expression | `rebalance_step` | `top_k` | `weight_cap` | `regime_prediction` |
|---|---|---|---:|---:|---:|---|
| W1.1 | `12819091b437470a80967054c8eb2725` | `-R - 0.5 * G - 0.5 * C - 0.2 * V` | 5 | 5 | 0.35 | `dispersion:high>low` |
| W1.2 | `e16303a846464c1ab704447dfa787db0` | `-G - R - C - T` | 10 | 8 | 0.35 | `breadth:low>high` |
| W1.3 | `9fd8b1d9b23849f3815c98596f67bed1` | `-I - Q - V - T - 0.5 * R` | 10 | 10 | 0.2 | `volatility:low>high` |
| W1.4 | `e1dfde92a796438d909cfdefa1e41a60` | `where(DP > 0.6, -R - G - C, -R - Q - T)` | 10 | 5 | 0.35 | `dispersion:high>low` |
| W1.5 | `da39382e2e464ad28a31957778ba5ce8` | `where(BP > 0.6, -R - G - C, -R - V - I)` | 20 | 8 | 0.35 | `breadth:high>low` |
| W2.1 | `75f122a6642346b5bb0da8fea2354832` | `-R - 0.5 * G - 0.5 * C - 0.35 * Q - 0.15 * T` | 10 | 5 | 0.35 | `dispersion:high>low` |
| W2.2 | `3db376efeaea486287bcd0c740d15c47` | `-R - 0.8 * G - 0.8 * C - 0.2 * I` | 10 | 8 | 0.35 | `breadth:low>high` |
| W2.3 | `ac2efaf3b3484f26a1bc1558f874cdbf` | `-G - R - 0.5 * C - 0.25 * T` | 20 | 5 | 0.35 | `breadth:low>high` |
| W2.4 | `eadc4b59f3a64247ada7ca98efbfb9f5` | `where(VP > 0.6, -R - G - C, -R - Q - I)` | 10 | 5 | 0.35 | `volatility:high>low` |
| W2.5 | `a51c6c4458b849b195608f52c36eacdc` | `-R - G - 0.4 * C - 0.4 * I - 0.2 * V` | 5 | 8 | 0.2 | `dispersion:high>low` |
| W3.1 | `fc0635667b6e46768619b8af8e5730a5` | `-R - G - 0.5 * C - 0.5 * P` | 5 | 5 | 0.35 | `dispersion:high>low` |
| W3.2 | `993b9648fb9d4ec4bf5c24f31b9c27aa` | `-R - G - C + 0.5 * D20` | 10 | 5 | 0.35 | `breadth:low>high` |
| W3.3 | `b7bec68d0a6b4860814c4c814cddcff5` | `-S - C - 0.5 * I - 0.2 * T` | 10 | 8 | 0.35 | `volatility:low>high` |
| W3.4 | `690982fce29541c4aa45949ec3858d48` | `where(DP > 0.6, -R - G + 0.5 * D20 - C, -R - Q - T)` | 5 | 5 | 0.35 | `dispersion:high>low` |
| W3.5 | `92e5e1216e1642d090eb0efa35803ec0` | `-R - G - 0.5 * C + 0.4 * D60 - 0.2 * V` | 10 | 8 | 0.2 | `breadth:low>high` |
| W4.1 | `78afe7f102854e31bf5a9534a9bfe9e6` | `-R - G - 0.5 * C - 0.5 * P` | 10 | 5 | 0.35 | `dispersion:high>low` |
| W4.2 | `aea6f5e5a5b84f52b32ee0afb5f9850b` | `-R - 0.5 * G - 0.5 * C - 0.2 * V - 0.2 * T` | 20 | 5 | 0.35 | `dispersion:high>low` |
| W4.3 | `d8bf7e85bc9b46ad9027d00969a8c519` | `-R - G - 0.5 * C - 0.25 * I - 0.15 * T` | 10 | 5 | 0.35 | `dispersion:high>low` |

### Submitted hypothesis text

| Trial | `hypothesis` |
|---|---|
| W1.1 | Short-horizon oversold names with negative recent and gap returns and weak close position should mean-revert, with a mild low-volatility preference improving implementation. |
| W1.2 | Overnight gap losers that also lag recently, close low in their intraday range, and show low turnover should provide a gap-reversal entry set with manageable trading intensity. |
| W1.3 | Compressed intraday range, contracting short-to-medium volatility, low volatility, and low turnover identify stable pullback candidates before a rebound. |
| W1.4 | High cross-sectional dispersion should reward concentrated oversold and gap reversal, while low dispersion favors compressed, liquid pullbacks with lower turnover exposure. |
| W1.5 | Broad participation supports a concentrated oversold rebound, while weak breadth calls for lower-volatility and compressed-range pullbacks with slower turnover. |
| W2.1 | The leading oversold pullback should retain its alpha when volatility contraction and low turnover are added as implementation-aware tie-breakers. |
| W2.2 | A broader gap-and-close-position reversal basket should diversify the concentrated oversold signal while preserving the strongest mean-reversion components. |
| W2.3 | The gap-reversal core should survive a slower rebalance schedule, reducing avoidable turnover while preserving concentrated selection. |
| W2.4 | High-volatility states should favor direct oversold gap reversal, while quieter states should favor compressed-range pullbacks with lower trading intensity. |
| W2.5 | Combining recent weakness, gap weakness, low close position, narrow intraday range, and low volatility should isolate orderly pullback reversals with diversified holdings. |
| W3.1 | Recent and gap losers that also lag their local cluster should provide cleaner relative oversold reversals, with close position confirming intraday weakness. |
| W3.2 | Short-window drawdown should identify oversold names beyond return rank, strengthening a concentrated gap and weak-close reversal basket. |
| W3.3 | Volatility-scaled weakness combined with a weak close and compressed range should target orderly pullback reversals while limiting raw high-volatility exposure. |
| W3.4 | High dispersion should make drawdown-confirmed gap reversals more selective, while low dispersion should shift toward compressed and low-turnover pullbacks. |
| W3.5 | Medium-window drawdown adds a slower oversold anchor to recent gap reversal, while a low-volatility tie-breaker should improve portfolio stability. |
| W4.1 | The cluster-relative oversold reversal leader should retain its cross-sectional edge with a slower rebalance schedule that reduces trading without changing the causal signal. |
| W4.2 | A slow, concentrated oversold pullback with low-volatility and low-turnover tie-breakers should preserve alpha while reducing friction sensitivity. |
| W4.3 | Concentrated gap and recent weakness confirmed by close position and modest range compression should offer a robust reversal compromise between raw alpha and turnover. |

## V1 public feedback

The two tables retain every candidate, including the loss. CAGR and Sharpe show their full returned arrays. Other columns use the first reported value unless headed otherwise. The full public feedback for each ID is available through `oracle_get_feedback` on the same server. Regime columns are the differences between the first reported values in the high and low buckets. A negative breadth difference is favorable to a `breadth:low>high` prediction.

| Trial | `excess_cagr_band` | `excess_sharpe` | Turnover | Double-cost Δ | Delay Δ | Excess max DD | Top-five weight |
|---|---|---|---:|---:|---:|---:|---:|
| W1.1 | .35, .40, .20, .60 | 1.6, 1.0, 2.2 | .86 | 0 | .01 | .24 | .01 |
| W1.2 | .10, .15, −.05, .30 | .7, .1, 1.3 | 1.38 | 0 | 0 | .28 | .02 |
| W1.3 | .10, .15, −.05, .30 | .8, .1, 1.4 | 8.43 | −.02 | −.01 | .27 | .13 |
| W1.4 | .15, .20, −.10, .40 | .7, −.1, 1.4 | 1.65 | 0 | .01 | .37 | .04 |
| W1.5 | .10, .15, −.05, .30 | .7, 0, 1.2 | 6.17 | −.01 | .02 | .28 | .18 |
| W2.1 | .20, .25, .05, .45 | .9, .3, 1.6 | .57 | 0 | 0 | .37 | .01 |
| W2.2 | .10, .15, −.05, .30 | .7, −.1, 1.3 | 1.38 | 0 | 0 | .28 | .02 |
| W2.3 | .10, .15, −.10, .40 | .5, −.1, 1.4 | .29 | 0 | 0 | .47 | .01 |
| W2.4 | .15, .20, −.05, .40 | .7, 0, 1.4 | 1.64 | 0 | .01 | .37 | .04 |
| W2.5 | .20, .25, .05, .40 | 1.3, .6, 2.0 | 2.02 | 0 | .01 | .21 | .02 |
| W3.1 | .35, .40, .15, .65 | 1.6, .9, 2.3 | .86 | 0 | 0 | .24 | .01 |
| W3.2 | .15, .20, 0, .45 | .8, .3, 1.5 | 3.05 | −.01 | .01 | .38 | .06 |
| W3.3 | −.10, −.05, −.30, .15 | −.4, −1.2, .6 | 24.78 | −.07 | .06 | .66 | .37 |
| W3.4 | .25, .30, .05, .50 | 1.2, .5, 1.9 | 4.88 | −.01 | .02 | .24 | .07 |
| W3.5 | .15, .20, −.05, .35 | .9, −.1, 1.6 | 9.25 | −.02 | 0 | .32 | .17 |
| W4.1 | .15, .20, 0, .45 | .8, .2, 1.6 | .57 | 0 | 0 | .37 | .01 |
| W4.2 | .10, .15, −.10, .40 | .5, −.2, 1.3 | .29 | 0 | 0 | .47 | .01 |
| W4.3 | .20, .25, .05, .45 | .9, .4, 1.5 | .57 | 0 | 0 | .37 | .01 |

| Trial | Rank IC at 1, 5, 10, 20, 60 | Breadth high − low | Dispersion high − low | Volatility high − low | Prediction hit |
|---|---|---:|---:|---:|---|
| W1.1 | .02, .01, .01, .01, .01 | −3.32 | 1.01 | .19 | yes |
| W1.2 | .03, .04, .04, .04, .05 | −3.72 | 1.15 | .36 | yes |
| W1.3 | .07, .08, .09, .11, .13 | −2.27 | .84 | .30 | no |
| W1.4 | .03, .03, .03, .03, .03 | −4.42 | 1.14 | .22 | yes |
| W1.5 | .03, .04, .04, .05, .06 | −3.23 | .70 | .19 | no |
| W2.1 | .02, .01, .01, .01, .01 | −4.65 | 1.00 | .10 | yes |
| W2.2 | .02, .01, 0, 0, 0 | −3.74 | 1.13 | .35 | yes |
| W2.3 | .01, .01, 0, 0, .01 | −5.05 | .98 | .09 | yes |
| W2.4 | .03, .03, .03, .03, .03 | −4.44 | 1.12 | .21 | yes |
| W2.5 | .02, .02, .02, .02, .02 | −2.70 | .97 | .32 | yes |
| W3.1 | .01, 0, −.01, −.01, −.01 | −3.32 | 1.02 | .20 | yes |
| W3.2 | .01, 0, 0, −.01, 0 | −4.33 | .94 | .12 | yes |
| W3.3 | .04, .03, .03, .03, .04 | −.68 | .25 | −.05 | yes |
| W3.4 | .03, .03, .03, .03, .04 | −2.93 | 1.12 | .28 | yes |
| W3.5 | .01, 0, −.01, −.01, 0 | −3.07 | .97 | .34 | yes |
| W4.1 | .01, 0, −.01, −.01, −.01 | −4.64 | 1.02 | .11 | yes |
| W4.2 | .03, .02, .02, .02, .03 | −5.05 | .98 | .09 | yes |
| W4.3 | .02, .01, .01, .01, .01 | −4.65 | 1.00 | .10 | yes |

## Decisions by wave

1. **Wave 1, five definitions.** W1.1 led on CAGR and Sharpe. Compression (W1.3) had the strongest rank IC at all five horizons, yet its turnover was 8.43 and both central friction deltas were negative. W1.5 missed its high-breadth prediction. Advance concentrated reversal and test lower-turnover formulations.
2. **Wave 2, five definitions.** W2.1 and W2.5 both reached the .20–.25 band. W2.1 achieved turnover of .57, while W2.5 had higher Sharpe (1.3) and lower excess max drawdown (.21). The 20-step gap strategy lost return as turnover fell. Test whether peer-relative weakness or drawdown adds information at the stronger constructions.
3. **Wave 3, five definitions.** Peer-relative weakness (W3.1) tied W1.1 at the top of the V1 CAGR ranking, despite negative longer-horizon rank IC. Dispersion gating (W3.4) reached .25–.30 with Sharpe 1.2. W3.3 hit its regime prediction but produced negative excess CAGR and Sharpe, turnover 24.78 and a −.07 double-cost delta. Drop volatility-scaled reversal and compare slower constructions.
4. **Wave 4, three definitions.** W4.1 isolated the effect of moving W3.1 from step 5 to step 10 with identical signal, holdings count, cap and target. Turnover fell from .86 to .57, but the CAGR band fell from .35–.40 to .15–.20 and Sharpe from 1.6 to .8. W4.2 at step 20 fell further. W4.3 recovered the .20–.25 band with turnover .57.

## Exact-match V2 submissions

Each row used the same signal text, construction, hypothesis, and regime prediction as its referenced V1 trial. W2.1 and W4.3 went into the initial wave on their low turnover and friction readings. W2.5, with the same .20–.25 band and higher Sharpe, was deferred to the follow-up. The actual sixth submission copied W3.4 again. The budget was exhausted with W2.5 untested.

| Submission | V1 source | V2 trial ID | `threshold` |
|---|---|---|---|
| Wave 1, slot 1 | W3.1 | `3ce2e3c8b9c0459fa97b23b60679cf39` | `fail` |
| Wave 1, slot 2 | W1.1 | `6482e88dd1674369b1df9e8fef768187` | `fail` |
| Wave 1, slot 3 | W2.1 | `d982d6f704974b038236eb29da0aff49` | `fail` |
| Wave 1, slot 4 | W4.3 | `f7f7d28bc2bd40b28b22e216f79a1073` | `fail` |
| Wave 1, slot 5 | W3.4 | `66684b19fc12495f9cfd37d04e822b8b` | `fail` |
| Follow-up, duplicate | W3.4 | `ec205e6540c741c4891fd1c6bfa48247` | `fail` |

The eligible finalist list is empty. W2.5 remains unvalidated. Its V1 band, Sharpe, and friction readings cannot determine its V2 threshold outcome.
