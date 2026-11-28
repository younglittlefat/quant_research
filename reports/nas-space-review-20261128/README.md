# 2026-11-28 量化 NAS 空间复核

本次只读访问正在使用的 MySQL 和 SMB 共享。容量按十进制 GB 记录。表空间文件长度、归档登记容量和实际可释放的独占块分别计量。

## 文件清理顺序

| 位置 | 本次发现 | 退出条件 |
| --- | --- | --- |
| `\\FNOS\backtesting_archive\quant_research\working\all-lane-period-coverage-20261006` 和 `period_readbacks\all-lane-period-coverage-20261006` | 138.68 和 211.01 GB。含相同的 before/after 状态文件 | 保留 SHA256 对象，核对旧路径的读取者。仍须按旧路径读取的副本可由可验证的恢复索引或文件系统块去重处理 |
| 同一共享的 `quant_research\maintenance\round13-production-integration-20261021` 和 `quant_research\tests\round13` | 111.88 和 80.89 GB。上述四棵目录合计 542.46 GB，扫描错误 0 | 按批次核对唯一输入、首次失败回执、正式发布与恢复引用。当前服务的 `quant_research\tests\independent-service-20261128` 单独留存 |
| `\\FNOS\mysql84\rollback_datadirs\mysql_backup_20260816_085400_seed\baseline_data` | 351 文件，97,417,273,130 字节 | 旧回滚库，活动库在另一目录。当时的冷包在登记路径缺失，须找回或重建并回读 |
| `\\FNOS\backtesting_archive_backup\20260817_research_report_pdf_retirement_2018_2019_v1` | 32,290 文件，35,926,385,004 字节 | 冷包同样在登记路径缺失。上述两组按原包大小重建在 NAS 上，预计合计净省约 93.26 GB |
| `\\FNOS\backtesting_archive\research_reports\objects\historical_inactive` | 展开目录 19.58 GB、27,922 文件。历史压缩包 12.12 GB 也在；历史回执有完整解码记录 | 先复核现存包 SHA、展开内容及读者，再退出展开副本。同一共享的 manifests 含在用旧路径映射，应保留映射 |
| `\\FNOS\backtesting_archive\research_report_campaigns` | PNG 153.46 GB、JPG 5.89 GB，合计 159.35 GB，扫描错误 0 | 按唯一 PDF 和渲染参数抽样复原，保留被引用的采纳页、标注和无法复原的图 |

本次对 11 个大小均为 1,729,598,536 字节的文件逐件重读 SHA256，全部等于 `eb072a597c6d0fc9d776af6e0d24464f5dea4c27fb00acc76f242d89702f1f75`。SMB 返回 11 个不同文件 ID，每个硬链接数均为 1。保留 CAS 原件后，10 份重复内容合计 17,295,985,360 字节，已包含在两个周期目录内。旧绝对路径依赖与快照独占块尚未逐项核验。

## 数据库

`\\FNOS\mysql84\data\qlib_data` 中的独立表空间文件合计 317.79 GB。`qr_record.ibd` 单文件 209.11 GB，存储带版本的研究状态。11 月 15 日五个正文样本合计 73.40 MB，gzip 后 7.28 MB。历史版本冷存需支持按原 revision 取回、保持内容哈希及事件引用，整表收益须以实际压缩和收缩后的卷容量计。九个 `research_result_*.ibd` 合计 32.66 GB，已签名替代的历史结果只覆盖其中一部分。表文件由 MySQL 管理。

定时全库备份共享 `\\FNOS\backup2\backtesting\mysql\qlib_data\2026` 当前可见一份 8 月 31 日备份，早于当前研究状态。不得用它作为移除当前历史版本的恢复依据。当前服务签名、每格合同限制、正式结果、冻结输入及历史版本引用均是保留对象。

[前次全盘审计与研报来源筛选](../nas-mysql-retention-audit-20261115/README.md)保留 SQL 统计和历史回读记录。[11 个等长文件的精确相对路径](../nas-mysql-retention-audit-20261115/representative-duplicate-readback.json)在 `same_size_files_in_largest_60` 字段，根为 `\\FNOS\backtesting_archive`。

## 当日清理结果

按用户授权，直接删除 19,334 个文件，共 41,895,543,105 字节。其中旧工作快照及读回副本 1,333 个、Round13 临时文件 9,777 个、研报页图 8,224 张。另有 17 张联系表（22,900,539 字节）移至 `G:\cleanup\research-report-images-20261128\phase-01-wave13501-14000-disposable`。量化归档卷实测可用空间从 899.21 GB 增至 963.27 GB，包含此前已完成的文件系统块去重。仍有读取依赖的原件、正式结果与 MySQL 保留。[页图明细](REPORT-IMAGES.md)

随后按用户授权删除第 3、4 项的三个展开目录，逻辑容量合计 152.92 GB。活动 MySQL 使用独立的 data 目录。2018–2019 年二级备份中的 32,244 个数据文件在主归档均有同路径、同长度原件。historical_inactive 的既有冷包保留，当前研究文档和文件引用表中未检出指向其展开件的 URI。此次未新增备份或重算哈希。
