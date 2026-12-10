# M0c main-board adjudication audit

All **47** contiguous quote gaps have dated issuer or exchange evidence of suspension covering all **24,981** listed entity-sessions. The 13 missing Shanghai face values are **CNY 1.00 per share**. All **60** disputed quoted sessions traded under a daily-band exemption. A separate corporate-action problem can still produce a false 27% share entitlement for 000751.SZ in a continuous account.

This is a frozen source audit on Windows using the backtesting Python environment. Historical exposure remains `contaminated_retest`. No strategy, order or account was run. Full issuer evidence, boundary fields, publication dates and the 60 individual source observations are in the [manifest](manifest.json).

## NAS objects

| Object | SHA-256 | Bytes |
|---|---|---:|
| halt_adjudications_2009_2013.json | `0ae9df6b44877fe32e633bfdf8e00eaf1b3d494626e3c9b20833d8a9da4aad6a` | 114,683 |
| face_values_2009_2013.json | `4f37ca4ee354960f32cdefdb4e17692be77fe761dfaaec97b58618027b071ac4` | 17,963 |
| Provider responses and request inventory | `ef2b9b242e7cf540e9bc058158a35c32d908c2bce40ae40ea3ad6326ed457c09` | 1,457,485 |

CentralStore staged the immutable objects under the NAS archive root. An independent read checked the digest and byte size of each listed object and all 155 referenced issuer PDF identities. Exact CAS URIs are under `archived` and `primary_document_objects`. This publication uses filesystem CAS without catalog registration or production MySQL writes.

## A. Full-session halts

An independent scan of the 54 monthly shards found 69,207 listed sessions already marked full-day halt and 24,981 without a native event. Open and close were both missing on every gap. Grouping by adjacent exchange sessions produced one interval per issuer. The ledger below gives the first supporting publication and the next official trading or listing boundary. The former establishes the suspension by the start of the gap. The latter corroborates its duration retrospectively.

