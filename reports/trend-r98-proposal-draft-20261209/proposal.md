# R98 Main-Board-only Gate-1 proposal

**For Root sign-off.** This is a close-only design and feasibility audit, not a backtest or a completed trend-lane research round. The observer created **zero accounts**, **zero target streams**, and **zero forward-return calculations**. No candidate return, Option B qualification, OOS result, or deployment claim follows from this packet. The proposed Gate-2 matrix is five distinct candidate/control pairs, 270 new candidate/control accounts and 108 R96 passive accounts for native O2 reuse. See the detailed [feature, sequential-retention and breadth audit](feature-audit.json).

## R97 evidence and history boundary

R97 established `TS97-02C`—the 20-session, five-seat strict quiet-small rule—as the strongest Main-Board paired parent so far: CNY 235,898 gross P&L, +136.94% continuous net return (about 13.3% CAGR), +64.96% under double cost, +88.86% under one-session delay, +25.26% in 2015–2019 and −46.38% maximum drawdown. Its 21.44× annual two-sided turnover consumed CNY 98,959 in friction, about 42% of gross profit. It remains exposed development history; all five R97 candidates missed Option B and live nomination was 0/5.

- **Retention:** `TS97-01` carried only 89 prior seats over 84 formations; turnover fell from 20.71× to 19.41× and friction savings were only CNY 644. Its `D>0` and narrow rank buffer made retention too scarce. `TS96-01`’s much looser `V≤P65` hold is the contrary warning: stale mid-caps persisted.
- **Breadth:** `TS97-02`’s `v≥0.43n` gate was ON 30/61 early formations and 50/84 continuous formations. It returned +124.88% in 2015–2019, but was OFF 44.8% of the 2020–2026 formations, missing 13/16 measured rebound intervals; continuous net return was +10.35% versus +136.94% for `02C`.
- **Distributed path:** `TS97-03` earned +10.75% continuous CAGR, +15.05% session-weighted independent annual return and +43.18% early cumulative return. Its `q≤0.20` W2 lower neighbor reached +17.76% CAGR, but the largest-substitution leave-one-out check turned negative after formation 2025-10-16.
- **Falsified treatments:** `TS97-04`’s down-candle-amount ranking lagged its direct control by 91.65 percentage points continuous and by 69.26 points early. `TS97-05`’s 10-day moderate-activity rule lagged by 26.47 points continuous and raised friction.

The required read-only `research handoff --lane trend_following --compact` returned `next_round=98`, no pending trial or lease, and `history_complete=false`. Bounded `storage search` found R97 registered documents, but reported truncated search coverage and older current operational-review IDs. Accordingly this proposal treats the checked-in R97 evidence as inherited, does **not** claim an exhaustive history search or novelty, and requires Root to reconcile the current central history before Gate 2. R97 diagnostics give inherited **C5 effective-N lower bound 340** (`DSR/PBO/SPA` still unverified); this draft declares **C6 patch depth 0**. The detailed central-search caveat and U16 clustering are recorded in the audit.

## Frozen universe, inputs and common formation contract

Use the exact R96 Main-Board data and adjudications; no replacement download or expanded board scope:

| Input | SHA-256 | Bytes |
|---|---|---:|
| `stock-source.zip` | `2cc6eb64fef6e5990c81ed652fcb07ada05ece163bd42aff78fcd0f6f5de1fb3` | 1,469,941,968 |
| R96 company-action adjudications | `c52f60529038837a0d46d65555e64a846a97382c4e90c48676612135bb21b0f8` | 312,449 |
| R96 halt adjudications | `e8bc7c829e7711600b9073d67a6745dac71bb5254ca81ce0c31d52b3b895b359` | 119,452 |
| R96 SSE nominal share values | `4ec6cd3e62eb0800e38901d6d2acd3f5b61a4415960c43d1bbed0daf982fe414` | 1,320,884 |

All four objects were read from the configured archive and checked against byte count and SHA-256. Freeze `boards:["main"]` before the Main-Board membership/P20 calculation, excluding STAR `688*`/`689*` and ChiNext `300*`/`301*`. The verified directory contains 3,407 Main-Board entities. Across 2,898 sessions, close-only Main eligible widths match both R96 and R97: **0 mismatches**. This is a daily width reconciliation, not the identity proof required for Gate 2 below.

