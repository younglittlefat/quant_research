# Blind Oracle feature and lane expansion audit

**Keep ten OHLCV features as an operator-side shortlist. Defer Amihud from the common tensor.** Its mean daily correlation with the existing amount rank was −0.828 on main-board stocks, −0.912 on trend ETFs and −0.933 on AER. Five-day mean intraday range was the clearest common directional result. Its one-session rank IC was −0.066, −0.028 and −0.030 respectively. A negative value means higher range tended to precede a lower relative return. The ETF annual results changed sign. These are descriptive diagnostics from an exposed window, with no execution or cost adjustment.

**The strict anonymity criterion fails for the current interface.** All eleven feature builders passed the two future-poisoning checks on all three panels. Exact percentiles still carry information about how many assets contributed. The published schema names the market directly. The ten candidates are suitable for trusted-side prototyping, with proposer release conditional on the chosen disclosure contract. Both proposed paid-income adapters require verified event vintages, full-window data and a lane-aware account reader before use.

## Data and measurement boundary

Measured in the requested Windows backtesting environment against checkout `7f54830ebbc379ca83918326936611940cb322b4`. The audit used `MarketAdapter.features` for all 14 existing channels, the reconciled listed universe, native/proxy limits and frozen halt rulings of each adapter. It read the additional fields from the same immutable archives. The equity sample uses the existing keyed split with a published audit seed. It reproduces the 50% design, not an undisclosed campaign’s exact membership. Both ETF universes use their default full panels. [Companion data, matrices and replay](feature-audit.json) · [Market construction](../../src/quant_research_blind_oracle/adapters/market.py)

| V1 scorer, 2018-01-02 through 2024-12-31 | Columns | Sessions + warmup | Tradable asset-days | Tradable width, min / median / max | Positive finite O/H/L |
|---|---:|---:|---:|---:|---:|
| trend_mainboard | 1,704 | 1,699 + 64 | 2,544,636 | 1249 / 1536 / 1597 | 100% each |
| trend_etf | 1,878 | 1,699 + 64 | 882,370 | 150 / 494 / 1032 | 100% each |
| aer_etf | 17 | 1,699 + 64 | 27,462 | 14 / 17 / 17 | 100% each |

Stock ZIP `2cc6eb64fef6e5990c81ed652fcb07ada05ece163bd42aff78fcd0f6f5de1fb3` and ETF ZIP `987da1b89c5035e95672e6fc120ba20dd46689c4a915435939d4212268a81bad` were read and SHA-verified. ETF opening adjudications use `0b9f08ae69ae87e62ca951080e7db9d7f42e9477e1eeec6306acd11327531cc9`. Stock monthly Parquets and ETF nested `fund_daily` pages carry actual O/H/L, pre-close, close, volume and amount. ETF factors come from `fund_adj`. All eight inputs were positive and finite on every denominator cell. Some listed instruments have no trade, and limited-up/down bars can remain observable. The denominator is the existing close-time `tradable & ~halted` mask. It measures feature availability on observed tradable bars, independently of the next opening.

The first stock extraction joined compact raw session strings to ISO labels and returned no matches. It was discarded. The reported run normalized the date keys and checked the independently extracted adjusted close against the actual adapter price on every tradable cell with a valid adapter price, including warmup. Poisoning a missing panel would have produced a vacuous pass. The retained checks also require nonempty source overlap and report changed tail counts. [Stock reader](../../src/quant_research_blind_oracle/adapters/trend_mainboard.py) · [ETF reader](../../src/quant_research_blind_oracle/adapters/trend_etf.py) · [AER carrier set](../../src/quant_research_blind_oracle/adapters/aer_etf.py)

## Formulas, coverage and diagnostic signal

`P = C × A` uses that day’s factor, `r = P / lag1(P) − 1`, and `M` is positive traded amount. O/H/L/C are contemporaneous raw prices. Quote histories require positive volume and close. Lags count exchange sessions. No price, return or range is forward-filled. Windows end at formation close, require every observation unless specified, and use sample standard deviation. Return horizons require valid endpoints. Zero denominators produce missing. Range pressure uses only L ≤ C ≤ H. Cross-sectional `R` assigns average ranks divided by the number of finite observations among today’s eligible assets. Close location is the only unranked candidate. The cluster return mean includes the subject itself, uses valid same-day returns in its nonzero cluster and inherits the existing seeded label assignment. A singleton with a valid return has zero residual. A statistical cluster does not establish an industry identity.

