# R99 Main-Board-only Gate-1 proposal

**For Root sign-off · `main@a9baa6289` · Option B ≥30% CAGR.** Five fixed candidate/control pairs test pullback depth, formation speed, peak drawdown, path shape and position concentration inside the same quiet-small core. The funding ceiling is **270 new accounts**, with **108 R96 Main-Board passive accounts** carried by native O2 and `require_passive_reuse=true`. Gate 1 produced close-only evidence and zero funded or theoretical accounts. [Feature audit](feature-audit.json)

## Evidence carried forward

`TS98-04` is the strongest continuous result in R98 and beat its strict K5 control in both historical windows. In 2020–2026 it earned **+191.85% net (+16.72% CAGR)** versus **+136.94%** for `TS97-02C` (+54.91 pp). Gross P&L was CNY 310,432, friction was CNY 118,584 and annual two-sided turnover was 22.38×. Double-cost return was **+97.00% (+10.28% CAGR)** and delay return **+115.08% (+11.69% CAGR)**. Top-asset positive-P&L share was 7.24%, while top-year share was 60.93% and maximum drawdown was −48.82%. The `Q.40` and `Q.60` neighbor CAGRs were 16.26% and 15.76% (mean 16.01%). Replacing the largest positive formation, 2025-10-16, with the control left 14.09% CAGR and +12.34 pp excess. Option B remained unmet, including its C3 excess test. [R98 handoff](../research-a0c9861295a0451a8776637011f937fe/gate2-handoff.md) · [Continuous ledger review](../research-a0c9861295a0451a8776637011f937fe/candidates/TS98-04/continuous_2020.md) · [C1–C10](../research-a0c9861295a0451a8776637011f937fe/diagnostics.json)

In 2015–2019 it earned **+90.27% net (+13.77% CAGR)** versus +25.26% (+65.01 pp). Double cost was +51.55% versus −2.45% and delay was +53.04% versus −0.61%. An earlier breadth arm, `TS97-02`, earned +124.88% in 2015–2019. Use the `TS98-04` result as the cross-cycle paired lead for the pullback design. Both windows are exposed development history. [Early ledger review](../research-a0c9861295a0451a8776637011f937fe/candidates/TS98-04/early_2015_2019.md) · [R97 breadth review](../research-6491d5c7308c45adb13433c61b505a5b/candidates/TS97-02/early_2015_2019.md)

R98 relaxed retention cut turnover from 21.44× to 14.37× and saved CNY 40.2k friction, but lost CNY 87.5k gross and 47.4 pp net versus strict K5. The K4 turnover-quartile, size/path composite and 25% tail-breadth arms also trailed the strict K5 result. R99 keeps strict reselection, preserves the parent’s size ordering and tests path shape only within the preferred pullback tier. `TS97-03` already tested `q≤0.20` on its broad strict pool, and its LOO and delay-excess gates failed. The R98 handoff suggested staggered 20-session starts. This proposal keeps the existing cohort starts and tests the explicitly scoped 10-session cadence through pair 02. [R98 closeout report](../research-a0c9861295a0451a8776637011f937fe/README.md) · [R98 retention review](../research-a0c9861295a0451a8776637011f937fe/candidates/TS98-01/continuous_2020.md) · [R97 distributed-path review](../research-6491d5c7308c45adb13433c61b505a5b/candidates/TS97-03/continuous_2020.md)

## Frozen inputs and common formation

| R96 input | Bytes | SHA-256 |
|---|---:|---|
| `stock-source.zip` | 1,469,941,968 | `2cc6eb64fef6e5990c81ed652fcb07ada05ece163bd42aff78fcd0f6f5de1fb3` |
| Action adjudications | 312,449 | `c52f60529038837a0d46d65555e64a846a97382c4e90c48676612135bb21b0f8` |
| Halt adjudications | 119,452 | `e8bc7c829e7711600b9073d67a6745dac71bb5254ca81ce0c31d52b3b895b359` |
| SSE face values | 1,320,884 | `4ec6cd3e62eb0800e38901d6d2acd3f5b61a4415960c43d1bbed0daf982fe414` |

Freeze `boards: ["main"]` before computing dynamic membership, the Main-Board P20 amount threshold and same-universe passives. Keep the R96 100-session listing maturity, ST, delisting, trading, halt, action and face-value treatment. The amount screen uses at least 18 positive amounts in 20 finite sessions and `max(CNY 20m, linear P20 of the pre-threshold Main-Board set)`. The board projection includes historical Main-Board delistings and excludes STAR `688*`/`689*` and ChiNext `300*`/`301*`. [R96 proposal](../trend-r96-proposal-draft-20261209/proposal.md)

