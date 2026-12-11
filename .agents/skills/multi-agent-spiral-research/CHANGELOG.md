# Changelog — `multi-agent-spiral-research`

All notable evolutions to the 1-Root + Multi-Agent Spiral Research methodology, audit checklists, efficiency rules, and prompt templates are recorded here. Each entry ties directly to real empirical incidents or breakthroughs observed in production rounds.

## 2026-12-11 — R108 advisory versus canonical definition digest

- A/B proposers hashed explicit `cash_gate: off`; the existing central identity strips default-off construction fields. This changed tied ordering and selected V2 identities. Root retained original trials/budgets and sealed using the original central eligibility/ranking, with the discrepancy recorded in [R108 acceptance](../../../reports/blind-oracle-r108-20261211/README.md). No frozen financial code was changed during account execution.
- Template D now states the existing normalization before digesting. Existing `test_cash_gate.py::test_off_identity_targets_base_and_top_one` protects off/legacy identity equivalence; actual R108 before/after identities and missing-central-top-six examples are retained in the acceptance artifacts. Proposer advisory ranking is not an economic improvement finding or the central sealed shortlist.

---

## 2026-12-11 — R107 repeated ledger reads and late delivery repair

- Profiling found 984 table references but only 212 distinct local files in the nine-candidate continuous review. The existing `FrozenReadback` now supports strict operation-local local-copy verification and Arrow decode reuse; O2 and continuous-account audit callers use it. A different path cannot borrow another copy's hash check, and each new acceptance operation starts fresh. Financial reconciliation remains per account.
- Initial delegation briefs now state final projection, diagnostics, source dependencies and restore commands. Final evidence is packaged after those contents are complete, addressing the repeated O2/O3 handoff repairs; no extra approval gate or coordinator was added.
- The performance protocol now requires fixed-input ABBA and failure/count regression cases. Actual results and the boundary between stage speedups and whole-round claims are recorded in the [optimization report](../../../reports/r107-wallclock-opt-20261211/README.md).

---

## 2026-12-11 — R107 global-reduction semantics and technical qualification

- R107-B used whole-panel `mean` as a daily cross-sectional aggregate. A persistent NaN can collapse the gate to all-cash or the parent and mask future dependency from randomized canaries. New submissions now reject global `mean/std` before reservation; explicit `cs_mean` reduces only the asset axis with documented missingness. Historical execution semantics and trial records remain unchanged. Concrete regression tests cover finite future tails, missing-value collapse, causal prefixes and asset permutations in `test_causal_qualification.py`.
- Operator-only technical exclusions are attached to existing campaign state by definition digest and evidence reference before V3. Original counts, receipts and statuses remain intact; sealing applies the original ranking to eligible definitions. No proposer exclusion tool or parallel result ledger was added. Root distinguishes target/holding differences from merely distinct code and counts controls separately.
- Public schema and Template D now distinguish the point-estimate CAGR bin lower edge (index 0) from its confidence interval lower edge (index 2). A V0 syntax check is not an economic parent control; exhausted budgets are not proof of exploration quality.

---

## 2026-12-11 — R106 input semantics and negative-account acceptance

- R106-C and two early R106-B hypotheses confused `vol_ratio_5_20` with trading volume. It is a cross-sectional rank of return volatility; `amount_ratio_5_20` is a turnover-amount rank. Template D now states their units. Historical formulas and failures remain unchanged; clarification reached running B/D without disclosing sibling results. The current frozen engines remain intact. Adding the same units to the existing schema and a focused contract test is still pending before the next wave, not claimed implemented here.
- A/B/C zero-finalist acceptance reads the original Rust accounts, fees, exposure and P&L. Relative CAGR against a losing or cash-heavy Base is not strategy CAGR; gate on/off definitions may produce identical behavior. Preserve those distinctions and the accumulated search counts.
- R105-D nomination review uses exact common-session prefixes and identifies a legacy 4× cost Base separately from the newly formed matched 2× account. Historical segments and cumulative returns are not interchangeable with a continuous-account CAGR.
- R106-D produced six V2 passes on the same AER17 universe/window (`asset_split=false`), not six independent half-pool confirmations. Central frozen ranking selected a different third set member than the proposer's delay-based suggestion; Root followed the existing hash tie-break without revising it. Three V3-Early CAGRs above 48% did not satisfy the frozen V1 target: the best of all 18 V1 accounts was 18.94%. Two rejected payload waves consumed no evaluation slots and remain in the log. Template D now emphasizes exact prediction enums and the distinction between suggested and official ranking.

---

## [2.0.0] — 2026-12-10

Major upgrade distilled from **Pre-R104 & R104** (4-way orthogonal parallel Blind-Box spiral across Main-Board equities, 1,878 full-market ETFs, and 17 global core AER ETFs, integrated with live Observatory `8788` `#blind-research`):

