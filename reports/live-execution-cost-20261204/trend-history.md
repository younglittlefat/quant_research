# T43 与 TREND58 的历史执行成本复测

已验签并核对 11 / 16 格。实盘成本仅改变原开盘价上的不利方向偏差，普通和延迟为单边 25 bps，压力为 50 bps。原候选、真实 Base 与控制共用各格政策。全部角色及压力和延迟数据可从签名对账读回。 [修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

| 策略 | 周期 | 累计净收益 原 → 新 | 最大回撤 原 → 新 | 佣金 原 → 新（元） | 滑点 原 → 新（元） | 对账 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| T43-CROSSASSET | continuous | +43.6233% → +39.9236% | 5.7413% → 5.8184% | 1570.40 → 1575.03 | 698.11 → 3442.59 | [e27abf75e7b3](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-T43-CROSSASSET-continuous.json>) |
| T43-CROSSASSET | cash_start_2020 | +5.1492% → +4.7025% | 5.7413% → 5.8184% | 161.94 → 156.96 | 96.17 → 478.08 | [d46338cf8059](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-T43-CROSSASSET-cash-start-2020.json>) |
| T43-CROSSASSET | cash_start_2021 | +0.4953% → +0.0566% | 4.8907% → 4.9711% | 300.00 → 295.00 | 110.66 → 552.51 | [ab368b7cf27d](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-T43-CROSSASSET-cash-start-2021.json>) |
| T43-CROSSASSET | cash_start_2024 | +4.1109% → +3.6002% | 4.7677% → 4.7965% | 250.42 → 245.39 | 114.64 → 567.68 | [b09948ce73b0](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-T43-CROSSASSET-cash-start-2024.json>) |
| T43-CROSSASSET | cash_start_2025 | +12.5271% → +11.9895% | 4.0941% → 4.0998% | 245.16 → 245.17 | 114.53 → 576.62 | [cba29c6c7b8b](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-T43-CROSSASSET-cash-start-2025.json>) |
| TREND58-VOLUME-MAGNITUDE | continuous | +53.9291% → +48.1209% | 5.9989% → 6.2197% | 1909.04 → 1881.74 | 1208.92 → 5918.71 | [6fd9901e86eb](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-TREND58-VOLUME-MAGNITUDE-continuous.json>) |
| TREND58-VOLUME-MAGNITUDE | cash_start_2020 | +6.8388% → +6.1845% | 2.9737% → 3.0655% | 296.80 → 286.81 | 163.65 → 812.02 | [ea103030dbdf](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-TREND58-VOLUME-MAGNITUDE-cash-start-2020.json>) |
| TREND58-VOLUME-MAGNITUDE | cash_start_2021 | +4.3755% → +3.6342% | 4.6198% → 4.7630% | 275.55 → 270.51 | 177.09 → 880.58 | [402f7e1a1456](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-TREND58-VOLUME-MAGNITUDE-cash-start-2021.json>) |
| TREND58-VOLUME-MAGNITUDE | cash_start_2022 | +0.8333% → +0.4030% | 7.2792% → 7.4846% | 235.57 → 235.59 | 113.04 → 564.67 | [84f6dbf7f002](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-TREND58-VOLUME-MAGNITUDE-cash-start-2022.json>) |
| TREND58-VOLUME-MAGNITUDE | cash_start_2023 | +4.6265% → +3.8776% | 3.4035% → 3.5848% | 326.44 → 326.39 | 185.43 → 924.31 | [f4d8d9800688](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-TREND58-VOLUME-MAGNITUDE-cash-start-2023.json>) |
| TREND58-VOLUME-MAGNITUDE | cash_start_2026 | +4.5830% → +4.1878% | 2.9371% → 2.9394% | 220.00 → 220.00 | 98.79 → 493.97 | [74378149e612](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-TREND58-VOLUME-MAGNITUDE-cash-start-2026.json>) |