At formation close `t`, `P` is the runtime’s adjusted close, `V` is finite positive `circ_mv[t]`, `T` is the strict median of 20 finite positive turnover-rate observations through `t`, and `D40=ln(P[t]/P[t−40])` uses finite positive endpoints. Let `U` be the eligible set with valid `V,T,D40`, `X={i∈U: V_i≤Q.40(V|U), D40_i>0}`, and `E={i∈X: T_i≤Q.50(T|X)}`. Quantiles use linear interpolation on the relevant finite-feature cross-section before the close buy-block filter. Buyable tiers exclude native close-blocked names. In each tier, rank `V` ascending using maximum rank for ties. Refill only for a higher tier’s buyable headcount shortage. A boundary tie leaves the affected seats vacant without selecting by identifier. Each selected seat carries `1/K`; remaining weight is cash.

Use `lookback=60`, `listing_sessions=100`, `prior_basis="previous_target"`, `changes_only=true` and a fresh empty prior in each cohort. The selectors do not retain prior seats or branch on entities or dates. Form at cohort-relative offsets `0, step, 2*step, ...` before the final session. Selectors use only existing `_PANELS` fields `price`, `circ_mv` and `turnover_rate`, plus runtime masks. The audit uses raw `close` for the static lot screen. PreOpenV2 governs execution after the formation close. [Pinned strict selector](../../src/quant_research_signals/dynamic_stock_r97.py) · [Pinned pullback selector](../../src/quant_research_signals/dynamic_stock_r98.py)

## Five pairs and single-axis W2

| Pair | Step / K | Proposed priority within strict `E` | Exact direct control | W2 lower / upper |
|---|---:|---|---|---|
| `TS99-01 / 01C` | 20 / 5 | `R10≤Q.25(R10\|E)` with `R10=ln(P[t]/P[t−10])`, then remaining buyable `E`. | Promoted `TS97-02C`, `strict_breadth(control=True, slots=5)`. | `pullback_q=0.20 / 0.30` |
| `TS99-02 / 02C` | 10 / 5 | `R5≤Q.50(R5\|E)` with `R5=ln(P[t]/P[t−5])`, then remaining buyable `E`. | `strict_breadth(control=True, slots=5)` at `step=10`. | `pullback_q=0.40 / 0.60` |
| `TS99-03 / 03C` | 20 / 5 | `dd20≤Q.50(dd20\|E)` with `dd20=P[t]/max(P[t−19..t])` from 20 finite positive adjusted closes, then remaining buyable `E`. | Promoted `TS97-02C`, `strict_breadth(control=True, slots=5)`. | `dd_q=0.40 / 0.60` |
| `TS99-04 / 04C` | 20 / 5 | Define `E_pb=E∩{R10≤Q.50(R10\|E)}`. Prefer `q≤0.20` inside buyable `E_pb`, then the rest of buyable `E_pb`, then buyable `E\E_pb`. | Promoted `TS98-04`, `recent_pullback(slots=5, pullback_q=0.50)`. | `path_cutoff=0.18 / 0.22`, `pullback_q=0.50` fixed |
| `TS99-05 / 05C` | 20 / 3 | `R10≤Q.50(R10\|E)`, then remaining buyable `E`. Each occupied seat is one third of capital. | `strict_breadth(control=True, slots=3)` at `step=20`. | `pullback_q=0.40 / 0.60` |

`R5` and `R10` require finite positive endpoints. For 04, `q=max(|Δln P|)/sum(|Δln P|)` uses 20 adjacent moves over 21 finite positive closes and requires positive total path length. An undefined feature cannot create preference, but its name remains available in the appropriate fallback tier. All controls remain fixed across both W2 endpoints. Register 04 under a function distinct from its unchanged control so the existing supplement path does not apply `path_cutoff` to `04C`.

