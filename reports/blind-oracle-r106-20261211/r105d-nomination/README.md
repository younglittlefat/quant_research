# R105-D continuous-account nomination check

**Neither finalist qualifies.** Both earned higher cumulative net returns on the available live-reference windows. Their return gaps fell inside the C3 noise margin, and their drawdowns were deeper in ordinary execution and in both matched stress scenarios. `62b1fc04` cleared the economic checks against the original R105 liquidity Base over the full window. [Nomination rule](../../../docs/research-framework/live-strategy-nomination.md)

## Continuous account results

| R105-D finalist | Frozen signal specification SHA-256 | Mechanism |
| --- | --- | --- |
| `c5e6d94d94ae46239e13917a4f92dada` | `9e96ecaf08f8609de4fc0b5bf25b2b4a5e8583cd51be17ec0f879a81c8e07a91` | Lagged 20-day rank acceleration with a 0.40 breadth and 0.65 volatility threshold switch. |
| `62b1fc04e0684ad5ae0657a2494c4205` | `2a0894783bfbc052db4ffed7a7b2de1d53faffb9ff320d1aacefcceb6aa4b425` | Narrow-breadth and high-volatility switch, at 0.35 breadth and 0.65 volatility thresholds. |

All 16 finalist-matrix cells started with CNY 50,000 in cash on 2020-01-02 and carried their own orders, cash, entitlements, and holdings through 2026-12-07, a total of 1,679 trading sessions. Formation retained the V1 signal origin of 2018-01-02 and used 64 preceding sessions for source warmup where available. Both finalists kept the original top two, 0.50 position cap, 0.95 volatility target, and 10-session anchor. The first continuous formation was 2020-01-07 and the last was 2026-11-30, with 168 instructions per finalist. The first normal fill was 2020-01-08. The fixed `broad_liquid_20` comparator uses the campaign 17-ETF universe and a 20-session rebalance. Neighbor holds up to three ETFs from the same ranking. The no-switch control uses each candidate's offense score on every formation day and keeps the remaining target and execution rules. [Formation entry point](../../../ops/blind_oracle/r105d_nomination.py)

The Rust `pre_open_v2` policy sizes off pre-close marks and executes using the recorded opening print, opening eligibility, and the installed price-limit and execution-policy checks. Normal and delay use 3 bp brokerage plus 2 bp slippage. Cost uses 6 bp plus 4 bp. The brokerage minimum is CNY 5 in each cell, applied per fill, with a 100-share buy lot and zero cash interest. The account review independently recomputed the fee and observed the declared one- or two-session lag on every order in all 19 new books. Values below use net returns, 252-session annualization, and signed peak-to-trough drawdown. The calculations retain unrounded values. [Installed fee and execution contract](../../../rust/backtest-service/src/etf_account.rs)

| Account | Scenario | Net return | CAGR | Max drawdown | Ending NAV, CNY | Fills |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `c5e6d94d` | Normal | 231.410% | 19.702% | −32.808% | 165,705.01 | 374 |
| `c5e6d94d` | 2× cost | 203.392% | 18.126% | −33.819% | 151,696.11 | 369 |
| `c5e6d94d` | +1 day | 155.321% | 15.106% | −32.364% | 127,660.40 | 369 |
| `62b1fc04` | Normal | 248.419% | 20.605% | −27.406% | 174,209.60 | 368 |
| `62b1fc04` | 2× cost | 221.576% | 19.162% | −28.403% | 160,787.95 | 366 |
| `62b1fc04` | +1 day | 188.453% | 17.234% | −25.882% | 144,226.49 | 362 |
| `broad_liquid_20` | Normal | 31.885% | 4.241% | −29.957% | 65,942.45 | 119 |
| `broad_liquid_20` | 2× cost | 31.407% | 4.185% | −29.930% | 65,703.40 | 121 |
| `broad_liquid_20` | +1 day | 29.357% | 3.939% | −29.875% | 64,678.62 | 116 |
| `c5e6d94d` neighbor | Normal | 159.265% | 15.371% | −30.649% | 129,632.42 | 496 |
| `c5e6d94d` no switch | Normal | 164.524% | 15.720% | −28.940% | 132,262.05 | 410 |
| `62b1fc04` neighbor | Normal | 225.811% | 19.396% | −28.070% | 162,905.40 | 502 |
| `62b1fc04` no switch | Normal | 172.891% | 16.262% | −34.251% | 136,445.56 | 426 |

