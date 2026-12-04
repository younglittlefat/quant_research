# FIRE 80轮：财政现金分解研究

本轮比较五项股息政策，检验相对增长、绝对增量、不减派收入、去现金跌价和三年现金底，是否改善真实 I9A3 Base 的收益、风险及提款后财富。定义、来源限制和验收见[需求](requirements.md)，历史依据见[前期调查](prestudy.md)。五项均属于同一家族的不同政策，不是五个独立机制。

<!-- fire-historical-live-cost-comparison -->
## 历史账户执行成本复测

在 `engineering` 环境已验签并完成前后对账 8 / 8 个计划。各行累计净收益和最大回撤取普通无提款情景，提款金额取对应普通提款情景。佣金下限与法定费用按冻结口径处理。各对照、压力与延迟的结果见每行的账表对照。 [修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

| 策略 | 周期 | 累计净收益 原 → 新 | 最大回撤 原 → 新 | 显性费用 原 → 新（元） | 新滑点（元） | 已付提款 原 → 新（元） | 新运行与签名产物 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| FIRE80-01 | continuous | +77.7312% → +76.7089% | 7.6437% → 7.6803% | 36492.55 → 36287.93 | 8183.37 | 293617.46 → 293617.46 | [`62eb69eaad26481bbef36c0874021f03`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-continuous.json>) · `e6d343cea4cb` |
| FIRE80-01 | cash_start_2021 | -0.1436% → -0.2660% | 4.9625% → 4.9887% | 4277.93 → 4362.37 | 1052.59 | 40000.00 → 40000.00 | [`fbd259f780df438da764ae73d3df06e5`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2021.json>) · `c934c79186b5` |
| FIRE80-01 | cash_start_2022 | +5.6487% → +5.5154% | 4.4277% → 4.4401% | 4156.68 → 4171.00 | 1047.73 | 40000.00 → 40000.00 | [`230f3d46d0324d03963d829181f80405`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2022.json>) · `cb2baf4669a6` |
| FIRE80-01 | cash_start_2020 | +5.0489% → +4.9145% | 4.9709% → 4.9768% | 6059.73 → 6035.84 | 1717.75 | 40000.00 → 40000.00 | [`f19ddae8f0e44dd48f51525668258282`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2020.json>) · `f5f954469405` |
| FIRE80-01 | cash_start_2026 | +2.9495% → +2.7932% | 7.6775% → 7.7139% | 4944.27 → 4939.20 | 1273.78 | 36666.67 → 36666.67 | [`812c07a9d7ae4fb19172362e4f2197ef`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2026.json>) · `1f3872043080` |
| FIRE80-01 | cash_start_2025 | +15.7875% → +15.6057% | 2.6516% → 2.7015% | 5425.77 → 5270.32 | 1252.93 | 40000.00 → 40000.00 | [`2a326bd8823c440b91dc17ae51961ef6`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2025.json>) · `fa8591e461a7` |
| FIRE80-01 | cash_start_2023 | +6.2962% → +6.1800% | 4.5145% → 4.5175% | 5026.13 → 4978.02 | 1205.72 | 40000.00 → 40000.00 | [`a30e7dfe62c84530b71610464c81ea56`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2023.json>) · `e531e7e0ece1` |
| FIRE80-01 | cash_start_2024 | +25.1525% → +24.9716% | 4.1786% → 4.1771% | 5845.06 → 5830.44 | 1444.57 | 40000.00 → 40000.00 | [`808df1bedd51427ea24960a70873869f`](<//fnos/backtesting_archive/quant_research/tests/live-execution-cost-fire-history-recovered-20261204/LC-FIRE80-01-cash-start-2024.json>) · `f1e475245515` |
<!-- /fire-historical-live-cost-comparison -->

## 范围与当前结论

FIRE80-03 的 2026 年度完成 36 个账户的原新对账。普通无提款账户累计净收益从 2.7793% 降至 2.6635%。该年度比较与下表的普通连续账户各自起账。 [逐角色资金账对照](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-historical-originals-20261204/LC-FIRE80-03-cash-start-2026-ORIG-comparison.json>)

每项均按100万元空仓，完成2020—2026七个独立年度和2020-01-02至2026-11-17真实连续账户。2026仅截至11月17日，不是全年收益。必要对照为真实Base、同池等权、反向排名、同源收入及旧D1/B2；普通、成本、T+2延迟、提款、提款成本沿原合同，反向控制仅普通账户。每项每周期31个经济账户，额外Base别名不计独立账户。

五项八周期账户及40格经济复盘中央登记已完成。公开task-progress确认N=M=R=5、复盘率100%、标准周期40/40、额外Base参考12/12且均已复盘，整体ready=true、无未绑定结果。五项均不支持替代每日Base。下表收益为连续账户扣费后的年化收益，回撤列为最大回撤幅度；年度是否领先单独列出，不能用连续账户代替独立年度判断。

| 候选 | 连续年化收益 | 最大回撤幅度 | 普通年度胜Base | 判定与逐格原文 |
| --- | ---: | ---: | ---: | --- |
| 真实Base | 10.0061% | 6.0668% | — | 每个周期独立执行 |
| FIRE80-01 相对财政现金增长 | 9.0943% | 7.6437% | 2/7 | 不支持替代；输同源level。[复盘](candidates/FIRE80-01/review.md)、[代码名称勘误](candidates/FIRE80-01/review-name-erratum-v1.md) |
| FIRE80-02 绝对现金增量 | 9.4254% | 7.4460% | 2/7 | 比01改善，但仍输Base及level。[复盘](candidates/FIRE80-02/review.md) |
| FIRE80-03 不减派收入 | 9.5278% | 6.9759% | 2/7 | 普通对level微正，延迟转负；风险与提款相对Base仍失败。[复盘](candidates/FIRE80-03/review.md) |
| FIRE80-04 不减派去现金跌价 | 7.9309% | 7.5424% | 1/7 | 全部年度及连续账户输同池反向排名。[复盘](candidates/FIRE80-04/review.md) |
| FIRE80-05 三年财政现金底 | 8.8440% | 7.2944% | 1/7 | 三个年度胜同池level，连续五情景均落后。[复盘](candidates/FIRE80-05/review.md) |

03的局部收益线索不足以晋级；04否定的是本次联合政策，不把结果外推为整个股息研究无效。05在2020/2021/2023五情景胜同三年池level，但2022/2024/2025/2026及连续五情景均负；2024风险较低的取舍仍保留。付款满足、分红覆盖和最终财富是不同问题：五项连续提款均足额，但不能据此认定分红足以支付全部提款，或财富优于Base。05连续净分红覆盖提款45.67%，同池level45.83%、Base55.37%；净分红接近而财富仍落后，不能只看收入。

## 证据和边界

正式任务为 `research-fire-dividend-decomposition-20261118`，轮号80；NAS任务根保存冻结批次、账户、收集、逐格经济复盘与Root原账检查，MySQL task-delivery关联相同原件。初始源及纯信号准备在 `research/three-lane-new-research-20261118/`；源码冻结07c6cb7e5，后续文档提交未改运行中的源码。

使用实际留存资料和当前银行名单，未证明首发PIT或消除存续名单偏差；旧D1公告可见口径保持原定义。配股按已授权“不主动认购”，不增加股票或虚构补偿；普通分红及FIFO税走原账户引擎。候选不改变Base总银行预算和非银行目标，但不同财富、整手和现金路径仍可能改变实际非银行贡献，不能将全部收益差归因为选股。

Root独立核八格比较完整性、真实账户贡献与NAV差额、连续现金/费用/提款摘要、原评价门和复盘引用SHA。子agent只读原账并起草解释，未另写派发脚本。原资格摘要的旧2022—2025覆盖句及年度T+2 `new_rule`漏首日边界均保留勘误，完整周期账表不受该摘要错误影响；实际首日并非纯Base预热。原冻结报告不覆盖，首项人工名称错配已追加中央勘误，后续使用实际证券代码。

## 已测机器成本

| 候选 | 新算/复用经济账户 | 派发墙钟（秒） | 派发CPU（秒） | 公开收集（秒） |
| --- | ---: | ---: | ---: | ---: |
| 01 | 248 / 0 | 1112.436 | 1012.750 | 248.815 |
| 02 | 40 / 208 | 620.460 | 494.547 | 248.630 |
| 03 | 88 / 160 | 818.576 | 687.250 | 255.385 |
| 04 | 48 / 200 | 702.554 | 560.344 | 241.903 |
| 05 | 123 / 125 | 989.460 | 852.469 | 258.026 |

累计1,240次经济账户访问，547个不同账户实际计算、693次同身份复用，复用占55.89%。以上为原统一入口的观测，包含不同工作量，不是算法A/B。表内派发阶段不含入口前置核验；五次完整公开batch-run耗时分别1180.652、703.656、912.257、774.300、1067.252秒，原campaign回放/核验又嵌套于派发，不重复加总。公共收集仍约4分钟，未随新算量同比降低；信号盲检240组130.465秒。

原冻结计划全五项续跑已返回`dispatched_cohorts=0, registered_cohorts=0`，未重算或重复登记；五项/40周期和12额外Base参考的整体ready也已由原入口独立确认。任务总墙钟还包含开发、来源、验证、串行等待、人工复盘及归档，最终归档回读和原时钟以MySQL本run_id的closeout原件为准，不能用零派发替代。

整轮task-progress核验期间的一次只读OS观察：运行约12分31秒时CPU315.047秒、累计39,121次读操作、读取1,755,996,943 bytes，工作集702,939,136 bytes。该记录在正式task根progress-observation-v1.json，仅证明此入口存在明显读取成本，不等于已定位某个NAS/DB瓶颈，也不是整条命令的最终计时。后续可针对已保存证据的读取/核验做有界剖析；本轮不改冻结缓存或减少检查。
