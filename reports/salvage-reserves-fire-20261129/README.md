# FIRE 候补历史拾遗

本次核查历史清单中的 16 个银行现金流候补。各格沿用 100 万元空仓起账、真实部署 I9A3、原必要对照、整股及板手、股息税和实际月提款。周期为 2020 至 2026 各年独立账户及一个连续账户，2026 年截至 9 月 30 日。普通、双费、延后两个交易会话、提款、双费提款沿原角色矩阵运行，反向诊断保留原普通情景。

信号先由冻结代码和数据重新形成，再与扩期归档逐列逐行比对。实际资金账户由本机独立 `engineering` 服务生成并签发。首次独立年度与已有原结果的逐表复测分列。供应商财报仍为留存版本，首次市场发布的精确值版本待证。所有周期均保留其历史曝光状态。[中心原周期清单](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/central-cells.json>) · [服务入口](../../ops/backtest_service/README.md)

本机服务实例为 `fire-reserves`。当前安装归档包含 128 个标准格、整数换股情景及账表等价的旧合同，共 143 个计划。正式取数从中央原任务各格的当前 `result_ref` 进入，签名服务通过运行 ID 核验证据。独立重建以执行时源码和归档数据复算全部 16 个定义的逐角色信号，并从生产归档逐件回读。[安装归档及摘要](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/release-evidence/fire-reserves-07-143-plans.freeze.log>) · [形成材料归档](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/fire-reserve-source-reproduction-closure.json>)

16 项共完成 128 个标准格，其中 70 格精确复测原合同，54 格首次独立起账，4 格在缺原冻结材料的同窗独立签发。另验签 15 个既有替代比较或整数换股情景。73 个旧比较已切换并由正式查询和观察台默认读回，31 个依原窗口、经济身份或证据限制保留。已删除 11,614 个有归档恢复对象的独占旧散件，共 403,988,922 逻辑字节。[中央交付和删除汇总](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/fire-reserve-rollup-final.json>) · [104 个旧比较的最终读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/official-fire-comparison-census-final.json>)

143 个工程回执覆盖 3,363 个逻辑角色和 3,179 本实际新算账户。客户端提交到独立读回累计 111.13 分钟，单格中位 45.07 秒，独立读回中位 2.83 秒。阶段签名的资金回放累计 45.29 分钟，为本轮最大机器阶段。研究现有窗口已曝光，所有候选保留来源、风险、家庭现金或权益限制，未授予正式策略替代资格。[逐运行签名计时与工作量](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/fire-reserve-signed-timing-final.json>)

<!-- fire-live-cost-comparison -->
## 实盘执行成本复测