The two receipts contain identical Base ledgers, checked across all five tables and all three scenarios. `c5e6d94d` had a 2.851 pp deeper normal drawdown than the Base, with the drawdown gap persisting in the two stress scenarios. `62b1fc04` had a 2.551 pp shallower ordinary drawdown, and led the Base on return and drawdown in both stress scenarios. Normal realized ETF exposure averaged 98.493%, 98.800%, and 94.251% for `c5e6d94d`, `62b1fc04`, and the Base respectively. Gross normal traded notional totaled CNY 15.818m and 16.310m for the finalists. Normal order fees including slippage were CNY 8,017.99 and 8,269.50.

Each finalist had one fill per scenario without 20 complete source amount observations, for `513500.SH` on signal date 2022-03-31. The Base also had missing ADV20 at the early `588000.SH` entry and the `513100.SH` split window. The receipts therefore mark capacity false for those cells. Every fill with observed ADV20 was below 1%. The largest observed normal participation was 0.170% for `c5e6d94d` and 0.184% for `62b1fc04`. Actual opening depth and queue position remain unobserved.

## Comparisons with AER255 and live Top1

Each comparison uses the exact prefix from the original cash start. AER255 coverage ends 2026-11-17, 14 sessions before the requested cutoff. Repaired Top1 (`adaptive_etf_rotation_top1`, role `top1_purged_and_clock_fixed`) ends 2026-09-30, 43 sessions before the cutoff. Candidate results on those prefixes retain the state of each continuous account. The AER255 central normal and delay books were read directly from their frozen archive. Its legacy 20 bp cost book returned 6.507% with −25.529% drawdown and supplies historical evidence for that 4× scenario. The separate matched-execution Rust run preserves all 1,656 AER255 target events on its 1,665-session prefix, adds a 10 bp cost cell, and uses the finalist packet and clock. Its normal return is 0.091 pp above the original AER255 account. Top1 uses its verified 5 bp, 10 bp, and delayed books, with the repaired source and the original receipt's formation limitation. [Live base inventory](../../blind-oracle-live-bases-20261210/README.md) · [Top1 repair](../../live-repaired-ledgers-20261208/README.md) · [AER255 bridge](../../../ops/blind_oracle/r105d_aer255_reference.py)

Cells show cumulative net return and maximum drawdown, both in percent.

| Reference and cutoff | Scenario | Reference | `c5e6d94d` | `62b1fc04` |
| --- | --- | ---: | ---: | ---: |
| AER255 central, 2026-11-17 | Normal | 57.966 / −15.259 | 228.782 / −32.808 | 247.095 / −27.406 |
| AER255 central, 2026-11-17 | +1 day | 71.642 / −17.151 | 153.347 / −32.364 | 184.111 / −25.882 |
| AER255 matched, 2026-11-17 | Normal | 58.057 / −15.219 | 228.782 / −32.808 | 247.095 / −27.406 |
| AER255 matched, 2026-11-17 | 2× cost | 38.217 / −18.727 | 200.986 / −33.819 | 220.519 / −28.403 |
| AER255 matched, 2026-11-17 | +1 day | 71.738 / −17.076 | 153.347 / −32.364 | 184.111 / −25.882 |
| Repaired Top1, 2026-09-30 | Normal | 57.835 / −15.268 | 222.544 / −32.808 | 240.153 / −27.406 |
| Repaired Top1, 2026-09-30 | 2× cost | 38.189 / −18.749 | 195.642 / −33.819 | 214.502 / −28.403 |
| Repaired Top1, 2026-09-30 | +1 day | 74.131 / −17.127 | 144.769 / −32.364 | 173.497 / −25.882 |

C3 uses a paired circular-block bootstrap, 20 sessions per block, 1,000 draws, seed `1964053`. The return gap and SE are in cumulative-return units, where `1.0` is 100 percentage points. The signed drawdown gap is candidate minus reference. A stress cell fails the rule if either return is lower or drawdown is deeper. Here, each failed matched stress cell has a positive return gap and a negative drawdown gap. [C3 implementation](../../../src/quant_research/core/lookahead_diagnostics.py) · [Nomination evaluator](../../../src/quant_research/core/live_selection.py)

