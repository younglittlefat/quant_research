# Lane-Agnostic Delegation Prompt Templates

Fill in the `<ANGLE_BRACKET>` fields from the active lane contract, `main` HEAD, and prior round handoff before calling `delegate_task`. Always call `orchestrator_capabilities` once per thread before the first `delegate_task`.

For execution, validation and website packages, include the **final acceptance command and delivery contents in the initial brief**: exact candidate/parent/Base identities and scenarios; per-candidate C1–C10 observed/flagged/unobserved statements; C5 components (controls do not count as new candidates); the website projection and actual route; portable source/input dependencies and a restore command. Use the existing handoff/report fields, not a new checklist file. Root must settle shared field meanings before dependent work starts. Do not send financial outcomes back to blind proposers.

Reuse completed receipt IDs and existing review/archive entry points. For R107 account readback the integrated `review_r107_continuous.py` shares one operation-local reader across candidates; `r107_o2_account_review.py audit` also deduplicates file verification. Do not rewrite these as scratch scripts or retain a reader across separate acceptance operations. Before final archival, check that the actual source/input set and human-readable report are included; then archive and independently restore that final set once. Repeat only after a changed input/code/result or a concrete failure, recording why. Pure engineering gates unset `BT_ARCHIVE_ROOT`; explicit online checks remain separately scoped.

---

## Template A — Gate-1 Read-Only Proposal & Close-Only Feature Audit

**Recommended settings**: `isolation: "worktree"`, `mode: "async"`, user-authorized high-reasoning model (e.g., `codex / gpt-6.2-astra` or `opencode / kk-vibe/gpt-6.2-astra` `xhigh`).

```markdown
Draft the **R<N> <LANE_SCOPE> Gate-1 proposal and close-only feature/coverage audit** for `<LANE>` (`<GOAL_CONTRACT>`) from `main@<COMMIT_SHA>`.

## 1. Strict Role Boundaries (Read-Only Gate-1)
- Strictly READ-ONLY on repository code, runtime, Rust, ops, tests, docs, and MySQL.
- **DO NOT** modify any file under `src/`, `rust/`, `ops/`, `tests/`, or `docs/`.
- **DO NOT** run any backtest, funded account, theory account, forward return, or MySQL write. All formation audits MUST be strictly close-only (`output=None, theory=None`, empty observer seat return so native runtime grids stay `{}`).
- **DO NOT** make any Git commit.
- Produce ONLY two deliverables in your worktree:
  1. `reports/<LANE>-r<N>-proposal-draft-<YYYYMMDD>/proposal.md`
  2. `reports/<LANE>-r<N>-proposal-draft-<YYYYMMDD>/feature-audit.json`
- Environment: set `$env:BT_ARCHIVE_ROOT = '\\FNOS\quant\backtesting_archive'`, use `D:/miniconda3/envs/backtesting/python.exe`, and set `PYTHONPATH` to `<worktree>\src;<worktree>`.

## 2. Hard Contracts & Prior Evidence (`main@<COMMIT_SHA>`)
Read `<SPIRAL_PROGRESS_DOC>` and `<PRIOR_ROUND_HANDOFF>`:
- **Universe rule**: `<EXACT_UNIVERSE_AND_EXCLUSION_RULE>` (0 excluded rows).
- **Warmup & Cadence**: Lock `<LOOKBACK>`, `<STEP>`, `<SLOTS>`, `<LISTING_SESSIONS>` to match promoted controls unless explicitly testing a horizon change.
- **Native O2 Passive Reuse**: Preserve all passive declarations and verbatim `passive_references` (`require_passive_reuse=true`, `0` fresh passives). Keep protected `program_identity()` files and Rust build `<RUST_BUILD_ID>` untouched.
- **Exact Multiple-Testing Carry-Forward**: Carry forward **`C5 >= <PRIOR_C5_FINAL> (unverified)`**, freeze **`C6 = 0`**, and confirm central handoff `next_round=<N>`, `pending_trials={}`, `lease=null`.
- **Prior Round Empirical Leads & Falsifications**:
  - Leads: `<CONCISE_LEADS>`
  - Falsifications (DO NOT repeat without stated structural change): `<FALSIFICATIONS>`

## 3. Five Orthogonal Pairs (10 Distinct Function Names, Strict Single-Axis W2)
1. `<PAIR_01_SPEC>`
2. `<PAIR_02_SPEC>`
3. `<PAIR_03_SPEC>`
4. `<PAIR_04_SPEC>`
5. `<PAIR_05_SPEC>`

## 4. Mandatory Gate-1 Audit Checks
- Declare **10 distinct registered function names** (zero candidate/control function collision so W2 overrides never leak to controls).
- Verify all frozen source inputs (exact bytes + SHA-256), protected runtime/Rust SHA-256s, and 100% daily width reconciliation against baseline (`0` mismatches).
- Verify exact cold-seat reproduction of all promoted controls across all formations.
- Confirm non-zero cold-seat divergence vs control AND vs both W2 lower/upper endpoints on all 5 pairs.
- Confirm **100% static lot affordability** across all primary/control AND W2 cohort-role cells (report max padded lot cost).
- Report active-seat/exposure distributions and blind-span activity for every arm.
- Copy all `passive_references` verbatim from the origin handoff into BOTH `proposal.md` and `feature-audit.json` (verify programmatically that every 64-char SHA matches verbatim!).

## 5. Return Summary
Return exact worktree path, SHA-256 of `proposal.md` and `feature-audit.json`, concise 5-pair summary (divergence, W2, affordability, blind-span activity, promoted control match), and pending Root Decisions.
```

