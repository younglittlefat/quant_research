# FIRE 历史账户的执行成本复测

这里列出中央仍引用的 FIRE 历史账户在新成本假设下的配对结果。FIRE53、FIRE68 及分红拆解轮次同时沿其专项报告回填。每行链接到账表、运行号和签名产物。 [统一修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

![趋势与 FIRE 代表性年度账户的累计净收益](verified-return-comparison.png)

<!-- fire-historical-live-cost-comparison -->
## 历史账户执行成本复测

已验签并完成前后对账 29 / 81 个独立服务计划。各行累计净收益和最大回撤取普通无提款情景，提款金额取对应普通提款情景。佣金下限与法定费用按冻结口径处理。各对照、压力与延迟的结果见每行的账表对照。 [修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

| 策略 | 周期 | 累计净收益 原 → 新 | 最大回撤 原 → 新 | 显性费用 原 → 新（元） | 新滑点（元） | 已付提款 原 → 新（元） | 对账 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| FIRE58-01 | continuous | +39.2631% → +37.4534% | 20.1885% → 20.3880% | 33912.32 → 33729.46 | 12399.13 | 286109.71 → 286109.71 | [2965a419ee69](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE58-01-continuous.json>) |
| FIRE65-02 | continuous | +11.7895% → +11.1142% | 12.2204% → 12.2911% | 18193.43 → 18086.60 | 6647.06 | 286109.71 → 286109.71 | [28841e95104b](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE65-02-continuous.json>) |
| FIRE58-01 | cash_start_2024 | +5.0885% → +4.9018% | 11.3898% → 11.4362% | 4179.35 → 4176.76 | 1763.85 | 40000.00 → 40000.00 | [6098187fe41b](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE58-01-cash-start-2024.json>) |
| FIRE68-01 | cash_start_2025 | +1.1185% → +0.9390% | 3.4409% → 3.4777% | 4572.25 → 4570.85 | 1918.26 | 40000.00 → 40000.00 | [442758d295f5](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE68-01-cash-start-2025.json>) |
| FIRE43-01 | cash_start_2022 | -2.7757% → -2.8134% | 4.4364% → 4.4434% | 984.25 → 984.34 | 377.14 | 40000.00 → 40000.00 | [785020a2db23](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE43-01-cash-start-2022.json>) |
| FIRE70-03 | cash_start_2025 | +24.5737% → +24.3859% | 8.0537% → 8.0624% | 4495.20 → 4494.94 | 1881.58 | 40000.00 → 40000.00 | [cac0cb4eaf10](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE70-03-cash-start-2025.json>) |
| FIRE73-05 | cash_start_2025 | +11.2256% → +11.0807% | 2.7117% → 2.7145% | 3400.14 → 3400.39 | 1449.39 | 40000.00 → 40000.00 | [4698c28c1339](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE73-05-cash-start-2025.json>) |
| FIRE43-01 | cash_start_2023 | -0.9133% → -0.9526% | 2.0513% → 2.0646% | 923.69 → 923.82 | 392.48 | 40000.00 → 40000.00 | [0a204b092c22](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE43-01-cash-start-2023.json>) |
| FIRE65-02 | cash_start_2026 | -5.0064% → -5.0998% | 8.5940% → 8.6221% | 2007.50 → 2001.86 | 892.68 | 30000.00 → 30000.00 | [a00935b8c3b7](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE65-02-cash-start-2026.json>) |
| FIRE70-03 | cash_start_2026 | +4.7495% → +4.5901% | 13.4321% → 13.4443% | 3742.81 → 3743.00 | 1593.27 | 30000.00 → 30000.00 | [dd8c3cfb52b9](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE70-03-cash-start-2026.json>) |
| FIRE70-05 | cash_start_2024 | +21.6464% → +21.4004% | 12.2699% → 12.2753% | 4771.82 → 4749.87 | 1986.29 | 40000.00 → 40000.00 | [f6d9bdc16eb0](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE70-05-cash-start-2024.json>) |
| F40-01 | cash_start_2023 | -14.6203% → -14.6675% | 20.1675% → 20.1561% | 2856.05 → 2829.77 | 1170.87 | 40000.00 → 40000.00 | [fcf0a05208eb](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-F40-01-cash-start-2023.json>) |
| FIRE-R8-01 | cash_start_2020 | -3.0590% → -3.2423% | 22.3193% → 22.3932% | 4739.39 → 4734.35 | 1735.45 | 40000.00 → 40000.00 | [cd00270e4101](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE-R8-01-cash-start-2020.json>) |
| FIRE-R8-01 | cash_start_2026 | -1.4410% → -1.5710% | 19.0411% → 19.0802% | 2872.06 → 2869.73 | 1238.68 | 30000.00 → 30000.00 | [5c76702fe8bb](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE-R8-01-cash-start-2026.json>) |
| FIRE69-03 | continuous | +33.1441% → +31.5138% | 22.6770% → 22.8662% | 40503.04 → 40199.47 | 14801.40 | 286109.71 → 286109.71 | [bfcb307ea296](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE69-03-continuous-74805da07da8.json>) |
| FIRE69-02 | cash_start_2024 | +3.6222% → +3.4520% | 10.4347% → 10.4797% | 3855.61 → 3848.09 | 1631.49 | 40000.00 → 40000.00 | [541096a6fdbd](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE69-02-cash-start-2024.json>) |
| FIRE78-04 | cash_start_2025 | +11.9486% → +11.8874% | 5.8105% → 5.8135% | 1439.13 → 1437.85 | 658.59 | 40000.00 → 40000.00 | [0fb3d8006614](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE78-04-cash-start-2025.json>) |
| FIRE65-02 | cash_start_2024 | +4.8012% → +4.6522% | 7.9113% → 7.9155% | 2136.32 → 2138.94 | 948.53 | 40000.00 → 40000.00 | [eaf3620a7e6d](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE65-02-cash-start-2024.json>) |
| FIRE-R6-03 | cash_start_2023 | -5.5870% → -5.7032% | 11.5194% → 11.5255% | 2989.74 → 2988.12 | 1194.31 | 40000.00 → 40000.00 | [4d197a9b5d20](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE-R6-03-cash-start-2023.json>) |
| F40-01 | cash_start_2020 | +19.3465% → +19.0478% | 15.2540% → 15.2609% | 5360.07 → 5356.20 | 1932.00 | 40000.00 → 40000.00 | [b2b319471014](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-F40-01-cash-start-2020.json>) |
| FIRE70-05 | cash_start_2025 | +12.8779% → +12.7002% | 5.9257% → 5.9746% | 4560.27 → 4556.25 | 1910.84 | 40000.00 → 40000.00 | [3b2b045e662d](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE70-05-cash-start-2025.json>) |
| F40-01 | cash_start_2024 | +21.0586% → +20.9111% | 15.2069% → 15.2275% | 2379.62 → 2363.67 | 1034.07 | 40000.00 → 40000.00 | [0c39c9d1ef62](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-F40-01-cash-start-2024.json>) |
| F40-01 | cash_start_2021 | +10.7912% → +10.5655% | 13.1933% → 13.1992% | 4281.64 → 4275.01 | 1574.64 | 40000.00 → 40000.00 | [69d2aaad5747](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-F40-01-cash-start-2021.json>) |
| FIRE54-01 | cash_start_2025 | +10.3183% → +10.2075% | 6.1508% → 6.1538% | 2741.35 → 2747.26 | 1183.04 | 40000.00 → 40000.00 | [79f2fa899e03](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE54-01-cash-start-2025.json>) |
| FIRE78-04 | cash_start_2026 | -8.3576% → -8.4464% | 10.5865% → 10.6104% | 1999.48 → 1999.83 | 887.98 | 30000.00 → 30000.00 | [d8b0a4766a04](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE78-04-cash-start-2026.json>) |
| FIRE-R8-01 | cash_start_2024 | +14.9410% → +14.8375% | 17.1383% → 17.1813% | 3991.62 → 4004.11 | 1685.45 | 40000.00 → 40000.00 | [57b9784d26aa](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE-R8-01-cash-start-2024.json>) |
| FIRE-R8-01 | cash_start_2023 | -8.6229% → -8.7606% | 11.9816% → 12.0315% | 3449.14 → 3443.74 | 1409.11 | 40000.00 → 40000.00 | [dc3e9e306e88](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE-R8-01-cash-start-2023.json>) |
| FIRE-R6-03 | cash_start_2024 | -0.0163% → -0.2046% | 13.8418% → 13.8980% | 4311.71 → 4310.52 | 1803.75 | 40000.00 → 40000.00 | [5958a4f4f7ce](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE-R6-03-cash-start-2024.json>) |
| FIRE-R8-01 | cash_start_2021 | +4.6660% → +4.5097% | 11.3501% → 11.3554% | 4619.58 → 4614.55 | 1684.62 | 40000.00 → 40000.00 | [b45dd0bf1895](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE-R8-01-cash-start-2021.json>) |
<!-- /fire-historical-live-cost-comparison -->