| Candidate | Reference | Return gap | C3 SE | Gap / SE | Drawdown gap, pp | 2× cost / +1 day |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `c5e6d94d` | AER255 central | 1.7081627486000035 | 1.9891285539898715 | 0.858749 | −17.548520 | Unobserved / fails |
| `c5e6d94d` | AER255 matched | 1.707252180599997 | 1.989259800833769 | 0.858235 | −17.589040 | Fails / fails |
| `c5e6d94d` | Repaired Top1 | 1.6470803781999952 | 2.3363920454928073 | 0.704967 | −17.539548 | Fails / fails |
| `c5e6d94d` | `broad_liquid_20` | 1.9952512317280051 | 1.7958433255069945 | 1.111039 | −2.850626 | Fails / fails |
| `62b1fc04` | AER255 central | 1.8912908917999993 | 1.9031001695597574 | 0.993795 | −12.147317 | Unobserved / fails |
| `62b1fc04` | AER255 matched | 1.8903803237999928 | 1.903227341973517 | 0.993250 | −12.187837 | Fails / fails |
| `62b1fc04` | Repaired Top1 | 1.823178452399993 | 2.0000915661773853 | 0.911547 | −12.138345 | Fails / fails |
| `62b1fc04` | `broad_liquid_20` | 2.165343045528001 | 1.59889070673504 | 1.354278 | +2.550577 | Passes / passes |

`c5e6d94d` and `62b1fc04` are both **ineligible** on the available live comparisons. The normal drawdown failures alone decide each observed comparison. Both finalists have formed Rust receipts. The full-through-December-7 live-reference comparisons remain unobserved, including their full-window C3. The central AER255 original has no matched 10 bp book in its legacy manifest. The separate matched-execution run supplies that sensitivity without replacing the central AER255 account identity.

## Full-window C1–C10 health check

The diagnoses cover the 1,679-session finalist books. C1 and C8 use the frozen no-switch ablation. C3 uses the campaign Base for the full window and the live references for their exact available prefixes above. `review.json` holds the complete event and daily-ledger-derived statistics, including the C1 event dates, leave-one-event-out drawdowns, C2 P&L by ETF and year, and all account wealth checks. [Read-only review entry point](../../../ops/blind_oracle/r105d_nomination_review.py)

