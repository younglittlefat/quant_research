# Gate-1 & Gate-2 Independent Audit Checklists

Every check below exists because a real defect was either caught in production (`R89`–`R102`) or prevented before funding. Root must verify each item programmatically—never trust prose summaries alone.

---

## Gate-1: Pre-Backtest Audit Checklist (Before Signing Off & Deleting Proposer Worktree)

Run these checks in **one parallel batch** (read full `proposal.md` + run one Python verification script on `feature-audit.json` & worktree status):

### 1. Boundary & Integrity Checks
- [ ] `git -C <worktree> status --short` shows **ONLY** `reports/<draft-dir>/` (zero modifications to `src/`, `rust/`, `ops/`, `tests/`, `docs/`).
- [ ] Zero Git commits created in the worktree (`git -C <worktree> rev-parse HEAD` equals main `HEAD`).
- [ ] SHA-256 of `proposal.md` and `feature-audit.json` match the proposer's report.
- [ ] `feature-audit.json` confirms `funded_accounts == 0`, `theory_accounts == 0`, `forward_returns == 0`, `mysql_writes == 0`, `runtime_grids_empty == true` (all native grids `{}`).

### 2. Universe, Warmup & Passive-Reuse Checks
- [ ] Universe projection matches user mandate verbatim (e.g., `boards: ["main"]` with `excluded_board_prefix_hits == 0` for STAR `688*`/`689*` and ChiNext `300*`/`301*`).
- [ ] Daily eligible & close-buyable widths reconcile **100%** (`0` mismatches) against the pinned lane baseline across all calendar dates.
- [ ] **Warmup alignment check (R101 lesson)**: Verify `lookback` matches promoted historical controls (e.g., `lookback=60`) unless intentionally testing a longer horizon; if changed, explicitly document that cross-round early-window warmup differences are expected.
- [ ] **Programmatic Markdown-vs-JSON passive table check (R102 lesson)**: Parse every row of the `passive_references` table in `proposal.md` and assert **100% character-for-character equality** (run ID, trial ID, 64-char definition SHA-256, 64-char archive SHA-256) against both `feature-audit.json` AND the origin handoff! *(Caught a 57-char truncated SHA in R102 line 93!)*
- [ ] Protected `program_identity()` files and installed Rust build SHA-256 match the live checkout verbatim.

### 3. Experimental Design & W2 Anti-Leakage Checks
- [ ] **5 distinct orthogonal pairs**: Every pair isolates one clear pre-return increment against an exact direct control (promoted parent or matched same-core control).
- [ ] **Strict single-axis W2 (R98 lesson)**: Each W2 lower/upper endpoint varies strictly ONE numeric threshold while holding all other parameters and the direct control fixed.
- [ ] **10 distinct function names (R100 lesson)**: Every candidate and every control declares a distinct registered selector function identity so W2 overrides can never leak to a peer control.
- [ ] **Non-zero cold-seat divergence**: Every candidate differs from its control AND from both W2 lower/upper endpoints on a substantial fraction of formations (zero silent aliases).
- [ ] **100% static affordability**: Every selected seat across all primary/control AND W2 cohort-role cells passes the lane's lot-size / minimum-order static screen (for variable-seat regime rules, prefer integer seat-count scaling `k_active in 0..K` at fixed `1/K` per occupied seat rather than fractional down-weighting that breaks 1-lot affordability).
- [ ] **Blind-span activity**: Every arm (especially regime/cash-scaling arms) shows documented non-degenerate activity on the blind-ledger span (e.g., `cash_start_2024` 42-session span).
- [ ] **Programmatic pair-row parser check (R103 lesson)**: Import `quant_research.continuity.formed_service_delivery._stock_pair_row` and assert that every candidate pair `(role, [control])` matches at least one Markdown table row in `proposal.md` (`label` strictly `` `TSxx-01 / 01C` `` or `` `TSxx-01 / TSxx-01C` `` with **no trailing text** inside column 0). *(Caught trailing `, K=5 — ...` inside column 0 of R103 `proposal.md` before funding!)*

### 4. Governance Carry-Forward & Sign-Off
- [ ] **Exact `C5` carry-forward (R101 lesson)**: Cross-check the `C5` lower bound in `proposal.md` against the **immediately preceding round's** `diagnostics.json` (not two rounds ago!). Correct any typo explicitly in Root's Gate-1 sign-off record.
- [ ] Confirm `C6 = 0` (zero date- or security-specific patches), `next_round` matches central handoff, `pending_trials == {}`, `lease == null`.
- [ ] Copy approved files to `main`, verify SHA-256s, **delete worktree + branch**, record Root Decisions (including explicit pre-authorization for contract-triggered W2/LOO/concentration supplements), and commit cleanly.

---

## Gate-2: Post-Execution Independent Audit Checklist (Before Committing Round Closeout)

Run these checks in **one parallel batch** after the single production write owner completes execution:

### 1. Independent Service Receipt Verification
- [ ] Set `$env:BT_ARCHIVE_ROOT = '\\FNOS\quant\backtesting_archive'` and run `ops/backtest_service/client.ps1 verify <run_id> <trial_id> <definition_sha256>` directly from Root on:
  - Representative primary cohorts (at minimum: main continuous cohort, early validation cohort, and latest stress/annual cohort), AND
  - Every Tier-A pooled supplement run (`client.ps1 status <run_id>` → `verify`).
- [ ] Assert every receipt returns `formation_authenticated: true`, expected `verified_accounts`, exact accepted Rust `build_sha256`, and matching archive SHA-256.

