# Blind research oracle

Start both operator commands and the stdio server from the repository root. The operator supplies a trusted zero-argument factory returning `BlindOracle(Ledger(central_store), registry, evaluator, master_key)`. M2 supplies the real lane bindings. M1 includes a disposable SQLite binding in its engineering tests.

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
$binding = 'deployment_bindings:make_oracle'
$campaign = 'blind-01'
python -m ops.blind_oracle.cli --factory $binding --campaign $campaign init-campaign frozen.json
python -m ops.blind_oracle.mcp_server --factory $binding --campaign $campaign
```

The example factory name is a deployment placeholder. Give the fresh Proposer only the server’s stdio transport and four advertised tools. Launch the server under the trusted operator identity. Keep the factory, root CLI, repository, environment, seed store and service credentials outside the Proposer’s workspace. The factory reads the same private key of at least 32 bytes on restart. Campaign-specific entity order, half-split, session offset and noise use separate keyed derivations. A key mismatch stops evaluation.

## Frozen campaign

The UTF-8 JSON object for `init-campaign` has these fields.

```json
{
  "adapter": "trend_mainboard",
  "tags": {"asset_class": "equity", "market": "cn_a_main", "universe_type": "cross_sectional"},
  "features": ["return_rank"],
  "menu": {"top_k": [10], "volatility_target": [0.1], "rebalance_step": [5], "weight_cap": [0.1], "mode": ["long_only"]},
  "vaults": [
    {"name": "V0", "exposure_status": "synthetic"},
    {"name": "V1", "exposure_status": "exploration"},
    {"name": "V2", "exposure_status": "exploration"},
    {"name": "V3-Early", "view": "audited-clean-portion", "exposure_status": "clean_lockbox"},
    {"name": "V3-Early", "view": "exposed-portion", "exposure_status": "contaminated_retest"},
    {"name": "V3-Recent", "exposure_status": "contaminated_retest"}
  ],
  "budgets": {"V1": 40, "V2": 8},
  "asset_split": true, "finalist_limit": 3, "threshold": 0.5, "noise_scale": 0.1, "c5_baseline": 0
}
```

Set each exposure label from the central audit, the baseline from the lane’s existing C5 count, and the threshold in net Sharpe units. The example views need corresponding frozen slices in the adapter. Freeze the lane binding, verified input versions, costs and stress scenarios before opening admissions. Only certified fundamental ranks may enter an eligible lane; record its announcement-level first-version reference in `pit_evidence`. V0 supplies synthetic data. V1 and V2 share the V1 universe and use complementary keyed halves when splitting is enabled.

## Signals and feedback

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

Run `python -m pytest tests/engineering/blind_oracle -v` for the isolated engineering suite. The tests create all account observations and campaign storage locally under pytest.