| Candidate | Frozen formula | Prior sessions required | Interpretation |
|---|---|---:|---|
| `drawdown_20_rank` | R(P / max20(H × A) − 1) | 19 | Pullback from the highest adjusted intraday high, including today. |
| `drawdown_60_rank` | R(P / max60(H × A) − 1) | 59 | Medium-term pullback. Missing highs delay eligibility. |
| `return_20_rank` | R(P / lag20(P) − 1) | 20 | Endpoint total-price-change proxy on the factor-adjusted series. |
| `return_60_rank` | R(P / lag60(P) − 1) | 60 | Same endpoint convention over 60 sessions. |
| `vol_ratio_5_20` | R(sd5(r) / sd20(r)) | 20 | Volatility contraction or expansion. |
| `intraday_range_rank` | R(mean5((H − L) / C)) | 4 | Five-session mean relative range. |
| `amount_ratio_5_20` | R(mean5(M) / mean20(M)) | 19 | Turnover amount contraction or expansion. |
| `amihud_rank` | R(mean20(abs(r) / M)) | 20 | Price movement per traded amount. Amount units cancel in the rank. |
| `close_pos_in_range` | mean5((C − L) / (H − L)) | 4 | Bounded close location in [0,1]. A flat or malformed range is missing. |
| `cluster_rel_return_rank` | R(r − same-day mean(r in own anonymous cluster)) | 3 | Minimum three paired one-session returns for the existing 20-session, eight-anchor estimator. A full correlation window uses 20 prior sessions. Group 0 is missing. |
| `gap_return_rank` | R((O / vendor pre_close − 1) / sd20(r)) | 20 | Opening gap relative to the ex-action-aware quoted reference where supplied. Formation at close. |

The existing optional `return_rank_20` and `return_rank_60` helper names denote volatility-scaled log-return ranks. The audited 20/60-session endpoint return ranks have a different definition. Bind distinct, versioned meanings when expanding the feature registry. All eleven fit within the existing 64-session lookback. A complete window after listing, suspension or a missing daily print can take longer in elapsed calendar time. The longest high-based feature covered 87.53% of tradable broad ETF bars, compared with 92.89% for the endpoint-only 60-session return.

**Each measurement cell below gives stock / trend ETF / AER**, in that order. IC is the equal-day mean of within-session Spearman correlations against adjusted close at t+h divided by adjusted close at t minus one, using the matched finite pairs (at least three), with h entirely inside V1. Five-session endpoints may bridge a missing intermediate bar. No future values enter the feature path. An IC here measures association with a close-to-close label. The account opens later, and its net result also depends on fills, costs, taxes and capital.

| Candidate | Finite coverage (%) | IC at 1 session | IC at 5 sessions | Median added kernel ms, stock / ETF / AER |
|---|---|---|---|---|
| `drawdown_20_rank` | 98.57 / 94.26 / 99.38 | +0.008 / -0.001 / +0.025 | +0.013 / +0.012 / +0.053 | 705 / 445 / 4 |
| `drawdown_60_rank` | 95.67 / 87.53 / 98.07 | -0.002 / +0.014 / +0.030 | -0.005 / +0.019 / +0.047 | 603 / 448 / 4 |
| `return_20_rank` | 99.36 / 97.21 / 99.77 | -0.034 / +0.000 / +0.019 | -0.053 / +0.006 / +0.030 | 449 / 271 / 2 |
| `return_60_rank` | 98.56 / 92.89 / 99.33 | -0.028 / +0.005 / +0.018 | -0.047 / -0.007 / +0.002 | 446 / 267 / 2 |
| `vol_ratio_5_20` | 98.49 / 94.06 / 99.35 | -0.017 / -0.002 / +0.001 | -0.020 / +0.003 / +0.003 | 510 / 462 / 4 |
| `intraday_range_rank` | 99.70 / 98.13 / 99.88 | -0.066 / -0.028 / -0.030 | -0.084 / -0.023 / -0.049 | 568 / 404 / 3 |
| `amount_ratio_5_20` | 98.57 / 94.26 / 99.38 | -0.036 / -0.004 / +0.002 | -0.037 / +0.004 / +0.003 | 603 / 570 / 4 |
| `amihud_rank` | 98.49 / 94.06 / 99.35 | +0.023 / +0.002 / +0.022 | +0.039 / +0.008 / +0.040 | 492 / 416 / 3 |
| `close_pos_in_range` | 98.61 / 96.24 / 99.79 | -0.027 / -0.030 / +0.015 | -0.020 / -0.018 / +0.027 | 349 / 225 / 3 |
| `cluster_rel_return_rank` | 99.89 / 99.29 / 99.95 | -0.011 / -0.049 / -0.003 | -0.008 / -0.028 / +0.012 | 801 / 553 / 4 |
| `gap_return_rank` | 98.49 / 94.06 / 99.35 | +0.023 / +0.001 / +0.007 | +0.021 / -0.002 / -0.010 | 801 / 341 / 3 |

Range and closing pressure provide different information. Higher range had negative five-session IC in all seven stock years, while closing pressure’s overall IC changed sign between broad ETFs and AER. Amount contraction had negative five-session stock IC in every year and near-zero aggregate ETF IC. Retain amount ratio as a hypothesis input for low-volume pullbacks. The two simple return horizons had negative stock IC and different ETF behavior. The cluster residual was strongest on broad ETFs at one session (−0.049). Keep these as mechanism inputs without fitting a direction, blend or trading threshold from this comparison.

