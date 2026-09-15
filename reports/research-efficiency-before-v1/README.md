# 研究效率优化前基线

本报告记录提交 `b34c8cfce5478ebe4225ae90af0b0e13d280872e` 的一次固定 AER 工程任务。它不是新的研究试验，不改变既有研究结论、样本标签、确认状态或部署状态，也没有写入 lane 事件。

## 固定任务

- 输入目录：`D:/git/quant-research/artifacts/aer-historical-cohorts-preparation-v1`
- artifact 根目录：`D:/git/quant-research/artifacts`
- 冻结对象：真实 AER Base、A196-02 和 A205-01。
- cohort：全历史、2024 年现金起账、2025 年现金起账。
- 情景：正常费用/延迟、4 倍费用、额外一交易日延迟。
- 工作量：2 个机制 × 2 个角色 × 3 个 cohort × 3 个情景，共 36 个账户、18 个配对结果；单线程串行。
- 输入恢复：21 个引用文件、1 个 539 文件的快照，共 192,722,493 bytes；冷进程和热进程分别重新校验。
- 公共驱动 SHA-256：`cf7dc0a5bc20c7d1fc31721c3c88c1f8cd2164efebce5d43a5dd85082c3ea953`。
- 公共协议文件 SHA-256：`5fe45fc91f6e82aa47996942c697f487aaaabf3790a4ae294e05b7ca1d46c418`；canonical content SHA-256：`dead4e950d8ce8e81ac97040769220a02521d5c34ad7cee56bf0367a02b64752`。

经济 provider 及其声明依赖按原始 SHA 地址加载。公共 `continuity.execution`、账户 runner、storage、evaluation、审计、报告及归档来自受测 checkout。before 实际公共模块 SHA-256 为：

| 模块 | SHA-256 |
|---|---|
| `quant_research.continuity.execution` | `9e59fce69aaa3ea25319d070a251a6a5e17d1a3f6cb02dd4f3ea3e5aa559be9e` |
| `quant_research.runner` | `c800aa33a8c10f4b8a5ee24aed08ebd88551df92ee4f78d8199cb7cf0b98a1ec` |
| `quant_research.adapters.storage` | `fb754a72ec2ce0d2e4906b9e8ea6f846359b2ebd2c60a3751a396eb58c485d7f` |
| `quant_research.core.evaluation` | `d250017611936f83b5be2a2a9f2bb715738f616517d6dd77feb51f6df99c685e` |

## 可比较的成功阶段

before-005 的 36 个冷账户和两个强制审计阶段均已完成；进程随后在可选内存观测器处失败。恢复流程重新核验原日志、36 个账户身份、当前审计和 252 张参考表后接受该冷阶段，没有再次计算账户。热阶段在独立新进程和空目标 RunStore 中运行。

| 阶段 | wall 秒 | CPU 秒 | 结果 |
|---|---:|---:|---|
| cold 输入恢复/哈希验证 | 0.526 | 0.156 | 21 refs、1 snapshot、192,722,493 bytes |
| cold signal prepare | 5.892 | 2.234 | 2 specs、4 roles |
| cold account execution | 85.994 | 12.516 | 36 computed、0 reused |
| cold audit/readback/reference | 25.053 | 1.797 | 36 accounts、252 tables |
| warm 输入恢复/哈希验证 | 0.554 | 0.141 | 与 cold 同输入 |
| warm signal prepare | 5.806 | 1.656 | 2 specs、4 roles |
| warm account execution | 29.586 | 3.984 | 0 computed、36 shared reuse |
| warm audit/readback/reference | 25.013 | 2.781 | 36 accounts、252 tables |
| 报告 | 1.709 | 0.234 | 36 accounts、18 comparisons |
| 主证据 NAS freeze | 76.020 | 0.297 | 593 files、37,003,019 bytes（本地统计含 bundle receipt） |
| 主证据 NAS restore/readback | 35.688 | 3.594 | 593 files、36,811,287 bytes |
| 主 operational review | 0.134 | 0.000 | 写入并回读通过 |

冷阶段四项有效工作合计 117.465 秒；其外层 worker 到可选观测器失败共 118.298 秒。热阶段四项合计 60.959 秒，外层 worker 共 61.814 秒。由于 cold 和 warm/报告/归档通过恢复连接，before 没有一个可与 after 严格对比的完整端到端运行时间；后续速度比较应使用上述同范围阶段。恢复编排本身为 206.630 秒，其中另含 30.754 秒的冷输入、准备和全量审计复核。

原冷进程的峰值内存未知，不能用后续进程代替。热进程的 Windows 进程生命周期峰值 working set 为 352,215,040 bytes；这是单次观测，不是分布统计。

## 正确性

