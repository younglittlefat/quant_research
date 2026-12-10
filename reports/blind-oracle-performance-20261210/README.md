# Blind Oracle engineering A/B, 2026-12-10

The final warm queries took 14.153 and 14.181 seconds for main-board trend, 9.615 and 8.337 seconds for AER, and 7.356 and 7.314 seconds for ETF trend. All three missed the 10x target. The measured Rust replay, audit and seal stages alone took 4.42 to 4.44 seconds for AER and 3.37 to 3.46 seconds for ETF trend. All 784 shared table references and all 11 expected outputs matched the original revision.

Full-window V1 evaluated three distinct, preselected signals per adapter, using the same engineering campaign seed and menu choice on both arms. The trend ETF comparison used the 17 AER carriers. The registered trend ETF universe has 1,878 carriers. Time starts at the trusted oracle query and ends with its public report or private V3 p-value. Campaign admission, the budget ledger and MCP transport are outside this boundary. Native order formation and service admission are included. Q1 starts with an empty adapter cache. OS, NAS and service caches may already be warm.

The baseline checkout was `7f54830ebbc379ca83918326936611940cb322b4`. The optimized arm used a distinct engineering idempotency key for every query so a completed job could not count as a performance win. The baseline AER V2 query reused the baseline V1 Q1 job because their financial inputs were identical. Both arms used `D:/miniconda3/envs/backtesting/python.exe` and the NAS archive named in the measurement record.

## Client wall seconds

Feature time includes feature construction and blinding. Preparation includes target weights, native formation and input staging. Service includes registration, submission and waiting for completion. Feedback includes table reads, observations, Rank-IC and bootstrap. Other includes universe discovery, source setup and untimed glue. The measured baseline column is the same signal on the original checkout. The speedup column uses the supplied V1 reference times of 118.61 s, 23.14 s and 17.93 s. The supplied AER 5.5 to 6.0 s cache-hit measurement has no fresh-execution guarantee. These A/B runs submit distinct signals. The raw record separates native worker stages from the service wait.

| Adapter | Vault | Query | Measured baseline | Optimized | Supplied baseline / optimized | Features | Sandbox | Preparation | Service | Verify | Feedback | Other |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| trend_mainboard | V1 | q1 | 114.813 | 109.696 | 1.08x | 27.049 | 0.863 | 59.244 | 8.233 | 0.288 | 5.750 | 8.269 |
| trend_mainboard | V1 | q2 | 97.669 | 14.153 | 8.38x | 0.000 | 0.802 | 3.498 | 6.933 | 0.218 | 2.550 | 0.153 |
| trend_mainboard | V1 | q3 | 104.822 | 14.181 | 8.36x | 0.000 | 1.323 | 3.726 | 6.356 | 0.233 | 2.392 | 0.151 |
| aer_etf | V1 | q1 | 20.869 | 16.443 | 1.41x | 0.707 | 0.198 | 3.052 | 10.973 | 0.806 | 0.425 | 0.284 |
| aer_etf | V1 | q2 | 23.272 | 9.615 | 2.41x | 0.000 | 0.201 | 2.268 | 6.450 | 0.210 | 0.318 | 0.169 |
| aer_etf | V1 | q3 | 21.239 | 8.337 | 2.78x | 0.000 | 0.193 | 2.258 | 5.369 | 0.168 | 0.315 | 0.033 |
| aer_etf | V2 | q1 | 9.196 | 4.721 | - | 0.811 | 0.190 | 1.416 | 2.151 | 0.117 | 0.007 | 0.030 |
| aer_etf | V3-Recent | q1 | 14.456 | 4.847 | - | 0.720 | 0.197 | 1.221 | 2.564 | 0.106 | 0.013 | 0.026 |
| trend_etf | V1 | q1 | 15.038 | 12.197 | 1.47x | 0.678 | 0.204 | 5.141 | 5.576 | 0.226 | 0.338 | 0.035 |
| trend_etf | V1 | q2 | 13.135 | 7.356 | 2.44x | 0.000 | 0.199 | 2.338 | 4.263 | 0.214 | 0.308 | 0.034 |
| trend_etf | V1 | q3 | 14.022 | 7.314 | 2.45x | 0.000 | 0.205 | 2.501 | 4.073 | 0.188 | 0.307 | 0.040 |

## Independent service and exactness

The service client used the installed Rust engineering build, authenticated formation and checked the complete registered account inventory with `tables=True`. The comparison then reread both sides of each shared role/scenario/table and checked direct byte equality, length and SHA-256 against both receipts. Role evidence repeated in multiple account inventories is counted in each inventory. Output hashes cover compact serialized reports, including numeric signs and key order. Separate vaults kept separate panels.

