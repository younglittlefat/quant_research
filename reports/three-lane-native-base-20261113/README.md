# 三lane真实Base原生生成：实施记录

用户于2026-11-13授权完成六项计划：趋势必要规则与身份核对、原生生成、正确性验证、最新周期/统一入口、复用与效率测量，以及FIRE/AER接入。实施基线 `479071014`，主干工作。前置证据见[输入准备报告](../three-lane-input-readiness-20261113/README.md)，规范仍以[总需求](../../docs/research-signal-and-cohort-execution-requirements.md)和[三lane开发需求](../../docs/research-framework/fire-aer-trend-research-readiness-20261111.md)为准。

任务开始时点：2026-11-13T12:43:40+00:00。工程证据根 `\\FNOS\backtesting_archive\quant_research\tests\three-lane-native-base-20261113`，`scope.json`保留范围、资源、开始时钟与中央版本。来源准备和工程验证不创建研究task，不修改实盘；五候选新研究在工程闭环后单独接续。

| 阶段 | 当前状态 | 交付/验收 |
| --- | --- | --- |
| 1 趋势迁移范围 | 已核必要规则与配置身份 | 实际部署20只固定顺序池；94只是行情准入池；当前已完成生产运行的金融配置与冻结对照一致 |
| 2 原生趋势信号 | 实现及已测范围通过 | 具名纯函数、显式输入/账户状态桥接，无旧工程运行依赖；首实现提交e8c17a4ac |
| 3 正确性 | 限定来源与代表范围通过 | 趋势81,957条扫描零差异、代表八表exact；FIRE1,820日目标exact；AER早窗209日exact，历史目标全相同；跨源一日分数差与17日输入差异单列 |
| 4 最新周期/入口 | 趋势八窗已冻结，六个最新账户及恢复通过 | 2026年度、连续各正常/成本/延迟；公共声明/prepare/runner；2020–2025历史账表未改标新执行 |
| 5 复用/效率 | 计量完成；只认可已测收益 | FIRE同DB行字典起点ABBA×3中位数23.1217→7.0117秒；实际调用函数源码范围2844→220行；趋势/AER无严格提速证明；已测资源在8GiB内 |
| 6 FIRE/AER | 原生生成及公共代表验收通过 | FIRE完整目标流及五账户；AER1663日完整流、八窗prepare、六账户；最新完整执行市场准入仍单列 |

Root负责公共集成、FIRE及最终验收；一个`gpt-6-sol/xhigh`子agent先负责趋势、交接后再由一个子agent负责AER。最多一个活跃子agent，不嵌套、不并行真实金融计算，合成单测和只读调查可独立推进。金融执行绑定稳定源码；新原生实现先提交再做最新公开账户验证，旧对照只在隔离工程路径执行，不成为正式运行依赖。普通文档仅Git留史。

资源按8 GiB、初次实际账户串行；旧4 GiB失败不改判。未测项保持未知，不能用已保存结果读取速度代替重新生成的A/B。保留旧成功账户并按身份核验复用，源或语义不符才重新计算。上轮NAS清理命令被自动审批拒绝的原目录保持，本轮不绕过该拒绝。

## 实施中的证据与问题

