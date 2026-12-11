# Blind research oracle

From the repository root, bind the operator's persistent private key file (at least 32 raw bytes), the archive root and the current checkout. The bundled factory uses the daily Rust installation's engineering MySQL namespace for campaign state. Run it under the trusted operator identity. Give the fresh Proposer only the stdio transport and its five tools. Keep the factory, root CLI, repository, environment, seed store and service credentials outside the Proposer's workspace.

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
$env:BLIND_ORACLE_KEY_FILE = 'D:/private/blind-oracle.key'
$env:BT_ARCHIVE_ROOT = '\\FNOS\quant\backtesting_archive'
$binding = 'ops.blind_oracle.cli:make_oracle'
$campaign = 'blind-01'
python -m ops.blind_oracle.cli --factory $binding --campaign $campaign init-campaign frozen.json
python -m ops.blind_oracle.mcp_server --factory $binding --campaign $campaign --preflight
python -m ops.blind_oracle.mcp_server --factory $binding --campaign $campaign
```

Run `--preflight` under the exact MCP launch environment (including `${MYSQL_*}` placeholders for clients that sanitize inherited environment variables) before handing the endpoint to a Proposer.

## Frozen campaign

For the bundled factory, the operator supplies the following campaign inputs. Set the C5 baseline from the lane's ledger and the V2 threshold in net Sharpe units before opening admissions.

```json
{"adapter":"trend_mainboard","budgets":{"V1":40,"V2":8},"finalist_limit":3,"threshold":0.5,"noise_scale":0.1,"c5_baseline":0}
```

An optional `menu` object freezes campaign-specific construction choices. Set `finalist_rank_by` to `excess_cagr_band` to rank on the V1 **point-estimate bin lower edge (index 0)**, then excess Sharpe. This is not the confidence interval lower edge (index 2). Existing campaigns default to Sharpe.

New cash-timing campaigns opt in with `"construction_version":"cash_gate_v1"`,
`"base_policy":"broad_liquid_20"` and `menu.cash_gate:["off","positive_score"]`.
The positive-score option requires long-only mode. It removes missing, zero and
negative scores **before** ranking; ties, volatility scaling and caps retain their
existing rules. Each surviving seat still uses the declared `top_k` denominator;
unfilled weight stays cash. The neighbor uses the same gate with `top_k+1`. Base
has its own fixed formation clock and liquidity selection, with 15 main-board
seats (or fewer if the universe is smaller), independent order slots, and 50 ETF
seats. It never uses the gate. Empty scheduled targets are liquidation instructions
for the existing next-open execution contract; trading restrictions can retain
positions. Off-schedule holdings carry. ETF `top_k=1, weight_cap=1.0` already fit
the existing menu validator.

Omitting the opt-in leaves the original menu and frozen campaign untouched.
Within an opt-in menu, omitted `cash_gate` means off if off is an offered choice;
explicit off canonicalizes to the original five-field submission identity,
including V2 noise and within-wave duplicate detection. Old off feedback is
unchanged. For positive-score submissions only, undefined rank IC and monotonicity
observations use zero, and resamples with no held seats use holding-age minimum 1.
These are missing-data encodings, not measured zero IC or an actual one-day holding.
Exactly zero-return V2 accounts fail the threshold; constant nonzero or malformed
returns retain strict rejection. No new public metric or validity-count field is
introduced. V1 target gross, actual held gross and actual cash/NAV are saved as
daily `private_exposure` in the private audit ledger, never in MCP feedback.

The R106 classification audit did **not** admit a non-money/non-pure-bond ETF pool:
the frozen directory and available fund snapshot lack historical classification
availability evidence. Do not label the existing full pool as that offensive pool.
See the [stage1 evidence and launch boundaries](../../reports/blind-oracle-r106-20261211/stage1/README.md).

The factory binds the feature names, market tags, construction menu and vault labels. Choose `trend_mainboard`, `trend_etf` or `aer_etf`. Stocks use disjoint keyed halves. ETFs default to the full pool and accept `"asset_split":true`. All real windows are contaminated retests. V0 uses synthetic data. V3-Early starts in 2015 with the original packets. For stocks, `BLIND_ORACLE_SUPPLEMENT_REF` attaches the pre-2014 stock packet and extends the window to 2010. Supply a CAS digest, a zip path, or the [M0b freeze manifest](../../reports/blind-oracle-m0b-freeze-20261210/manifest.json) carrying the verified `zip_object` reference. The current service treats a documented historical first-session IPO exemption as unavailable for execution because it has no corresponding auction rule. Retain the same input and key across operator and MCP launches.

The 2009-2013 supplement binds the M0c halt intervals, 13 supplemental SSE nominal values, and M0d corporate-action adjudications (23 source keys / 35 rows) to their source digest in the signal and order readers. At the 2013/2014 seam, overlapping bridge decisions deduplicate by `event_id`: original ordinary shareholders of 000751.SZ receive zero new shares and the 600074.SH event emits one exposure block. [Frozen order inputs and bridge decisions](stock_orders.py)

At formation close, eligible scores rank in descending order. Ties crossing the seat boundary stay in cash. Each selected seat receives up to 1/k, scaled down using its trailing 20-session volatility and the annual volatility target, then capped. The engineering benchmark ranks the same universe by traded amount and the neighbor adds one seat. Stocks and trend ETFs start each account with CNY 100,000, AER with CNY 50,000. Each account is submitted to the installed Rust service and verified with the complete table inventory. Trend ETF evaluations fund all nine role/scenario accounts. Main-board evaluations fund all nine in V1, the candidate's three scenarios in V2, and candidate and Base triplets in V3. The packed stock market retains the original query-specific symbol union for its corporate-action evidence. AER funds five accounts in V1 (three candidate scenarios, Base normal and neighbor normal), candidate normal in V2, and candidate and Base normal in V3. Its V3 p-value tests positive mean daily excess over that engineering benchmark with a one-sided paired t-test. The benchmark and this test are specific to the engineering comparison.

## Signals and feedback

Public schema tags identify asset class and universe type. The private campaign configuration and audit export retain the market tag.

Campaigns frozen with the original 14 channels continue to expose that input set. Pre-upgrade absolute-return reports remain available in the private audit export. Finalist ranking requires a V1 report with the excess Sharpe field.

All three adapters advertise 24 dimensionless or mask channels. The ten additional fields use formation-close quotes from the same stock shards or ETF pages and share the vault and seed cache. V0 supplies synthetic OHLC and previous-close observations. Below, P is factor-adjusted close, r is its one-session simple return, and M is positive traded amount. Rolling windows require complete observations, standard deviations use the sample convention, and lagged returns require both endpoints. On each date the rank is the average percentile rank among eligible assets with an observed value.

| Field | Formation-close calculation |
| --- | --- |
| `drawdown_20_rank`, `drawdown_60_rank` | Rank of P divided by the highest factor-adjusted high in 20 or 60 sessions, minus one |
| `return_20_rank`, `return_60_rank` | Rank of P divided by its 20- or 60-session lag, minus one |
| `vol_ratio_5_20` | Rank of the ratio of 5- to 20-session standard deviations of r |
| `intraday_range_rank` | Rank of the 5-session mean of (high - low) / close |
| `amount_ratio_5_20` | Rank of the ratio of 5- to 20-session means of M |
| `close_pos_in_range` | 5-session mean of (close - low) / (high - low), with flat or malformed ranges missing |
| `cluster_rel_return_rank` | Rank of r minus its same-day nonzero anonymous cluster mean |
| `gap_return_rank` | Rank of (open / quoted previous close - 1) divided by the 20-session standard deviation of r |

Stock size exposure is the held-weighted cross-sectional rank of PIT float capitalization (`circ_mv`). A held stock with no current quote uses its last observed rank. The ETF packet has no historical fund-size or shares-outstanding series, so its reports omit `size_rank`.

Submit one deterministic function, for example `def f(X): return fillna(X["return_rank"], 0)`, a complete menu choice, a falsifiable hypothesis, and one advertised regime prediction. Set `vault` to V0, V1 or V2. Signals can assign local arrays, use arithmetic and comparisons, or call `shift`, `rolling_mean`, `cs_mean`, `abs`, `minimum`, `maximum`, `where` and `fillna`. `X["t"]` is the anonymous session coordinate. A shift pads with zero. A trailing mean needs a full window. Submit finite scores with one entry per session and anonymous column. The worker interprets this grammar in an environment stripped of credentials with a 2 GiB memory limit and 30-second wall limit.

`cs_mean(x)` (also `x.cs_mean()`) accepts a T×N matrix and reduces only the asset axis (axis 1) separately on each date. It ignores NaN within that row; an all-NaN row remains NaN, so the signal must choose an explicit `fillna` value when necessary. Infinity is rejected. Each mean broadcasts across the original N columns, returning T×N. Values are sorted within each row before reduction for bitwise invariance under anonymous asset permutation. The operator does not infer an eligibility mask: eligibility/missingness must already be represented in its input.

New submissions reject `mean(...)`, `std(...)`, `.mean()` and `.std()` with `SIGNAL_PermissionError:<line>` before trial reservation, without spending budget. Historical interpreter evaluation retains their original NumPy **whole T×N panel** scalar semantics; frozen definitions, receipts and counts are not rewritten. A finite future tail can change that scalar; one NaN can instead collapse an entire gate to its `fillna` branch. Randomized future poisoning cannot establish the intended per-date mechanism when that collapse masks dependency. The public `oracle_describe_schema` states these semantics; historical recovery is not permission to submit the old expression anew.

The trusted evaluator takes the campaign, vault view and real target weights. It submits and verifies the lane’s accounts and returns their private receipt reference. For V1 provide aligned daily net/gross/base/double-cost/delayed returns, asset returns keyed by real entity, PIT regime percentiles, held-seat ages, daily turnover and the session-level friction, concentration, rank exposure, monotonicity and parameter-neighbor diagnostics named in [feedback.py](../../src/quant_research_blind_oracle/feedback.py). Rank-IC pairs each score with subsequent compounded returns on that entity. V2 consumes verified net returns. V3 consumes the pre-registered test’s verified p-value.

V1 compares each verified daily return with the funded Base on the same session. Write e = net - base and g = gross - base. The two excess Sharpes use sqrt(252) times the mean of e or g divided by its sample standard deviation, rounded to 0.1. An identically zero series reports zero. For compounding only, the daily active return has a floor of -0.9999. Starting from one, the active equity curve compounds one plus that floored return. `excess_cagr_band` annualizes its mean log growth over 252 sessions and reports exactly four values: **[point-estimate bin lower, bin upper, interval lower, interval upper]**. The first two are the 0.05 bin edges enclosing the estimate; the last two are the outward-rounded 95% interval. Central CAGR ranking uses index 0, not index 2. These positions are also published by `oracle_describe_schema`.

Other V1 arrays report the estimate followed by its moving-block bootstrap 95% interval. `excess_max_dd` measures peak-to-trough loss on the active curve, including the initial equity. `excess_dd_duration_frac` divides the longest underwater spell by the window length. Its estimate and interval endpoints use 0.05 steps bounded to [0.05, 0.90]. Each underwater bin gives the fraction of all sessions in spells of the specified length, rounded to 0.05 and capped at 0.90. Holding-age percentiles (`holding_p25`, `holding_p50`, `holding_p75`) use 1-session steps capped at [1, 120] so buy-and-hold signals cannot leak window length. Halt, limit rejection and T+1 retention use 0.05 steps. A regime prediction hits only when the published high and low estimates strictly satisfy the predicted ordering. All rounded zeros serialize as positive zero. Stress deltas and regime buckets use annualized mean daily return differences. V2 returns the outcome of comparing net Sharpe with the frozen threshold plus secret Laplace noise. Repeating an identical submission reproduces its noise.

`oracle_submit_wave(campaign_id, submissions, vault="V1")` accepts one to five ordinary submission objects with a shared vault. Results follow input order and include either the trial ID and public feedback or the public error code. Each item uses normal admission and budget accounting.

## Root operations

Run the following subcommands with the same factory and campaign arguments as above.

- `budget-status` reads the remaining limits and cumulative C5. Admission of a V1 or V2 trial spends one query even when its canary or evaluator fails.
- `seal-finalists` freezes up to the declared limit of distinct definitions with a matching V2 pass, ordered by the frozen ranking rule, then ascending definition digest and trial ID. Pending trials block sealing.
- `disqualify-definition DEFINITION_DIGEST --reason "technical defect" --evidence-ref "evidence reference"` records an operator qualification exclusion while the phase is `open`. Use the definition digest from `audit-export`, not a trial ID. The existing campaign's `qualification_exclusions` map retains the reason/evidence; identical retries are idempotent and conflicting edits are rejected. Sealing omits these definitions and uses the unchanged ranking for the remaining V2-passed definitions. Trial status, feedback, receipts, budgets and C5 stay intact. This is an operator CLI action, never a proposer MCP tool; it neither replays accounts nor substitutes a hand-picked winner. If none qualify, sealing returns `NO_FINALISTS` and the campaign stays open.
- `unseal-v3` reserves the entire finalist × frozen V3 view family atomically. Each reserved evaluation counts toward C5. A failed evaluation contributes p=1 to the family’s Holm adjustment. Durable reservations prevent duplicate evaluation after interruption.
- `break-glass "reason"` records each disclosure in the campaign contamination history.
- `audit-export` writes the private campaign and trial records to stdout, including the exposure labels, receipts, contamination history and Holm results. Keep this output with the auditor.

Run `python -m ops.blind_oracle.closeout_batch --campaign CID --out DIRECTORY` to seal an open batch, run its one-time V3 family and export the audit and verified account summary. Rerunning a completed closeout reads existing receipts. The trusted adapter stores immutable derived panels under `%LOCALAPPDATA%/QuantResearch/BlindOracleCache` or `BLIND_ORACLE_CACHE_DIR`. The feature key includes the frozen sources, window, campaign, entity order and seed.

Run `python -m pytest tests/engineering/blind_oracle -v` for the isolated engineering suite. With BT_ARCHIVE_ROOT configured, the suite also submits representative accounts to the engineering service and verifies the NAS books. With that variable unset, it runs the isolated fixtures.
