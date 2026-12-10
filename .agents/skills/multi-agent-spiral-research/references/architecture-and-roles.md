# Architecture & Role Boundaries (`1 Root + N Specialists`)

## 1. Core Principle: Asymmetric Separation of Duties

Single-agent research often mixes hypothesis ideation, code writing, ledger execution, and self-review inside one context window—creating both **confirmation bias** and **context bloat**. Conversely, unconstrained multi-agent swarms cause **merge conflicts, duplicate MySQL writes, stale worktrees, and unverified shortcuts**.

The `1 Root + N Specialists` pattern solves both problems through strict asymmetric boundaries:

```mermaid
flowchart TD
    User["User Goal & Constraints"] --> Root["Root Agent (Dispatcher, Auditor, Integrator)"]
    Root -->|"Gate-1 Brief (Read-Only, worktree)"| Proposer["Specialist A: Gate-1 Proposer"]
    Proposer -->|"proposal.md + feature-audit.json"| Root
    Root -->|"Cross-Audit, Fix Typos, Merge & Delete Worktree, Commit"| Main["main (Clean Committed Baseline)"]
    Main -->|"Gate-2 Brief (Single Writer, shared)"| Executor["Specialist B: Production Write Owner"]
    Executor -->|"Code, Tests, Rust Runs, 45 Reviews, Closeout"| Root
    Root -->|"Independent client.ps1 verify, Diff Audit, Commit"| Ledger["Updated Spiral Ledger & Wallclock Log"]
    Ledger -->|"Wallclock >= 3x-10x Cross-Lane Opportunity?"| PerfCheck{"Per-Round 10x Check"}
    PerfCheck -->|"Yes (Payback Verified)"| Engineer["Specialist C: Cross-Lane Speedup Engineer"]
    Engineer -->|"Bit-Exact A/B + Counterexamples"| Root
    PerfCheck -->|"No (Near Physical/O2 Floor)"| Root
```

## 2. Exact Role Contracts

### A. Root Agent (Dispatcher, Dual-Gate Auditor & Integrator)
- **Workspace**: Main repository checkout (`main`).
- **Owns**:
  - Translating empirical ledger outcomes (both leads and falsifications) into the next round's high-contrast hypotheses.
  - **Gate-1 Sign-Off**: Verifying every claim in the Proposer's `proposal.md` and `feature-audit.json` before authorizing any backtest.
  - **Worktree Hygiene**: Copying ONLY approved artifacts from any `worktree` into `main`, verifying SHA-256 hashes, and **immediately removing** the `worktree` and its `t3/*` branch.
  - **Gate-2 Sign-Off**: Running independent `ops/backtest_service/client.ps1 verify` on representative primary cohorts AND pooled supplement runs, verifying protected `program_identity()` hashes, auditing code diffs, and deciding Option B / live nomination / `precommitment.py`.
  - **Milestones & Evolution**: Updating central progress docs, cross-round wallclock ledgers, committing via `ops/verify_gate.ps1` (never `--no-verify`), and updating this skill's `references/` + `CHANGELOG.md`.
- **Forbidden**:
  - Never rubber-stamp a proposer's draft without programmatic cross-checks (especially when using lower-cost models).
  - Never poll running delegates (`task_status`, `sleep`, watchers); rely on event-driven wakeup.
  - Never run a financial backtest concurrently with a delegated write owner.

### B. Mode A Gate-1 Proposer (Read-Only Research Specialist)
- **Isolation**: Always `isolation: "worktree"`.
- **Model Routing**: Honor user-specified provider/model; otherwise use a high-reasoning model because **Root audits every factual claim and SHA before sign-off**.
- **Allowed Output**: ONLY `reports/<round-draft-dir>/proposal.md` and `reports/<round-draft-dir>/feature-audit.json` inside its worktree.
- **Forbidden**:
  - Zero edits to `src/`, `rust/`, `ops/`, `tests/`, `docs/`.
  - Zero funded accounts, theory accounts, market packs, forward return calculations, MySQL writes, or Git commits.
  - Close-only audits must use `output=None, theory=None` and return empty seat lists so native runtime grids stay `{}`.

