# R102 Main-Board-only Gate-1 proposal

**Draft for Root sign-off · `main@0812d08f9d0710493118c00089883ea83c89501e` · Option B ≥30% CAGR.** This is a pre-return proposal with a close-only feature and coverage audit. It contains no return evidence and authorizes no Gate-2 work. [Feature and coverage audit](feature-audit.json)

## R101 evidence and bounded history

R101 did not produce a qualifying candidate. Its strongest continuous ordinary candidate, `TS101-02`, returned **15.484% calendar CAGR**, **6.202%** session-weighted independent annual return, and **4.652%** early CAGR; its five main candidates all lost their direct paired comparisons. A predeclared W2 endpoint for `TS101-04` showed **27.20% continuous CAGR** at `C5/C20 ≤ Q.25`, motivating a clean test of contraction alone and its combination with the established R10 pullback. R101 also showed that breadth scaling at `B*=0.65` cut exposure too far for the proposed tail-risk role; R102 tests the predeclared lower saturation point `0.35`. These are exposed development windows ending 2026-12-07. [R101 handoff](../research-86fa0555a75a4cf4819e7d1ef9740c7b/gate2-handoff.md) · [R101 proposal](../trend-r101-proposal-draft-20261209/proposal.md)

Bounded central searches found related turnover confirmation (`T42-05`) and related confirmation/crowding-exit work (`T42-01`, `T42-06`), with no exact current continuous-trial match in the returned results. The legacy corpus is incomplete, so these searches do not establish novelty. All five R102 designs are treated as related variants or reopenings in the existing stock trend/pullback family. [T42-01](../second-pass-v1/items/T42-01.md) · [T42-05](../second-pass-v1/items/T42-05.md) · [T42-06](../second-pass-v1/items/T42-06.md)

Carry forward **C5 effective-N ≥366, unverified**, and freeze **C6=0**. The R101 handoff records incomplete pre-R89 history; no search-count reset is proposed. Current central handoff state is `next_round=102`, `pending_trials={}`, `lease=null`.

## Frozen universe, inputs and common selector rules

Apply `boards: ["main"]` before membership, liquidity thresholds, features and all same-pool comparisons. The projected universe contains **3,407 stable Main-Board entities**, including historical delistings; excluded STAR `688*`/`689*` and ChiNext `300*`/`301*` hits are zero. Retain the R96 listing/delisting, 100-session maturity, ST/status, corporate-action and halt handling. Main-Board eligibility requires at least 18 positive amounts in 20 finite sessions and the existing threshold `max(CNY 20m, Q.20 of the pre-threshold Main-Board cross-section of 20-session median amounts)`. See the [R96 scope contract](../trend-r96-proposal-draft-20261209/proposal.md).

| Frozen input | Bytes | SHA-256 |
|---|---:|---|
| `stock-source.zip` | 1,469,941,968 | `2cc6eb64fef6e5990c81ed652fcb07ada05ece163bd42aff78fcd0f6f5de1fb3` |
| Action adjudications | 312,449 | `c52f60529038837a0d46d65555e64a846a97382c4e90c48676612135bb21b0f8` |
| Halt adjudications | 119,452 | `e8bc7c829e7711600b9073d67a6745dac71bb5254ca81ce0c31d52b3b895b359` |
| SSE face values | 1,320,884 | `4ec6cd3e62eb0800e38901d6d2acd3f5b61a4415960c43d1bbed0daf982fe414` |

At formation close `t`, `P` is the existing adjusted-price panel, `V=circ_mv[t]` must be finite and positive, and `T` is the strict median of the last 20 positive finite turnover-rate observations through `t`. For all five pairs, define `D40=ln(P[t]/P[t−40])`, `U40` as eligible entities with valid `V`, `T`, and `D40`, `X40={i∈U40: V_i≤Q.40(V|U40), D40_i>0}`, and `E40={i∈X40: T_i≤Q.50(T|X40)}`. `R10=ln(P[t]/P[t−10])`, `R5=ln(P[t]/P[t−5])`, and `C5/C20` is the ratio of the strict median of five positive finite turnover observations to `T`. Pullback and contraction quantiles are calculated on finite members of `E40`, before the close buy-block screen.

