# R100 Main-Board-only Gate-1 proposal

**For Root sign-off · `main@83447f811` · Option B ≥30% CAGR.** Five fixed candidate/control pairs test distinct increments on the same 20-session formation grid. The primary inventory is **270 new accounts and 108 reused R96 Main-Board passive accounts**. [Close-only feature audit](feature-audit.json)

## R99 ledger evidence

All **5/5** R99 candidates beat their direct controls on continuous ordinary net return. None met the full Option B or live nomination criteria. These are exposed development windows ending 2026-12-07. [R99 closeout](../research-42f5b1855fb743cf92b3026089d89c32/README.md) · [Gate-2 handoff](../research-42f5b1855fb743cf92b3026089d89c32/gate2-handoff.md)

| R99 parent | Evidence informing R100 |
|---|---|
| `TS99-01` · K5 deep R10 | **+27.92%** continuous CAGR, **+450.75%** net and CNY **648.4k** gross. The ordinary CAGR was **2.08 pp** below 30%. Double-cost and delay CAGR were **+20.84% / +20.99%**. W2 averaged **+23.62%** (**+24.71% / +22.53%**). Largest-formation substitution left **+24.34%** CAGR and **+215.51 pp** paired excess. Top stock was **7.33%** of positive P&L. Early return was **+17.44% / +3.28% CAGR**, below its direct control. The seven independent years weighted to **+14.09%**. 2020–2023 and 2025 returned roughly **+40%, +28%, +23%, +13%, +42%**. The largest drag was 2026 (**−43.38%**), with 2024 also negative (**−8.34%**). |
| `TS99-04` · K5 median R10 + smooth path | **+26.11%** independent annual result and **6/7** positive years, with **−22.24%** in 2026. Continuous CAGR was **+20.76%**, net return **+269.53%** and direct increment versus `TS98-04` **+77.68 pp**. Early return was **+61.26% / +10.06% CAGR**. Top stock was **7.40%** of positive P&L and top year **61.95%**. |
| `TS99-03` · K5 median dd20 | **+20.59%** continuous CAGR and **+266.07%** net, **+3.88 pp** CAGR over `TS98-04` at a common median preference depth. Early CAGR was **+4.96%**. The comparison to `TS98-04` is descriptive. |
| `TS99-05` · K3 median R10 | **+18.36%** independent annual result with **6/7** positive years, **−12.77%** in 2026 and **+26.45%** CAGR at the W2 `Q.60` endpoint. Its early CAGR was **−5.28%**. |

[TS99-01 continuous ledger review](../research-42f5b1855fb743cf92b3026089d89c32/candidates/TS99-01/continuous_2020.md) · [TS99-04 continuous ledger review](../research-42f5b1855fb743cf92b3026089d89c32/candidates/TS99-04/continuous_2020.md) · [Annual ledger reconciliation](../research-42f5b1855fb743cf92b3026089d89c32/annual-return-check.json) · [Diagnostics](../research-42f5b1855fb743cf92b3026089d89c32/diagnostics.json)

## Frozen inputs and formation

| R96 source | Bytes | SHA-256 |
|---|---:|---|
| `stock-source.zip` | 1,469,941,968 | `2cc6eb64fef6e5990c81ed652fcb07ada05ece163bd42aff78fcd0f6f5de1fb3` |
| Action adjudications | 312,449 | `c52f60529038837a0d46d65555e64a846a97382c4e90c48676612135bb21b0f8` |
| Halt adjudications | 119,452 | `e8bc7c829e7711600b9073d67a6745dac71bb5254ca81ce0c31d52b3b895b359` |
| SSE face values | 1,320,884 | `4ec6cd3e62eb0800e38901d6d2acd3f5b61a4415960c43d1bbed0daf982fe414` |

