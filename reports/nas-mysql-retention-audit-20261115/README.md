# MySQL 和 NAS 历史结果淘汰审计

审计日期为 2026 年 11 月 15 日。数据库首次观测为 2026-11-15T17:36:36.480021+08:00，收尾观测为 2026-11-15T18:12:31.767567+08:00。本次为只读容量、历史有效性及依赖审计，数据库与 NAS 修改和删除均为 0。全文采用十进制 GB。

## 清理结论

可优先安排退出的两份重复展开目录合计 **133.34 GB**。对应压缩包已经存在，本次全文件 SHA256 与历史完整解码比对回执一致。清理批次须保留压缩包、验证回执并维护恢复索引。

旧回读、工作、维护和测试目录另构成 **542.46 GB** 的候选范围。当前已经核实一组四个 1.73 GB 文件具有相同 SHA256，其中三个为 CAS 之外的副本，重复字节合计 **5.19 GB**。整个候选范围的逐文件归档和路径依赖核验仍须完成。

| 优先级 | 对象 | 对象容量 | 所在 NAS 卷 | 处置条件 |
| --- | --- | --- | --- | --- |
| 1 | 旧 MySQL 离线回滚展开目录 | 97.42 GB | vol2 | 对应 14.85 GB 压缩包当前哈希通过。活动 MySQL 绑定另外的 data 目录 |
| 1 | 2018–2019 研报二级备份展开目录 | 35.93 GB | vol3 | 对应 25.24 GB 压缩包当前哈希通过。维护二级恢复索引 |
| 2 | 旧周期回读、工作、Round13 维护及测试目录 | 542.46 GB | vol4 | 按目录核对 CAS 原件、活动任务、冻结输入和引用，优先清除已验证副本 |
| 2 | qr_record 全表文件 | 205.55 GB | vol2 | 历史 revision 无损压缩归档并支持原读取入口回读，再清在线旧正文及收缩表 |
| 3 | 旧研报审阅 PNG 和 JPG | 159.35 GB | vol4 | 按已完成审阅清再生成图片。保留已采纳证据、唯一源 PDF 和再生输入 |
| 3 | 旧 backtesting 标准化结果表 | 32.66 GB | vol2 | 对完整留存原件的账户明细做冷存，并保留查询和来源映射 |
| 业务保留策略 | 无候选和 claim 关联的低优先级源 PDF | 280.08 GB 登记容量 | vol4 | 核对下游全文引用、原件保留要求和快照独占容量后决定淘汰范围 |