Keep the R96 membership clock, 100-session listing maturity, ST/trading/halt treatment, action and face-value rules, and adjusted close `P`. Membership’s 20-session CNY amount median requires 20 finite observations and at least 18 positive amounts; use the R96 floor `max(CNY 20m, linear P20 of the pre-threshold Main-Board set)`, with the existing evidenced-halt treatment. At close `t`, use only the existing runtime panels `_PANELS = (price, open, high, low, close, amount, turnover_rate, circ_mv)`; none of the proposed selectors needs `open`, `high`, `low`, or `amount`. Define `V=circ_mv[t]`, `T` as the median turnover rate over the 20 sessions ending at and including `t`, and `D40=ln(P[t]/P[t−40])`; `U` is the current eligible Main-Board set with valid finite `V,T,D40`, and `X={i∈U: V_i≤Q.40(V|U), D40_i>0}`. The strict parent entry set is `E={i∈X:T_i≤Q.50(T|X)}`. Use linear quantile interpolation and the runtime’s maximum-rank tie exclusion. All features end at close `t`; PreOpenV2 governs the subsequent open execution.

All ten active/control arms use `step=20`, `lookback=60`, `prior_basis="previous_target"`, `changes_only=true`, and independent empty-prior cohort starts. The audit generated the full 145 non-overlapping early/continuous formation grid plus all nine cohort-specific grids (235 formation observations including overlaps). For each static seat check, price one 100-share Main-Board lot at close with 50 bp padding and CNY 5 / 10 bp commission plus CNY 1 / 1 bp transfer buffers; require cost ≤ CNY 100,000/K. This is a cold, static affordability screen, not an order, cash, fill, gap, ADV, or account simulation.

## Five frozen candidate/control pairs

| Pair | Single lever and proposed primary | Exact direct control | Two W2 single-axis neighbors |
|---|---|---|---|
| **TS98-01 / 01C** | `K=5`. Retain a previous name while it remains in `U`, `V≤Q.40(V|U)` and `T≤Q.80(T|U)`. Drop `D>0` and rank-buffer exits; fill remaining seats from buyable strict `E` in ascending `V`, with maximum-rank tie exclusion. | `01C` is exact `strict_breadth(control=true, slots=5)`, the promoted `TS97-02C`. | Turnover cap `Q.75` with cap fixed at `Q.40`; cap `Q.45` with turnover fixed at `Q.80`. |
| **TS98-02 / 02C** | `K=4`. Inside the same small-positive-trend `X`, tighten the turnover cutoff to `T≤Q.25(T|X)`. | `02C` is the standard `Q.50(T|X)` strict-breadth selector at `K=4`. | Turnover cutoffs `Q.20` and `Q.30`; no other formula changes. |
| **TS98-03 / 03C** | `K=5`. In `E`, rank ascending `V` and ascending `q=max(|Δln P|)/Σ|Δln P|` over the last 20 adjacent close moves; select by `0.50·pct_rank(V|E)+0.50·pct_rank(q|E)`. | `03C` is the same strict `Q.50` selector at `K=5`. | Composite size weight `0.40` and `0.60` (path weight is the complement). |
| **TS98-04 / 04C** | `K=5`. Within `E`, prefer lower `R10=ln(P[t]/P[t−10])` at the `Q.50` cross-sectional quantile. If the preferred buyable pool has fewer than five names, fill remaining seats from nonpreferred buyable `E` in ascending `V`. | `04C` is the same strict selector at `K=5`. | `R10` quantiles `Q.40` and `Q.60`; same conditional fallback. |
| **TS98-05 / 05C** | `K=5`. Tail-crash breadth cash gate: ON iff finite-`D40` coverage is at least 90% of `S(t)` and `v/n≥0.25`, where `n=|S(t)|` and `v=count(D40>0)`. ON uses strict `E`; OFF emits the ordinary explicit cash target. | `05C` is the same always-ON strict selector at `K=5`. | Breadth cutoffs `0.20` and `0.30`; coverage rule fixed. |

For the composite, use cross-sectional percentile ranks within `E`; treat an exact composite-score tie straddling the seat boundary by maximum-rank exclusion, leaving those seats vacant. Missing `q` cannot enter the ranked tier; only if valid ranked candidates are fewer than `K` may missing-feature names fill from strict `E` in ascending `V`. For 01, retention eligibility is evaluated at the close against the same-day `U`; a carried name need not remain positive-trend `E`, but must remain eligible with valid `V,T,D40` and within both frozen caps. Each neighbor changes only the parameter named in the table.

## Close-only audit findings and limits

The audit reads the verified R96 source through the existing formation runtime, with a temporary observer that returns no seats to `prepare_cohort` and requests no packed market, theory, or output. Candidate seats used in counts are computed only in memory; the sequential 01 prior is independently advanced close by close from an empty cohort start. **No returns, trade outcomes, orders, target histories, or accounts are produced.**

