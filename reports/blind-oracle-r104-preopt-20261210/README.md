# Pre-R104 engineering acceptance

The 2018–2024 Main-Board V1 query took **16.57 s** in a fresh Python process with a populated local panel cache, down from **122.96 s** at baseline revision `232bc4752` (7.42×). Both runs used the installed Rust engineering service. The first process to build the revised cache took 94.92 s. The fresh-process target applies after that build.

| Query, seconds | Baseline | Revised | Baseline bootstrap | Revised bootstrap | Parquet pairs exact |
|---|---:|---:|---:|---:|---:|
| Q1, fresh process | 122.96 | 16.57 | 0.184 | 0.095 | 72/72 |
| Q2, same process, different signal | 15.21 | 10.79 | 0.186 | 0.090 | 72/72 |
| Q3, same process, different signal | 15.50 | 12.46 | 0.189 | 0.089 | 72/72 |

V1 spans 1,699 sessions, 1,704 stocks and 24 channels. Timing starts at the trusted oracle query and ends at its public feedback, as in the prior benchmark. Each account submission used a fresh engineering idempotency key. Timing includes real order formation, replay, audit, sealing and verification. Shell and interpreter startup, ledger and MCP transport are outside this boundary. Shared OS and NAS caches were left in place. [Run IDs, service build, archive digests, stage timings and inventories](ab-measurements.json)

The three signals respectively rank on return, volatility and their difference. Each used five seats, a 15% volatility target, a 20% cap and five-session rebalancing. Across the three paired runs all 216 table pairs had identical bytes and lengths. Both arms passed the separate operator `client.ps1 verify --tables` readback. The three target grids, all 72 tensor channel comparisons, the tensor offsets and all three serialized feedback outputs matched. The scalar reference loop and vectorized bootstrap also returned identical serialized bytes across 32 fixture seeds (4.21 s and 1.26 s total).

The revised raw panel loaded in 0.72 s in Q1. Post-sandbox Rank-IC ran concurrently with Rust preparation and verification. Including table reads and diagnostics, the final post-account observations and bootstrap took 1.69, 1.26 and 1.30 s for Q1–Q3. Hot stock preparation took 3.10 and 3.32 s, down from 4.00 and 3.97 s. Freshly compressing a different stock union still took 1.46–1.59 s. The warm 6–8 s query and 0.3 s overall feedback objectives remain open. A separate seven-year ETF formation profile on the frozen 17 comparison carriers reduced warm preparation from 2.27 to 1.25 s. All 252 ETF account table hashes matched across its two queries.

## Campaign and operator checks

An aggressive construction used three seats, a 100% volatility target, a 35% cap and five-session rebalancing. The first liquidity-ranked fixture passed all nine accounts and averaged 50.25% exposure. A second fixture ranked on smoothed low volatility and averaged **95.57% exposure**. Both means include cash days across all 1,699 sessions and use the verified candidate normal account's daily market value divided by NAV. These are engineering fixtures with synthetic campaign keys. No live research campaign was opened.

Five submissions over real stdio required 10 individual tool calls or one wave. Both returned the same five public reports and ended at C5 = 24. On the local fixture, elapsed times were 0.865 s individually and 0.906 s in a wave. This measures the transport savings in round trips. No model latency was injected.

The closeout tool reread the already-unsealed M3b campaign in 1.84 s, verified nine finalist/window receipts covering 21 accounts, and emitted the audit, summary and Markdown. The timing covers report generation from existing receipts. New V3 execution time depends on the service jobs. Regression tests also cover open-batch sealing, one-time unsealing, reruns, failed V3 evaluations and archive mismatch rejection.

## Regression checks

The blind-oracle suite passed 56 tests offline, with eight NAS-only cases skipped. All 64 tests passed with the NAS configured. Four live fixture warnings identified resamples with empty diagnostic slices. The lowest sampled available RAM across the recorded Main-Board runs was 8.77 GiB, measured every 0.2 s.

During development, the first timing probe completed its Rust run but looked for the definition digest in the wrong receipt field. The corrected probe took it from the registered plan. Another intermediate disk-only run took 19.67 s before Rank-IC scheduling changed. A synthetic packet test required its cache resolver to use the fixture CAS. For exposure reconciliation, the daily account's market value and NAV matched its reported exposure on every day. Summed position weights give a slightly different mean.

## Gate and file inventory

The changed-path gate passed its documentation and Python stages. 229 passed, 8 skipped in 226.12s (0:03:46).

All protected files matched the baseline Git blobs. Directory SHA-256 values hash compact JSON arrays of path, byte length and file SHA-256 in Git tree order.

| Protected path | Files | SHA-256 |
|---|---:|---|
| `rust` | 196 | `173589254c0c5cc41f4cd69d5cec5a961a07b324bd2de7985607060c31e143ad` |
| `src/quant_research_observatory` | 15 | `7001f5e9bc6f73691b82d2ec2a4ad3bde64584821d1ca3e2a8ca14990ce8380b` |
| `src/quant_research_signal_runtime/dynamic_stock_round.py` | 1 | `f639f3fdf89f3e7691c7a42174cfc21957f0e2da580b1d3a9f79aa67c2974aba` |
| `src/quant_research_signal_runtime/dynamic_stock_execution.py` | 1 | `1494af57f6d463a19e012b76d1556f98d378491e9970b92e6fb1e9fbcb7761a2` |

| Changed file | Added | Removed |
|---|---:|---:|
| `ops/blind_oracle/README.md` | 8 | 2 |
| `ops/blind_oracle/closeout_batch.py` | 95 | 0 |
| `ops/blind_oracle/etf_orders.py` | 12 | 0 |
| `ops/blind_oracle/mcp_server.py` | 30 | 1 |
| `ops/blind_oracle/stock_orders.py` | 51 | 11 |
| `reports/blind-oracle-r104-preopt-20261210/README.md` | 63 | 0 |
| `reports/blind-oracle-r104-preopt-20261210/ab-measurements.json` | 1626 | 0 |
| `src/quant_research_blind_oracle/adapters/market.py` | 58 | 8 |
| `src/quant_research_blind_oracle/adapters/trend_etf.py` | 5 | 1 |
| `src/quant_research_blind_oracle/adapters/trend_mainboard.py` | 8 | 1 |
| `src/quant_research_blind_oracle/evaluator.py` | 26 | 9 |
| `src/quant_research_blind_oracle/feedback.py` | 46 | 29 |
| `src/quant_research_blind_oracle/ledger.py` | 9 | 2 |
| `src/quant_research_blind_oracle/oracle.py` | 12 | 4 |
| `src/quant_research_blind_oracle/panel_cache.py` | 63 | 0 |
| `tests/engineering/blind_oracle/test_closeout_batch.py` | 54 | 0 |
| `tests/engineering/blind_oracle/test_cross_lane_adapters.py` | 38 | 0 |
| `tests/engineering/blind_oracle/test_feedback_quantization.py` | 48 | 2 |
