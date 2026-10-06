---
name: trend-following-research
description: Operate the quant-research trend_following lane, including source admission, same-cohort deployed-policy comparisons and archived research recovery. Use only for this repository's trend lane.
---

# Trend-following research

For one round or a sustained lane task, first use `../continuous-lane-research/SKILL.md` and its shared task context. Do not start a second independent task clock. A new round uses the user's current scope; dated completed campaigns and their paused state are historical, not a ban on separately authorized new research. This skill supplies only the trend-specific contracts below.

Authorized research subagents use the shared skill’s `gpt-6-sol` / `xhigh` policy; historical model records remain unchanged.

The shared round completion requirements apply unchanged: at least five distinct candidates with complete same-cohort comparisons, and economic reviews for every backtested candidate. Controls, execution scenarios, cohorts and retries are not separate candidates. Use the shared progress/review/closeout interfaces; a failed qualification does not remove the obligation to review its completed accounts.

Apply `docs/research-period-coverage.md` when the central mandate binds period coverage: freeze the official 2020-to-latest-completed-session calendar before targets/returns, use a continuous account plus independent annual cash starts, and report inherited annual/rolling/regime periods. Replay stateful Base decisions against each account's actual balances; a saved target prefix or sliced NAV cannot stand in for a fresh account. Historical supplements retain every original definition, failure and exposure, do not reserve new rounds, and leave missing periods incomplete.

Recover the global NAS MySQL lane with `research handoff --lane trend_following --compact`; use `storage search --lane trend_following` before proposing or reopening a mechanism. Read `docs/README.md` and the exact matching historical evidence; `docs/agent-handoff.md` is a historical projection, not the current authority.

New standard backtests use **CNY 100,000**, zero initial positions, for every candidate, deployed-policy replay, matched control and cohort. Read `src/quant_research/data/trend_backtest.json`, `docs/trend-continuous-requirement.md` and `docs/trend-capital-usage.md`. Pass the declared cash into the actual engine and independent audit; bind it to account identity, reporting and switching-cost calculations.

Each original cohort starts independently. Retain the original formula, formation clock, fees, integer lots, minimum ticket and gates when comparing a capital change. Rerun stateful production decisions using the new account's balances; multiplying an old NAV or importing another cohort's holdings is invalid.

Earlier sealed CNY 10,000 evidence remains historical. Reproduce it only with its explicit old capital and frozen code/configuration. Capital sensitivity is the same economic mechanism and exposed history, not a new hypothesis or OOS confirmation. Preserve central attempts, failures, budget use and parentage.

The configured backtest capital does not alter live cash, production signal parameters or deployment authorization. Data must already be executable within Tushare8000 before a new strategy is designed. Source success and historical numerical improvement do not replace power, capacity, future confirmation and shadow requirements.