### Added (Mode B: Blind-Box Parallel Multi-Track Wave Spiral)
- **Dual-Mode Topology (`SKILL.md`, `architecture-and-roles.md`)**: Upgraded from white-box-only sequential (`Mode A`) to explicitly support **`Mode B` Parallel Blind-Box Multi-Track Wave Spiral** (`1 Root + 2–4 Orthogonal Blind Proposers` over isolated `blind-<cid>` MCP endpoints using `oracle_submit_wave`, `2 × Codex Astra xhigh + 2 × OpenCode Astra xhigh`, completing 96 real Rust trials + 2 V3 closeouts in **~32 min**).
- **Template D (`delegation-prompt-templates.md`)**: Added battle-tested Blind MCP Proposer prompt template embedding verbatim `sandbox.py` grammar, negative-score `fillna(..., -999)` tie guard, and V2 deduplication checklist.
- **Mode B Pre-Launch & Closeout Checklist (`gate1-and-gate2-checklists.md`)**: Codified all 5 empirical R104 catches:
  1. **Codex MCP env sanitization (`r104a/c`)**: Mandatory `${MYSQL_*}` placeholders + `ops/blind_oracle/mcp_server.py --preflight` before dispatching Proposers (locked by pytest regression test).
  2. **JS JSON-RPC `1.0 → 1` coercion (`schema.py`)**: Fixed `ConstructionMenu.validate()` numeric equivalence for `volatility_target` / `weight_cap` while rejecting `bool` (locked by pytest).
  3. **Coupled `-30%/yr` strawman Base (`r104a/b`)**: Added decoupled `base_policy="broad_liquid_20"` in `oracle.py` & `adapters/market.py` (fixed `step=20, top_k=min(50, N)`, invariant to candidate `step`/`top_k`, locked by pytest).
  4. **Negative-score `fillna(..., 0)` cash-tie bug (`r104b`, `0.9%` exposure)**: Documented mandatory `fillna(..., -999)` / positive-offset rule + mandatory post-closeout real Rust `average_exposure` inspection.
  5. **Observatory institutional terminology & automated closeout**: Added `closeout_batch.py`, generic unsealed `proposer-log.md` loading, and full-tree pytest guard banning `战役/决赛者/封榜/拆封/黑箱/神谕`.
- **Wallclock Reference Ledger (`wallclock-and-self-evolution.md`)**: Added Pre-R104 & R104 benchmarks (`7.42×` fresh Main-Board `122.96s → 16.57s`, 216/216 Main-Board & 252/252 ETF Parquet byte-exact, 4-way ~5.5× workflow throughput) and tightened the Self-Evolution Golden Rule so every newly caught failure mode gets an automated regression test before the next round.

### Pruned / Cleaned Up
- Removed single-mode assumptions from `SKILL.md` and `architecture-and-roles.md`.
- Removed stale hardcoded `gpt-6.2-sol` Gate-1 model recommendation in `architecture-and-roles.md` and `delegation-prompt-templates.md` in favor of user-authorized provider-diverse routing.

---

## [1.0.2] — 2026-12-09

- **Programmatic `_stock_pair_row()` Gate-1 Parser Check (R103 Gate-1 Audit Lesson)**:
  - OpenCode's R103 `proposal.md` placed trailing text (`, K=5 — ...`) inside column 0 of the 5-pair table (`| **`TS103-01 / TS103-01C`**, `K=5` — ... |`), which would fail `formed_service_delivery._stock_pair_row()` during Gate-2 delivery generation.
  - Upgraded Gate-1 checklist item to require importing `_stock_pair_row` programmatically and asserting `True` for all 5 pairs against `proposal.md` before Gate-1 commit & handoff.

---

## [1.0.1] — 2026-12-09

- **R102 Live Proof of 6 GiB Floor + Tier A Under Full 15-Supplement Load (`research-719aa7013ca248c19aeab476eb9ef2aa`)**:
  - Verified that lowering the workstation RAM reserve redline to `6.00 GiB` (`46456f7f6`) unlocked `4` governed workers while keeping minimum available RAM at `11.30 GiB` and peak RSS at `1.54 GiB`.
  - All 5/5 candidates triggered W2 + LOO (**15 supplements = 90 accounts**, +25% heavier than R99's 72 accounts), pooled into **1 Rust job** (`327.69 s`), setting a new Main-Board record of **`25.48 min`** total central wallclock (`-61.0%` vs R99's `65.35 min`; machine `10.71 min`, `A3` 45-review/delivery `72.84 s`).
  - Verified that restoring common `lookback=60` produced **135/135** exact cross-round promoted-control ledger matches across all 9 cohorts × 3 scenarios.

---

## [1.0.0] — 2026-12-09