Project `boards: ["main"]` before membership, liquidity and passive formation. The projection includes historical Main-Board delistings and excludes STAR `688*` / `689*` and ChiNext `300*` / `301*`. Use the R96 100-session listing maturity, listing and delisting intervals, ST and trading status, action and halt treatment, and the Main-Board amount threshold. The threshold is `max(CNY 20m, linear Q.20 of the pre-threshold Main-Board cross-section of 20-session median amounts)` with at least 18 positive amounts in 20 finite sessions. [R96 scope and source contract](../trend-r96-proposal-draft-20261209/proposal.md)

At formation close `t`, let `P` be the existing adjusted `price` panel, `V` finite positive `circ_mv[t]`, and `T` the strict median of 20 finite positive turnover-rate values through `t`. For `h=40` or `60`, `D_h=ln(P[t]/P[t−h])` requires finite positive endpoints. Define `U_h=eligible ∩ valid(V,T,D_h)`, `X_h={i∈U_h : V_i≤Q.40(V|U_h), D_h_i>0}`, and `E_h={i∈X_h : T_i≤Q.50(T|X_h)}`. Write `E=E_40`. Pair 05 uses `U_60`, `X_60` and `E_60` for both arms. The shared `lookback=60` provides exactly 61 rows `[t−60..t]` to every selector and covers the D60 endpoints.

`R10=ln(P[t]/P[t−10])` requires finite positive endpoints. `dd20=P[t]/max(P[t−19..t])` requires 20 finite positive closes. `q=max(|Δln P|)/sum(|Δln P|)` uses 20 adjacent moves over 21 finite positive closes and positive total path length. Quantiles use linear interpolation over finite values in the named pool before applying the native close buy-block mask. A missing preference feature leaves a name eligible for its applicable fallback tier.

Within each disjoint buyable tier, take ascending `V` ranks using `rank(method="max")`. Only a tier's buyable headcount shortage releases capacity to lower tiers. A tie across the seat boundary leaves the affected seats vacant. Each seat has weight `1/K` and vacant weight stays in cash. Selectors use only `price`, `circ_mv`, `turnover_rate` and the existing eligibility and close buy-block masks. Raw `close` is used for the static lot audit. The selector rules are anonymous and strictly reselect on each formation. Every arm uses `step=20`, `lookback=60`, `listing_sessions=100`, `prior_basis="previous_target"` and `changes_only=true`, with an empty initial prior and cohort-relative offsets `0,20,40,…` before the final session.

## Five paired hypotheses and W2 endpoints

| Pair | K | Candidate priority, in order | Exact direct control | W2 lower / upper |
|---|---:|---|---|---|
| `TS100-01 / 01C` | 5 | Define `E_pb25` as `E` with `R10≤Q.25(R10\|E)`. Prefer `q≤0.20` in buyable `E_pb25`, then the rest of buyable `E_pb25`, then buyable `E\E_pb25`. | Promoted `TS99-01`, `recent_pullback(slots=5, pullback_q=0.25)`. | `path_cutoff=0.18 / 0.22`, fixed `pullback_q=0.25`. |
| `TS100-02 / 02C` | 5 | Prefer `dd20≤Q.25(dd20\|E)`, then the rest of buyable `E`. | Promoted `TS97-02C`, `strict_breadth(control=True, slots=5)`. | `dd_q=0.20 / 0.30`. |
| `TS100-03 / TS100-03C` | 5 | Define `E_dd25` as `E` with `dd20≤Q.25(dd20\|E)`. Prefer `q≤0.20` in buyable `E_dd25`, then the rest of buyable `E_dd25`, then buyable `E\E_dd25`. | `TS100-03C` is exactly `TS100-02`, `peak_pullback(slots=5, dd_q=0.25)`. | `path_cutoff=0.18 / 0.22`, fixed `dd_q=0.25`. |
| `TS100-04 / 04C` | 4 | Prefer `R10≤Q.25(R10\|E)`, then the rest of buyable `E`. Each occupied seat is 25%. | `strict_breadth(control=True, slots=4)`. | `pullback_q=0.20 / 0.30`. |
| `TS100-05 / 05C` | 5 | Prefer `R10≤Q.25(R10\|E_60)`, then the rest of buyable `E_60`. | Buyable `E_60` in ascending `V`, `slots=5`. | `pullback_q=0.20 / 0.30`, fixed `D60` core. |