### Redundancy against the 14 existing features

Each entry is the arithmetic mean of daily cross-sectional Pearson correlations on pairwise-complete tradable bars. A day needs three pairs and positive variance in both channels. Acceptance threshold uses the absolute **mean** above 0.85. The JSON includes an 11 × 25 matrix and its valid-session counts for each adapter, covering all 14 existing features and all 11 candidates. No candidate pair crossed the threshold. Correlation with the numeric cluster label is shown for traceability only, since permuting group numbers changes its sign or magnitude. Correlations with rare limit hits can use very few sessions. The table abbreviates return rank, scaled return, amount (turnover) rank, volatility rank, cluster ID, buy, sell, up hit and down hit. Halt and T+1 are constant on the audit mask. The three regime percentiles are broadcast scalars across assets. All five have undefined daily correlations throughout.

<details><summary>trend_mainboard · mean daily correlations</summary>

| Candidate | Return | Scaled | Amount | Vol | Cluster | Buy | Sell | Up | Down |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| drawdown_20_rank | +0.298 | +0.326 | -0.042 | -0.430 | -0.024 | -0.140 | +0.083 | +0.140 | -0.083 |
| drawdown_60_rank | +0.183 | +0.206 | +0.049 | -0.218 | -0.011 | -0.101 | +0.047 | +0.101 | -0.047 |
| return_20_rank | +0.176 | +0.202 | +0.221 | +0.173 | +0.004 | -0.136 | +0.007 | +0.136 | -0.007 |
| return_60_rank | +0.105 | +0.121 | +0.271 | +0.246 | +0.003 | -0.097 | -0.002 | +0.097 | +0.002 |
| vol_ratio_5_20 | +0.012 | +0.060 | +0.133 | -0.054 | -0.001 | -0.123 | -0.052 | +0.123 | +0.052 |
| intraday_range_rank | +0.004 | +0.016 | +0.426 | +0.758 | +0.037 | -0.128 | -0.050 | +0.128 | +0.050 |
| amount_ratio_5_20 | +0.029 | +0.066 | +0.238 | -0.025 | +0.000 | -0.101 | -0.042 | +0.101 | +0.042 |
| amihud_rank | +0.017 | +0.017 | -0.828 | -0.093 | -0.010 | -0.053 | -0.050 | +0.053 | +0.050 |
| close_pos_in_range | +0.276 | +0.284 | +0.017 | -0.045 | -0.003 | -0.147 | +0.023 | +0.147 | -0.023 |
| cluster_rel_return_rank | +0.812 | +0.490 | +0.044 | -0.028 | -0.002 | -0.225 | +0.126 | +0.225 | -0.126 |
| gap_return_rank | +0.229 | +0.230 | -0.046 | -0.043 | -0.007 | -0.088 | +0.073 | +0.088 | -0.073 |

</details>

<details><summary>trend_etf · mean daily correlations</summary>

| Candidate | Return | Scaled | Amount | Vol | Cluster | Buy | Sell | Up | Down |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| drawdown_20_rank | +0.264 | +0.260 | +0.077 | -0.508 | -0.042 | -0.099 | +0.083 | +0.099 | -0.083 |
| drawdown_60_rank | +0.178 | +0.175 | +0.088 | -0.487 | -0.045 | -0.095 | +0.079 | +0.095 | -0.079 |
| return_20_rank | +0.191 | +0.189 | +0.047 | +0.025 | +0.018 | -0.085 | -0.000 | +0.085 | +0.000 |
| return_60_rank | +0.118 | +0.116 | +0.062 | +0.014 | +0.006 | -0.064 | -0.015 | +0.064 | +0.015 |
| vol_ratio_5_20 | +0.013 | +0.023 | +0.023 | +0.004 | -0.002 | -0.084 | -0.083 | +0.084 | +0.083 |
| intraday_range_rank | -0.022 | -0.019 | +0.043 | +0.769 | +0.084 | -0.101 | -0.078 | +0.101 | +0.078 |
| amount_ratio_5_20 | +0.023 | +0.028 | +0.196 | +0.027 | +0.014 | -0.073 | -0.056 | +0.073 | +0.056 |
| amihud_rank | -0.011 | -0.015 | **-0.912** | +0.149 | +0.001 | -0.028 | -0.036 | +0.028 | +0.036 |
| close_pos_in_range | +0.193 | +0.191 | -0.006 | -0.158 | +0.013 | -0.064 | -0.001 | +0.064 | +0.001 |
| cluster_rel_return_rank | +0.720 | +0.654 | +0.013 | -0.013 | -0.002 | -0.132 | +0.100 | +0.132 | -0.100 |
| gap_return_rank | +0.279 | +0.296 | +0.005 | +0.034 | -0.019 | -0.057 | +0.058 | +0.057 | -0.058 |

</details>

<details><summary>aer_etf · mean daily correlations</summary>

