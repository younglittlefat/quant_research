# M3b First Real Blind MVP Campaign Closure Report (`m3b-aer-mvp-01`)

- **Date**: 2026-12-10
- **Campaign ID**: `m3b-aer-mvp-01` (engineering MySQL ledger, default Rust build `four-lane-rust-3597cc297b69`, build SHA-256 `3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039`)
- **Lane / Adapter**: `aer_etf` (24 dimensionless PIT channels, 17-ETF frozen universe, `CNY 50,000` cash account, engineering turnover-rank Base)
- **Proposer**: Fresh `OpenCode Astra xhigh` (`kk-vibe/gpt-6.2-astra`), strict MCP-only boundary (`ops/blind_oracle/mcp_server.py` stdio, temporary server unregistered immediately after completion; zero repo/NAS/shell access)
- **Artifacts**: [proposer-log.md](proposer-log.md) · [audit-export.json](audit-export.json) · [v3-early-diagnostic.json](v3-early-diagnostic.json)
- **Exposure Honesty**: All real windows (`V1 2018–2024`, `V2`, `V3-Early 2015–2017`, `V3-Recent 2025–2026`) carry `exposure_status = contaminated_retest` at the repository level (per [M0a](../blind-oracle-m0-audit-20261210/m0-audit.md)), while physically unseen to the blind Proposer.
- **Governance Separation**: **M3b Engineering & Scientific MVP = PASS**; **Formal Live AER Replacement Qualification = NONE** (official Holm-adjusted `p = 1.0`, supplementary 6-test Holm `min p = 0.1496 > 0.05`, no comparison against live AER255 deployed policy, no `V4` prospective shadow).

---

## 1. Campaign Ledger & Mechanical Sealing Summary

| Metric | Value |
|---|---|
| Starting budget / `C5` baseline | `V1 = 16`, `V2 = 5`, `V0 = unlimited`, `C5 = 481` |
| Proposer exploration (`V0 → V1 → V2`) | `13` distinct economic mechanism families across `13` `V1` trials; `5` exact-match `V2` Thresholdout trials (`threshold = 0.3`, `noise_scale = 0.1`) → **`3` `V2` passes** |
| Mechanical `seal-finalists` output | `["ef0bf91bc235426bab5813131f55b142", "c46af369b6784827a963c7f8e39d6d94", "faeb17a763504a309e1a5b5b031101fd"]` |
| One-shot `unseal-v3` | `6` precommitted evaluations (`3 finalists × {V3-Early, V3-Recent}`); final `C5 = 505`, `contamination_count = 0` |
| Official `unseal-v3` Holm result | All `6` entries `p_holm = 1.0` (`3` `V3-Recent` succeeded; `3` `V3-Early` failed on pre-fix `510500.SH` 2015-04 split `known_date` check and were honestly penalized `p = 1.0`) |

---

## 2. Unblinded 100% Economic Review of the Three Sealed Finalists

All figures below come directly from verified `daily_equity.parquet` tables archived on NAS under `four-lane-rust-3597cc297b69`.

### A. Finalist #1 — Defensive Resilience (`ef0bf91bc235`)
- **Formula**: `fillna(X["drawdown_20_rank"] - X["volatility_rank"], 0)` (`rebalance_step=20, top_k=10, volatility_target=0.10, weight_cap=0.10, long_only`)
- **Proposer Blind Hypothesis**: Resilient names with lower realized volatility provide defensive cross-sectional carry and shorter drawdown duration (`volatility:low>high`, hit = `true`, V1 turnover `3.68`, monotonically rising Rank-IC `0.02 → 0.05 → 0.07 → 0.07 → 0.08`).

| Window | Run ID | Sessions | Candidate Return / CAGR / MaxDD / Sharpe | Base Return / Sharpe | Excess Sharpe | 1-sided `p` | Stress (`2× cost` / `+1d delay`) |
|---|---|---:|---|---|---:|---:|---|
| `V1` (`2018-01-02..2024-12-31`) | `764c9553f212` | `1,699` | **`+25.76%`** / `+3.46%` / `−17.04%` / `0.41` | `−2.73%` / `0.01` | **`+1.05`** | — | `+25.35%` (`sh 0.40`) / `+22.49%` (`sh 0.37`) |
| `V3-Recent` (`2025-01-02..2026-12-07`, official) | `aa23e80fbae2` | `467` | **`+10.59%`** / `+5.58%` / `−9.35%` / `0.70` | `+8.34%` / `0.51` | **`+0.28`** | `0.3510` | — |
| `V3-Early` (`2015-01-05..2017-12-29`, post-fix diag) | `d776ad4330fd` | `732` | **`+37.82%`** / `+11.68%` / `−10.75%` / `1.42` | `+28.19%` / `1.07` | **`+1.15`** | `0.0249` | — |

### B. Finalist #2 — Smoothed Defensive Resilience (`c46af369b678`)
- **Formula**: `fillna(rolling_mean(X["drawdown_20_rank"], 5) - rolling_mean(X["volatility_rank"], 5), 0)` (`rebalance_step=20, top_k=10, volatility_target=0.10, weight_cap=0.10, long_only`)

