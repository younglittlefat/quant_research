# M0a — Historical exposure and 2010–2014 source availability

**Neither primary lane qualifies for a 2010–2014 `clean_lockbox`.** AER evaluated a strategy from **2013-03-25**. Trend used the interval for ETF selector training and published main-board warm-up diagnostics. Its earliest independently identified funded cohort starts **2015-01-05**. These are different grounds for the same repository-level vault decision. A single overlapping use disqualifies the five-year block. It does not imply every day was evaluated.

**Native stock limits are available from Tushare from 2007-01-04.** The NAS `stk_limit` table starts **2015-01-05**. Both frozen market packs already contain the 245 sessions of 2014. M2 needs 967 earlier vault sessions plus causal warm-up, with early ETF identity and execution exceptions resolved separately.

Audited on 2026-12-10 at `main@d5702246a29810c8348b6cd514cada4c14f238f0`. Read-only MySQL, date and coverage projections, and bounded Tushare Pro calls produced this report. No strategy returns or accounts were calculated. The companion JSON includes executable SQL, result counts, original run and document identities, sampled request parameters, response digests, and archive readbacks. [Evidence](m0-audit.json) · [Vault requirements §2](../../docs/research-framework/cross-lane-blind-oracle-requirements-20261210.md)

## Which dates have been exposed?

| Lane | Earliest → latest evidenced evaluation | V3-Early 2010–14 | V3-Early 2015–17 | V1 2018–24 | V3-Recent 2025–26 |
|---|---|---|---|---|---|
| `trend_following` | 2015-01-05 → 2026-12-07 | `contaminated_retest` | `contaminated_retest` | `contaminated_retest` | `contaminated_retest` |
| `adaptive_etf_rotation` | 2013-03-25 → 2026-11-17 | `contaminated_retest` | `contaminated_retest` | `contaminated_retest` | `contaminated_retest` |

**AER — direct outcome exposure.** In `20260522_adaptive_etf_rotation_multi_window_backtest`, `summary.json` records 3,077 observations for the `baseline_full_common` outcome from 2013-03-25 through 2026-05-12. `switch_events.json` independently records 100 of 998 switch-event rows on 34 distinct early-vault dates, from 2013-03-25 through 2014-11-24. Repeated switch rows include cost variants. Fourteen run IDs contain 260 matching dated result objects across original documents, copies and engineering proofs. These counts measure disclosures, not independent trials. The later AER255 continuous account ended on 2026-11-17. [AER255 closeout](../research-aer-core-offense-20261118/README.md) · [SQL and original IDs](m0-audit.json)

**Trend — input and training exposure.** `20260509_trend_data_family_readiness_audit/readiness_audit.json` records three selector training intervals intersecting the vault. The first begins 2012-12-27 and ends 2015-12-27, with 124 spanning backtest CSV instruments and a linked test beginning 2015-12-31. In `20260603_trend_return_sharpe_data_readiness_preflight`, the earlier `backtest_start=2011-12-27` traces to **file coverage**. The separately superseded `20260909_deployment_base_v1` mislabeled a 104-day window as 2011–2026. Neither date establishes a funded 2011 account. Independently, R94 inspected 221 market sessions starting 2014-02-13, and R96 reports loading main-board liquidity from 2014-09-01 and signal history from 2014-10-08. Thus the strict physically unseen condition fails for both trend adapter histories. The R103 early and continuous succeeded service run IDs are `7586af7a05ce4f38943477d0a76c5018` and `b9dc62fe22d44bfb849e5c5955a74fa4`. [R94 warm-up](../trend-r94-proposal-draft-20261209/proposal.md) · [R96 cohort dates](../trend-r96-proposal-draft-20261209/proposal.md) · [Supersession](../nas-mysql-retention-audit-20261115/README.md)

### Why the normalized windows alone give the wrong verdict