All roles use **`K=5`, `step=20`, `lookback=60` (61 chronological rows `[t−60..t]`), `listing_sessions=100`, `prior_basis="previous_target"`, and `changes_only=true`**, with a fresh empty prior for each cohort. Form at cohort-relative offsets `0, 20, 40, …` before the terminal session. Every formation is a strict reselection; no role retains seats or branches on a security or date. Within disjoint priority tiers, rank ascending `V` with `rank(method="max")`. A higher tier releases capacity only when its buyable headcount is short; a value tie at the seat boundary leaves those seats vacant without a code-based tie-break. Each occupied seat has weight `1/5`; vacant weight remains cash. The close buy-block mask applies to seat eligibility after feature quantiles are formed. Missing preference features remain in the applicable nonpreferred fallback tier.

## Five paired hypotheses and single-axis W2 endpoints

| Pair | Candidate and direct control | Single-axis W2 lower / primary / upper |
|---|---|---|
| `TS102-01 / TS102-01C` | Candidate prioritizes buyable `E40` names with `C5/C20≤Q.25(E40)`, then remaining buyable `E40`, ranking by ascending `V`. Control is the strict `E40` selector `TS97-02C`. | `contraction_q = 0.20 / 0.25 / 0.30` |
| `TS102-02 / TS102-02C` | Candidate prioritizes `Epb={R10≤Q.25(E40)}` names with `C5/C20≤Q_c(E40)`, then remaining `Epb`, then the rest of buyable `E40`. Control is the promoted `TS99-01` selector: `Epb`, then remaining `E40`. | `contraction_q = 0.40 / 0.50 / 0.60` |
| `TS102-03 / TS102-03C` | Candidate prioritizes `Ecv={C5/C20≤Q.25(E40)}` names with `R10≤Q.50(E40)`, then remaining `Ecv`, then the rest of buyable `E40`. Control is the exact `TS102-01` selector. | `pullback_q = 0.40 / 0.50 / 0.60` |
| `TS102-04 / TS102-04C` | Candidate retains the `Epb`-then-remaining-`E40` priority and scales active seats from Main-Board positive-trend breadth: `B_t=count(eligible ∩ valid D40 ∩ {D40>0})/count(eligible)` and `K_t=floor(5×min(1,B_t/B*))`. Set `K_t=0` if eligible is empty or valid-`D40` coverage is below 90%. Control is promoted `TS99-01` at fixed `K=5`. | `breadth_saturation B* = 0.25 / 0.35 / 0.45` |
| `TS102-05 / TS102-05C` | Candidate prioritizes buyable `E40` names with `R5≤Q.25(E40)`, then remaining buyable `E40`. Control is the strict `E40` selector `TS97-02C`. | `pullback_q = 0.20 / 0.25 / 0.30` |

Each primary and control has its own distinct function name; the five controls are not parameterized by candidate W2 values. W2 endpoints vary only the named candidate parameter and leave the control fixed. The proposal registers ten distinct function identities; source bytes and selector hashes are to be frozen only after Gate-1 approval.

| Pair | Economic hypothesis and falsifier |
|---|---|
| 01 | A very low recent-to-baseline turnover ratio may identify a quiet pause within the positive-trend, small-cap pool. The increment fails if it does not exceed C3 against the strict E40 control, or disappears under costs, delay, or leave-one-formation checks. It reopens R101-04’s contraction observation. |
| 02 | Deep price pullback followed by low recent turnover may distinguish quiet pullbacks from equally deep but active declines. It fails if the contraction ordering adds no robust value over `TS99-01`, or if the apparent increment is only a threshold effect. |
| 03 | Within low-turnover names, a moderate/deep price pullback may add value to contraction alone. It fails if the candidate does not survive the direct `TS102-01` comparison and its single-axis neighborhood, or if high overlap shows no distinct behavior. |
| 04 | A lower breadth saturation point may preserve full exposure in ordinary markets while reducing exposure only in the weak-breadth tail. It fails if cash drag dominates, the seat rule is unstable around `B*`, or the direct-pair increment/stress gates fail. This is a reopening of R101’s breadth-scaled exposure variant, not a new independent mechanism claim. |
| 05 | Five-session weakness may capture a short pullback reversal on the lower-turnover 20-session formation cadence. It fails if the preferred tier loses to strict E40 under paired returns, costs, delay or the one-axis W2 neighborhood. |