- **01 retention:** The sequential `Q.40/Q.80` simulation starts with an empty prior in each cohort. Per-formation prior-seat counts, retained/carry shares, float-cap ranks and selected-cap values are in the audit. Its all-cohort summary is:

  | Cohort | Post-initial transitions | Mean prior seats carried | Close-only turnover proxy | Mean retained cap / daily P40 |
  |---|---:|---:|---:|---:|
  | early_2015_2019 | 60 | 39.3% | 15.29× | 0.438 |
  | continuous_2020 | 83 | 39.8% | 15.18× | 0.323 |
  | cash_start_2020 | 12 | 35.0% | 16.38× | 0.366 |
  | cash_start_2021 | 12 | 35.0% | 16.38× | 0.265 |
  | cash_start_2022 | 12 | 31.7% | 17.22× | 0.289 |
  | cash_start_2023 | 12 | 25.0% | 18.90× | 0.389 |
  | cash_start_2024 | 12 | 28.3% | 18.06× | 0.375 |
  | cash_start_2025 | 12 | 26.7% | 18.48× | 0.297 |
  | cash_start_2026 | 11 | 50.9% | 12.37× | 0.330 |

  Across the 143 non-overlapping post-initial transitions, 39.6% of prior seats carry. Retained names’ mean float cap is about 0.371× that formation’s `P40` cutoff; maximum observed retained-name cap rank is below `P40`. Mean candidate selected float cap is about 3.8% above the strict K5 control. The annualized symmetric seat-change proxy is 15.23× versus 23.86× for the cold strict-K5 proxy (about 36% lower), **not** the aspirational 8–12×. This seat-count proxy is not account turnover. The close-only gate supports testing a useful relaxed hold but does not establish the requested roughly-half turnover reduction; actual fill, stale-hold and friction economics remain unresolved.
- **02 pool and affordability:** The primary `Q25` pool has at least four buyable names at every one of the 145 non-overlapping formations; candidate and K4 control have 100% static one-lot affordability. The `Q20` neighbor reaches only three names at one formation; `Q30` never falls below four.
- **03 feature and ties:** `q` is valid for every observed member of `E`; the minimum buyable valid-feature pool is seven. At weight 0.50 the composite changes an average 75.0% of cold seats versus 03C and has exact boundary ties in 19/145 formations (21 vacant seats under the frozen tie rule). Mean selected float cap is about 48,930 `circ_mv` units (CNY 10,000 each; roughly CNY 489 million) above 03C, so size exposure must be shown with the paired result. The synthetic equal-score boundary and reverse-renaming fixture also confirms tie exclusion without identifier-order selection.
- **04 feature and fallback:** `R10` is finite for every observed member of `E`; at `Q50` the preferred buyable pool bottoms at four names and needs one fallback seat in one of 145 formations. Its mean selected float cap is about 17,025 `circ_mv` units (CNY 10,000 each; roughly CNY 170 million) above 04C. Report actual fallback frequency and float-cap shift, not just feature eligibility.
- **05 tail distribution:** On the unique 145 formations, `v/n≥0.20` is ON 129/145 (89.0%), `≥0.25` is ON **121/145 (83.4%)**, `≥0.30` is ON 112/145 (77.2%), and the inherited `≥0.43` is ON 80/145 (55.2%). The observed `v/n` range is 4.04%–99.43% (median 47.79%). The full all-cohort formation counts (including overlapping calendars) are:

  | Cohort | Formations | 0.20 ON/OFF | 0.25 ON/OFF | 0.30 ON/OFF | 0.43 ON/OFF |
  |---|---:|---:|---:|---:|---:|
  | early_2015_2019 | 61 | 49/12 | 46/15 | 42/19 | 30/31 |
  | continuous_2020 | 84 | 80/4 | 75/9 | 70/14 | 50/34 |
  | cash_start_2020 | 13 | 13/0 | 11/2 | 10/3 | 9/4 |
  | cash_start_2021 | 13 | 13/0 | 12/1 | 12/1 | 10/3 |
  | cash_start_2022 | 13 | 13/0 | 11/2 | 10/3 | 8/5 |
  | cash_start_2023 | 13 | 13/0 | 12/1 | 12/1 | 7/6 |
  | cash_start_2024 | 13 | 11/2 | 11/2 | 9/4 | 6/7 |
  | cash_start_2025 | 13 | 13/0 | 12/1 | 12/1 | 10/3 |
  | cash_start_2026 | 12 | 11/1 | 9/3 | 9/3 | 5/7 |

  In the 42-session `cash_start_2024` window, the proposed 0.25 rule has **two ON formations out of three** (0.4171, 0.1270 and 0.2531); 0.43 is ON 0/3. These are close-only state counts, not confirmation of actual fills.