Freeze each W2 endpoint as one candidate-only override and hold its direct control fixed. Use a distinct candidate function from its own control in each pair. The existing W2 driver applies overrides to a peer when its function identity matches the candidate's, so 01 and 03 need distinct fusion functions and 05 needs distinct D60 pullback and strict entry points. Declare `TS100-02` and `TS100-03C` with identical selector and parameters. Preserve `TS100-03C` at `dd_q=0.25` during `TS100-03` W2. [Existing W2 dispatch](../../ops/backtest_service/dynamic_stock_round.py#L208)

| Pair | Lineage, hypothesis and falsifier |
|---|---|
| 01 | **Fusion variant.** Transfer the `TS99-04` path preference from the median R10 pool to the `TS99-01` quartile. A broad distribution of absolute moves may avoid shock-dominated entries. Falsify the increment if it fails the paired C3 margin, stress or LOO checks. |
| 02 | **Depth variant.** Deep retracement from the recent peak can identify a reset that R10 endpoints miss. The direct control tests the peak rule against strict reselection. A fixed cross-read against `TS99-03` describes depth. If U16 shows near-identity with R10 or the paired excess disappears under stress, the claimed peak-specific edge lacks support. |
| 03 | **Fusion variant.** Test the same path-shape lever inside a peak-relative quartile. The incremental claim fails if the paired gain against exact parent `02` misses C3, inverts under stress or depends on the largest formation. |
| 04 | **Capacity variant.** Test deep pullback preference at K4 with a matched K4 strict core. A same-calendar comparison of `04` and `01C` isolates the move from K5 to K4 descriptively. Reject a capacity advantage if incremental net return fails to persist or concentration, drawdown and friction account for the apparent benefit. |
| 05 | **Horizon variant.** Test deep pullback preference conditional on a positive 60-session base. The direct pair isolates pullback preference within `E_60`. Compare `05` to `01C` and account for composition and exposure to assess the longer base. Reject an incremental claim if the 05 pair fails C3 or stresses. |

The five tests share an exposed quiet-small/pullback family. The distinct contrasts are path priority on R10, peak selection, path priority on peaks, preference at K4 and preference in a D60 pool. Formation offsets proposed in the R99 handoff remain a separate question. The fixed nine R96 grids preserve native O2 and allow the current paired contrasts.

## Audit scope and entry conditions

The audit verifies the four frozen inputs by byte count and SHA-256 and reconciles **2,898/2,898** daily eligible Main-Board widths to each of R96–R99. Close-buyable widths also agree on all 2,898 dates with each of R97–R99, which supply that series. The selection callback returns an empty seat list and all nine `prepare_cohort(output=None, theory=None)` calls leave the observer grid `{}`. The 235 scheduled observations span 222 calendar dates and include 145 formations across the nonoverlapping early and continuous grids. All seat comparisons are anonymous close-only counts.

## Read-only historical and close-only audit results

The bounded historical search did not establish novelty: six shared-storage queries covered the R99 and R97 controls, pullback, drawdown, quiet-small and D60; the legacy corpus remains incomplete. It found a related **seven-ETF R69** history, not a Main-Board stock account. That history reports no signed account combining a positive long trend with a recent-month pullback; its nearest R67 long-decline repair requires `M252≤0, M63>0, M21>0`, the opposite long-trend condition. Treat R100 as a stock-market fusion/capacity/horizon variant, not as a proven new mechanism. The verified R69 history is at `\\fnos\backtesting_archive\quant_research\research\research-43d0229fb06e472b80cab5855b23f79c\derived\next-directions\r69-longtrend-pullback-history-v1.md` (SHA-256 `a88b78635a11bd066b36535ee26b5f7fdf6fc007e7a1ac770a6adfb4f602fc61`).

