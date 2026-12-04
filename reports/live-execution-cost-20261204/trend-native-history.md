# 原生趋势账户的历史执行成本复测

已验签并核对 11 / 47 格。实盘成本仅改变原开盘价上的不利方向偏差，普通和延迟为单边 25 bps，压力为 50 bps。原候选、真实 Base 与控制共用各格政策。全部角色及压力和延迟数据可从签名对账读回。 [修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

| 策略 | 周期 | 累计净收益 原 → 新 | 最大回撤 原 → 新 | 佣金 原 → 新（元） | 滑点 原 → 新（元） | 对账 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| TREND-R5-DOWNSIDE-BUDGET | continuous | +44.8323% → +41.0935% | 5.7654% → 5.8411% | 1525.19 → 1514.88 | 697.34 → 3434.57 | [52597341b05b](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND-R5-DOWNSIDE-BUDGET-continuous.json>) |
| TREND-R5-DOWNSIDE-BUDGET | cash_start_2021 | +0.6647% → +0.2610% | 5.3827% → 5.4621% | 275.00 → 280.00 | 104.57 → 521.43 | [766c77da972c](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND-R5-DOWNSIDE-BUDGET-cash-start-2021.json>) |
| TREND-R5-DOWNSIDE-BUDGET | cash_start_2025 | +12.2742% → +11.7985% | 4.1309% → 4.1365% | 230.00 → 235.00 | 109.77 → 551.14 | [d8f27f321de7](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND-R5-DOWNSIDE-BUDGET-cash-start-2025.json>) |
| TREND-R8-TAIL-BUDGET | cash_start_2024 | +4.4412% → +3.9810% | 4.9930% → 5.0696% | 265.81 → 260.83 | 120.86 → 605.56 | [a07b101c15d1](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND-R8-TAIL-BUDGET-cash-start-2024.json>) |
| TREND-R8-TAIL-BUDGET | cash_start_2026 | +1.9221% → +1.7437% | 2.6298% → 2.6317% | 150.00 → 150.00 | 44.60 → 223.01 | [9bc6f6f5c48c](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND-R8-TAIL-BUDGET-cash-start-2026.json>) |
| TREND60-LOW-CORRELATION | cash_start_2024 | +4.4644% → +3.8398% | 4.2898% → 4.4960% | 208.66 → 208.65 | 162.04 → 809.32 | [6d63b9f5f68d](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND60-LOW-CORRELATION-cash-start-2024.json>) |
| TREND60-PATH-EFFICIENCY | cash_start_2026 | +0.5184% → +0.0984% | 3.8245% → 4.0130% | 175.00 → 175.00 | 108.04 → 538.40 | [0d48c9aa398a](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND60-PATH-EFFICIENCY-cash-start-2026.json>) |
| TREND61-CLOSE-VWAP | cash_start_2021 | +1.7560% → +1.3076% | 4.0596% → 4.0673% | 280.00 → 285.00 | 120.35 → 601.57 | [c7742073c4bb](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND61-CLOSE-VWAP-cash-start-2021.json>) |
| TREND61-CLOSE-VWAP | cash_start_2022 | +4.0906% → +3.5932% | 2.2013% → 2.2924% | 210.00 → 210.00 | 123.68 → 617.63 | [ad9c7bf7648c](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND61-CLOSE-VWAP-cash-start-2022.json>) |
| TREND61-CLOSE-VWAP | cash_start_2025 | +11.6536% → +10.9688% | 4.0940% → 4.0774% | 296.58 → 296.59 | 178.29 → 887.92 | [6dc0bc2e5bb5](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND61-CLOSE-VWAP-cash-start-2025.json>) |
| TREND61-LIQUIDITY-RECOVERY | cash_start_2026 | +3.5609% → +3.0339% | 3.3670% → 3.3697% | 215.00 → 210.00 | 126.98 → 634.53 | [8f9e13903c34](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND61-LIQUIDITY-RECOVERY-cash-start-2026.json>) |