| Pair | Hypothesis, history classification and falsifier |
|---|---|
| 01 | **Depth variant of TS98-04.** A deeper pullback within positive trends may improve entry prices. Reject the depth interpretation if the paired net gain fails C3 or stress, or if the same-window comparison with `04C` shows the quartile adds no benefit. The strict direct control tests preference versus none. |
| 02 | **Cadence and horizon variant.** A short-lived pullback may recover before the 20-session grid observes it. The pair isolates R5 preference on a common 10-session grid. Falsify if churn or one-session delay erases its net increment. A descriptive 20-session comparison cannot isolate the effect of cadence from the lookback. |
| 03 | **Peak-relative variant.** A 20-session high-water mark measures retracement even when R10 misses the peak. Reject the claim if selections largely duplicate endpoint pullback under U16 or absorb more continuation losses without paired net improvement. |
| 04 | **Fusion with inherited TS97-03 path feature.** Among TS98-04 pullbacks, de-emphasizing a single dominant move may reduce shock-driven losses. Reject an incremental path effect if too few seats change, if the paired result fails C3 or stress, or if the largest formation drives the benefit. |
| 05 | **Capacity variant of TS98-04.** Higher weight on the top three qualifying names may amplify the pullback increment. The K3 direct control isolates preference at the same concentration. A K5 comparison against `04C` is descriptive evidence on capacity. Reject the concentration case if drawdown, top-asset or top-year contribution, cost or delay explains a fragile paired gain. |

## Close-only census

The observer used `prepare_cohort(output=None, theory=None)` and returned `{}` for every call. It verified all four archived inputs by size and SHA-256. All **2,898/2,898** daily eligible Main-Board widths matched each of R96, R97 and R98 with **zero mismatches**. The R97 and R98 close-buyable widths also matched on each date. The directory projection has 3,407 Main-Board entities and zero excluded-prefix hits.

| Pair | Nonoverlapping / all-cohort formations | Buyable preferred width min / median / max | Fallback formations / seats | Cold seat sets changed vs control | Mean seats changed | Mean float-cap shift vs control | One-lot passes, both arms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 01 | 145 / 235 | 2 / 55 / 121 | 3 / 6 | 232 / 235 | 69.2% | +CNY 390.8m | 2,350 / 2,350 |
| 02 | 290 / 463 | 4 / 107 / 241 | 2 / 2 | 432 / 463 | 43.2% | +CNY 157.8m | 4,630 / 4,630 |
| 03 | 145 / 235 | 4 / 109 / 383 | 1 / 1 | 209 / 235 | 42.0% | +CNY 154.5m | 2,350 / 2,350 |
| 04 | 145 / 235 | 4 / 89 / 219 | 1 / 1 | 137 / 235 | 18.3% | +CNY 70.4m | 2,350 / 2,350 |
| 05 | 145 / 235 | 4 / 109 / 241 | 0 / 0 | 186 / 235 | 42.7% | +CNY 126.0m | 1,410 / 1,410 |

The formation counts start with early and continuous nonoverlapping grids. The nine grids together span 413 distinct calendar dates at step 10 and 222 at step 20 because independent cohort starts shift the offsets. All other table columns use nine-cohort observations. Mean seat divergence is the mean symmetric difference between the two seat sets divided by `2K`. The median strict `E` width was 218 at step 20 and 213 at step 10, with a range of 7–481 on both cadences. Pair 04 used its third tier once and its second tier zero times. Its parent used its own fallback once. All ten W2 endpoints changed cold seats on some dates. The JSON provides the per-cohort and per-formation counts.

The static lot screen prices 100 shares at raw close plus 50 bp and adds `max(CNY 5, 10 bp of padded notional)` commission and `max(CNY 1, 1 bp of padded notional)` transfer buffer. Compare the total with `100,000/K`. All **13,090/13,090** selected primary and control seats passed across **90 arm/cohort cells**. Both W2 endpoints also passed for every selected seat. Executable fills, cash, opening gaps and ADV require account-level checks.

## Native O2 and Gate-2 proof

Preserve the protected program identities verified on this checkout and the archived default Rust identity below. Gate 2 pins the candidate-side signal declarations separately and confirms the installed build.

| Protected component | SHA-256 |
|---|---|
| `src/quant_research_signal_runtime/dynamic_stock_round.py` | `f639f3fdf89f3e7691c7a42174cfc21957f0e2da580b1d3a9f79aa67c2974aba` |
| `src/quant_research_signal_runtime/dynamic_stock_execution.py` | `1494af57f6d463a19e012b76d1556f98d378491e9970b92e6fb1e9fbcb7761a2` |
| `four-lane-rust-3597cc297b69` | `3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039` |