| Entity | First gap | Last gap | Sessions | Publication | Official boundary |
|---|---|---|---:|---|---|
| 000038.SZ | 2009-07-01 | 2013-02-07 | 880 | [2007-05-22](https://disc.static.szse.cn/download/disc/disk01/finalpage/2007-05-22/90869afb-c06d-45ec-b0cf-88be53adb17d.PDF) | 2013-02-08 恢复上市 |
| 000156.SZ | 2009-07-01 | 2012-10-18 | 803 | [2009-06-05](https://disc.static.szse.cn/download/disc/disk01/finalpage/2009-06-05/71852dae-1eef-4584-bec7-5903639fec03.PDF) | 2012-10-19 恢复上市 |
| 000403.SZ | 2009-07-01 | 2013-02-07 | 880 | [2007-05-19](https://disc.static.szse.cn/download/disc/disk01/finalpage/2007-05-19/6578a211-04f1-406c-8f1e-9d4b8370ddae.PDF) | 2013-02-08 恢复上市 |
| 000498.SZ | 2009-07-01 | 2013-02-07 | 880 | [2008-05-16](https://disc.static.szse.cn/download/disc/disk01/finalpage/2008-05-16/a29a15ee-967d-48e4-a78b-7d93da0388b4.PDF) | 2013-02-08 恢复上市 |
| 000517.SZ | 2009-07-01 | 2009-09-10 | 52 | [2009-06-05](https://disc.static.szse.cn/download/disc/disk01/finalpage/2009-06-05/97f0b034-e3ae-4364-819b-bafb848a622d.PDF) | 2009-09-11 恢复上市 |
| 000529.SZ | 2009-07-01 | 2009-09-10 | 52 | [2006-05-12](https://disc.static.szse.cn/download/disc/disk01/finalpage/2006-05-12/529bc0ff-9e19-4dcd-b8bd-86094f3a76dc.PDF) | 2009-09-11 恢复上市 |
| 000545.SZ | 2012-05-07 | 2013-07-25 | 297 | [2012-05-07](https://disc.static.szse.cn/download/disc/disk01/finalpage/2012-05-07/6096782e-f5fa-4758-90f0-55a569839a9e.PDF) | 2013-07-26 恢复上市 |
| 000620.SZ | 2009-07-01 | 2011-07-07 | 492 | [2006-03-31](https://disc.static.szse.cn/download/disc/disk01/finalpage/2006-03-31/63eb649c-b41c-4efd-8fc5-6c7e233a4a5f.PDF) | 2011-07-08 恢复上市 |
| 000622.SZ | 2009-07-01 | 2013-02-07 | 880 | [2006-05-12](https://disc.static.szse.cn/download/disc/disk01/finalpage/2006-05-12/232b75f7-495a-4b71-b3c3-a92d442e438e.PDF) | 2013-02-08 恢复上市 |
| 000657.SZ | 2010-04-09 | 2013-02-07 | 691 | [2010-04-02](https://disc.static.szse.cn/download/disc/disk01/finalpage/2010-04-02/f7bf7eed-7411-4790-858f-1c59ccc07551.PDF) | 2013-02-08 恢复上市 |
| 000670.SZ | 2009-07-01 | 2013-02-07 | 880 | [2007-05-23](https://disc.static.szse.cn/download/disc/disk01/finalpage/2007-05-23/fded1eaf-e4d2-479c-be6a-b3f75c4f370e.PDF) | 2013-02-08 恢复上市 |
| 000672.SZ | 2009-07-01 | 2013-04-25 | 928 | [2007-05-11](https://disc.static.szse.cn/download/disc/disk01/finalpage/2007-05-11/ce2ba070-638f-4d68-aa9b-cde09cef8ea5.PDF) | 2013-04-26 恢复上市 |
| 000681.SZ | 2009-07-01 | 2013-02-07 | 880 | [2009-03-18](https://disc.static.szse.cn/download/disc/disk01/finalpage/2009-03-18/a015b3e8-f219-46cd-be1a-3f8a9291efc4.PDF) | 2013-02-08 恢复上市 |
| 000688.SZ | 2009-07-01 | 2013-04-25 | 928 | [2007-05-22](https://disc.static.szse.cn/download/disc/disk01/finalpage/2007-05-22/fa321793-ad7e-427b-93f0-61f6f2af8e6d.PDF) | 2013-04-26 恢复上市 |
| 000693.SZ | 2009-07-01 | 2013-12-31 | 1093 | [2007-05-22](https://disc.static.szse.cn/download/disc/disk01/finalpage/2007-05-22/7acf4b60-5ed3-48e2-81b3-e352a374601d.PDF) | 2014-01-10 恢复上市 |
| 000719.SZ | 2009-07-01 | 2011-12-01 | 591 | [2008-01-30](https://disc.static.szse.cn/download/disc/disk01/finalpage/2008-01-30/49e7f967-aed9-4c14-b071-dab237d3f8f1.PDF) | 2011-12-02 恢复上市 |
| 000722.SZ | 2010-05-10 | 2012-06-14 | 510 | [2010-05-06](https://disc.static.szse.cn/download/disc/disk01/finalpage/2010-05-06/544f40dc-f123-44c1-8006-921b0dd4786b.PDF) | 2012-06-15 恢复上市 |
| 000732.SZ | 2009-07-01 | 2010-09-29 | 306 | [2007-05-11](https://disc.static.szse.cn/download/disc/disk01/finalpage/2007-05-11/2568454b-9c52-41ef-97bb-d6cd8e4fdb82.PDF) | 2010-09-30 恢复上市 |
| 000751.SZ | 2013-05-08 | 2013-12-31 | 160 | [2013-05-03](https://disc.static.szse.cn/download/disc/disk01/finalpage/2013-05-03/34f7536d-7475-44a4-b92f-7cfa0dd26195.PDF) | 2014-08-06 恢复上市 |
| 000757.SZ | 2009-07-01 | 2013-02-07 | 880 | [2007-05-22](https://disc.static.szse.cn/download/disc/disk01/finalpage/2007-05-22/c8a84e62-23da-46cf-bfac-37ac1b5feec6.PDF) | 2013-02-08 恢复上市 |
| 000787.SZ | 2009-07-01 | 2013-02-07 | 880 | [2009-06-03](https://disc.static.szse.cn/download/disc/disk01/finalpage/2009-06-03/45d1a364-855c-408a-87ae-515412375c01.PDF) | 2013-02-08 摘牌 |
| 000805.SZ | 2009-07-01 | 2013-03-26 | 908 | [2006-05-12](https://disc.static.szse.cn/download/disc/disk01/finalpage/2006-05-12/f41eed80-04ce-4444-9a95-91af1bbdde77.PDF) | 2013-03-27 摘牌 |
| 000820.SZ | 2011-04-28 | 2013-04-25 | 485 | [2011-04-28](https://disc.static.szse.cn/download/disc/disk01/finalpage/2011-04-28/09ea3256-a734-4348-9718-39b7a348ab45.PDF) | 2013-04-26 恢复上市 |
| 000831.SZ | 2011-03-24 | 2013-02-07 | 460 | [2011-03-21](https://disc.static.szse.cn/download/disc/disk01/finalpage/2011-03-21/f24ec6d2-d387-404a-9330-1046103871c3.PDF) | 2013-02-08 恢复上市 |
| 000863.SZ | 2009-07-01 | 2012-08-02 | 753 | [2009-06-04](https://disc.static.szse.cn/download/disc/disk01/finalpage/2009-06-04/847ed9bc-3138-4722-8097-846a19cded8d.PDF) | 2012-08-03 恢复上市 |
| 000981.SZ | 2009-07-01 | 2011-08-25 | 527 | [2009-03-02](https://disc.static.szse.cn/download/disc/disk01/finalpage/2009-03-02/bf971a2b-fe03-4a1b-891d-5111eb1705aa.PDF) | 2011-08-26 恢复上市 |
| 002075.SZ | 2010-05-07 | 2011-04-07 | 221 | [2010-04-30](https://disc.static.szse.cn/download/disc/disk01/finalpage/2010-04-30/e83da3fa-4fc8-4a8a-8cbe-b0791cfb5990.PDF) | 2011-04-08 恢复上市 |
| 600057.SH | 2009-07-01 | 2011-08-26 | 528 | [2009-05-19](https://static.cninfo.com.cn/finalpage/2009-05-19/52649279.PDF) | 2011-08-29 恢复上市 |
| 600087.SH | 2013-05-14 | 2013-12-31 | 156 | [2013-05-08](https://static.cninfo.com.cn/finalpage/2013-05-08/62468797.PDF) | 2014-04-21 进入退市整理期 |
| 600094.SH | 2009-07-01 | 2011-10-10 | 553 | [2008-05-15](https://static.cninfo.com.cn/finalpage/2008-05-15/39736151.PDF) | 2011-10-11 恢复上市 |
| 600225.SH | 2009-07-01 | 2009-10-27 | 79 | [2007-05-22](https://static.cninfo.com.cn/finalpage/2007-05-22/23646516.PDF) | 2009-10-28 恢复上市 |
| 600313.SH | 2010-05-25 | 2011-10-18 | 339 | [2010-05-18](https://static.cninfo.com.cn/finalpage/2010-05-18/57961889.PDF) | 2011-10-19 恢复上市 |
| 600372.SH | 2009-07-01 | 2010-09-17 | 301 | [2009-05-04](https://static.cninfo.com.cn/finalpage/2009-05-04/52071210.PDF) | 2010-09-20 恢复上市 |
| 600385.SH | 2013-05-14 | 2013-12-31 | 156 | [2013-05-08](https://static.cninfo.com.cn/finalpage/2013-05-08/62468806.PDF) | 2014-08-06 恢复上市 |
| 600401.SH | 2009-07-01 | 2012-02-16 | 639 | [2009-03-26](https://static.cninfo.com.cn/finalpage/2009-03-26/50581205.PDF) | 2012-02-17 恢复上市 |
| 600455.SH | 2011-05-16 | 2012-07-02 | 276 | [2011-05-13](https://static.cninfo.com.cn/finalpage/2011-05-13/59423106.PDF) | 2012-07-03 恢复上市 |
| 600556.SH | 2009-07-01 | 2013-02-07 | 880 | [2009-05-21](https://static.cninfo.com.cn/finalpage/2009-05-21/52743409.PDF) | 2013-02-08 恢复上市 |
| 600633.SH | 2010-05-25 | 2011-09-28 | 330 | [2010-05-17](https://static.cninfo.com.cn/finalpage/2010-05-17/57957450.PDF) | 2011-09-29 恢复上市 |
| 600634.SH | 2011-04-25 | 2012-07-02 | 290 | [2011-04-20](https://static.cninfo.com.cn/finalpage/2011-04-20/59298015.PDF) | 2012-07-03 恢复上市 |
| 600681.SH | 2009-07-01 | 2011-09-07 | 536 | [2008-05-14](https://static.cninfo.com.cn/finalpage/2008-05-14/39701162.PDF) | 2011-09-08 恢复上市 |
| 600698.SH | 2012-05-23 | 2013-07-04 | 270 | [2012-05-17](https://static.cninfo.com.cn/finalpage/2012-05-17/61008347.PDF) | 2013-07-05 恢复上市 |
| 600705.SH | 2009-07-01 | 2012-08-29 | 772 | [2007-05-22](https://static.cninfo.com.cn/finalpage/2007-05-22/23647527.PDF) | 2012-08-30 恢复上市 |
| 600727.SH | 2010-05-25 | 2011-08-17 | 301 | [2010-05-18](https://static.cninfo.com.cn/finalpage/2010-05-18/57962005.PDF) | 2011-08-18 恢复上市 |
| 600817.SH | 2010-04-09 | 2013-02-07 | 691 | [2010-04-02](https://static.cninfo.com.cn/finalpage/2010-04-02/57765298.PDF) | 2013-02-08 恢复上市 |
| 600854.SH | 2009-07-01 | 2009-11-12 | 91 | [2008-05-13](https://static.cninfo.com.cn/finalpage/2008-05-13/39661291.PDF) | 2009-11-13 恢复上市 |
| 600870.SH | 2009-07-01 | 2010-05-13 | 213 | [2009-05-20](https://static.cninfo.com.cn/finalpage/2009-05-20/52697083.PDF) | 2010-05-14 恢复上市 |
| 600898.SH | 2010-05-25 | 2011-07-22 | 283 | [2010-05-18](https://static.cninfo.com.cn/finalpage/2010-05-18/57962014.PDF) | 2011-07-25 恢复上市 |

Of the 47 intervals, 41 ended immediately before trading resumed, two before delisting, and four continued beyond the 2013 packet. The four continuing suspensions also match the independently frozen January 2014 evidence. Legacy Tushare `suspend` supplied intersecting records for 34 intervals. The issuer decisions establish the suspension in every row. The announcement endpoint `anns_d` returned permission code 40203. Source PDFs came from exchange disclosure files or their CNINFO copies.

Each interval in the manifest records adjacent suspension states, quote availability, name changes, implemented-action dates and delisting. For the four right-edge cases, the next-session check uses the original 2014-01-02 shard. By trading year, the resolved entity-session counts are 3,550 in 2009, 7,277 in 2010, 7,312 in 2011, 5,311 in 2012 and 1,531 in 2013. Unresolved intervals and unresolved sessions both total zero.

The verified packet loader reproduced the exact set of 24,981 keys. On 2011-05-16 it returned `full_day` and empty open/close for 600455.SH. The suspension began on the date specified in the 2011-05-13 notice. On 2012-07-03 the loader retained the resumption quote. [Suspension notice](https://static.cninfo.com.cn/finalpage/2011-05-13/59423106.PDF) · [Resumption notice](https://static.cninfo.com.cn/finalpage/2012-06-27/61184834.PDF)

## B. Shanghai nominal face values

The universe contains 957 distinct 60xxxx.SH entities. MARKET supplies 944. The 13 omissions below all delisted during the warmup or vault. Ten issuer filings explicitly state CNY 1 per share. For three entities the charter gives registered capital and an equal number of ordinary shares. The supplemental map contains only the 13 missing keys.

| Missing entity | Delisting date (exclusive) | CNY per share | Issuer evidence |
|---|---|---:|---|
| 600001.SH | 2009-12-29 | 1.00 | [Charter, capital / shares, p. 3, 4](https://static.cninfo.com.cn/finalpage/2005-06-23/15549564.PDF) |
| 600003.SH | 2010-02-26 | 1.00 | [Explicit par, p. 4](https://static.cninfo.com.cn/finalpage/2005-04-16/15239122.PDF) |
| 600102.SH | 2012-02-28 | 1.00 | [Explicit par, p. 55](https://static.cninfo.com.cn/finalpage/2009-03-28/50686763.PDF) |
| 600253.SH | 2013-07-15 | 1.00 | [Charter, capital / shares, p. 3, 5](https://static.cninfo.com.cn/finalpage/2005-04-27/15305469.PDF) |
| 600263.SH | 2012-03-01 | 1.00 | [Explicit par, p. 44](https://static.cninfo.com.cn/finalpage/2009-04-03/50944794.PDF) |
| 600357.SH | 2009-12-29 | 1.00 | [Explicit par, p. 49](https://static.cninfo.com.cn/finalpage/2009-03-28/50688377.PDF) |
| 600553.SH | 2011-02-18 | 1.00 | [Explicit par, p. 48](https://static.cninfo.com.cn/finalpage/2009-02-21/49433771.PDF) |
| 600591.SH | 2010-01-25 | 1.00 | [Explicit par, p. 3](https://static.cninfo.com.cn/finalpage/2009-07-01/54152610.PDF) |
| 600607.SH | 2010-02-12 | 1.00 | [Charter, capital / shares, p. 4, 6](https://static.cninfo.com.cn/finalpage/2009-06-02/53035069.PDF) |
| 600631.SH | 2011-08-23 | 1.00 | [Explicit par, p. 66](https://static.cninfo.com.cn/finalpage/2009-04-30/52003223.PDF) |
| 600840.SH | 2009-08-27 | 1.00 | [Explicit par, p. 49](https://static.cninfo.com.cn/finalpage/2009-02-10/49020763.PDF) |
| 600842.SH | 2010-02-12 | 1.00 | [Explicit par, p. 5](https://static.cninfo.com.cn/finalpage/2005-04-23/15277092.PDF) |
| 600991.SH | 2012-03-20 | 1.00 | [Explicit par, p. 5](https://static.cninfo.com.cn/finalpage/2006-05-29/17191160.PDF) |

The two existing exceptions are Zijin Mining (601899.SH), CNY 0.10, and China Molybdenum (603993.SH), CNY 0.20. Their A-share listing notices state the values directly. The coverage test for other existing entries is an identity match against MARKET’s 2015 freeze. Provider share-count ratios do not establish historical legal par. [Zijin, p. 2](https://static.cninfo.com.cn/finalpage/2008-04-24/39113729.PDF) · [China Molybdenum, p. 5](https://static.cninfo.com.cn/finalpage/2012-10-08/61625544.PDF)

## C. The 60 quoted limit keys

M0b flagged 54 OHLC/band conflicts and six first listings without a matching IPO confirmation. Each of the 60 has positive traded volume and a Tushare `top_list` row expressly identifying a security without a daily price band. Thus 60 vendor bands are inapplicable, zero cases are full-session untradable and zero daily-band classifications remain unknown. The 10 warmup exceptions fall outside this count. The counts by vault year are 14, 15, 8 and 23.

| Primary cause of exemption | Keys |
|---|---:|
| resumption of listing | 37 |
| share reform implementation | 10 |
| merger share exchange initial listing | 4 |
| restructuring new shares | 2 |
| demerger initial listing | 2 |
| public follow on offering | 2 |
| merger share exchange existing issuer | 1 |
| private placement listing | 1 |
| share reform additional consideration | 1 |

The six first listings comprise two successor companies from the Northeast Expressway demerger and four exchange-merger listings. Each has an issuer listing or trading notice. Across all 60, issuer text explicitly states the exemption in 55 cases. The other five have an issuer-confirmed listing date and a post-close daily-band classification. The 60-key manifest preserves the OHLC, provider bounds, event, notice and disclosure reason. It also preserves 23 timed halts and eight uncertain native halt states. A daily-band exemption alone does not specify auction order ranges or intraday execution availability.

## D. Corporate actions in a continuous 2010–2017 account

The eight incomplete implementation versions and four bridge versions overlap in row 596. Together they cover 11 distinct rows and 10 distinct source keys. Row numbers below are zero-based positions in the early packet’s immutable `implemented_dividends.parquet`. Account exposure determines whether an unresolved event blocks a particular account.

| Entity | M0b row(s) | Record / ex date | Source disposition |
|---|---:|---|---|
| 000035.SZ | 74 | 2012-11-30 / missing | Separate dated version emits an event. Resolve the incomplete key before crediting an exposed holding. |
| 000403.SZ | 194 | 2013-01-08 / missing | Conversion with no ex-date. Exposure block. |
| 000622.SZ | 429 | 2013-01-11 / missing | Conversion with no ex-date. Exposure block. |
| 000751.SZ | 596 | 2013-12-31 / missing | Bridge and incomplete. Existing decision voids duplicate. |
| 000751.SZ | 597 | 2013-12-31 / 2014-01-02 | Bridge. Existing decision assigns no entitlement to original ordinary shareholders. |
| 000972.SZ | 954 | 2013-02-22 / missing | Separate dated version emits an event. The incomplete key remains open. |
| 600074.SH | 3302, 3303 | 2013-12-27 / 2014-01-06 | Bridge. Both 0.355 versions were implemented in a notice dated 2014-01-01, after record. Retain the existing exposure block. |
| 600145.SH | 3447 | 2010-12-29 / missing | Cash payment date exists, ex-date missing. Exposure block. |
| 600211.SH | 3576 | 2010-09-06 / 2010-09-07 | Share total 0.1, bonus/conversion split missing. A binding must cover both source rows 3575 and 3576 at this key. |
| 600556.SH | 4342 | missing / missing | Conversion lacks record and ex dates. The 2013 availability date cannot determine entitlement. |

Source-bound action adjudications are needed. The three bridge keys already have economic decisions in the later packet. Its member hash and row indices address only that packet. In the current join, the early copy for 000751.SZ emits a 0.27 share ratio and an incomplete-event issue even though the published decision grants ordinary holders zero. A source-only test matched both packets’ economic signatures, rebound the three decisions to all four early rows in memory and obtained zero bridge credits with one retained 600074.SH exposure block. The seven other incomplete keys need evidence or a continued block. The manifest includes the source compiler’s broader 19 issue keys as a separate diagnostic.

## Consumer and handoff

At the audited Git revision, `stock_orders.packed_market` opens the early packet without its adjudication arguments and reads face values from MARKET. To consume this audit, the caller needs to bind the early halt object, merge the 13-entry nominal map and apply packet-specific corporate-action suppression before concatenation. The quote packer also admits only its enumerated unlimited-session reasons. The limit audit contains post-close corroboration and confers no general pre-open trading or auction rule. The result validates source adjudications and documented account-input behavior. Execution-service adoption and a Rust account run were outside this milestone.

Staging files were moved to `D:\cleanup\blind-oracle-m0c-20261210\`. Every mapped file was checked against its pre-move SHA-256 and byte size. The cleanup-map identity is recorded in the manifest.