| Candidate | Return | Scaled | Amount | Vol | Cluster | Buy | Sell | Up | Down |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| drawdown_20_rank | +0.295 | +0.305 | -0.087 | -0.432 | +0.177 | -0.573 | +0.413 | +0.573 | -0.413 |
| drawdown_60_rank | +0.194 | +0.201 | -0.100 | -0.422 | +0.193 | -0.386 | +0.413 | +0.386 | -0.413 |
| return_20_rank | +0.189 | +0.193 | -0.027 | +0.001 | +0.014 | -0.512 | +0.026 | +0.512 | -0.026 |
| return_60_rank | +0.115 | +0.118 | -0.055 | +0.013 | +0.002 | -0.303 | +0.017 | +0.303 | -0.017 |
| vol_ratio_5_20 | +0.018 | +0.023 | +0.032 | -0.008 | -0.002 | -0.309 | +0.026 | +0.309 | -0.026 |
| intraday_range_rank | -0.024 | -0.025 | +0.132 | +0.722 | -0.224 | -0.466 | -0.370 | +0.466 | +0.370 |
| amount_ratio_5_20 | +0.022 | +0.025 | +0.073 | -0.003 | +0.012 | -0.277 | +0.054 | +0.277 | -0.054 |
| amihud_rank | +0.023 | +0.031 | **-0.933** | +0.098 | +0.026 | -0.151 | -0.214 | +0.151 | +0.214 |
| close_pos_in_range | +0.245 | +0.254 | -0.190 | -0.089 | +0.076 | -0.277 | +0.072 | +0.277 | -0.072 |
| cluster_rel_return_rank | +0.441 | +0.434 | +0.005 | +0.000 | -0.001 | -0.160 | +0.347 | +0.160 | -0.347 |
| gap_return_rank | +0.306 | +0.331 | -0.017 | -0.069 | +0.036 | -0.205 | +0.100 | +0.205 | -0.100 |

</details>

### Causality, anonymity and cost

* **Poison tests.** After the closes of 2019-09-27 and 2023-04-03, replace all subsequent OHLCV, reference prices and factors, including formerly missing cells, recast eligibility, and recompute clusters from changed future prices. Rebuild all eleven features. All 66 feature/panel/cutoff comparisons preserved the entire prefix, including its missing-value pattern. Every feature changed on the poisoned suffix. The formulas use positive lags, same-close cross-sections and trailing windows. This exercises frozen-bar causality. It cannot reconstruct the historical first-publication time of a supplier correction.
* **Direct and inferential disclosure.** The candidate tensors contain numeric dimensionless values and missingness. Price, capitalization, date, symbol and raw cash amount remain private. The campaign schema nevertheless explicitly returns its market tag, and the data retain the succession of sessions. In all 1,699 sessions on each panel, the smallest finite amount-ratio percentile implied the exact number of ranked observations. This number refers to history-qualified observations in that half or panel. It need not equal the full-market N(t). The execution masks also encode which scored assets are eligible. An offset or column permutation preserves those properties. This is evidence of an observable tensor-level channel and of direct tag disclosure. The sandbox returns coarse feedback to the Proposer, so this audit does not establish how precisely the full count or the date can be recovered from feedback alone.
* **Decision under the stricter brief.** A public schema without market tags can be projected at the MCP boundary. Coarse fixed bins remove exact percentile spacing but leave missingness, masks and panel width. Passing a black-box test of the allowed Proposer outputs would address a different boundary from requiring that the scoring tensor itself hide eligibility. Freeze which boundary is intended before release. The current contract explicitly exposes coarse market tags. [Anonymizer](../../src/quant_research_blind_oracle/anonymizer.py) · [Public schema](../../src/quant_research_blind_oracle/oracle.py) · [Sandbox interface](../../src/quant_research_blind_oracle/sandbox.py)

| Panel | Existing 14 from resident bars (ms) | Eleven additions, median of three (ms) | Extra raw-field read/alignment in this harness (ms) |
|---|---:|---:|---:|
| trend_mainboard | 11,442 | 7,641 | 18,083 |
| trend_etf | 11,513 | 4,850 | 15,002 |
| aer_etf | 111 | 44 | 348 |

Times use `perf_counter` on the complete panel with 64 warmup sessions. The feature kernel starts with resident raw columns, masks and cluster assignments and includes preparation and ranking. The per-feature timings exclude the shared preparation. File verification, raw extraction, IC, correlation, poison rebuilds, sandbox serialization and order execution are outside the kernel. The standalone extractor reread the monthly or nested source and the verified ETF ZIP was memory-resident. The extra read is a measured cost of this prototype. An integrated reader can project OHLC in the existing pass.

On stocks the eleven additions took about **7.64 seconds**, approximately **67%** of the current resident-bar feature build. Eleven float64 result channels alone add about **243 MiB** for 1,704 × 1,699 cells, before masks, copies or canary buffers. Reusing features for submissions with identical verified inputs, half, seed, window and feature contract could amortize this cost. The measured kernel and the existing sandbox memory limit make a fresh end-to-end comparison necessary before claiming the 10× target. No Rust timing was taken in this audit.