- 趋势已按真实调用链拆出组件扫描、配权/风险、订单/执行策略及账户输入桥接。Supertrend/Aroon原实现依赖每只资产历史窗口的待成交订单状态，不是指标末值比较。旧环境的editable回测库指向已失效目录；新实现采用所需的纯状态机，不引入旧项目或新第三方依赖。
- 六个冻结production bridge日的完整核心结果JSON exact。完整1,472日、81,957条组件扫描首轮有2条差异，均为159901.SZ于2021-04-13/14的Aroon状态、邻近拆分；325.94秒。该失败保留在`trend/saved-scans.json`，不能用六日通过覆盖，也没有放宽epsilon。
- 趋势最新已完成生产运行`dcb7ccc7528e4519bcef98822e6c7678`（2026-11-12）的实际配置与池已冻结：scoring、position_sizing、execution_policy、risk、clustering、strategy_params、modes、family_mix_config及20只代码顺序全部与旧冻结一致。证据`trend/current-deployment-comparison.json`。这不声称环境/缓存路径或全项目源码字节相同。
- FIRE新纯模块只实现I9A3需要的成本感知anchor、除息后屏蔽、融资压力否决及配权。旧iter08名为B1的实际输入是其局部b4；I9A3只取A5的压力低于−1分支，因此无须搬入其他14个实验或其宏观/研报数据读取。当前留存数据库版本的旧完整调用链对照：2018-11-22—2026-11-12共1,820日、14,471行目标权重exact；`fire/comparison.json`。源读取起点仍为原部署2015-01-01，实际公共日历由载体完整报价交集形成，不能人工改起点。
- FIRE首次原生目标生成9.4838秒/CPU9.2344秒；旧侧36.7468秒含查询/证据保存，计时边界不同，**不能据此宣称3.87倍提速**。13日已留存股票/ETF原始收盘价追加到新源版本，保留旧源原件；后续账户与公平配对结果见下文。
- 公共入口初次组合测试11通过、32个fixture准备错误，原因是源码身份自动登记新模块但校验器要求它们预先手工import。已在原校验器修复为先核声明SHA再加载所属信号包成员，避免维护第二份模块名单。三个原保存Base变体重验通过（16.51秒）；最终回归结果见下文。初次FIRE单测7通过/1失败为测试将二次归一化后的等权浮点误断言为字面1/6，已改按原二次归一化结果核验；金融实现未因此放宽。

## 已修正的问题与最新账户

趋势两条扫描差异来自Source85的停牌估值行：账户使用估值行，信号CSV只使用实际观察行。修正投影后又暴露YYYYMMDD整数被误读为1970纳秒日期；两次失败保留。最终`trend/saved-scans-date-fix.json`：1,472日、81,957条组件信号零差异，238.9506秒。另修复旧JSON排序对持仓/卖单顺序的影响、执行参数整数转浮点、20只Base池与94只候选行情池的区别；没有使用epsilon。

原Source85账户：2025正常/成本/延迟、2021正常全八表exact。最终四模块身份下的2025正常再次核验通过，57.2256秒、峰值267,882,496 bytes。此前连续旧窗口的八表数值虽exact，Root在运行期间修改了报价日期解析，导致末尾源码记录不能证明实际加载身份；`trend/continuous/normal/provenance-correction.json`明确撤销其“最终源码绑定通过”资格，原回执不覆盖。工程驱动现核运行前后源码稳定。

最新20只部署池保留28,792条历史行情原值，追加27个开市日540行；来源和官方公告审阅见`trend/latest-market/preparation.json`、`trend/official-tail/review.json`。该来源扩展只覆盖实际Base的20只池，不冒充94只候选池的新截止已准入。八个独立周期已冻结，2026年度至11月13日共208日、连续1663日。

`trend/latest-public`用公共`freeze_declaration`→`execution.prepare`→`runner.execute_account`新算六账户，每账户保存完整八表、审计、身份及SHA回读。2026正常/成本/延迟分别61.2544、60.1078、57.9324秒；连续分别329.6997、431.1874、335.5194秒。恢复时把replay替换为必定报错，六账户均成功从原账表核验复用，回放数0。恢复单账户0.1885–0.5362秒，不把读已保存账户当重新计算速度。2020–2025的18个历史Base账户继续保留原身份；本轮没有把它们标成新生成，也没有替换中央合同。

FIRE首轮ABBA×3记录在`fire/benchmark-plan.json`、`fire/benchmark-results.json`：12次exact，23.1482→7.0625秒。复查发现旧侧工程DB桥包含DataFrame→字典→DataFrame，新侧从DataFrame开始，计时边界不够对称，**该比例不作为最终提速结论**，原记录保留。

额外直接回读旧/新完整目标帧，14,471行的值、类型、列序和原始行序全部exact，不进行排序或容差处理；`fire/target-order-validation.json`保存双方原件引用，没有重算金融历史。

最终严格对照改成两侧都从已留存的DB行字典开始，均包含DataFrame构造、必要准备与完整目标计算；顺序仍为ABBA×3，源码与同一来源不变。`fire/row-response-ab`：12次全部exact；旧中位数23.1216579秒/CPU23.7890625秒，新7.0116855秒/CPU6.921875秒，墙钟约快3.298倍、减少69.67%，CPU减少70.90%。不含NAS读写、核验、账户和人工；观测峰值分别320,397,312与319,991,808 bytes。新侧Python计算期间线程采样较疏，保留实际采样数，不声称连续峰值。最初缺psutil及旧绘图包资源导致的两个启动错误保留；使用已有Windows观测器，未安装新依赖。

