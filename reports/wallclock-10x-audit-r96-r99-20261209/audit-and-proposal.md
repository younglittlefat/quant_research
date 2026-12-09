# R96–R99 wallclock audit and optimization proposal

**Decision for Root.** Fund a fixed-input engineering comparison of supplement batching first. Twelve serial supplements occupied **34.20 minutes** of R99’s **65.35 minutes**. They included **17.35 minutes of registered machine work** and **16.62 minutes outside the central clock’s coverage**. Even removing the entire supplement interval would leave 31.15 minutes of central task time. A true tenfold reduction of either the registered machine clock or the full workflow has not been demonstrated.

Scope is the read-only audit of `main@83447f8116910c7dbc51ae6741c31aa2bbc73247`. Measurements below come from existing receipts and logs. No engineering run, research execution, database mutation or commit was performed.

## Executive summary

| Round | Primary fresh / native O2 | Supplement jobs / fresh accounts | Central elapsed | Registered machine | Queue | Unclassified | Machine budget for 10× |
|---|---:|---:|---:|---:|---:|---:|---:|
|R96|378 / 0|0 / 0|23.63 min|13.39 min|2.77 s|611.96 s|80.33 s|
|R97|270 / 108|3 / 18|26.34 min|14.46 min|6.00 s|707.04 s|86.76 s|
|R98|270 / 108|3 / 18|38.02 min|13.77 min|7.53 s|1447.60 s|82.62 s|
|R99|270 / 108|12 / 72|65.35 min|26.32 min|16.08 s|2325.54 s|157.95 s|

The R96 receipt reports **611.96 s** unclassified. Subtracting machine alone gives 614.73 s and includes queue time. R98→R99 adds **1,639.81 s** overall, comprising **753.32 s** machine, **8.55 s** queue and **877.94 s** uncovered. Supplement envelopes grow from 440.52 to 2,052.23 s (+1,611.71 s). That nearly equals the total increase, although the candidates, verification work and activity outside those envelopes changed between rounds.

The earlier S1–S4 cold engineering comparison measured 3,964.23→644.29 s end to end (6.15×), 2,821.20→201.20 s client formation (14.02×) and 1,059.76→306.98 s server signal **union** (3.45×), with 2,160 native tables exact. It used R95 all-A inputs and independently read the 108 historical passives. R97–R99 on the main board already benefit from the optimization and reuse R96 passives natively. Applying the historical speedups a second time would overstate remaining gains. [Previous A/B and cross-round definitions, §§5–6](../../docs/research-framework/dynamic-stock-10x-wallclock-optimization-20261209.md)

## Registered machine decomposition

Seconds, rounded independently. The source field is `final_timing.overview[0].wall_breakdown.exclusive_machine_stages`. The overlap bucket counts simultaneous stages once. In particular R99 signal union is 936.60 s, of which 837.68 s is exclusive. Adding operation unions or adding local parent timers to these rows would double-count time.

| Exclusive stage (s) | R96 | R97 | R98 | R99 |
|---|---:|---:|---:|---:|
| `order_signals` |96.31|340.07|315.78|837.68|
| `overlapping_machine_stages` |143.96|109.34|102.95|110.64|
| `order_audit` |88.39|36.34|35.88|95.02|
| `delivery_register` |73.71|86.66|83.31|82.66|
| `order_register` |55.17|31.16|31.04|70.14|
| `order_replay` |95.03|21.55|23.41|67.68|
| `economic_review_register` |64.41|68.41|66.72|65.80|
| `order_input_archive` |11.35|17.08|18.08|42.07|
| `task_progress` |27.06|32.25|33.80|30.89|
| `order_native_formation` |9.68|11.64|11.09|30.24|
| `order_archive_readback` |18.47|10.90|8.65|28.59|
| `order_form` |8.47|12.99|11.37|27.26|
| `evidence_archive` |35.02|32.81|28.87|24.79|
| `task_startup` |20.39|21.77|21.22|21.43|
| `order_archive_files` |37.23|17.57|14.32|21.14|
| `order_seal` |4.03|4.45|4.19|6.14|
| `order_readback` |4.27|3.48|2.85|6.11|
| `closeout_prepare` |2.55|2.81|2.91|2.97|
| `evidence_collect` |2.27|2.30|2.54|2.25|
| `order_submit` |2.06|0.73|3.58|1.83|
| `representative_register` |1.91|1.91|2.04|1.73|
| `order_archive_bundle` |0.44|0.41|0.56|1.19|
| `task_archive_readback` |0.75|0.64|0.68|0.61|
| `order_archive_catalog` |0.37|0.28|0.27|0.59|
| `history_prepare` |0.03|0.02|0.04|0.02|