## Paid income adapters

**Both lanes have working cash-account contracts and reusable paid-event calculations. Neither has a demonstrated first-publication, full-universe event panel covering every proposed vault.** An implementation notice, its revision time, record date, ex-date, cash payment and the date newly issued shares become usable have different meanings. The action used to settle an account can contain information that a scoring function could not have known at formation. Keep the original version clock and unknown entitlements through the join. A truthy `pit_evidence` currently satisfies the Oracle’s schema guard. The adapter must verify the evidence it names.

| Field or proposed input | Existing implementation and clock | Admission decision |
|---|---|---|
| Dividend trailing paid yield | `PaidPanelIndex.panel(d, prices)` admits publication strictly before d, ex-date through d and payment through d. It selects visible versions. Cash per record share is restated through known ex-date share changes. `yield_ttm` sums (d minus one calendar year, d] and divides by the raw formation close. An unresolved recent entitlement makes yield unknown. An otherwise empty paid sum can be zero. | Rank within the eligible scored half only. Bind the existing schema name `dividend_rank` to this formula and clock in the campaign. Suppress observations with incomplete event coverage. |
| Dividend persistence | `paid_years` counts positive payment years among the last three completed years. `stable_yield` uses the minimum annual restated DPS divided by formation price if the first annual sum is positive and each succeeding sum is at least 80% of the preceding sum. Last year is `(d + 1 day).year - 1`. Unknown terms can mask both. `PaidStockHistory.annual_payments` returns the three totals on its own versioned path. | A count of two can include a gap. A consecutive-year bucket must count backward through contiguous positive years and propagate unknowns. Only three years of history support a 0–3 capped bucket. |
| FIRE trailing paid yield | `PaidCashHistory.profiles` uses paid events in [d minus three calendar years, d), adjusts each cash amount by share factors with record < share-available < d and selects the last 365 days for `paid_yield_1y`. Its denominator is the positive raw formation close. A missing record date or an invalid available share event can exclude the issuer. `paid_yield_at_dates` uses the caller’s formation grid. | Use one event index per certified visible vintage. Preserve missing versus paid zero. The helper accepts adjudicated inputs and does no publication or version selection of its own. |
| FIRE historical profiles | The same helper exposes average three-year yield, prior-year cash, log current/prior one-year cash growth when both are positive, and a twelve-element payment-month profile. `ex_date_paid_features` has a distinct 365-day pay window [d−365d,d), economic ex-date adjustment before d, and financial-frame validity rules. | Keep raw cash, month slots and calendar anchors on the trusted side. Freeze one economic or usable-share clock. Using the ex-date helper also requires its actual eligibility inputs. |
| Payment recency | Payment dates exist on visible event rows. Neither audited public kernel returns a ready-made cross-sectional payment-recency rank. | Proposed derivation only. From the same conflict-free, as-of paid rows take the last actual pay date, count elapsed exchange sessions privately, rank, retain unknown when missing. It is different from `announcement_age_rank`. Its seasonal fingerprint still needs blind-channel tests. |
| Valuation and other fundamentals | The dividend archive contains prices, finance tables and retrospective industry labels. The FIRE signal view includes retained PB and vendor yield fields. | Limit the initial contract to one certified paid-yield rank. Omit `value_rank`, payout-to-earnings, quality, growth, PE, PB and sector labels. New paid-event field names need schema scale and PIT gates. |

A boundary test used one cash unit at a price of ten, a May 11 payment and a later version changing cash to two. Dividend yield was 0 on May 8, 0.1 on May 11 and May 19 (the revised publication date), and 0.2 on May 20. FIRE’s usable-share calculation yielded missing on payment day and 0.1 the next day. Giving it both versions without as-of resolution produced 0.3. These fixture results distinguish a causal operator on admitted inputs from certification of a historical snapshot. [Dividend version selection](../../src/quant_research_signal_runtime/dividend_features.py) · [Annual payments](../../src/quant_research_signal_runtime/dividend_paid_history.py) · [FIRE share clocks](../../src/quant_research_signals/fire.py) · [FIRE fiscal decomposition and vintage limits](../../src/quant_research_signals/fire_dividend.py)

### Frozen references and historical exposure

