# FIRE53-04 分红到账月份互补拾遗

每格从 100 万元空仓开始，2020 至 2026 年分别起账，另有一个跨年连续账户。2026 年截止 9 月 30 日。每格有候选、去月份奖励的同池现金实现差对照、同池历史实付股息率对照、反向现金实现差和真实部署 I9A3。除反向诊断仅做普通情景，其余各做普通、双费用、延后两会话、提款和双费用提款。共 168 本新账，服务通过实际订单、持仓、现金、公司行动、税务和净值检验每个角色。2024、2025 和连续三格另通过原账全部 630 次逐表比对及 48 组配对指标复算。五个其余年份是这项策略的首次独立资金账。

<!-- fire-live-cost-comparison -->

<!-- fire-historical-live-cost-comparison -->
## 历史账户执行成本复测

在 `engineering` 环境已验签并完成前后对账 3 / 3 个计划。各行累计净收益和最大回撤取普通无提款情景，提款金额取对应普通提款情景。佣金下限与法定费用按冻结口径处理。各对照、压力与延迟的结果见每行的账表对照。 [修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

| 策略 | 周期 | 累计净收益 原 → 新 | 最大回撤 原 → 新 | 显性费用 原 → 新（元） | 新滑点（元） | 已付提款 原 → 新（元） | 新运行与签名产物 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| FIRE53-04 | cash_start_2025 | +16.5020% → +16.3610% | 6.3146% → 6.3177% | 3423.78 → 3423.99 | 1451.91 | 40000.00 → 40000.00 | [`ac46bee44c6f427ba1cfd101120806d0`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE53-04-cash-start-2025.json>) · `e917d420e62d` |
| FIRE53-04 | cash_start_2024 | +18.4782% → +18.2340% | 9.2459% → 9.2752% | 3200.78 → 3197.47 | 1366.39 | 40000.00 → 40000.00 | [`fd40c8c51688447b88fc33a49840e120`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE53-04-cash-start-2024.json>) · `0cf10ea9ff37` |
| FIRE53-04 | continuous | +69.4382% → +68.4077% | 14.4895% → 14.5286% | 27954.06 → 27849.82 | 10222.84 | 286109.71 → 286109.71 | [`98977283e1c341d2bd4b06f0e92e4b8b`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE53-04-continuous.json>) · `1c817ded3351` |
<!-- /fire-historical-live-cost-comparison -->

## 实盘执行成本复测

在 `engineering` 环境已验签并完成前后对账 5 / 5 个计划。各行累计净收益和最大回撤取普通无提款情景，提款金额取对应普通提款情景。佣金下限与法定费用按冻结口径处理。各对照、压力与延迟的结果见每行的账表对照。 [修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

| 策略 | 周期 | 累计净收益 原 → 新 | 最大回撤 原 → 新 | 显性费用 原 → 新（元） | 新滑点（元） | 已付提款 原 → 新（元） | 新运行与签名产物 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| FIRE53-04 | cash_start_2020 | +10.1608% → +9.9825% | 7.1977% → 7.2305% | 4614.14 → 4611.60 | 1683.77 | 40000.00 → 40000.00 | [`c99949296f6b488187e0b9234d70fc42`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE53-04-cash-start-2020.json>) · `a7e56a796ef0` |
| FIRE53-04 | cash_start_2021 | +3.2856% → +3.0875% | 9.6258% → 9.6302% | 3328.63 → 3324.83 | 1260.90 | 40000.00 → 40000.00 | [`1fcffc02b66d490aa9dfac92f64eead8`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE53-04-cash-start-2021.json>) · `5de23bb45b7c` |
| FIRE53-04 | cash_start_2022 | -2.3934% → -2.5537% | 10.6391% → 10.6734% | 4447.10 → 4445.11 | 1630.80 | 40000.00 → 40000.00 | [`9505a885bc024eb2be2bd6dcee429164`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE53-04-cash-start-2022.json>) · `ce579c1ea65b` |
| FIRE53-04 | cash_start_2023 | -4.1033% → -4.2258% | 9.4004% → 9.4468% | 3214.37 → 3185.87 | 1279.22 | 40000.00 → 40000.00 | [`bde807451c1c44b785c902c59cd165b0`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE53-04-cash-start-2023.json>) · `075fca0c80c8` |
| FIRE53-04 | cash_start_2026 | -3.1555% → -3.2670% | 10.5362% → 10.5784% | 2546.11 → 2546.45 | 1114.67 | 30000.00 → 30000.00 | [`ecc3609b2c8e4ea59909146ac364fe16`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE53-04-cash-start-2026.json>) · `31c79cf1be29` |
<!-- /fire-live-cost-comparison -->

## 来源与交易

冻结代码按 2022-01-04 锚点每 60 个交易日形成，候选在同池现金实现差排序前 60 名中逐只选十股。现金实现差为经营现金流减去扣非利润，再除以总资产。行业最多两股，形成日前 365 日最近一次实际正额分红的月份若尚未覆盖，加 0.25 排序奖励。各股权重 5%，两只国债 ETF 权重为 35% 和 15%。股息率对照和候选保留原现金到账和送转股可用日规则。四个原选股角色各重新形成 28 组目标及回执，每组的列、顺序、类型和值均与冻结扩期原件一致。真实部署 I9A3 从相同原始银行、债券、黄金输入重新生成，14,263 行目标全部一致。[来源及校验摘要](<//FNOS/backtesting_archive/quant_research/tests/salvage-fire53-fsta08-20261129/fire53/source-attempt02/source-proof.json>)

例如 000036.SZ 在 2019-06-28 实付每登记股 0.60 元，2020-01-10 形成时将其记作六月付款。形成时可用的 2018 年报给出 28.08 亿元经营现金、7.78 亿元扣非利润、108.93 亿元总资产，现金实现差为 18.64%。该股选入 5% 权重。2020-01-13 签名账户按 4.24 元买入 11,700 股，记费用 50.60 元。供应商归档保留了使用当时的财报版本，市场首次看到每个值的版本仍未证实。[签名账户与交易证据](<//FNOS/backtesting_archive/quant_research/tests/salvage-fire53-fsta08-20261129/fire53/FIRE53-04-result.json>)

## 资金表现与提款压力

| 周期 | 会话 | 候选累计收益 | 去奖励对照 | 真实 I9A3 | 候选最大回撤 | 候选实付提款（元） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2020 | 243 | 10.16% | 9.21% | -0.96% | -7.20% | 40,000 |
| 2021 | 243 | 3.29% | 1.57% | -0.08% | -9.63% | 40,000 |
| 2022 | 242 | -2.39% | -2.36% | 4.69% | -10.64% | 40,000 |
| 2023 | 242 | -4.10% | -4.84% | 13.26% | -9.40% | 40,000 |
| 2024 | 242 | 18.48% | 18.81% | 27.68% | -9.25% | 40,000 |
| 2025 | 243 | 16.50% | 14.50% | 18.66% | -6.31% | 40,000 |
| 2026 | 181 | -3.16% | -6.91% | 3.61% | -10.54% | 30,000 |
| 连续 | 1,636 | 69.44% | 56.12% | 86.09% | -14.49% | 286,110 |

普通连续候选期末为 169.44 万元，去奖励对照为 156.12 万元，I9A3 为 186.09 万元。三者最大回撤幅度分别为 14.49%、15.96%、6.07%。候选在七个独立年度中有五年胜直接对照、两年胜 I9A3。候选普通连续实际交易费 27,954.06 元、股息税 4,660.22 元。

连续提款账户分别按同一实际月历支付，总额均为 286,109.71 元。期末净值加实付提款，候选为 152.85 万元，去奖励对照为 142.86 万元，I9A3 为 163.28 万元。候选正额到账 37 个月，对照 36 个月，税后到账覆盖提款分别为 20.59%、18.98%，I9A3 为 55.03%。以提款日开盘原现金加周末股息过账，减去 8 万元储备和当日应付提款计算补储备前缺口。候选有 3 个月合计缺 2,805.59 元、强卖 3 笔。去奖励对照有 1 个月缺 192.35 元、强卖 1 笔。I9A3 无缺口和强卖。双费提款强卖分别为 2、0、0 笔。三者全部付足提款，日末均无储备不足。七个独立年度的普通提款三者均无强卖，双费提款下仅候选在 2021 年有一笔补储备强卖。年度提款均付足。

这次连续账实际触发了补储备，月份奖励增加一月收现和部分覆盖，资金压力反而更高。换股也会改变持仓的价格贡献，因而全期财富差无法单独归于分红时间。八个周期的行情已暴露，继续保留该定义的描述性研究记录，现有结果不支持替代 I9A3。

## 工程签名与取回

运行环境为 Windows 本机 `engineering`，实例 `fire53-salvage`。八格从客户端开始首次提交到末格验签读回用时 **232.43 秒**，从首个提交回执计为 **230.61 秒**。其中资金回放累计 89.77 秒，独立核验累计 70.66 秒。包括候选、对照和部署 Base 的源头重建另用 **32.27 秒**，后续八格完整适用性检查另计。旧三格的结果记录有 93.19、124.22 和 227.72 秒的策略内部时钟。旧时钟与本次提交至验签的阶段边界不同，NAS 使用自然缓存，暂没有同口径十倍提速数据。[冻结安装与方案](<//FNOS/backtesting_archive/quant_research/tests/salvage-fire53-fsta08-20261129/fire53/release-freeze.json>)

| 周期 | 运行 ID | 签名产物 SHA-256 | 提交至读回（秒） |
| --- | --- | --- | ---: |
| 2020 | `e7b6ee6d56404e89bd037eebafb35ea1` | `eb852aea50e772e7888f5bd10d0586602184ae8c4353ed13590211958e7b69fe` | 25.03 |
| 2021 | `19890e0ae6854430b306e9916e765568` | `0e15330a0bf4e768d6481fa0a7da47d33c06c66ba3d5ec4b65e2d5d7b1e001c9` | 29.03 |
| 2022 | `d1d54960bbee4fdcb0345a28478cf308` | `0f6ae15a8cffce9733623c28f7d3c8ea685f71f1986775e705dac14216367315` | 24.65 |
| 2023 | `6c68dd4d27e141e8b47ea0c395f005b9` | `05e78b78d323742ea6c967d5446482cbae765615a8cf13d988cca0742380a646` | 34.22 |
| 2024 | `76f01b94478a4fb69260ff0dc67f11ad` | `ce14910be9e1a18e2686aaf97126409a7db133ae037a5113ff0503ad6c6ef125` | 23.17 |
| 2025 | `38e8052db142421c8b2719c0a81a8374` | `29cbe6e664a6e66fb312a61d2331888912b1c13e1a9f77b5eea130406b72cf88` | 25.97 |
| 2026 | `f0f604abf1a74896b0293cbb688b449d` | `4893a9d6de552c9d5a0da28b008253a4adccf158b15e46515605ad14f3922fd1` | 25.75 |
| 连续 | `c4c41ccc23a44c7e9c8e4124e6e01067` | `3febd1e9c8ecf263dfc845786cc6d3e7a5d97d919174af5fa2e8b16794565b6c` | 44.50 |

三格接替结果从原任务 `research-period-fire-20261009` 的当前 `result_ref` 读取。五个首次独立年度为 2020、2021、2022、2023 和 2026，从中央诊断任务 `research-fire53-salvage-20261129` 的 `FIRE53-04` 当前交付读取完整角色结果。另有 2022–2025 独立旧研究，作为原窗口观察保留。[八格中央交付](<//FNOS/backtesting_archive/quant_research/tests/salvage-fire53-fsta08-20261129/fire53/FIRE53-04-result.json>) · [独立客户端用法](../../ops/backtest_service/README.md)

```powershell
$env:QR_BACKTEST_INSTANCE = 'fire53-salvage'
./ops/backtest_service/client.ps1 plans --item FIRE53-04
./ops/backtest_service/client.ps1 verify e7b6ee6d56404e89bd037eebafb35ea1 research-fire53-salvage-20261129:FIRE53-04:cash_start_2020 714e27b03995570ccc5ea86de496f695621cb776595239e766ab6aaf4577b9aa
```

## 旧结果接替和退役

2024、2025 和连续三格的中央结果指针在同一预期版本上切换。删除前后均用普通当前结果读取器和当前代码的进程内 FastAPI 看板路由回读 63 个账户。候选与 I9A3 的 4,242 个净值数值均和签名账一致。既有 8788 看板进程仍载入旧版代码，验收通过的是当前代码的路由。[切换回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-fire53-fsta08-20261129/fire53/adoption-applied.json>) · [退役后当前结果和看板读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-fire53-fsta08-20261129/fire53/current-after-retirement.json>)

| 退役旧文件 | 件数 | 逻辑字节 |
| --- | ---: | ---: |
| 旧结果 JSON | 3 | 954,242 |
| 账户清单和逐表散件 | 693 | 27,861,144 |
| 旧经济复盘副本 | 3 | 23,682,790 |
| 合计 | 699 | 52,498,176 |

526 个不同的冻结原件在删除前已存入中央内容库，本次无需再写入原件副本。删除后用安装版本从原 SHA 恢复了三格的合同、63 份账户输入和原账清单。共享卷 SMB 可用空间从 981,154,160,640 变为 981,153,427,456 字节，观测减少 733,184 字节，含同期其他写入。52.50 MB 是删除的逻辑空间。[逐件删除与卷观测](<//FNOS/backtesting_archive/quant_research/tests/salvage-fire53-fsta08-20261129/fire53/retirement-applied.json>) · [原 SHA 恢复验证](<//FNOS/backtesting_archive/quant_research/tests/salvage-fire53-fsta08-20261129/fire53/retained-original-archive-readback.json>)

来源脚本的公共函数名、后台启动路径和看板读取器导入位置均留有初次失败记录。后台收集进程缺少 PowerShell 搜索路径后，用普通客户端续接同一冻结清单。八格资金作业全部成功，复用旧资金账户为零。结案后核对了独立年度的双费提款，补明 2021 年候选强卖一笔。中央结案保留当时的报告版本。[中央结案与计时](<//FNOS/backtesting_archive/quant_research/tests/salvage-fire53-fsta08-20261129/fire53/fire53-closeout.json>)