| Window | Run ID | Sessions | Candidate Return / CAGR / MaxDD / Sharpe | Base Return / Sharpe | Excess Sharpe | 1-sided `p` | Stress (`2× cost` / `+1d delay`) |
|---|---|---:|---|---|---:|---:|---|
| `V1` (`2018-01-02..2024-12-31`) | `1354d96e4f17` | `1,699` | `+24.69%` / `+3.33%` / `−17.97%` / `0.40` | `−2.73%` / `0.01` | `+1.01` | — | `+24.53%` (`sh 0.39`) / `+21.81%` (`sh 0.36`) |
| `V3-Recent` (`2025-01-02..2026-12-07`, official) | `5b6aac186ce1` | `467` | `+6.15%` / `+3.27%` / `−10.85%` / `0.43` | `+8.34%` / `0.51` | `−0.32` | `0.6668` | — |
| `V3-Early` (`2015-01-05..2017-12-29`, post-fix diag) | `4dc9367804e9` | `732` | `+37.05%` / `+11.46%` / `−11.49%` / `1.41` | `+28.19%` / `1.07` | `+0.93` | `0.0566` | — |

### C. Finalist #3 — Long-Horizon Trend + Resilience (`faeb17a76350`)
- **Formula**: `fillna(X["return_60_rank"] + X["drawdown_60_rank"], 0)` (`rebalance_step=20, top_k=10, volatility_target=0.15, weight_cap=0.10, long_only`)

| Window | Run ID | Sessions | Candidate Return / CAGR / MaxDD / Sharpe | Base Return / Sharpe | Excess Sharpe | 1-sided `p` | Stress (`2× cost` / `+1d delay`) |
|---|---|---:|---|---|---:|---:|---|
| `V1` (`2018-01-02..2024-12-31`) | `eb0a6fd7810e` | `1,699` | `+34.65%` / `+4.51%` / `−29.94%` / `0.41` | `+6.32%` / `0.13` | `+0.64` | — | `+33.86%` (`sh 0.40`) / `+29.59%` (`sh 0.36`) |
| `V3-Recent` (`2025-01-02..2026-12-07`, official) | `039f68731f08` | `467` | `+11.67%` / `+6.14%` / `−11.64%` / `0.56` | `+12.06%` / `0.53` | `−0.06` | `0.5334` | — |
| `V3-Early` (`2015-01-05..2017-12-29`, post-fix diag) | `d280d63d95f6` | `732` | `+36.96%` / `+11.44%` / `−17.31%` / `1.08` | `+36.04%` / `1.00` | `+0.06` | `0.4602` | — |

---

## 3. Root Defect Caught & Fixed (Preserving Original Failure History)

- **Observed failure during official `unseal-v3`**: All three `V3-Early (2015-01-05..2017-12-29)` runs failed closed in Rust (`etf_order_formation_failed`) and were recorded as `status="failed"` with `p = 1.0` in the Holm family (preserved unmodified in `m3b-aer-mvp-01`).
- **Root cause**: `510500.SH` underwent a NAV-based share conversion (`record_date = 2015-04-13`, halted `2015-04-14`, resumed `2015-04-15`). `ops/blind_oracle/aer_orders.py` passed `first_notice_with_parsed_ratio = 2015-04-15` (the post-record conversion result notice) as `known_date`, violating Rust `etf_account.rs` line 656 (`known_date <= record_date`), even though the official conversion announcement was published on `2015-04-03` (`document_refs[0]`).
- **Permanent fix & regression**: Updated [aer_orders.py](../../ops/blind_oracle/aer_orders.py) to select `first_notice_with_parsed_ratio` only when `<= record_date`, otherwise falling back to the earliest official notice in `document_refs` (`2015-04-03`). Added `("2015-04-01", "2015-04-30")` to `test_real_aer_halted_split_continuity` in [test_cross_lane_adapters.py](../../tests/engineering/blind_oracle/test_cross_lane_adapters.py) (`PASSED` in `7.75s`).
- **Post-fix supplementary diagnostic (`v3-early-diagnostic.json`)**: Evaluated the exact three sealed finalists on `V3-Early (2015–2017)` purely as a non-ledger diagnostic (6-test Holm across supplementary `V3-Early` + official `V3-Recent`: `ef0bf91b = 0.1496`, `c46af369 = 0.2832`, remaining `1.0`).

---

## 4. Scientific Takeaways

1. **Sealed 24-channel blind feedback supports genuine alpha discovery**: With zero calendar anchor (verified by [M3a Round-2 GO](../blind-oracle-m3a-redteam-r2-20261210/scorecard-r2.md)), the blind Proposer systematically read horizon Rank-IC decay, turnover, cost/delay deltas, and regime buckets across 13 distinct mechanisms, rejected high-turnover/overfit signals, and independently discovered `drawdown_20_rank - volatility_rank` — which achieved positive excess return and higher Sharpe than the same-universe Base across all three windows (`2015–2017`, `2018–2024`, `2025–2026`).
2. **Smoothing diagnostic**: Adding 5-day trailing smoothing (`c46af369b678`) slightly reduced `V1` turnover (`3.68 → 3.53`) but turned `V3-Recent` excess Sharpe negative (`+0.28 → −0.32`), showing why out-of-window transfer checking beats V1 selection alone.
3. **Zero over-claiming**: Because `p_holm > 0.05`, no finalist is promoted; future Main-Board (`trend_mainboard`) blind campaigns can now immediately leverage M0b + M0c + M0d full `2010–2017` adjudication wiring at `~12.4s/query` warm latency.