### 2. Code, Protected Identity & Exclusion Audits
- [ ] Inspect `git status --short` and `git diff` on any modified core/ops files (confirm zero unauthorized edits and zero stray temp files).
- [ ] Hash-check protected `program_identity()` runtime files (`Get-FileHash -Algorithm SHA256`) to confirm zero drift.
- [ ] Confirm `0` fresh passive accounts (100% native O2 passive reuse verified).
- [ ] Confirm `0` excluded-board/excluded-instrument rows across ALL target, order, fill, and position tables (primary + supplements).
- [ ] Confirm 4-world verification (`normal`, full physical prefixes, U6 rename+reverse, U7 shift, U1 future invariance + past sensitivity) and native Rust blind-ledger check (`0.00` max abs diff).
- [ ] Confirm promoted control / alias ledger equality across all cohorts (or documented written Root amendment if warmup differed).

### 3. Scientific & Closeout Completeness
- [ ] Verify `closeout.json` shows `task_status == "completed"`, `N >= 5, M == R`, `ready == true`, NAS archive readback SHA verified, and `cleanup-map.json` recorded under `D:\cleanup\<task_id>`.
- [ ] Verify unrounded target criteria (e.g., Option B continuous CAGR, independent annual weighted return, 2× cost, +1d delay, paired excess vs `C3` SE, early vs EW, W2 mean, LOO excess, concentration probe, `C1–C10`, live `A+C`).
- [ ] Verify `ops/verify_gate.ps1` passed cleanly under **default environment** (no leaked custom concurrency env vars!).
- [ ] Update spiral progress doc + cross-round wallclock ledger, commit cleanly via `ops/githooks/pre-commit` (`ops/verify_gate.ps1`, **never** `--no-verify`).
- [ ] **Prospective pre-commitment gate**: If (and ONLY if) a candidate passes all target criteria after Root's independent audit, register via `src/quant_research/core/precommitment.py` bound to the committed Git SHA and MySQL timestamp, and stop the spiral.

---

## Mode B: Blind-Box MCP Spiral Pre-Launch & Closeout Checklist (`R104+` Lessons)

Every item below prevents a concrete failure caught during R104 (`r104a–d`):

### 1. Pre-Launch Checklist (Before Dispatching Any Blind Proposer)
- [ ] **Independent external keys**: Generate one 32-byte random key per campaign strictly **outside** the Git repository (`scratch/<round>_keys/<cid>.key`).
- [ ] **Decoupled benchmark (`R104-A/B` lesson)**: Freeze `"base_policy": "broad_liquid_20"` for Main-Board and Broad-ETF campaigns so the engineering `Base` stays fixed at `step=20, top_k=min(50, N)` and can NEVER be gamed into a `-30%/yr` strawman by high-turnover candidates.
- [ ] **Carry-forward `C5` & early supplement**: Set honest `c5_baseline` from prior lane total, and bind `BLIND_ORACLE_SUPPLEMENT_REF` (M0b manifest) for all Main-Board campaigns so V3-Early covers `2010–2017` with M0c/M0d adjudications.
- [ ] **Env-sanitized MCP `--preflight` (`R104-A/C` Codex lesson)**: Register temporary `blind-<cid>` MCP servers with explicit `${MYSQL_HOST}`, `${MYSQL_PORT}`, `${MYSQL_USER}`, `${MYSQL_PASSWORD}`, `${MYSQL_DATABASE}`, `${MYSQL_CHARSET}` placeholders (NEVER plaintext secrets!) and verify `python -m ops.blind_oracle.mcp_server --campaign <cid> --preflight` exits `0` before dispatching any Proposer.
- [ ] **Exact sandbox grammar & negative-score guard in brief (`R104-B` lesson)**: Include exact `sandbox.py` ops, explicit `fillna(..., -999)` (or positive offset) warning for negative/reversal scores so missing features never tie at `0.0` and drop the portfolio to `0.9%` exposure, and explicit V2 deduplication check.
- [ ] **Live lockbox check**: Confirm new open campaigns render on `http://127.0.0.1:8788/api/blind-research/batches` as `phase: "open"` with zero leaked `market`, `vaults`, `menu`, or `receipt` fields.

### 2. Post-Completion Closeout & Audit Checklist
- [ ] **Immediate MCP & worktree teardown**: Unregister each finished `blind-<cid>` via `t3_mcp_server_update(server=null)`, copy its proposer log to `reports/<round-dir>/`, and remove its worktree + `t3/*` branch.
- [ ] **Automated verified closeout (`>= 1` finalist)**: Run `python -m ops.blind_oracle.closeout_batch --campaign <cid> --out reports/<round-dir>/<cid>` and verify `CLOSEOUT_EC == 0`, `formation_authenticated == true`, `scope == "engineering"`, and exact `V1 / V3-Early / V3-Recent` Rust metrics.
- [ ] **Real-account diagnostic for `0`-finalist batches (`R104-A/B` lesson)**: Export `audit-export.json` and read verified Rust `daily_equity` for all V1/V2 pairs, explicitly checking **`average_exposure` (`1 - cash_cny / nav_cny`)** and **`base` CAGR** to separate true alpha falsifications from cash-tie or Base-coupling bugs.
- [ ] **Observatory & terminology verification**: Confirm all unsealed batches + proposer logs display cleanly in `http://127.0.0.1:8788/#blind-research`, and keep `test_observatory_blind_ui_uses_institutional_terminology_only` green (zero `战役/决赛者/封榜/拆封/黑箱/神谕`).
- [ ] **Regression-lock every new incident**: Before launching the next spiral round, fix any newly discovered structural trap in `src/`/`ops/` and add a pytest regression test so it cannot recur.
