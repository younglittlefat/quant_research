# R108 C · V1 账户交接

**锁定 C02、C03、C04，顺序为普通净 CAGR 降序。** C02、C03 共用离散度分位 <0.75，选强分别为 N15、N16。C04 为 N16 × 波动率分位 <0.75。C05、C01 排第四、第五。三项入围者留给 O1 按原方案复核。C3 的 Early、Recent 和连续账户新结果读取次数均为零。[逐候选经济复盘](v1-review.md) · [锁定原件](v1-lock-ref.json)

## 交付范围

源为主树 `0895ee8285e39136515b2d47dd86910d27dda31a` 已接受的预收益冻结 `b9c3f30a370331c5b2861ffddaad8fd0b44aeae163f45cf090a0246cdb437b6f`，沿用原 12 项源码身份。工程 Rust 实例为本机默认四线安装，端口 52525，构建 `3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039`。五个新计划的全部原始账号输入、原生形成订单与 formation 表在首次账户提交前冻结。服务的真实 verify 回执返回 formation_authenticated=true，范围为 engineering。

首次登记 C01 的服务返回摘要含定义 SHA、修订及账号轴；准备器误在摘要上读取 execution 字段，未提交作业即退出。修正后使用同一试验与定义，从安装的 PlanRegistry 读取完整已登记计划，对回逐格输入。C01 复用了原计划。最初准备器源码原件为 `ff3fd78ad9f3ba1697477659851e456cedbb63aaf9a827cbed1813bd08e8b2b6`，15,874 字节，已进同一 CAS。原 source.json 身份不变，实际完成准备的源码另绑定于 plans.json.executed_code，最终执行和复核程序的原件均在 pre-return-code.json。没有退款、补选或重复提交账户。

|新运行所含组合|服务 run_id|新增格|服务角色|
|---|---|---:|---|
|C01|`0c3066fc365040158f71aba204165cd0`|6|candidate 为 C01，b_only 为 P00 × 离散度下降|
|C02|`dc34b0f610104466baab45c5205d2317`|6|candidate 为 C02，b_only 为 P00 × 离散度 <0.75|
|C03|`1ec0e53991814afc873023fe203b028b`|3|candidate 为 C03，B-only 复用 C02 对应原格|
|C04|`2321e2955646470487415358283f49d1`|6|candidate 为 C04，b_only 为 P00 × 波动率 <0.75|
|C05|`07c744a18de64aeba6f12b9281e611bc`|3|candidate 为 C05，B-only 复用 C04 对应原格|

另从五个 R107 V1 成功运行复用 15 格。P00、N15、N16、N08 各自在自己的原运行中使用 candidate 的三种情景。真实 Base 的三情景取自 R107-C corr-050 的 base 角色运行 `9d478555ca9a42eabc22edaacb4fa0d1`。均按完整工程回执核验，随后逐格对齐策略网格、目标矩阵、形成日、行情/交易资格/公司行动、开盘时钟、费用、现金、证券代码顺序及交易日历。C 路全批共 13 条目标流、39 个互异的 computation_id。经济复盘显示 75 个角色×情景格，含共享控制。

C5 在已核下界 655 之上新增五个白盒候选收益查询，单列 C 路得到 660 下界。另有三种新的 B-only 行为、九个控制情景账户及 15 个复用原格。逐定义/控制行为和逐回执索引保留供 DSR/PBO/SPA，A/B/D 的真实查询仍由 Root 汇总。没有把 39 格计成 39 个新候选。

## 机器原件

全部回读摘要由同目录 v1-delivery-ref.json 给出。其 handoff SHA 对应 v1/handoff.json。该原件内含已锁定 A 和 B 的完整历史规格与摘要、P00 和 Base 身份、入围者的 15 格标识、全五名排序、输入来源与下一阶段窗口。v1/account-index.json 对每个唯一格列出真实 role、cohort、scenario、plan/revision、run、artifact、computation_id、目标及形成表、服务实际输入和订单 SHA/bytes、逐账表 SHA/bytes。原金融大表和 24 个新账户输入直接沿已有 NAS CAS 保存。

v1/timing.json 记录接受执行任务、登记 5 个计划、逐运行入队/开始/核账/成功、逐组合复盘及锁定的时间戳和队列/机器阶段。未逐项观测的前期读取、首轮准备耗时保留未知。v1/counterexamples.json 记录用真实输入捕获的三种错账：把 R107 k+1 neighbor 当 P00、双成本少计佣金、在稠密权重不变时删除一个应清仓的形成日。新账户失败数为零。

## 恢复、复核与继续路径

从包含本次源码的仓库根目录运行，使用既有 MySQL/NAS 环境。首次验证使用独立 D 盘目录。

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path + ';' + (Get-Location).Path
$env:TEMP = $env:TMP = $env:TMPDIR = 'D:/agent-data/tmp'
$py = 'D:/miniconda3/envs/backtesting/python.exe'
$tool = 'tools/research/blind-oracle-r108-20261211/handoff_combination_v1.py'
$dest = 'D:/quant-engineering/blind-oracle-r108-20261211/combination/operator-readback'
& $py -B $tool restore --destination $dest
& $py -B $tool verify-restored --destination $dest
```

restore 以 SHA/bytes 校验清单及每个成员。verify-restored 在该副本上重新验签原运行、读取真实账表、核对 39 格经济账户和五项复盘，只写副本的复核记录。原 [账户程序](../../../tools/research/blind-oracle-r108-20261211/combination_v1.py) 以冻结的计划身份幂等登记、用同一提交键提交和恢复；优先查询目录内 job.json 中的原 run_id。已成功账户均可直接 verify。[经济复核程序](../../../tools/research/blind-oracle-r108-20261211/review_combination_v1.py)

O1 在 Root 接受后只使用上述三项定义。Early 和 Recent 各自沿原窗口形成时钟、普通费用和独立 50,000 元现金账户，比较 AB/P/A/B/Base。2020 起连续账户沿 2018 信号锚点、10 日期与三种情景，现金和持仓从独立账户的实际开盘账起算。给市场门控传完整日频序列，再在原选强的形成日上写入权重或空目标；D↓ 的前值指上一交易日。后续窗需要该窗真实 market_ref、形成日、输入和账户回执，V1 的目标与账表只用于核对合约及相同前缀。入围顺序和本次阶段结束条件至此固定。