| Adapter | Vault | Query | Accounts before / after | Matching tables | Exact output | Replay | Audit | Seal |
|---|---|---|---:|---:|---|---:|---:|---:|
| trend_mainboard | V1 | q1 | 9 / 9 | 72 / 72 | True | 2.775 | 1.581 | 1.247 |
| trend_mainboard | V1 | q2 | 9 / 9 | 72 / 72 | True | 1.766 | 1.176 | 0.857 |
| trend_mainboard | V1 | q3 | 9 / 9 | 72 / 72 | True | 2.022 | 1.307 | 0.884 |
| aer_etf | V1 | q1 | 9 / 5 | 55 / 55 | True | 1.641 | 2.262 | 4.584 |
| aer_etf | V1 | q2 | 9 / 5 | 55 / 55 | True | 1.602 | 2.337 | 0.485 |
| aer_etf | V1 | q3 | 9 / 5 | 55 / 55 | True | 1.599 | 2.344 | 0.494 |
| aer_etf | V2 | q1 | 9 / 1 | 7 / 7 | True | 0.456 | 0.658 | 0.213 |
| aer_etf | V3-Recent | q1 | 9 / 2 | 18 / 18 | True | 0.287 | 0.439 | 0.185 |
| trend_etf | V1 | q1 | 9 / 9 | 126 / 126 | True | 1.230 | 1.803 | 0.785 |
| trend_etf | V1 | q2 | 9 / 9 | 126 / 126 | True | 1.057 | 1.668 | 0.734 |
| trend_etf | V1 | q3 | 9 / 9 | 126 / 126 | True | 1.144 | 1.580 | 0.647 |

The ordinary trend contract requires three scenarios for each funded role. The trend ETF evaluator also consumes all three scenarios from the Base and neighbor. The stock Base daily equity matched across the baseline Q1 and Q2. Its corporate-action issue book changed when the execution universe changed. The AER Base receipt includes query-specific candidate and neighbor formation Parquets. Reusing either entire Base receipt by construction alone would attach evidence from another query.

AER therefore funds five V1 accounts and preserves their complete original table inventories. The V2 and V3 AER jobs fund one and two accounts. The Rust worker requires formation roles to match funded roles exactly, so these reduced role inventories also omit the formation tables of the removed roles. The measurement record enumerates every omitted table reference. All submitted financial books and common evidence were compared. The in-process client is scoped to one query so it resolves the current installed release and credentials on each submission.

Source-bar and packing timers include SMB reads, decoding and computation. PowerShell baseline timers include dispatch and command work. The supplemental baseline probe below separates Python-visible UNC reads and process creation. It does not measure wire-only SMB time or interpreter initialization in isolation. Worker replay, audit and sealing seconds come from checked service job events and overlap client wait.

The [measurement record](measurements.json) contains both run IDs, definitions, archive hashes and lengths, checked queue transitions, stage timings, output hashes and individual table comparisons.

## Regressions and protected files

Two development failures stopped before financial execution. A reused loop variable invalidated the new panel key and a ZIP reader required a seekable method unavailable on a raw mapping. The final implementation separates the cache key and uses a read-only memory mapping of contiguous fields with checked dtype, shape and SHA-256.

The main-board round and execution source SHA-256 values were `f639f3fdf89f3e7691c7a42174cfc21957f0e2da580b1d3a9f79aa67c2974aba` and `1494af57f6d463a19e012b76d1556f98d378491e9970b92e6fb1e9fbcb7761a2`. All 196 tracked Rust files matched their baseline Git blobs. The SHA-256 of their compact JSON inventory of path, length and SHA-256 in Git tree order was `173589254c0c5cc41f4cd69d5cec5a961a07b324bd2de7985607060c31e143ad`.

The same blinded tensor, code and seed were also passed to the original sandbox worker in each of the 11 cases after stopping the optimized wall clock. All returned float64 score arrays matched byte-for-byte. The measurement record includes their lengths and hashes.

## Supplemental original-source Q1 profile

This observation instrumented the original revision after the initial A/B. UNC reads count Python-level binary read calls on those paths, including client-cached bytes. PowerShell creation measures the operating-system process creation calls only. Submit and verify include interpreter startup and command execution. Timers overlap.

| Q1 case | UNC read seconds | UNC bytes | PowerShell create | Submit CLI | Verify CLI | Form books | Rank-IC | Bootstrap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| probe-aer_etf-V1-q1 | 0.007 | 4210785 | 0.141 | 1.042 | 1.201 | 5.720 | 0.056 | 0.208 |
| probe-trend_etf-V1-q1 | 0.004 | 2192651 | 0.140 | 1.039 | 1.240 | 5.573 | 0.055 | 0.200 |
| probe-trend_mainboard-V1-q1 | 0.226 | 455825634 | 0.144 | 1.147 | 1.325 | 2.880 | 5.393 | 3.809 |