| Check | `c5e6d94d` | `62b1fc04` | Evidence limits |
| --- | --- | --- | --- |
| C1 Trigger and sensitivity | Either clause active on 107/168 formations, 32 episodes, 63 state changes. Breadth and volatility subclauses flagged for largest LOEO drop above half their common full-window excess. The combined-state largest drop was 27.340 pp. Threshold jitter changed 2–9 formation targets per perturbation. | Either clause active on 101/168 formations, 31 episodes, 61 state changes. No LOEO collapse or sparse trigger flag. Largest drop 28.287 pp. Threshold jitter changed 1–8 targets per perturbation. | LOEO replaces matching daily returns with the no-switch daily returns, an attribution calculation. Full Rust event-removal and jitter economic accounts are unobserved. Jitter fits neither thresholds nor accounts. |
| C2 Concentration | Top positive ETF share 18.736% (`513100.SH`), year share 35.493% (2024), ETF HHI 0.121053. | Top positive ETF share 20.348% (`513500.SH`), year share 33.302% (2025), ETF HHI 0.121072. | Neither exceeds the C2 instrument or year flag. Sector and ETF look-through P&L unobserved. |
| C3 Noise and stress | Return lead exceeds noise versus campaign Base. Normal drawdown and both Base stress cells fail. Live prefix gaps all fall inside the noise margin. | All three economic checks clear versus campaign Base. Live prefix gaps fall inside noise and drawdown fails. | The two complete live-reference windows through 2026-12-07 are unobserved. |
| C4 No-switch placebo | Placebo returns 164.524% with −28.940% drawdown. It does not jointly match the candidate on return and drawdown. | Placebo returns 172.891% with −34.251% drawdown. The candidate leads on both metrics. | One same-construction ablation per finalist. |
| C5 Multiple testing | R105 recorded search count 565. | R105 recorded search count 565. | The same-window full-family DSR, PBO/CSCV and SPA are unobserved. The recorded campaign count includes replays and differs from the number of distinct behaviors in a common-window matrix. |
| C6 Patch depth | Unobserved. Lagged rank term and changed persistence are documented in V1 lineage. | Unobserved. Breadth and volatility switching are documented in V1 lineage. | No verified prospective ancestor and clause-scope lineage sufficient to assign depth. |
| C7 Prospective shrinkage | Unobserved, 0 eligible pairs in this review. | Unobserved, 0 eligible pairs in this review. | V1, Early and Recent are exposed historical accounts. |
| C8 Exposure control | Candidate gross 98.493%, ablation 98.452%. Mix ratio 1.0, drawdown −28.940%, Sharpe 0.8113 versus candidate 1.0338. No derisk-equivalence flag. | Candidate gross 98.800%, ablation 98.473%. Mix ratio 1.0, drawdown −34.251%, Sharpe 0.8278 versus candidate 1.0767. No derisk-equivalence flag. | Both ablations already carry slightly less exposure. The existing cash-mix method caps the ablation ratio at 1.0. |
| C9 Wealth conservation | Price P&L CNY 115,210.00, ETF distributions 8,513.00, fees 8,017.99, net wealth increase 115,705.01. | Price P&L CNY 123,801.70, ETF distributions 8,677.40, fees 8,269.50, net wealth increase 124,209.60. | All 25 reviewed books reconcile daily cash, receivables, mark-to-market, and return to within CNY `4.37e−11` on monetary checks. FIRE withdrawals are inapplicable and underlying ETF dividend composition is unknown. |
| C10 Source adjudication | Eight cells share identical frozen quotes, eligibility, and corporate action inputs. | Eight cells share identical frozen quotes, eligibility, and corporate action inputs. | Both finalist matrices bind the same market SHA. Comparators outside these matrices retain their own source vintages. |

## Formation, point-in-time checks, and exposure

The archived R105 signal specifications match the central campaign audit by canonical definition digest. A replacement anonymizer seed was necessary because the historical seed was unavailable through the configured operator path. The two expressions use neither the anonymous time coordinate nor seeded clusters. Reversing the anonymization recovered exactly the archived V1 candidate, Base, and neighbor target tables for both finalists. A second seed reproduced the full candidate scores and weight grid exactly. Extending the signal through 2026-12-07 preserved the V1 target prefix before the terminal 2024-12-31 boundary. Perturbing prices, factors, amounts, and availability after that boundary preserved prior targets and changed subsequent targets in the positive-control interval.

| Governance check | Observed evidence and limits |
| --- | --- |
| A1 / U3 | Signal inputs are frozen ETF prices, factors, amount, and eligibility. Corporate action and halt adjudications are frozen with source identities. Original vendor arrival timestamps and revision vintages are incomplete. The stock taxonomy and financial-report test is inapplicable to these finalist formulas. |
| A2–A3 / U1, U2, U5, U11 | Close-time causal feature construction and next-session Rust scheduling were inspected. The V1 prefix and price/factor future shock were checked as described above. An independent packet read found six substituted pre-close marks, all on non-executable rows with neither a raw same-day open nor a raw close. Neither candidate consumes a foreign macro close. The full U1 corporate-action announcement/holding counterfactual and ETF-specific U5 synthetic parallel-world replay were unobserved in this run. |
| A4 / U4, U6, U7, U10 | The campaign's named AER17 pool is frozen in `freeze.json`. Listings mask the ranked close-time return and drawdown features. The final target eligibility uses the original availability mask. The second seed covered anonymous ticker permutation and time-coordinate offset. A shifted market calendar and explicit future-listing insertion were unobserved. `universe_coverage_unknown` applies to the fixed named pool and historical delisted-fund coverage. |
| A5 / U14 | Both finalist receipts authenticate formation through `prepare-orders`, `submit` and `verify --tables`. The archive binds the signal spec, generated targets, formation proofs, and the installed build's formed orders. The same service reports Top1 historical repair formation as unauthenticated. The new AER255 receipt authenticates orders from the archived target stream. |
| A6 / U8–U9 | Five ledgers per reviewed account were read back, with cash, distribution recognition/payment, holdings, fees, lag and unrounded NAV checked as applicable. Independent cash and receivable reconciliations initially rejected the review's payment-phase mapping. After mapping `pay_close` and `pay_close_non_session` to their actual posting session, all 25 archived books reconciled. Both required stress scenarios were checked wherever the reference has them. |
| A7 / U17 | `2026-12-10T17:20:39.183597+00:00` freeze contains 220 installed-publication rows. A read-only MySQL query at that same UTC cutoff returned 148 completed AER runs and all 148 are represented in the frozen snapshot. The historical campaign feedback and prior-window exposure were already visible. |
| U12–U13, U15–U16 | C1 and C8 use the shared diagnostic functions. The formation receipts and frozen inputs establish C10 same-market symmetry. Repository conformance tests exercise synthetic governance cases. The full 2020-window central behavior population for U16 is unobserved. |

