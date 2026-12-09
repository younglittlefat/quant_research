---
name: multi-agent-spiral-research
description: >-
  Orchestrate sustained multi-round spiral research in any registered quant-research
  lane using one Root dispatcher/auditor agent coordinating multiple specialist
  agents (read-only proposer in an isolated worktree, single production write owner
  in the shared checkout, and optional performance/engineering auditor). Trigger
  when the user asks for multi-agent spiral improvement, dual-gate research
  orchestration, or sustained iterative optimization across any lane with explicit
  multi-agent collaboration authorization.
---

# Multi-Agent Spiral Research (`1 Root + N Specialists`)

A lane-agnostic, model-agnostic orchestration runbook for running high-rigor, self-evolving spiral research where **one Root agent** owns direction, dual-gate auditing, integration, Git milestones, and evolution, while **specialist agents** handle read-only pre-backtest design/auditing and single-owner production execution.

> **Authority boundary**: Financial correctness, anti-lookahead governance, default Rust service dispatch, central MySQL authority, and lane-specific contracts remain governed by `AGENTS.md`, `continuous-lane-research`, and the target lane's own contract/skill. This skill adds the **multi-agent collaboration, dual-gate audit, per-round wallclock evolution, and self-evolution layer** on top of them.

## When to Activate & Prerequisites

1. **Explicit multi-agent authorization**: Follow `AGENTS.md` — stay single-Root unless the user authorizes multi-agent collaboration. Honor user-specified provider/model assignments; call `orchestrator_capabilities` once per thread before the first `delegate_task`.
2. **Confirm lane & baseline**: Identify the lane in `lanes/adapters.py::REGISTRY`, read its lane contract + `continuous-lane-research` + current spiral progress ledger, and check `git status` / `git worktree list` before dispatching.
3. **Never run two production writers concurrently**: At most **one** production write owner operates in the shared checkout per lane; read-only researchers always run in `isolation: "worktree"`.

## Role Topology (1 Root + Specialists)

Detailed role boundaries, model routing, and conflict-prevention rules: [references/architecture-and-roles.md](./references/architecture-and-roles.md).

| Role | Isolation | Write Scope | Core Responsibilities |
|---|---|---|---|
| **Root (Dispatcher & Auditor)** | Shared checkout (`main`) | Docs, sign-offs, small review fixes, Git commits | Sets round hypotheses from prior ledger evidence; executes **Gate-1** pre-backtest audit & sign-off; merges & immediately deletes proposer worktrees; executes **Gate-2** independent `client.ps1 verify` & ledger audit; runs mandatory per-round **10× wallclock check**; commits milestones (`ops/verify_gate.ps1`); evolves rules/tests/skill. |
| **Gate-1 Proposer (Read-Only Specialist)** | `isolation: "worktree"` | ONLY `reports/<draft-dir>/{proposal.md, feature-audit.json}` | Bounded central history search; designs 5 orthogonal pre-return pairs with strict single-axis W2; runs strictly close-only (`output=None, theory=None`, empty grid `{}`) feature, coverage, divergence, and static affordability audits. **Zero** code edits, **zero** backtests/forward returns, **zero** MySQL/Git writes. |
| **Gate-2 Executor (Single Production Write Owner)** | `isolation: "shared"` | Pure signal module, unit tests, observer, `reports/<task_id>/` | Implements pure selectors & pre-registration unit tests; claims central task; executes 4-world verification, blind ledger, default Rust service primary + pooled supplements, zero-exclusion audit, 100% economic reviews, central closeout, NAS readback, `D:\cleanup`, and `ops/verify_gate.ps1`. **No** Git commit; **no** `precommitment.py` without Root Gate-2 approval. |
| **Performance Auditor / Engineer (Optional)** | Read-only in `worktree` or single owner in `shared` | Audit report or cross-lane public `src/`/`ops/` | Triggered by per-round wallclock check when a major bottleneck appears; prioritizes **cross-lane reusable** public layers (`continuity/`, `signal_runtime/`, `ops/backtest_service/`), preserves `program_identity()` / O2 reuse, proves bit-exact A/B + failure counterexamples. |

## The 7-Step Spiral Research Loop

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
   - Whenever a **second** occurrence of a failure mode, audit catch, or bottleneck appears, codify the defense permanently in `src/`/`ops/`/`tests/` (never repeated ad-hoc scripts), append a dated entry to this skill's [CHANGELOG.md](./CHANGELOG.md), and update the relevant file under `references/`.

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
