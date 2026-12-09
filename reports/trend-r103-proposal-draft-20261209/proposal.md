# R103 Main-Board-only Gate-1 proposal

**Root review draft · base `main@cba07759e6bf6a01bafd4c910899ca481c004a21` · Option B (continuous calendar CAGR target ≥30%).** This document proposes five frozen candidate/control pairs and reports a close-only formation audit. R103 has no return evidence here and receives no Gate-2 execution authority until Root's decisions below. [Feature and coverage audit](feature-audit.json)

## Scope, prior evidence and historical lineage

R102 identified three relevant design paths. `TS102-01`, volume contraction alone (`C5/C20≤Q.25(E40)`), returned +27.20% continuous calendar CAGR, but did not pass Option B: its session-weighted independent annual return was 16.49%, double-cost CAGR 20.34%, delayed CAGR 22.18%, and the exposure remains development history. It returned +6.8% in 2024 and +65.2% in 2025 while `TS99-01`'s independent annual starts were −8.34% and +42.35%; in 2026 their returns were −24.45% and −43.38%, respectively. Across the seven annual starts their Pearson correlation is **+0.757**, so some years show offsetting outcomes but the series are not broadly anti-correlated. The return figures motivate orthogonal formation questions; they are not evidence for the R103 candidates.

R102's sequential pullback/contraction intersections returned +18.87% and +19.30% CAGR and narrowed the median `E40` pool from about 54 to about 22 names. R103-01 uses a union and R103-02 partitions seats to test ways to retain the two signal branches without imposing that intersection. R102's all-Main-Board positive-trend breadth admitted large-cap contamination; R103-04 changes only the breadth denominator to the small-cap pool. R103-03 transplants the R99 smooth-path preference onto contraction, while R103-05 tests a separate price-volatility contraction feature.

All quoted periods end 2026-12-07 and have already been exposed. They are development evidence, not a new holdout or future confirmation. R103 would test **related variants/reopenings** within the established small-cap positive-trend, pullback, contraction and breadth family. R99's `TS99-04` used a 20-day path-concentration preference inside a median-pullback pool; R101-02 explored positive-trend breadth scaling; R101-04 and R102-01 explored turnover contraction. Bounded central searches returned related turnover-confirmation history (`T42-05`) and prior pullback/crowding-exit cases (`T42-01`, `T42-06`), without proving an exact duplicate or family novelty. Price-based realized-volatility contraction had no exact hit in the bounded searches, but it is related to contraction and **is not asserted to be historically novel**. The legacy scan searched 40 of 42 eligible documents and the pre-R89 corpus is incomplete. See [T42-01](../second-pass-v1/items/T42-01.md), [T42-05](../second-pass-v1/items/T42-05.md), [T42-06](../second-pass-v1/items/T42-06.md), [R99](../research-42f5b1855fb743cf92b3026089d89c32/gate2-handoff.md), [R101](../research-86fa0555a75a4cf4819e7d1ef9740c7b/gate2-handoff.md), and [R102](../research-719aa7013ca248c19aeab476eb9ef2aa/gate2-handoff.md).

The current handoff confirms `next_round=103`, `pending_trials={}`, and `lease=null`. Freeze **C5 >= 371 (unverified)** and **C6 = 0**; the current effective-N lower bound is not verified and is not reset. The central history/search scope and query results are summarized in the audit JSON.

## Frozen Main-Board universe, shared core and timing

Use `boards: ["main"]` at the native formation entry, before eligibility, thresholds, features or comparisons. Retain all **3,407 reconciled Main-Board entities**, including historical delistings; exclude STAR `688*`/`689*` and ChiNext `300*`/`301*` (`0` projected hits). Keep the existing R96 source, company-action/halt rulings, ST/status rules, 100-session listing maturity, and Main-Board-only liquidity reconstruction. Do not select a full-market pool and filter boards afterwards. The four frozen input objects are byte- and SHA-checked in [feature-audit.json](feature-audit.json).

For close `t`, let `P` be the existing adjusted price, `V=circ_mv[t]` be finite and positive, `T` be the median of the last 20 positive finite turnover-rate observations, and `D40=ln(P[t]/P[t−40])`. On eligible Main-Board names with finite `V`, `T`, and `D40`, define:

- `U40` as that valid eligible universe;
- `S40={i∈U40: V_i≤Q.40(V|U40)}`;
- `X40={i∈S40: D40_i>0}`;
- `E40={i∈X40: T_i≤Q.50(T|X40)}`.

For every quantile below, use the linear quantile over finite members of the stated formation-close pool, before applying the same-day close buy-block. Define `R10=ln(P[t]/P[t−10])`, `R5=ln(P[t]/P[t−5])`, and `C5/C20=median(last five positive finite turnover-rate observations)/T`, retaining finite positive ratios. The 20-session path concentration is `q=max(|r_j|)/Σ|r_j|` for the 20 adjacent log returns formed from 21 finite positive adjusted closes; require positive finite denominator. Define `vol5=std(r[t−4..t], ddof=0)` from five adjacent log returns on six valid positive closes and `vol20=std(r[t−19..t], ddof=0)` from 20 adjacent log returns on 21 valid positive closes. `VC=vol5/vol20` requires finite `vol5≥0` and `vol20>0`.

For every role, lock **`step=20`, `lookback=60` (61 chronological rows `[t−60..t]`), `listing_sessions=100`, `prior_basis="previous_target"`, and `changes_only=true`**. Start each cohort with no prior seats. Form on cohort-relative offsets `0, 20, 40, …` before the terminal session. Select only close-buyable names. In ascending-`V` order use `rank(method="max")`; a boundary tie leaves the tied boundary seats vacant without a ticker tie-break. For a fixed `K`, each occupied seat has `1/K` weight and vacant weight remains cash. Pair 04 activates an integer number of the original five `1/5` seats. Pair 02 holds six fixed `1/6` seats (CNY 16,666.67 cash budget per seat). No selector may refer to a security identifier, calendar date, return outcome, or runtime account state.

## Five frozen candidate/control pairs and one-axis W2

The candidate and control selector names below are ten distinct registration identities. Each direct control has its own function identity; W2 parameters apply only to the named candidate. Quantile/cutoff values shown as primary are frozen for comparison. W2 endpoints change one axis only.

| Role | Declared selector function (Gate-2 registration name) |
|---|---|
| TS103-01 | `quant_research_signals.dynamic_stock_r103.r103_01_dual_cooling_union` |
| TS103-01C | `quant_research_signals.dynamic_stock_r103.r103_01c_ts97_02c` |
| TS103-02 | `quant_research_signals.dynamic_stock_r103.r103_02_split_seat_ensemble` |
| TS103-02C | `quant_research_signals.dynamic_stock_r103.r103_02c_pullback_six` |
| TS103-03 | `quant_research_signals.dynamic_stock_r103.r103_03_contraction_smooth_path` |
| TS103-03C | `quant_research_signals.dynamic_stock_r103.r103_03c_contraction_half` |
| TS103-04 | `quant_research_signals.dynamic_stock_r103.r103_04_small_pool_breadth` |
| TS103-04C | `quant_research_signals.dynamic_stock_r103.r103_04c_ts99_01` |
| TS103-05 | `quant_research_signals.dynamic_stock_r103.r103_05_realized_volatility_contraction` |
| TS103-05C | `quant_research_signals.dynamic_stock_r103.r103_05c_ts97_02c` |

These are proposed identities, not an implementation or live registration. They are recorded as “declared for Gate-2 registration” in the audit JSON.