Primary sources by round. The handoffs identify the actual cohort runs and archives. The linked closeouts carry full-precision clock values and the archived final-clock digest.

- R96 [handoff](../research-644eb1b63d8a472ebd54de47a41e6fa5/gate2-handoff.md) · [closeout](../research-644eb1b63d8a472ebd54de47a41e6fa5/closeout.json)
- R97 [handoff](../research-6491d5c7308c45adb13433c61b505a5b/gate2-handoff.md) · [closeout](../research-6491d5c7308c45adb13433c61b505a5b/closeout.json)
- R98 [handoff](../research-a0c9861295a0451a8776637011f937fe/gate2-handoff.md) · [closeout](../research-a0c9861295a0451a8776637011f937fe/closeout.json)
- R99 [handoff](../research-42f5b1855fb743cf92b3026089d89c32/gate2-handoff.md) · [closeout](../research-42f5b1855fb743cf92b3026089d89c32/closeout.json)

## Reconciliation of unclassified time

I joined the local round-stage intervals to the central intervals on the host UTC clock. For reproducibility, use each closeout’s `post_clock_log` to locate its session root. Include `timing.jsonl`, `machine.jsonl`, `observations/*.jsonl` and completed `order-*-complete.jsonl` logs. Deduplicate finished events by span ID, clip to the task window, and union intervals before subtracting. In the local `round-stages.jsonl` files include revisions and supplements, using `started_ns / 1e9` and elapsed seconds. The central coverage reconstructed this way matches all four receipts. R99 has 334 finished spans. Its published stage snapshot covers through central collect, before final review and closeout. [R99 local stage snapshot](../research-42f5b1855fb743cf92b3026089d89c32/stage-timing.json)

| Portion of central unclassified in local driver intervals (s) | R96 | R97 | R98 | R99 |
|---|---:|---:|---:|---:|
| Primary prepare |154.18|132.64|253.54|132.82|
| Primary fund wrapper incl. verifier where called |28.37|21.15|22.32|575.58|
| Diagnostics including supplements |1.98|180.74|178.19|999.73|
| Write report |1.47|1.38|1.64|1.53|
| Central collect |58.89|63.96|59.67|68.32|
| Union of **all** local driver intervals outside central coverage |258.28|399.87|538.03|1,777.98|
| Remaining outside both instruments |353.68|307.17|909.58|547.56|

Some nested local timers extend outside the listed parent envelopes, so the union uses the raw intervals. Local driver elapsed can include I/O, waiting and checks. R98 includes both original and corrected formation and a documented authorization pause. The residuals provide no exact LLM-thinking or human-wait measurement.

**Where R99 spent its 65.35 minutes.**

| Local interval | Wall s | Inside central machine s | Queue only s | Central unclassified s |
|---|---:|---:|---:|---:|
| Initial client prepare |132.82|0|0|132.82|
| Primary funding, including pre-funding identity checks |883.09|305.35|2.16|575.58|
| Diagnostics |2,054.62|1,040.98|13.92|999.73|
| ↳ Twelve serial supplements inside diagnostics |2,052.23|1,040.98|13.92|997.34|
| ↳ Client formation inside supplements |762.82|0|0|762.82|
| ↳ Service prepare inside supplements |826.44|820.76|0|5.68|
| ↳ Submit / wait-verify / read books inside supplements |276.50|220.22|13.90|42.37|
| Report / central collect |69.85|0|0|69.85|

Four candidates (01, 03, 04, 05) triggered lower, upper and leave-one-out (LOO). The 12 serial envelopes span 165.96–182.53 s each. Within them signal union was **744.12 s** (mean 62.01 s/job), register 48.05 s, audit 76.84 s and replay 61.77 s. Diagnostics outside the 12 envelopes cost only **2.39 s**. Optimizing diagnostics arithmetic would have little effect.