FIRE公共原生Base在原2022–2025执行Snapshot上完成normal/cost/delay/withdrawal/withdrawal_cost五情景，全部九表持久化回读及审计通过，每账户4.05–4.27秒。公开prepare耗时5.4734秒，峰值1,479,979,008 bytes；五账户恢复均0回放。目标帧与原冻结I9A3在该窗的12,855行exact；这是目标oracle加原账户引擎/全表回读验证，不冒称五账户45张表均另有独立旧账户oracle。证据`fire/public-base`。最新目标源已延伸到11月13日，最新完整执行市场尚未准入，不能把这个原窗口账户说成11月最新账户。

AER细节见[子项记录](aer.md)。用户批准的旧200成功/9失败全部严格核对通过；现已生成截至11月13日的1,663日完整流。新增1,454日续跑墙钟4,688.750秒、CPU4,431.750秒、峰值150,409,216 bytes，不能把它称为完整1,663日从零生成计时。

跨留存版本的严格全字段对照失败保留：旧1,636日中，1,627个成功日目标全部exact，九个无指令语义exact；完整core为1,635/1,636，输入调用为1,619/1,636。16日仅LPR多一条已留存记录，core不变；2026-09-30现源比旧保存多当日指数/Shibor/HSGT，模型分数由0.0128188262变为0.0079883747，目标均为511260.SH全权重。同一当前输入注入旧函数，该日完整core exact。最终Base引用原209日验证与逐日来源版本审计；没有把跨版本差异改判全exact，历史暴露、宏观滞后及首发PIT限制保留。

`aer/public-base`在已验证的2026-09-30执行Snapshot上完成2020–2026七年度及连续八窗prepare，目标逐窗与原保存Base exact；一个已有AER245-05的2024信号准备也成功消费同一原生Base，没有计算新候选账户。2020与连续各normal/cost/delay共六个新账户、42张完整表均持久化回读及审计通过；六账户再入全部0回放。年度会话分别243/243/242/242/242/243/181，连续1636。其余六年度只有prepare，不写成新回测。

AER冻结31.0925秒、峰值436,531,200 bytes；逐cohort准备3.18–4.82秒，六账户各0.37–1.40秒。已有候选prepare为5.1828秒、峰值344,223,744 bytes。这些均不含前述全历史模型生成，没有旧新同负载AB，不据此宣称AER提速。原引擎的pandas空分红表FutureWarning保留，未为消除警告修改冻结金融计算。

最终运行源码为`e8c17a4ac`、`3fbf55f79`及公共集成修复`00424e22d`、`f504575da`。AER接口改变了共享runtime身份；趋势/FIRE保留原provider，另冻结最终runtime版本并明确禁止replay，原六/五账户全部严格NI复用，未重算历史。连同AER六账户，最终17/17成功账户恢复均为0回放；本轮新账户共17个、完整账表135张。

组合回归初次108通过/1失败：静态机制分派检测把`name == '588000.SH'`的资产来源判断误判成机制选择。只为这一个经批准的上市前条件登记精确例外并解释，定向复测通过；没有放松其他机制分派或修改金融公式。较早的一次单测因指定的NAS父目录尚未创建产生6个fixture错误，保留JUnit；正确独立目录重跑16项通过。

趋势provider回归34通过/1失败，是原测试期望的错误消息文字过时；正确拒绝行为未改，只修断言文字并定向通过。六日完整core的JSON序列化类型及原CSV边界两项通过。AER公共provider最终21项通过，包含新增的同一原生Base只派生一次共享输入、不同cohort复用、不覆盖用户声明、旧CID路径隔离及两类官方日历。组合用例按唯一测试去重为149项，修复后只重测受影响部分，不把重复执行累加成覆盖数。