Keep the original declarations of `Passive-equal-10`, `Passive-equal-20`, `Passive-liquidity-10` and `Passive-liquidity-20`. The existing ten-session passives serve pair 02. The primary matrix is 10 arms × 3 scenarios × 9 cohorts = **270 new accounts**, with 4 passive roles × 3 × 9 = **108 reused**. Before funding, each origin must pass native `verified_passives` checks for authenticated receipt and archive identity, accepted build, identical cohort market and program, exact passive role declarations and target streams, and all 12 role/scenario bindings with eight required ledger tables each. Set `require_passive_reuse=true` and abort if any origin fails admission. Earlier R96 origin verification is inherited. Exact R99 passive target equality is a fresh Gate-2 requirement. [Native reuse checks](../../ops/backtest_service/dynamic_etf_round.py)

The nine `passive_references` below are verbatim from the R96 handoff. [R96 handoff](../research-644eb1b63d8a472ebd54de47a41e6fa5/gate2-handoff.md)

| Cohort | Run | Trial | Definition | Archive |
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

**Mandatory Gate-2 identity verifier.** Bind the final proposal and audit SHA-256 values, the frozen signal declarations, all input objects, period plan and program/build identities. At every formation in all nine cohorts, independently bind each consumed panel column and its through-`t` rows to the correct as-of Main-Board entity. Justify prior-only columns separately and show they cannot create eligibility. Authenticate every emitted target key and weight, including passives, against the same eligible entity map. Reject duplicate identities, aliases to the wrong entity, excluded boards and mismatches. Check the normal world, physical prefixes at **every** formation, U6 bijective renaming with reversed column order and U7 synchronized 863-day calendar shift. Require exact equality after reversing each transform and verify U1 future-perturbation invariance with a past sensitivity control. Run this at the existing formation/materialization boundary with the protected runtime and Rust identities above. Gate 1 verifies widths and feature feasibility. It has no authenticated live target keys. [R98 four-world receipt](../research-a0c9861295a0451a8776637011f937fe/identity-verifier.json)

Use the original nine periods through 2026-12-07 and independent CNY 100,000 cash starts. Preserve 100-share lots, CNY 500 minimum order, 10 bp commission with CNY 5 minimum, historical taxes and transfer fees, rights, ADV and directional opening limits. Ordinary and double-cost use the next common open with 25/50 bp one-way slippage. Delay uses the second common open with 25 bp. Preserve the A7 receipt snapshot strictly before the actual UTC freeze and the 42-session native blind ledger check against U6/U7 on `cash_start_2024`. That span has one fee regime and includes five scheduled step-10 formations and three step-20 formations.

The existing Option B evaluator requires ≥30% ordinary continuous calendar CAGR and session-weighted independent annual return, ≥25% cost and delay continuous CAGRs with no direction inversion versus the direct control, ordinary paired excess above C3, and the early ≥0% CAGR and a strict win over same-cadence equal weight. Preserve W2 mean ≥25% and positive paired excess after the largest-formation substitution. Disclose concentration and apply the prescribed exclusion probe if top-asset share exceeds 50%. Separately display continuous C1–C10 and A+C versus deployed `TS63_deployed_family_mix20_20261202` and `t43`, including net return, maximum drawdown, C3 and both stresses. The economic evidence target is five complete pairs and all 45 candidate/cohort reviews. W2, LOO or exclusion account supplements require separate authority if they cannot be satisfied by the 270-account ceiling. Leave their economic gates unresolved under the present scope. [Option B contract](../../docs/research-framework/trend-debiased-aggressive-30-spiral-20261208.md)

## Root Decisions

1. Approve the five formulas, direct controls and one-parameter W2 endpoints. For 02 the claim is R5 preference at fixed ten-session cadence. For 05 the claim is pullback preference at fixed three-seat capacity.
2. Confirm U16 lineage. `01C/03C` are one promoted `TS97-02C` cluster. `04C` is promoted `TS98-04`. `02C` and `05C` are cadence and capacity variants. Prove promoted identities on exact targets and ledgers and merge near aliases by aligned target-weight correlation above 0.98. Carry **C5 effective-N ≥346**, **unverified**, and **C6=0**. The read-only central handoff has `next_round=99`, no pending trial or lease and incomplete history. Bounded search located the R98 registry evidence and a related R69 ETF pullback history. It does not establish novelty.
3. Require the four-world identity verifier and the fail-closed O2 checks before any funding. Approve only 270 new primary accounts with 108 R96 passives. Confirm the scope of any later W2, LOO or concentration supplements before treating those gates as verified.