The native close-only observer covers **9 cohorts / 4,577 cohort sessions / 235 scheduled formations / 222 distinct formation dates**, including 145 formations in the non-overlapping early and continuous cohorts. It materialized no nonempty or persisted target, market pack, funded or theory account, forward return or MySQL write. Every observer return left the runtime grid `{}`. All **2,898/2,898** daily eligible widths match R96–R99; close-buyable widths match R97–R99. On `2015-01-05`, the eligible and buyable Main-Board widths are **1,426 / 1,360**. The first 61-row D60 ring spans `2014-10-09` through formation close, after loading 62 signal rows from `2014-10-08`; **1,364** eligible names have valid D60 endpoints, giving `U60/X60/E60/E60-buyable = 1,331/216/108/107`.

| Formation pool | Minimum | Median | Maximum |
|---|---:|---:|---:|
| `U40` | 771 | 2,334 | 2,453 |
| `X40` | 14 | 436 | 961 |
| `E40` | 7 | 218 | 481 |
| `E40` close-buyable | 7 | 216 | 467 |
| `U60` | 770 | 2,334 | 2,453 |
| `X60` | 5 | 455 | 967 |
| `E60` | 3 | 228 | 484 |
| `E60` close-buyable | 2 | 222 | 467 |

The independent annual grids correctly use each account's own rolling history. Against the overlapping continuous-window reference, the first 25 daily sessions of the six annual windows contain **52** cohort/date D60 comparisons with different local widths through missing lag endpoints: **165** reference-only `U60` names in total (maximum 8 on one date); those names are all absent from the local D60-valid set. This changes `X60` width in 38 comparisons (maximum 4), and `E60` and buyable `E60` in 28 each (maximum 2). The audit retains these cohort-local counts and each first-formation warmup rather than substituting overlapping continuous-window widths.

Primary seat and capacity diagnostics (ranges are across 235 scheduled formations):

| Pair candidate | Primary tier widths before block (min / median / max) | Fallback formations / seats | Formations with seats changed vs control; mean changed-seat fraction | Mean selected float-cap shift vs control |
|---|---|---:|---:|---:|
| `01` | `[2/44/112, 0/9/66, 5/161/346]` | `4 / 7` | `137/235; 18.5%` | `+CNY 88.5m` |
| `02` | `[2/55/453, 0/157/347]` | `3 / 6` | `233/235; 70.0%` | `+CNY 379.6m` |
| `03` | `[2/45/219, 0/9/221, 0/157/347]` | `4 / 7` | `122/235; 18.4%` | `+CNY 92.4m` |
| `04` | `[2/55/121, 5/161/346]` | `2 / 3` | `230/235; 69.6%` | `+CNY 356.4m` |
| `05` | `[1/57/121, 1/165/346]` | `2 / 3` | `234/235; 71.2%` | `+CNY 424.5m` |

The tier-width ranges in this table are pre-block; exact per-tier buyable ranges and counts by cohort are in the JSON. The mean float-cap shift is candidate selected-seat mean minus its control's, paired by formation. Cold seats match the existing R97/R98/R99 selectors in **2,350** pinned calls, and exact alias `TS100-03C = TS100-02` holds in all **235** calls. Lower/upper W2 endpoints each change primary seat sets in every pair: endpoint divergence is `01 110/81`, `02 153/131`, `03 132/81`, `04 151/121`, and `05 158/156` formations. Static affordability passes **90/90** primary/control cohort-arm cells and **90/90** W2-endpoint cells: each group has **11,274** selected seats, all within one padded 100-share lot per-seat cash (maximum observed padded lot cost CNY **11,485.71** for primary/control and CNY **10,772.37** for endpoints). Pair 05 has three aggregate vacant seats (also three shortage vacancies) across each of its primary, control and W2 variants; other arms have none. No boundary-tie vacancy occurred in the observed close-only formations; both synthetic tie fixtures pass.

## Native O2 and mandatory Gate-2 verification

| Protected component | SHA-256 |
|---|---|
| `src/quant_research_signal_runtime/dynamic_stock_round.py` | `f639f3fdf89f3e7691c7a42174cfc21957f0e2da580b1d3a9f79aa67c2974aba` |
| `src/quant_research_signal_runtime/dynamic_stock_execution.py` | `1494af57f6d463a19e012b76d1556f98d378491e9970b92e6fb1e9fbcb7761a2` |
| `four-lane-rust-3597cc297b69` | `3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039` |