---

## Template B — Gate-2 Formal Production Execution (Single Write Owner)

**Recommended settings**: `isolation: "shared"`, `mode: "async"`, high-reliability execution model (user-specified or e.g., `codex / gpt-6.2-astra` `xhigh`).

```markdown
Execute formal **R<N> <LANE_SCOPE> `<LANE>`** research round on `main@<SIGNED_GATE1_SHA>` using the active Tier-A engine (`A1+A2+A3`). You are the **single production write owner** in the shared checkout. Do NOT commit to Git (leave final code, tests, and reports uncommitted for Root Gate-2 inspection), and do NOT run `precommitment.py` even if a candidate passes target criteria (flag any pass prominently for Root verification).

## 1. Signed-Off Gate-1 Inputs & Root Authorization
- Proposal: `<PROPOSAL_PATH>` (Root-verified SHA-256 `<PROPOSAL_SHA>`)
- Feature audit: `<AUDIT_PATH>` (SHA-256 `<AUDIT_SHA>`)
- **Root Gate-1 Sign-Off**:
  - Approved all 5 pre-return formulas, direct controls, single-axis W2 endpoints, and 10 distinct function names (`<ROOT_CORRECTIONS_IF_ANY>`).
  - Carry forward **`C5 >= <C5_LOWER> (unverified)`**, freeze **`C6 = 0`**.
  - **Pre-authorized scope**: Primary accounts + natively O2-reused passives (`require_passive_reuse=true`, 0 fresh passives) + **ALL contract-triggered W2, LOO, and conditional concentration supplements**, pooled via Tier-A `A1`.
- Environment: `$env:BT_ARCHIVE_ROOT = '\\FNOS\quant\backtesting_archive'`, `PYTHONPATH='D:\git\quant-research\src;D:\git\quant-research'`, `D:/miniconda3/envs/backtesting/python.exe`.
- Headroom guard: maintain **>= 6.00 GiB** available RAM and <= 4 governed worker concurrency; never disturb external processes (pause and ask Root if breached); run final `ops/verify_gate.ps1` with clean default env.

## 2. Immutable Protected Identities (DO NOT MODIFY)
- Protected runtime files + exact SHA-256s: `<PROTECTED_FILES_AND_SHAS>`
- Default Rust build: `<RUST_BUILD_ID>` (`<RUST_BUILD_SHA>`)
- Verify all frozen source inputs by bytes and SHA-256 before funding.

## 3. Pure Selectors & Pre-Registration Unit Tests
- Implement pure selectors in `<SELECTOR_MODULE>` with 10 distinct registered function names.
- Add `<TEST_MODULE>` verifying formulas, ties, missing-feature fallbacks, U1/U6/U7 invariance, W2 peer non-leakage, promoted control reproduction, and exact cold-seat reconciliation against `feature-audit.json` BEFORE claiming central task `next_round=<N>`.

## 4. Production Execution, Verification, Delivery & Closeout
- Claim fresh central task (`<LANE>`, `next_round=<N>`, direct cutoff `<CUTOFF_DATE>`).
- Fail closed on native O2 passive admission (`0` fresh passives).
- Run single-pass 4-world independent keyed-source verification (`identity-verifier.json`) + U1 + A1–A7 + native Rust blind-ledger check BEFORE funding.
- Execute primary batch + pooled Tier-A supplements via default Rust service.
- Audit ALL target, order, fill, and position tables (primary + supplements) for **ZERO** excluded rows.
- Compute full unrounded target evaluation, `C1–C10`, U16 clustering + promoted ledger checks, incumbent live `A+C` checks.
- Deliver 100% candidate/cohort economic reviews via Tier-A `A3` batching, complete central closeout (`N>=5, M==R, ready=true`), verify NAS readback, move temporary files to `D:\cleanup\<task_id>` with `cleanup-map.json`, write complete reports under `reports/<task_id>/`, and pass clean default-env `ops/verify_gate.ps1`.

## 5. Return Summary
Return: central task ID, Git HEAD + uncommitted files, primary & supplement run IDs + archive SHA-256s + O2 passive count, 4-world/blind-ledger/exclusion/promoted-control audit status, full unrounded 5-pair results table + Option B / live nomination verdict, wallclock breakdown vs prior round + min available RAM / peak RSS, `ops/verify_gate.ps1` result, and report/cleanup paths.
```