### C. Mode A Gate-2 Executor (Single Production Write Owner)
- **Isolation**: `isolation: "shared"` (the main checkout, starting from a clean committed Gate-1 sign-off `HEAD`).
- **Model Routing**: High-reliability engineering/execution model as authorized by the user (e.g., `codex / gpt-6.2-astra` `xhigh`).
- **Allowed Output**: Pure lane selector module (`src/quant_research_signals/...`), pre-registration unit tests, independent identity observer, central task execution + default Rust service runs + 100% economic reviews + central closeout + NAS readback + `reports/<task_id>/` + `D:\cleanup\<task_id>`.
- **Forbidden**:
  - Never modify protected `program_identity()` files or Rust builds unless explicitly authorized in a separate engineering sprint.
  - Never commit to Git (leave clean uncommitted deliverables for Root Gate-2 audit).
  - Never run `precommitment.py` without Root Gate-2 verification (even on an apparent target hit).
  - Never kill or disturb external host processes; pause cleanly and ask Root via `t3_pending_request` if a contract conflict or RAM headroom breach occurs.

### D. Mode B Blind-Box MCP Proposer (Parallel Orthogonal Explorer, `R104+`)
- **Isolation**: Always `isolation: "worktree"`, paired with a dedicated temporary MCP server (`blind-<cid>`) bound to one campaign ID and one random 32-byte key stored outside the repo.
- **Model Routing**: Mix providers across parallel tracks when authorized (e.g., `2 × Codex Astra xhigh + 2 × OpenCode Astra xhigh` across 4 orthogonal tracks) to maximize throughput and avoid single-provider throttling.
- **Allowed Output**: ONLY `reports/<round-dir>/<cid>-proposer-log.md` inside its worktree, plus strictly blind MCP calls (`oracle_describe_schema`, `oracle_budget_status`, `oracle_submit`, `oracle_get_feedback`, `oracle_submit_wave`).
- **Forbidden**:
  - Zero calls to any other track's `blind-*` MCP server.
  - Zero shell commands, zero repository/git/database/env reads, zero calendar/ticker inference, zero Git commits.

### E. Performance Auditor / Cross-Lane Engineer (On-Demand Specialist)
- Triggered only when the per-round wallclock check identifies a genuine multi-fold (ideally 3×–10×) **cross-lane reusable** speedup opportunity.
- **Read-only audit** may run in an isolated `worktree` (even while another research step is idle); **implementation** runs as a pure engineering task (NO central research task, NO production research MySQL writes) in `shared` with zero concurrent research writers.

## 3. Concurrency & Worktree Rules

1. **Mode A Sequential Gate-1 → Gate-2 per lane**: Never start Gate-2 before Gate-1 is signed off and committed on `main`.
2. **Mode B Parallel Blind Tracks (`2–4` concurrent)**: Up to 4 orthogonal blind Proposers may run simultaneously in separate worktrees, each bound to its own campaign ID, key file, and `blind-<cid>` MCP server, sharing the single local Rust queue while keeping free host RAM `>= 6.00 GiB` (verify headroom before launch: ~1.2 GiB per Main-Board MCP process, ~0.8 GiB per 1,878-ETF process, ~0.2 GiB per 17-ETF process).
3. **At most one writer in `shared`**: Never have two agents editing files or running `ops/verify_gate.ps1` / `git commit` simultaneously in `shared`.
4. **Always commit before spawning a `worktree`**: `isolation: "worktree"` branches from `HEAD`; commit baseline fixes/docs on `main` first so child worktrees inherit the exact code.
5. **Clean up every `worktree` and temporary MCP server immediately**:
   - On completion: unregister temporary `blind-<cid>` MCP via `t3_mcp_server_update(server=null)`, copy approved deliverables, verify SHA-256, run `git worktree remove --force <path>` and `git branch -D <branch>`, verify `git worktree list` shows ONLY the main checkout.
   - On failure/cancellation: remove the partial worktree, branch, and any unused MCP server immediately.
6. **Handling `t3_pending_request` interruptions**:
   - Read both `t3_pending_request(action="read")` AND `t3_thread_read(threadId=...)` in parallel to see full technical context.
   - Answer directly via `t3_pending_request(action="respond")` when the decision is within Root's Gate-1/Gate-2 scope (e.g., written amendment for same-window warmup disclosure); escalate concisely to the user when it involves external host processes, user policy changes, or scope pivots.