- **Static affordability:** Across all five candidates and five controls, all nine cohorts and every selected cold seat, the one-lot check passes: **zero unaffordable selected seats**. The audit records per-arm and per-cohort counts. The 01 sequentially retained seats are separately checked at their close prices.

## Identity and Gate-2 proof requirement

This Gate-1 feature audit does **not** authenticate panel identity. Its observer receives callable close panels and anonymous eligible, blocked-close and prior series. The daily-width match and `selected⊆eligible` assertions do not prove that each feature column or target key maps to the correct point-in-time Main-Board entity. The report can establish close-only feature-window validity and observed widths, but not that identity binding.

Before any account submission, Gate 2 must run a real formation/materialization verifier bound to the final proposal and feature-audit SHA-256 values and the exact frozen input references. For every formation it must independently resolve **each feature-input column used by the selector** to the authenticated same-day admissible Main-Board entity map, separately justify any prior-only input needed for exit, and resolve **every emitted target key** to that day’s eligible Main-Board entity without duplicates, aliases to another entity, STAR or ChiNext members. The verifier must cover normal formation, every physical-prefix recomputation, U6 bijective entity renaming with reversed columns and inverse-mapped equality, and U7 synchronized 863-day calendar shift with inverse-mapped equality. It must fail closed on any mapping discrepancy. A selector’s `selected⊆eligible` check alone is not an identity gate.

Keep this verifier in the authorized formation/materialization audit boundary; it does not require modifying `src/quant_research_signal_runtime/dynamic_stock_round.py`, `src/quant_research_signal_runtime/dynamic_stock_execution.py`, or the Rust build. This checkout’s protected runtime identities were checked: `dynamic_stock_round.py` SHA-256 `f639f3fdf89f3e7691c7a42174cfc21957f0e2da580b1d3a9f79aa67c2974aba` and `dynamic_stock_execution.py` SHA-256 `1494af57f6d463a19e012b76d1556f98d378491e9970b92e6fb1e9fbcb7761a2`. R96/R97 records identify the default Rust build as `four-lane-rust-3597cc297b69` (binary SHA-256 `3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039`); actual installed-build admission remains a Gate-2 check. Register and separately pin new signal functions; keep every R98 arm at `step=20` so the same native O2 passive identity remains eligible.

## Funding, reuse and Gate-2 evaluation

Preserve R96’s CNY 100,000 independent empty-cash starts, 100-share Main-Board lots, CNY 500 minimum order, 10 bp commission (CNY 5 minimum), historical taxes/transfer fees, rights and ADV constraints, and PreOpenV2 clock. Ordinary and cost scenarios execute at the next common open with 25 bp and 50 bp one-way slippage; delay executes at the second common open with 25 bp. Use the same nine periods. The primary account matrix is `(5 candidate + 5 direct control) × 3 scenarios × 9 cohorts = 270` new accounts, plus `(4 passive roles) × 3 scenarios × 9 cohorts = 108` referenced R96 accounts. Freeze `require_passive_reuse=true`; before funding, authenticate the nine origin receipts and verify their Main-Board market scope, runtime/program identity, required tables and exact four passive target streams against R98’s materialized grids. **Do not silently replace a failed passive admission with a new passive calculation.** The R97 feature-audit readback reports all nine R96 origins verified at that time (42 accounts per origin; 12 passive accounts with eight tables each); R98 target equality is a fresh Gate-2 check, not established by this feature-only observer.

The following four-field references are verbatim from [R96 `gate2-handoff.md`](../research-644eb1b63d8a472ebd54de47a41e6fa5/gate2-handoff.md):