| Primary lane | Legacy normalized windows with both dates / total | Legacy equity-curve points | 2010–14 overlaps in each table | Matched dated completed deliveries / completed | Inline original JSON documents with early-date token / inspected |
|---|---:|---:|---|---:|---:|
| Trend | 742 / 849 | 3,478,436 | 0 windows, 0 curve points, 0 trades | 1,885 / 1,890 | 28 / 1,714 |
| AER | 328 / 1,460 | 2,886,189 | 0 windows, 0 curve points, 0 trades | 476 / 481 | 435 / 9,602 |

The normalized AER window minimum is 2017-08-24. The following query reads the earlier original directly. The analogous query over the whole lane's `baseline_full_common.window_start` and a present `total_return` field matched **10 documents from 10 run IDs**. The broader 14-run count also admits other explicit result-window fields. All projection SQL and the exact predicates are under `queries` in the JSON.

```sql
SELECT COUNT(*) AS event_rows, COUNT(DISTINCT t.dt) AS distinct_switch_dates,
       MIN(t.dt) AS first, MAX(t.dt) AS last
FROM research_artifact_document d
JOIN JSON_TABLE(d.content_json, '$[*]' COLUMNS(dt DATE PATH '$.trade_date')) t
WHERE d.run_id='20260522_adaptive_etf_rotation_multi_window_backtest'
  AND d.logical_name='switch_events.json'
  AND t.dt BETWEEN '2010-01-04' AND '2014-12-31';
```

The two central lane event streams contributed 4,260 trend and 3,031 AER events. A lexical early-date scan matched 0 and 42 respectively. These include listing dates and release corrections. Across externally referenced date-bearing CSVs for runs without normalized curves, 399 document registrations pointed to 174 distinct objects. The read-only NAS check verified 143 by SHA, of which 142 had recognized date columns. The 31 unavailable objects, uninspected external formats and five unmatched completed deliveries per primary lane prevent certification of absolute *ever-run* minima or maxima. The dates above are exact witnessed extrema. The positive evidence already decides the vault status.

### Other registered lanes

| Lane | Dated evidence observed | 2010–14 | 2015–17 | 2018–24 | 2025–26 |
|---|---|---|---|---|---|
| `bank_fire_cashflow` | Actual equity from 2015-01-05, later delivered account through 2026-11-17 | Unverified | Exposed | Exposed | Exposed |
| `financial_sector_tactical_allocation` | Actual equity from 2017-01-03, delivered account through 2026-11-05 | Unverified | Exposed | Exposed | Exposed |
| `equity_market_neutral` | Dated legacy windows 2021-01-04 through 2026-09-08 | Unverified | Unverified | Exposed | Exposed |
| `a_share_dividend_income` | First round 2020-01-02 through 2026-11-30, corroborated by central delivery head | Unverified | Unverified | Exposed | Exposed |

“Exposed” maps to `contaminated_retest`. “Unverified” confers no clean-window eligibility for these secondary lanes. [Dividend first-round evidence](../dividend-income-20261201/README.md)

## Main-board prices and trading constraints

The 2010-01-04–2014-12-31 window has **1,212** common SSE/SZSE sessions. The main-board screen uses CNY ordinary shares in the SH `60xxxx` and SZ `00xxxx` series, including the former SME board. Tushare's current L/D/P directory has **2,203** known listings intersecting this window, comprising 1,992 currently listed and 211 now delisted. Seventeen have a delisting date inside the window. NAS `stock_info` contains 1,992 active and 275 delisted records with listing dates on or before 2014-12-31. It lacks a delisting-date column and cannot by itself distinguish earlier exits.

| NAS table | Exact early-window observation | Interpretation for M2 |
|---|---|---|
| `instrument_daily` (stock) | 18,855 main-board bars, 16 codes, 1,212 sessions | Sampled positive adjustment factors are present, but the cross-section is much narrower than Tushare's. |
| `stock_daily_basic` | 18,855 rows, 16 codes, 1,212 sessions | Both `circ_mv` and `turnover_rate` present in all selected NAS rows. |
| `stk_limit` | 0 rows. Whole-table minimum 2015-01-05, 2,591 rows that day | Every one of the 1,212 vault sessions is absent from this NAS table. |
| `suspend_d` | 0 rows. Whole-table minimum 2015-01-05 | Retrieve native S/R events and timing. An absent daily quote needs separate adjudication. |
| `research_emn52_namechange` | 1,356 effective starts, 960 codes. Counting all intersecting intervals gives 3,080 rows, including 530 ST-name matches | Intersect listing, announcement, effective start and end before using ST state. Recover the state already in force at the left edge. |
| `stock_dividend` | 7,059 rows by implementation announcement across 1,884 codes. Of 6,726 positive cash rows, one lacks a record, ex or pay date | Verify notices and share/cash entitlements separately. |