- cold：36 个首次计算，36 个 replay completion，0 个复用。
- warm：0 个首次计算，0 个 replay completion，36 个 shared-cache 复用。
- cold 和 warm 各自重新运行当前审计，并各核对 252 张表。
- 历史账户地址与当前 runtime 账户地址不同。每侧 `item_id` 先被验证为其自身 manifest/account ID；仅映射这个派生身份列后，金额、持仓、费用、日期、净值等其余值、dtype 和索引全部 `check_exact`。每阶段验证并映射 144 个身份列，经济字段差异为 0。
- cold 与 warm 的表无需身份映射，直接完全一致。
- 36 个账户生成 18 个配对结果；这些是已暴露历史诊断，不产生晋级或部署含义。

## 五次尝试与干预成本

| 尝试 | 新算账户 | 失败阶段 | cold worker 秒 | 原因 |
|---|---:|---|---:|---|
| before-001 | 0 | input restore | 0.554 | 手工转录的 snapshot manifest SHA 有两个相邻字符错误 |
| before-002 | 0 | signal prepare | 1.616 | 冻结 A196-02 依赖被校验，但包名导入错误绑定到 checkout 中后来加入预检的 `aer_actual` |
| before-003 | 36 | account execution 尾部 | 94.039 | 外部只读进度检查与 `accounts.json` 原子替换重叠，Windows 返回 WinError 5 |
| before-004 | 36 | reference audit | 94.144 | 最初要求历史与当前地址列字面相等；全量诊断证明唯一差异是各自合法的 `item_id` |
| before-005 | 36 | 必需审计完成后的可选观测器 | 118.298 | `GetCurrentProcess` 未声明原生 HANDLE 返回类型，导致内存 API 失败 |

五次尝试共新算 108 个账户。最终采用 before-005 的 36 个冷账户；此前 72 个账户是失败排查或诊断成本。第三次因本代理读取活动文件而产生的 36 个重复计算明确计入干预浪费。第四次的 36 个账户用于完成 252 表身份差异诊断，但不作为最终冷阶段。

任务开始至首次尝试前 613.299 秒；首次尝试至最终采用的冷阶段开始 964.879 秒；最终采用的冷阶段开始前累计 1,578.179 秒。完整代理生命周期为 2,332.504 秒，包含协议/驱动建设、失败、排查、等待、协调和恢复，不能归因于旧系统运行性能，也不能与 after 的一次完整新跑直接计算提速比。

## 证据与归档

- 主结果：`artifacts/research-efficiency-before-v1/attempts/before-005/evidence/result.json`，SHA-256 `53bee1d172cd286e627bcb6a016afe00de054fb88797a1a8ec867e4d6c17e9f0`。
- cold 阶段日志：`artifacts/research-efficiency-before-v1/attempts/before-005/evidence/cold/phase-timing.jsonl`，SHA-256 `b942ca4926192a8cfc44cad1871b646dd0cbd6cf365b3fc7f7ae1bd43655bf3a`。
- warm 阶段日志：`artifacts/research-efficiency-before-v1/attempts/before-005/evidence/warm/phase-timing.jsonl`，SHA-256 `bc7d18e3e226a77c3b6a253160b24120d9e14c5076e2b7302799163a5ec90257`。
- 恢复阶段日志：`artifacts/research-efficiency-before-v1/attempts/before-005/evidence/recovery/phase-timing.jsonl`，SHA-256 `277a0be16cc2c7ebed8d942f6b3f45350daf9230c8ab877fbe0cf8f0a05ff481`。
- 报告/归档编排日志：`artifacts/research-efficiency-before-v1/attempts/before-005/recovery-orchestration-timing.jsonl`，SHA-256 `efadf0cfcc843283cd6ae6819f2d980df3f98cfcc2ad2d942484559493e47289`。
- 主证据 NAS bundle：`960cae6c8f39bdbdf556a047f58d4135d3520b622002afad71f6e3981704b4d6`；完整 restore/hash readback 通过。
- 主 `operational_review`：`cross_lane/efficiency-before-20260916`，revision `f80b29d162efb8936a0244b72889581b9834074f243cd20948ae593b3ef542a0`，写入后回读相等。
- 五次尝试轻量总览 NAS bundle：`017050f4e793343ce69ffa791b2d0576bb70662c6be45ad0b8546a002747770f`；只含协议、驱动、计时、失败、账户索引和哈希，不重复打包账户表；完整 restore/hash readback 通过。
- 尝试总览 `operational_review`：`cross_lane/efficiency-before-20260916-attempts`，revision `7bf6addd5ca0a0abadac23c83d094128d618f5f8a6bb05eca8d138a2fe91fb44`，写入后回读相等。

本次只有一个 before 和一个 warm 观测，不报告 P95、吞吐分布或一般化速度承诺。
