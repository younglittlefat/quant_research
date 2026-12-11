# Wallclock 10× Optimization & Self-Evolution Protocol

## 1. Mandatory Per-Round Wallclock 10× Check

After **every** round closes, Root must inspect both **machine wallclock** and **end-to-end workflow wallclock** before starting the next round:

1. Read `final_timing.overview[].wall_breakdown` (from `research task-progress --lane LANE --clock` and `gate2-handoff.md`), separating:
   - `queue_wait`,
   - `machine` (especially `largest_machine_stage`, e.g., `order_signals`, `order_replay`, `order_audit`, `economic_review_register`, `delivery_register`),
   - `unclassified` (client preparation, 4-world verification, human/approval pauses),
   - `failed_or_rework_overlap_seconds`,
   - Host headroom: peak governed workers, peak process-tree RSS, and minimum sampled available RAM.
2. **Distinguish 4 root causes** before proposing any optimization:
   - **Scale growth** (e.g., switching from 1,878 ETFs / 58.6 MB to 5,482 A-shares / 1.47 GB),
   - **Redundant repeated work** (e.g., 12 serial W2/LOO supplement jobs re-forming the same market, 45× redundant disk/SHA scans, serial 5-candidate central delivery calls),
   - **Single-pass algorithm overhead** (Python loops vs vectorized NumPy/Arrow),
   - **I/O & archive overhead** (repeated hashing/copying of identical immutable bytes).
3. **Honest 10× boundary test & payback (`ceil(F/S)`)**:
   - Do **not** invent fake 10× claims or pause research for marginal 10%–20% tweaks.
   - If a change touches `program_identity()` and invalidates O2 passive reuse, compute the one-time refresh cost `F` vs per-round savings `S` (`ceil(F/S)` rounds to break even) and require explicit Root approval.
   - If the round is already near its physical / O2-preserving floor (e.g., R100/R101 active time `~27 min`, machine `~11.2 min`, well-balanced stages), log the conclusion in the cross-round wallclock ledger and **continue research immediately**.

## 2. Cross-Lane Reusability Priority Rule

For an approved optimization, freeze the workload and original implementation before editing. Measure at least three **ABBA** blocks (A=original, B=optimized), with identical CPU placement, numeric threads and OS/cache policy; create a fresh operation-local reader for every arm. Report all samples, CPU/wall time, read/decode counts, output equality and memory observations. Keep stage timings separate from full-operation timings. Do not flush production caches or extrapolate a repeated-file speedup to the entire research round. Performance regression tests should assert the eliminated work count and real failure cases (changed digest/size, corrupt second path, caller mutation, next-operation tampering); avoid flaky CI time thresholds.

R107 showed that final acceptance requirements arriving late caused repeated packaging and report repair. Initial briefs now carry the final delivery contract. Machine evidence cannot retrospectively measure a human/Agent workflow speedup: record subsequent same-scope preparation, execution, review, archive and rework spans before claiming tenfold end-to-end improvement. See [R107 optimization and ABBA evidence](../../../../reports/r107-wallclock-opt-20261211/README.md).

When an engineering optimization IS approved:
1. **Highest priority goes to cross-lane reusable public infrastructure**:
   - Central session / atomic delivery batching → `src/quant_research/continuity/` (`session.py`, `formed_service_delivery.py`) & `ops/backtest_service/dynamic_round_delivery.py` (benefits all 6+ lanes).
   - Resource governor & CAS archive dedup & pooled supplement batching → `src/quant_research_signal_runtime/resource_governor.py` & `ops/backtest_service/`.
   - Never hardcode reusable speedups inside a single-lane throwaway script.
2. **Opportunistic single-strategy regression fixes**: If a specific strategy or unit test shows glaring slowness, fix it alongside without derailing the public layer.
3. **Zero-loss verification standard (non-negotiable)**:
   - Fixed-input A/B benchmark on a real frozen round;
   - **100% bit-exact Parquet ledgers** (schema, row order, values, byte SHA-256 across all 8 ledger tables per account);
   - Zero `program_identity()` drift when advertised as zero-breakage (prove 100% native O2 passive reuse);
   - Explicit **failure counterexample unit tests** (every new check or cache must have a test showing what wrong ledger/corrupted byte it catches!).

## 3. Historical Speedup Reference Ledger (Empirical Benchmarks)