---

## Template C — Post-Round Wallclock 10× Audit & Cross-Lane Speedup Proposal

**Recommended settings**: Read-only audit in `isolation: "worktree"` (or idle specialist), pure engineering implementation later in `isolation: "shared"` (NO central research task).

```markdown
Perform a strictly **read-only wallclock 10× efficiency audit** across recent rounds `<ROUND_RANGE>` (`<TASK_IDS>`) on `main@<COMMIT_SHA>`.

## Scope & Priorities
1. Inspect `final_timing.overview[].wall_breakdown`, `stage-timing.json`, `resource-decisions.jsonl`, and driver code to decompose machine wallclock vs unclassified/workflow wallclock.
2. Prioritize **cross-lane reusable** optimizations in public layers (`src/quant_research/continuity/`, `src/quant_research_signal_runtime/`, `ops/backtest_service/`), separating:
   - **Tier A (Zero-Breakage)**: Zero changes to `program_identity()` or Rust build; preserves 100% native O2 passive reuse.
   - **Tier B (Runtime/Service)**: Changes that touch `program_identity()`, with explicit break-even calculation `ceil(F/S)` rounds.
3. Be brutally honest about physical floors (do not fabricate 10× claims if only 2×–4× exists).
4. Specify exact fixed-input A/B benchmark plan, bit-exact Parquet verification, workstation headroom (`>= 6.00 GiB` RAM, `<= 4` workers), and failure counterexamples (`P-tests`).
5. Write ONLY `reports/<audit-dir>/audit-and-proposal.md`. No code edits, no backtests, no MySQL/Git writes.
```

---

## Template D — Mode B Strictly Blind MCP Proposer (Wave-Batched, `R104+`)

**Prerequisites (Root)**: Campaign initialized with `base_policy: "broad_liquid_20"`, temporary `blind-<cid>` MCP registered with `${MYSQL_*}` env placeholders, and `mcp_server.py --campaign <cid> --preflight` exited `0`.

**Recommended settings**: `isolation: "worktree"`, `mode: "async"`, provider-diverse parallel lineup (`2 × codex / gpt-6.2-astra xhigh + 2 × opencode / kk-vibe/gpt-6.2-astra xhigh` or user-authorized lineup).