Initial codified release distilled from **14 consecutive live spiral rounds (`R89` → `R102`)** across ETF and Main-Board A-share stock lanes (`trend_following`), including 3 major cross-lane wallclock optimization cycles (`M1–M5`, `O1–O4`, `S1–S4`, and `Tier A`).

### Methodology & Role Architecture
- Established the **1 Root (Dispatcher & Auditor) + N Specialists** topology:
  - **Root** owns hypothesis continuity, Gate-1/Gate-2 sign-off, independent ledger verification, docs, milestone Git commits (`ops/verify_gate.ps1`), and worktree lifecycle.
  - **Gate-1 Proposer** operates strictly read-only in `isolation: "worktree"` (supports cost-effective high-reasoning models such as `gpt-6.2-sol xhigh` under mandatory Root cross-verification).
  - **Gate-2 Executor** operates as the **single production write owner** in `isolation: "shared"` (zero concurrent writers, no self-commit, no unapproved `precommitment.py`).
- Enforced **immediate worktree & branch deletion** (`git worktree remove --force` + `git branch -D`) upon merging or cancelling any proposer/auditor worktree so `git worktree list` stays clean.

### Real Gate-1 & Gate-2 Audit Defenses Codified
- **Cross-axis W2 leakage prevention (from R98)**: Mandatory verification that every W2 neighbor varies strictly ONE numeric parameter with all other parameters and controls frozen.
- **W2 peer-control function-identity collision guard (from R100)**: Mandatory **10 distinct registered selector function names** per 5-pair round because `dynamic_stock_round.py` applies W2 overrides to any peer matching the candidate's function identity.
- **1-ULP floating-point tie-split defense (from R98 `TS98-03`)**: Exact integral/rational rank tie handling + hash-verified append-chain in `formed_service_delivery.py` preserving original frozen attempts.
- **Markdown vs JSON consistency & carry-forward audit (from R101–R102)**:
  - Programmatic verification of all `passive_references` rows in `proposal.md` against `feature-audit.json` (caught a 57-char hand-copied SHA truncation in R102 line 93 before funding).
  - Mandatory `C5` carry-forward check against prior round's final `diagnostics.json` (caught `353` vs `360` typo in R101 line 102).
  - Mandatory `lookback` warmup alignment check when claiming cross-round promoted control ledger equality (caught 1-seat `2015-04-07` warmup drift between `lookback=80` and `lookback=60` in R101).
- **Parser compatibility for pair labels (from R98–R100)**: `formed_service_delivery.py` accepts both abbreviated (`` `TSxx-01 / 01C` ``) and full (`` `TSxx-01 / TSxx-01C` ``) backtick pair formats while rejecting mismatched controls.

### Efficiency & Cross-Lane Speedup Protocol Codified
- Codified the **mandatory per-round 10× wallclock check** after every round closeout, prioritizing **cross-lane reusable public layers** (`continuity/`, `signal_runtime/`, `ops/backtest_service/`) over single-lane scripts.
- Embedded empirical benchmarks & payback rules:
  - ETF `M1–M5` (`13.49×`, 3,288 tables exact) + `O1–O4` (`2.17×`, 3,024 tables exact);
  - Stock `S1–S4` (`6.15×` end-to-end / `14.02×` client, 2,160 tables exact);
  - `Tier A` zero-breakage speedup (`A1` pooled supplements `6.97×` / 576 tables exact + `A2` single-pass identity observer + `A3` cross-lane atomic 45-review/delivery batch; live production round wallclock dropped `65.35 min → 27.16 min`, `-58.4%`, with **0** `program_identity()` breakage and **108/108** native O2 passive reuse).
- Codified the **4 proactive cross-pool scale-gate checks** (single-cohort extrapolation, real-scale memory/scan-count counterexamples, pre-batch `batch-freeze` O2 check, and new-driver optimization parity checklist).
- Updated workstation RAM reserve redline from `8.00 GiB` → **`6.00 GiB`** (`main@46456f7f6`) with strict non-interference toward external user processes (from R102 host RAM contention incident).
- Added Windows PowerShell 5.1 (`;` + `$LASTEXITCODE`) and `BT_ARCHIVE_ROOT = '\\FNOS\quant\backtesting_archive'` environment guardrails, plus context/KV-cache hygiene rules.

---

## How to Evolve This Skill (Append Rule)
- Every time a new failure mode is caught twice, a new cross-lane speedup is verified, or a Gate-1/Gate-2 rule changes:
  1. Harden the underlying `src/` / `ops/` / `tests/` code first (permanent mechanism, not one-off scripts);
  2. Update the relevant section in `SKILL.md` or `references/*.md`;
  3. Prepend a new semantic version entry (`[1.0.x]` for checklist/template refinements, `[1.x.0]` for new phases/roles/protocols) to this `CHANGELOG.md` citing the round/commit SHA and root cause.