| Milestone | Scope | Key Reusable Mechanism | Verified Speedup | Exactness & Safety Proof |
|---|---|---|---|---|
| **ETF M1–M5** | 1,878 ETFs, 411 accounts | Shared compact Rust pack + single-decode concurrent replay | **13.49×** (`4,820 s → 357.3 s`) | 3,288/3,288 Parquet exact; P1–P6 |
| **ETF O1–O4** | 1,878 ETFs, R90–R93 | Central batching (`O1`), native passive O2 reuse (`O2`), SHA ledger cache (`O4`) | **2.17×** (`383 s → 179 s`; round `12.7 min`) | 3,024/3,024 Parquet exact; P7–P10 |
| **Stock S1–S4** | 5,482 A-shares (1.47 GB), 270 accounts | Single SHA scan + shared read-only columnar cache + vectorized pool + CAS archive dedup + `resource_governor.py` | **6.15×** E2E / **14.02×** client (`3,964 s → 644 s`) | 2,160/2,160 Parquet exact; P12–P16 |
| **Tier A (A1–A3)** | 3,407 Main-Board A-shares, heavy W2/LOO rounds | `A1` pooled compatible W2/LOO supplements + `A2` single-pass identity observer + `A3` cross-lane 45-review/delivery atomic batch | Supplements **6.97×** (`2,052 s → 295 s`); live round **−58.4%** (`65.4 m → 27.2 m`) | 576/576 Parquet exact; 0 `program_identity` change; 108/108 O2 passives; P17–P21 |
| **Pre-R104 & R104 Blind Spiral** | Blind Oracle across Main-Board (1,704), Broad ETF (1,878), AER (17) | `panel_cache.py` immutable read-only disk cache + vectorized bootstrap + concurrent `rank_ic` + `oracle_submit_wave` (5/wave) + `closeout_batch.py` + 4-way parallel tracks | Fresh Main-Board Q1 **7.42×** (`122.96 s → 16.57 s`); hot Q2 `10.79 s`; closeout `1.84 s`; 4-way 96 Rust trials + 2 V3 closeouts in **~32 min** (~5.5× vs 3h serial) | 216/216 Main-Board & 252/252 ETF Parquet byte-exact; 32/32 bootstrap seeds exact; 237 gate tests |

## 4. Proactive Cross-Pool Scale-Gate (Prevent Regressions Before First Round)

Whenever adding a new asset class, switching to a larger pool (source bytes `≥ 5×` or entities×sessions `≥ 3×`), or introducing a new round driver, run **4 proactive checks BEFORE the first full multi-cohort round**:

1. **Single-cohort extrapolation (5–15 s)**: Time 1 pass of `verify_packet + prepare_cohort + order_signals` on the largest cohort, multiply by `(4 worlds × cohorts + server re-formations)`. If projected disk reads `> 10 GB` or client prep `> 5 min`, optimize columnar sharing before running full round.
2. **Real-scale stress + scan-count counterexample**: Test real universe width (e.g., 5,000 entities) and assert full-archive SHA scan count `== 1`, daily pool rebuild `== 1`, and 1-byte tamper rejection.
3. **Pre-batch `batch-freeze` check**: Print expected fresh accounts vs O2 reused accounts, total input bytes, and verify `program_identity()` did not drift accidentally.
4. **New-driver Parity Checklist**: Verify every new driver hooks into `O1` central batching, `O2` passive reuse + `require_passive_reuse` fail-closed guard, `O4` SHA ledger cache, `S1` single-scan columnar cache, `S3` CAS `(sha256, bytes)` dedup, `A1` pooled supplements, `A3` atomic review/delivery batching, and `resource_governor.py`.

## 5. Workstation Headroom Governance

- **Active RAM redline**: `reserve = max(total_ram // 6, min(6 GiB, total_ram // 2))` (**6.00 GiB** minimum available RAM on 32 GiB host, enforced in `resource_governor.py` and exact-byte `dispatch_capacity` in `dynamic_stock_orders.py`).
- **Concurrency & priority**: Max `4` governed background workers, Windows `BELOW_NORMAL_PRIORITY_CLASS`, single-threaded BLAS/Arrow (`OMP/OPENBLAS/MKL/NUMEXPR_NUM_THREADS=1`).
- **External process etiquette**: Never terminate or interfere with external services (e.g., `quant_research_observatory`); if external pressure breaches the RAM floor, stop our own process cleanly before claiming/funding and ask the user.
- **Clean gate environment**: Always run final `ops/verify_gate.ps1` under clean default environment variables (never leak custom worker-cap overrides into gate tests).

## 6. The Self-Evolution Loop (How the System Gets Smarter Every Round)

```text
Empirical Incident / Audit Catch / Bottleneck
   │
   ▼
1. Preserve Original Failure Evidence (never overwrite frozen artifacts or hide logs)
   │
   ▼
2. Root-Cause Classification
   ├── Code / Parser / Harness defect  ──► Fix in src/ or ops/ + add regression test
   ├── Gate-1 / Gate-2 audit gap       ──► Add programmatic check to references/gate1-and-gate2-checklists.md
   ├── Scale / Wallclock bottleneck    ──► Design cross-lane public speedup + bit-exact A/B + P-test
   └── Economic falsification / lead   ──► Update lane spiral progress doc & seed next round's hypotheses
   │
   ▼
3. Record Evolution in Skill CHANGELOG.md (version + date + round/commit SHA + rule added)
```

**Golden Rule**: *Every real failure mode (wrong env, JSON coercion trap, coupled strawman Base, banned UI term) gets fixed at the root in `src/`/`ops/` with an automated pytest regression test BEFORE the next spiral round starts, never worked around repeatedly with ad-hoc scripts.*