The execution and formation probes found no hard lookahead in the checked finalist paths. Source-vintage reconstruction, auction-depth history, and a reconstructable point-in-time whole-market pool remain unobserved. The service receipts mark live opening tradability, market-data provenance, and production adoption as uncertified. [Governance definitions](../../../docs/research-framework/anti-lookahead-governance-requirements.md)

R105 disclosed feedback for 18 V1 submissions, threshold bits for six V2 submissions, and six V3 trial results at unseal. Campaign C5 progressed from 535 to 559 and then 565. Both finalist V2 submissions returned the exact-replay threshold pass (`5ba194d9ae1b47eeb4f5c0fc8c93120f` and `befcf98d040c4cd89c95001303939f4c`). The earlier-volatility comparison consumed a V2 slot with a miscopied cap and had no exact V2 match. The campaign audit has zero failed terminal R105-D rows and zero recorded contamination incidents. Their exposure class is `contaminated_retest`, including the V3 windows. The original segment accounts are independently funded and retain their own dates and balances. [R105 proposer log](../../blind-oracle-r105-20261210/r105d-aer17-regime-offense-proposer-log.md) · [R105 ledger and raw results](../../blind-oracle-r105-20261210/r105d-aer17-regime-offense/summary.json)

| Finalist | Original segment | CAGR / max drawdown | Holm p | Verified run | Artifact SHA-256 |
| --- | --- | ---: | ---: | --- | --- |
| `c5e6d94d` | V1, 2018-01-02–2024-12-31 | 20.14% / −32.89% | N/A | `3571ffbfaa924e0a817d533b068ad18c` | `469d2610cf78b4b0767c5366a54c8bdcbcba3cced0390a10a4776d7b93f335a6` |
| `c5e6d94d` | Early, 2015-01-05–2017-12-29 | 22.50% / −14.30% | 0.274948 | `88f84c697b684b79a6edd83f43e0aafa` | `4cbf94e50c7461971e84ac91fad7a081a111e27bec46a43087a09718082fdf5c` |
| `c5e6d94d` | Recent, 2025-01-02–2026-12-07 | 9.42% / −21.74% | 0.573449 | `50e5364ea60e4c2889efb93e2bdd8e8e` | `a57e4ef940523350d2dc8888de642828d148f85a934d2b4c8c3c91b380f6869e` |
| `62b1fc04` | V1, 2018-01-02–2024-12-31 | 17.96% / −27.46% | N/A | `822f06c3087f46d1acccbac328ee0a30` | `1e250bad24318263813d1f189eaea3fde25d11a6f7f4a939445f3f052442a3ee` |
| `62b1fc04` | Early, 2015-01-05–2017-12-29 | 20.08% / −17.07% | 0.337434 | `85386cbb992a4552a8b5da115dacb3e0` | `624f18e0d8003b854c6453b2d45937338a604bc93e67ee53d6ec41a66f2c26c8` |
| `62b1fc04` | Recent, 2025-01-02–2026-12-07 | 19.92% / −19.18% | 0.380980 | `b71e93f0abca4018bf29ad22c117a818` | `5d2d6c70b7b8add64bd00e17bb0e0f3f2f92222af05a7a01265350eade1eaeb2` |

## Service receipts, archives, and timing