| Trusted-side input | Immutable reference | Scope verified here |
|---|---|---|
| Equity market definition | `efd9256ad7a07723dca82c9ccf4cd96dcd9d02af12b083bb602b911db1f07832` | Binds the stock quote packet, board rules, face values and the following two rulings. It was formed for stock execution. |
| Stock action and halt rulings | Actions `c52f60529038837a0d46d65555e64a846a97382c4e90c48676612135bb21b0f8`, halts `e8bc7c829e7711600b9073d67a6745dac71bb5254ca81ce0c31d52b3b895b359` | 92 action keys comprise 71 resolved, 16 unresolved and five void duplicates. The halt file has 51 intervals. A ruling may inform scoring only after its evidence became available. |
| Active dividend R1 source | ZIP `8ebe40421b30e4a594fc3f5413ec6c7a2be682b6aad5f62503f6c0304e11a64b`; inner manifest `2cc2d857801380e8518efb6570e82a07fc891849d17c06e18d500613bd2de54a` | Rehashed the 122,009,440-byte source and manifest in memory. Prepared features have 84 distinct formations, 2019-12-31 through 2026-11-30. These rows cannot fill the 2018 start. |
| Dividend issuer adjudication | `e5cc13ac78c9c2679ce0751eb3162ac896750454695de6e6b9a841b7d72103d4` | R1 ruling for the included component on 2022-07-14. Prepared actions `a4e340c6ad54d3c3ed4b45fb95ed31992f3047614c8085e4c5153a80358be571`, 36 issues `2d5eb277d51d37d7a149ea1ac98eb83a31a1b45b0df8709008473c2e0f18ade2`. These are member digests within the source ZIP. |
| FIRE bank signal view and event member | View `d152b67e5be1f1b6337178c1c0127be8ab38c4b2ee0d70bfdc16c0bac517aec9`, events `34c226cbb4700443d142383d02620a48f298ae8b16faf04b3a12fae906116d30` | Frozen FIRE80 view contains 2,735 provider rows for 42 banks, including announced future payments. Its own limitations specify retained versions and a current bank list. The signal calendar begins 2018-01-02, formations 2019-01-31, last formation 2026-10-30. |
| FIRE market, corporate actions and Base | Source lineage `4305c737fb816b97d574762f3826c8e7dcd2283beae0cd11c4679abacb8816e3`, market member `14d2ddad1c3e0300ee309c1911e1b09af1c0f3203714d143d9a086ae3cb7b22a`, bank projection’s dividend member `6db01b64f9798bda558a518cd70d4fdf2f61b0bf0d41b085f0bdcc3d13d94a09` | Market calendar 2018-01-02 through 2026-11-17. I9A3 historical Base targets `61b47f8ec940f603ba8ebe78ae3d2484865bf7ac59437b6493388c2753588685`. A funded historical reference is distinct from a first-publication evidence certificate. |

Stock and ETF V1 quote digests, opening adjudications and sizes appear in the data section and JSON. V3-Early 2010 extension would also need the M0b ZIP `734c59bb1d1fa55c935c1829e332f58c53315da38b71cd29b124ff3743d84491`, recovery tree `dbc29e7926c7c3cdcdb73f9357a01cca12126185156452f5ba977224bd1bf860`, earlier dividend history and lane-specific executable carriers. The supplement alone establishes quote coverage. [R1 source history](../dividend-advantage-search-20261201/README.md) · [FIRE input and Base limitations](../research-fire-dividend-decomposition-20261118/README.md) · [M0b freeze](../blind-oracle-m0b-freeze-20261210/freeze-report.md)

| Vault proposed for both adapters | Dividend evidence | FIRE evidence | Campaign treatment |
|---|---|---|---|
| V0 | Synthetic | Synthetic | `synthetic`, same names/scales as real data |
| V1 and V2, 2018-01-02 to 2024-12-31 | First funded round starts 2020-01-02 | Earlier funded history reaches 2015 | `contaminated_retest` on both disjoint keyed equity halves. Matching calendar overlap suffices. |
| V3-Early, 2015-01-05 to 2017-12-29 | M0a found no verified funded overlap. The first R1 panel already consumes the 2017 payment year in its December 2019 three-year history. | Central equity rows begin 2015-01-05 | Conservative `contaminated_retest` if funded coverage is obtained. Record dividend outcome exposure as unverified. |
| Optional 2010-01-04 to 2014-12-31 extension | Unverified | Unverified | Keep unavailable until source and account coverage exist. Neither history supports a clean designation. |
| V3-Recent, 2025-01-02 to 2026-12-07 | Cash-account results through at least 2026-11-30 | Cash-account results through at least 2026-11-17 | `contaminated_retest`. These two frozen studies end before the requested December cutoff. |

Read-only MySQL head lookups returned dividend first-round revision `9f087290df70a8f7e79602bdba291a6ba7c93459d9ec591e64a5282205273d58` (126 deliveries) and FIRE dividend-decomposition revision `9253d85b8e0f84eda979b33683b0d041116dad20f3911164beb6419a13eaf679` (82). FIRE’s legacy equity-curve table spans 2015-01-05 to 2026-06-05. Its later delivered study establishes the November overlap. Admission must verify the **whole** selected window, its lookback and the benchmark/sleeve carriers before any campaign opens. A shorter independently frozen vault needs its own explicit window contract. [M0a central query evidence](../blind-oracle-m0-audit-20261210/m0-audit.json) · [Dividend first-round delivery](../dividend-income-20261201/README.md) · [Dividend retrospective sector correction](../../docs/research-framework/a-share-dividend-income-lane.md)

