# R107 ETF Correlation Allocation

**Status: frozen pre-return design.** This is a white-box allocation study on already exposed AER17 history. It does not make a blind-proposer claim. No account was submitted and no portfolio outcome was calculated in this stage. The exact design and source identities are in [freeze.json](freeze.json).

## Mechanism

The existing `trailing_clusters` output is not suitable as a duplicate-holding test. It classifies each ETF by its Pearson correlation with one of a fixed set of reference prototypes; the labels are seed-permuted categorical values, and label zero means insufficient paired history. Equal labels therefore do not mean the holdings are pairwise correlated, and the numeric labels cannot be ordered or multiplied. This study uses one direct pairwise-correlation family instead of mixing cluster and correlation rules.

For each existing 10-session formation close, compute pairwise Pearson correlations from the prior 20 adjusted-close daily returns through that close, requiring at least 15 paired observations. Preserve the parent score, eligible rank mask (`rank(method="max")`), top-two seats, weight denominator, volatility target, cap, signal anchor, formation clock, and execution timing. Process parent seats by rank, score descending, then canonical ETF code. A missing or insufficient pair for a parent seat is not evidence of duplication, so that parent seat stays. Once a parent seat is confirmed duplicated, scan at most the next five eligible lower-ranked ETF names in the same deterministic order, including across numeric rank gaps caused by ties. A replacement qualifies only when its pairwise correlation is observed and below the threshold against every retained seat. If none qualifies, the seat stays in cash; other weights are not scaled.

This path does not consume `cluster_id`, anonymizer seed, or proposer-visible correlation features. The correlation axis is explicitly the 20-session time window for each ETF pair. The implementation does not use sandbox `mean` or `std`; the R107 B global-reduction issue is outside this allocation change, and `sandbox.py` is untouched.

## Frozen Definitions

The parent is R105-D `2a089478`, definition SHA-256 `2a0894783bfbc052db4ffed7a7b2de1d53faffb9ff320d1aacefcceb6aa4b425`, with the existing offense/safe score and the `volatility_percentile > 0.65 OR breadth_percentile < 0.35` safe-state switch. It retains top 2, 0.50 position cap, 0.95 volatility target, and the 2018-01-02 / 10-session anchor. The exact score expressions and implementation digest are frozen in [freeze.json](freeze.json).

| Candidate | Pairwise correlation ceiling |
|---|---:|
| `corr-050` | 0.50 |
| `corr-060` | 0.60 |
| `corr-070` | 0.70 |
| `corr-080` | 0.80 |
| `corr-090` | 0.90 |

These are five distinct, predeclared allocation definitions in one mechanism family. They are parameter variants, not five independent economic mechanisms. The direct parent with the rule off is both the parent comparison and mechanism-removal control. The fixed `broad_liquid_20` remains the real base. For correlation-enabled candidates, the existing AER `neighbor` account role carries the exact direct-parent target grid. Each Rust receipt therefore has candidate, direct parent, and `broad_liquid_20` roles without adding a role or ledger. The legacy top-three neighbor remains unchanged when correlation is off.

An unfilled seat leaves cash and lowers portfolio exposure. Any observed effect is therefore the joint result of replacement diversification and residual cash, not a pure correlation effect; this design does not add a matched-exposure account. Every economic review must show target gross weight, realized exposure and cash against the direct parent for every period and scenario, and must not attribute the full return difference to correlation reduction alone.

Before any account run, canonical target-stream hashes must show five distinct candidate streams. A duplicate realized stream is one candidate only; no duplicate account is submitted and no replacement threshold is introduced after outcomes. If fewer than five distinct streams remain, stop and return to Root without calculating outcomes.

## Account Protocol

Use the existing AER contract: CNY 50,000 independent cash start per account, the full frozen AER17 universe, and the existing close-formation / Rust opening execution. V1 is 2018-01-02 through 2024-12-31. Early (2015-01-05 through 2017-12-29) and Recent (2025-01-02 through 2026-12-07) are separate CNY 50,000 accounts; do not concatenate them or call them independent confirmation. All windows remain `contaminated_retest`.

All five frozen variants receive full V1 normal, 2x-cost, and +1-session-delay accounts against both the exact direct parent and fixed `broad_liquid_20`. For each variant's V1 plan, the existing candidate, parent, and base roles form nine role-by-scenario account cells. After those V1 accounts are verified and reviewed, rank all five once by full-period V1 normal net CAGR, annualized as `(ending_NAV / 50,000) ** (252 / observed_V1_sessions) - 1`. This ordering is equivalent to ordering the candidate-minus-parent CAGR because the same parent is used for all five. Resolve exact CAGR ties by ascending canonical JSON of the frozen definition summary, then ascending candidate ID. Lock the first three before any Early, Recent, or continuous-follow-up account outcome is read. Do not change that shortlist in response to later results.

