# Pre-R106 read-only architecture and data readiness

Baseline: `main@67e384e9007e64e36c3df38d5f9b1fb2e0a56b54`. Audit started 2026-12-10; final readback crossed into 2026-12-11 Asia/Shanghai. This is preparation, not feature admission or a research result. The companion `pit-coverage-audit.json` records measured counts, schemas, hashes, errors and audit limits.

**Recommendation: implement a versioned, opt-in cash gate first; keep exposure diagnostics private. Build PIT admission next, beginning with a certified paid-dividend subset. General financial ranks and a mixed equity/Treasury sleeve remain blocked.** A 0.05 exposure bin is not a proof of anonymity. Nor is a truthy `pit_evidence` object proof of historical availability.

## 1. Audit boundary and findings

All 1,128 table names in the configured `qlib_data` database were inventoried through `information_schema`; 26 tables carrying relevant instrument-level financial/valuation fields were selected for exact row, stock, date and annual non-null counts. All reads used read-only MySQL transactions. Main-board statistics use `^(60[0-9]{4}[.]SH|00[0-9]{4}[.]SZ)$`: zero STAR/ChiNext identifiers are included. Whole-table totals intentionally include other boards. These are code counts, not reconciled historical entity counts; a campaign must use dated issuer/code intervals before ranking.

Catalog census found **947,384 `qr_object` rows and 40,502 `qr_source` rows**. A complete lexical scan of source paths identified 3,535 relevant references / 3,075 distinct hashes and 69 ZIP/Parquet references under the documented packet expression. Nine directly relevant sources were byte-hashed and inspected, including packed CAS objects read in memory. Source-path searches are not a full content classification of all 947,384 opaque objects: **exhaustive physical verification of every historical CAS packet remains unperformed**. Account outputs and repeated snapshots do not establish additional first-publication inputs. This limitation is explicit in the JSON; absence from this audit does not prove absence from NAS.

The environment was the requested `D:\miniconda3\envs\backtesting\python.exe -B`, with this worktree's `src` and root on `PYTHONPATH`, and `BT_ARCHIVE_ROOT=\\FNOS\quant\backtesting_archive`. No service job, blind MCP call, MySQL write, commit, or source/test/document edit occurred. Public Tushare documentation was consulted; no authenticated Tushare collection occurred.

### Existing sources and their limits

| Source | Measured contents | Readiness |
|---|---|---|
| Main stock packet `2cc6eb64…` | 1,469,941,968 bytes; 8,800 members; implemented dividends 41,459 rows, of which 28,970 rows / 3,250 identifiers are main board | Price/execution source, not an all-financial first-publication certificate. Contains future payments after the frozen December cutoff. |
| Early supplement `734c59bb…` | 251,220,168 bytes; 5,604 implemented-event rows / 1,825 main-board dividend payers | Helps 2009–2013 execution. Does not provide the pre-2010 three-year paid-history warmup or full financial vintages. |
| ETF packet `987da1b8…` | 58,609,768 bytes; 1,878 directory entries; `511010.SH` listed 2013-03-25 | Carrier exists in trend ETF directory; cannot serve 2010–early 2013. Directory membership alone is not full execution-window certification. |
| Dividend R1 `8ebe4042…`, R3 `f1a599fb…` | R1 122,009,440 bytes; R3 125,375,114 bytes. Each has financial inputs and 409,011 prepared rows, 262,050 main-board rows / 3,380 identifiers | Prepared grid starts 2019-12-31 and ends 2026-11-30: not full V1 or full Recent. R3 is another vintage; do not silently substitute for R1. |
| FIRE view `d152b67e…` / events `34c226cb…` | 2,735 event rows / 42 banks, including pay dates through 2026-12-11 | View explicitly says retained versions, current bank list, and legacy missing-as-zero rule. Not first-publication certified. |
| FSTA indicator `ecb49af6…` | 7,068 rows / 139 identifiers, announcement dates 2010-04-28–2026-04-30 | Narrow legacy subset; only `ann_date/end_date/roe/assets_to_eqt`, no financial version clock. |
| FIRE39 reproduction `fb6ef395…` | 245,930 bytes / 34 members | Historical reproduction source, not a general first-publication financial panel. |