The R99 pre-funding wrapper spent **559.80 s** from entry until the first logged service prepare. Its executable checks nine O2 receipts, historical control grids, runs or validates the four-world verifier and runs U16 before dispatch. This bounds that bundle, without timing the verifier alone. The supplied **407 s** is a separate test invocation estimate. Root’s spiral record places a test rerun at Gate 2. The test module also defines a callable verifier and a full nine-cohort endpoint census. A pytest run and a production call to `run_verifier` have different boundaries. No 407 s interval can be assigned independently to the central residual. Gate 2 testing belongs on the outer clock when run after closeout. [R99 test and verifier](../../tests/engineering/test_dynamic_stock_r99.py) · [Spiral record](../../docs/research-framework/trend-debiased-aggressive-30-spiral-20261208.md)

## Outer workflow and tenfold feasibility

The supplied activity estimates give Gate 1 ~11–15 min, central execution 23.63–65.35 min and Root Gate 2 including applicable gate ~2.5–10 min. If contiguous, these give 37.13–48.63 min at R96 scale and 78.85–90.35 min at R99 scale. Actual elapsed can be longer. These are identifiable Git milestones in Shanghai time (Dec 9); elapsed includes handoffs, intervening engineering and idle gaps.

| Round | Gate-1 commit → central start | Central start → end | Central end → completion commit | Gate-1 commit → completion |
|---|---:|---:|---:|---:|
| R96 |71.11 min|23.63 min|13.13 min|107.88 min|
| R97 |4.97 min|26.34 min|7.28 min|38.58 min|
| R98 |2.28 min|38.02 min|4.30 min|44.60 min|
| R99 |6.42 min|65.35 min|18.15 min|89.92 min|

Gate-1/close commits are respectively `f266921a1/4114d3d19`, `ceb376869/19f570481`, `0dd9acbe7/a9baa6289`, `f49fcacd2/83447f811`. R96’s gap contains the S1–S4 engineering commit. R99 Gate-1 signoff at 13:57:36 followed the previous close commit at 13:42:38 (14.97 min); R99 closed at 15:27:31. This adjacent-commit outer cycle took **104.88 min**. Neither commit interval isolates active review time.

**Physical floor and eliminable work.** Exact physical minima cannot be inferred from runs of one implementation. Required work includes distinct selector evaluations, independent native formation, every funded account’s eight tables, verified durable bytes, and scientific review. The receipts do not give maximum sustainable verified I/O throughput or the critical path of an optimized implementation. The ~90–120 s NAS floor in the preceding design is a planning estimate. Its low end alone exceeds the R97/R98 registered 10× budgets if that amount of I/O remains serial inside the same boundary. The following are reproducible conditional bounds.

| Fixed-work counterfactual | R97 ordinary | R98 ordinary | R99 heavy |
|---|---:|---:|---:|
| Current machine |867.57 s|826.17 s|1,579.48 s|
| Machine in supplement envelopes (maximum addressable by A1 alone) |266.86 s|261.34 s|1,040.98 s|
| Machine left even with free supplements, other work fixed |600.71 s|564.82 s|538.50 s|
| Above with A3 stages set to 20 s total |400.58 s|372.13 s|354.37 s|
| Current machine with just exclusive signals set to 30 s and A3 to 20 s |357.37 s|347.69 s|587.66 s|
| 10× target / required saving |86.76 / 780.82 s|82.62 / 743.55 s|157.95 / 1,421.53 s|

A1 can eliminate **11 job lifecycles** in the matched R99 case. The exact eliminable seconds equal baseline interval minus the measured pooled interval. For illustration, if a single pooled run consumed **180 central machine seconds** and A3 consumed 20 s, ordinary machine time would be 9.68 / 9.20 min (R97/R98) and heavy time 8.91 min. If it consumed **300 s**, add 2 min to each. These are sensitivities, not forecasts; smaller ordinary bundles should be measured separately. Even at zero pooled cost the combined A1/A3 calculation misses all three tenfold budgets. The signals-only counterfactual overlaps A1 and cannot be added to it.