**Tushare boundary check.** A whole-market `stk_limit(start_date=19900101,end_date=20070103,limit=1)` returned zero rows. `trade_date=20070104` returned 1,408 rows with positive ordered main-board bounds. On 2010-01-04 the whole endpoint returned 1,671 rows. Thus the exact gap in NAS is 2010-01-04 through 2014-12-31 inclusive, while the provider already has native limits at the opening of the vault.

| Sample date | Main-board quote codes | Positive `adj_factor` matches | Both `daily_basic` fields | Positive ordered limit matches | Suspension-event codes | Native ST rows |
|---|---:|---:|---:|---:|---:|---:|
| 2010-01-04 | 1,597 | 1,595 | 1,597 | 1,596 | 40 | 138 |
| 2010-12-31 | 1,804 | 1,802 | 1,804 | 1,803 | 55 | 155 |
| 2011-06-30 | 1,842 | 1,840 | 1,842 | 1,841 | 152 | 155 |
| 2011-12-30 | 1,936 | 1,934 | 1,936 | 1,935 | 135 | 143 |
| 2012-06-29 | 1,972 | 1,970 | 1,972 | 1,971 | 173 | 145 |
| 2012-12-31 | 2,051 | 2,049 | 2,051 | 2,050 | 59 | 101 |
| 2013-06-28 | 2,031 | 2,029 | 2,031 | 2,030 | 84 | 61 |
| 2013-12-31 | 2,026 | 2,024 | 2,026 | 2,025 | 90 | 56 |
| 2014-06-30 | 1,954 | 1,952 | 1,954 | 1,953 | 191 | 49 |
| 2014-12-31 | 1,985 | 1,983 | 1,985 | 1,984 | 209 | 46 |

Counts in this table use raw tickers. Applying the two already documented main-board code changes reduces the quote count by two on every sample. The missing raw limit key in every sample is later ticker `001914.SZ`. M2 should use the then-effective ticker and verify field-by-field before declaring an entity-day missing. Per-code probes also found the 2012 and 2014 name changes of delisted `600087.SH`, one with an ST name, and five implementation-announcement-dated cash distributions of `600036.SH`, one in each year with record, ex and pay date. [Frozen alias and action conventions](../trend-optionb-stock-phase1a-20261209/source-freeze-report.md)

Use native limits first. A statutory proxy needs a documented applicable reference price, contemporaneous ST designation, ±10% ordinary or ±5% ST rule, and exchange tick rounding. Ex-right adjustments, listing or relisting exemptions, resumption rules and indicative sentinel values can change the executable band. Classify each key as native, documented exemption, explicit proxy or unresolved. A day with positive volume alone cannot establish an executable opening auction.

## ETF population and liquidity

Exchange-traded `fund_basic` returned 2,297 L and 682 D funds of all types. Joining to the ETF directory and applying the repository's ETF identification rule yields **99** known-interval ETFs in 2010–2014 (**72 L, 27 D**), each observed in NAS. The frozen directory gives the same 99. The broader NAS `instrument_daily.data_type='etf'` contains 203 codes and 114,225 rows over those dates. Using that label alone would mix other exchange-traded funds into the ETF universe.

Two currently listed ETF codes lack a listing date. Three current identifiers appear on sampled historical market rows before their directory listing date (`159908.SZ`, `510680.SH`, `511220.SH`). The table uses documented intervals and excludes those conflicting code-days. The 99 is an exact provider-directory count. Establishing the complete historical exchange population requires reconciling those cases, ticker reuse and omitted liquidations.