集成复查在真实账户前发现AER旧入口只识别raw `rows`，本次合并日历只有`sessions/parent_ref/extension_ref`。修复为显式日历读取函数注入，原raw分支不改；native分支复用已有原件并集核验，不直接相信手填sessions。另将native三模块显式加入冻结依赖，不依赖候选规格恰好包含整个纯包。两项随`f504575da`提交，不修改正在生成的三个模型核心文件。全部27个改动Python文件在实际解释器AST解析通过；Ruff对其中26个通过，趋势订单文件的合法软关键字赋值触发已安装Ruff解析错误，保留该工具限制，不为格式更改已冻结金融源码。

## 复用收益与本轮成本

FIRE `called-source-closure.json`按实际调用的工程函数计量：旧侧17个项目文件、9,439整文件行、2,844唯一被调用函数的源码跨度行；新侧3个文件、466整文件行、220函数跨度行。分别减少82.35%文件、95.06%整文件行、92.26%函数跨度行。函数跨度不是运行覆盖行，旧288个import文件也不是此分母；未删除旧工程，所以不声称全仓库代码已减少这些比例。

趋势、FIRE、AER均把“现行真实Base的必要生成链”落到src，候选仍使用既有SignalSpec、lane纯机制、provider与公共batch生命周期。AER声明只给`native_base_ref`及执行来源，provider派生一次Base宽表供多cohort/角色使用；研究者不另写转换、派发和恢复脚本。趋势每账户状态独立，不能为复用而共用最终目标。FIRE/AER共享的是状态无关的已验证源流，账户仍独立起账。

这次是一次性原生Base开发，新增产品、工程oracle及回归代码均纳入Git；没有用新NAS手写研究执行器藏成本。完整差异统计在收尾时按`479071014`到最终工作树计算。旧源码仍保留；本轮产品代码总量净增加，不把局部调用链精简冒充全仓库减量。Root内联命令手写总行数、活跃投入时长无法可信还原，记未知；整任务墙钟从12:43:40 UTC到最终结案实测，包含排错、等待、清理。趋势/AER无严格同负载配对、也没有新五候选整轮研究，所以它们的整体速度与研究轮次成本改善仍未证实。

最终Git差异：产品16文件新增3690/删除15，净增3675行；工程驱动4文件新增1271/删除1，净增1270行；其余测试及fixture配置8文件新增536/删除1，净增535行。分母是本次版本差异，包含所有新原生Base、桥接与验证；原件见`root/code-maintenance-measurement.json`。FIRE调用闭包减少和本仓库建设增量分别报告。

本轮产品文件完整清单（路径相对于`src/`）：

| 文件 | 作用 |
| --- | --- |
| `quant_research_signals/trend_components.py` | 实际三组件的纯状态扫描 |
| `quant_research_signals/trend_deployed.py` | 原部署打分、选择、聚类、配权及风险规则 |
| `quant_research_signals/trend_orders.py` | 持仓到订单、T+1限制及部署执行策略 |
| `quant_research_signal_runtime/trend_deployed.py` | 原信号CSV语义、每账户状态桥接、支持配置检查 |
| `quant_research_signal_runtime/trend_sources.py` | 已核无新事件尾段的来源扩展，历史行情不改写 |
| `quant_research_signal_runtime/trend_base.py` | 原生Base manifest及来源/实现绑定，保留旧catalog恢复 |
| `quant_research_signal_runtime/trend_provider.py` | 新Base接入现有趋势账户和公开声明 |
| `quant_research_signals/fire_deployed.py` | I9A3必要公式及月度状态，纯输入/输出 |
| `quant_research_signal_runtime/fire_deployed.py` | 八源表、历史起点准备、目标生成及证据冻结 |
| `quant_research_signal_runtime/fire_provider.py` | 同声明多cohort共享原生Base目标，原家庭账户情景不变 |
| `quant_research_signals/aer_deployed.py` | 25路物理前缀、真实模型选择和每日目标 |
| `quant_research_signals/aer_deployed_components.py` | 真实模型使用的特征、拟合、递归状态等计算子集 |
| `quant_research_signal_runtime/aer_deployed.py` | 来源留存、每日流、有限C889口径、断点恢复与完整Base冻结 |
| `quant_research_signal_runtime/aer_provider.py` | 原生流转公共Base与候选共享输入，保留执行源检查 |
| `quant_research/lanes/aer_actual.py` | 显式prefix/calendar loader注入，原ETF账户计算不改 |
| `quant_research_signal_runtime/adapter.py` | 声明SHA通过后加载新纯模块，消除手工import名单要求 |