For a **45–80 min workflow**, 10× permits **4.5–8 min all-in**, requiring **40.5–72 min removed**. An unchanged 11 min Gate 1 already exceeds both budgets. Even with free central execution, the stated outer activity alone takes 13.5–25 min if serial. Under an illustrative redesigned workflow of 3 min Gate 1, 2 min Gate 2, 2 min uncovered execution/queue and 6–10 min machine, total would be **13–17 min** (45/17 to 80/13 ≈ 2.65–6.15×). A 45→4.5 min claim would need all gates, machine, queues and uncovered work to fit in 270 s. Instrument proposal start through disposition before asserting any outer speedup.

## Tier A — preserve R96 native O2

Keep the byte identities of both modules returned by `program_identity()` and the served build fixed. Also verify origin build eligibility, plan, cohort, runtime market, passive rules/targets, policy, roles and actual tables. The fingerprint alone does not establish O2 eligibility. The release test must demonstrate 9 verified origins × 12 passives and zero fresh main-batch passives. [Identity and native formation](../../ops/backtest_service/dynamic_stock_orders.py) · [Passive admission](../../ops/backtest_service/dynamic_etf_round.py)

1. **A1. Batch triggered supplements by compatible market.** Evaluate all triggers from verified primary accounts, freeze the ordered variant manifest before supplemental execution, and submit one multi-role `continuous_2020` study for the R99-compatible set. Give each of the 12 variants its own candidate/control role keys; rewrite each LOO `override_role` to its own peer and preserve override date, step, K, prior stream, W2 overrides and all three scenarios. Authenticate and replay all **72** funded accounts. Map each variant back to its original comparison and full evidence, recording the new plan and job identities. A shared plan permits one register/seal/archive operation with per-account verification and table readback. Per-role work still scales. Split unequal source, dates, boards, maturity, excluded-symbol, prices/actions/halts, face values, policy or incompatible passive origins. A maturity-changing W2 or single-asset exclusion can require fresh passives. Existing packing selects the union of symbols touched by all roles, so a larger pack can change its digest and account identities. Require the same eight table byte hashes for every mapped account; if a merged pack changes any table, retain compatible subgroups or share authenticated preprocessing behind separate jobs. Verify the original receipts remain readable. First measure pooled cold and warm time against **2,052.23 s wall / 1,040.98 s machine**, and normal three-job cases against **440–449 s wall**. [Trigger loop](../../ops/backtest_service/dynamic_stock_round.py) · [Stock market packing](../../src/quant_research_signal_runtime/dynamic_stock_round.py)
2. **A2. Execute each client world once with an independent observer.** Feed the actual worker inputs, panels, keyed identities and selections to the verifier during normal/U6/U7/prefix formation. Independently derive expected membership, medians, blocked set, aliases, tiers, prior seats, factors and passives from frozen source; bind observed evidence to the cohort grid and exact verifier version before funding. Keep physical truncation/restarts and U1 perturbation as distinct executions, and keep service re-formation independent of all client output. Isolate per-worker observers to prevent state leakage. The addressable pre-dispatch envelope is 559.80 s; it includes necessary work. Measure first cold end-to-end verifier time and then warm validation of an immutable proof. **407→<30 s** needs >13.57× and is credible as a target for repeat verification only after all dependency hashes, coverage and proofs are validated. A cold endpoint census and independent keyed oracle retain real costs. Refuse a warm proof on any source, verifier, protocol, market, grid, build or evidence mismatch. [Client formation](../../ops/backtest_service/dynamic_stock_orders.py) · [Independent oracle checks](../../tests/engineering/test_dynamic_stock_r99.py)
3. **A3. Batch the existing central entry points across all five candidates.** R99 logged five economic-review and five delivery spans. The driver calls the existing batch API per candidate; collect all 45 review inputs and then link 45 deliveries by stable IDs. Respect existing revision/CAS and resume semantics. Within an authenticated operation, reuse immutable plan/manifest/native account verification by digest and role; bulk-resolve unique objects with size and readback checks. Regenerate progress from the same committed revision; final archive readback still covers all required paths. R99 registered **204.14 s** across the four named stages (R96/97/98: 200.21/220.14/212.70). A <20 s target requires >10.2×. R99 storage counters include 208 connections taking 2.76 s, 262 catalog queries taking 0.69 s, and 2,834 staged files taking 45.93 s across the measured scope. Pooling connections alone cannot deliver this. R99 references 3,635 paths and 2,735 distinct evidence objects. Measure scan bytes, hashing, validation, stage/copy and readback separately before promising the target. [Collect](../../ops/backtest_service/dynamic_round_delivery.py) · [Receipt and account checks](../../src/quant_research/continuity/formed_service_delivery.py) · [Review, delivery, progress and archive](../../src/quant_research/continuity/session.py)
4. **A4. Bound verification by changed paths and combined headroom.** The gate already has docs-only routing, selected Python suites and full Rust/release routing. The cited **153.29 s** was a historical 187-check run. The dedicated R99 module is not in the gate’s standard stock suite. Time both separately. Run only demonstrably independent selected groups concurrently with a single worker budget including subprocesses, isolate fixture state and Cargo build locks, wait for every result and propagate failures. Keep financial path coverage, commit hook and release `-Full`; route changes to the R99 verifier to its targeted regression. Even ideal four-way division of 153.29 s gives **38.32 s** before serial dependencies. Count a reused proof once and preserve cold acceptance for any changed dependency. [Verification routing](../../ops/verify_gate.ps1)
5. **A5. Compress handoffs and measure actual outer time.** Carry immutable Gate-1 inputs, controls, approval, O2 inventory, stop rules and completeness into execution. At close hand Root the decision table, failures, all cohort/supplement references, representative verified tables and clock reconciliation together. Reuse valid evidence at the same revision; pause for outstanding decisions only. Timestamp request, execution, verifier, user wait, Gate-2 review and hook separately. R99’s 547.56 s outside both instruments and 18.15 min after central close are ceilings for investigation. Neither is proven waste. A2 addresses time within the driver; A5 must not take double credit.