Run Gate 2 through the default Rust generic-order service and require the installed build identity below. Use all nine original periods through 2026-12-07, each independently started from CNY 100,000 cash and zero positions. Keep the existing PreOpenV2 stock policy and R96 execution contract, with 100-share lots, CNY 500 minimum order, 10 bp commission with CNY 5 minimum, historical taxes and transfer fees, rights, ADV and directional opening limits. Ordinary and double cost execute at the next common open with 25 and 50 bp one-way slippage respectively. Delay uses the second common open and 25 bp. Ten arms × three scenarios × nine cohorts give **270 new primary accounts**. Preserve all four passive declarations (`Passive-equal-10`, `Passive-equal-20`, `Passive-liquidity-10`, `Passive-liquidity-20`) and their original schedules, including the ten-session reference roles. Four passive roles × three scenarios × nine cohorts give **108 reused accounts**.

Set `require_passive_reuse=true`. Before funding, require native `verified_passives` admission for all nine R96 origins, binding authenticated receipt and archive, accepted build, identical market and protected program, exact declarations and target streams, all 12 role/scenario bindings per cohort and eight required ledger tables per account. Abort the primary batch if any origin or equality check fails. The nine `passive_references` are reproduced below verbatim from the R96 handoff and in the JSON. The JSON records the inherited origin verification and separates fresh R100 admission. [R96 origin references](../research-644eb1b63d8a472ebd54de47a41e6fa5/gate2-handoff.md#L29) · [Native admission](../../ops/backtest_service/dynamic_etf_round.py#L139)

| Cohort | Run | Trial | Definition SHA-256 | Archive SHA-256 |
| --- | --- | --- | --- | --- |
| cash_start_2020 | 32f36aa4f19049fe948c7db566507548 | R96-cash_start_2020 | 5a7699b87ee00906f8e1bd082b8ff953e97a55d277084a9cf46e6b927dc4a799 | e5c0e84254bfec4349e4c8fbbf9c26e1d97a8a0399a93ec9d105e7db3f1900f3 |
| cash_start_2021 | c69c4ce05b4846779f784780448da883 | R96-cash_start_2021 | 7d09f85fe9e52c6d8c1ded8cf8f86528bbdafdecb7e60b06dfc4a961ecb90205 | b6fa0fb3e7e8401c368498b0f1f6ea6eb72117c183ce596cd6bd9e2a6373a65c |
| cash_start_2022 | ee9aaf267f524d3d9500950c4eb00046 | R96-cash_start_2022 | 93e9663349940e27a903df77c9e48ec8ca470670ae6d6fa58256bdeee4a9c3a4 | b0c739b9050809b0237cce048a1bf3763bff4d7027b7a39800008855c4e71441 |
| cash_start_2023 | 471f47c249044c4795ad91a4eca50cb3 | R96-cash_start_2023 | f0ecf62fee8eb9b30c4ee346902ba9cd76252f2de4fbc17525bb90c40ac143b3 | 6c6c6525ea3344180ca345a7f07af306df68481fe9d5fe679afc9591ea0e1a4e |
| cash_start_2024 | 458dc34950524038b17a5bc778a67329 | R96-cash_start_2024 | 5923cf0f1d573352630c74059fe21ef620fa5e303d04397151bab0c8a58ddc15 | fb275c2b3302a64a32655375b2f4b232cf6461ff1f66476390f5bd001c0bc447 |
| cash_start_2025 | 09632824f3c24d689dc20bc655db003a | R96-cash_start_2025 | 2bf4d7f36826d565ea38707993a76ff5243014b9682feb6d2969ea819de58a8e | de73b08d0d4c9968dce1b491c4907ad4eac043768bccc88b4cd6eea8b98f0745 |
| cash_start_2026 | a1a79dde357c415d9cc953df322f29da | R96-cash_start_2026 | d2bce99f408589ca889dcab2a364998fd454423ec640e02d2073020406abaa70 | 5ba1fa082f9e37ff55d58017fa437631da91014f961a5d43251e06bc46b758d4 |
| continuous_2020 | 423c4a2322fd4b029bb65f1212022f50 | R96-continuous_2020 | d434037beeb98c8918a28ed0de75a6aad755887d88669c438580adff4fa41ff2 | 135800483c9219827b794864f2d99f5843c6b2e237ebdf09c8e2b227abc15bc5 |
| early_2015_2019 | 9b7b95baecba4f2d8bdc24548cc1505b | R96-early_2015_2019 | 7b26bbf33c38ccb997e9fb391ff0569d932b8d9fa3e2409a340da0c2ea4036b5 | 25394f1839600ca687a551e6cc2cc919b0b65aa129de8acdcb619f8056b86a24 |

Require an independent keyed-source verifier before funding. Bind the proposal and audit hashes, frozen period plan, selector and dependency bytes, all four input objects, program identities and installed Rust build. For every formation on all nine cohorts, verify the as-of Main-Board entity of every consumed panel column and its through-`t` values using an independent source join. Check prior-only columns separately and require that they cannot confer eligibility. Authenticate every target key and weight, including the passives. Require exact equality across normal, physical prefixes at every formation, U6 bijective renaming with reversed column order, and U7 synchronized 863-day calendar shift after reversing the transforms. Include U1 future perturbation and a past positive sensitivity control across the five candidates. Carry A1–A7 through the existing boundary, including `prior_results_visible` strictly earlier than the actual UTC freeze and the 42-session `cash_start_2024` native Rust blind ledger check with three step-20 formations and one fee regime. Audit target, order, fill and position tables for zero excluded-board rows. [R99 keyed verifier receipt](../research-42f5b1855fb743cf92b3026089d89c32/identity-verifier.json)

## Root Decisions

1. **Approve the five pre-return formulas and single-axis W2 declarations.** The Option B evaluator requires unrounded ordinary continuous calendar CAGR and session-weighted independent annual result each ≥30%, both continuous stresses ≥25% CAGR without paired direction inversion, and continuous paired ordinary cumulative excess strictly above C3. The annual result weights independent cash-start net returns by verified session count through the common cutoff. Early CAGR must be ≥0%, and both early cumulative net return and CAGR must strictly beat the same-cadence equal-weight comparator. Preserve W2 mean ≥25%, positive paired excess after the largest-formation substitution and the conditional single-stock exclusion when top-stock positive-P&L share exceeds 50%. Keep complete C1–C10, comparisons against deployed `TS63_deployed_family_mix20_20261202` and `t43`, live A+C checks, and all 45 candidate/cohort economic reviews. [Option B contract](../../docs/research-framework/trend-debiased-aggressive-30-spiral-20261208.md)
2. **Confirm U16 lineage and C5/C6.** `TS100-01C` is promoted `TS99-01`, `TS100-02C` is promoted `TS97-02C`, `TS100-03C` is the exact definition alias of `TS100-02`, and `TS100-04C` and `TS100-05C` are strict-core capacity and horizon variants. Confirm promoted and exact-alias identities on targets and ledgers, then cluster other aligned target-weight correlations `>0.98`. Inherit **C5 effective N ≥353, unverified**, including DSR, PBO and SPA gaps, and freeze **C6=0** with no date- or security-specific patches. The read-only central handoff confirmed `next_round=100`, zero pending trials and no lease. The bounded search and R99 archive confirm incomplete historical coverage. [R99 final diagnostics](../research-42f5b1855fb743cf92b3026089d89c32/diagnostics.json) · [U16 policy](../../docs/research-framework/anti-lookahead-governance-requirements.md#L123)
3. **Require four-world verification and fail-closed O2 admission before authorizing the 270-account primary batch.** Decide separately whether to authorize triggered W2, LOO and concentration supplements beyond that primary batch. Keep their economic checks unresolved until native ledgers verify them. The early and current windows both remain development history, and prospective and live qualification retain their separate rules.
