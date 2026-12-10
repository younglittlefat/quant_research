---
name: multi-agent-spiral-research
description: >-
  Orchestrate sustained multi-round spiral research in any registered quant-research
  lane using one Root dispatcher/auditor agent coordinating specialist agents in
  either White-Box Sequential Dual-Gate mode (1 read-only proposer + 1 production
  write owner) or Blind-Box Parallel Multi-Track Wave mode (1 Root + K orthogonal
  MCP-isolated blind proposers). Trigger when the user asks for multi-agent spiral
  improvement, dual-gate research orchestration, parallel blind-oracle spirals, or
  sustained iterative optimization with explicit multi-agent authorization.
---

# Multi-Agent Spiral Research (`1 Root + N Specialists`)

A lane-agnostic, model-agnostic orchestration runbook for high-rigor, self-evolving spiral research where **one Root agent** owns direction, auditing, integration, Git milestones, and evolution, while **specialist agents** execute strictly isolated research or production tasks.

> **Authority boundary**: Financial correctness, anti-lookahead governance, default Rust service dispatch, central MySQL authority, and lane-specific contracts remain governed by `AGENTS.md`, `continuous-lane-research`, and the target lane's own contract/skill. This skill adds the **multi-agent collaboration (White-Box Sequential & Blind-Box Parallel), audit gates, wallclock evolution, and regression-locked self-evolution layer**.

## Choose Operating Mode

| Mode | When to Use | Topology | Write/Isolation Rule |
|---|---|---|---|
| **Mode A: White-Box Sequential Dual-Gate** | Formal production lane rounds with central task delivery, passive O2 reuse, and white-box feature audits (`R89–R103` pattern) | `1 Root + 1 Gate-1 Proposer (worktree) + 1 Gate-2 Executor (shared)` | Sequential Gate-1 → Gate-2; at most **one** writer in `shared` |
| **Mode B: Blind-Box Parallel Multi-Track Wave** | True zero-date/zero-ticker blind exploration via `BlindOracle` MCP (`R104+` pattern) across orthogonal mechanism families or pools | `1 Root + K (2–4) Orthogonal Blind Proposers (worktree, MCP-only)` | Each Proposer gets its own `blind-<cid>` MCP server & random 32B key; zero repo/shell access; only writes its proposer log |

## When to Activate & Prerequisites

1. **Explicit multi-agent authorization**: Follow `AGENTS.md` — stay single-Root unless the user authorizes multi-agent collaboration. Honor user-specified provider/model assignments; call `orchestrator_capabilities` once per thread before the first `delegate_task`.
2. **Confirm lane & baseline**: Identify the lane in `lanes/adapters.py::REGISTRY` (or `BlindOracle` adapter), read its contract + current spiral progress ledger, and check `git status` / `git worktree list` / available RAM (`>= 6.00 GiB`) before dispatching.
3. **Never run two production writers concurrently**: At most **one** writer operates in `shared` (`main`); all proposers/auditors run in `isolation: "worktree"`.

## Role Topology (1 Root + Specialists)

Detailed role boundaries, provider-diverse routing, and conflict-prevention rules: [references/architecture-and-roles.md](./references/architecture-and-roles.md).

| Role | Isolation | Write Scope | Core Responsibilities |
|---|---|---|---|
| **Root (Dispatcher & Auditor)** | Shared checkout (`main`) | Docs, sign-offs, small fixes, MCP setup/teardown, Git commits | Sets round hypotheses & orthogonal tracks; executes Mode A Gate-1/Gate-2 OR Mode B init/`--preflight`/`closeout_batch.py`/unseal audit; verifies Observatory `8788`; deletes worktrees immediately; runs per-round **10× wallclock check**; locks every real failure mode into permanent regression tests + skill updates; commits via `ops/verify_gate.ps1`. |
| **Mode A Gate-1 Proposer** | `isolation: "worktree"` | ONLY `reports/<draft-dir>/{proposal.md, feature-audit.json}` | Bounded central history search; 5 orthogonal pairs with strict single-axis W2; strictly close-only (`output=None, theory=None`, `{}`) audits. Zero code/MySQL/Git writes. |
| **Mode A Gate-2 Executor** | `isolation: "shared"` | Pure signal module, unit tests, observer, `reports/<task_id>/` | Implements selectors + unit tests; claims central task; executes 4-world verification, Rust primary + pooled supplements, 100% economic reviews, closeout, NAS readback, `D:\cleanup`, `ops/verify_gate.ps1`. No Git commit; no `precommitment.py` without Root approval. |
| **Mode B Blind-Box Proposer** | `isolation: "worktree"` | ONLY `reports/<batch-dir>/<cid>-proposer-log.md` | Purely blind MCP exploration via `oracle_submit_wave` (3–5/wave) within its assigned orthogonal mechanism family; exact V2 replays (no duplicates); zero repo reading, zero shell, zero date/ticker inference. |
| **Performance Auditor / Engineer (Optional)** | `worktree` (audit) / `shared` (impl) | Audit report or cross-lane public `src/`/`ops/` | Triggered when wallclock check shows a real 3×–10× cross-lane gain; preserves `program_identity()` / O2 reuse; proves bit-exact Parquet A/B + failure counterexamples. |

