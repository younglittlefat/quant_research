# Stage 11b offline stock formation verification

On the real 2020 cash-start cohort, verifying all 25 physical cutoffs and the additional from-start replay took 19.786 s. Complete formation across all four worlds took 78.818 s. Enabling both adjudication packs took 88.416 s for the complete batch.

| cash_start_2020 | Frozen Stage 11a-era code | Stage 11b | Speedup |
| --- | ---: | ---: | ---: |
| Physical prefix world plus all separate from-start checks | 271.754 s | 19.786 s | 13.73× |
| Full offline prepare_batch, original source alone | 333.035 s | 78.818 s | 4.23× |
| Peak process working set for full batch | 610,811,904 B | 910,462,976 B | |
| Full offline prepare_batch, both supplements | | 88.416 s | |
| Peak process working set, both supplements | | 931,086,336 B | |

Timing starts before calling prepare_batch with a local scratch RoundInputs equivalent. It includes source hashing, normal formation, the physical prefix world, U6/U7, restart checks and writing the study. Both instrumented A/B runs used the original 14 roles, two formation threads and a scratch copy of the same 1,469,941,968-byte source. Local file pinning replaced service/NAS publication. Windows 10.0.26300, Python 3.10.19, pandas 2.3.3, NumPy 2.2.6 and PyArrow 25.0.1. Wall times are individual measurements on a shared host. A separate frozen-code run took 327.297 s.

## Byte equivalence and cutoff coverage

The legacy implementation came from the frozen R94 contract. Its signal runtime had SHA-256 `4fec6834dd15e2299de61c4ce24962bdf73ad5807415f15c5d322738b33469a6` and its stock order driver had SHA-256 `2dcfd3e939e8074568363bc5972d2644ac268c005885b74dcc61505abe780fe2`.

With the supplements omitted, both implementations reproduced the frozen 2020 grids, factor file, inspected prefix dates and fractional passive results byte for byte. Independent full-cohort packing produced identical 30,112,070-byte market ZIPs with SHA-256 `a08d1bd4a61b3c0b58530668ce96231ce71ec7646bdf40ad68adeea714bf1c8f`.

The prefix world reads one chronological segment through its cutoff. Each formation receives a fresh window containing at most the last lookback plus one observed sessions. The verifier checks every role, including omitted changes-only targets, and the cumulative factor digest before releasing the next segment. A separate replay begins at cohort start and ends after the slowest role's first complete cadence, February 7 for the 2020 cohort. Earlier qualification also replayed from start through July 6. The regression fixture injects tomorrow's quote at an intermediate cutoff and checks that the verifier rejects that specific date.

## Real adjudication inputs

| Input | SHA-256 | Verification |
| --- | --- | --- |
| Source ZIP | `2cc6eb64fef6e5990c81ed652fcb07ada05ece163bd42aff78fcd0f6f5de1fb3` | Hash checked before formation |
| Action pack | `c52f60529038837a0d46d65555e64a846a97382c4e90c48676612135bb21b0f8` | 92 keys matched 159 source row positions |
| Halt pack | `b41398e8b752599c32af2e878b7fd864df4f588b6922c448f0b8b05bf91f4180` | 49 proven intervals applied, one unresolved interval ignored |

The action pack supplies 49 replacements, 19 zero-entitlement decisions and five void duplicates. Sixteen unresolved actions and three existing-share transfers remain exposure-dependent issues. Direct reads produced a single 2.97 CNY/share action for 601088.SH on July 7, 2017 and a single 1.40 CNY/share action for 002352.SZ on November 6, 2024. The native engineering fixture rejects each unsupported issue type when held and accepts the cash account.

The initial real continuous trial failed the U6 equality assertion. The first eligible-set mismatch was 002960.SZ on May 8, 2020. A newly proven zero in the 20-session amount window can change the cross-sectional 20th percentile, affecting other names. All worlds therefore rebuild membership and the liquidity median when using proven halt evidence. Both 2020 fractional equal-weight passives subsequently completed with no missing-mark limitation. The unresolved interval for 688005.SH on January 15–16, 2026 retains its source status.

The service matches supplement refs against the protocol, reads the referenced bytes, binds both refs through the study's market digest, and archives the consumed objects. Stock account identity and passive reuse already check this runtime identity. The signal program identity hashes the runtime module directly. The separate financial core inventory has no entry for these modules.

## Continuous qualification and remaining exposure

The dual-pack qualification run checked all 168 cutoffs from January 2, 2020 through November 25, 2026. Normal, physical prefix, U6 and U7 matched across 1,680 role/cutoff observations. The factor trace covered 1,886 sessions including warm-up. The all-cutoff physical pass took 154.003 s. The complete four-world qualification, including additional from-start anchors at the first and median cutoffs, took 693.093 s and peaked at 1,295,007,744 bytes. These measurements distinguish the cutoff-pass target from the total time for all worlds.

Both continuous equal-weight passive indices report a missing held closing mark on January 15, 2026. Both had targeted 688005.SH at their preceding January 12 formation. It was the only listed symbol with a missing close and no native full-day status on January 15. The frozen halt pack leaves that interval unresolved. The readers can consume both CAS refs, while the evidence supports only a limited continuous passive result.

The default engineering gate passed the Python and native regression suites. Stage 11b used offline scratch studies, with zero R94 funded dispatches, central task mutations or Git commits.
