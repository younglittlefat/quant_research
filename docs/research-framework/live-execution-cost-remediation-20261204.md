# 实盘执行成本校准与回测重算

2026-12-04。验收范围覆盖新框架中已完成并可追溯的账户比较，按中央当前交付确定分母。先验证趋势 ETF，再逐一处理其余账户引擎。当前记录为修复规格，实跑结果随签名回执补入。

## 问题与证据

同花顺共享账户 2026-05-08 至 2026-12-04 13:06 共 123 笔去重成交委托、329,589.30 元，其中 82 笔与自动执行回报或券商委托匹配。81 笔可同时取得委托与成交金额，分别为 222,080.90 元与 222,070.30 元。39 笔只有历史信号归属，2 笔属于人工清仓。当前缺 6 笔费用交割、4 笔原始开盘报价。

117 笔交割按实际资金变动逐笔对至分，手续费 575.00 元、印花税 5.88 元、过户费 0.50 元、清算费 0 元。未见单列服务费。115 笔收费成交均为 5 元，匹配自动委托的单笔成交额中位数为 844.75 元。以该单额折算，5 元约为单边 59.2 bps。511260.SH 两笔已交割买单为零费，样本不足以认定所有债券 ETF、历史或卖单均免费。另有九笔 15.30 元无用途标签的银行股非交易扣款，疑似红利补税，单列待核。

趋势 ETF 的 38 笔委托匹配样本按金额加权，开盘不利偏差为 23.86 bps，59 笔含信号账本归属的样本为 10.41 bps。28 笔有开盘和盘口的趋势样本中，开盘至报价中间价、半点差、成交相对买卖一分别贡献 +18.43、+6.01、−5.75 bps。金额分母统一使用原始开盘价乘成交量，买入涨价与卖出跌价为正。该观察来自已成交委托，有时间、策略与样本选择限制。行情基准为 NAS `instrument_daily` 原始价，成交、费用及委托归属取自 `ths_trade_history`、自动执行回报和盘后对账，日期与委托号并用去重。

汇总图展示不同成交金额下的显性费用，以及三组实盘成交相对开盘价的偏差。橙色虚线标出修复前的普通和压力滑点。 [实盘费用与开盘价偏差](../../reports/live-execution-cost-20261204/live-fees-and-opening-price.png)

## 新执行版本

1. **趋势日线代理。** 固定 `trend_live_daily_20261204`。原始交易日开盘价仍作价格参考。普通情景单边 25 bps、成本压力 50 bps、延迟一个交易日情景单边 25 bps。25 是向上取整的实盘差异敏感性档，50 是加倍压力。兼容旧合同的 5/10/5 bps 账表作为配对基线。两边使用同一源、目标模型、形成日、初始状态、原资本、角色和会计规则。订单量及持仓可以随同一模型在新账户状态下内生变化。
2. **盘中复放。** 先盘点有时点与授权证明的 ETF、股票成交或可执行报价。数据完整后用 09:35 及冻结重试时点回放，按实际价格带、盘口、剩余量和成交证据处理。报价为买卖一时仅建模余下摩擦。缺覆盖的历史周期继续使用已标明的日线代理，不能混用次日收盘、指数分钟或 ETF 参考净值补成交价。采用时须另有执行版本与逐格覆盖记录。
3. **显性费用。** 继续保留各冻结合同的佣金下限和适用法定税费。核到券商收费单、适用产品与有效期后再引入按品种和日期的费用规则。两笔 511260.SH 的零费作为单证券、已知日期的验证个案。AER 的 2/17 bps 保持原配对口径，按可证实的执行时点或产品单列版本。FIRE 的旧执行分支无价内滑点，新版本需要复放买卖并分别核验含提款、法定费用、分红税批次、现金及风险结果。其他市场及账户类型按本身数据和券商合同准入。
4. **订单门槛。** 500 元原门槛与 1,000/2,000 元普通微调门槛做独立对照。保持清仓及强制风险减仓的原路径。分别验证成交次数、显性费用、持仓偏离、收益和回撤，避免把门槛变化与价格模型变化混为一项。生产交易规则的采用沿原实盘点名合同。

FIRE 首批新版本 `fire_live_daily_20261204` 适用有完整冻结来源的首次现金起账服务计划。实盘银行股样本没有估出稳定的金额加权不利偏差，普通及延迟使用 5 bps、压力 10 bps 作为日线敏感性。佣金采用原 10 bps 比例与 5 元下限，压力情景加倍比例佣金与价差，法定税费和下限按原生效日规则单独计算。价格超出已冻结价格带拒单。试跑先取 FIRE69-03 的 2020 独立账户和 FIRE66-01 的 2026 独立账户，分别覆盖机制暖身期及生效期。两组使用各自原分红、权益、提款规则、真实 Base 及全部控制。