These are five distinct predeclared candidate formulas, but all remain related to prior stock trend, pullback, turnover and breadth work. Root should classify U16 lineage using exact targets and aligned target-weight correlations after registration; separate function names do not establish independent mechanisms.

## Close-only feature and coverage audit

The audit verified each frozen object by byte count and SHA-256, then called the native `prepare_cohort` for all nine R96 periods with `boards=["main"]`, `output=None`, and `theory=None`. The in-memory observer received 61-row close panels and returned empty seat lists; every native grid remained `{}`. Candidate, control and W2 cold seats were diagnostics only. No funded or theory account, market pack, forward return, MySQL write or Git commit was created. The protected runtime identities are `dynamic_stock_round.py` (`f639f3fdf89f3e7691c7a42174cfc21957f0e2da580b1d3a9f79aa67c2974aba`) and `dynamic_stock_execution.py` (`1494af57f6d463a19e012b76d1556f98d378491e9970b92e6fb1e9fbcb7761a2`); the installed Rust release/build remains `four-lane-rust-3597cc297b69` / `3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039`.

The nine periods contain **4,577 cohort sessions**, **2,898 distinct sessions**, **235 scheduled cohort formations** on **222 dates**, and **4,700 role evaluations**. Daily Main-Board eligible and close-buyable widths match the R100 row-level audit on **2,898/2,898 dates** with zero mismatches; the aggregate min/median/max also matches R101. Across the daily calendar, eligible width is **791 / 2,170.5 / 2,454** and close-buyable width is **25 / 2,134 / 2,445** (min/median/max). The nonoverlapping early and continuous grids contribute 145 formations. Full cohort details, feature coverage and byte references are in the [audit JSON](feature-audit.json).

| Pair | Candidate vs control seats differ | Candidate vs W2 lower / upper differ | Candidate mean gross exposure | Candidate selected lots affordable |
|---|---:|---:|---:|---:|
| 01 | 232 / 235 | 166 / 140 | 100.0% | 1,175 / 1,175 |
| 02 | 160 / 235 | 108 / 91 | 100.0% | 1,175 / 1,175 |
| 03 | 146 / 235 | 121 / 75 | 100.0% | 1,175 / 1,175 |
| 04 | 67 / 235 | 60 / 90 | 87.7% | 1,030 / 1,030 |
| 05 | 232 / 235 | 168 / 139 | 100.0% | 1,175 / 1,175 |

Candidate/control seat sets differ on at least **67/235** formations, and each candidate differs from both W2 endpoints on at least **60/235** formations. All endpoints therefore have nonzero cold-seat divergence. For all roles, median `E40` coverage is **218** names (range **7–481**); finite `R10`, `R5`, and positive finite `C5/C20` coverage each have median 218 (range 7–481). The candidate/control primary set passes static affordability at **11,605/11,605** selected lots; W2 endpoints pass at **11,431/11,431**. All 180 cohort-role cells pass, with zero unpriced lots and maximum padded lot cost **CNY 9,717.95** against CNY 20,000 per seat. This is a close-price feasibility screen, not an opening-fill, cash, ADV or executable affordability result.

`TS102-04` has active-seat counts of **0: 4, 1: 7, 2: 9, 3: 23, 4: 24, 5: 168** across 235 formations, for **87.66%** mean gross exposure; its fixed-five control is 100%, and the lower/upper W2 exposures are **93.45% / 79.40%**. Mean eligible-universe breadth is **50.10%**; valid-`D40` coverage equals the eligible denominator throughout the observed range (870–2,453; median 2,338). In the 42-session `cash_start_2024` blind-span census, the three formations on 2024-01-02 / 2024-01-30 / 2024-03-06 produce **5/1/3 seats** for `TS102-04`, **5/5/5** for its control, **5/2/5** for W2 lower and **4/1/2** for W2 upper. This is close-only activity, not the native Rust blind-ledger check.