## Mode A: 7-Step White-Box Sequential Loop

Repeat until the lane's target criteria are satisfied and prospectively pre-committed, or a hypothesis family is rigorously proved exhausted/blocked:

1. **Synthesize Prior Evidence & Define Next Round's Hypotheses (Root)**
   - Extract both **positive leads** (including W2 plateau/edge signals, stress resilience, early-window behavior) and **clean falsifications** (never re-test falsified mechanisms without a stated structural change).
   - Keep warmup/cadence parameters (`lookback`, `step`, passive declarations) aligned with prior promoted controls unless intentionally testing a horizon shift.
2. **Dispatch Gate-1 Read-Only Proposal & Close-Only Audit (Proposer in `worktree`)**
   - Use template A in [references/delegation-prompt-templates.md](./references/delegation-prompt-templates.md).
   - **Never poll** a running delegate (`task_status`, `sleep`, watchers); wait for completion wakeup.
3. **Execute Root Gate-1 Cross-Audit, Sign-Off & Worktree Cleanup (Root)**
   - Run every check in [references/gate1-and-gate2-checklists.md](./references/gate1-and-gate2-checklists.md#gate-1-pre-backtest-audit-checklist).
   - Catch & fix small factual/formatting defects directly (e.g., `C5` carry-forward lower bound, truncated SHA strings in Markdown tables, cross-axis W2, peer-control function-name collisions) and verify programmatically against `feature-audit.json`.
   - Copy ONLY the approved draft files into `main`, **immediately delete** the temporary `worktree` and `t3/*` branch (`git worktree remove --force` + `git branch -D`), record Root Decisions in the spiral progress doc, and commit cleanly via `ops/verify_gate.ps1`.
4. **Dispatch Gate-2 Formal Execution (Single Write Owner in `shared`)**
   - Use template B in [references/delegation-prompt-templates.md](./references/delegation-prompt-templates.md).
   - Pre-authorize contract-triggered W2/LOO/concentration supplements explicitly in the brief so pooled execution runs uninterrupted.
   - If the executor raises a pre-funding conflict or workstation headroom alert (`t3_pending_request`), read the full thread context (`t3_thread_read`) before issuing a written Root ruling or escalating external-process issues to the user.
5. **Execute Root Gate-2 Independent Verification & Milestone Commit (Root)**
   - Run every check in [references/gate1-and-gate2-checklists.md](./references/gate1-and-gate2-checklists.md#gate-2-post-execution-independent-audit-checklist), including independent `ops/backtest_service/client.ps1 verify` on representative primary cohorts AND pooled supplement runs, protected `program_identity()` SHA checks, and diff review.
   - Update the spiral progress doc and cross-round wallclock ledger; commit cleanly via `ops/verify_gate.ps1` (**never** `--no-verify`).
   - **Stop / Pre-commit fork**: If any candidate satisfies all target + zero-lookahead criteria, verify independently, register `src/quant_research/core/precommitment.py` bound to the Git SHA & MySQL timestamp, and STOP the spiral.
6. **Mandatory Per-Round 10× Wallclock & Efficiency Check (Root)**
   - Follow [references/wallclock-and-self-evolution.md](./references/wallclock-and-self-evolution.md).
   - Inspect `final_timing.overview[].wall_breakdown`, `order_signals`, pooled supplement time, central review/delivery time, and RAM/worker headroom.
   - Honestly distinguish real 3×–10× cross-lane software gains from physical/O2-reuse floors. Only pause research for an engineering sprint when the payback (`ceil(F/S)` rounds) is clear and cross-lane reusable; otherwise log the observation and advance immediately to Step 1 of the next round.
7. **Self-Evolution Closeout (Root)**
   - Whenever any real failure mode, audit catch, or bottleneck occurs, codify the defense permanently in `src/`/`ops/`/`tests/` (with a concrete regression test before the next round starts!), append a dated entry to this skill's [CHANGELOG.md](./CHANGELOG.md), and update `references/`.

## Mode B: 6-Step Blind-Box Parallel Multi-Track Wave Loop (`R104+`)

Use when exploring new signal families under strict zero-date / zero-ticker anti-leakage isolation (`BlindOracle` MCP):

1. **Freeze Orthogonal Tracks, Keys & Decoupled Base (Root)**:
   - Partition `2–4` parallel tracks orthogonally across **asset pool × mechanism family × rebalance cadence × concentration**; carry forward exact lane `c5_baseline`.
   - Generate independent 32-byte random keys **outside the repo** (`scratch/<round>_keys/`); freeze `base_policy: "broad_liquid_20"` (NEVER let a narrow coupled high-turnover Base distort `excess_cagr_band`), `finalist_rank_by` (`excess_cagr_band` or `excess_sharpe`), and `BLIND_ORACLE_SUPPLEMENT_REF` (for Main-Board 2010–2017 early V3).
   - Register temporary per-track MCP servers via `t3_mcp_server_update` including `${MYSQL_*}` placeholders (required for env-sanitizing clients like Codex) and run `python -m ops.blind_oracle.mcp_server --campaign <cid> --preflight` before launching any Proposer!
2. **Dispatch Orthogonal Blind Proposers in Parallel (`worktree`, MCP-only)**:
   - Use Template D in [references/delegation-prompt-templates.md](./references/delegation-prompt-templates.md) with verbatim `sandbox.py` grammar, `fillna(..., -999)` negative-score guard, and V2 deduplication rule; **never poll** running delegates.
   - Each Proposer explores via `oracle_submit_wave` (3–5 hypotheses/wave) and finishes with exact-match V2 replays.
3. **Teardown MCP Endpoints & Worktrees Immediately on Each Completion (Root)**:
   - Unregister each finished `blind-<cid>` MCP server (`t3_mcp_server_update(server=null)`), copy its proposer log into `reports/<round-dir>/`, and delete its worktree + `t3/*` branch immediately.
4. **Mechanical Closeout & Real-Account Diagnostic Audit (Root)**:
   - For batches with `>= 1` V2 pass: run `python -m ops.blind_oracle.closeout_batch --campaign <cid> --out reports/<round-dir>/<cid>` (seals, runs one-shot V3-Early & V3-Recent, verifies every Rust account table).
   - For batches with `0` V2 passes (`NO_FINALISTS`): export `audit-export.json` and inspect real V1 vs V2 Rust `daily_equity` (`cagr`, `sharpe`, **`average_exposure`**) to diagnose whether failures are genuine alpha falsifications or structural bugs (e.g. cash-tie / Base distortion).
5. **Observatory & Governance Verification (Root)**:
   - Verify unsealed batches render cleanly on `http://127.0.0.1:8788/#blind-research` (including benchmarks, exposure, proposer logs, and zero banned non-institutional terms). Strictly separate research ceiling findings from live replacement eligibility (`C1–C10` + user nomination).
6. **Regression-Lock & Commit (Root)**:
   - Turn every newly discovered trap into a permanent `src/` fix + pytest regression test, update the spiral ledger & skill `CHANGELOG.md`, and commit cleanly through `ops/verify_gate.ps1`.

## Non-Negotiable Operational Guardrails

- **Environment & Storage**: Always set `$env:BT_ARCHIVE_ROOT = '\\FNOS\quant\backtesting_archive'` and `PYTHONPATH` to the active checkout's `src` + root; preserve frozen JSON verbatim via Python; NAS MySQL + archive is the sole production authority.
- **Workstation Headroom**: Respect the active RAM reserve redline (currently **6.00 GiB** available RAM in `resource_governor.py` & `dynamic_stock_orders.py`, max 4 background workers, BLAS single-threaded). **Never** kill or interfere with external/user processes; pause cleanly and ask the user if external memory pressure breaches the floor.
- **Context & Quota Hygiene**: Batch independent reads/edits/checks in parallel per turn; keep main-thread summaries concise (never dump multi-megabyte raw logs into context); rotate to a fresh top-level thread after major multi-round milestones once progress is persisted to Git & `docs/`.

## References & Changelog

- [Architecture & Role Boundaries](./references/architecture-and-roles.md)
- [Gate-1 & Gate-2 Audit Checklists](./references/gate1-and-gate2-checklists.md)
- [Wallclock 10× Optimization & Self-Evolution Protocol](./references/wallclock-and-self-evolution.md)
- [Lane-Agnostic Delegation Prompt Templates](./references/delegation-prompt-templates.md)
- [Skill Changelog](./CHANGELOG.md)