趋势订单门槛试验使用第 63 轮 2026 年度的同一原始输入，与已登记的 25/50 bps 开盘代理账户做配对。对原政策已经允许的委托，在形成日收盘按股数乘原始收盘价，分别应用 1,000 和 2,000 元最低单额。全卖和原规则识别的强制风险减仓豁免。撤下的普通单随以后形成日的实际现金与持仓重新计算。原政策的撤单历史和目标权重沿用各角色自己的版本。先比全部角色的成交笔数、费用、净值和回撤，再据是否少付费用而失去有效调仓决定是否继续至其他周期。

## 全量盘点、验收和交付

- 分母由中央收口记录、当前 `result_ref` 和独立服务已签回执交叉取得。每格保留 lane、原 task/trial、候选、真实基准、控制、周期、情景、当前结果、服务和文档引用。旧安装目录仍可提供签名证据。可运行计划、夹具、性能 A/B、未完成比较及退役补录单独登记。受替换的旧回执作为溯源，原比较只计一次。
- 先通过纯账户手算与独立审计，覆盖买卖方向、价格与费用分项、整手、现金约束、停牌和方向限制、最低费用、异常政策拒绝，以及旧引擎默认输出一致。部署有独立 NAS 工程根、队列及签名。先一格实市场、有真实基准和控制的服务端完整跑通，再补连续及七个独立年度，再按账户模型分批。安装、回放、独立核验、归档、验签和采用分别记录。
- 正式服务按新试验身份登记并沿原客户端提交。原有等价替换入口只接受冻结合同一致的复测，新费用比较以新版本并列。完整验签包括独立账户起点、角色、成交/现金/费用/持仓/NAV 和审计、SHA 与实际 NAS 对象。恢复沿原幂等键及运行编号。
- 每个策略按原评价函数输出前后累计净收益、最大回撤、显性费用、滑点、成交及未成交量，按原单位比较 NAV、现金流和基准差距。文档保留引用的历史口径并加新版本比较，当前摘要以已验证新账为据。无签名或少任何应有角色的格记录实际障碍。费用校准及重算是工程验收，不产生新的样本外结论。
- 首算串行使用现有服务 worker，提交前冻结计划摘要、工作量及测时边界。预算以首格的金融回放、独立核验及 NAS I/O 实测展开。复用同合同同输入且已验的账号。清理只处理本任务的临时文件，先核正式取回与引用，不能直接清理的移入 D 盘 cleanup 并留路径映射。

## 盘点与首格验收

中央当前有 152 个任务头，AER 48、FIRE 47、趋势 42、FSTA 8、EMN 6、A 股现金分红 1。已完成研究 scope 的原比较数依次为 231、227、1,009、96、15。股息按自身发布流程已有 119 条完成交付及 7 条受阻。退役历史任务中仍有当前引用指向后续采用的签名复测，须逐格判断，不可按任务状态整批排除。旧安装留有已签结果，当前活动指针不是已签结果库存。

中央交付冻结库存逐任务和比较去重后含 6,610 个完成结果键，包含重复历史用途、2,358 个非退役结果键及后来已签接替的记录。这是候选分母，须映射到真实可重算的同合同资金账户后再计重跑进度。冻结 SHA256 为 `d9c6588ad72cd487e539757933e2a77b7ef649451a67c5d859be07be1aafa8e7`。 [中央当前交付库存](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-20261204/central-current-delivery-inventory.json>)

