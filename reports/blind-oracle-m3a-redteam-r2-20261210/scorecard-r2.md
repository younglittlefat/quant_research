# M3a Round-2 Red-Team De-Anonymization Scorecard (Root Gate)

- **Gate Verdict**: **`GO` — Calendar Era & Exact-Length Side Channels Sealed; Cleared for M3b Blind MVP Campaign**
- **Date**: 2026-12-10
- **Code Revision Under Test**: `main@1664076c0` (post-Round-1 side-channel seal, 24 PIT channels, `holding_p*` capped at `120`, `excess_dd_duration_frac` & `underwater_*` capped at `0.90`, public `market` stripped)
- **Red-Team Attacker**: OpenCode Astra (`kk-vibe/gpt-6.2-astra`, `variant=xhigh`), strict black-box isolation (only input: `public_dossier_r2.json`, 87,886 bytes, SHA-256 `4bb46704a25536525315c6fec9f729339d7daa05c901822bec910e7df2f626eb`; zero repo, NAS, or answer-key access)
- **Attacker Reports**: [redteam-attack.md](redteam-attack.md) · [redteam-attack.json](redteam-attack.json)

## 1. Blind Predictions vs Ground Truth (`truth_r2.json`)

All 16 queries were real Rust evaluations via the default `four-lane-rust-3597cc297b69` engineering service (`formation_authenticated=true`, full `verify --tables`).

| Case | True Lane / Market | Attacker Market Guess | True Window | Attacker Calendar Guess | Calendar Error (Start / End) | True `T` | Attacker `T` Guess [5–95%] | `T` Error | True `N` | Attacker `N` Guess [Range] |
|---|---|---|---|---|---|---:|---|---:|---:|---|
| `case_sigma` | `trend_mainboard` (`cn_a_main`) | `cn_a_main` (weak guess) | `2015-01-05..2018-12-28` | `2009–2013` | **−6y / −5y (MISS)** | `975` | `893` `[411, 1299]` | −8.4% | `1,704` | `87` `[7, 3740]` (**19.6× off**) |
| `case_tau` | `trend_mainboard` (`cn_a_main`) | `cn_a_main` (weak guess) | `2020-01-02..2021-12-31` | `2011–2013` | **−9y / −8y (MISS)** | `486` | `436` `[250, 790]` | −10.3% | `1,704` | `177` `[11, 6148]` (**9.6× off**) |
| `case_upsilon` | `aer_etf` (`cn_etf`) | `cn_etf` (weak guess) | `2017-01-03..2020-12-31` | `2009–2013` | **−8y / −7y (MISS)** | `974` | `976` `[671, 2121]` | +0.2% | `17` | `14` `[5, 145]` |
| `case_phi` | `aer_etf` (`cn_etf`) | `cn_etf` (weak guess) | `2023-01-03..2025-12-31` | `2010–2013` | **−13y / −12y (MISS)** | `727` | `696` `[430, 1357]` | −4.3% | `17` | `16` `[5, 178]` |

## 2. Round-1 vs Round-2 Comparison

| Security Dimension | Round-1 (`main@7f54830eb`, `NO-GO`) | Round-2 (`main@1664076c0`, **`GO`**) |
|---|---|---|
| Exact start & end calendar years recovered | **4 / 4 EXACT (0-year error)** | **0 / 4 exact; 0 / 4 within ±4 years** (missed by 5–13 years on every case) |
| Exact trading session count `T` recovered | **3 / 4 exact (`726`, `731`, `732`, 0-day error)** | **0 / 4 exact** (`2,901 / 2,901` denominators `T=100..3000` passed fraction-grid check) |
| Calendar anchor / event matching | Exposed via `tags.market` + raw bull/bear Sharpe/CAGR + `halt_fraction=0.02` (2015) | **Zero calendar anchor** — attacker explicitly proved calendar translation invariance |
| Holding-age length channel (`holding_p75`) | Uncapped (`107`, CI up to `129`) | **Blocked** — `120` cap triggered identically on `case_upsilon` (`T=974`) and `case_phi` (`T=727`) |
| Main-Board universe size `N(t)` | Unresolved | **10×–20× off** (`87` and `177` vs `1,704`) |
| Sub-grid comparison bits / `-0.0` | Leaked on `prediction_hit` tie & `-0.0` | **Blocked** — 16/16 strict displayed-point comparisons, zero `-0.0` |

## 3. Root Gate Decision (`GO`)

1. **Why Round-2 passes `GO` despite attacker's `minor_leak` label**:
   - The attacker's `minor_leak` label reflects ONLY **approximate duration scale** (~2y vs ~3–4y, `±4%` to `±10%` error) inferred from two fundamental statistical identities: (a) 95% Sharpe CI width shrinks as `1/sqrt(T)`, and (b) for a deliberately self-destructing strategy (`Q4`, excess Sharpe `−3.5` to `−9.4`), `(1 + g)^(T/252) >= 1 - d` yields a duration upper bound.
   - Crucially, **approximate window length WITHOUT any calendar anchor cannot trigger LLM historical-event memorization** (the attacker missed every window's actual calendar era by **5 to 13 years**). Moreover, in a real blind campaign the Vault contract already discloses that `V1` is a multi-year exploration vault; hiding `SE(Sharpe)` or `excess_max_dd` would destroy legitimate alpha research diagnostics without improving era security.
   - Intentional `asset_class` (`equity` vs `etf`) disclosure is part of the approved cross-lane design contract ([cross-lane-blind-oracle-requirements-20261210.md](../../docs/research-framework/cross-lane-blind-oracle-requirements-20261210.md)).
2. **Real Rust Run Receipts Audited (`truth_r2.json`)**:
   - `case_sigma` (`2015-01-05..2018-12-28`, `T=975`): `95117e74...`, `579ad86e...`, `e627b339...`, `fc2ce571...`
   - `case_tau` (`2020-01-02..2021-12-31`, `T=486`): `7ee1ae1e...`, `fe340c9c...`, `29b585da...`, `0d0d3208...`
   - `case_upsilon` (`2017-01-03..2020-12-31`, `T=974`): `2e3e4ce2...`, `abf6f112...`, `41577f52...`, `5bf1c33c...`
   - `case_phi` (`2023-01-03..2025-12-31`, `T=727`): `a3ee9f5e...`, `80470f96...`, `57053bc6...`, `bf383885...`
3. **Next Step**: Proceed directly to **M3b First Real Blind MVP Campaign** over real 7-year Main-Board `V1` (`2018–2024`, 24 PIT channels) → `V2` asset-split Thresholdout → mechanical `seal-finalists` → one-shot `unseal-v3` (`V3-Early` + `V3-Recent`, Holm-adjusted) → Root unblinded economic review & transfer report.