Promoted-control exact checks pass across all 235 cohort formations: `TS102-01C` and `TS102-05C` each match `TS97-02C`; `TS102-02C` and `TS102-04C` each match `TS99-01`; `TS102-03C` matches `TS102-01`. The corresponding paired aliases also match each other at all 235 formations. This restores the common `lookback=60` window and avoids R101’s early-window warmup discrepancy.

## Main-Board passive reuse and Gate-2 scope

Preserve all four R96 passive declarations and require native verified O2 reuse. Their original declaration parameters remain unchanged:

| Passive declaration | Lookback | Signal | Slots | Step | Limit-up screen |
|---|---:|---|---:|---:|---|
| `Passive-equal-10` | 20 | equal | 5,482 | 10 | yes |
| `Passive-equal-20` | 20 | equal | 5,482 | 20 | yes |
| `Passive-liquidity-10` | 20 | liquidity | 20 | 10 | yes |
| `Passive-liquidity-20` | 20 | liquidity | 20 | 20 | yes |

The nine R96 origin references are retained verbatim from the R96 handoff:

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

The primary scope is **270 new accounts**: five candidates plus five direct controls × three scenarios × nine cohorts. Reuse **108 R96 passive accounts** and create **zero fresh passive accounts**. Fail closed if `require_passive_reuse=true` admission, receipt/archive verification, build/program identity, source/market identity, exact declarations, target streams or required ledger-table checks fail. The two W2 endpoints per candidate are close-only in this proposal; any W2-funded supplement requires an explicit scope decision.

Each new cohort starts independently with CNY 100,000 cash and no positions. Carry the R96 100-share Main-Board lot and CNY 500 minimum-order rules, 10 bp commission (CNY 5 minimum), historical tax and transfer-fee schedule, corporate actions, ADV and directional opening limits. Ordinary and double-cost cases use next-common-open execution with 25 / 50 bp one-way slippage; the +1-session delay case uses the second common open with 25 bp. Use the protected default Rust generic-order build identified above.

Before any Gate-2 account work, freeze selector source bytes and bind source/data SHA, proposal/audit SHA, cohort plan, board scope, protected program identity, build and A7 `prior_results_visible`. Gate-2 formation checks should cover per-column as-of membership, full formation physical prefixes, U1 future perturbation with past positive sensitivity, U6 bijective rename/reversed columns, U7 synchronized calendar shift, target keys/weights, and zero excluded-board rows through targets, orders, fills and positions. Run the 42-session `cash_start_2024` native Rust blind-ledger check for candidates and controls, then perform required economic review and closeout.

Any later result is judged under Option B: continuous ordinary calendar CAGR and session-weighted independent annual return each ≥30%; double-cost and +1-session-delay continuous CAGR each ≥25% with no direction inversion against direct controls; ordinary paired net excess strictly above C3; early CAGR ≥0% and early cumulative net return and CAGR strictly above the same-cadence equal-weight comparator; and, if W2 is funded, W2 mean ≥25% with positive paired excess after largest-formation substitution. Complete C1–C10, DSR/CSCV PBO/SPA, live A+C comparison against `TS63_deployed_family_mix20_20261202` and `t43`, and all 45 candidate/cohort economic reviews. If a single stock exceeds 50% of positive P&L, run the contractually required exclusion check. All sample windows through 2026-12-07 are exposed development history; this proposal confers no deployment or prospective qualification.

## Root decisions — pending

1. **Approve or revise the five pre-return formulas, direct controls and single-axis W2 endpoints.** The audit establishes coverage, nonzero cold-seat divergence and static lot feasibility only; it contains no return evidence.
2. **Decide U16 lineage and effective candidate counting.** Confirm the promoted exact matches and candidate/control target correlations after registered formation. Preserve **C5 ≥366, unverified**, and **C6=0**; treat the five designs as related variants/reopenings unless the lineage evidence supports a narrower classification.
3. **Authorize or reject the Gate-2 primary scope.** If approved, cap it at **270 new accounts plus 108 reused R96 passives**, require fail-closed O2 admission, and use the protected default Rust build. Confirm that funded W2, LOO or concentration supplements require a separate scope decision.