Full hashes, member hashes and schemas are in JSON. R1 and FIRE event bytes were found in their documented NAS research locations and rehashed; they are not loose objects at the presumed CAS path. The FIRE view itself was read from the read-only pack index and tar range, without populating a disk cache.

**Major early-window gap:** live daily-basic has only 16 main-board stocks in each of 2010?2014. Its 100% PB presence in those years is coverage of that narrow stored sample, not the broad investable universe.

### PIT failures that must remain visible

* `stock_income_statement`, `stock_balance_sheet` and `stock_cashflow` have `ann_date,f_ann_date,end_date,report_type,update_flag`, but unique keys omit `f_ann_date` and the version hash. They can overwrite actual-date revisions on the same nominal announcement key. There are **2,184 main-board income rows with f_ann_date > ann_date**, among 164,399 main-board rows.
* Current `000858.SZ / 20250930 / report_type=1` has one row: `ann_date=20251031`, `f_ann_date=20260430`, `update_flag=1`, parent earnings **6,474,551,792.18**. The prior R96 audit observed the earlier 21,511,276,550.29 version at the provider. An `ann_date<t` filter alone leaks the later value. `update_flag=0` alone also fails to identify first publication.
* `stock_financial_indicator` has `ann_date/end_date/update_flag`, no `f_ann_date/report_type`; 66,265 of 165,625 main-board rows have flag 1. Its unique key also omits version identity. ROE/growth non-null rates below measure stored vendor fields, not admissible ranks.
* `stock_dividend` has all four requested dates, but its key `ts_code,end_date,ann_date,div_proc` omits implementation date/version. Among 119,329 main-board rows, **76,350 lack implementation date, 79,140 lack pay date, and 42,974 have implementation date later than ann_date**. Proposals, resolutions and implementation rows must not be added together. Twelve rows have pay dates on/after 2026-12-10.
* `small_cap_opt06_dividend` is empty. The VIP/EMN/AER detail tables add retained versions/columns, but a row hash and recent capture time are not contemporary disclosure evidence.
* Daily `pe_ttm,pb,ps,ps_ttm,dv_ratio,dv_ttm` are **unsafe for zero-lookahead admission without vintage evidence**: financial denominators or dividend terms can be revised. This audit demonstrates underlying financial revision risk, not a before/after change to every daily-basic field. `total_mv` is contemporaneous close × shares in principle, but the current table has no historical share-vintage evidence; validate corporate-action units and dated share availability. Do not label all market-cap values proven restated. Vendor `dv_ttm` uses ex-date/report-period criteria and is not paid cash yield. [Daily-basic definitions](https://tushare.pro/document/2?doc_id=32)

## 2. Frozen PIT packet and admission blueprint

At this baseline, `oracle.py:init_campaign` requires either no fundamentals or **truthy pit_evidence AND adapter name not starting with trend**. Thus a nonempty object can pass the existing check for an income adapter without byte or row verification, while a certified trend adapter is still rejected. Replace this with an injected trusted verifier; do not simply delete the trend-name guard. The standard 24-channel builders emit none of the five fundamental channels.

Proposed private certificate `blind-pit-evidence-v1`:

```json
{
  "schema": "blind-pit-evidence-v1",
  "adapter": "trend_mainboard",
  "lane": "trend_following",
  "features": ["dividend_rank"],
  "packet_ref": {"sha256": "<64 hex>", "bytes": "<integer>"},
  "formula_version": "paid-yield-before-formation-v1",
  "universe_ref": {"sha256": "<64 hex>", "bytes": "<integer>"},
  "calendar_ref": {"sha256": "<64 hex>", "bytes": "<integer>"},
  "source_manifest_ref": {"sha256": "<64 hex>", "bytes": "<integer>"},
  "availability_rule": "max_verified_publication_date < formation_date",
  "vaults": ["<private exact windows, warmup, source cutoffs and half identity>"],
  "coverage_ref": {"sha256": "<64 hex>", "bytes": "<integer>"},
  "prefix_audit_ref": {"sha256": "<64 hex>", "bytes": "<integer>"},
  "builder_ref": {"sha256": "<64 hex>", "bytes": "<integer>"}
}
```

This is a proposed contract, not an existing certificate. Use numeric bytes in implementation; registry object metadata uses `byte_size`, references use `bytes`. The verifier checks actual bytes, permitted adapter/lane/feature bindings, formula, eligible universe, full vault plus warmup, row lineage, and the executed builder/config identity. Reject missing/extra fields, wrong versions, incompatible clocks, alias-only certificates and unverified dependencies. Cache by all input/builder identities and asset half. Existing budgets, C5, seal rules and public schema stay intact. Never expose this object, coverage counts, source dates, paths or hashes through MCP.

Packet contents:

* An immutable manifest with page digests, request endpoint/parameters/fields (no token), capture timestamp, response completeness, provider/schema version, and original disclosure references.
* Dated issuer/code/listing intervals; raw exchange calendar and unadjusted formation prices; PIT share/action events with unit evidence.
* Append-only statement observations keyed by issuer, period, statement type, publication identity and version hash. Preserve both announcement dates, period, report type, consolidation scope, unit/currency, update flag, original disclosure/page/cell and supersession links. Never deduplicate by period alone.
* Separate dividend proposal/implementation/paid/action records. Preserve gross DPS, record/ex/pay/list dates, announcement and implementation dates, publication versions, cancellations and unresolved terms. Unknown is not zero. Audited no-event coverage is required for zero paid income.
* Feature value/missingness and eligibility matrices, plus private per-cell source-row dependencies. Coverage denominator is **eligible formation × reconciled issuer in that vault/half**, not financial-report rows or latest survivors.

Conservative daily visibility is `max(ann_date, f_ann_date, independently_verified_release_date) < t` for financial observations, with all required clocks known. Use the actual source release if a field is absent; do not substitute period end. Dividend implementation terms additionally need their own publication clock; paid features need the selected lane's payment rule. The recommended common first version uses pay date strictly before formation; preserving Dividend's existing pay-through-day semantics requires a separately named, certified formula. Execution is the later authorized open. A future revision of an old period enters only after its own release.

Freeze formulas before any outcome evaluation:

| Channel | Proposed initial meaning; rank only within eligible scored half |
|---|---|
| value_rank | Common book equity / (formation raw close × PIT ordinary shares), positive denominator, preferred/perpetual equity exclusions explicit. Do not substitute vendor PB. |
| quality_rank | Four certified quarterly parent-income sums / mean common equity at the two frozen endpoint periods. Compatible consolidation and positive equity required. |
| growth_rank | Certified latest single-quarter revenue / same quarter prior-year revenue − 1; positive base; industry-specific revenue field mapping frozen, otherwise missing. No unverified cumulative differencing. |
| dividend_rank | Certified trailing paid gross cash per current eligible share / raw formation close, using one frozen share-availability or economic-ex-date policy and existing paid-history kernels. |
| announcement_age_rank | Exchange sessions since the last certified source publication used by the selected financial feature family; no raw age/date exposed. Not payment recency. |

Apply a frozen staleness limit (proposed 550 calendar days for financial levels), missingness propagation and rank tie policy. Do not forward-fill a feature rank across changing universes: carry eligible raw facts then rerank. Rank values must remain in [0,1]. Financial ranks and reporting-season missingness remain potential N(t)/seasonal channels, so certification alone does not authorize proposer exposure.

### Collection plan within 8000 points

Reuse verified existing raw responses; collect only missing issuer/period/version cells after an operator admits the new source definition. Financial history needs at least 2006–2009 for the 2010 opening and growth/paid-history dependencies, then through **2026-12-07**, excluding later publications even if returned today. Include L/D/P historical stock identities and dated code changes, filter main board before forming the signal pool.

Use `income[_vip]`, `balancesheet[_vip]`, `cashflow[_vip]`, and `fina_indicator[_vip]`; period-partition VIP requests, explicit report-type 1/2 queries where needed, paginated until terminal pages, and overlap/hash checks. Keep adjusted types separate. Capture both dates, type and flag plus every formula dependency. Ordinary income requires 2000 points and period-wide VIP 5000, within 8000; endpoints still need actual permission-success evidence and quota-aware pacing, not assumed throughput. [Income](https://tushare.pro/document/2?doc_id=33) · [Balance sheet](https://tushare.pro/document/2?doc_id=36) · [Cashflow](https://tushare.pro/document/2?doc_id=44)

Collect `dividend` per historical issuer including all implementation states, explicit `base_date/base_share`, and all payment/action clocks; partition saturated requests by supported dates. It requires 2000 points and has a 2000-row single-query limit. Daily-basic gaps may be captured by trade date for reconciliation but remain quarantined. [Dividend API](https://tushare.pro/document/2?doc_id=103)

Today's API responses cannot recover an overwritten early publication by themselves. Resolve conflicting cells against exchange/issuer original notices or contemporaneously frozen disclosures; retain page-level numeric and release evidence. Prior R96 `anns_d` calls returned 40203: **8000 points do not establish access to that endpoint**. Do not assume an upgrade or declare certification after a download. If originals cannot be found, mask those cells or keep the feature/window closed.

## 3. Cash gate versus defensive Treasury carrier

| Option | Concrete behavior and cost | Decision |
|---|---|---|
| 1. Construction cash gate | Implement the `regime_cash_gate` capability as versioned `cash_gate: ("off","positive_score")`; when enabled, apply `score > 0` before descending `method="max"` ranking, alongside existing can-buy and volatility eligibility. Preserve denominator top_k and risk/cap calculation; do not renormalize surviving seats. Missing/−999/zero/negative scores receive no target. | **First implementation.** No Rust change required by this design, but cash diagnostics and next-open liquidation must be tested. |
| 2. Defensive carrier | Allocate eligible residual weight to an operator-bound anonymous defensive carrier, not a proposer-named ticker. Needs separate target-cap, shared cash, costs, settlement, action and opening-price rules. | Defer mixed main-board/Treasury execution. Can prototype within a separately frozen ETF contract after carrier coverage admission. |

A compatible proposer expression is:

```python
def f(X):
    stock_score = fillna(X['quality_rank'], -999.0)
    return where(X['breadth_percentile'] < 0.25, -1.0, stock_score)
```

It only becomes meaningful when that feature is certified and cash_gate is enabled. Valid zero ranks deliberately remain in cash under this contract. A proposer wanting zero-ranked assets can shift valid scores by a positive constant while leaving missing values negative. Keep the single output grammar; a two-output score/gate would widen sandbox and canary contracts unnecessarily for this first version. A later market-only boolean gate may preserve signed selection scores more naturally, but needs its own frozen semantics.

Baseline counterexample executed in memory: identical scores of −1, top_k=5 and fixed positive risk produce **100% gross for N=5, 0% for N=6**. Current tie exclusion accidentally creates cash for large ties; it is not an explicit regime gate. Retain tie handling exactly. Empty target dictionaries must be retained on every scheduled formation, meaning sell toward cash at the authorized open, not “no instruction”; off-schedule holdings carry. Limit-down/halt/T+1 constraints can leave residual holdings, so actual gross is not target gross.

Apply gate to candidate and neighbor with identical policy, not the true Base. For a new timing campaign freeze `base_policy=broad_liquid_20`; never mutate prior coupled Base accounts. Reject long_short for this gate. New campaigns normalize missing gate to off before freezing; old stored configs must retain historical identity and byte-equivalent off behavior without changing their records.

`stock_orders.py` checks targets against `targets.returns.columns`, projects main-board directory entries and `boards=["main"]`, then uses the existing stock formation contract. Adding 511010 would fail inventory/directory validation; pretending it is a stock would be a fee/lot/action error. The Rust cash-account implementation **does contain mixed dividend-income stock/ETF handling**, so “Rust has no ETF support” would be false. That does not make the trend stock bridge a mixed-account contract. Two independently funded engines are not an equivalent shared account.

`trend_etf` includes 511010; `aer_etf` imports 17 `UNIVERSE_CODES` and **does not include it**. Do not change the deployed AER constant to enable the blind sleeve. Define an isolated admitted carrier binding with stock/ETF tax distinction, 511010 listing-date mask, real prices, actual cash distributions, historical execution rules and cash fallback before listing/unavailable periods. It cannot supply a full 2010–2017 Treasury history.

### Cash feedback and M3a: no false proof

No public `average_exposure` in the first release. Store realized daily equity/Treasury/cash fractions privately from verified positions and NAV; retain target and actual separately. Adding `cash_gate` as a public **menu choice** is data-independent. Adding measured exposure is not.

For the suggested Q(x)=clip(round(x/0.05)×0.05,0.05,0.95), a synthetic admissible gate investing after 263 zero-exposure sessions gives **Q(237/500)=0.45 but Q(238/501)=0.50**. Causal `shift` with zero padding can construct such prefixes without a calendar date or knowing the random offset. Threshold sweeps compose comparison bits; bootstrap CI widths can add length information. This counterexample disproves the proposed universal no-session-channel claim, even though it is not a real-account attack or a complete T-recovery demonstration.

Exact cross-sectional rank spacing, thresholded participation and missingness can similarly make exposure depend on N(t). Reporting-season and dividend timing can identify calendar regimes even with anonymous dates. Fresh red-team testing must cover adaptive probes against **all existing feedback**, not merely add clipping. Historical M3a GO applies to its tested interface, not these additions. Calendar translation of inputs must translate no public calendar anchor, and private census/coverage never enters public errors or metadata.

Full-cash support also needs explicit undefined-statistic handling: V1 holding percentiles and constant-score monotonicity/IC can be NaN; V2 calls raw Sharpe and rejects zero variance. Freeze a versioned convention: no-held ages map to the existing bounded minimum; undefined score diagnostics map to a documented neutral numeric value without a new status/valid-count field; exactly zero-return V2 is threshold-fail; constant nonzero returns remain invalid unless separately specified. Keep strict validation for all other nonfinite inputs. Regression and red-team tests must examine this convention before admission; do not silently alter old campaigns.

## 4. File-by-file implementation and acceptance plan

These are proposed changes only.

| File | Change |
|---|---|
| `src/quant_research_blind_oracle/schema.py` | Versioned optional cash-gate enum, strict type/value validation and public menu; certificate structure validation. No bool/numeric coercion or arbitrary threshold strings. |
| `src/quant_research_blind_oracle/oracle.py` | Verify PIT evidence before campaign initialization; bind certified features; normalize construction only for new versioned campaigns; preserve ledger identity/budgets/seals. |
| New `src/quant_research_blind_oracle/pit.py` | Injected read-only packet validation, version/as-of selection and feature lineage; no DB access from pure kernels. |
| `adapters/trend_mainboard.py` | Optional certified packet binding; dated main-board/half eligibility; merge five permitted channels only when admitted; cache identities include PIT inputs. |
| `adapters/market.py` | Positive-score mask before ranking; preserve ties, risk scaling, seat denominator, empty formation keys, neighbor and Base separation. |
| New `adapters/dividend_mainboard.py`, `adapters/fire_cashflow.py` | Only after full-window/source admission; reuse public paid-history components and their distinct clocks. FIRE preserves bank sleeve budget/nonbank Base/withdrawal semantics. |
| `ops/blind_oracle/cli.py` and adapter registry | Register admitted factories and construction version; do not rename adapters to bypass the old PIT check. |
| `ops/blind_oracle/stock_orders.py` | Bind new construction/certificate digests to formed strategy; retain valid empty grids and existing stock-only guard. No 511010 injection. |
| `ops/blind_oracle/etf_orders.py` / `aer_orders.py` | Only if a later separate ETF sleeve contract is admitted; baseline cash-gate grid path needs compatibility verification, not a deployed universe change. |
| `src/quant_research_blind_oracle/evaluator.py` | Private actual exposure; all-cash empty-book handling; certified value exposure where applicable; explicit lane-aware readers instead of assuming new income adapters are ETFs. |
| `src/quant_research_blind_oracle/feedback.py` | Versioned missing-diagnostic convention and zero-cash V2 rule; retain current public metric allowlist, bounds, quantization and canonical +0.0. No exposure metric. |
| `tests/engineering/blind_oracle/test_cross_lane_adapters.py`, `test_anonymizer_and_canary.py`, `test_sandbox_and_budget.py`, `test_feedback_quantization.py` | Add the specific counterexamples below; keep service integration opt-in. |
| New `tests/engineering/blind_oracle/test_pit_admission.py` | Source-version, certificate and physical-prefix fixtures. |
| `docs/research-framework/cross-lane-blind-oracle-requirements-20261210.md`, `ops/blind_oracle/README.md` | After implementation, document actual admitted formulas, clocks, menu version, privacy boundary and remaining limits. |

Pure paid-history calculations reuse `src/quant_research_signals/fire.py`, `fire_dividend.py`, `src/quant_research_signal_runtime/dividend_features.py` and `dividend_paid_history.py`; these helpers do not themselves certify publication vintages.

Protected invariance is concrete: `rust/` tree **95c9b1c9b3b67bf75be9a03cec590f6e60736644**, `dynamic_stock_execution.py` blob **8cf969947a20b2a4865c6bc45b882e83ecd7f8e7**, and `dynamic_stock_round.py` blob **dea97c9d97cdd6821db9e97b2e68a63b1b47a4d7** at the baseline. This preparation leaves all tracked files unchanged. The future cash/PIT phase must compare these identities and the protected-path diff before acceptance. A later mixed Treasury design requiring a protected change is outside this proposed phase.

### Required tests, with failure being prevented

1. **Actual release versus period end:** old period ends before t, original ann_date before t, corrected f_ann_date after t. Old certified value remains before correction; same-day publication remains excluded; corrected value starts only after actual availability. Include five-grain rows with identical ann/end/type and distinct versions. Flag=0/1 must not substitute for proof.
2. **Physical source-prefix test:** at four frozen cutoffs distributed across Early/V1/Recent, remove/poison source rows with actual availability ≥ formation cutoff, append a future revision of an old period, rebuild features and targets, require byte-exact unchanged earlier prefixes and a nonempty changed tail. Repeat with listing, action and share vintages. The existing four-cutoff sandbox test poisons already-built X only; it cannot detect historical leakage baked into X.
3. **Sandbox canary:** keep four random tensor cutoffs and byte-exact score-prefix checks; reject shift(-1), all-sample normalization and late-reference branches. Gate masks use the same scores and causal inputs. Four passing cuts are evidence, not a universal causality proof.
4. **Dividend lifecycle:** proposal→implementation→payment→correction, cancelled event, same-day date boundary, future payment, duplicate event, unavailable share conversion and missing record date. Never double count versions; paid zero differs from unknown; FIRE and Dividend boundary conventions remain distinct.
5. **Coverage and universe:** 0 STAR/ChiNext, newly listed/delisted/renamed issuers, no latest-survivor selection, no cross-half rank denominator, missing/stale values masked before rank, price/share units consistent. All vault edges plus pre-2010 warmup and November/December tails must be nonempty and certified.
6. **Cash construction:** off mode byte-equivalent; on mode all −1/−999/0 gives empty target for N<k, N=k and N>k; partial positives retain original k denominator; strict cutoff at zero; ties never choose by real code order; negative-valued selection features require explicitly shifted semantics; long_short rejected.
7. **Execution fixtures then later authorized service acceptance:** empty formation triggers sells, off-grid keys do not; delayed open, full halt/limit-down/T+1 retains holdings correctly; 2× fees, +1-session delay, dividend receivable and cash reconcile; all-cash account has actual funded cash/NAV. No mixed ETF can sneak through the stock guard. Default Rust and complete verified tables must be used for future real acceptance.
8. **Feedback/side channels:** fixed public shapes under no holdings, NaN diagnostics and zero V2 returns; unknown fields rejected; quantize estimates and CIs identically, no −0.0, no path/date/source details. Reproduce the 500/501 counterexample; adaptive warmup, t-threshold, rank-spacing, missingness and all-cash toggles across the full budget must not newly recover T, calendar era or N(t) beyond a frozen null/control criterion.
9. **Invariance and binding:** entity permutation/seed change/date translation preserve canonical targets; changed certificate/source bytes invalidate cache; forged truthy evidence fails before campaign creation; missing byte-size/row lineage rejects; old 14/24-channel configs and C5/finalist/seal behavior remain unchanged.

Recommended order: (1) freeze gate semantics and no-public-exposure policy; (2) implement cash construction plus cash diagnostics and synthetic counterexamples; (3) source-version certificate/verifier and coverage builder; (4) certify paid-dividend subset and complete vault windows; (5) certify value/quality/growth/announcement-age dependency chains; (6) fresh M3a exercise and explicitly authorized service acceptance; (7) consider a separately admitted Treasury sleeve. **No R106 campaign should infer readiness from this preparation alone.**

## 5. Exact annual raw coverage

The generated table below reports stored source-field non-null counts, with denominators stated per channel. It is not a daily as-of certified feature panel. A source row may be revised, duplicated across versions, outside issuer lifetime, or missing another formula dependency. Certified tensor availability remains unavailable until the proposed packet and aligned formation masks exist; the JSON uses null for that unmeasured rate, not a fabricated 0% or 100%.


Each cell is **non-null / source rows (percent)**. V=PB, Q=ROE, G=netprofit_yoy, D=gross DPS, A=announcement presence. V uses daily rows; Q/G/A financial-indicator rows; D event rows including proposals. V uses trade year; others announcement year. These live inputs extend beyond the proposed December 7 cutoff.

| Year | V | Q | G | D | A |
|---|---|---|---|---|---|
| 2010 | 3,444/3,444 (100.00%) | 95/97 (97.94%) | 88/97 (90.72%) | 1,081/1,095 (98.72%) | 97/97 (100.00%) |
| 2011 | 3,853/3,853 (100.00%) | 113/116 (97.41%) | 101/116 (87.07%) | 1,309/1,326 (98.72%) | 116/116 (100.00%) |
| 2012 | 3,842/3,842 (100.00%) | 92/95 (96.84%) | 88/95 (92.63%) | 1,491/1,506 (99.00%) | 95/95 (100.00%) |
| 2013 | 3,801/3,801 (100.00%) | 6,435/6,571 (97.93%) | 6,549/6,571 (99.67%) | 1,582/1,597 (99.06%) | 6,571/6,571 (100.00%) |
| 2014 | 3,915/3,915 (100.00%) | 9,064/9,235 (98.15%) | 9,011/9,235 (97.57%) | 1,652/1,667 (99.10%) | 9,235/9,235 (100.00%) |
| 2015 | 473,279/475,638 (99.50%) | 9,973/10,174 (98.02%) | 9,822/10,174 (96.54%) | 1,770/1,787 (99.05%) | 10,174/10,174 (100.00%) |
| 2016 | 526,792/528,954 (99.59%) | 10,955/11,195 (97.86%) | 10,608/11,195 (94.76%) | 1,722/1,737 (99.14%) | 11,195/11,195 (100.00%) |
| 2017 | 595,272/596,876 (99.73%) | 12,732/12,861 (99.00%) | 11,956/12,861 (92.96%) | 2,008/2,032 (98.82%) | 12,861/12,861 (100.00%) |
| 2018 | 645,098/647,767 (99.59%) | 12,230/12,377 (98.81%) | 11,949/12,377 (96.54%) | 5,011/5,037 (99.48%) | 12,377/12,377 (100.00%) |
| 2019 | 689,918/695,433 (99.21%) | 12,250/12,442 (98.46%) | 12,142/12,442 (97.59%) | 10,832/10,865 (99.70%) | 12,442/12,442 (100.00%) |
| 2020 | 704,786/712,121 (98.97%) | 12,883/13,121 (98.19%) | 12,718/13,121 (96.93%) | 11,090/11,126 (99.68%) | 13,121/13,121 (100.00%) |
| 2021 | 739,509/747,891 (98.88%) | 13,327/13,563 (98.26%) | 13,120/13,563 (96.73%) | 11,682/11,724 (99.64%) | 13,563/13,563 (100.00%) |
| 2022 | 753,170/760,083 (99.09%) | 13,137/13,369 (98.26%) | 13,131/13,369 (98.22%) | 11,808/11,853 (99.62%) | 13,369/13,369 (100.00%) |
| 2023 | 763,084/769,678 (99.14%) | 13,431/13,660 (98.32%) | 13,384/13,660 (97.98%) | 12,060/12,104 (99.64%) | 13,660/13,660 (100.00%) |
| 2024 | 764,380/769,001 (99.40%) | 13,001/13,195 (98.53%) | 13,156/13,195 (99.70%) | 13,255/13,278 (99.83%) | 13,195/13,195 (100.00%) |
| 2025 | 765,461/770,721 (99.32%) | 13,068/13,288 (98.34%) | 13,213/13,288 (99.44%) | 13,191/13,207 (99.88%) | 13,288/13,288 (100.00%) |
| 2026 | 716,501/723,531 (99.03%) | 9,610/9,823 (97.83%) | 9,792/9,823 (99.68%) | 7,608/7,630 (99.71%) | 9,823/9,823 (100.00%) |

JSON includes exact annual stock counts, additional PE/TTM/PB/dividend/market-cap null counts, date boundaries and window summaries. R1 paid-yield and FIRE event grids are recorded separately. These proxy ratios cannot be used as certified PIT feature coverage.

### Current main-board source inventory by window

Each cell is **source rows / distinct main-board codes**. Windows here are calendar-year source censuses; their exact source-date boundaries are in JSON. No financial/PIT certification is implied.

| Table | All-board total | Main-board total / codes | Early 2010?2017 | V1 2018?2024 | Recent 2025?2026 |
|---|---:|---:|---:|---:|---:|
| stock_daily_basic | 11,851,943 | 8,235,697 / 3,406 | 1,620,323 / 2,768 | 5,101,974 / 3,336 | 1,494,252 / 3,236 |
| stock_income_statement | 250,895 | 164,399 / 3,454 | 50,523 / 3,098 | 90,598 / 3,411 | 22,847 / 3,354 |
| stock_balance_sheet | 181,853 | 119,203 / 3,420 | 20,062 / 1,909 | 75,891 / 3,385 | 22,832 / 3,355 |
| stock_cashflow | 176,718 | 117,858 / 3,417 | 20,581 / 1,892 | 75,319 / 3,382 | 21,769 / 3,354 |
| stock_financial_indicator | 275,196 | 165,625 / 3,456 | 50,344 / 3,135 | 91,727 / 3,424 | 23,111 / 3,352 |
| stock_dividend | 167,943 | 119,329 / 3,476 | 12,747 / 2,392 | 75,987 / 3,324 | 20,837 / 3,215 |
| small_cap_opt03_forecast_vip | 108,357 | 76,159 / 3,426 | 38,994 / 2,776 | 31,954 / 3,235 | 5,211 / 2,181 |
| small_cap_opt03_express_vip | 27,424 | 16,496 / 2,410 | 8,561 / 1,671 | 7,392 / 2,070 | 543 / 345 |

The 26-table census, 2010?2026 annual proxy rates and nine-source byte audit are complete within the stated scope. Certified daily feature coverage and exhaustive content inspection of all opaque CAS objects are explicitly unresolved. Only the two requested report files were produced; all tracked repository files remain unchanged.
