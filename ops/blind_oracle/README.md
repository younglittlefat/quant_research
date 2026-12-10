# Blind research oracle

From the repository root, bind the operator's persistent private key file (at least 32 raw bytes), the archive root and the current checkout. The bundled factory uses the daily Rust installation's engineering MySQL namespace for campaign state. Run it under the trusted operator identity. Give the fresh Proposer only the stdio transport and its four tools. Keep the factory, root CLI, repository, environment, seed store and service credentials outside the Proposer's workspace.

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
$env:BLIND_ORACLE_KEY_FILE = 'D:/private/blind-oracle.key'
$env:BT_ARCHIVE_ROOT = '\\FNOS\quant\backtesting_archive'
$binding = 'ops.blind_oracle.cli:make_oracle'
$campaign = 'blind-01'
python -m ops.blind_oracle.cli --factory $binding --campaign $campaign init-campaign frozen.json
python -m ops.blind_oracle.mcp_server --factory $binding --campaign $campaign
```

## Frozen campaign

For the bundled factory, the operator supplies the following campaign inputs. Set the C5 baseline from the lane's ledger and the V2 threshold in net Sharpe units before opening admissions.

```json
{"adapter":"trend_mainboard","budgets":{"V1":40,"V2":8},"finalist_limit":3,"threshold":0.5,"noise_scale":0.1,"c5_baseline":0}
```

The factory binds the feature names, market tags, construction menu and vault labels. Choose `trend_mainboard`, `trend_etf` or `aer_etf`. Stocks use disjoint keyed halves. ETFs default to the full pool and accept `"asset_split":true`. All real windows are contaminated retests. V0 uses synthetic data. V3-Early starts in 2015 with the original packets. For stocks, `BLIND_ORACLE_SUPPLEMENT_REF` attaches the pre-2014 stock packet and extends the window to 2010. Supply a CAS digest, a zip path, or the [M0b freeze manifest](../../reports/blind-oracle-m0b-freeze-20261210/manifest.json) carrying the verified `zip_object` reference. The current service treats a documented historical first-session IPO exemption as unavailable for execution because it has no corresponding auction rule. Retain the same input and key across operator and MCP launches.

At formation close, eligible scores rank in descending order. Ties crossing the seat boundary stay in cash. Each selected seat receives up to 1/k, scaled down using its trailing 20-session volatility and the annual volatility target, then capped. The engineering benchmark ranks the same universe by traded amount and the neighbor adds one seat. Stocks and trend ETFs start each account with CNY 100,000, AER with CNY 50,000. Each account is submitted to the installed Rust service and verified with the complete table inventory. Trend ETF evaluations fund all nine role/scenario accounts. Main-board evaluations fund all nine in V1, the candidate's three scenarios in V2, and candidate and Base triplets in V3. The packed stock market retains the original query-specific symbol union for its corporate-action evidence. AER funds five accounts in V1 (three candidate scenarios, Base normal and neighbor normal), candidate normal in V2, and candidate and Base normal in V3. Its V3 p-value tests positive mean daily excess over that engineering benchmark with a one-sided paired t-test. The benchmark and this test are specific to the engineering comparison.

## Signals and feedback

Stock size exposure is the held-weighted cross-sectional rank of PIT float capitalization (`circ_mv`). A held stock with no current quote uses its last observed rank. The ETF packet has no historical fund-size or shares-outstanding series, so its reports omit `size_rank`.

Submit one deterministic function, for example `def f(X): return fillna(X["return_rank"], 0)`, a complete menu choice, a falsifiable hypothesis, and one advertised regime prediction. Set `vault` to V0, V1 or V2. Signals can assign local arrays, use arithmetic and comparisons, or call `shift`, `rolling_mean`, `mean`, `std`, `abs`, `minimum`, `maximum`, `where` and `fillna`. `X["t"]` is the anonymous session coordinate. A shift pads with zero. A trailing mean needs a full window. Submit finite scores with one entry per session and anonymous column. The worker interprets this grammar in an environment stripped of credentials with a 2 GiB memory limit and 30-second wall limit.

The trusted evaluator takes the campaign, vault view and real target weights. It submits and verifies the lane’s accounts and returns their private receipt reference. For V1 provide aligned daily net/gross/base/double-cost/delayed returns, asset returns keyed by real entity, PIT regime percentiles, held-seat ages, daily turnover and the session-level friction, concentration, rank exposure, monotonicity and parameter-neighbor diagnostics named in [feedback.py](../../src/quant_research_blind_oracle/feedback.py). Rank-IC pairs each score with subsequent compounded returns on that entity. V2 consumes verified net returns. V3 consumes the pre-registered test’s verified p-value.

V1 metric arrays contain the estimate and a moving-block bootstrap 95% interval. CAGR contains the two band endpoints followed by the interval. Returns, costs and drawdown depth are fractions. Stress deltas and bucket excess use annualized mean daily return differences. Underwater bins report shares of sessions. V2 returns the outcome of comparing net Sharpe with the frozen threshold plus secret Laplace noise. Repeating an identical submission reproduces its noise.

## Root operations

Run the following subcommands with the same factory and campaign arguments as above.

- `budget-status` reads the remaining limits and cumulative C5. Admission of a V1 or V2 trial spends one query even when its canary or evaluator fails.
- `seal-finalists` freezes up to the declared limit of distinct definitions with a matching V2 pass, ordered by descending quantized V1 net Sharpe, then ascending definition digest. Pending trials block sealing.
- `unseal-v3` reserves the entire finalist × frozen V3 view family atomically. Each reserved evaluation counts toward C5. A failed evaluation contributes p=1 to the family’s Holm adjustment. Durable reservations prevent duplicate evaluation after interruption.
- `break-glass "reason"` records each disclosure in the campaign contamination history.
- `audit-export` writes the private campaign and trial records to stdout, including the exposure labels, receipts, contamination history and Holm results. Keep this output with the auditor.

Run `python -m pytest tests/engineering/blind_oracle -v` for the isolated engineering suite. With BT_ARCHIVE_ROOT configured, the suite also submits representative accounts to the engineering service and verifies the NAS books. With that variable unset, it runs the isolated fixtures.