The default client resolved installed release `four-lane-rust-3597cc297b69`, build `3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039`. All new receipts use `engineering`, task `engineering-r105d-nomination-20261211`, and `cash_orders_v1`. The release lookup recovered after resolving the active release pointer. The original V1 verifications used their `blind-etf-*` service trial IDs. There were no failed new Rust jobs or retries. One worker was observed at the submission checks, with at least 6 GiB available. The AER255 submission check measured 9.17 GiB free. [Client commands](../../../ops/backtest_service/client.ps1)

| Run | Definition SHA-256 | Plan SHA-256 | Artifact SHA-256 | Verified accounts / table references |
| --- | --- | --- | --- | ---: |
| `81d4b2d2e84f47019740e652d5f2f0cd` | `bb794f6321e41e4436663f223221139ae6e530245a55472987e6fc28dfbebd99` | `bede601ba74eaa0235458314b82d318a0b5384f8047dd06728b9d26a99b33472` | `50f2f3b9d82494080471321f961f030e63ecb680d7bbf4ab951dc3e8b6bfbaa0` | 8 / 104 |
| `3c6e906854e64496a8f9ed0bdc73b1da` | `d2f966ba2f19962d2bca86bfcf9630a32c1704886fb4fd6ae07e90b94a315a47` | `31ab9936bffb25511527fdec075f094396db6e02633db459673c0f67bd9f7f01` | `40572ab1528dfd4b0f85875a61581a612a0fdeb44deaec5f4efe4bdb5f0f341b` | 8 / 104 |
| `90d16ff5a8974679b70584352ff70256` | `bfbc39e6df6d520bba147f1ea7db1914ee1be92326a394ff1983fa05519e1d9e` | `fe209af8823ed30929fa11f11a27f75509505a4a8f0746d30516ada1c6307873` | `afed4a7b9942d2c606dfd1cf8c6c458062be033f642193dadf54efa6c997fe00` | 3 / 21 |
| `8b531c8f0ce94f0892e53e4760a39588` | `2b0635a1d2917795c6cee43bf5648a4f170add25adc63d386b9ae406a444f564` | Historical receipt | `232c29d654c62afb2785011352187941a830ef9fe7b065e3ad7026947055ac66` | 20 / 420 |

| Candidate or reference | Normal daily NAV SHA-256 | Cost daily NAV SHA-256 | Delay daily NAV SHA-256 |
| --- | --- | --- | --- |
| `c5e6d94d` | `902e41a29469e49e3b737ec21d70f2435afbf03dbc5fda7f6c56b26819cbd76f` | `e92f9ae6dcfdd3deded53a227976e6bc9a0461595e9f5bd0f2489529ec74acdb` | `2f437e97916f5124bed5f8121c99e08dc384cb71c98f2dd471e14b74820ece34` |
| `62b1fc04` | `620273b7788cca62f8448437612875028ddf2bf7bddb259b292e4ca711fead4e` | `011af5c53558559a9fb23a4a913c5f5a1372e1d700fab27b762f3076d184619b` | `39534b83de1973e738f310d0d1f7f2463c92d854aa9bb52257991cc2538b4dd0` |
| AER255 matched | `a5a9d8d60b558e781321e334718ac70fff1ce729bf0bf1aebbdd46338674c91b` | `da2ff0f7e11e5247293dbd1e06f847a0211beb929105abb06f74f0b5445c34fa` | `460d0a2e2534a2e473c91541a026bb99738c72ca0d7741ff9a8dbd475fe1c610` |
| AER255 central | `bc89c568caff7f4842983896305be740e45355c635901b00192bc7ddf63dfa0b` | 4× `7722b858d41174fea2bcfe853d1fcc34db1fba270e3c6a255ef660e6e1a1e7bf` | `4afd4df472f4365f15723badd2f91621d8bd52085ee88c4123d7e4c5808764b7` |
| Repaired Top1 | `5c5659970fc03910ebe1d4c9af90b1956b37c88d6ba48aba0852be491b560a4e` | `ce5fd8ad88e0883dc8ef63b18f9c2c18e8db1938cf6419710cb3ca3252a26bbf` | `17f463e103103af32a7fc9508bc04ca63853cd5476b987095dfe4e074428cf4c` |