表中的目录、图片、全表和 PDF 数量分别表示其候选范围。实际回收量受保留子集、压缩包大小、表重建和文件系统共享块影响，执行验收以对应卷的空闲增量为准。MySQL 支持对独立表空间进行重建回收。Btrfs 独占容量需要文件系统侧核对。[MySQL 8.4 说明](https://dev.mysql.com/doc/refman/8.4/en/optimize-table.html) [Btrfs 容量说明](https://btrfs.readthedocs.io/en/stable/btrfs-filesystem.html)

## 两份已有压缩归档的重复原目录

- `\\FNOS\mysql84\rollback_datadirs\mysql_backup_20260816_085400_seed\baseline_data`。当前 351 个文件合计 97.42 GB，与历史归档回执记录的原件字节数相等。当前 Compose 绑定 `/vol2/1000/mysql84/data:/var/lib/mysql`。原目录退出使用后，取回入口为 `\\FNOS\backtesting_archive\cold_archives\20261024\offline_mysql_backup_20260816\baseline_data.tar.7z`。
- `\\FNOS\backtesting_archive_backup\20260817_research_report_pdf_retirement_2018_2019_v1`。当前文件合计 35.93 GB，对应 `cold_archives/20261024/backup2018_2019/backup2018_2019.tar.7z`。历史回执记录完整 TAR 解码相等与源元数据稳定，本次归档 SHA256 仍一致。

两份压缩包当前分别为 14.85 GB 和 25.24 GB，均已计入现有 NAS 占用。另对旧 manifests 压缩包做了当前全文件哈希核验。三件归档合计读取 40.35 GB，全部通过。历史解码比对与当前哈希检查的时间和范围保留在[归档回读回执](cold-archive-readback.json)。

## 旧周期副本和工程目录

| quant_research 下的目录 | 文件容量 | 文件数 |
| --- | --- | --- |
| `period_readbacks/all-lane-period-coverage-20261006` | 211.01 GB | 303,520 |
| `working/all-lane-period-coverage-20261006` | 138.68 GB | 265,487 |
| `maintenance/round13-production-integration-20261021` | 111.88 GB | 429,116 |
| `tests/round13` | 80.89 GB | 278,025 |

这些目录关联已退役的原生 3840 补录和旧 Round13 验证。目录内仍包含金融账户、失败记录及冻结工程证据，执行时须沿 archive/restore 清单核对后保留权威原件和完整失败历史。当前这四个目录的总量可用于安排核验优先级。

代表核验覆盖 CAS 对象、工作目录 before、工作目录 after 和 period_readbacks 的同一状态文件。四件均为 1,729,598,536 字节，SHA256 均为 `eb072a597c6d0fc9d776af6e0d24464f5dea4c27fb00acc76f242d89702f1f75`。完整路径与结果见[重复副本回读](representative-duplicate-readback.json)。

## MySQL 状态版本膨胀

`qlib_data` 185 张表的文件长度合计 **314.00 GB**。SQL 数据与索引统计为 289.74 GB。`qr_record.ibd` 为 **205.55 GB**，其中 SQL 数据页统计约 190.41 GB。

初次记录目录共有 20,282 个版本和 513 个当前 head，当前 head 正文合计 267.14 MB。收尾时版本增至 20,295。五个大型周期任务累计保存 **17,310 个完整状态版本**。

| Lane | 完整版本数 | 当前状态 | 当前正文 |
| --- | --- | --- | --- |
| adaptive_etf_rotation | 5616 | retired | 18.36 MB |
| trend_following | 4505 | retired | 15.35 MB |
| equity_market_neutral | 3170 | retired | 7.71 MB |
| bank_fire_cashflow | 2569 | retired | 13.23 MB |
| financial_sector_tactical_allocation | 1450 | completed | 18.75 MB |

持久化入口 `CentralStore._put` 每次保存完整正文并保留旧 revision。四个已退役任务已经采用 account_inventory_storage，旧版本继续保留原始表示。该结构使不断增长的 comparisons 和 deliveries 在大量版本中重复出现。

五份当前正文合计 73.40 MB，gzip 后为 7.28 MB，逐件解压回读和 canonical revision 核验均通过。每个任务另抽查 64 个按 SHA 排序的历史版本长度。该抽样支持将历史正文压缩归档列为百 GB 级治理目标，最终容量需按完整归档产物验收。

现行 `get(kind, key, revision)` 从 MySQL 正文读取并验 canonical hash。实施冷存时须先保持原 revision 的恢复和读取能力，保留全部 head、事件链、失败与曝光记录，再执行在线旧正文清理和表重建。

## 已明确失效或被替代的旧结果

共确认 **14 条 run**，其中 **11 条主记录仍为 completed**。后续摘要的 supersedes、执行引擎失效声明和修复说明未完整同步到 run 主状态。普通 completed 筛选仍能召回这些旧版，建议据原文补登记替代关系和适用范围。

| Run ID | 主表状态 | 撤销或替代依据 |
| --- | --- | --- |
| `20260711_cce_2017_insight_cheap_smoke` | `completed` | 后续摘要明确记载 superseded_invalid_execution_engine |
| `20260711_cce_2017_insight_cheap_smoke_v2` | `completed` | 后续摘要明确记载 superseded_invalid_execution_engine |
| `20260711_fsta_2017_insight_cheap_smoke` | `superseded` | 并发写者争用同一 run 和目录，收益声明已明确作废 |
| `20260717_adaptive_etf_rotation_iter144_holdernumber_formal` | `completed` | 后续修复或版本原文明示替代 |
| `20260717_adaptive_etf_rotation_iter144_holdernumber_smoke` | `completed` | 后续修复或版本原文明示替代 |
| `20260717_adaptive_etf_rotation_iter144_holdernumber_source_gate` | `completed` | 后续修复或版本原文明示替代 |
| `20260717_adaptive_etf_rotation_iter144_research_retrospective` | `completed` | 后续修复或版本原文明示替代 |
| `20260725_trend_iter13_option_parity_style_spread_replacement` | `superseded` | 后续修复或版本原文明示替代 |
| `20260904_adaptive_etf_rotation_iter185_a05_risk_scaled_retrospective_v1` | `completed` | 后续修复或版本原文明示替代 |
| `20260904_adaptive_etf_rotation_iter185_a05_risk_scaled_source_gate_v1` | `completed` | 后续修复或版本原文明示替代 |
| `20260904_adaptive_etf_rotation_iter186_base_mechanism_diagnostic_v1` | `completed` | 后续修复或版本原文明示替代 |
| `20260904_adaptive_etf_rotation_iter187_pit_exposure_source_gate_v1` | `completed` | 后续修复或版本原文明示替代 |
| `20260908_adaptive_etf_rotation_five_round_development_v2` | `completed` | 后续修复或版本原文明示替代 |
| `20260909_deployment_base_v1` | `superseded` | 104 日窗口曾被错误标为 2011–2026。已有 cohort v2 |

14 条 run 当前关联 78,318 行持仓、305,340 行净值和 479,173 行来源映射。其在旧 artifact 引用范围内独占的大对象登记容量合计约 106.30 MB，其他引用图仍须核对。保留失效说明、原指标、修复关系与原始证据的压缩归档，旧版账户明细可随核验批次退出在线查询。逐条关系、替代版本和计数见[旧结果判定清单](obsolete-run-decisions.json)。

14 条 failed run、101 条 archived run、2,285 条 partial 归一化合同另有原始失败、预检或口径含义，继续按各自原文处理。收益不佳和科学门失败记录属于需要保留的研究历史。

## 旧 backtesting 大表

标准化结果表文件合计 32.66 GB，其中持仓 17.22 GB、净值 6.47 GB、成交 3.69 GB、来源映射 3.97 GB。只读全量分组确认持仓 18,818,632 行、净值 7,368,563 行、成交 3,359,896 行，三表全部 run_id 均有 research_artifact_run 主记录。

来源映射 4,164,428 行中，3,484,687 行直接映射逐日净值、成交和持仓。现行合同已经要求逐日和逐笔数据利用事实表本身的 source_document、source_column、source_row_index 回溯。旧行级映射可在完整保留来源 SHA、上游合同和 metadata 后归并至文档及项目级。

明细冷存前需验证原始 CSV、Parquet 或完整账户包可读，并保持既有查询入口。原始行情、公司行为和 PIT 数据继续保留。`research_stock_daily_panel` 仍被当前 EMN 输入模块和旧日信号读侧调用，`small_cap_*` 和 `research_trend_*` 的历史名称不足以认定淘汰资格。

## 研报及其图片缓存

研报审阅目录合计 164.54 GB，其中 PNG 153.46 GB、JPG 5.89 GB。大目录为 2023 审阅续接约 77.87 GB、2024 审阅约 72.97 GB、2023 初始审阅约 11.71 GB。完成的页图与临时渲染可按唯一源 PDF、正式采纳页证据和再生输入逐项核对后清理，Markdown 提炼、方法合同和正式复现凭据须保留。

研报状态共 320,650 条，其中 non_quant 为 216,440 条，irreproducible 为 36,818 条。排除任何 research_report_candidate、current_candidate_id 和 claim 关联后，低优先级源 PDF 共 212,690 个，登记容量 300.67 GB。

其中明确指向 NAS research_reports 的 186,960 个对象登记容量为 **280.08 GB**。另 25,730 个对象仍登记 G 盘旧路径，共 20.59 GB，应单列路径及留存状态核对。当前策略正文中的其他引用以及快照共享块仍须核对。原文保留范围属于后续清理批次的业务选择。

## 必须保护的依赖

收尾时以下任务仍为 active。

- `adaptive_etf_rotation/research-legacy-top10-aer-20261115`。
- `bank_fire_cashflow/research-57d530878e7d46c8849c0d64e6d5929c`。
- `equity_market_neutral/research-legacy-top10-emn-20261115`。
- `trend_following/research-legacy-top10-trend-20261115`。

FIRE 的今日 legacy-top10 任务已 completed。今日迁移目录包含新的 1.99 GB EMN 初始状态文件，保留为当前任务证据。旧工作目录的清理核验应检查这些任务的 provider、Base、冻结输入和恢复路径。

最新 qr_object 登记 806,830 个对象，合计 297.92 GB。另一次有界观测中，779,561 个对象缺 qr_source 路径行，合计 250.32 GB。freeze_tree 和 archive_evidence 通过 manifest、任务和事件引用对象，qr_source 本身承担路径发现。CAS 垃圾回收需核对这些引用图及历史版本。

旧 manifests 目录仍包含当前环境实际使用的 `legacy_uri_map_final.jsonl`，载入后有 172,873 条精确映射。该文件是旧 reader 的有效依赖，旧目录退出使用时应维护其可读位置和配置。

在既有定时全库备份目录 `backup2/backtesting/mysql/qlib_data` 中，只找到 `mysql_backup_20260831_174840`，约 10.35 GB。该备份和已核对的离线回滚归档均早于 qr_ 表创建。新状态版本的删减批次须先形成可验证取回的当前证据包。

NAS 保留四个 2026 年 8 月历史快照根。其共享块和独占空间仍需 NAS 文件系统侧量化，快照根的逻辑展开大小不参与本报告净回收量求和。

## 覆盖和剩余核验项

- 核对 185 张表结构和容量、2,916 个旧 run、2,532 条结果合同、366,855 份文档以及 282,648 条 blob 引用。读取 2,463 份内嵌摘要，72 份外置摘要通过原 SHA256 回读。剩余 1 份为 small_cap opt64 的旧 debug 摘要，登记路径已缺失。
- 完整盘点 backtesting_archive 下 3,394,388 个普通文件，合计 1,441.25 GB，目录扫描错误 0。另盘点 mysql84、MySQL 备份和二级归档区。
- 当前头五份状态正文的 canonical hash 与压缩往返通过。CAS 最大 25 件对象的长度检查通过。三件冷归档与四件大型重复文件完成全文件 SHA256 回读。
- 两次大表分组触发 60 秒查询限时，回执保留。调整为先核执行计划、覆盖索引、客户端排序及明确 180 秒上限后，分组核对全部完成。SQL 表空间和 binlog 目录查询受到权限限制，改由已可读的 MySQL NAS 文件目录核对文件长度，binlog 文件合计约 1.19 GB。
- 数据库和 NAS 在审计期间继续被原任务使用。查询、目录扫描、归档读回和收尾观测分别保留时间，跨时点对象数差额进入后续核对。

全量候选范围仍需逐文件归档身份、完整引用图和文件系统独占容量核验。报告内已核实的重复字节、整个候选目录容量与登记容量分别保留其口径。

[容量与条件清单](capacity-summary.json)记录可供后续批次使用的绝对路径、字节数与保护项。[证据索引](evidence-index.json)保存所有只读查询、扫描与回读回执的本机路径、字节数及 SHA256。普通报告由 Git 留史。
