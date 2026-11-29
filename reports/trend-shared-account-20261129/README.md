# 趋势回放和核验的行情复用

四格同输入 A/B 从提交到完整验签合计 **1,009.46 → 653.39 秒**，节省 **35.3%**。每臂从空仓新建 87 个账户，696 张对应账表逐字节一致，包含成交、持仓、日现金、净值、公司行动、目标、决策及执行合同。完整账户审计和签名评价一致。

旧趋势引擎在每本账开始时按交易日重建行情索引。审计还重复转换日期、构建行情键，并在每个交易日为成交和持仓缺省值创建空表。新版在已验字节的 `89659f2e…` 账户引擎上准备这些只读视图。同一回放或核验进程内，同一已准入行情对象只准备一次。基准的实际执行行情和桥接核验行情分别取各自的索引。

每个角色和情景均用实际的当日现金、持仓和成本生成订单并撮合。原合同保留日线拦截规则，开盘修订继续核对首笔成交代理、已知停牌和方向价格带。服务仍先审计回放产物，再由独立进程重新形成信号、从持久化账表核验现金和交易，并逐角色签发。兼容层保留对原引擎完整字节的验证，查到其他原始引擎则沿原程序执行。

优化接在通用历史趋势载体 `LegacyTrendCampaign` 和独立服务的来源复原入口 `t43_reconstruction`。使用这两条入口及同一冻结引擎的准入策略，普通提交即可自动使用。标准 `SignalTrend` 使用自己的 `PreparedQuotes`，`trend_deployed_base_v1` 已准备逐标的行情并按内容复用纯组件扫描。原生包验收的 Source85 旧基准有单独的兼容入口，本次实测覆盖上述两个载体。

## 验证口径

两臂固定相同的定义、来源、引擎、真实部署 Base、原会计和情景合同。在独立的 `trend-perf` 工程队列串行提交，使用自然 NAS 读缓存。客户端计时覆盖提交、回放、核验和全部账表读回。回放、核验和进程放置取自各阶段的服务签名检查点。两臂各新建所有资金账户。A 取原安装，B 取包含行情复用的主干构建。主干包含先前合并的 FIRE68 来源复原代码，实测四格均走趋势账户路径。[冻结计划和输入摘要](<//FNOS/backtesting_archive/quant_research/tests/shared-first-compute-20261129/trend/measurement-plan.json>) · [核验产物归档索引](<//FNOS/backtesting_archive/quant_research/tests/shared-first-compute-20261129/trend/comparison-evidence-index.json>)

| 策略与周期 | 每臂新账 | 回放 A → B | 核验 A → B | 提交至读回 A → B | 墙钟节省 |
| --- | ---: | ---: | ---: | ---: | ---: |
| TREND58 原合同 2024 | 24 | 98.47 → 57.76 秒 | 42.65 → 31.10 秒 | 148.48 → 94.77 秒 | 36.2% |
| TREND58 开盘修订 2024 | 24 | 96.56 → 58.78 秒 | 38.45 → 26.56 秒 | 140.91 → 91.01 秒 | 35.4% |
| T45 债券策略 2024 | 15 | 79.19 → 55.51 秒 | 31.80 → 22.74 秒 | 119.52 → 85.01 秒 | 28.9% |
| TREND58 原合同连续期 | 24 | 433.45 → 282.42 秒 | 157.91 → 91.95 秒 | 600.56 → 382.59 秒 | 36.3% |

两臂均为本机 `engineering` 环境，由一个 worker 串行执行。回放和核验使用相同的性能核心范围并退出节能调度。账表和评价以完整验签读回为准。连续期新版回放子进程一次观察的私有内存为 2.32 GiB，核验子进程为 2.44 GiB，均为阶段中的观察值。[包含阶段用时、CPU、账表行数和签名的逐格对照](<//FNOS/backtesting_archive/quant_research/tests/shared-first-compute-20261129/trend/comparison.json>)

| 周期 | A 运行 ID | A 签名产物 SHA-256 | B 运行 ID | B 签名产物 SHA-256 |
| --- | --- | --- | --- | --- |
| TREND58 原合同 2024 | `14110c757d5441ae9da85b09c03ea287` | `213f96e0359f66cfca3dbe856e90d2226b30cba82a38139ddd04bee9f9260edb` | `d765a903e9494c39b4fba1fb48034949` | `8104275320dadb39b4177c4ef7922d5c708d1e6bb492c75484917b445bd89756` |
| TREND58 开盘修订 2024 | `eb0afd4785324bb792a602f0f9f237d2` | `eafd5616001c230d92959189629657e0f2c57b7c477335d270ef48b85e3f4617` | `8bf6d757681b4f4eaca0a57a23db7619` | `b30c3f9f0b70dd566e0522930633d127f3cdf55c5643a98e67da7d312689bf87` |
| T45 债券策略 2024 | `89b84028a8644b9a9c46b7f995200912` | `54b65a21486827b062a3ae725742032b1d747fc3a9541364fa9b81c4f5b6316f` | `357cc2e1262d44a6974e462ed503e6f8` | `38055268c34c068f0c5be1107c7761064e782d34c82f006564b745b2bbd65dc4` |
| TREND58 原合同连续期 | `3aead55cab5348cf950ef8a8bcafad00` | `7d7f2fc0c6a94351e90091964f469481d9dffe719fe0ef1aa535053d3b204858` | `3a5962b424594cb4927f8a958046a0b3` | `6fe3df38b42a99cb9ade73237163b257fcb107d5a2e8f2b37fe41eea9cdf026a` |

## 已安装的普通入口

`salvage` 已切到 `salvage-02`，`t43-salvage` 已切到 `t43-salvage-05`。两实例使用与 B 相同的构建 `5c8a973dcd1d3e40551ff5cccec267e130742d504ac23ebdc3d5168203b16df3`，对应源码提交 `74d9913fe`。计划清单分别为 16 和 17 格，逐字段比对一致。各自的 API 和串行 worker 已确认运行。原 TREND58 两版、T43 和 T45 的四份历史签名通过新版客户端完整回读。中央任务继续引用已有签名结果。相关测试 49 项通过。[实例切换及旧回执读回](<//FNOS/backtesting_archive/quant_research/tests/shared-first-compute-20261129/trend/ordinary-deployment.json>) · [salvage 安装快照](<//FNOS/backtesting_archive/quant_research/tests/shared-first-compute-20261129/trend/salvage-02-snapshot.json>) · [t43-salvage 安装快照](<//FNOS/backtesting_archive/quant_research/tests/shared-first-compute-20261129/trend/t43-salvage-05-snapshot.json>)

按登记策略选择实例，查询已准入的试验 ID 和定义摘要，沿常规 `submit`、`status`、`verify` 流程执行。新策略沿各自来源、资金及执行合同准入。[普通服务入口](../../ops/backtest_service/README.md)

```powershell
$env:QR_BACKTEST_INSTANCE = 'salvage'
./ops/backtest_service/client.ps1 plans --lane trend_following
$env:QR_BACKTEST_INSTANCE = 't43-salvage'
./ops/backtest_service/client.ps1 plans --lane trend_following
```

验收后已确认对照队列为空，并停用临时 `trend-perf` 的接口和 worker。A/B 回执、公开验签读回和两版安装仍可从上方归档索引追溯。后续研究使用上列两个常驻实例。