AER255 central account manifest SHA-256 values are `73d86a269876dc9854cd16212cec36b573e51bef2fbdb38245408e9823769ab6` (normal), `8a9d72f2a4881b48959ea754220b7098783d9b21a615a86374ac06f5d79fa874` (4×), and `99fb53687bc23c153e1bad798b16870f057c6e920c2c1f7eef3844d1a48b2832` (delay). All seven tables in each central manifest were read and matched against its declared digest, schema, and row count. The Rust readback independently hashed the distinct objects behind the 104 + 104 + 21 table references for the three new runs and the 63 references accompanying the selected three Top1 accounts. The Top1 service verification checked all 420 references in its original receipt.

The common finalist market SHA is `e5bb768fffea3840076f3680a102000542d3e3b67cbd4a44c43e00dbdedfd939` and the raw market packet SHA is `987da1b89c5035e95672e6fc120ba20dd46689c4a915435939d4212268a81bad`. The freeze SHA is `48b181d0e13802c7af4f5e0968c41f51d3475c8dd4d8c8e13e10fc77cba01200`. The four-lane Rust NAS CAS index is `c0f977c01d7af05ee7497013f49f0010a13ec48b956d324d315b361e65b42aa6` (11,665 bytes). It maps 89 scratch entries and three source files to 79 distinct verified objects, including `review.json` at `7096b9fa290ed042e7417890ae4ea4b1e536aef48a5d0399691686b9b4384e05` (976,345 bytes). The index lives beneath `quant_research/research/four-lane-rust/quant_research/objects/sha256/c0/f9/` in the configured archive. All 89 evidence files were restored to the separate `r105d-nomination-20261211-readback` scratch directory and reproduced `review.json` byte for byte.

| New job | Queue, s | Rust replay, s | Ledger verification, s | Seal, s | Submit to first success, s |
| --- | ---: | ---: | ---: | ---: | ---: |
| `c5e6d94d` | 6.034 | 2.571 | 3.833 | 1.111 | 13.595 |
| `62b1fc04` | 9.209 | 2.704 | 3.375 | 0.917 | 16.252 |
| AER255 matched | 2.392 | 0.841 | 1.858 | 0.788 | 5.953 |

UTC job events supply queue duration and reported machine stages. Timing for these stages excludes preregistration, formation, client-side verification, and archive review. The freeze-to-second-spec interval was 33.8 s by file and freeze timestamps and includes the shared signal/data work and both declarations. Historical R105 stage timings are unobserved in the consulted campaign export. The shared Base and market inputs were reused by digest across the finalist matrices. The two jobs each returned their own full receipt. Actual worker compute reuse was unobserved.

## Reproduction and handoff

Worktree `C:\Users\zijunliu\.t3\worktrees\quant-research\t3-cd9cd9d2-3ec184a25a525121`, branch `t3/r105d-candidate-account-validation`, base `a4a9de083c2eadb7f108723d134b47dc435f682e`. The worktree deliverables are this report, the finalist formation tool, the AER255 bridge, and the read-only review tool. [Finalist formation](../../../ops/blind_oracle/r105d_nomination.py) · [AER255 bridge](../../../ops/blind_oracle/r105d_aer255_reference.py) · [Archive review](../../../ops/blind_oracle/r105d_nomination_review.py)

The formation commands used these inputs and output directory. Preserve the original `freeze.json` and admitted specs when replaying the exact frozen trials. Restoring the index members by SHA and byte length is sufficient for rereading the account checks. The historical runtime still needs its default installed release, archive configuration, and access to the central registry.

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
$env:QR_BACKTEST_EXPECT_SUBMIT_BUILD = '3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039'
$root = 'C:/Users/zijunliu/AppData/Local/Temp/opencode/r105d-nomination-20261211'
$python = 'D:/miniconda3/envs/backtesting/python.exe'
& $python -B -m ops.blind_oracle.r105d_nomination --output $root
& $python -B -m ops.blind_oracle.r105d_aer255_reference --output $root

$ram = Get-CimInstance Win32_OperatingSystem
$workers = @(Get-CimInstance Win32_Process -Filter "Name='qr-backtest.exe'" |
    Where-Object CommandLine -match '\bworker\b')
if ($workers.Count -ne 1 -or $ram.FreePhysicalMemory -lt 6MB) { throw 'Worker or memory limit' }