| Pair | K & mechanism | Candidate rule | Direct control | Single-axis W2 (lower / primary / upper) |
|---|---|---|---|---|
| `TS103-01 / TS103-01C` | `K=5` — dual-cooling union | In `E40`, define `E_union={i: finite R10_i≤Q.15(R10|E40) OR finite positive (C5/C20)_i≤Q.15(C5/C20|E40)}`. Prioritize buyable `E_union`, then remaining buyable `E40`; rank each tier by ascending `V`. The union retains either engine's names rather than shrinking the pool by intersection. | Promoted `TS97-02C`: buyable `E40` ascending `V`. | `tail_q=0.12 / 0.15 / 0.18`; use the same `tail_q` in both OR branches. |
| `TS103-02 / TS103-02C` | `K=6` — split-seat dual engine | Allocate three seats to the smallest-`V` buyable `Epb={R10≤Q.25(R10|E40)}`; then three to the smallest-`V` buyable `Ecv\chosen`, where `Ecv={C5/C20≤Q.25(C5/C20|E40)}`. On headcount shortage only, release seats in this deterministic order: remaining buyable `Epb\chosen`, remaining buyable `Ecv\chosen`, remaining buyable `E40\chosen`. A rank-boundary tie stays vacant; it does not release seats. | `K=6` pure `Epb`-then-remaining-`E40`, matching `recent_pullback(slots=6,pullback_q=.25)`. | `pb_seats=2 / 3 / 4`; `cv_seats=6−pb_seats`; both quantiles and the control remain fixed. |
| `TS103-03 / TS103-03C` | `K=5` — volume dry-up × smooth path | Let `Ecv50={i∈E40: finite positive C5/C20_i≤Q.50(C5/C20|E40)}`. Prioritize buyable `Ecv50∩{q≤0.20}`, then remaining buyable `Ecv50`, then buyable `E40\Ecv50`; ascending `V` within tiers. | Buyable `Ecv50`, then remaining buyable `E40`, ascending `V`. | `path_cutoff=0.18 / 0.20 / 0.22`; `contraction_q=0.50` fixed. |
| `TS103-04 / TS103-04C` | `Kmax=5` — small-pool breadth scaling | Apply the `TS99-01` priority (`Epb`, then remaining `E40`) and set `B_small=|X40|/|S40|`, `K_t=floor(5×min(1,B_small/B_s*))`. If `S40` is empty, or `|U40|<0.90×eligible_count`, set `K_t=0`. Keep each occupied seat at `1/5`; excess cash stays uninvested. Freeze `B_s*=0.35` from the pre-return close-only exposure calibration: 83.66% mean gross target exposure, within the requested 80–88% range. | Promoted `TS99-01`, fixed `K=5`, same `Epb`-then-`E40` priority. | `B_s*=0.25 / 0.35 / 0.45`; `pullback_q=0.25` fixed. |
| `TS103-05 / TS103-05C` | `K=5` — realized-volatility contraction | Inside `E40`, prioritize buyable names with `VC≤Q.25(VC|E40)`, then remaining buyable `E40`; ascending `V`. | Promoted `TS97-02C`: buyable `E40` ascending `V`. | `vol_q=0.20 / 0.25 / 0.30`. |

| Pair | Hypothesis and falsifier |
|---|---|
| 01 | A non-shrinking union may preserve small-cap breadth while giving priority to either independently observed cooling signal. Falsified if it does not add paired value over strict `E40`, if the OR pool does not retain adequate breadth, or if the increment is not robust to its single-axis neighborhood, costs, delay and formation sensitivity. Related reopening of R102's disjoint signal branches. |
| 02 | Fixed partitioned seats may capture complementary price-pullback and volume-contraction names without forcing their intersection. Falsified if seat allocation adds no paired value over a six-seat pullback control, if repeated/fallback slots erase the difference, or if small changes in the allocation reverse the result. Related variant, not an independence claim. |
| 03 | Smooth price progression may distinguish orderly low-volume contraction from abrupt one-day moves within the broader median-contraction pool. Falsified by no increment over the exact contraction-only control or unstable path-cutoff results. Inherits the path-concentration idea tested by R99-04. |
| 04 | Breadth among small positive-trend names may better track the tested strategy's own opportunity set than whole-board breadth. Falsified if exposure reduction costs exceed losses avoided, if the small-pool denominator is unstable, or if the direct-pair and one-axis exposure neighborhood fail. Reopens R101-02 with the denominator changed to `S40`. |
| 05 | Falling realized price volatility may indicate consolidation inside the existing positive-trend, low-turnover pool independently of turnover-rate contraction. Falsified if it does not exceed strict `E40`, if the cross-sectional cutoff is unstable, or if cost, delay or sensitivity checks erase the increment. Searches found no exact historical hit in the bounded corpus; lineage remains unknown/related. |

## Close-only coverage, divergence and affordability findings

