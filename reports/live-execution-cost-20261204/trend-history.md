# T43 与 TREND58 的历史执行成本复测

已验签并核对 1 / 16 格。实盘成本仅改变原开盘价上的不利方向偏差，普通和延迟为单边 25 bps，压力为 50 bps。原候选、真实 Base 与控制共用各格政策。全部角色及压力和延迟数据可从签名对账读回。 [修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

| 策略 | 周期 | 累计净收益 原 → 新 | 最大回撤 原 → 新 | 佣金 原 → 新（元） | 滑点 原 → 新（元） | 对账 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| TREND58-VOLUME-MAGNITUDE | cash_start_2026 | +4.5830% → +4.1878% | 2.9371% → 2.9394% | 220.00 → 220.00 | 98.79 → 493.97 | [74378149e612](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-TREND58-VOLUME-MAGNITUDE-cash-start-2026.json>) |
