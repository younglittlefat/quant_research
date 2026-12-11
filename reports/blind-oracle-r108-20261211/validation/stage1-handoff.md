# R108 O1 统一原账复核与交付

状态：已完成授权范围内的原账复核、后续窗复核、连续账户、中文经济复盘、C1–C10 投影、NAS 归档和仓库外恢复。未进行生产部署或浏览器最终验收。

## 范围与结论

- A/B/D 的 68 个原 V1/V2 实际查询、18 个 V3 实际查询及成功账户均按 Root 封存身份只读复核；原失败和技术排除保留在中央审计。A/B/D 共 68 个 V1/V2 试验引用、23 个唯一服务运行。后续 Early/Recent 各按释放名单复核；共享父账户依原 run 身份映射。
- C 的五个收益前固定定义及 39 个 V1 角色/情景唯一账户格沿 Root 已交付报告和复核账本；后续只复核已锁定的 C02、C03、C04。P00、A-only、P00×B、AB、真实 `broad_liquid_20` 与现金事件保留原角色和时点。
- A/B/D 和 C 的锁定连续账户共 12 项，各自从 2020-01-02 以 50,000 元现金空仓起账，普通、2×成本、+1 日延迟分开。历史窗口均为 `contaminated_retest`。
- C 连续账户普通净 CAGR：C02 23.5294%、C03 23.4658%、C04 19.5267%。这些是描述性历史值。A/B/D V1 完整账户目标仍单独按普通净 CAGR 严格大于 25%评价；没有策略被点名或部署。
- 共同历史实盘 AER255 日账可读到 2026-11-17，早于连续账户终点 2026-12-07。可比较子区间及普通执行收益/回撤已列出；完整同窗 C3、现役 2×成本和 +1 日延迟账户没有可核证据，所有点名资格保持未定。
- C1–C10 对 12 个锁定项均逐项记录。C1 使用精确父策略目标变化作事件替换归因；C3 的收益与压力参照为研究 Base。C5 可核下界为 655 + 68 + 18 + 5 = 746，历史总搜索族仍未聚合。C9 的现金、应收和 NAV 勾稽已复核，但完整财富分解为未验证。C10 的完整历史母池和裁决对称性为未验证；C6 谱系证据不完整，C7 没有前瞻配对。
- A/B 两路 V2 提案摘要与中央规范化摘要的同分选集存在偏差；中央封存的入围者和完整原账户保持权威，未替换入围或重复运行。A/B 共享父账户的重复成功运行均保留，输入、目标与逐账表相同，run 和 computation ID 各自保留。

## 可读交付

- [逐候选中文经济复盘](account-economic-review.md)：A/B/D 全部 V1/V2 原账复核摘要、Early/Recent V3 原账户，C Early/Recent/Continuous 五角色账户，以及 12 个连续锁定项的 C1–C10；C V1 采用 Root 归档复盘原件（SHA `ef08c852c6b3aa92fab9ea5cd7212244d3dd524bb93c784fbd5ab362240e640d`，11,248 bytes）。
- [网站投影引用](website-projection-ref.json)：四路锁定身份、V1 原账户身份、连续账户、精确父/Base、三执行情景、健康检查和证据缺口。
- `D:/quant-engineering/blind-oracle-r108-20261211/validation/continuous-diagnostics-final.json`：12 项原始诊断、诊断代码 SHA、共同 AER255 子区间以及完整缺口；SHA `f708d4b8d2039c5f2ecf09d16558799202a23ddd69aebaecebef925d3dea0ff8`。
- `D:/quant-engineering/blind-oracle-r108-20261211/validation/`：V1/V2、V3、Early/Recent 和连续账户的逐表复核、冻结目标及 closeout 审计输出。正式账户表仍以 CAS 回执中的 SHA 和角色为准。

## NAS 与仓库外恢复

`tools/research/blind-oracle-r108-20261211/archive_delivery.py` 将复核脚本、服务投影、报告、关键原账复核 JSON、目标冻结、V3 closeout 和 Root 的 C V1 交付引用冻结为 NAS 内容包，并在不同于源工作区的 D 盘目录恢复、逐成员 SHA/bytes 校验。回执保存在 `reports/blind-oracle-r108-20261211/validation/portable-readback-ref.json`；恢复清单、bundle SHA 和实际目录以该回执为准。包内保留账户/来源 CAS 引用，不复制或改写冻结金融源。

## 验收与未完成项

聚焦回归 25 passed；完整 `ops/verify_gate.ps1` 通过 docs 与 Python 门禁（136 passed），`git diff --check` 通过。NAS 包含 72 个成员、13,270,615 bytes；两次仓库外恢复的成员 SHA/bytes 全部通过。网站投影由后端 CAS 读取入口提供，未执行浏览器/生产最终 rollout。完整实盘同窗 C3、双压力、全历史 C5 聚合、前瞻 C7 与完整 C10 来源覆盖仍未观测；这些缺口不由等待、旧窗口或研究 Base 代替。
