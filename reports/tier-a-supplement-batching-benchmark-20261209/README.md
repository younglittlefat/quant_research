# Tier A engineering verification on frozen R99 supplements

The default Rust service funded **72 accounts in one job**. All **576 Parquet files** matched the archived serial runs by SHA-256, decoded values, schema including metadata, and row order. All 12 unrounded diagnostic records matched, including W2 neighbor means, LOO days, CAGRs, excesses and bootstrap standard errors.

| Fixed R99 workload | Supplemental jobs | Wall seconds | Machine seconds | Wall speedup |
| --- | ---: | ---: | ---: | ---: |
| Archived serial execution | 12 | 2,052.23 | 1,040.98 | 1.00× |
| First pooled execution, fresh client cache | 1 | 308.19 | ≥147.70 | 6.66× |
| Repeat with a fresh client cache | 1 | 314.64 | 150.12 | 6.52× |
| Final manifest-checked execution, prewarmed packet | 1 | **294.55** | **154.09** | **6.97×** |

The final machine speedup was **6.76×**. Preparing the packet cache took 31.01 seconds before the final timed interval. Charging that setup gives **325.56 seconds** and **6.30×** wall speedup. OS and NAS caches were left intact. Machine time is the union of measured formation, registration, submission, native replay, audit, sealing and verified readback intervals. Queue dwell and client formation are outside this machine measure. The first run omitted the service readback timer and therefore has a lower bound in the table. [R99 serial timing attribution](../wallclock-10x-audit-r96-r99-20261209/audit-and-proposal.md)

## Account and identity evidence

The stock driver freezes the ordered triggers before dispatch. Admission checks the pooled role, peer and day against the original variant. Changed maturity and excluded-symbol contracts have distinct job scopes. [Stock trigger and pooling path](../../ops/backtest_service/dynamic_stock_round.py) · [Admission and formation](../../ops/backtest_service/dynamic_stock_orders.py)

- The final run `9f82393f962f4f9a9a0dac64991b3593` used `four-lane-rust-3597cc297b69` in the `engineering` installation and archived result `85dddd9875e240bbb86a576014b34bb4f5bce715925d35b06188234206bd50d6`. The service authenticated the frozen trigger manifest, each paired role and the independently re-formed target streams. The fixed-input comparison also verified all 12 original service receipts with tables enabled. [Run IDs, plans, source hashes and counters](summary.json)
- All nine native origin plans identified R96 task `research-644eb1b63d8a472ebd54de47a41e6fa5`. All **108/108** passive accounts verified, and the pooled job funded **zero** fresh passives. Both protected Python file hashes and the Rust executable hash matched the frozen identities.
- In a separate client-only run one governed worker completed nine primary cohorts with an independent keyed observer in **648.16 seconds**. The caller supplied R99Identity through the identity_observer argument to prepare_batch. Each of 36 normal, U6, U7 and physical-prefix worlds ran once. The short physical restarts and U1 perturbations were additional executions. All 36 archived grid, factor, theory and prefix evidence files matched. A subsequent check authenticated the saved proofs and source references in **6.27 seconds**. The historical face-value attestation resides in the input archive. The first warm check tried the service catalog, rejected the missing object, and the corrected check verified the source bytes and inline values. [Observer](../../tests/engineering/r99_identity_observer.py)
- Five candidate-level review calls are collected against one task revision. The offline replay regenerated **45/45 byte-identical R99 economic reviews** from the original verified projections and matched every archived delivery link. Offline regression covers the 45-pair inventory, wrong revision, late failure, same-size corruption, retry and missing or duplicate deliveries. The production research ledger received no registrations. No central research task was created. The historical 204.14 seconds across review, delivery, progress and archive has no new production timing in this experiment. [Tier A counterexamples](../../tests/engineering/test_dynamic_stock_tier_a.py) · [Delivery transaction regressions](../../tests/test_record_deliveries_batch.py)

## Workstation

The final replay had **12,141,301,760 bytes (11.307 GiB)** minimum available RAM and **3,285,811,200 bytes (3.060 GiB)** peak sampled client plus service RSS. The lowest sample across the three supplemental runs was 11,450,953,728 bytes. The client dispatched one cohort. The installed worker's governed work-pool ceiling was four. Its OS thread census peaked at six during archive sealing, which includes threads outside the bounded archive I/O pool. The fixed native build exposes its per-chunk worker decisions only in test builds. [Rust archive concurrency](../../rust/backtest-service/src/worker_archive.rs) · [Resource governor](../../rust/backtest-service/src/resource_governor.rs)

## Restore and reproduce

| Engineering evidence | Files restored | Bytes checked | NAS bundle SHA-256 |
| --- | ---: | ---: | --- |
| tier-a-r99-cold-20261209 | 192 | 265,714,092 | `9815c61d3f4edb88e024e509d8d33efa45f77f83954fa3cb72e39a0307a46cd2` |
| tier-a-r99-final-20261209 | 197 | 265,806,857 | `c71519beac8bd8b8e562d5c1a40db4522779489eee7d5205b58efee0ba4fb6ac` |
| tier-a-r99-identity-20261209 | 107 | 53,821,660 | `868a5ddbbe6fbcf30b904a2d6eda99498515142fff53c671f439e505741db203` |
| tier-a-r99-review-20261209 | 46 | 125,612,753 | `26bebce4f9f47878728f2f2a64cd5313a51a268a4a66ab077a533ac82c1c60d2` |
| tier-a-r99-warm-20261209 | 193 | 265,779,802 | `99c778554a370ae2dd8f1e4bda2d5a7159ee22bea519de7bbf361989ca2041bf` |
| tier-a-verification-20261209 | 27 | 469,962 | `f9102d58d66f2ee5b4abe96a0217f2981d8eb3a2ad544cb1d795b4842425709a` |

Use the repository's backtesting interpreter and archive environment. Run the benchmark with a fresh external directory for each invocation. The optional `--warm-cache` switch explicitly prewarms the packet, and `--identity` selects the nine-cohort client-only check. The engineering cleanup map is `D:/cleanup/tier-a-supplement-batching-20261209/cleanup-map.json`. [Benchmark runner](../../tests/engineering/benchmark_dynamic_stock_r99.py)

The first gate run identified a stale expected test inventory. After that fixture was updated, the repository verification gate passed 212 tests in 217.93 seconds.