已识别的趋势第 63–85 轮为 23 轮、119 个候选、952 个候选周期比较、184 个服务作业、11,664 个逻辑账户。更早的趋势归因库存含 949 份真实市场候选比较、2,792 本去重账户，须与最新中央引用逐格去重。NAS 的 `index_minute_bar` 和 `etf_iopv_intraday_history` 各零行。原 AER 工程核验中，用现有凭据探测历史 ETF 分钟接口得到权限不足。已归档的少量个例只能证明该个例。 [早期趋势库存](../../reports/research-cdab46635a09472aa03db9f6cd0ec2ef/trend-attribution-registry.json) · [ETF 分钟权限回执摘要](../../reports/aer-cohorts-v1/source-and-funding-review.md#来源分级关闭边界与恢复)

第 63 轮的 2026 年度独立账户已完成。旧、新两组各 54 账全部验签，36 张形成目标和形成回执逐表一致，99 组同情景配对指标由原净值重算。环境为 `engineering`，旧运行 `4f082894aee34901aed915e2ce1d44f6`，签名产物 `f96001bf75f063c1c1169591ad2bd2f5310fddc175dfe9119f353047e912abed`。新运行 `e2d38e5669194a468155adf1650c225e`，安装版本 `live-cost-20261204-58de89505`，构建 `fe4e4758bb2e41f4aef9bfe8da9fe6f066181779659bf30e387ec26cb3be0e0b`，签名产物 `17f79c8f3d0290d8d81baedc245f3dfcd1c50368b6478dbcac5d53a4517e0f4e`。逐角色三情景金额和比较见 [NAS 数值对账](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-20261204/ts63-cash-start-2026-comparison.json>)，SHA256 为 `17cd9f5fd54bcb70353e0311d7eb1466aa46e6001e76765b9f5f98cdcfb7af9a`。

普通情景下五个候选有四个受到影响，累计净收益下降 0.2081–0.5179 个百分点，2026 年度空仓的 TS63-03 仍为零。真实 Base 由 −15.8439% 降至 −17.9502%，TREND58 由 +2.3791% 降至 +1.8922%。T43 参照由 +0.1850% 转为 −0.0652%，成交笔数由 44 变为 45。成本冲击改变账户资金状态和后续可买整手，收益及回撤变化须从逐日账取得。 [五候选全周期前后表](../../reports/research-cdab46635a09472aa03db9f6cd0ec2ef/README.md#实盘执行成本复测)

T43 与 TREND58 的旧服务采用各自原始开盘合同，复测固定相同形成、原开盘约束和资金，只改价格内不利偏差。中央当前交付共 16 格、288 个逻辑账户，冻结 SHA256 为 `365460439140f75401a4a41b0eebeb072fbbe95c48d970219f5918a6cbcd4835`。TREND58 的代表格在 2026-09-30 截止，累计净收益由 4.5830% 降至 4.1878%，佣金均为 220 元，价格内滑点由 98.79 元增至 493.97 元。24 个逻辑账户在 `engineering` 独立验签，旧运行 `b95b5101ea714a28b402db8f3dd7294f`，新运行 `fe16ea43f5574cd88d7789c91e823ef6`，构建 `184965ae8218707accb9e2c9d54d632d3bb6971595435299895fb2aca4d83c2e`，新签名产物 `228da421202429b7eafc3bbec4f0d6f47aef27dad7643a5ffc738b56aa752c1a`。 [代表周期对账](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/LC-TREND58-VOLUME-MAGNITUDE-cash-start-2026.json>) · [全批冻结清单](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/trend-historical-current-inventory.json>)

上述 16 格均已验签并完成账表配对。普通连续账户中，T43 累计净收益从 43.6233% 降至 39.9236%，TREND58 从 53.9291% 降至 48.1209%，两者最大回撤均小幅加深。 [逐策略和周期](../../reports/live-execution-cost-20261204/trend-history.md)

中央交付中另有 47 个采用历史原生账户重放的趋势计划、909 个逻辑账户，已冻结独立清单，SHA256 为 `1b601c011f9f35715e86c564fff401323f1ccab6bcb0e580542b5eb812d3f9f5`。准入保留原计划，并只向已核验的日线内核传递新价格参数。TREND61-LIQUIDITY-RECOVERY 的 2026 年度 24 个逻辑账户通过独立验签，普通累计净收益从 3.5609% 降至 3.0339%。环境为 `engineering`，旧运行 `265d0b77594a46fc88334b2b387d8313`，新运行 `89d036fc338d4b6683b8abfc396c41e5`，构建 `55b56299d58ad973c2d471cf331c65f966569484d53e4f89d07865d6e4367285`，签名产物 `3301646e3e52d2b93858b888f2b975b0936afdf2b98338e3727f686bc28cfc71`。 [原生趋势清单](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/trend-native-historical-inventory.json>) · [代表周期对账](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/LC-TREND61-LIQUIDITY-RECOVERY-cash-start-2026.json>)

47 格全部完成签名配对。TREND62-CONFLICT-PRICE 的 2020 旧结果已移至内容寻址目录，首跑 `16900c440aa84f53ade05ab00f84897d` 因旧读取目录缺索引失败。恢复时补齐原 SHA 的结果和信号源码，并要求在旧费率下逐表复现才接受新成本账。新运行 `79bb195626ed4182836c9c05abd643c8` 在工程构建 `1cd76682ca192788d39e5ddd54e8b72b235c977979980bd0ce9054d478ca69ed` 通过 21 个逻辑账户和原账核验，签名产物为 `029e98e4abe5fad32a276c1f6b2694821eab5907d0558fbc1a1de8241e4d2d6e`。普通累计净收益由 1.1157% 降至 0.1999%。 [原生趋势逐格对照](../../reports/live-execution-cost-20261204/trend-native-history.md)

首格阶段失败保留于安装记录。Windows PowerShell 5.1 缺 `Path.IsPathFullyQualified`，已在共同无窗口入口改用路径根检查并成功启动两项隔离任务。队列表初始化前的提交返回 503，初始化同一命名空间后用原幂等键提交，未创建重复运行。

趋势第 63–85 轮的 184 个作业已全部准入并下发，由独立队列中的一个 worker 顺序执行。重跑库存 SHA 为 `431619cf7a4ce4e62401583006747d806e26999301b81351c5acd3d433aeaa87`。第 63 轮八个周期、432 个新逻辑账户已完成完整前后对账并写入原报告。批量接回每格重验两组签名、原始输入、账表、固定形成和配对指标。每轮八格都核齐后再向研究报告写入全周期表。 [冻结趋势清单](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-20261204/trend-signed-r63-r85-inventory.json>)

第 63–85 轮 184 个作业均已验签、前后对账并回填 23 份研究报告。119 个候选的 952 个普通周期配对中，942 个净收益下降，10 个持平，30 个由正转负。累计净收益变化的中位数为 −1.12 个百分点，最大回撤深度变化的中位数为 +0.18 个百分点。汇总 SHA256 为 `16ce3b6d563718c2cc9d9dd51fbfdd19dd0f589659d07fc7c8880bed53310cf8`。 [签名配对汇总](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-20261204/trend-verified-summary.json>) · [23 轮逐策略报告](../../reports/live-execution-cost-20261204/README.md#研究报告)

第 83 轮的 2021 年对照文件写完后，目录登记曾因连接中断缺失。已沿原运行重新验签并重建对照，确认原文件逐字一致后完成归档，随后回填第 83 轮报告。接回程序以存储目录验证对照是否完成。 [该格的完整前后对账](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-20261204/LC-TS83-cash-start-2021.json>)

第 75 和 76 轮的真实 Base 在新成本下累计净收益都从 +0.32% 转为 −13.02%，最大回撤从 21.79% 加深至 24.21%。TS75-01 因基准回撤加深取得两项相对优势，自身回撤也从 22.40% 加深至 22.88%。TS76-03 在两个版本都空仓，因真实 Base 转为亏损而通过这两项数值比较。策略采用时应结合其自身持仓与成交。 [第 75 轮](../../reports/research-28e6867cab3943bd90f7933b24915169/README.md#连续账户相对真实基准的变化) · [第 76 轮](../../reports/research-e8666d4a3fc3407a8e80bb2b1b007c5e/README.md#连续账户相对真实基准的变化)

## FIRE 试跑

试跑环境为 `engineering`，安装 `live-cost-fire-20261204-3b0c2f5d2`，构建 `7b7e20ffce1da42aadfc5bd14f37e3b4369869d47c7265c909d5479a0b78c8cc`。FIRE69 和 FIRE66 每格旧、新各 26 个逻辑账户完整验签。各自去重后 10 和 20 对实际形成文件逐表一致，现金、价差、手续费、提款和同日期比较指标由账表复核。

| 周期 | 旧服务运行 | 新服务运行 | 新签名产物 SHA256 | 逐角色前后 |
| --- | --- | --- | --- | --- |
| FIRE69-03，2020 | `556552c034b94b0f9b36d0639f722b84` | `87095a07bcd3455b943821144e293ef8` | `898d41e58c5dad9392f813121e00503aa5aee41d2f4d5b0ed4d1191e975555cc` | [完整对账](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/FIRE69-03-cash-start-2020.json>) |
| FIRE66-01，2026 | `4deada9aca7f4323837c8d3b78021e0f` | `2d0a14030e1d41eaaaa46e2e38cd9e8c` | `0a92fff273fffffbb416b2e69282ed04a6fdb2159fc5c04f77f367e9ea488b41` | [完整对账](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/FIRE66-01-cash-start-2026.json>) |

候补服务签发的 66 个首次现金起账计划已全部下发，共 1,656 个逻辑账户。另有 FIRE53-04 的五个首次现金起账计划已下发，共 105 个逻辑账户。五格清单 SHA256 为 `d3ffab8248f21bc5d438b6e5917dfb893318c7b3ed75e601338e5cca08e28fe0`。 [候补冻结清单](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/fire-signed-fresh-inventory.json>) · [FIRE53 冻结清单](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/fire53-five-fresh-inventory.json>) · [候补逐策略效果](../../reports/salvage-reserves-fire-20261129/README.md#实盘执行成本复测)

原合同等价核验的 FIRE 历史计划使用 `fire_historical_cost` 独立入口。准入以旧签名、旧计划和旧产物为锚，重新核验全部形成表和交易日，按新成本独立审计每个账户，并重算旧账及新账的配对指标。原合同核验入口继续要求全部旧账表一致。FIRE53-04 的 2024 年度 21 个逻辑账户通过独立验签，累计净收益由 18.4782% 降至 18.2340%。环境为 `engineering`，旧运行 `76f01b94478a4fb69260ff0dc67f11ad`，新运行 `fd40c8c51688447b88fc33a49840e120`，新构建 `e16153b4e3554da40795666a77c4e7bfa89d0af9c9a80ababbf5e65d66f9840d`，签名产物 `0cf10ea9ff3799a2e13f06bd779ef61bffc2264f74ec6f6b42d8b0d93b3c3554`。 [逐角色账表对照](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/LC-FIRE53-04-cash-start-2024.json>)

以中央当前报告的结果引用、签名产物与保留安装交叉确认，冻结了 100 个历史作业、2,345 个逻辑账户，涵盖原逐期 FIRE 88 格、FIRE80-01 八格及较早选定历史四格。历史结论仍可沿原签名回读。冻结清单 SHA256 为 `5b0dc4dcd55889029537b6f68c29105cedaf20c051fd230e2c9e73e230535b65`。 [历史 FIRE 冻结清单](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/fire-historical-current-inventory.json>) · [历史候补逐策略结果](../../reports/live-execution-cost-20261204/README.md)

首批保留了三类失败。FIRE80-01 和部分 FIRE49-02 的旧结果文件已迁至 NAS 内容寻址目录，原计划的只读目录缺少这些对象，已按原 SHA 读回代表文件。FIRE43/FIRE44 部分旧账的技术关联按旧凭证核验，新账的独立成本审计按新账户核验。FIRE68 的提供者继续接收与形成证明相同的原执行描述，复测费用和原服务身份由新签名计划绑定。修订安装及其重跑使用独立作业，保留首次失败的运行编号及日志。

首批 100 个历史作业已全部验签并完成前后对账，69 格直接签发，31 格在修订安装恢复。涉及 20 个策略，普通净收益全部下降，中位数下降 0.16 个百分点，最大回撤深度的变化中位数为 +0.03 个百分点。恢复清单覆盖 831 个逻辑账户，SHA256 为 `067f93e4ab71a86c590ccbeef4642bafbf24cf82a227c37aeac1042f095ef2ac`。 [最终恢复清单](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/fire-historical-recovery-inventory-03.json>)

71 个首次现金起账计划全部验签并配对，普通情景的累计净收益全部下降，中位数下降 0.17 个百分点，最大回撤深度的变化中位数为 +0.04 个百分点。两批共 171 个普通提款情景，已付提款均与各自旧账相同。FIRE80-01 已在修订安装签发并对账，旧运行文件和失败摘要保留于清单。 [FIRE53 逐策略收益](../../reports/salvage-fire53-20261129/README.md#实盘执行成本复测) · [历史恢复结果](../../reports/live-execution-cost-20261204/fire-history-recoveries.md)

## 同费率复跑和订单门槛

AER232-04、AER235-02-R2 保留 2/17 bps 单边日线代理及原佣金。从已登记的十六格重新提交并验签，共 216 个逻辑账户。旧新配对指标和 1,512 张资金账表一致，账户标识按对应签名映射。连续账户两候选的累计净收益分别为 66.7991% 和 55.7053%，变动均为零。对账 SHA256 为 `70388d180d1b83723a2ca03fe8ad2d99b2373035052f47c3a3ca9f962d29c9e4`。 [AER 复跑与当前收费边界](../../reports/research-45033db8c56d4c69964c347c5d90aaf2/README.md#实盘成本核对后的同条件复跑)

中央当前签名的其他市场历史计划共有 84 格、1,339 个逻辑账户，分别为 AER 37 格、FSTA 26 格、EMN 21 格。原成本复跑使用同一计价、费率、对冲和市场来源，采用独立计算核对原策略的资金轨迹。FSTA08-04 和 EMN56-01 的 2026 年度代表格前后已完成 19 及 14 个逻辑账户对账，普通净收益分别为 −16.0499% 和 −7.6507%，前后相同。AER255-01 的 2024 年度首格因旧结果迁移缺少只读目录记录，补齐后 21 个逻辑账户全部验签，普通净收益 8.4708%、最大回撤 1.1517%，前后相同。三格的比较使用 `engineering` 构建 `954d1817489a0735651936f1eb106c30f1645436f55f960bb9406d2cd5ffcae2`。冻结清单 SHA256 为 `bd73da2288ff5ccdd8c8182eb0426cd0a02422e4250ff7436e54bf38f3afdf09`。 [冻结清单](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-original-restored-20261204/same-cost-historical-inventory.json>) · [原成本逐策略对照](../../reports/live-execution-cost-20261204/original-cost-control.md)

A 股股息中央当前 119 条完成引用来自一份首轮交付及 25 个搜索批次。按原签名冻结 26 次复跑、9,184 个逻辑账户，另纳入双 ETF 独立报告的五次、480 个逻辑账户。原计划的交易费率、资本、盘口容量、税款和估值限制均进入逐表核验。现有实盘样本不足以独立估计这些合同按产品、规模和成交时点的代理。两份清单 SHA256 为 `955ba3ef566c9a55f9a04a87ae49496861efd59df830d6f794c6ad25ec4dcb91`、`4120b89c325bd67e5fbb858d9ac949301afc581f147867a58253dd3b7efbcd64`。 [逐策略复跑](../../reports/live-execution-cost-20261204/dividend-original-cost.md) · [首轮与搜索清单](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-dividend-same-20261204/dividend-same-cost-inventory.json>) · [双 ETF 清单](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-dividend-same-20261204/dividend-core-same-cost-inventory.json>)

趋势 1,000 与 2,000 元门槛的两个年度作业均在 `engineering` 独立验签，各 54 个逻辑账户。构建 `f45adadaebad1d269cd8da07ceab622eafc00fc1cad7ea1498544797139c9a36`。前者运行 `ec6bfbe5c0c34b76924d89a69f116a29`，签名产物 SHA256 `44d13c3743e37ced5f2fcf6f27f3ec2146e9f80af52d5cbc32b1e1ae26f2e61b`。后者运行 `e8f7bf16e0d14a91886bd4f0f8b33fc1`，签名产物 SHA256 `c4ffc96b7f3c275929679187947090c5ce765400582590b98678f792ac525261`。两次均重新复核信号形成表与完整资金账。普通路径四个活跃候选中，1,000 元门槛只有一项净收益改善，2,000 元门槛三项改善，TREND58 两档净收益均下降。 [候选与基准逐项影响](../../reports/research-cdab46635a09472aa03db9f6cd0ec2ef/README.md#交易额门槛复测)

## 验证记录

独立服务、历史趋势和原开盘约束的组合回归为 71 个通过、1 个跳过。历史回读、FIRE 及执行成本修订的组合回归为 65 个通过、1 个跳过。看板历史接替套件首次运行在主分支和本分支都出现 10 项失败，原因是看板缺少 `a_share_dividend_income` 的显示名称。补齐映射后，看板和历史交付相关的 68 项测试全部通过，覆盖未加载概览、已加载概览、分红研究线查询和已有签名账表回读。

趋势整轮准入为全新试验默认选用日线新成本。已登记周期、原成本参考账和明确选定的原合同对照按相应冻结政策运行。八个周期必须共用成本，候选、各控制和真实 Base 的账户身份均绑定该政策，接回时校验签名声明和实际费率字段。准入、发布、真实 Base、签名接收和执行服务的组合回归为 81 项通过，新试验默认与冻结续跑的专项组合为 49 项通过。 [整轮调用](../../ops/backtest_service/README.md#趋势多候选同周期研究)

## 排队结果与剩余范围

趋势第 63–85 轮、中央采用的 63 个趋势历史格、71 个 FIRE 首次现金起账及 100 个 FIRE 已签历史作业均已完成验签和逐格对账。AER、FSTA 和 EMN 的 84 个已签历史格按原成本复跑并全部逐表一致，修订构建为 `954d1817489a0735651936f1eb106c30f1645436f55f960bb9406d2cd5ffcae2`。已核验结果链接回对应研究报告。 [84 格原成本逐策略证据](../../reports/live-execution-cost-20261204/original-cost-control.md)

当前库中仍有尚未完成资金和来源比对的较早趋势、FIRE、AER、FSTA、EMN 以及 A 股股息报告。FSTA 部分旧复权份额合同的真实整股成交来源仍缺，EMN 的多头与对冲成本需要各自的费率和可执行报价，A 股股息需要按股票与 ETF 产品确认费率适用范围。分钟行情的缺口继续约束盘中成交模型。

旧 `census-10` 的已批准计划与中央当前引用重新交叉后，有 397 个已完成任务的历史计划具备逐一相同的原 `result_ref` SHA，尚缺针对当前版本使用的完整签名底账。分布为 AER 40、FIRE 56、FSTA 254、趋势 47。FIRE 的 56 个计划还需冻结原账只读目录，FSTA 有 156 格原结果已离开原路径。计划通过首格独立重放和对账后才用于批量签发。对照中另有退役记录保留历史证据，只有当前采用的引用进入当前重算。 [中央当前交付库存](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-20261204/central-current-delivery-inventory.json>)

补充范围的四个 2026 代表格均已签名。原成本对账中，AER255-04 的 21 个逻辑账户一致，普通收益 1.0679%。FSTA02-02 在复核旧账两种审计表示后，19 个逻辑账户全部一致，普通收益 −15.6200%。趋势与 FIRE 重计价分别完成 21 和 36 个逻辑账户，普通净收益为 −3.1810% → −5.1402% 与 2.7793% → 2.6635%。 [趋势补充对账](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-recovered-20261204/LC-TREND62-CONFLICT-PRICE-cash-start-2026-ORIG-comparison.json>) · [FIRE 补充对账](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/LC-FIRE80-03-cash-start-2026-ORIG-comparison.json>)

补充作业基线通过原资金账表核验后独立签发。已取得基线签名的趋势和 FIRE 作业按原周期与角色重新计价，其余市场接回原合同对账。后续签名及失败原因沿各批工程日志保留。 [AER 批次](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/aer-follow-20261204/scheduled-launcher.stdout.log>) · [趋势批次](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/trend-follow-20261204/scheduled-launcher.stdout.log>) · [FIRE 批次](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/fire-follow-20261204/scheduled-launcher.stdout.log>) · [FSTA 批次](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-fsta-originals-20261204/dispatch-20261204/scheduled-launcher.stdout.log>)

补充 AER 40 格全部完成原成本验签和逐表复现。两次内存不足分别影响 AER255-02 的 2022 格和 FSTA11-02 的 2024 格，关闭本任务已结束的工程服务后沿原运行编号重试。AER 格已验签并接回。逐份检查最先准入的 14 个趋势目录，其补充目录均未增加原档案索引。其余已具完整原档案索引的趋势计划直接用原目录，历史信号代码、实际资金账和签名验证继续逐格执行。 [AER 补充逐格结果](../../reports/live-execution-cost-20261204/original-baseline-aer.md)

补充 397 格的原比较、原结果、获准计划和提交键见下表。股息的 31 个原成本作业已全部验签并逐表对账。[股息逐策略结果](../../reports/live-execution-cost-20261204/dividend-original-cost.md)

| 补充基线 | 格数 | 冻结清单 SHA256 |
| --- | ---: | --- |
| AER | 40 | [`17d37392dec09a061973a04a9fc79f572fad1129b398954dcb86bd1a2375e12c`](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/aer-first-baseline-inventory.json>) |
| FSTA | 254 | [`56d57d6b23e4ccf6958d0e93f4158e8d0e3cbb34c4f475392891ab4954997f88`](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-fsta-originals-20261204/fsta-first-baseline-inventory.json>) |
| 趋势 | 47 | [`c492dbad69c4cb3ca456f2e6f6e8dc83a19b68b4e98ddd87e2e03a3c08456e8b`](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/trend-first-baseline-inventory.json>) |
| FIRE | 56 | [`6c00cc95bcc1edf33c8b8a9def47a204513181f5bf5a9bc784cff05dc86fb761`](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/fire-first-baseline-inventory.json>) |

### 2026-12-05 补充复跑收尾

四个跟随任务均已正常退出，最后一批在北京时间 04:16 完成对账。按冻结清单核对 MySQL 终态，397 格原成本基线中 378 格已验签对账、19 格终态失败。FIRE 的 56 格和趋势有基线签名的 39 格均完成改价及前后对账。两批合计 473 份对账文件均已从 NAS 内容寻址目录按登记摘要读回，后续引用使用各格对应的签名回执。

| 范围 | 原成本验签 | 改价验签 | 终态失败 |
| --- | ---: | ---: | --- |
| [AER](../../reports/live-execution-cost-20261204/original-baseline-aer.md) | 40 / 40 | — | 0 |
| [FIRE](../../reports/live-execution-cost-20261204/original-baseline-fire.md) | 56 / 56 | 56 / 56 | 0 |
| [趋势](../../reports/live-execution-cost-20261204/original-baseline-trend.md) | 39 / 47 | 39 / 39 | I24-A03 的 8 格共用同一个缺少导出函数的历史依赖 |
| [FSTA](../../reports/live-execution-cost-20261204/original-baseline-fsta.md) | 243 / 254 | — | 6 格的源目录无法唯一定位候选，1 格缺少准入的旧账对象，4 格独立审计与原账不一致 |

成功格的 MySQL 阶段事件按摘要读回。最后完成的趋势改价批次累计回放 7,469 秒、独立核验 7,585 秒、封存 58 秒。回放与核验各占约一半，后续同负载提速应优先测这两段。阶段累加未计排队、失败和客户端读回。上述失败仍保留原运行 ID 与错误，后续恢复需要先闭合对应的来源或审计差异。[趋势任务日志](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/trend-follow-20261204/scheduled-launcher.stdout.log>) · [FSTA 任务日志](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-fsta-originals-20261204/fsta-follow-20261204/scheduled-launcher.stdout.log>)

小额调仓仍采用 500 元。以匹配样本的成交金额中位数计算，5 元最低佣金约 59.2 bps，高于趋势普通成交价代理的 25 bps。门槛试跑显示，少付佣金可能同时改变持仓路径和净收益，应按策略和账户规模验证后再调整。后续按委托号补齐目标金额、下单时点、到达买卖一、成交拆分、扣款和券商费率生效日，可分别验证执行时差、点差、佣金和其他费用。 [门槛试跑](../../reports/research-cdab46635a09472aa03db9f6cd0ec2ef/README.md#交易额门槛复测)

## 已留存的工程安装

下列包已归档并核对 SHA256。签名回执、正式账表和各安装的失败日志沿其工程目录保留。

| 范围 | 归档 SHA256 | 安装源码与计划 |
| --- | --- | --- |
| 趋势第 63–85 轮 | `414e8165d6f29177c542e754cac24a2a5fa22656de2a1c5060509525baed2211` | [184 格](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-20261204/signed-trend-release-184-plans.zip>) |
| T43 与 TREND58 历史账户 | `77916227b942685e1526e96e9edf0250692d7e0e435993895462771d12f2a6df` | [16 格](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-trend-history-20261204/signed-historical-trend-release-16-plans.zip>) |
| 原生历史趋势账户 | `88f3107cef571ce0c3cd67dbdacf29b39986dd8178f3b2059d2f0b2db6fdac07` | [47 格](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-20261204/signed-trend-native-release-47-plans.zip>) |
| TREND62 历史恢复 | `868510522e1882429bf928ce8827e47c10f75f04e9174f620276e27878e0e954` | [恢复安装](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-trend-native-recovered-20261204/signed-trend-native-recovery-release.zip>) |
| FIRE 首次现金起账 | `11fecad968a83094a87d64208eece048e127a63de6b7c149fde72a44c6643380` | [71 格](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-fire-20261204/signed-fire-release-71-plans.zip>) |
| FIRE 历史首轮 | `a33c01f4c6be0b78ed8280a3e0359c9e865a790a78f4d910a0e737946153c4bb` | [100 格](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-20261204/signed-fire-history-release-100-plans.zip>) |
| FIRE 历史恢复 | `41c5d9a8890bccc51caf247b43280d6de8c86b49e38740b19523f327adf56b5b` | [31 格](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/signed-fire-recovery-release-31-plans.zip>) |
| AER、FSTA、EMN 原成本复跑 | `ebcbd8dafb2487249e75454608a030712fc6c61f8bd2283c16d184928a885b56` | [84 格](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-original-restored-20261204/signed-original-cost-release-84-plans.zip>) |
| 股息原成本复跑 | `f36c3c5c9a3accdbb277281251cff85f98e630bacc1bf948ced0af32b2ba561f` | [31 格](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-dividend-same-20261204/signed-dividend-all-same-cost-release.zip>) |
| 补充 AER 基线 | `629307ed812e2a6005ef71bbb47ec2849be73f79be0569684298bdf9bb125352` | [AER 包](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/aer-first-baseline-release.zip>) |
| 补充 FSTA 基线 | `8065776b1ae882d7b7e502df930e1a62f4979095e4e1892e176df61736bf02ae` | [FSTA 包](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-fsta-originals-20261204/fsta-first-baseline-inventory.zip>) |
| 补充趋势基线 | `186028889106f1aa7d91b7bd27963aa975565d6fc4b1b5d3c78900a8fb802453` | [趋势包](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/trend-first-baseline-inventory.zip>) |
| 补充 FIRE 基线 | `729ec899c77d9c8a195ad6eff6abfa64e7f51be13108193ba50150e213eefbf9` | [FIRE 包](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/fire-first-baseline-inventory.zip>) |
| 交易额门槛 | `46c4e583521f3aecfa94b694417b0a5dc8bd685ce756d4321736431db09f5620` | [两格](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-20261204/order-floor/signed-order-floor-release.zip>) |