在 `engineering` 环境已验签并完成前后对账 66 / 66 个计划。各行累计净收益和最大回撤取普通无提款情景，提款金额取对应普通提款情景。佣金下限与法定费用按冻结口径处理。各对照、压力与延迟的结果见每行的账表对照。 [修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

| 策略 | 周期 | 累计净收益 原 → 新 | 最大回撤 原 → 新 | 显性费用 原 → 新（元） | 新滑点（元） | 已付提款 原 → 新（元） | 新运行与签名产物 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| FIRE-R8-01（ceil） | cash_start_2025 | +35.4341% → +35.2620% | 8.3229% → 8.3626% | 4579.92 → 4579.90 | 1914.90 | 40000.00 → 40000.00 | [`bbb298bbb41f4c98ab08ed88a22ab5bc`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE-R8-01-cash-start-2025-share-exchange-ceil.json>) · `23b91f53b151` |
| FIRE-R8-01（floor） | cash_start_2025 | +35.4306% → +35.2585% | 8.3229% → 8.3626% | 4579.86 → 4579.85 | 1914.88 | 40000.00 → 40000.00 | [`457a191996a9481fbd91953ad694d302`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE-R8-01-cash-start-2025-share-exchange-floor.json>) · `a228f9de4362` |
| FIRE-R8-01（ceil） | continuous | +22.1330% → +21.5902% | 43.1316% → 43.2120% | 28049.11 → 28022.50 | 10267.16 | 286109.71 → 286109.71 | [`c73e28ef1a494a2fb0afd9dd66169e38`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE-R8-01-continuous-share-exchange-ceil.json>) · `0becf3b2ea03` |
| FIRE-R8-01（floor） | continuous | +22.1261% → +21.5867% | 43.1316% → 43.2120% | 28048.68 → 28022.45 | 10267.14 | 286109.71 → 286109.71 | [`fa61a236898c4580817941c0ffe953d9`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE-R8-01-continuous-share-exchange-floor.json>) · `a5d04cbc4969` |
| FIRE49-02 | cash_start_2020 | -1.7213% → -1.8763% | 18.5725% → 18.6428% | 5087.20 → 5081.24 | 1849.51 | 40000.00 → 40000.00 | [`ce6985dada374d578a8cd6adcc5195cd`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE49-02-cash-start-2020.json>) · `1029d383d91c` |
| FIRE49-02 | cash_start_2021 | -4.1425% → -4.4146% | 9.6806% → 9.8538% | 4442.91 → 4445.63 | 1631.62 | 40000.00 → 40000.00 | [`e7f77e7933394b7f8b43149ad9cac321`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE49-02-cash-start-2021.json>) · `504b1b39ffba` |
| FIRE49-02 | cash_start_2022 | -12.4612% → -12.6462% | 20.5521% → 20.6011% | 4639.67 → 4664.51 | 1716.60 | 40000.00 → 40000.00 | [`1b55311cf89d484e9f44b8585d53c3f4`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE49-02-cash-start-2022.json>) · `4df2a01cce84` |
| FIRE49-02 | cash_start_2023 | -6.4288% → -6.6074% | 11.9479% → 11.9972% | 3636.21 → 3625.85 | 1442.97 | 40000.00 → 40000.00 | [`93c70d79a0284f2f85d2a25b3f7a84c2`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE49-02-cash-start-2023.json>) · `0c70fce6cd81` |
| FIRE54-01 | cash_start_2020 | +2.3750% → +2.2200% | 8.0016% → 7.9738% | 3820.42 → 3817.00 | 1428.87 | 40000.00 → 40000.00 | [`b1f77d6301bc43588ef66b2f8d71681c`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE54-01-cash-start-2020.json>) · `4f845029f131` |
| FIRE54-01 | cash_start_2021 | +5.6562% → +5.5215% | 9.9549% → 9.9918% | 3581.12 → 3581.19 | 1346.16 | 40000.00 → 40000.00 | [`10b16fd7e5af44d08da82067e596693a`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE54-01-cash-start-2021.json>) · `f73acff8a4dd` |
| FIRE54-01 | cash_start_2022 | -2.8565% → -3.0492% | 12.1042% → 12.1528% | 4997.33 → 4997.07 | 1819.89 | 40000.00 → 40000.00 | [`60c8dadd5ff64c249074f8fc657917d2`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE54-01-cash-start-2022.json>) · `aa0683d79625` |
| FIRE54-01 | cash_start_2023 | -4.0761% → -4.1776% | 9.7158% → 9.7479% | 3057.28 → 3026.51 | 1213.22 | 40000.00 → 40000.00 | [`8a4ded6e442748f99bcff7ea9a97040a`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE54-01-cash-start-2023.json>) · `67224dfa86d3` |
| FIRE54-01 | cash_start_2026 | -1.0692% → -1.1827% | 10.5525% → 10.5951% | 2609.72 → 2610.05 | 1134.22 | 30000.00 → 30000.00 | [`2693fbd8ca8d4423a9f685b585ede4e7`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE54-01-cash-start-2026.json>) · `f63b45c631ee` |
| FIRE58-01 | cash_start_2020 | +4.4203% → +4.2878% | 10.7826% → 10.7897% | 4759.56 → 4751.14 | 1734.06 | 40000.00 → 40000.00 | [`bd723196fbad4e76b12cddb71a864049`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE58-01-cash-start-2020.json>) · `d451f8c6a3a8` |
| FIRE58-01 | cash_start_2021 | +2.0517% → +1.9093% | 7.3882% → 7.4602% | 3809.05 → 3809.10 | 1424.57 | 40000.00 → 40000.00 | [`f4e4fcb19e934d18bcf145d56b4a6a09`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE58-01-cash-start-2021.json>) · `4fa164b528aa` |
| FIRE58-01 | cash_start_2022 | +2.1814% → +1.9684% | 13.9114% → 13.9919% | 5728.60 → 5728.05 | 2051.29 | 40000.00 → 40000.00 | [`6077aa7c139b420cb72385059ae700c0`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE58-01-cash-start-2022.json>) · `03e9931f23a3` |
| FIRE58-01 | cash_start_2023 | +0.4360% → +0.2520% | 5.3349% → 5.4023% | 4172.53 → 4146.52 | 1655.19 | 40000.00 → 40000.00 | [`01f3d948fbc04412b3640c26dd76ad80`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE58-01-cash-start-2023.json>) · `5b8a3e29266f` |
| FIRE58-01 | cash_start_2026 | -4.5692% → -4.6998% | 13.3686% → 13.4154% | 2944.91 → 2959.34 | 1279.94 | 30000.00 → 30000.00 | [`cb0744a4248b46b1aaa5a5016d2eb746`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE58-01-cash-start-2026.json>) · `c959265efbb7` |
| FIRE65-02 | cash_start_2020 | -2.3091% → -2.4035% | 6.9205% → 6.9409% | 2646.53 → 2647.11 | 1045.24 | 40000.00 → 40000.00 | [`6812430c2cd241de96716a95061d19fe`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE65-02-cash-start-2020.json>) · `82ec02ef0e64` |
| FIRE65-02 | cash_start_2021 | +2.6364% → +2.5302% | 7.1611% → 7.1856% | 2642.65 → 2640.81 | 1038.63 | 40000.00 → 40000.00 | [`5e72184019e048f5b9d077490cc54a68`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE65-02-cash-start-2021.json>) · `e4e88bc48749` |
| FIRE65-02 | cash_start_2022 | +3.3967% → +3.2442% | 6.1716% → 6.1741% | 3931.75 → 3927.03 | 1465.70 | 40000.00 → 40000.00 | [`d328bc5826e5477492c26f5c51ff64bc`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE65-02-cash-start-2022.json>) · `45108e81900c` |
| FIRE65-02 | cash_start_2023 | -2.4636% → -2.5022% | 7.3702% → 7.3135% | 2120.33 → 2101.12 | 911.06 | 40000.00 → 40000.00 | [`c1a63a427e6a4be5a4e5244141ec7b85`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE65-02-cash-start-2023.json>) · `a54fb62bd2be` |
| FIRE66-01 | cash_start_2020 | +1.9492% → +1.7547% | 6.5464% → 6.5496% | 5347.56 → 5341.52 | 1933.24 | 40000.00 → 40000.00 | [`b73ab626e2794824bb7e71079461dd09`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE66-01-cash-start-2020.json>) · `8d543c9ffd29` |
| FIRE66-01 | cash_start_2021 | +17.3396% → +17.0908% | 5.8057% → 5.8480% | 5434.47 → 5431.01 | 1991.46 | 40000.00 → 40000.00 | [`49c05c50198644728fcc4b2e7af86d03`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE66-01-cash-start-2021.json>) · `659fe4fb26be` |
| FIRE66-01 | cash_start_2022 | +2.2723% → +2.0327% | 5.5797% → 5.5818% | 5838.04 → 5820.81 | 2110.50 | 40000.00 → 40000.00 | [`de4cdbf120554ef3a502c0d8a64f7b68`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE66-01-cash-start-2022.json>) · `efdc66b2bfa8` |
| FIRE66-01 | cash_start_2023 | +5.4218% → +5.2072% | 5.7158% → 5.7280% | 4820.10 → 4819.35 | 1921.59 | 40000.00 → 40000.00 | [`2ded12619acc4103941c1e512edffcef`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE66-01-cash-start-2023.json>) · `0fc776be4ac3` |
| FIRE66-01 | cash_start_2026 | -1.5715% → -1.7259% | 6.8270% → 6.8749% | 3378.08 → 3375.81 | 1445.71 | 30000.00 → 30000.00 | [`2d0a14030e1d41eaaaa46e2e38cd9e8c`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE66-01-cash-start-2026.json>) · `0a92fff273ff` |
| FIRE68-01 | cash_start_2020 | +1.8266% → +1.6312% | 6.5464% → 6.5496% | 5368.34 → 5362.29 | 1942.63 | 40000.00 → 40000.00 | [`fd36dc7e6cf44f2e913c7fda3c95fa3c`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE68-01-cash-start-2020.json>) · `e69d06175c93` |
| FIRE68-01 | cash_start_2021 | +17.4759% → +17.1671% | 6.3712% → 6.4381% | 5567.16 → 5560.14 | 2004.65 | 40000.00 → 40000.00 | [`fba32729dad24853bf20e8f4acb40054`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE68-01-cash-start-2021.json>) · `095193fff415` |
| FIRE68-01 | cash_start_2022 | +1.4837% → +1.2634% | 7.0853% → 7.0882% | 6221.43 → 6218.92 | 2227.82 | 40000.00 → 40000.00 | [`cf34e3787fd84459abafa8da4995d778`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE68-01-cash-start-2022.json>) · `eb4c88c5d3c0` |
| FIRE68-01 | cash_start_2023 | +3.8213% → +3.5991% | 5.7158% → 5.7280% | 5049.75 → 5049.97 | 2011.57 | 40000.00 → 40000.00 | [`9e23cc31997e4675a084e1282fefe1de`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE68-01-cash-start-2023.json>) · `cd8389cc459b` |
| FIRE69-02 | cash_start_2020 | +1.7175% → +1.6151% | 10.8912% → 10.8833% | 5269.99 → 5266.92 | 1913.38 | 40000.00 → 40000.00 | [`20335f8d40ae4fe68ad9f29a9596142a`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-02-cash-start-2020.json>) · `ce1fa0076681` |
| FIRE69-02 | cash_start_2021 | +14.1271% → +13.9792% | 8.3324% → 8.3472% | 4880.30 → 4879.87 | 1770.89 | 40000.00 → 40000.00 | [`402662eafba34923bedecb5b1af58f54`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-02-cash-start-2021.json>) · `18439c2b78ef` |
| FIRE69-02 | cash_start_2022 | -6.0269% → -6.1851% | 13.9862% → 14.0341% | 4980.40 → 4980.21 | 1826.26 | 40000.00 → 40000.00 | [`fc58d952932345b48e5f201ec563fbd5`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-02-cash-start-2022.json>) · `27f91cbd221a` |
| FIRE69-02 | cash_start_2023 | +1.9423% → +1.7571% | 7.0597% → 7.1040% | 4088.89 → 4089.21 | 1640.73 | 40000.00 → 40000.00 | [`52f576b076b84c87a902ddc6373b08db`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-02-cash-start-2023.json>) · `1ce73563b29c` |
| FIRE69-02 | cash_start_2025 | +9.4499% → +9.2720% | 5.8141% → 5.8169% | 4002.36 → 3986.76 | 1682.64 | 40000.00 → 40000.00 | [`5820db7efd2c417ba6803b20331c5d9f`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-02-cash-start-2025.json>) · `4b44c35ff655` |
| FIRE69-02 | cash_start_2026 | +3.6994% → +3.5606% | 4.7917% → 4.8389% | 3253.33 → 3253.59 | 1388.19 | 30000.00 → 30000.00 | [`a95495ecbfcc47719f9c4944fff376d9`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-02-cash-start-2026.json>) · `b7eadbc9cfd1` |
| FIRE69-03 | cash_start_2020 | +5.2030% → +4.9182% | 9.5350% → 9.5160% | 4088.16 → 4069.74 | 1520.56 | 40000.00 → 40000.00 | [`87095a07bcd3455b943821144e293ef8`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-03-cash-start-2020.json>) · `898d41e58c5d` |
| FIRE69-03 | cash_start_2021 | +9.1347% → +8.9370% | 8.8640% → 8.9052% | 4861.10 → 4855.40 | 1764.46 | 40000.00 → 40000.00 | [`1439bb4147664db0b19587f59e14a58c`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-03-cash-start-2021.json>) · `1ea77866378d` |
| FIRE69-03 | cash_start_2022 | +5.1595% → +4.9130% | 7.8351% → 7.8898% | 7072.04 → 7067.83 | 2515.18 | 40000.00 → 40000.00 | [`96894ca7facd4b63ae94842c49a18a39`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-03-cash-start-2022.json>) · `6fd04263c704` |
| FIRE69-03 | cash_start_2023 | -8.0110% → -8.1962% | 10.5069% → 10.6095% | 4287.61 → 4260.16 | 1726.94 | 40000.00 → 40000.00 | [`3b75ae637ce04fe09777f100685d7010`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-03-cash-start-2023.json>) · `b775448e0557` |
| FIRE69-03 | cash_start_2025 | +18.9771% → +18.7775% | 6.4161% → 6.4649% | 4973.51 → 4954.72 | 2066.98 | 40000.00 → 40000.00 | [`b292190bc13b432993e0544de16bfc1f`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-03-cash-start-2025.json>) · `b587eeb7b67a` |
| FIRE69-03 | cash_start_2026 | -10.3322% → -10.4635% | 16.0223% → 16.0806% | 3059.27 → 3056.79 | 1321.11 | 30000.00 → 30000.00 | [`05b2ac08e22c4fdfaa2a0afe3d187dd6`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE69-03-cash-start-2026.json>) · `0d492f1db92d` |
| FIRE70-03 | cash_start_2020 | -6.5731% → -6.7182% | 13.2044% → 13.3002% | 3869.35 → 3869.39 | 1450.89 | 40000.00 → 40000.00 | [`c5edc60ed3894ef3bdffde55ba4dbd69`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE70-03-cash-start-2020.json>) · `416b6050649a` |
| FIRE70-03 | cash_start_2021 | +27.7760% → +27.5758% | 7.7404% → 7.8000% | 4497.73 → 4496.30 | 1644.89 | 40000.00 → 40000.00 | [`158d1c4f4797400db3c3737104ade96c`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE70-03-cash-start-2021.json>) · `13788b4e533c` |
| FIRE70-03 | cash_start_2022 | -4.0781% → -4.2161% | 17.0486% → 17.0611% | 5585.44 → 5564.03 | 2006.90 | 40000.00 → 40000.00 | [`0c2fb5aba3cc44ce9c979c6b9afcc357`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE70-03-cash-start-2022.json>) · `7fb8cdd7a251` |
| FIRE70-03 | cash_start_2023 | -5.0097% → -5.2160% | 10.5567% → 10.6143% | 4723.90 → 4697.83 | 1878.50 | 40000.00 → 40000.00 | [`09a4f5eacc2e4371b4d3dad72af70c2f`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE70-03-cash-start-2023.json>) · `1930d246d0bb` |
| FIRE70-05 | cash_start_2020 | -6.5731% → -6.7182% | 13.2044% → 13.3002% | 3869.35 → 3869.39 | 1450.89 | 40000.00 → 40000.00 | [`807ab6ab25bf4b89bff109100b109bcd`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE70-05-cash-start-2020.json>) · `6ccccd0e8a0a` |
| FIRE70-05 | cash_start_2021 | +27.7760% → +27.5758% | 7.7404% → 7.8000% | 4497.73 → 4496.30 | 1644.89 | 40000.00 → 40000.00 | [`563cf24876ef49dca47e9ee6129064d2`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE70-05-cash-start-2021.json>) · `80bb631ff4bf` |
| FIRE70-05 | cash_start_2022 | -9.0014% → -9.0512% | 17.0486% → 17.0611% | 5312.24 → 5305.25 | 1923.54 | 40000.00 → 40000.00 | [`049e37e7a82146d497721a1f7ce49abd`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE70-05-cash-start-2022.json>) · `b39c45e4a8b3` |
| FIRE70-05 | cash_start_2023 | -1.3590% → -1.5507% | 6.3858% → 6.4238% | 4556.76 → 4526.39 | 1810.33 | 40000.00 → 40000.00 | [`4dc73c2d5baf4fee9f96807ae80ca48a`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE70-05-cash-start-2023.json>) · `7cecabd8621c` |
| FIRE73-05 | cash_start_2020 | +3.6406% → +3.5065% | 6.1880% → 6.1841% | 2891.21 → 2888.34 | 1124.52 | 40000.00 → 40000.00 | [`43a8b6710bdf42a4b48c691f6b20d059`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE73-05-cash-start-2020.json>) · `54b346c1c3fb` |
| FIRE73-05 | cash_start_2021 | +7.1918% → +7.0693% | 5.3801% → 5.4141% | 3345.87 → 3340.69 | 1272.23 | 40000.00 → 40000.00 | [`8b01de545bb9447ca76d27ee9ebb0c69`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE73-05-cash-start-2021.json>) · `04aa16e3d8bc` |
| FIRE73-05 | cash_start_2022 | +6.9236% → +6.7326% | 5.5061% → 5.5059% | 4441.47 → 4434.87 | 1636.48 | 40000.00 → 40000.00 | [`4dcc8a4de8ea41f59fe9e7e930ee373f`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE73-05-cash-start-2022.json>) · `98ec877b6758` |
| FIRE73-05 | cash_start_2023 | +0.8360% → +0.6941% | 4.0140% → 4.0385% | 3242.37 → 3237.90 | 1331.78 | 40000.00 → 40000.00 | [`c8295a08b6514641afcd0539db18ffc8`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE73-05-cash-start-2023.json>) · `71362a7a6c9e` |
| FIRE73-05（ceil） | cash_start_2023 | +0.8360% → +0.6941% | 4.0140% → 4.0385% | 3242.37 → 3237.90 | 1331.78 | 40000.00 → 40000.00 | [`ffe2ee5a93be4c21bb7555b66c066f59`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE73-05-cash-start-2023-share-exchange-ceil.json>) · `fc27c4869e48` |
| FIRE73-05（floor） | cash_start_2023 | +0.8360% → +0.6941% | 4.0140% → 4.0385% | 3242.37 → 3237.90 | 1331.78 | 40000.00 → 40000.00 | [`10743b7767a7426c8e53729701ebf5b6`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE73-05-cash-start-2023-share-exchange-floor.json>) · `f3ffa57e12d1` |
| FIRE73-05 | cash_start_2024 | +8.9156% → +8.7866% | 3.8163% → 3.8255% | 3144.62 → 3141.86 | 1345.72 | 40000.00 → 40000.00 | [`bde7bd737cba446f99f4309ffe22663b`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE73-05-cash-start-2024.json>) · `7ef12339617e` |
| FIRE73-05 | continuous | +42.3001% → +41.4293% | 9.6818% → 9.7785% | 25073.86 → 24992.23 | 9276.29 | 286109.71 → 286109.71 | [`b94f8f0273fa4859b6b8b48de6f9a197`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE73-05-continuous.json>) · `6f52011f6fb0` |
| FIRE73-05（ceil） | continuous | +46.5911% → +45.4271% | 7.4657% → 7.5056% | 25472.59 → 25316.85 | 9394.08 | 286109.71 → 286109.71 | [`ffac4b37139f493892cf20aa9e4093ab`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE73-05-continuous-share-exchange-ceil.json>) · `782d5436e1d8` |
| FIRE73-05（floor） | continuous | +46.5896% → +45.4256% | 7.4656% → 7.5057% | 25472.56 → 25316.82 | 9394.07 | 286109.71 → 286109.71 | [`c19b0bd2a9db46cabeb305a44fade105`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE73-05-continuous-share-exchange-floor.json>) · `8a9da562e086` |
| FIRE78-04 | cash_start_2020 | -2.1860% → -2.2674% | 8.9975% → 8.9811% | 2710.07 → 2706.12 | 1053.08 | 40000.00 → 40000.00 | [`1fb7204cd90e435d858f6bc8abf69d45`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE78-04-cash-start-2020.json>) · `e34369f32daa` |
| FIRE78-04 | cash_start_2021 | -0.2399% → -0.3168% | 8.7109% → 8.7369% | 2242.27 → 2244.24 | 891.81 | 40000.00 → 40000.00 | [`99b0ae5998ce4f37bcd003e29a0c95d6`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE78-04-cash-start-2021.json>) · `ba25d2a0cc99` |
| FIRE78-04 | cash_start_2022 | +5.5321% → +5.4536% | 10.8969% → 10.9022% | 3468.46 → 3465.31 | 1302.97 | 40000.00 → 40000.00 | [`7631c47c0a2344febe689da15088c363`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE78-04-cash-start-2022.json>) · `6769784fa08c` |
| FIRE78-04 | cash_start_2023 | -1.7481% → -1.8207% | 8.5837% → 8.5897% | 1672.50 → 1671.50 | 730.92 | 40000.00 → 40000.00 | [`c80ed90cecc5476aade121c2b8ec273d`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE78-04-cash-start-2023.json>) · `211750ab19bf` |
| FIRE78-04 | continuous | +29.9372% → +29.4270% | 12.7442% → 12.7870% | 14033.94 → 13987.93 | 5138.43 | 286109.71 → 286109.71 | [`8fa116f8c377402fbc5b03c296b41a2d`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/LC-FIRE78-04-continuous.json>) · `5294cdc8af2c` |
<!-- /fire-live-cost-comparison -->

## FIRE49-02 经常利润下限的营业利润率

形成时对正收入公司，将营业利润及扣非归母利润取较低值再除以营业收入。对行业及规模、流动性、Beta、波动暴露做残差排序，股票袖权重 75%。直接父策略使用营业利润率，同池必要对照保留近邻配置，反向诊断反转排序。营业利润与扣非归母利润跨税前、税后和损益归属口径，差异包含名次选择、税率及少数股东权益差异。[原复盘](../research-0d4f356739444377a9715bd929d3f4c9/candidates/FIRE49-02/review.md) · [来源证明](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-a1-calendar-corrected/FIRE49-02/source-proof.json>)

| 周期 | 候选累计收益 | 同池对照 | 父营业利润率 | I9A3 | 候选最大回撤 | 运行 ID |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 2020 | -1.72% | 3.71% | 6.60% | -0.96% | -18.57% | `213c6481f6f2441286f90340af0cd490` |
| 2021 | -4.14% | 7.55% | -0.34% | -0.08% | -9.68% | `6fb2cf63e5f64a6b9483ea2dc1373d65` |
| 2022 | -12.46% | -12.76% | -12.49% | 4.69% | -20.55% | `0cf5dd06fffe45208356d2a014b12cc4` |
| 2023 | -6.43% | -10.35% | -8.46% | 13.26% | -11.95% | `51b26fa97ae34f9784729527bc6edee7` |
| 2024 | 17.92% | 6.52% | 11.55% | 27.68% | -17.68% | `fb2899b05bf845558641581aa4366a95` |
| 2025 | 29.17% | 6.05% | 30.06% | 18.66% | -9.79% | `b3ca9d6da8e5496983048f73637b6266` |
| 2026 | -14.73% | 14.41% | -12.81% | 3.61% | -21.55% | `b4727e4eeb4e46c59f9ec03123fded5f` |
| 连续 | 12.31% | 19.12% | 25.21% | 86.09% | -40.23% | `8a919c99c22c4a85b33f470f61b2e15a` |

连续账中候选普通期末为 112.31 万元，父策略为 125.21 万元，I9A3 为 186.09 万元。候选双费、延迟累计收益为 8.98%、10.83%。001203.SZ 与 002625.SZ 分别贡献 16.19 万元及 9.60 万元，组合仍有抵消这些贡献的亏损。候选普通交易费 28,686.80 元，双费为 56,586.70 元。候选的年度正差集中在若干阶段，2026 年对同池必要对照落后 29.13 个百分点。连续账显示来源、组合风险及收益差都不足以支持替代 I9A3。

候选、同池对照、营业利润率父策略和 I9A3 在连续提款情景均实付 286,109.71 元。净股息覆盖率分别为 27.21%、15.64%、24.72%、55.03%。候选强卖两笔，对照六笔，父策略和 I9A3 均为零。期末资产加累计取出的现金为 105.13、111.28、117.06、163.28 万元。候选净分红现金较同池对照高，家庭财富较低。费用、现金储备与收益差同时保留。[八格完整签名摘要及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE49-02/FIRE49-02-result.json>)

2020 至 2023 为四个首次独立年度，中央诊断 `research-fire-reserves-salvage-20261129` 的 FIRE49-02 交付引用八格原件。2024、2025、2026 及连续格的全部角色通过原账户逐表、逐角色配对指标核对，当前中央原任务 `research-period-fire-20261009` 的四条交付改用新签名结果。每格运行及签名产物可按上表运行 ID 回读。[中央诊断交付](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE49-02/central-delivery.json>) · [四格切换回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE49-02-apply.json>)

四格切换后通过中央正式结果及观察台账户的默认读取核验。已逐成员确认旧件的生产存储恢复对象和当时引用，仅删除四个原结果 JSON 及其 924 个独占旧账表、清单文件，共 32,724,558 字节。仍由中心引用的四份经济复盘保留。[删除及读回回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/FIRE49-02-loose-retirement-applied.json>)

## FIRE43-01 会计篮子的股票风险预算

沿用原会计篮子，每期等比例缩放目标股票权重，使权重与各股 120 日波动率乘积之和不超过 6%。国债袖比例为 17.5% 和 7.5%，余额为现金。必要对照保持同一股票篮子、固定 25% 股票袖，另保留原 75% 股票袖父策略、反向控制及部署 I9A3。[原复盘](../research-92f234c3451648efa72bbf0583fe06df/candidates/FIRE43-01/review.md) · [来源证明](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-a1-calendar-corrected/FIRE43-01/source-proof.json>)

| 周期 | 候选累计收益 | 同篮子固定 25% | 75% 股票父策略 | I9A3 | 运行 ID |
| --- | ---: | ---: | ---: | ---: | --- |
| 2020 | 0.63% | 0.67% | -3.06% | -0.96% | `382cb372318546f49ef3bca494607bb7` |
| 2021 | 1.79% | 2.34% | 4.67% | -0.08% | `54ac67fa4aca420291b0cbf8c1c940ec` |
| 2022 | -2.78% | -6.73% | -20.84% | 4.69% | `9a39ce62b54a47faa5b21a885a25864b` |
| 2023 | -0.91% | -2.26% | -8.62% | 13.26% | `1cf06015361e4f9ea18afde5fce90688` |
| 2024 | 5.55% | 7.53% | 14.94% | 27.68% | `49ba6e9befce468dbaac2f1a9368ec2f` |
| 2025 原 v5 合同 | 4.34% | 9.10% | 27.47% | 18.66% | `6ca96aad86d84d4783ba77b2ca9f19d4` |
| 2026 | -0.09% | 0.01% | -1.44% | 3.61% | `5444078e6b9346a597af6b3692638a29` |
| 连续 | 11.79% | 16.80% | 22.13% | 86.09% | `6f0ed1eb33644ca9be3f6bf25cb5d9ff` |

候选连续普通账年化波动率 3.48%，同篮子对照和 I9A3 分别为 6.73% 和 6.96%。三者最大回撤依次为 -5.93%、-13.73% 和 -6.07%，日均现金占比依次为 64.22%、51.91% 和 16.24%。候选两只国债 ETF 合计贡献 5.09 万元，费用为 5,507.86 元。候选仅在 2022 和 2023 年的累计收益领先同篮子对照，候选连续双费及延迟累计收益为 11.21% 和 11.44%。

三者连续提款账均实付 286,109.71 元，无强卖，净股息覆盖率依次为 4.53%、7.14% 和 55.03%。资产加已提现金为 108.74、111.49、163.28 万元。现金比例提高加深与 I9A3 的长期财富差，样本内回撤优势不足以支持替代。2020–2024、2026 及连续格已切换。表中 2025 v5 原登记缺少中央经济复盘绑定，保留原结果，发布的后续换股合同另有固定身份。[八格签名及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE43-01/FIRE43-01-result.json>) · [六个年度切换](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE43-01-six-annual-apply.json>) · [连续格切换](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE43-01-continuous-apply.json>)

恢复的 2025 换股合同两个取整端点均已逐表精确复测并各自切换。普通候选账户登记 2,600 旧股，登记、锁定与解禁逐账对应 348 或 349 新股。候选期末分别为 1,055,712.90、1,055,748.00 元，必要对照为 1,116,775.35、1,116,810.45 元。每格基准保持 1,186,582.80 元。两个端点保留整数分配条件。[向下取整回执及经济复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE43-01-2025-floor/FIRE43-01-result.json>) · [向上取整回执及经济复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE43-01-2025-ceil/FIRE43-01-result.json>) · [正式切换](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE43-01-2025-exchanges/0-apply.json>)

连续向下取整原合同也已重算全部 21 角色并切换。普通候选期末 1,117,815.45 元，连续向上取整为 1,117,850.55 元。两套 2025 合同和连续向下取整合同的旧散件原路径均已无文件，正式消费者读回新结果。[连续向下取整回执及经济复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE43-01-continuous-floor/FIRE43-01-result.json>) · [切换及默认读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE43-01-continuous-floor/readback.json>)

## FIRE44-01 基准银行袖的风险均衡

原候选对部署 I9A3 的银行袖调整配置，保留原同篮子控制、反向对照和真实 I9A3。实际执行保留日度覆盖来源、原角色矩阵和原始两交易会话延迟。源重建用相同日期及原公式补出 2019 年 12 月 30 日，供 2020 年首日的延迟角色领取。[原阶段复盘](../research-8041167d364c420ba638b72fd19bf45e/candidates/FIRE44-01/final-partial-review.md) · [来源证明](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-fire44-a3/FIRE44-01/source-proof.json>)

| 周期 | 候选累计收益 | 同篮子对照 | I9A3 和父策略 | 运行 ID |
| --- | ---: | ---: | ---: | --- |
| 2020 | -1.09% | -1.19% | -0.96% | `0092068269664888b4ca328af8921e95` |
| 2021 | -0.17% | -0.45% | -0.08% | `eee9bb2ca629473eafe159dc69787e55` |
| 2022 | 3.18% | 3.04% | 4.69% | `0998837a775c4adc92e11aa0824f8bd1` |
| 2023 | 12.39% | 12.66% | 13.26% | `66582683e3de4be287cfb05b39c6d64b` |
| 2024 | 26.87% | 26.57% | 27.68% | `8da72f33ad4a41ffa2c25c00146f3755` |
| 2025 | 18.55% | 18.36% | 18.66% | `e1f3b2ec27d648a69d3d9dc5beb79a03` |
| 2026 | 2.67% | 2.44% | 3.61% | `48610dec5ad947f8bcee5905ae52053c` |
| 连续 | 78.78% | 77.40% | 86.09% | `71c9ccd42d8448cd88d8d09ed75d462f` |

连续期候选累计较同篮子对照高 1.37 个百分点，较 I9A3 低 7.31 个百分点，七个独立年度均落后于 I9A3。连续普通最大回撤依次为 -6.30%、-6.52% 和 -6.07%，年化波动率依次为 6.96%、7.05% 和 6.96%，交易费为 25,985.24、23,119.76、25,333.79 元。候选的黄金 ETF 和农业银行贡献 26.28 和 11.84 万元，其双费和延迟累计收益为 74.95% 和 79.11%。

三者连续提款账均实付 286,109.71 元，无强卖。净股息覆盖率依次为 52.31%、51.80% 和 55.03%，资产加已提现金为 157.37、156.44、163.28 万元。同篮子的小幅改善不足以支持替代 I9A3。每格 21 个逻辑角色、16 本独立账户，父策略与基准的同账户别名逐角色核对。[八格签名及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE44-01/FIRE44-01-result.json>) · [2020 切换回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE44-01-02-apply.json>) · [其余七格切换回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE44-01-03-apply.json>)

## FIRE54-01 历史实付现金的月度分散

用形成时点已支付分红衡量现金收入的月度分布，保留同池、父策略和反向控制。原复盘已发现现金总金额和到账分布随有限名单变化而同时变化，八格比较保持这一识别限制。2020–2023 和 2026 为首次独立现金起账，其余三格精确复测原合同。[原复盘](../research-72edbcb2e5f447c7aa50f53de44eb71e/candidates/FIRE54-01/review.md) · [重建来源](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-a1-calendar-corrected/FIRE54-01/source-proof.json>)

候选连续期累计收益 57.08%，同池对照、父策略及 I9A3 分别为 56.12%、69.44%、86.09%。候选最大回撤 -15.30%，年化波动率 12.37%，较 I9A3 分别多 9.23 和 5.41 个百分点。603929.SH 贡献 18.69 万元，普通交易费 25,069.72 元，双费和延后两会话累计收益为 53.48% 和 58.67%。候选在 2021、2023、2024 和 2026 四个独立年度领先必要对照，其余三年落后。

连续提款中四组均实际支付 286,109.71 元。候选净股息覆盖 19.57%，同池、父策略及 I9A3 分别覆盖 18.98%、20.59% 和 55.03%。候选无强卖，同池一笔、父策略三笔、I9A3 无。资产加已提现金为 141.11、142.86、152.85、163.28 万元。费用和来源集中度之外，实际组合回撤及家庭财富差也未支持替代 I9A3。[八格签名及全账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE54-01/FIRE54-01-result.json>)

三个原合同格及 FIRE-R6-03 的七个独立年度已切换，通过中心对比、观察台和签名 NAV 的默认读取。FIRE54-01 三格的 696 个独占旧散件共 28,779,118 字节已删除，逐件保留生产归档恢复对象并复核默认入口。[十格切换及读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE54-R6-pass-v2/readback.json>) · [删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE54-R6-preflight.applied.json>)

## FIRE-R6-03 资产周转与现金自筹扩产

七个独立年度及一个连续期精确复测。候选普通累计收益只在 2023–2024 两个独立年度领先同池对照。旧连续账累计为 -18.36%，对照与 I9A3 为 28.57% 和 86.09%，最大回撤分别为 -36.48%、-31.61% 和 -6.07%。三组连续提款均付出 286,109.71 元，候选六笔强卖，对照三笔，I9A3 无。候选净股息覆盖 18.64%，低于对照 22.30% 和 I9A3 55.03%。连续账含以下实际股权估值限制，描述性差额不足以支持采用。[原复盘](../round6-fire/candidates/FIRE-R6-03/review.md) · [重建来源](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-late-a1/FIRE-R6-03/source-proof.json>) · [八格签名及全账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE-R6-03/FIRE-R6-03-result.json>)

连续格的五个候选情景分别持有德邦 4,600、4,500、4,600、2,900、2,800 股，旧账在 3 月 31 日摘牌后持股仍在、估值为零。符合资格并有效申报后，19 元现金选择权对应税费前 87,400、85,500、87,400、55,100、53,200 元。申报于 2 月 9 日至 12 日主动完成，发行人确认 2 月 26 日前已过户，有效申报人资金随后五个工作日内到账。保有路径经确权、托管和退市板块账户衔接到 `400289`。末个留存成交日 9 月 24 日价 15.05 元，五种库存对应描述性市值 69,230、67,725、69,230、43,645、42,140 元。本期仍缺五个工作日的行情成因，实际确权、可卖容量和到账日待证。连续格保留原结果和权益限制，独立年度均未出现该终端持仓。[现金选择权公告](https://static.cninfo.com.cn/finalpage/2026-01-31/1224960240.PDF) · [交割公告](https://static.cninfo.com.cn/finalpage/2026-02-26/1224983946.PDF) · [股份确权](https://www.nesc.cn/plat_files/upload/png_upload/20260409/202604091775712676166.pdf) · [82 条留存日线及限制](../all-lane-period-coverage-20261006/pilot-fire/c12/README.md)

## FIRE-R8-01 应收质量与经营现金率

形成时要求可得应收质量及经营现金率同时靠前，原会计数据可用期约束及同池、反向对照均保留。原八个周期、每格 16 个角色分别精确复测。2020–2024 和 2026 六格未出现未处理的期末换股部位，已切换并完成观察台及中央默认读回。[原复盘](../research-719e6baea4d447dbbbfcebf603489589/candidates/FIRE-R8-01/review.md) · [来源证明](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-late-a1/FIRE-R8-01/source-proof.json>) · [八格签名及全账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE-R8-01/FIRE-R8-01-result.json>) · [六格切换及默认读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE-R8-01/readback.json>)

旧 2025 和连续格五种候选情景均持仓 `601989.SH`，摘牌后至期末股份仍在且记为零值。发行人按 2025 年 9 月 4 日登记持股，每股换 0.1339 股中国船舶 `600150.SH`，普通流通股 9 月 16 日起可交易。四个修订账户矩阵独立按实际股数出账。2025 年普通持有 16,900 股，两个整数端点解禁 2,262 或 2,263 股；连续普通持有 15,600 股，解禁 2,088 或 2,089 股。登记、权益锁定、估值、解禁及出场均入账，零碎分配保留整数端点条件。[换股实施公告](https://static.cninfo.com.cn/finalpage/2025-09-04/1224636691.PDF) · [股份上市公告](https://static.cninfo.com.cn/finalpage/2025-09-12/1224653312.PDF)

| 周期 | 旧普通累计收益 | 向下取整 | 向上取整 | 同池对照 | I9A3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2025 | 27.4689% | 35.4306% | 35.4341% | 26.1191% | 18.6583% |
| 连续 | 15.1245% | 22.1261% | 22.1330% | 63.3642% | 86.0899% |

两种取整下，候选普通、成本及提款角色均在 9 月 19 日卖出所得新股，延迟角色在 9 月 22 日卖出。候选登记日以前及当天的 NAV 逐列一致，基准、同池与反向角色未发生活动权益，原字段的订单、持仓、现金、NAV 和形成材料均逐表核对。连续旧账和两个整数端点的累计提款均为 286,109.71 元。候选连续资产加已提现金从 108.27 万元变为 113.11 或 113.10 万元，家庭提款的强卖笔数从四笔变为三笔。换股修复带来可见收益及现金差异，连续幅度仍显著低于同池对照和 I9A3，连续普通回撤为 -43.13%。四格含已知历史暴露，历史经纪商实际分配待证。两个受影响的旧正式结果保存其局限，修订端点作为同候选的情景证据。[向下取整的两格](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE-R8-01-exchange-floor/FIRE-R8-01-result.json>) · [向上取整的两格](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE-R8-01-exchange-ceil/FIRE-R8-01-result.json>) · [权益和成交对账](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/FIRE-R8-01-rights-reconstruction.json>)

## FIRE58-01 收入资本的统一准入和续存

对收入资本的准入、续存及合法不足时的价格补位使用原冻结约束，保留同池近邻、父策略和反向诊断。2020–2023 和 2026 为首次独立现金起账，2024、2025 和连续格按原合同精确复测，三格已切换并读回。原比较中准入盈利条件与合法价格补位的独立贡献无法识别，历史暴露照常记录。[原复盘](../research-eb07bfd254b7436fac6c1fef342cef2d/candidates/FIRE58-01/review.md) · [来源证明](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-late-a1/FIRE58-01/source-proof.json>) · [三格切换及读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE58-01/readback.json>)

候选连续期累计 39.26%，同池 38.68%，父策略 42.60%，I9A3 86.09%。候选最大回撤 -20.19%，强于同池累计收益的 0.59 个百分点伴随多 3.76 个百分点回撤。双费和延后两会话累计收益为 35.29%、32.96%。候选在 2022、2023、2025、2026 四年领先同池，另外三年落后。候选 511010.SH、601126.SH 贡献 7.42 万和 6.07 万元，连续普通费用 33,912.32 元。

连续提款中四组均实付 286,109.71 元。净股息覆盖率依次为 27.42%、27.57%、26.20%、55.03%，前三组均各发生两笔强卖，I9A3 无强卖。资产加已提现金为 129.26、130.11、133.28、163.28 万元。候选在连续普通账的微弱近邻优势未保持到家庭账户，原候选无替代资格。[八格签名及全账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE58-01/FIRE58-01-result.json>)

三个已切换原合同的 696 个独占旧件共 29,065,272 字节已删除，恢复对象和观察台签名 NAV 回读均通过。[删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE58-01-preflight.applied.json>)

## FIRE65-02 三正支付年中现金率最低的一年

按已实际支付现金的三个完整正支付自然年选取最低年现金率，保留同窗均值、过去 365 日实付和未除价面值等对照。原 2024、2025、2026 和连续采用精确逐表复测，2020–2023 为首次独立起账。候选连续累计 11.79%，同窗均值 28.11%，过去 365 日实付 32.59%，I9A3 86.09%。候选最大回撤 -12.22%，低于同窗均值的 -18.08% 的回撤幅度，仍高于 I9A3 的 6.07% 回撤幅度。候选仅在 2022 年的独立累计收益领先同窗均值。候选双费累计 9.96%，延后两个会话累计 5.60%。[原复盘](../research-38381bda386d486ba71bc6c91848bf38/candidates/FIRE65-02/review.md) · [八格签名和全账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE65-02/FIRE65-02-result.json>)

连续候选净股息覆盖 49.56%，同窗均值 41.94%，最近实付父策略 38.81%，I9A3 55.03%。候选三笔强卖，同窗均值两笔，父策略一笔，I9A3 无。四组资产加已提现金为 109.69、121.83、125.17、163.28 万元。两只国债 ETF 在候选普通账合计贡献 11.11 万元，候选总费用为 18,193.43 元。现金覆盖改善伴随更低财富，长期仍未支持替代 I9A3。已删除四格 1,148 个独占旧件，共 38,510,118 字节。[四格切换和默认读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE65-02/readback.json>) · [旧散件删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE65-02-preflight.applied.json>)

## FIRE66-01 由历史同季现金切换股票预算

按原同季实际现金与未来三个月家庭合同提款缺口决定股票预算，使用固定股票预算等对照。候选普通连续累计 60.21%，同池固定对照 70.20%，I9A3 86.09%。其最大回撤 -7.33%，同池及 I9A3 分别为 -8.48%、-6.07%。候选双费累计 54.74%，延后两个会话累计 54.09%。候选与同池对照仅在若干形成改变方向，独立年度只在 2023 年明显超过固定对照，原形成干预门和双费、延后两会话门分别保留。[原资格复核](../research-c3e3d6140d88438691572b9ac79dea23/candidates/FIRE66-01/review-addendum-v3.md) · [八格签名及全账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE66-01/FIRE66-01-result.json>)

候选、固定对照与 I9A3 在连续提款情景均按合同足额支付，净股息覆盖率为 95.10%、99.05%、55.03%，资产加已提现金为 148.51、156.28、163.28 万元。候选和固定对照各发生一次强卖，I9A3 无。候选连续交易费用 45,516.23 元，低于同池固定对照 50,149.79 元，高于 I9A3 25,333.79 元。

四个较早年度及 2026 年为首次独立起账。2024、2025 和连续的三个原比较已精确复测并切换。已删除 861 个独占旧件，共 34,637,876 字节，恢复对象和默认账户入口读回均通过。[切换及默认读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE66-01/readback.json>) · [删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE66-01-preflight.applied.json>)

## FIRE68-01 毛总回报权利回撤与同季现金联合

使用发生于形成时点前的毛总回报权利回撤与同季实付现金，保留旧纯价格联合、毛回撤单项、现金季节单项和反向诊断。候选普通连续收益 63.26%，旧纯价格联合 71.81%，毛回撤单项 54.22%，现金季节单项 19.94%，I9A3 86.09%。候选七个独立年度中一年领先旧纯价格联合，连续最大回撤 -9.50%，对照及 I9A3 分别为 -8.48% 和 -6.07%。双费和延后两个会话累计为 57.12% 和 56.71%。两只国债 ETF 在候选普通账合计贡献 13.76 万元，普通交易费 48,706.45 元，股息税 32,728.89 元。[原复盘](../research-c5ede6d6e26342ce89d883fe4368189f/candidates/FIRE68-01/review.md) · [八格签名及全账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE68-01/FIRE68-01-result.json>)

候选、旧纯价格联合及 I9A3 均足额支付连续提款 28.61 万元，净股息覆盖率分别为 90.00%、99.85%、55.03%，资产加已提现金为 151.27、157.54、163.28 万元。候选和 I9A3 无强卖，旧纯价格联合一笔。连续财富和回撤均未通过替代比较。2020–2023 为首次独立起账，2024–2026 及连续四个原比较已精确复测并切换。已删除 1,148 个独占旧件，共 39,039,397 字节。[原比较切换和默认读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE68-01/readback.json>) · [删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE68-01-preflight.applied.json>)

## FIRE69-02 保留资本与同季实付现金的双袖

两个独立 25% 股票袖各六名、每行业不超过两名，按弱年度自由现金流残差和历史对应未来 90 个自然日的正支付现金分别形成。两个同池必要控制分别使用纯自由现金流及纯现金，另保留不同宽池的十股自由现金流父策略和反向诊断。旧十股双袖有不同个股和行业权重上限。[原复盘](../research-6a8af21c271b45098b41b302273f4b2f/candidates/FIRE69-02/review.md)

连续普通累计收益为 48.54%，同池纯自由现金流 89.58%，同池纯季节现金 13.01%，宽池父策略 72.49%，I9A3 86.09%。候选的 -14.25% 最大回撤较纯自由现金流的 -16.22% 温和，仍比 I9A3 多 8.18 个百分点。普通交易费 36,191 元，603929.SH 贡献 14.81 万元，双费及延后两个会话累计 44.04% 和 45.30%。候选仅在 2021 年的独立累计收益高于同池纯自由现金流。

两者连续实付提款均为 28.61 万元，候选净股息覆盖 47.16%、无强卖，纯自由现金流覆盖 24.52%、强卖两笔，资产加已提现金依次为 136.13 和 167.34 万元。候选也低于 I9A3 的 163.28 万元，现金覆盖与强卖改善伴随更低家庭财富。2024 和连续原合同复测已切换，删除 574 个独占旧件，共 28,028,914 字节。2025 和 2026 使用已认证账簿载体独立完成同窗，原合同的 Source50 链缺项详见旧结果核对。[八格完整签名及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE69-02/FIRE69-02-result.json>) · [两格切换及默认读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE69-02/readback.json>) · [删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE69-02-preflight.applied.json>)

## FIRE69-03 负收益日实际金额冲击代理

在负收益日对日绝对对数收益除以实际人民币成交金额，取负均值后作截面残差排序。必要对照分别是全部有效日使用同公式、相同负收益日的纯价格幅度和相同有效日的纯金额。价量比率有代理含义，原窗口的行情无法识别真实交易冲击成本。[原复盘](../research-6a8af21c271b45098b41b302273f4b2f/candidates/FIRE69-03/review.md)

连续普通累计收益为 33.14%，全日同公式 27.76%，纯幅度 24.60%，纯金额 47.41%，I9A3 86.09%。在 2022–2026 五个独立年度，候选分别有三年领先全日同公式、两年领先纯金额。候选出现 -22.68% 最大回撤，交易费 40,503 元，主要单股贡献 `601216.SH` 为 8.71 万元。双费及延后两个会话累计 28.17% 和 25.05%。

连续候选净股息覆盖 26.47%，全日同公式 26.77%，纯金额 27.65%，I9A3 55.03%。候选、全日同公式、纯金额分别强卖三、二、三笔，I9A3 无。候选含已提现金财富 127.23 万元，低于纯金额 137.81 万元和 I9A3 163.28 万元。2024 及连续按当前候补定义精确复测并切换，删除独占旧件 574 个、29,234,902 字节。2025 及 2026 独立同窗源限制另见旧结果核对。[八格完整签名及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE69-03/FIRE69-03-result.json>) · [两格切换及默认读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE69-03/readback.json>) · [删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE69-03-preflight.applied.json>)

## FIRE70-03 实际成交金额的相对离散度

以 120 个交易会话的实际人民币成交金额平方变异系数之负值作残差排序，保留金额均值、金额总体方差和最大金额相对均值三个必要控制。候选的统计量度量尺度调整后的金额离散度。集中成交日的先后顺序无法从该统计量识别。[原复盘](../research-0c4ab69b1e1c4eb988c76472f858487f/candidates/FIRE70-03/review.md)

候选连续普通累计收益 59.22%，纯金额均值 28.12%，纯方差 17.06%，最大金额相对均值 43.53%，I9A3 86.09%。候选连续最大回撤 -23.66%，高于金额均值和峰值强控的回撤幅度，也远高于 I9A3 的 6.07%。`600105.SH` 贡献 20.68 万元，交易费 37,356 元。双费和延后两会话累计 54.12% 和 59.96%。2024–2026 三个独立年度普通收益均领先三项必要控制，2020–2021 为共同暖机。

候选连续净股息覆盖 18.94%，纯均值 19.79%，峰值强控 22.06%，纯方差 17.97%，I9A3 55.03%。连续家计候选含已提现金 141.37 万元，两笔强卖，仍落后 I9A3 的 163.28 万元及零强卖。普通账的相对收益增加伴随更深回撤和单股集中，连续证据保留为价量线索。[八格完整签名及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE70-03/FIRE70-03-result.json>)

2024–2026 和连续的四个原比较已切换。1,148 个独占旧件共 39,464,509 字节，经原摘要归档及默认读回后退役。首轮清理的末次消费者读回遇另一组同任务切换，沿原清单和逐件日志续做，通过读回并落回执。[四格切换](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE70-03/readback.json>) · [续验后的删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE70-03-preflight.applied.json>)

## FIRE70-05 价格幅度与实际成交金额的同期关联

以实际人民币成交金额的对数和股票绝对对数收益计算同时点 Pearson 相关后作残差排序，排除两序列任一方差为零的股票。保留同池的纯金额、纯价格幅度和全日价格幅度除以金额三个必要强控。共同消息和行业阶段仍可能同时推动两个输入。[原复盘](../research-0c4ab69b1e1c4eb988c76472f858487f/candidates/FIRE70-05/review.md)

连续普通累计收益为 49.82%，纯金额 28.12%，纯幅度 -15.88%，全日幅度除以金额 11.46%，I9A3 86.09%。候选双费和延后两会话累计 45.57% 和 45.40%。2023、2024 两个独立年度领先三项必要控制。候选最大回撤 -17.19%，三项必要控制为 -22.25%、-39.68% 和 -26.92%，I9A3 为 -6.07%。候选普通交易费 38,995 元，`000062.SZ` 贡献 9.64 万元。

候选连续实付提款 28.61 万元，净股息覆盖 25.04%，含已提现金资产 139.93 万元，三项必要控制为 121.18、87.01、108.76 万元。候选七次强卖，多于三项对照的四、二、三次，I9A3 无强卖且家庭财富为 163.28 万元。连续相对价量对照的收益改进未跨过真实基准的收益、风险及现金边界。[八格完整签名及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE70-05/FIRE70-05-result.json>)

2024–2026 和连续四格已按原合同复测并切换，已删除 1,148 个独占旧件，共 39,247,884 字节。[四格切换](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE70-05/readback.json>) · [删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE70-05-preflight.applied.json>)

## FIRE73-05 报告融资余额下降的连续时长

按融资余额最长连续下降串排序，缺值、零变化和正变化均切断序列。角色保留下降日比例、累计有效对数变化、低价格方差、平均余额绝对变化以及反向诊断。下降串是报告余额特征，同分规则和借款人实际周转无法由该分数识别。[原复盘](../research-4d4f36dbb67c48f2b42c3bfbf5176a46/candidates/FIRE73-05/review.md)

八个标准格均已验签。2020–2021 两个独立年度原机制处于共同暖机，31 个逻辑角色对应 10 本独立账。2025、2026 两个原合同格的候选普通累计收益为 11.23% 和 -2.49%，两笔退出权益均无实际持仓。含以下两笔权益缺项的连续普通账中，候选累计收益 42.30%，累计余额变化对照 44.41%，低方差对照 45.70%，I9A3 86.09%；其最大回撤分别为 -9.68%、-12.10%、-6.19% 和 -6.07%。连续候选与 I9A3 均实付 28.61 万元，净股息覆盖分别为 24.92% 和 55.03%，含已提现金的财富为 133.62 万和 163.28 万元，候选有两笔强卖，I9A3 无。[八格完整签名及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE73-05/FIRE73-05-result.json>)

原 2022 年 1 月至 2025 年 12 月独立研究窗含两笔未完整计入的权益。中航机电 `002013.SZ` 的五个候选情景在登记日持有 3,100、3,100、3,100、2,800、2,700 股，原账其后持股留存且累计 679 个会话估值为零。发行人公告每股交换 0.6647 股 `600372.SH`，2023 年 3 月 16 日登记、17 日摘牌、新增无限售股份于 4 月 19 日上市。余股分配有发行人规则，个人账户取整数端点只能作为情景。冻结的计量以实际后继股当日原始收盘价估计锁定权益，解禁前不可交易。[换股公告](https://static.cninfo.com.cn/finalpage/2023-03-17/1216138339.PDF) · [新增股份上市公告](https://static.cninfo.com.cn/finalpage/2023-04-14/1216405548.PDF) · [整数情景协议](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/issuer-rights-FIRE73/002013-integer-research-protocol.json>)

标准 2023 独立年仅延后两会话角色持有 2,900 股中航机电。连续五个候选情景也持有中航机电，普通角色是 3,600 股。锁定及解禁范围内，后继股 23 个会话均有原始行情，两个股票均无重叠登记、除权、现金或送转到账事件。[标准格签名持仓及事件缺口](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/FIRE73-05-signed-rights-boundary.json>) · [原始行情与权益日复核](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/FIRE73-05-locked-window-market-events-complete.json>)

四个中航机电情景已各自签发 31 个角色账。2023 独立年的延后角色解禁 1,927 或 1,928 股，均于 7 月 5 日卖出，累计收益从 -0.0412% 变为 2.8457% 或 2.8472%。连续普通角色解禁 2,392 或 2,393 股，均于 7 月 4 日卖出，累计收益从 42.3001% 变为 46.5896% 或 46.5911%，I9A3 为 86.0899%。连续提款角色的资产加已提现金从 133.62 万元变为约 137.22 万元，强卖从两笔变为四笔。所有受影响角色的登记日前 NAV 一致，2023 年其余 30 个角色及连续其余 26 个角色的金融字段均逐表一致，变动的事件标识单独核对代码映射。[四份签名与权益、成交、现金复核](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/FIRE73-05-signed-rights-endpoints.json>)

玉龙股份 `601028.SH` 的同五种候选情景在选择权登记日持有 2,800、2,800、2,800、2,300、2,200 股。税费前每股 13.20 元现金必须按期有效申报，2025 年 5 月 27 日摘牌，保有路径接受确权进入 `400267`。原自定义窗持股未估值 150 个会话。新查得的挂牌后成交资料是稀疏周度记录，2025 年 7 月 25 日首条成交价 12.19 元，2025 年 12 月 26 日为 6.66 元，2026 年截至 9 月 18 日最新为 3.37 元。实际经纪商资格、同意、托管和可交易容量均待证。原冻结账户没有授权选择，也没有直接在退市板块交易的政策。[现金选择权公告](https://static.cninfo.com.cn/finalpage/2025-04-09/1223031697.PDF) · [摘牌公告](https://static.cninfo.com.cn/finalpage/2025-05-21/1223607424.PDF) · [确权公告](https://www.nesc.cn/plat_files/upload/png_upload/20250604/202506041749002537672.pdf) · [原持仓及两项来源范围](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/FIRE73-05-corporate-rights-source-scope.json>)

修订连续账保留该玉龙持仓的估值缺口，五个候选角色登记持股依次为 3,200、3,200、3,200、2,400、2,300 股。普通角色如及时有效申报，公告现金对应税费前 42,240 元；按留存的最新挂牌成交价测得的描述性市值为 10,784 元。现金到账及挂牌出售仍无账户级证据，连续情景保留此限制。[挂牌行情及交易量源](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/issuer-rights-FIRE73/400267-eastmoney-market-read.json>)

2025、2026 两个无实际事件持股的独立原结果已切换。684 个独占旧件经归档读回后删除，共 11,493,900 字节。[切换及默认读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE73-05/readback.json>) · [删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE73-05-preflight.applied.json>)

## FIRE78-04 正商誉余额的低强度

在留存会计数据的正商誉样本比较低商誉余额强度，保留同窗会计和正余额对照、相同经营现金流与准确上年资产的父策略及反向诊断。组合采用八股共 50% 与两只国债 ETF 共 40% 的原权重。实际提款可投资基数先扣 8 万元，余量及板手按原账户执行。最小正商誉余额的量级、重复入选公司和披露修订须保留在解释中。[原复盘](../research-9e612f98ed274f5db0bd9bc6ecc9b501/candidates/FIRE78-04/review.md)

候选连续普通累计 29.94%，三项必要控制分别为 8.22%、2.12% 和 28.38%，同池反向诊断为 44.37%，I9A3 为 86.09%。候选只在 2022、2024 两个独立年度领先三项必要控制。连续最大回撤 -12.74%，交易费用 14,034 元，`600066.SH` 与 `002056.SZ` 合计贡献 24.11 万元。双费、延后两会话分别累计 28.37% 和 30.28%。

连续候选和全部对照均足额提款 28.61 万元，无强卖。候选净股息覆盖率 32.65%，附加对照为 53.08%，I9A3 为 55.03%。资产加已提现金依次 122.56、124.26、163.28 万元。新连续账户揭示弱控制之外的反向诊断及现金约束。2020–2023 及连续为新的独立起账，2024–2026 逐表复测原合同并切换。[八格完整签名及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE78-04/FIRE78-04-result.json>) · [三格切换](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE78-04/readback.json>)

三个原比较的 861 个独占旧件共 14,524,876 字节已删除，与 FIRE69-03 四个旧版同一次预检并读回。[七格删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE07-final-preflight.applied.json>)

## 同名与同窗口旧结果

以中心当前投影复查 16 个定义及同名记录，共定位 104 个原比较。15 个独立研究窗口为 2022 年 1 月 4 日至 2025 年 12 月 31 日，按原任务保存。3 个失败或部分交付、5 个缺中心直接经济复盘的旧结果也保留原引用。后者包括遗漏换股的旧版本及含德邦退市估值待证的连续账。[中心原比较核对](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/official-fire-comparison-census-after-58.json>)

FIRE69-02 同名较早定义每个袖持十股，候补定义每个袖持六股。同窗的四套旧结果每格有 16 个角色的成交、持仓或 NAV 等表不同，分别保留。FIRE69-03 较早定义与本次候补定义的四套同窗结果在每格 26 角色的全部账表摘要一致，唯一的定义变化是政策说明引用。较早定义已用其原政策文件重新形成信号及全部对照，每个原比较均按自身授权签发后切换并读回。四格删除独占旧件 1,148 个，共 39,237,598 字节。[同名定义与账户逐表摘要核对](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/FIRE69-labelled-alternative-contract-comparison.json>) · [FIRE69-03 较早定义重建](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-FIRE69-03-original/FIRE69-03/source-proof.json>) · [较早四格签名及复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE69-03-original-equivalent/FIRE69-03-result.json>) · [四个原比较切换](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE69-03-original-equivalent/readback.json>)

FIRE69-02/03 各自的 2025、2026 标准旧合同通过 `source_carrier_ten_proposed.py` 使用 Source50。该载体在运行前验证 `Parent-native-input-adoption.json` 的 `formula_source_evidence_refs[0]`，即 `generation-chain-audit/generation-chain-proof.json`，12,607 字节，SHA-256 为 `dccca61caf50e1e9bbbf056d966867fc63417b38eb69c2ff9628266e4ac385b6`。原工作树、生产存储归档及相关工作归档无法取回该摘要的原件。[原合同准入恢复失败](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/admit-b4-FIRE69-independent/FIRE69-03/cash_start_2025-original-contract-unavailable.json>)

四个独立同窗签名和原账逐角色核了全部 10 类表，每格 26 角色，共 1,040 份账表的文件摘要、字段和行值均相同。账户窗口、日期、资本、费用、交易延后、提款、整股单位、形成回执与目标一致。原账户的执行会话、源码与来源身份保留 Source50，独立签名绑定 Native197；若干对照另有独立实现检查元数据。审计逐字段记录了这些差异。独立签名的试验及评价版本绑定同窗结果，原生成链和原复盘绑定仍无法完整重放。四个原比较的中央引用及旧散件据此保留。[全部账表和原合同身份核对](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/FIRE69-source-gap-full-contract-book-comparison.json>)