### Interface blueprint for a future implementation

The following is a design with injected dependencies. `pack` represents a **new**, operator-verified lane binding with the archive members, vintage, universe, eligibility and account matrix above. A complete binding for these vaults has yet to be produced. The concrete adapters share the existing `TrendMainboard → MarketAdapter` price feature path. A custom factory can pass a `Registry` and an evaluator to `make_oracle` without changing `BlindOracle`. [Lane protocol](../../src/quant_research_blind_oracle/adapters/__init__.py) · [Factory](../../ops/blind_oracle/cli.py) · [Current evaluator dispatch and table reader](../../src/quant_research_blind_oracle/evaluator.py)

```python
class PaidEquities(TrendMainboard):
    def __init__(self, pack):
        super().__init__()
        self.pack = pack  # read-only, bound to this campaign and its frozen contracts

    def config(self, **campaign):
        cfg = super().config(**campaign)
        cfg["features"] = [*FIELDS, "dividend_rank"]
        cfg["pit_evidence"] = self.pack.verify_sources_and_windows(cfg["vaults"])
        cfg["menu"] = self.pack.construction_menu  # serializable ConstructionMenu fields
        return cfg

    def symbols(self, vault):
        return self.pack.canonical_entities(self.window(vault))

    def bars(self, entities, start, end):
        bars = super().bars(entities, start, end)
        return self.pack.apply_asof_membership(bars, entities)  # prior to any rank

    def features(self, campaign, vault, entities, seed):
        x = super().features(campaign, vault, entities, seed)
        if vault.name == "V0":
            x["dividend_rank"] = x["turnover_rank"].copy()  # schema fixture only
            return x
        days = self._session.last[1].index
        x["dividend_rank"] = self.pack.paid_rank(
            days, entities, self.paid_clock, self.pack.eligible(days, entities))
        return x

    def target_weights(self, campaign, vault, entities, scores, construction):
        key, returns, vol, size, features = self._session.last
        require(key == (campaign, vault, entities) and scores.shape == returns.shape,
                "FEATURE_CONTRACT")
        return self.pack.form_roles(self, vault, scores, construction,
                                    returns, vol, size, features)
```

```python
class DividendMainboard(PaidEquities):
    name = "dividend_mainboard"
    lane = "a_share_dividend_income"
    paid_clock = "dividend_pay_through_day"
    formation_contract = "dividend_search"
```

```python
class FireCashflow(PaidEquities):
    name = "fire_cashflow"
    lane = "bank_fire_cashflow"
    paid_clock = "fire_pay_before_day"
    formation_contract = "fire_historical_cost"
```

`canonical_entities` returns a stable sorted union of reconciled main-board identifiers (FIRE only historically eligible banks). Membership and quote eligibility are enforced **as of each session**, including warmup, with missing historical observations masked before ranking. The rank builder reads unadjusted close separately, selects the version and event clock at each authorized formation, and returns one aligned float matrix. Carry only a score actually formed from known inputs when the lane permits it. `form_roles` validates the frozen menu, exclusivity of the halves, lane formation dates, symbol order, control roles and the required funded grid. Its result carries adapter, canonical dates/returns/scores/features and immutable role/cohort/scenario inputs. The initial common market features stay on the present feature allowlist. The eleven audited names require a separate, scale-validated registry change for general release.

The factory wiring below keeps the registered adapters and current evaluator for their existing lanes. The two new bindings must provide a `prepare(client, folder, campaign, targets) -> admitted_spec_path` callable and an `observations(receipt, vault, targets) -> dict` callable. The latter returns the verified account series required by the Oracle and an opaque receipt ID. For a custom factory the operator calls `adapter.config(**budget_and_menu_inputs)` before `init_campaign`, or supplies the expanded config to the CLI. The CLI only expands shorthand automatically for its default factory.

```python
def with_income_lanes(ledger, master_key, current_registry, dividend_pack, fire_pack):
    additions = [DividendMainboard(dividend_pack), FireCashflow(fire_pack)]
    registry = Registry({**current_registry, **{a.name: a for a in additions}})
    readers = {a.name: a.pack for a in additions}
    existing = RustEvaluator()

    def evaluate(campaign, vault, targets):
        binding = readers.get(targets.adapter.name)
        if binding is None:
            return existing(campaign, vault, targets)
        receipt = RustEvaluator(prepare=binding.prepare).run(campaign, targets)
        return binding.observations(receipt, vault, targets)

    return make_oracle(ledger=ledger, master_key=master_key,
                       adapters=registry, evaluator=evaluate)
```

