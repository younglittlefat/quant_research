# FIRE 历史账户的失败恢复

这里列出修订安装重新签发的历史作业。每行比较同一个旧合同与同一个新成本规则。首次失败的运行编号、错误和日志摘要随恢复清单保存。 [首次验签结果](README.md) · [修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

<!-- fire-historical-live-cost-comparison -->
## 历史账户执行成本复测

已验签并完成前后对账 21 / 22 个独立服务计划。各行累计净收益和最大回撤取普通无提款情景，提款金额取对应普通提款情景。佣金下限与法定费用按冻结口径处理。各对照、压力与延迟的结果见每行的账表对照。 [修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

| 策略 | 周期 | 累计净收益 原 → 新 | 最大回撤 原 → 新 | 显性费用 原 → 新（元） | 新滑点（元） | 已付提款 原 → 新（元） | 对账 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| FIRE80-01 | continuous | +77.7312% → +76.7089% | 7.6437% → 7.6803% | 36492.55 → 36287.93 | 8183.37 | 293617.46 → 293617.46 | [6760391e77d3](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-continuous.json>) |
| FIRE80-01 | cash_start_2021 | -0.1436% → -0.2660% | 4.9625% → 4.9887% | 4277.93 → 4362.37 | 1052.59 | 40000.00 → 40000.00 | [93f5c5a5e6bc](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2021.json>) |
| FIRE80-01 | cash_start_2022 | +5.6487% → +5.5154% | 4.4277% → 4.4401% | 4156.68 → 4171.00 | 1047.73 | 40000.00 → 40000.00 | [7230bb575697](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2022.json>) |
| FIRE80-01 | cash_start_2020 | +5.0489% → +4.9145% | 4.9709% → 4.9768% | 6059.73 → 6035.84 | 1717.75 | 40000.00 → 40000.00 | [7ed9a119de02](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2020.json>) |
| FIRE80-01 | cash_start_2026 | +2.9495% → +2.7932% | 7.6775% → 7.7139% | 4944.27 → 4939.20 | 1273.78 | 36666.67 → 36666.67 | [84240394e48f](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2026.json>) |
| FIRE80-01 | cash_start_2025 | +15.7875% → +15.6057% | 2.6516% → 2.7015% | 5425.77 → 5270.32 | 1252.93 | 40000.00 → 40000.00 | [d892244aa05a](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2025.json>) |
| FIRE80-01 | cash_start_2023 | +6.2962% → +6.1800% | 4.5145% → 4.5175% | 5026.13 → 4978.02 | 1205.72 | 40000.00 → 40000.00 | [7af1555ed9f3](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2023.json>) |
| FIRE80-01 | cash_start_2024 | +25.1525% → +24.9716% | 4.1786% → 4.1771% | 5845.06 → 5830.44 | 1444.57 | 40000.00 → 40000.00 | [245aafa7c623](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2024.json>) |
| FIRE44-01 | cash_start_2024 | +26.8671% → +26.6947% | 4.7828% → 4.7801% | 4549.30 → 4543.19 | 1375.20 | 40000.00 → 40000.00 | [f9676de51b59](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE44-01-cash-start-2024.json>) |
| FIRE49-02 | continuous | +12.3064% → +11.5937% | 40.2313% → 40.3689% | 28686.80 → 28589.59 | 10444.00 | 286109.71 → 286109.71 | [22271dfbb13c](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE49-02-continuous.json>) |
| FIRE49-02 | cash_start_2026 | -14.7284% → -14.8469% | 21.5454% → 21.6202% | 2703.28 → 2701.70 | 1175.22 | 30000.00 → 30000.00 | [dee0436b0fb8](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE49-02-cash-start-2026.json>) |
| FIRE68-04 | cash_start_2026 | +1.8621% → +1.7217% | 10.3161% → 10.3540% | 2722.19 → 2739.24 | 1189.36 | 30000.00 → 30000.00 | [38c705c69c25](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE68-04-cash-start-2026.json>) |
| FIRE49-02 | cash_start_2025 | +29.1699% → +28.9701% | 9.7916% → 9.8305% | 4114.06 → 4108.60 | 1726.53 | 40000.00 → 40000.00 | [4f91b19f3aab](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE49-02-cash-start-2025.json>) |
| FIRE43-01 | cash_start_2025 | +5.5748% → +5.5314% | 1.1017% → 1.1013% | 841.43 → 841.47 | 364.25 | 40000.00 → 40000.00 | [61513ccbf1b3](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE43-01-cash-start-2025-8e30ccc9c2cc.json>) |
| FIRE44-01 | cash_start_2021 | -0.1750% → -0.2548% | 3.9269% → 3.9291% | 3347.07 → 3411.59 | 776.67 | 40000.00 → 40000.00 | [06f4c25b039d](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE44-01-cash-start-2021.json>) |
| FIRE68-04 | cash_start_2024 | +13.6977% → +13.5167% | 8.2576% → 8.2868% | 3282.57 → 3279.24 | 1401.21 | 40000.00 → 40000.00 | [f613d8b894ec](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE68-04-cash-start-2024.json>) |
| FIRE44-01 | cash_start_2026 | +2.6645% → +2.5673% | 6.3197% → 6.3532% | 3604.15 → 3585.49 | 1028.19 | 30000.00 → 30000.00 | [1949750eb1a5](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE44-01-cash-start-2026.json>) |
| FIRE43-01 | continuous | +11.7815% → +11.5512% | 5.9339% → 6.0267% | 5507.81 → 5510.34 | 2000.66 | 286109.71 → 286109.71 | [ba18103f58bd](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE43-01-continuous-978cdfa9d6eb.json>) |
| FIRE43-01 | continuous | +11.7851% → +11.5548% | 5.9339% → 6.0267% | 5507.86 → 5510.39 | 2000.68 | 286109.71 → 286109.71 | [53fe4f6510b0](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE43-01-continuous-e82327477499.json>) |
| FIRE43-01 | cash_start_2025 | +5.5713% → +5.5277% | 1.1017% → 1.0934% | 841.38 → 841.41 | 364.23 | 40000.00 → 40000.00 | [1ee92754901a](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE43-01-cash-start-2025-33f0cf7b76bb.json>) |
| FIRE44-01 | continuous | +78.7749% → +77.7891% | 6.3047% → 6.3482% | 25985.24 → 25905.19 | 6354.37 | 286109.71 → 286109.71 | [9cec5ffb7c9d](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE44-01-continuous.json>) |
<!-- /fire-historical-live-cost-comparison -->