```markdown
You are a STRICTLY BLIND quantitative research Proposer for campaign `<CAMPAIGN_ID>`.

## Hard Isolation Rules (Zero Exceptions)
- Interact ONLY through MCP server **`blind-<SHORT_ID>`** (`oracle_describe_schema`, `oracle_budget_status`, `oracle_submit`, `oracle_get_feedback`, `oracle_submit_wave`).
- DO NOT call any other `blind-*` MCP server.
- DO NOT run shell commands, read repository files, git logs, databases, or environment variables, or attempt to infer market identity, tickers, or calendar dates.
- Write ONLY `reports/<ROUND_DIR>/<CAMPAIGN_ID>-proposer-log.md`. Do not modify or commit any other file.

## Objective & Orthogonal Mechanism Family
- **Goal**: `<OBJECTIVE_AND_RANK_RULE>` (e.g., maximize `excess_cagr_band` with positive `excess_sharpe`, mild `double_cost_delta` / `delay_delta`, and exact-match `V2` pass).
- **Assigned Mechanism Family (do not overlap sibling tracks)**: `<ORTHOGONAL_MECHANISM_FAMILY>`.
- For the current 24-feature market adapter, `vol_ratio_5_20` is the cross-sectional rank of the 5/20-session **return-volatility** ratio; `amount_ratio_5_20` is the rank of the 5/20-session **turnover-amount** ratio. Both are in [0, 1], not raw ratios. A rank of 0.5 is a cross-sectional midpoint, not proof of an unchanged time-series ratio. Root must verify these units against the frozen adapter before reusing this brief.

## Exact Sandbox Grammar & Anti-Tie Rules (Critical!)
- Define `def f(X):` returning a finite `(T, N)` numeric array (higher score = preferred for `top_k`).
- Allowed ONLY: `X["<feature>"]`, numeric literals, local vars, unary `-`, binary `+ - * /`, single comparisons `> < >= <=` (NO chained comparisons, NO `&`/`|`, NO `if`, NO imports, NO keyword args), and positional ops: `shift(x, k)` (`k >= 1`), `rolling_mean(x, w)`, `abs(x)`, `cs_mean(x)`, `minimum(x, y)`, `maximum(x, y)`, `where(cond, a, b)`, `fillna(x, v)`.
- `cs_mean` is a per-date asset-axis mean, ignores row-local NaN, broadcasts to T×N, and leaves all-NaN rows missing; fill explicitly. New global `mean/std` calls are rejected: historical NumPy whole-panel reductions are not cross-sectional statistics. Read the live schema for exact operator semantics. `excess_cagr_band` is `[point_bin_lower, point_bin_upper, interval_lower, interval_upper]`; frozen CAGR ranking uses index 0, not index 2.
- **NEGATIVE-SCORE TIE GUARD (CRITICAL)**: Never wrap a negative-valued signal (such as `-X["return_rank"] - X["gap_return_rank"]`) with `fillna(expr, 0)`! Missing features filled with `0` will strictly outrank every valid negative score and trigger tie-to-cash (`0%` exposure). Always either add a positive offset (e.g. `10.0 + expr`) before `fillna(..., 0)` OR use `fillna(expr, -999.0)`!

## Wave-Batched Workflow
1. Call `oracle_describe_schema` and `oracle_budget_status` on `blind-<SHORT_ID>`.
   Copy `regime_prediction` from the returned enum and submit a complete multiline `def f(X):` function. Your suggested ranking is advisory; the frozen central `seal_finalists` rule, including definition-hash ties, determines the official shortlist.
2. Run 3–4 adaptive V1 waves via `oracle_submit_wave(..., vault="V1", submissions=[...])` (3–5 hypotheses per wave up to V1 budget).
3. Run 1 final V2 wave via `oracle_submit_wave(..., vault="V2", submissions=[...])` with your top distinct V1 specs using **exact character-for-character matching** `signal_code`, `construction`, `hypothesis`, and `regime_prediction`. **Deduplicate before submitting** so no V2 query is wasted on a duplicate definition!
4. Call `oracle_budget_status`, write the complete log to `reports/<ROUND_DIR>/<CAMPAIGN_ID>-proposer-log.md`, and return a concise summary.

Definition digest tie-break: mirror `SubmissionSpec.record()` before hashing the four submission fields. Remove construction `cash_gate` and `correlation_limit` only when their value is `off`; keep every other field and exact signal/hypothesis/prediction string. Then hash UTF-8, recursively sorted, compact JSON without a trailing newline, using the same numeric representation as central submission serialization. Keep the original submitted payload unchanged for V2. If exact central serialization is unavailable, explicitly label your ordering advisory and preserve its derivation; Root uses central identities for sealing. R108 A/B demonstrated that hashing explicit `off` changes tied ordering and the V2 selection set. Do not retroactively replace trials or reset budgets to conceal that difference.
```