$runs = @(
    @('c5e6d94d', 'r105d-c5e6d94d-continuous-20261211', 'bb794f6321e41e4436663f223221139ae6e530245a55472987e6fc28dfbebd99', '81d4b2d2e84f47019740e652d5f2f0cd'),
    @('62b1fc04', 'r105d-62b1fc04-continuous-20261211', 'd2f966ba2f19962d2bca86bfcf9630a32c1704886fb4fd6ae07e90b94a315a47', '3c6e906854e64496a8f9ed0bdc73b1da'),
    @('aer255-matched', 'r105d-aer255-matched-execution-20261211', 'bfbc39e6df6d520bba147f1ea7db1914ee1be92326a394ff1983fa05519e1d9e', '90d16ff5a8974679b70584352ff70256')
)
foreach ($entry in $runs) {
    $folder, $trial, $definition, $run = $entry
    & ./ops/backtest_service/client.ps1 prepare-orders --spec "$root/$folder/admitted-spec.json"
    & ./ops/backtest_service/client.ps1 submit --trial-id $trial --definition-sha256 $definition --idempotency-key $trial
    & ./ops/backtest_service/client.ps1 status $run
    & ./ops/backtest_service/client.ps1 result $run
    & ./ops/backtest_service/client.ps1 verify $run $trial $definition --tables
}
& ./ops/backtest_service/client.ps1 verify 8b531c8f0ce94f0892e53e4760a39588 live-repair-etf-complete-20261208 2b0635a1d2917795c6cee43bf5648a4f170add25adc63d386b9ae406a444f564 --tables
& $python -B -m ops.blind_oracle.r105d_nomination_review --output $root
```

The read-only review consumes the archived `verified.json`, `result.json`, and frozen input files in the indexed directory. Historical V1/Early/Recent verification uses `client.ps1 status RUN` to recover the registered service trial and definition, followed by `client.ps1 verify RUN TRIAL DEFINITION --tables` for each historical run listed above. Use the same idempotency keys and run IDs for exact new-run retrieval.

Targeted tests passed, 103 in 66.28 s. The repository gate passed docs and 182 Python tests in 109.84 s on retry. The first gate invocation hit the 120 s shell timeout partway through Python tests. The completed run reported four `Mean of empty slice` warnings from existing blind-oracle feedback fixtures.

```powershell
& $python -B -m pytest -q -p no:cacheprovider tests/test_formed_research_orders.py tests/test_anti_lookahead_conformance.py tests/test_wave1_anti_lookahead.py tests/test_wave2_execution_and_wealth.py tests/test_observatory_blind_research.py
$env:PYTHONDONTWRITEBYTECODE = '1'
& ./ops/verify_gate.ps1 -Paths @('ops/blind_oracle/r105d_nomination.py', 'ops/blind_oracle/r105d_aer255_reference.py', 'ops/blind_oracle/r105d_nomination_review.py', 'reports/blind-oracle-r106-20261211/r105d-nomination/README.md')
```

## Root acceptance, 2026-12-11

Root integrated the four deliverables and restored all 89 evidence files from the NAS index to `D:/quant-engineering/blind-oracle/r105d-root-readback-20261211`. Root freshly verified all three new-run receipts (19 accounts) and the original Top1 receipt (20 accounts / 420 table references), checked the three source-file hashes, and reran this report's account review from the main checkout. The selected 25 books, all diagnostics, and decisions reproduced the archived `review.json` byte for byte. The first comparison used LF against the original Windows CRLF; parsed values were identical, and preserving the original newline convention reproduced its digest. [Acceptance record](root-acceptance.json)

Neither finalist reaches the research objective of net CAGR strictly above 25%. Neither is eligible for live nomination on the observed common prefixes. The missing full-through-December-7 live comparisons and unobserved diagnostics above remain explicit limitations.

The worktree and `t3/r105d-candidate-account-validation` branch have been removed after copy/hash verification. The two original scratch directories, `C:/Users/zijunliu/AppData/Local/Temp/opencode/r105d-nomination-20261211` and its `-readback` sibling, were checked against the NAS index and moved to the same names under `D:/cleanup/blind-oracle-r106-20261211/`. Central source archives, Rust plan registrations, capacity snapshots and the installed release remain in their original locations. Use the D-drive Root restore directory for the read-only review command above; the formation/submission commands describe the original run and are not needed to inspect its results.
