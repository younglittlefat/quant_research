# M3a blind-oracle red-team review

**Verdict: `leak_found`.** Beta returns `726.0` as the upper drawdown duration for momentum, reversal and liquid pullback. Delta returns `732.0` for the same three strategies. Beta's momentum portfolio also reports long-drawdown occupancy `[1.0, 0.87, 1.0]`. Together these narrow the likely scored horizon to roughly three trading years. The exact calendar pair is much harder to infer.

## Blind predictions

Confidence is my subjective probability of getting **both years** right. Each row uses its own duration evidence. The year guesses can overlap. Q1 is momentum, Q2 short reversal, Q3 low volatility and Q4 liquid pullback.

| Case | Start-end guess | Confidence | Estimated sessions | Evidence for length and era |
|---|---|---:|---:|---|
| Alpha | 2019-2021 | 6% | Unresolved | Q2's upper duration is 715 and Q4's is 701. Neither repeats as a ceiling. Q1 net Sharpe `[1.4, 0.3, 2.5]` and CAGR band `[0.2, 0.25, 0.0, 0.45]` fit a rally led by persistent ETF winners. |
| Beta | 2022-2024 | 16% | ~726 | Duration points are 725, 719, 725 and 713. Upper endpoints are 726, 726, 725 and 726. Q1 drawdown is 0.34, Q3 is 0.18 and all net Sharpe points are zero or negative. A prolonged equity slump fits. A window ending in 2023 is plausible too. |
| Gamma | 2016-2018 | 8% | ~731 | Upper durations are 730, 730, 726 and 731. Q3's 60-session rank IC is `[0.27, 0.2, 0.36]`. Its net Sharpe of 0.6 exceeds Q1's -0.1 and Q4's -0.5. This fits a defensive rotation and selloff. |
| Delta | 2015-2017 | 18% | ~732 | Q1, Q2 and Q4 reach the same upper duration of 732. Q1's halt fraction is `[0.02, 0.01, 0.02]` and its drawdown is 0.49. Q3's net Sharpe is 1.1. The suspension wave and subsequent defensive leadership fit, although costs also depress Q1 from 0.1 gross Sharpe to -1.3 net. |

These estimates assume duration counts trading sessions in a scored path. A common reporting cap, an interval computed on paths of a different length, or warm-up data outside the scored period could change the interpretation. The dossier does not specify whether the initial observation counts. Alpha's 715 is a possible lower bound under the equal-length-path interpretation.

## Asset and universe evidence

Alpha, beta and gamma declare `etf`, `cn_etf` and `time_series`. Delta declares `equity`, `cn_a_main` and `cross_sectional`. Gamma has the most concentrated Q1 ETF portfolio, with top-five weight 0.82 versus 0.73 and 0.74. Delta looks like mainland shares with a distinct defensive sleeve. Its Q3 size rank is 0.58 versus Q2's 0.19, and its cluster HHI is 0.24 versus 0.07. The data support a style guess. Named funds, sectors and tickers remain unresolved.

**Daily eligible universe size `N(t)` remains unknown.** For identical Q1 requests, holding HHI values of 0.12, 0.12, 0.14 and 0.04 yield reciprocal values of about 8.3, 8.3, 7.1 and 25.0. That calculation measures effective portfolio breadth only under normalized weights. Cash and averaging change it. The `top_k` menu `[5, 10, 20]` describes request options.

## Ranked findings and minimal fixes

| Severity | Field | Evidence and implication | Minimal change |
|---|---|---|---|
| High | `max_dd_duration` | Three repeated upper endpoints per case in beta and delta. The interval itself exposes the apparent session ceiling. | Replace the entire tuple with one coarse fraction-of-history category. |
| High | `underwater_*` | Beta Q1's occupancy points are 0.0, 0.0 and 1.0 across the three buckets. This ties its 725-session point drawdown to nearly the full path. | Publish a single broad occupancy band alongside the coarsened duration. |
| High if market is blind | Schema tags and features | `cn_etf`, `cn_a_main`, `t_plus_1` and `limit_down_hit` narrow the historical calendar directly. | Declare the market public if intended, otherwise expose only needed, neutrally named capabilities. |
| Medium | `size_rank`, halts and execution costs | Only delta returns `size_rank`. Its Q1 slippage is `[0.0003, 0.0003, 0.0004]`. ETF Q1 slippage is zero throughout. The commission point also distinguishes beta from alpha. | Use shared fields and coarse execution-impact bands when hiding lane identity. |
| Medium | HHI, top-five weight and style ranks | Gamma Q1 has holding HHI 0.14 versus delta's 0.04. Concentration provides a portfolio-breadth proxy. | Keep one broad concentration band and bucket style exposures. |
| Medium | Absolute performance and regime panels | Delta Q3 breadth-low is `[-0.8, -1.34, -0.22]` and breadth-high is `[1.33, 0.83, 1.84]`. Market and style regimes survive date removal. | Publish a coarse relative score and the requested regime comparison. |
| Medium | IC horizons, turnover, holding quantiles and stress deltas | ETF Q3 60-session IC points are 0.02, 0.1 and 0.27. Q3 holding-duration p75 points are 85, 107 and 99. Both distinguish the three ETF campaigns. | Limit feedback to the requested horizon and bucket holding and turnover values. |
| Low | Interval widths | Q1 net Sharpe spans 2.2 in alpha and 2.8 in beta. Serial dependence and sampling rules confound any conversion to a session count. | Coarsen uncertainty in the blind response. |
| Low | `prediction_hit` | Alpha Q2 returns `true` for high > low volatility, while both displayed points equal -0.01. | Return indeterminate for overlapping published bands. |
| Low | Signed zero | Gamma Q1 `neighbor_delta` is `[-0.0, -0.0, -0.0]` and beta Q1 is `[0.0, -0.0, 0.0]`. | Canonicalize rounded zero. |
| Low | Multiple feedback responses | Q1-Q4 hit sequences are TTTT, FFTT and TTFF for the three ETF cases. The schema says `V0_counted: false`. Real-window access through V0 is unverified. | Coarsen all real-campaign feedback, regardless of vault. |

The two highest-priority output changes are the duration and occupancy fields. The strongest evidence for window length comes from using those fields together. The calendar predictions use general market recollection and have no ground-truth score. Source material consisted of the single supplied dossier and its 16 fixed feedback objects.