四份工程驱动均在Git：`test_trend_deployed.py`、`fire_deployed_validation.py`、`aer_deployed_validation.py`、`aer_readiness.py`。它们服务旧oracle、一次性迁移对照、公开代表及测量；正式研究仍使用src公共批入口，不依赖这些驱动。源码/测试指标也包括这四份的增量。

## 清理与结案

首批9个本轮pytest夹具目录共4,421文件、50,877,469 bytes，使用已有`closeout.archive_readback`归档并异目录逐SHA/bytes回读，142.1607秒。回执`tests/three-lane-native-base-20261113-fixtures-archive.json`（SHA `eaa1470b5c83a05bc9b63310520c3b257b7acc7691d69d2cffe07f95be26f588`）；实际回读在`D:/cleanup/three-lane-native-base-20261113-fixture-readback`。

核已冻结真实provider没有这些临时路径引用后，沿同一个cleanup计划移动到`D:/cleanup/three-lane-native-base-20261113-fixtures`，4,421文件逐SHA/bytes核验完成，原文件已移除。移动140.9116秒、完成核验8.3209秒；计划检查时间另计，不把移动时间称为全部清理耗时。无需更改只读属性。随后移除762个已核为空的子目录及错误落盘处空目录；最初“所有文件已搬走”的目录检查因归档API新写的9个`artifact_bundle.json`停止，确认它们是计划依赖的归档索引后保留，仅移除空目录，文件删除0。完成回执`tests/three-lane-native-base-20261113-cleanup-complete.json`（SHA `7012f7eca9feb954633b2e1855d131acc98d42e2536c7c5c27b89740ddc86ebc`）。

日历修复后新增的9个夹具文件、40,280 bytes也已归档回读并搬至`D:/cleanup/three-lane-native-base-20261113-calendar-fixtures`，完成回执`tests/three-lane-native-base-20261113-calendar-cleanup-complete.json`。本轮共4,430个临时文件已完成校验搬迁。普通需求、README和进度文档仍只由Git留史；上轮被自动审批拒绝的三个不同夹具目录继续保留，本轮没有重试或绕过。

最终实际执行源码及工程驱动冻结于`source/release.json`，绑定`42641aa23fe2758a697a2f9aea3241eca5f5653c`，168文件、3,020,487 bytes，逐文件SHA/bytes核验。全证据包1,189文件、59,343,444 bytes沿既有归档API异目录回读通过，64.0780秒；回执`tests/three-lane-native-base-20261113-final-archive.json`，SHA `d92b73db7593bf886b55737183d8569b0cb31d66481ceb3a8228dec52e355baf`，回读目录`D:/cleanup/three-lane-native-base-20261113-final-readback`。源码冻结与账户证据保留，未将普通文档加入证据包。

仓库`.pytest_cache`已移到`D:/cleanup/three-lane-native-base-20261113-repo-cache`。中央最终回读见`root/central-after.json`：趋势v96、AER v203、FIRE v69，head/sequence与本轮中间快照相同，均无pending及lease。用户批准的C889有限口径也已在六个实际AER账户逐日核验：年初九日均保持50,000元现金/净值，无持仓、订单、模型分数或目标事件，见`aer/public-base/no-instruction-account-check.json`。

从任务开始`2026-11-13T12:43:40+00:00`到最终归档结果核实后的观测时点`2026-11-13T16:46:37+00:00`，墙钟为4小时2分57秒，包含开发、排错、金融执行、等待及清理；此后文档修订/提交不在该时段内，Git另留提交时间。Root活跃工时仍未知。此收尾仅更新文档，不重复金融回放或中央准入。

六项计划的实现、已定义工程代表与计量现已完成。没有中央合同修订、PUBLIC发布或新的经济研究结案。下一步直接面向实际研究：按候选使用范围补齐趋势候选池、FIRE/AER最新执行市场及来源限制，再用现有入口冻结正式批次、一次验证绑定并运行至少五个不同候选。已有合格来源范围可独立推进，无须重写全部旧策略。AER同一截止日复用完整Base；安全的跨新截止增量复用是明确的后续机器优化点，尚未实现，不作为额外研究前置。