## Tier B — one new runtime identity, with measured payback

The Python `order_signals` scope currently wraps packet verification, `prepare_cohort(..., workers=1)` and market packing. Rust batch formation and replay are separately timed. First split packet open/hash, cached column reads, pool construction, rolling panel and selector work, target materialization and quote packing. Optimize the dominant **post-A1** component. Bind verified read-only column slabs to source bytes, adjudications, calendar/board/maturity scope and file identity on the service side. Share immutable slabs across cohort workers. Vectorize or compile repeated per-date selectors/rolling order statistics using the reference NaN, tie, rounding and evaluation order. Share invariant slices across roles with equal inputs; keep independent prior state. Keep physically truncated source views isolated. Compute role-specific grids from admitted source inside service authentication and pack the actual selected market once per compatible batch. Freeze a changed Rust binary separately if moving kernels across that boundary. Rust build identity and the two-file Python identity have separate checks. [Runtime pool, packet cache, signal window and packing](../../src/quant_research_signal_runtime/dynamic_stock_round.py)

R97/R98 exclusive signals of 340.07/315.78 s require **>11.34× / >10.53×** for <30 s; R99 unbatched would require >27.92×. Parallelism alone caps ideal improvement at 4× over serial and the baseline already overlaps cohorts. Demand algorithmic and reuse gains on the remaining serial critical path. Also compare the stage union under the same scheduling; 30 exclusive seconds reached only by hiding work under another stage fails the machine objective. Example with A3 fixed and all other stages held constant is in the bounds table. Compare against Tier A as well as baseline.

Updating either fingerprinted module changes native O2 eligibility. Budget **108 fresh passives, 864 new tables**, across nine cohorts once per adopted main-board program/compatible build. A refresh round has 378 primary fresh accounts versus 270 on the ordinary reused path (+40%). Validate all 108 against R96’s archived financial tables; choose the verified new origin for later rounds. R96 vs R97 elapsed cannot price the refresh because triggers and overlap changed. Let F be the measured incremental wall seconds of refreshing vs a matched amortized reused run, S the measured per-round saving of Tier B over Tier A. Break-even is ceil(F/S) rounds for positive S. For illustration only, F=300 s and S=60 s pays back in five rounds; the same refresh with S=20 s takes fifteen. There is no measured exact speedup or marginal refresh duration on this revision. Do not authorize an identity transition on the unbatched 320 s baseline alone.