| Account mapping | Dividend main-board | FIRE cashflow |
|---|---|---|
| Funded roles | Active candidate, true passive 510880.SH buy-only/reinvestment Base, direct control such as `control_DSD01` for DSD01. Base is an external funded carrier. Candidate’s scored stocks must remain in its half. | Apply scores only inside the bank sleeve of the frozen true Base, e.g. historical I9A3. Keep authorized nonbank targets, bank budget and direct controls. Use the Base reference that belongs to the new plan. |
| Clock and cash | Month-end close decisions, later open execution. `normal` = (1× cost, 1-session delay, CNY 1m), `high_cost` = (2×, 1, 1m), `delayed` = (1×, 2, 1m), `capital_500k` = (1×, 1, 0.5m). `project` uses `core_cash` for Base and `formation` for active roles, dividend accounting enabled. | Freeze true `formation60 → formation` or `deployed_daily_carry → daily_carry` clock as applicable. Actual FIRE66 roles include `base:candidate`, candidate, control, extra, parent and reverse. Scenarios include normal, cost, delay, withdrawal and withdrawal_cost, as listed for each role. The example continuous account starts at CNY 1m. |
| Formation evidence | Complete role-bound target table with `formation_date, ts_code, target_weight, priority`, role identity and original `source_execution`. Preserve FIFO lot tax, payment, receivable and next-session deduction. | Per-role frozen targets, decision dates, `frozen_targets.parquet` and `formation_receipt.parquet`. Keep issue/exchange and withdrawal rules, actual sales, external cash and household wealth. |
| Rust reference | DSD01 regression study digest `6af07fc049040b6acc0bdc9d358d304185b35b057dcda82236fa65b780981a2c`, source release `rust-complete-research-a0014f38f398`, 12 cells. R1 original freeze ref `38d411f4d35f304059c36b23ab50a72e9f7148a03621391dbc311dd596f23f7c`. | FIRE66 regression study digest `f7eeca62b85f79436ea7af5d64c203b836d345f765f55e5ecaeddb24820bc027`, source release `rust-complete-research-07c6149357b9`, 26 cells. Continuous plan ref `d78c19376b1c1aaa81a53d47c4064684db8162f21538581bf72f57008a8d10d2`, archive catalog `e8ed83c9f73108f21f88b24cbc5afe76bc2cca915c9017a04e22925628470e8a`. |

Both example study digests have engineering catalog registrations (3,470 and 6,261 bytes respectively). Their historic instance paths did not yield the declaration bytes on this machine. Use them for contract identification only. The verified R1 ZIP and FIRE signal and market members above are separate source evidence. The public `fire` and `dividend` names in the regression harness are case selectors. Passing either as a runner string would miss the registered formation contract. [Original role and order formation](../../ops/backtest_service/form_stock_orders.py) · [FIRE/dividend regression references](../../tests/engineering/four_lane_order_regression.py) · [Verified historical cash-account examples](../rust-backtest-migration-20261205/four-lane-acceptance.md)

**Service path.** Freeze a new `qr-formed-research-study-v1` with lane, formation contract, disjoint role sets, `matrix_ref`, `strategy_ref`, `market_ref`, `formation_ref` and per-cell `input_ref` + `account_rule`. Use each account’s own funding, costs, trading constraints and opening clock. Feed the formed study to `ops.backtest_service.admit_research_orders --formed-study-sha256 … --order-trial … --output …`, then `client.ps1 prepare-orders --spec …/formation/admitted-spec.json`, `submit --trial-id … --definition-sha256 … --idempotency-key …` and `verify RUN TRIAL DEFINITION --tables`. Bind the engineering build, verified role matrix and final artifact digest. The injected evaluator can reuse `RustEvaluator(prepare=lane_prepare).run` and its `submit-orders` shorthand once provided with an admitted spec.

**Diagnostics.** Inject a lane-aware receipt reader along with the formation function. The stock/ETF name switches in the existing evaluator otherwise send both new adapters to the ETF reader. Pair rows by **role, cohort and scenario**, verify each table’s digest/size and align each daily series to the selected vault. Dividend’s eight native tables include `orders`, `positions`, `tax_ledger`, `corporate_actions`, `accounting` and `daily_equity`. Use the higher-cost and delayed variants of the same candidate per the exact scenario map, and a separately formed one-seat neighbor if exposing `neighbor_delta`. Keep the direct scientific control in the full matrix. For FIRE compute performance from ordinary cash-flow-adjusted returns, and reconcile withdrawal fulfillment, forced sales, taxes, dividend coverage and household wealth independently. Never treat a withdrawal as investment loss. For either lane, supply holding ages, concentration, fees/slippage, execution masks, market regimes, asset returns, rank IC, net/gross/base series and actual matched neighbor required by `feedback`. Keep cash-income tables and any paid-yield exposure with the operator. The current public schema permits `dividend_rank` as an input. Its feedback allowlist omits `dividend_yield_rank`. Only actual certified `value_rank` enables valuation-style feedback. Exact daily income, event dates and issuers stay private. [Rust admission contract](../../ops/backtest_service/README.md) · [Fixed public feedback schema](../../src/quant_research_blind_oracle/feedback.py)

No new service job, funded account, blind campaign, production MySQL record, NAS object or commit was created for this audit.
