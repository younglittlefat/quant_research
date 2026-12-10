# M0b main-board source freeze

The NAS supplement covers **2,132 ordinary A-share entities** across **126 warmup sessions** from 2009-07-01 and **967 vault sessions** from 2010-01-04 through 2013-12-31. A restore by recovery-tree SHA reproduced the 251,220,168-byte ZIP. All 3,308 payload members and all 8,717 nested Tushare pages matched their SHA-256 and byte length. The 2010–2014 historical exposure designation remains `contaminated_retest`. [M0a audit](../blind-oracle-m0-audit-20261210/m0-audit.md)

| NAS object | SHA-256 | Bytes |
|---|---|---:|
| `stock-source-mainboard-2009-2013.zip` | `734c59bb1d1fa55c935c1829e332f58c53315da38b71cd29b124ff3743d84491` | 251,220,168 |
| `artifact_bundle.json` for `CentralStore.restore_tree` | `dbc29e7926c7c3cdcdb73f9357a01cca12126185156452f5ba977224bd1bf860` | 284 |

The [manifest](manifest.json) contains the CAS URIs, registered sizes, supplier retrieval times, session counts by endpoint, seam fields, yearly exceptions and the verified cleanup mapping. Its SHA-256 is `b751e655b1abe485f7eb62ae2fd83d8d06d3a4f3fc9ced4d3344ea40d7fc28d3`. The source and storage modules ran from `c070cd9100f5f5d1b157d87721d0fd778ab96c5d` on Windows PowerShell 5.1 with the repository's backtesting Python environment and `BT_ARCHIVE_ROOT=\\FNOS\quant\backtesting_archive`.

## Universe and trading-day coverage

The SSE and SZSE open calendars agreed on all 1,093 dates. An additional 364 earlier calendar sessions support listing-age calculations. The L/D/P directory contributes 1,921 currently listed, 211 now delisted and 0 paused entities whose known listing intervals intersect the supplement. The 2,134 ticker intervals include both documented code changes. Every derived market row is an ordinary `60xxxx.SH` or `00xxxx.SZ` share. The former SME board is included and STAR and ChiNext membership is zero.

All six daily endpoints have a verified capture on every session. The raw layers retain the full bulk responses as received. The directory, monthly market panels, action table and suspension table apply the main-board scope. Across quoted keys there were 0 missing or nonpositive factors and 0 missing daily-basic pairs. The source stores volume in 100-share lots, turnover amount in thousands of CNY, float capitalization in ten-thousands of CNY and turnover rate in percent. The buy lot and increment are 100 shares and the price tick is CNY 0.01.

## Native limits and exceptions

Each row below counts listed entity-days with a quote. The manifest also gives a classification for every listed entity-day, including days with no bar.

| Year | Sessions | Quoted keys | Native | Documented exemption | Proxy | Unresolved |
|---|---:|---:|---:|---:|---:|---:|
| 2009 | 126 | 194,834 | 194,761 | 63 | 0 | 10 |
| 2010 | 242 | 409,160 | 408,916 | 230 | 0 | 14 |
| 2011 | 244 | 456,188 | 456,020 | 153 | 0 | 15 |
| 2012 | 243 | 487,205 | 487,117 | 80 | 0 | 8 |
| 2013 | 238 | 483,601 | 483,578 | 0 | 0 | 23 |

Tushare sometimes returns ordinary ±10% bounds on IPO listing days. `new_share` issue dates, `stock_basic` listing dates and the historical exchange rules identify 526 documented first-session exemptions. The monthly shards retain the supplier's original bounds. The archived historical rules cover the daily band, with distinct auction-price and intraday-halt rules. `unresolved_quoted_limits.json` identifies every unresolved quoted key and its evidence. Conflicts discovered from that day's high and low require independent resolution before account use. They are unavailable as pre-open decision inputs.

## 2013-12-31 to 2014-01-02 seam

The two exchange calendars make 2014-01-02 the next open session. All **2,113** entity identities, effective tickers, listing flags and buy units agree. All **2,109** factors observed on both sides are positive and equal. The remaining **4** entities (000693.SZ, 000751.SZ, 600087.SH, 600385.SH) have neither a factor nor a quote on either date. For all **2,020** entities quoted on both dates, the December close equals the January pre-close. 4 entities quoted only on the left and 5 only on the right.

The fresh 2014-01-02 cross-section matched the immutable 2014 packet field for field on 8,420 main-board raw records across six endpoints. A separate comparison reproduced its stored OHLCV, reference prices, adjustment factors, price bands and daily basics, including missing values. Both alias pairs passed on both dates. `000022.SZ` and `000043.SZ` supplied the historical tickers and limit pairs. The vendor keyed their factors under `001872.SZ` and `001914.SZ`.

All 4 implementation versions spanning year-end matched by entity, announcement, settlement dates and distribution terms. `000751.SZ` has two 2013-12-26 versions, including one without an ex-date. `600074.SH` has two 2014-01-01 versions with an earlier record date. The January notice becomes available only after its publication. These rows still require entitlement adjudication before booking. A consumer joining the packets must carry its own rolling state through the original January shard's cold start.

## Source limitations and recovery

On 2010-01-04, announcement and effective-date intersections recovered 156 risk-warning names already in effect before that session. Together with the provider's same-day positive ST list, the panel records 156 risk-positive and 0 unknown among 1,660 listed entities. Snapshot dates establish the captured vendor vintage. They cannot establish the first historical publication time for each later revision.

The pack contains 5,604 positive implementation versions, including 8 with incomplete required dates or share breakdowns. Native S/R timing is preserved. There are 24,981 listed entity-days with neither a quote nor a halt event. Daily volume alone cannot resolve auction availability. Delisting rights, mergers, rights issues, historical fees, face-value changes and any disputed settlements remain outside this source freeze. A lookback longer than the 126 warmup sessions needs additional price observations.

Restore the tree with `CentralStore.restore_tree` using the recovery SHA above and an unused destination. `member_hashes.json` covers the ZIP payloads, and nested `pages.json` files cover original response bytes, parameters, offsets, fields and retrieval times. `seam.json` identifies the original packet members used for comparison. Staging and its verified readback moved to `D:\cleanup\blind-oracle-m0b-20261210` with `cleanup-map.json`.