## Fixed-input acceptance for Root approval

Use a separate engineering output root and isolated state for future runs. Freeze R98 three-trigger and R99 twelve-trigger manifests, all nine cohorts, role/control mapping, trigger decisions and LOO dates, R96 origin references, source/face/action/halt digests, build and environment before comparisons. Include R96 no-trigger fresh-passive handling for the lifecycle check. Run baseline and candidate with identical cache state in paired cold/warm trials, alternating order; report each result and median, resource decisions, retries, worker/process counts, bytes, stage unions/exclusives, queue and local/outer envelopes. An engineering replay of historical decisions measures machine time; a live outer-workflow claim needs timed proposal through Gate-2 disposition on comparable work. Preserve the existing independent authorization boundaries.

| Proposed regression | Specific failure injected | Required evidence |
|---|---|---|
| P17 pooled roles | Same candidate under two W2 values and a LOO override pointing at a sibling control; mixed 10/20 steps | Fail wrong peer/day. Correct case yields exact labeled 72 accounts, triggers, target grids and unrounded diagnostics. Zero-trigger emits zero jobs. Incompatible scope partitions before admission. |
| P18 independent identity | Permute an entity-day key or alias, feed a future row, corrupt a prefix factor or prior-only seat, replay a stale proof | Independent keyed observer rejects each change. Preserve all U1–U17, full physical prefixes, U6/U7, theory, signed census, U1 perturbations, and 42-day three-world blind ledgers. |
| P19 central integrity | Duplicate or missing delivery, wrong revision, same-size corrupted CAS object, partial commit and retry | Reject stale/missing bytes, keep publication atomic/idempotent. All 45 reviews linked; every required role/path verified and read back. |
| P20 gate/resource | Fail one parallel shard; shared fixture collision; high CPU, missing telemetry or usable RAM near reserve | Return failure for any required shard. Enforce whole-process-tree ≤4 workers, background priority, BLAS/OMP/MKL/NumExpr single-thread, ≥8 GiB actual available memory. Sample and back off before launching more work; defer new work if a single worker cannot fit. |
| P21 native O2 | Flip a byte in either identity module, change market/maturity, parent receipt or native build | Tier A reuses 108/108 with zero silent fallback; incompatible reuse fails closed. Tier B explicitly refreshes then demonstrates reuse on a second round. |
| P22 native/account equivalence | Tamper with declared client targets or one order/table; isolate tied/missing prices, empty targets and limit-locked holdings | Independent native service rejects mismatched formation. Compare all eight Parquet SHA-256 values, schemas, row order and bytes for every account by economic axes; verify job/plan/archive links and actual sealed tables. |

For R99 this means **2,736/2,736** fresh tables (270 primary + 72 supplement accounts) plus **864/864** origin tables and their native reuse proof. Compare target/trace, unrounded review, cost/delay results and all frozen financial decisions. Document new execution IDs and manifest envelopes; any changed financial table fails exactness. Run the same checks for the ordinary R98 workload (288 fresh accounts). Preserve all existing P12–P16 and anti-lookahead checks.

Peak governed cap was four, but minimum sampled available RAM was 9.44/10.14/9.49/**7.99 GiB**. R99 does not demonstrate compliance with a strict ≥8.00 GiB floor. Use unrounded byte telemetry, process-tree peak RSS, global available bytes, reserved space for each in-flight worker and dynamic dispatch checks. Use the lower of four workers and the governor decision, including gate shards and native children. Preserve single-worker fallback with missing telemetry and CPU ≥75% or memory load ≥85%; cap at two for CPU ≥60%. Record whether available RAM crossed the threshold, including with one worker. [Resource governor](../../src/quant_research_signal_runtime/resource_governor.py)

**Review disposition proposed.** Approve Tier A engineering measurement starting with A1. Gate broader adoption on exact books, successful native O2, headroom, and paired wallclock improvement on both workloads. Defer a Tier B refresh decision until the remaining signal union, required refresh seconds and incremental savings over Tier A are measured.