The audit called native `prepare_cohort` for all nine frozen calendars with `boards=["main"]`, `output=None`, `theory=None`, one private in-memory observer that returned an empty seat list, and the native runtime's empty grids. It evaluated the declared rules against each 61-row close window in memory. **No account, theory account, return, market pack, backtest, forward calculation, MySQL write, or Git commit was created.** The observer's cold-seat lists are diagnostic only. `program_identity()` source references and the installed default Rust build are SHA-checked before and after. See the audit for exact per-cohort coverage, formed-seat digests, environment and timing.

| Audit item | Close-only result |
|---|---|
| Main-board universe | 3,407 entities; excluded-prefix hits 0 |
| Cohort coverage | 9 cohorts, 4,577 cohort sessions, 2,898 distinct sessions and 235 scheduled formations (222 distinct formation dates) |
| Daily Main-Board eligible / close-buyable widths | Reconciled against R100 on 2,898/2,898 dates; 0 mismatches for either width |
| R103-01 `E_union` width before buy-block | **2 / 55 / 127** (min / median / max); buyable union width 2 / 54 / 126 |
| Candidate/control cold-seat differences | 01: 234; 02: 230; 03: 131; 04: 74; 05: 234 out of 235 formations |
| Candidate/lower-W2 differences | 01: 141; 02: 134; 03: 109; 04: 63; 05: 151 out of 235 |
| Candidate/upper-W2 differences | 01: 123; 02: 150; 03: 81; 04: 74; 05: 141 out of 235 |
| Promoted-control cold-seat equality | `TS103-01C = TS103-05C = TS97-02C` and `TS103-04C = TS99-01`: 235/235 formations each, zero differences |
| Static one-lot affordability | 180/180 cohort-role cells, **23,860/23,860** selected candidate/control/W2 lots within per-seat CNY budget; no unpriced lots. **3,308** raw single-lot observations are below the CNY 500 minimum order. The screen separately prices enough whole lots to reach the floor within the same budget, but it is not an opening-fill or order-ledger audit. |

For R103-02, true nominal headcount shortages occurred on **3/235 formations at each** `pb_seats=2`, `3`, and `4` setting; only those shortages entered the frozen `Epb → Ecv → E40` backfill. The synthetic tie checks confirm a rank-boundary tie stays vacant and does not release quota, fallback backfills genuine shortage, and reversed column order preserves selected identities.

`B_small` over the 234 formations with the required valid coverage has min/median/max **3.09% / 48.96% / 100.00%**. One early formation, **2015-07-30** (`U40=771` of `870` eligible; 88.62%), failed the predeclared 90%-of-eligible coverage rule and therefore received `K_t=0`. At `B_s*=0.35`, R103-04 mean target exposure is **83.66%**; seat counts are 0:10, 1:12, 2:13, 3:16, 4:23, 5:161. Its W2 exposures are 89.87% (`0.25`) and 77.11% (`0.45`).

The `cash_start_2024` 42-session blind-span census covers 2024-01-02 through 2024-03-07 and has three formations (2024-01-02, 2024-01-30, 2024-03-06). `B_small` was 55.84%, 6.03% and 6.94%, respectively. R103-04 and its lower/upper endpoints emitted **5/0/0**, **5/1/1**, and **5/0/0** cold seats, respectively; fixed-five control emitted 5/5/5. All five candidate/control and W2 arms changed seat sets within the blind span. This is a close-only activity census, **not** the native Rust blind-ledger verification.

For the six-seat arm, CNY 100,000 / 6 gives a **CNY 16,666.67 per-seat budget**. The largest 100-share lot with the audit's 50 bp close-price pad and commission/transfer-fee buffers is **CNY 8,018.86** in the K=6 arms, below that budget. Across K=5 roles, the maximum is CNY 9,395.08 against CNY 20,000 per seat. The audit independently evaluates every selected one-lot screen, including controls and W2 endpoints; it does not treat this sizing screen as proof of an executable opening order.

## Inputs, passive reuse, capital and Gate-2 boundary

