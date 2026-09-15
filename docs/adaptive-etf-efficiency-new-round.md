# AER efficiency new round contract

Run `aer-efficiency-new-round-20260916` measures whether the public timing,
feasibility and account-reuse workflow prevents avoidable replay.  It uses the
unchanged 44-carrier Base, CNY 50,000 empty-start account and the frozen end date
2026-07-16.  It cannot change production signals or qualify deployment.

Before any candidate return is read, the run freezes fifteen delivery positions.
A position is an independent mechanism only when its transmission, falsifiable
question and information source differ.  Asset substitutions, windows, controls,
cohorts and renamed formulas remain variants.  Historical duplicates and source
blocks retain their row and reason; the target count is not a performance count.

The one executable representative is **funding-sensitive margin deleveraging**.
The old A196-01/A196-02 designs use SHIBOR duration or funding-liquidity ranking,
and A196-06 uses financing activity as a market-transmission input.  A196-06
closed the exact result-co-movement design while explicitly reserving a new test
for an ex-ante identifiable funding-constraint shock.  This study tests a
relative funding-pressure interaction: high trailing ranks of the five-day
SHIBOR change and financing-balance contraction may mark stronger funding stress
before the next-session trade.  Rank multiplication does not require the rate to
rise or the balance to fall in absolute terms, and it does not establish forced
deleveraging.  Funding rank alone is the information-
deletion control.  A failure does not reject all funding or credit mechanisms.

At each 23:59 Asia/Shanghai formation cutoff, select only rows whose
`available_at` is no later than the cutoff.  Let `F` be the trailing 63-observation
percentile rank of the five-trading-day change in SHIBOR overnight rate.  Let `M`
be the trailing 63-trading-day percentile rank of the negative twenty-trading-day
log change in aggregate financing balance `rzye`.  Require all 63 observations.
The information overlay is `0.25 * F * M`; the funding-only control overlay is
`0.25 * F * 0.5`.  For each role, replace that fraction of the daily Base gross
with 511260.SH, preserve long-only gross no greater than Base, and independently
downscale on the trailing 63-session covariance so forecast volatility does not
exceed Base.  Missing source, required carrier, or covariance observations fall
back to Base.  The formula, windows, ranks, carrier and control cannot be tuned
after target or account evidence.

These are 63 aligned trading-day observations, not 63 independent SHIBOR or
margin information updates.  The development window is 2021-07-01 through
2023-12-29.  Original target
activity, required-lot feasibility and actual participation precede the four
unchanged power contrasts.  Full candidate returns remain unavailable unless all
development contrasts support 80% power at the frozen 1 percentage point annual
MDE.  If admitted, the fixed delivery has independent CNY 50,000 cohorts for
2021-07-01, 2024-01-02 and 2025-01-02 through the common 2026-07-16 end, each at
5 bps T+1, 20 bps T+1 and 5 bps T+2, compared beside the same-cohort true Base.
Every planned row remains present when a gate makes its metrics N/A.

The snapshot and account cache are absolute, immutable paths recorded in the
mandate.  Each account identity binds the exact provider, target, cohort,
execution and runtime.  Reuse copies only a verified identical account into this
run and records `Snapshot.reuse_scope`; computed and reused accounts are counted
separately.  Formal evidence is frozen to NAS, restored in full, read back from
MySQL, and the lane ends paused with no lease, pending trial or reflection gap.
