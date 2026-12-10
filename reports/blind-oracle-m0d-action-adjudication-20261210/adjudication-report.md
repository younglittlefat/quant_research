# M0d ordinary A-share corporate actions

The archived early supplement covers **23 source keys and 35 original rows** across the 2,132-entity universe. The continuous 2010–2017 compiler emits **20 corporate-action issues after adjudication, down from 33**. Every remaining issue matched its expected entity, record date and error class. An account holding an affected security can still block.

| Native input and observation window | Actions before → after | Issues before → after |
|---|---:|---:|
| M0b · 2009-07-01 through 2009-12-31 · 126 sessions | 214 → 215 | 2 → 0 |
| M0b · 2010-01-04 through 2013-12-31 · 967 sessions | 5,334 → 5,340 | 18 → 5 |
| M0b + STOCK · 2010-01-04 through 2017-12-29 · 1944 sessions | 11,466 → 11,473 | 33 → 20 |

The M0b-only diagnostic over the extended calendar reproduced all 19 M0c keys. The standalone early window sees 18 because the two 600074.SH source versions first become visible on 2014-01-01. The warmup adds 600538.SH. Three otherwise compilable companion keys for 000035.SZ, 000972.SZ and 000751.SZ also required binding to prevent false credits.

## Frozen object

`action_adjudications_2009_2013.json` · **78,305 bytes** · SHA-256 `c908dea85f78390c7f3fe661143d5f2e66a8ec47261eaf90c81158dce783fa22`

NAS reference: `bt-archive://quant_research/sha256/c9/08/c908dea85f78390c7f3fe661143d5f2e66a8ec47261eaf90c81158dce783fa22`. Schema `qr-stock-action-adjudications-v1` binds M0b `734c59bb1d1fa55c935c1829e332f58c53315da38b71cd29b124ff3743d84491` and `implemented_dividends.parquet` `07ff31d82d36307948879ba9309d4a341c80df41985cb252a5268b6cf32ec014`. All row numbers below are zero-based. The manifest contains the full source rows, economics, dated primary references and readback identities. [Manifest](manifest.json)

## Decisions for ordinary unrestricted shares

Cash is gross CNY per eligible share. Share figures are additional capital-reserve shares per existing share. The taxable bonus component is zero in every replacement. Each positive amount below posts once.