Run only the locked three in Early and Recent as separate normal-only accounts and in a fresh cash-start continuous follow-up from 2020-01-02 through 2026-12-07. The continuous account preserves the original 2018 signal anchor and 10-session clock and carries actual positions, cash, entitlements, and NAV without scaling or restarting the signal clock. Each follow-up compares candidate, exact parent, and base. Report max drawdown, target gross, realized exposure and cash versus parent, turnover, and fees for every period and scenario.

| Stage | Frozen plan/receipt calls | Account cells |
|---|---:|---:|
| Five V1 variants, candidate/parent/base x normal/2x/delay | 5 | 45 |
| Three locked variants, Early and Recent x candidate/parent/base x normal | 6 | 18 |
| Three locked variants, 2020 continuous x candidate/parent/base x normal | 3 | 9 |
| **Total planned after Root acceptance** | **14** | **72** |

The repeated parent and base cells are part of each matched candidate receipt; they are not additional candidate definitions. Current actual registrations, submissions, runs, verified receipts, account cells, and allocation C5 increment are all zero. Record all actual `prepare-orders`, submit, verify, retry, failure, and receipt counts at execution rather than substituting these planned counts.

| Scenario | Total nominal cost | Brokerage / slippage | Execution lag |
|---|---:|---:|---:|
| Normal | 5 bp | 3 bp / 2 bp, CNY 5 minimum | 1 session |
| Double cost | 10 bp | 6 bp / 4 bp, CNY 5 minimum | 1 session |
| Delay | 5 bp | 3 bp / 2 bp, CNY 5 minimum | 2 sessions |

The historical windows are exposed. Positive V1 CAGR difference is a descriptive improvement only; robustness, 2020 continuous-account results, the existing noise/drawdown/stress nomination checks, and live qualification remain separate decisions. This design adds no drawdown gate and makes no future qualification claim. No result-driven threshold changes, extensions, or candidate substitutions are allowed.

The R107 freeze carries an inherited AER C5 lower bound of 595. This allocation stage has submitted no trial and advances no count. If all five variants are later admitted, their five distinct candidate definitions are the allocation search contribution; parent/base roles, cost and delay cells, and locked-candidate follow-up accounts do not create new candidate definitions. At R107 closeout, read the authoritative central records and union-count actual candidate queries from A, B, and this allocation work; add the observed batch contributions to the inherited lower bound rather than taking a maximum or resetting it. The cumulative final C5 is not asserted while A/B and O3 remain active.

## Rust Boundary

No account engine or account math is added. After Root acceptance, use the existing `RustEvaluator` custom prepare hook with the AER order-forming path, or the equivalent standard `prepare-orders`, submit, and verify workflow, bound to the active R107 task identity and central trial/receipt IDs. Do not use the helper's generated `blind-eng-*` task, call `BlindOracle.init_campaign`/`submit`, create a blind-proposer campaign, or maintain a parallel research ledger. Freeze candidate/base/parent targets under the existing strategy/order schemas, use `account_rule=etf_formed_cash_v1`, and form orders with the installed Rust `form-target-orders` path. Target changes are consumed before order formation; the same market, corporate-action, fee, lot, and execution contracts apply. This worktree has no service trial IDs; the final source freeze and archived input summary must be refreshed against Root's integrated source before any account admission.

Each unique plan still needs normal central `prepare-orders` admission and its returned `trial_id` and `definition_sha256` before submit/verify. Those IDs are intentionally not fabricated here. The registration boundary and actual-zero counters are in [freeze.json](freeze.json); no plan, trial, or account was registered in this stage. Any later account work uses the default Rust service, not local replay.

## Close-Only Validation

The focused synthetic fixture checks parent/off parity, missing-pair and insufficient-history fallback, unknown replacement rejection, bounded future-tail invariance, legacy strategy-payload parity, seed/label and entity-column permutation invariance, bounded gross weights and eligibility, explicit residual cash, and five distinct close-only targets. [Synthetic target evidence](close-only-evidence.json) records only fabricated correlation inputs and resulting weights, not asset or portfolio returns.

The frozen-source check is [r107_allocation_targets.py](../../../ops/blind_oracle/r107_allocation_targets.py). It formed all 170 V1 target dates against the cited 17-ETF AER universe and found five distinct candidate target streams. Changed formation counts versus the parent were 116, 100, 86, 67, and 37 for ceilings 0.50 through 0.90. Every stream passed the frozen eligibility and gross-weight checks, and `broad_liquid_20` had the same target hash across all definitions. A direct pre-review/new-rule comparison found zero changed V1 formations: the synthetic unknown-replacement case changes behavior, but the edge case did not occur in these realized V1 target streams. The previous freeze, target summary, source files, and target artifact are preserved in revision 0 and verified from NAS; see [revision history](revision-history.json). These are target-construction counts only; portfolio return calculations and account runs remain zero. See [current frozen-source evidence reference](close-only-targets-ref.json) and the full D-drive summary at `D:/quant-engineering/blind-oracle-r107-20261211/o2/close-only-targets.json`.