| Year | Common sessions | ETF bars/day, min / median / max | Positive-volume ETFs with 20-session median amount ≥ CNY 10m | ETFs meeting the full R89 screen |
|---|---:|---|---|---|
| 2010 | 242 | 7 / 11 / 15 | 6 / 8 / 11 | 5 / 7 / 10 |
| 2011 | 244 | 15 / 25 / 36 | 6 / 7 / 10 | 5 / 6 / 9 |
| 2012 | 243 | 34 / 41 / 46 | 5 / 8 / 10 | 5 / 7 / 9 |
| 2013 | 238 | 45 / 65 / 78 | 10 / 16 / 23 | 9 / 11 / 17 |
| 2014 | 245 | 76 / 84 / 99 | 13 / 17 / 38 | 10 / 14 / 32 |

The last two columns also show daily minimum / median / maximum. The calculation used existing NAS observations aligned to the common calendar, with 2009 warm-up. The full screen applies the existing 62-session age and 60-session market-price volatility threshold of 0.003. Some NAS early factors are missing. On 2011-12-30, 33 of 36 observed ETFs had a positive NAS factor while Tushare returned a positive factor for all 36. Every sampled in-lifecycle ETF bar had a positive provider factor. Two endpoint-day checks for `etf_limit` returned zero rows. The original ETF pack has native `etf_limit` collection starting in 2020 and a proxy confined to 2015–2019. [Eligibility function](../../src/quant_research_signals/dynamic_etf.py) · [ETF freeze scope](../trend-r89-proposal-draft-20261208/source-engineering.md)

## M2 source-freeze handoff

Both archive trees and their market packets were read back from NAS and matched to their byte lengths and SHA-256. Each market calendar runs **2014-01-02 through 2026-12-07**, with 3,143 sessions. A 2013 calendar-only member in the stock freeze provides listing-age dates but no 2013 market bars.

| Immutable packet | Bytes | Packet SHA-256 | Recovery-tree SHA-256 |
|---|---:|---|---|
| Stock, 5,482 ordinary entities, 3,407 main-board, 259 ordinary delisted | 1,469,941,968 | `2cc6eb64fef6e5990c81ed652fcb07ada05ece163bd42aff78fcd0f6f5de1fb3` | `41e486fd3a6c71e8a2321109abb076221c624b05fe900985076d2d145621476e` |
| ETF, 1,878 funds including 131 delisted | 58,609,768 | `987da1b89c5035e95672e6fc120ba20dd46689c4a915435939d4212268a81bad` | `999b89972cd2ca15a81c5df1c2fba07bdc48b658a293e6a99edab913c4680626` |

1. **Freeze a supplemental immutable pack for 2010-01-04–2013-12-31**, plus pre-2010 history sufficient for the longest admitted lookback and listing-age rule. Bind it to the two existing packet identities. Verify raw and derived keys at the 2014 seam, including factors, units and corporate actions spanning year-end. Keep any 2014 adjudications in the supplement.
2. **For main-board equities**, capture the L/D/P directory, both calendars, native quotes, factors, daily basics, limits, ST/name intervals, suspension timing and implementation notices. Include already effective states, payment and share-availability dates, delisting rights, fee schedules, face values, ticks and lots. Group by stable entity and effective ticker. Require a documented disposition for unresolved execution keys before using them in an account.
3. **For ETFs and AER**, freeze ETF and fund L/D identities, exchange notices for code reuse, `fund_daily`, `fund_adj`, dividends, splits, delisting settlements, ETF-specific limits and halt evidence. Reconcile the ten sample dates, then compute width on the complete supplement. Verify AER's own carriers and benchmark availability for each cohort. A five-ETF minimum can leave a ranking or seat rule infeasible. Freeze the cash or ineligibility treatment before evaluating a strategy.
4. Record per-page parameters, retrieval time, fields, units, pagination, byte lengths and SHA-256. Verify the restored supplemental object, its manifest and its reference to the old packets. Preserve vintage and publication-clock limitations. M2 can support historical transfer **retests** with these sources. Fresh confirmation still requires an independently unexposed window or prospective observations.