| Entity | Source rows | Record date | Holder entitlement and native disposition | Primary filing |
|---|---|---|---|---|
| 000010.SZ | 15 | 2013-07-17 | 3 shares. Credited July 18 while suspended, first detached trading and listing July 19. No exchange ex-reference price. | [2013-07-17](https://static.cninfo.com.cn/finalpage/2013-07-17/62842110.PDF) |
| 000035.SZ | 73, 74 | 2012-11-30 | Zero. All new shares went to the estate. Suppress the duplicate and the otherwise emitted 0.2596 credit. | [2012-11-28](https://static.cninfo.com.cn/finalpage/2012-11-28/61843804.PDF) |
| 000403.SZ | 194 | 2013-01-08 | 0.6 shares credited Jan 9. Listing conditional on resumption, later fixed for Feb 8. Block under the fixed-date contract. | [2013-01-04](https://static.cninfo.com.cn/finalpage/2013-01-04/61974681.PDF) · [2013-02-01](https://static.cninfo.com.cn/finalpage/2013-02-01/62092773.PDF) |
| 000622.SZ | 429 | 2013-01-11 | 2 shares credited Jan 14. Listing resumed Feb 8, first dated after record. Block. | [2013-01-10](https://static.cninfo.com.cn/finalpage/2013-01-10/62002111.PDF) · [2013-02-01](https://static.cninfo.com.cn/finalpage/2013-02-01/62092904.PDF) |
| 000738.SZ | 585, 586 | 2013-06-13 | 0.062 cash, comprising 0.021 annual and 0.041 interim. Ex and pay Jun 14. | [2013-06-05](https://static.cninfo.com.cn/finalpage/2013-06-05/62558773.PDF) |
| 000751.SZ | 596, 597 | 2013-12-31 | Zero new shares. Duplicate and creditor-only conversion. Separate earlier debit discussed below. | [2013-12-26](https://static.cninfo.com.cn/finalpage/2013-12-26/63415685.PDF) |
| 000776.SZ | 628, 629 | 2010-05-06 | 2.00 cash for public float excluding already-paid legacy shares. Ex and pay May 7. | [2010-04-28](https://static.cninfo.com.cn/finalpage/2010-04-28/57883916.PDF) |
| 000818.SZ | 706, 707 | 2011-01-24 | 0.4 shares retained after 60% diversion. Ex and book-entry Jan 25. Stock-level suspension continued to Mar 11. | [2011-01-20](https://static.cninfo.com.cn/finalpage/2011-01-20/58923019.PDF) · [2011-01-25](https://static.cninfo.com.cn/finalpage/2011-01-25/58943583.PDF) · [2011-03-11](https://static.cninfo.com.cn/finalpage/2011-03-11/59107013.PDF) |
| 000972.SZ | 953, 954 | 2013-02-22 | Zero. Entire conversion allocated to other parties. Suppress the duplicate and the otherwise emitted 0.6 credit. | [2013-02-19](https://static.cninfo.com.cn/finalpage/2013-02-19/62133369.PDF) |
| 002202.SZ | 1657, 1658 | 2010-07-29 | 0.35 cash. Ex and pay Jul 30. | [2010-07-23](https://static.cninfo.com.cn/finalpage/2010-07-23/58208322.PDF) |
| 600074.SH | 3302, 3303 | 2013-12-27 | Retain M0c bridge block. Later notice directs all 0.355 shares to the estate, ex Jan 6, listing Jan 7. Ordinary holder retains zero from that issuance. | [2014-01-01](https://static.cninfo.com.cn/finalpage/2014-01-01/63439148.PDF) |
| 600145.SH | 3447 | 2010-12-29 | 0.00477 cash from controlling shareholder, payable Jan 5, 2011. Issuer gives no ex-date. Block. | [2010-12-24](https://static.cninfo.com.cn/finalpage/2010-12-24/58821097.PDF) |
| 600211.SH | 3575, 3576 | 2010-09-06 | 0.1 conversion. Ex Sep 7, listing Sep 8. | [2010-09-01](https://static.cninfo.com.cn/finalpage/2010-09-01/58384793.PDF) |
| 600462.SH | 4105, 4106 | 2012-10-25 | Zero new shares for ordinary holders and a 20% debit to existing shares. Estate issue ex Nov 2, listing Nov 5. Block the position. | [2012-10-31](https://static.cninfo.com.cn/finalpage/2012-10-31/61741320.PDF) |
| 600538.SH | 4308, 4309 | 2009-09-02 | 0.004 cash. Ex Sep 3, pay Sep 9. Warmup only. | [2009-08-27](https://static.cninfo.com.cn/finalpage/2009-08-27/56504233.PDF) |
| 600556.SH | 4342 | 2008-12-26 | Zero. Holder cutoff pre-dates warmup. All shares registered in Sep 2009 went to creditors. Feb 2013 created no holder entitlement. | [2008-12-18](https://static.cninfo.com.cn/finalpage/2008-12-18/47442230.PDF) · [2009-02-23](https://static.cninfo.com.cn/finalpage/2009-02-23/49439063.PDF) · [2009-10-27](https://static.cninfo.com.cn/finalpage/2009-10-27/57207536.PDF) |
| 600673.SH | 4613, 4614 | 2012-07-13 | 0.04 cash. Ex Jul 16, pay Jul 20. | [2012-07-10](https://static.cninfo.com.cn/finalpage/2012-07-10/61245140.PDF) |
| 600741.SH | 4736, 4737 | 2010-06-17 | 0.3241 cash for the public float, comprising 0.0491 and 0.275. Ex Jun 18, pay Jun 24. | [2010-06-09](https://static.cninfo.com.cn/finalpage/2010-06-09/58050598.PDF) |
| 600817.SH | 4887, 4888 | 2012-07-30* | Zero. Approved plan directed all shares to creditors or the investor. All reached the estate on Aug 1. | [2012-04-27](https://static.cninfo.com.cn/finalpage/2012-04-27/60923717.PDF) · [2012-07-30](https://static.cninfo.com.cn/finalpage/2012-07-30/61340010.PDF) · [2012-08-03](https://static.cninfo.com.cn/finalpage/2012-08-03/61364899.PDF) |
| 601336.SH | 5350, 5351 | 2012-08-15 | 0.32056 cash. Ex Aug 16, pay Aug 24. Pre-IPO escrow applies to designated legacy holders. | [2012-08-10](https://static.cninfo.com.cn/finalpage/2012-08-10/61400045.PDF) |

*600817.SH gives July 30 twice and July 26 in the recipient paragraph. Both holder sets retain zero under the April court-approved plan. The native zero-entry uses the indexed July 30 key.

**000010.SZ.** The issuer’s implementation PDF bears the July 17 record date. Its exact ratio and all three dates appeared in the July 16 evening bulletin. The archived HTML carries a July 16 23:45:47 publication marker. This independent timing witness supports July 16 as the date the terms were public. The official PDF supplies the economic terms. July 19 in the native ex field identifies the first detached trading session. [Issuer implementation](https://static.cninfo.com.cn/finalpage/2013-07-17/62842110.PDF) · [Contemporaneous publication](https://finance.sina.com.cn/stock/s/20130716/171116141335.shtml)

**000751.SZ.** The December 31 conversion decisions cover only the new issuance. The restructuring also required shareholders to surrender 10% of their existing positions. The issuer reported that 110,638,367 existing shares transferred on December 20. A continuous account exposed to that separate debit needs its own accounting treatment. [2013-11-14](https://static.cninfo.com.cn/finalpage/2013-11-14/63265236.PDF) · [2013-12-21](https://static.cninfo.com.cn/finalpage/2013-12-21/63398458.PDF)

## Continuous-account verification

The baseline combined the early raw dividend frame after dropping rows 596, 597, 3302 and 3303 with the MARKET-adjudicated STOCK frame. The after run loaded the frozen JSON through the native verified packet reader. It suppressed all 35 early rows, joined the frames with the consumer’s duplicate rule, and emitted each bridge decision from STOCK once. The real session calendars, projected Main-Board intervals, ticker starts and all 2,132 early identities were used in both runs. Delisting proceeds diagnostics are counted separately in the manifest.

Of the **20 remaining issues**, 14 already came from the frozen MARKET decisions, including the 600074.SH bridge and two unsupported existing-share transfers. Four further early exposure blocks cover 000403.SZ, 000622.SZ, 600145.SH and 600462.SH. Two raw issues originate exclusively in STOCK and have no addressable M0b row.

| STOCK-only key | STOCK row | Primary finding |
|---|---:|---|
| 000670.SZ · 2014-07-11 | 1828 | Two shares per circulating share. July 11 implementation, July 14 book-entry, July 15 listing and first detached session. [2014-07-11](https://static.cninfo.com.cn/finalpage/2014-07-11/1200046784.PDF) |
| 002436.SZ · 2017-05-18 | 8285 | Gross CNY 0.03. A record-day correction changed payment from May 18 to May 19, also the ex-date. [2017-05-13](https://static.cninfo.com.cn/finalpage/2017-05-13/1203515236.PDF) · [2017-05-18](https://static.cninfo.com.cn/finalpage/2017-05-18/1203530977.PDF) |

The verifier compared every expected credit, all unaffected actions, and the complete multiset of remaining issues. Unexpected issues and missing expected issues were both zero. Verification script SHA-256 `09a6c863fcedfdc3b210387ba25a089e5f2a716e586cbcfe0cc586e2fee08c1f`, 7,430 bytes. Its CAS reference and the per-window output are in the manifest.

CentralStore filesystem CAS readback verified the byte size and SHA-256 of 70 distinct primary PDFs, the publication witness, the adjudication JSON and the verifier. The independent run sampled at least 11.82 GiB of available RAM. This milestone used no account calculation, service submission or production database writes. The checked-out consumer still uses its original four-row bridge suppression. Source verification establishes the in-memory result. Runtime adoption and a clean funded account remain unverified.

Disposable scripts, PDF downloads, extracted text and scan output are mapped under `D:\cleanup\blind-oracle-m0d-20261210\cleanup-map.json`. The manifest identifies the verified mapping.