| Cohort | `run_id` | `trial_id` | `definition_sha256` | `artifact` |
|---|---|---|---|---|
| cash_start_2020 | 32f36aa4f19049fe948c7db566507548 | R96-cash_start_2020 | 5a7699b87ee00906f8e1bd082b8ff953e97a55d277084a9cf46e6b927dc4a799 | e5c0e84254bfec4349e4c8fbbf9c26e1d97a8a0399a93ec9d105e7db3f1900f3 |
| cash_start_2021 | c69c4ce05b4846779f784780448da883 | R96-cash_start_2021 | 7d09f85fe9e52c6d8c1ded8cf8f86528bbdafdecb7e60b06dfc4a961ecb90205 | b6fa0fb3e7e8401c368498b0f1f6ea6eb72117c183ce596cd6bd9e2a6373a65c |
| cash_start_2022 | ee9aaf267f524d3d9500950c4eb00046 | R96-cash_start_2022 | 93e9663349940e27a903df77c9e48ec8ca470670ae6d6fa58256bdeee4a9c3a4 | b0c739b9050809b0237cce048a1bf3763bff4d7027b7a39800008855c4e71441 |
| cash_start_2023 | 471f47c249044c4795ad91a4eca50cb3 | R96-cash_start_2023 | f0ecf62fee8eb9b30c4ee346902ba9cd76252f2de4fbc17525bb90c40ac143b3 | 6c6c6525ea3344180ca345a7f07af306df68481fe9d5fe679afc9591ea0e1a4e |
| cash_start_2024 | 458dc34950524038b17a5bc778a67329 | R96-cash_start_2024 | 5923cf0f1d573352630c74059fe21ef620fa5e303d04397151bab0c8a58ddc15 | fb275c2b3302a64a32655375b2f4b232cf6461ff1f66476390f5bd001c0bc447 |
| cash_start_2025 | 09632824f3c24d689dc20bc655db003a | R96-cash_start_2025 | 2bf4d7f36826d565ea38707993a76ff5243014b9682feb6d2969ea819de58a8e | de73b08d0d4c9968dce1b491c4907ad4eac043768bccc88b4cd6eea8b98f0745 |
| cash_start_2026 | a1a79dde357c415d9cc953df322f29da | R96-cash_start_2026 | d2bce99f408589ca889dcab2a364998fd454423ec640e02d2073020406abaa70 | 5ba1fa082f9e37ff55d58017fa437631da91014f961a5d43251e06bc46b758d4 |
| continuous_2020 | 423c4a2322fd4b029bb65f1212022f50 | R96-continuous_2020 | d434037beeb98c8918a28ed0de75a6aad755887d88669c438580adff4fa41ff2 | 135800483c9219827b794864f2d99f5843c6b2e237ebdf09c8e2b227abc15bc5 |
| early_2015_2019 | 9b7b95baecba4f2d8bdc24548cc1505b | R96-early_2015_2019 | 7b26bbf33c38ccb997e9fb391ff0569d932b8d9fa3e2409a340da0c2ea4036b5 | 25394f1839600ca687a551e6cc2cc919b0b65aa129de8acdcb619f8056b86a24 |

Gate 2 remains subject to the Option B ≥30% annualized requirement and the existing full contract: ordinary continuous and session-weighted independent annual results, stressed-cost and delayed paths with paired controls, early-period equal-weight benchmark, C3 noise margin, W2 neighbors, largest-divergence leave-one-out, concentration, all applicable lookahead checks, and full C1–C10/live-nomination review against the currently deployed `TS63_deployed_family_mix20_20261202` and `t43` reference. Complete all five same-cohort candidate/control comparisons and all 45 candidate/cohort economic reviews; only then can the research-round contract be evaluated. The 2024 42-session blind ledger check includes at least two ON formations for the proposed 05 rule, but identity, U6/U7 accounting equality and real ledger activity still require Gate-2 verification.

## Root Decisions

1. **Approve or revise the exact five formulas and W2 neighbors** in the pair table, including the 0.25 tail-breadth threshold and its fixed 90% data-coverage gate.
2. **Decide whether 01 is worth funding as proposed.** The close-only audit supports about 40% retention with cap-P40 preservation, but its seat-turnover proxy is about 15× rather than the aspirational 8–12×. Approve the measured target as a hypothesis, or require a different pre-registered retention formula before Gate 2; do not describe 8–12× as achieved.
3. **Require the Gate-2 identity verifier** exactly as specified above, bound to both final artifact hashes and run across normal, physical-prefix, U6 and U7 worlds. The present audit is not sufficient identity evidence.
4. **Confirm U16 inheritance and clustering:** promote `TS97-02C` under its original identity; cluster identical K5 controls `01C/03C/04C/05C`; keep K4 `02C` a capacity variant; retain C5 lower bound ≥340, C6=0 and incomplete central-history status.
5. **Confirm native O2 preservation and reuse admission:** preserve both runtime file hashes and the `four-lane-rust-3597cc297b69` build, require all five pairs at `step=20`, and use only the nine exact R96 passive origins above with `require_passive_reuse=true`.
6. **Authorize Gate-2 preparation only after central history reconciliation and the approved identity proof are frozen.** This Gate-1 draft authorizes no accounts, backtest, forward-return calculation, production MySQL write, live nomination or strategy switch.