The four existing frozen objects are reused by reference with original bytes and SHA-256 in the audit: `stock-source.zip`, company-action adjudications, halt adjudications, and SSE face values. The protected identities remain `dynamic_stock_round.py` SHA-256 `f639f3fdf89f3e7691c7a42174cfc21957f0e2da580b1d3a9f79aa67c2974aba` and `dynamic_stock_execution.py` SHA-256 `1494af57f6d463a19e012b76d1556f98d378491e9970b92e6fb1e9fbcb7761a2`. Default installed Rust release/build remains `four-lane-rust-3597cc297b69` / `3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039`. No changes to protected identity files or the installation were made.

Preserve the four original R96 passive declarations and require O2 reuse:

| Passive role | Lookback | Signal | Slots | Step | Limit-up screen |
|---|---:|---|---:|---:|---|
| `Passive-equal-10` | 20 | equal | 5,482 | 10 | yes |
| `Passive-equal-20` | 20 | equal | 5,482 | 20 | yes |
| `Passive-liquidity-10` | 20 | liquidity | 20 | 10 | yes |
| `Passive-liquidity-20` | 20 | liquidity | 20 | 20 | yes |

The Gate-2 primary scope is **270 new accounts** (five candidate/control pairs × nine cohorts × ordinary, 2×-cost and +1-session delay) plus **108 reused R96 passives**, with **zero fresh passive accounts**. No CNY100,000 accounts were created in this Gate-1 work. The `passive_references` table below is copied verbatim from the R96 handoff; the audit JSON contains the same nine source rows. Before handing off, a scratch verifier compared every Markdown row against both sources, including all 18 complete 64-character definition/archive SHA-256 values.

| Cohort | Run | Trial | Definition SHA-256 | Archive SHA-256 |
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

For an approved Gate-2 account plan, retain the existing CNY100,000 independently cash-started cohort contracts, 100-share Main-Board lots, CNY500 minimum order, 10 bp commission with CNY5 minimum, historical stamp/transfer fees, PreOpenV2 and default Rust execution model. Preserve the matched cohort windows, 25 bp ordinary / 50 bp double-cost one-way slippage and the additional one-session delay definition. Gate-1 close-price checks do not certify opening affordability, fills, financial-account identities, A1–A7, U1/U4/U6/U7, native blind-ledger equality, or Option B outcomes.

Option B remains the existing contract: continuous ordinary calendar CAGR and session-weighted independent annual return each ≥30%; double-cost and +1-session-delay continuous CAGR each ≥25% without direction inversion against the direct control; ordinary paired net excess strictly above C3; early CAGR ≥0 and early cumulative net return and CAGR strictly above the same-cadence equal-weight comparator; and, if W2 is funded, W2 mean CAGR ≥25% with positive paired excess after largest-formation substitution. Require complete C1–C10 and DSR/CSCV PBO/SPA reporting, live A+C comparison against `TS63_deployed_family_mix20_20261202` and `t43`, and all 45 candidate/cohort economic reviews. If a single stock exceeds 50% of positive P&L, run the contractually required exclusion check. R103 Gate-1 does not establish qualification, deployment or prospective confirmation. All results from these windows remain exposed development evidence.

## Root decisions — pending

1. **Approve or revise** the five close-time definitions, their direct controls, and the one-axis W2 endpoints. In particular, approve `B_s*=0.35` based on the close-only exposure calibration and the fixed-six-seat comparison budget.
2. **Confirm lineage and candidate accounting.** The proposed labels are variants/reopenings within the existing signal family; R103-05's exact historical lineage remains unknown despite a bounded no-hit search. Registration identity count is ten, not a claim of ten independent mechanisms.
3. **Authorize the Gate-2 scope** of 270 new primary accounts with exact O2 reuse of all 108 R96 passives, `require_passive_reuse=true`, fail-closed receipt/archive, source/market and identity checks, unchanged protected identities/build, and the frozen Main-only universe. Decide whether contract-triggered W2, LOO or concentration supplements may be funded or need a separate scope ruling; this close-only draft funds none.
4. **Confirm the current governance carry-forward** (`C5 >= 371 (unverified)`, `C6=0`) and central handoff state (`next_round=103`, no pending trials, no lease). Execute the actual A7 freeze only in the approved registered Gate-2 process.
