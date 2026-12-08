---
name: continuous-lane-research
description: Start or continue one round or sustained research in any registered quant-research lane, with central history, task timing, representative validation and durable closeout. Trigger on a broad lane research goal; the user need not name the skill or provide workflow details.
---

# 持续研究共同流程

判断候选能否列入当前实盘位的点名名单时，执行[每日交易策略点名规则](../../../docs/research-framework/live-strategy-nomination.md)，在结论中写出候选与现行策略的同期净收益和最大回撤。下文研究合同的功效、额外情景和未来确认继续随原试验报告。实盘切换等用户点名。

适用的回测服务与调用方式见[服务入口](../../../ops/backtest_service/README.md)。已切换的 lane/合同由服务接收冻结计划并返回经核验的完整角色×cohort 回执，沿原 trial 和服务运行 ID 查询及恢复。工程回放用于查错和计时，正式交付沿所属生产合同执行。

趋势、FIRE、AER、红利的日常派发走[四线日常研究](../../../ops/backtest_service/README.md#四线日常研究)。活动任务提交已登记的通用订单矩阵，按服务运行 ID 取回账表后沿各线原流程复盘和交付。旧 Python 计算入口已退役；历史查询沿用原任务和签名。

## Round11：证据推进与经济口径

获用户授权的研究子agent统一使用 `model="gpt-6-sol"`、`reasoning_effort="xhigh"`；不再使用 `gpt-5.6-sol`。设置模型时使用最小必要上下文（`fork_turns="none"`），在任务中给出目标工作区和技能入口。普通研究仍单agent；获授权多lane委托一次最多一个，不嵌套、不与父并行回测。历史报告中的旧模型记录保持原事实。

- 在原2个历史改进名额中，以已有 `history_application/hypothesis/historical_delta/falsifier` 串起“历史原件→具体未决问题→新候选的实质改变→什么结果会改变判断”。不能只写优化收益；纯旧策略补证、事后移除赢家诊断不计新候选，也不占两个独立探索名额。没有可改进线索可收益前说明并增加探索。
- 冻结主张及取舍（净收益、风险、成本、提款或信号增量），保留真实Base，改进项选择直接父策略或强历史参照，独立项选择简单配置/去机制控制。复盘分别判断组合价值与机制增量；仓位、现金或资产池差未排除时限制归因，不抹去配置价值。
- `economic-review`原件含只读 `account_summary`：全cohort与新规则执行期各自的日历/分母、持仓/现金/费用/贡献及差异。新规则期仅解释预热，不能宣称独立起账、新cohort或样本外；缺失分类/归因明确缺失。FIRE提款、分配、储备及财富分列；按原生字段解释费用，不重复扣费。
- 新provider可冻结 `implementation={version:2, signal_start:日期, required_instruments:[代码], participation:{代码:"holding"或"new_trade"}}`。每个必要资产按经济角色声明；持有模式仍要有新规则正目标及对齐延迟后的实际持有，新交易模式还要有对应新信号买入。轮动必须在复盘核对真实切换，不能改持有模式规避。可选条件未触发如实描述。旧无version声明继续原严格新买语义；不事后改旧声明或翻案。必要控制使用同一公共检查，Base角色例外保持。
- `review.md`的decision与中央reflection/history_application写明旧判断增强、削弱、否定或仍未知及新增依据。只有关键混淆影响下一决策且现有原账不能回答时，补一组事前固定控制；不能用全期实现收益/波动事后匹配。不增加表单、知识库或关键词评分器。

## 跨轮学习与实际实现

- 新task的history_ref同时索引上轮completed task的trial/campaign交付、经济复盘和closeout原件，异工作区也从中心接续。先读相关原文，在原history_application/memory_application说明采用或不沿用的理由；索引不是结论或新授权，不只读last-five-trials，旧控制不得改名凑新候选。continue保留原前驱。
- 原selection/feasibility卡说明本候选怎样服务lane目标、最简单的相关强对照是什么。用户约束、数据能力和过去设计选择分开；FIRE75%股票等历史配比不自动成为新约束。独立探索不必复制Base配置，高风险完整负结果仍有价值，正式替代必须过原门。合同资产/频率与目标冲突时明确差异，未修订前不自行扩权。2/2/1允许收益前有依据调整，不设预测收益准入评分。
- 新任务使用执行检查版交付合同。冻结provider的details声明`implementation={signal_start:新机制首次生效信号日, required_instruments:事前必需载体列表}`；列表可为空但原研究卡须解释。有Base预热时排除预热，decisions为真实信号决策日历而非成交日；现金或条件未触发可以零交易。公共trial/campaign检查实际资产、日历/总仓位，execute_account在保存账户后检查必需载体的新信号买入及持仓；证据绑定身份并由交付重建。原生adapter提供默认声明，私有provider按真实机制明确覆盖，不能为过检查删关键资产。普通候选账户实现失败先保留/复盘，再修复或另找方向；收益差、活动/功效失败不因此提前终止必要比较。旧任务保持原协议。
- 现有review.md和中央反思结尾明确：当前判断、未排除解释、哪个最小检查会改变决策、失败边界及重开条件。区分实现错误、条件未触发、机制发生但无效；仓位差及贡献集中先复用账表，必要时只补一组事前固定对照。只关闭已检验实现，不否定整个机制家族；线索不是认证Base。原round_scope注明补机制证据或晋级缺口，旧窗口可探索，但时点/容量/独立确认按原门补证，重复旧窗口不能升级资格。不另造评分器、结论账本或知识库。

用户只给研究方向和目标即可。读取 `docs/README.md` 和 `docs/research-efficiency-usage.md` 的实际命令；从 `lanes/adapters.py::REGISTRY` 确认lane，再读取其合同和已有专用skill。新lane也必须先有合同和标准适配器，不能靠改名跳过关口。
加入 `lanes/adapters.py::REGISTRY` 的新 lane 必须提供 `ConformanceAdapter`，并通过 `tests/test_anti_lookahead_conformance.py` 的 11 项硬门禁（U1–U5、U8–U11、U14–U15）。

每个 lane 的每一轮螺旋研究均自动执行[防前视治理](../../../docs/research-framework/anti-lookahead-governance-requirements.md)，仅给出收益／风险目标也适用。

- 冻结时运行 A7，按本 lane 与 UTC 冻结时刻调用 `prior_results_visible`，将 `freeze_ts` 和发布时刻严格早于它的回执清单随定义归档，恢复时读原快照。
- 按 A1–A7 核验实际输入的 asof、DecisionClock、形成认证、执行与财富账。新股票和红利研究显式冻结 PreOpenV2，开盘决策只用当时已可见字段。对每个新机制在其实际形成函数及冻结行情上执行 U4 时点资产池、U6 证券改名和 U7 日历平移探测，保存输入摘要、差异和适用限制。重复取同一行情区间用 FrozenReadback.market_panel。
- 逐轮复盘调用 `run_round_lookahead_diagnostics`，按同历实盘基准批量计算 C3，并在报告中展示 2020 全段 C1–C10、未观测证据及 `nomination_decision_v2`。宣称领先或列单前核查净收益严格超过实盘加 C3 噪声余量、回撤不更深、双倍成本与延迟一天均未倒挂、形成已认证且无硬前视污染。探测缺证据时记录缺口并保留原晋级限制。

全部注册lane的新研究每轮至少完成5个不同候选的完整同cohort比较，所有已产生回测账户的候选经济复盘100%。失败候选可贡献真实比较结果，但控制组、情景、额外cohort、重复/修复、旧研究恢复不增加候选数。完成条件由公共session核验；没有达到就继续选题或补复盘，不能把一轮缩成一次筛查。数据/中心真实受阻时保存未完成进度与恢复条件，不宣称本轮成功。

命令使用本工作区的源码：在仓库根目录设置`PYTHONPATH=<本工作区>/src`，再用已有Python环境执行`python -m quant_research.cli`。task/continue会在写入前拒绝另一个checkout的意外导入。记录的公共运行时与已核验的冻结经济provider可以不同，后者仍走原依赖验证。普通单agent在当前项目工作；仅需隔离时创建worktree。

空账本首次接入先核对历史与真实Base。合同合法、目标表可读、`continuity.execution.prepare`真实执行预检、`continuity.representative.validate_delivery`代表账户七步回读是四个不同阶段；只有必要阶段全部通过才可init/import-history并进入研究，不能把provider.prepare成功标ready。已有未完成合同先修订并continue，保留原失败与时钟；不再init。最新来源按source_revision及SHA核验并复用原裁决，不按日期猜选版本。

1. 接手后立即 `research task --lane LANE --goal "本次目标"`；已有未完成任务则 `research continue --lane LANE`。任务生成根编号、历史索引、原合同引用和总时钟，不修改中心暂停状态或授权。跨worktree恢复可带原 `--run-id`，保留原时钟和缺口。读取返回的历史索引及中心handoff，先处理原有待执行、失败恢复和反思。
   新研究task同时从中心领取`round_key/round_number`；本task所有新候选、trial和campaign使用该轮号，候选另编号。continue/重试不加研究轮号；不要使用工程Round9、候选序号或`handoff.next_round`给已领取的task再次编号。旧冻结任务继续原身份；历史编号错位用有原件的历史导入补足上界并留映射，不能改旧字节。
   用户要求“一轮”时，在经济登记前用同一task/continue的`--input`保存简短`round_scope`：研究问题、筛选范围、交付及结束条件。范围变化在报告解释，中心保留原session版本。范围不能降低5候选/全复盘要求，也不是资源或最多尝试次数；达到交付下限后按本轮目标收尾，没有替代也可得出完整结论。“持续到找到”沿用其持续目标，真实受阻时说明未完成部分。
   新用户目标授权的是本次lane研究；已暂停或已结案的旧任务不能继续其时钟。处理真实pending后，从全lane相关历史与可用输入确定新一轮范围，不机械照抄旧next_action：某个旧方向的重开条件只约束该方向，不意味着其他独立方向都被禁止。在既有范围/报告中说明为何选这些路径、排除什么以及为何足以结束本轮；未完成的旧任务才用continue恢复。
   从本session绑定的mandate核对`target/benchmarks`、真实`strategy_id/reference_refs`、资金及费用；用现有合同验证入口，不另填Base登记表。研究最佳与部署策略分别标明，同cohort独立起账比较。缺失或冲突据实受阻，不能挑较弱快照。新方案／报告放返回的`report_directory`，数据和日志留artifacts/NAS；冻结方案仍须在看目标与收益前按原流程登记。
2. 设计、历史阅读、沟通或等待开始时使用 `research task-stage --lane LANE --phase reading` 等命令，结束时提交返回的 span-id。阶段可用 `design`、`reading`、`communication`、`research_review`、`user_wait` 或 `resource_wait`。没有记录的过去时间保持未知。新子进程在 `session_scope` 内启动，自动继承根任务和日志清单。四线日常 Rust 作业自动关联，运行 `research task-progress --lane LANE --clock` 查看九步墙钟、机器阶段和实际队列区间。
   新 task 会从中心同 lane 已结案研究自动接续同计划、同经济口径的完整长期参考，检查返回的 `reference_inheritance`；继承结果不计入本轮候选数。未继承时读原因并处理实际缺口，不能重跑旧结果凑数。`task-progress` 和 closeout 仍重新核验真实原件/账户/复盘，旧 ready 不豁免证据损坏。
3. 选题先执行 `storage search --lane LANE`，读取精确旧文档和原件。研究卡写历史引用及分类：new、inherited、variant、reopening、duplicate或unknown；同时评估数据、时点、有效样本及原功效门槛。代码只核查引用和分类存在，经济差异必须由研究者解释。旧机制换名不算新机制；数据未就绪不先凑满候选数。
   在已有`round_scope`中默认安排2个已有方向改进、2个独立探索（尽量不同机制）、1个灵活候选。这不是最优比例或尝试上限；有证据可增加探索，受历史/数据限制的调整在看候选收益前说明，不事后把变体改名填位。完整探索失败可以计数，预筛不能；不足五个完整候选仍继续寻找方向。
   用已有selection/feasibility卡和`hypothesis/historical_delta/falsifier`写清三点：为何可能获得收益或减少风险及何时失效；与已查历史的关键假设有何差异；如何用当前实际可用且时点合法的数据证伪。已有方向说明Base/父策略弱点及证据，独立探索不必继承Base，也不要求学术首创或新数据。窗口/阈值改动、指标拼接和低事后相关性本身不证明新机制；检索不完整保持未知。不建立选题评分或新台账。
   在冻结公式前，用现有数据核对实际拟用资产的回看窗口、缺值、单位和时点，不能只确认字段存在；不足时先调整可执行假设，保留原预筛及收益前更正，不默认扩建数据工程。定义改变时同步更新已有可行性卡的真实来源与事件单位。
   冻结的`comparison/matched_controls`说明要回答哪个问题：始终比较真实合同Base；已有改进优先使用同口径直接父策略/相关历史领先项；独立机制无父策略时用最简单的机制移除或同暴露对照。资产池、现金或风险暴露不同须披露，必要时只补能区分关键解释的一组对照，不机械强求所有策略同一资产池，也不扩张穷举矩阵。
   可行性卡的 `effective_events` 须说明研究事件单位；仅有来源可用日/网格数时填未知，先按现有 bounded_probe 补查，把网格数量放 coverage；正式 campaign 仍须达到原 proceed_historical 门槛。后续目标干预、成交干预与独立功效仍由实际评价函数计算，不能用网格数量替代。历史冻结字段有歧义时补说明，不改写旧字节。
4. 使用 `continuity.representative.validate_delivery` 对已有准入的代表账户验证准备、回放、保存、审计、身份列映射比较、报告、NAS和回读，再用 `research task-validation` 登记回执。选择同交易模型、资金和适用边界；本次代码不同或回执缺步骤会失效。可以先验证一个已有Base，不得为测试流程放行经济门槛失败的候选。失败时复用已核验账户，完成剩余交付。
5. 通过公共direction/plan/claim/run或标准campaign入口研究。入口强制检查上下文、历史和代表回执。冻结provider使用明确模块映射和公共加载检查；执行在现有独立worker进程中进行，不能在并发线程里替换模块。保留旧冻结文件，不能忽略新门槛冒充当前资格。
   经济登记前先做现有preflight，修正实际版本/依赖差异后再plan；plan失败不能接着run。新AER描述性计划用正式trial冻结`comparison_protocol: descriptive_comparison_v1`及评价工具实际源码引用，数据/资本/执行检查通过后完成普通、成本、延迟比较，原活动/功效/晋级门保留。公共执行在首个账户前登记完整账户清单，保证中断结果仍被追踪；自定义driver复用`session.register_comparison`，不能事后删掉失败情景。其他lane沿用各自必要账户清单及审计，不强套ETF账表。
   研究脚本沿用已登记trial及公共preflight/claim的身份，不把原输入JSON哈希与含登记元数据的plan_hash比较，也不重写一套状态恢复。需要核对提交内容时比较其原字段；冻结结果中的plan_hash取正式trial。非必要不把稳定Base入口改到临时worktree；按SHA恢复旧原件，退出前核验后续执行不会依赖待撤销目录。
6. 每阶段后检查耗时提示，下一计划前处理必要复盘：写继续理由、剩余缺口及替代路径。来源超过30分钟、连续三次来源步骤未到经济试验、证据停滞一小时、同类账户异常或超过估时两倍触发检查。不是隐藏预算；获授权且仍有价值的工作继续。
7. 每项结果用 `research task-delivery` 登记completed或blocked、分类及精确结果引用；涉及正式试验时关联原`trial_id`。目标证据和收益证据分开；未核验旧结果不计本次完成。正式经济试验仍走原publication，先读中心结果，补反思，再决定下一项。交付前再查最新相关历史：结果引用原parent/trial、资格失败与允许动作，不能沿用旧报告中已过时的下一步。功效或开发未过不因时间流逝自动取得未来确认资格；普通观察建议无需另造研究卡。
   所有已回测候选补人读`review.md`：同cohort/资金/执行、相对真实Base及控制的收益风险、盈亏来源、持仓/现金/费用、坏阶段、资格与决策。复用现有机器归因，用`research economic-review`绑定六项解释、人读报告与真实证据，返回ref交给`task-delivery.economic_review_ref`。`task-progress`显示N（完整不同候选）、M（所有已回测候选）、R（已复盘）；N不足5继续新方向，R不足M先补已有账户分析，不重跑。无成交/部分失败也说明实际范围，不能把“N/A”当已有收益的复盘。
   独立探索没有直接父策略时按冻结的必要对照解释，不强造父策略；首个负结果不自动否定其他独立假设。新公式失败只约束已检验实现，不扩大成整个机制无效。看收益前先检查目标有真实差异且合法可执行；科学干预/活动/功效门槛仍按原定义，目标预筛不能充当完整回测或独立确认。
   首个候选完成可比较账户后，立即完成其经济复盘，再继续后续候选；先按冻结代码、实际目标/订单和直接父策略核对机制解释，纠正后才沿用报告格式。不要等整批结束才解释，也不凭策略名或模板推断阈值、作用层级和参照对象。按账表区分交易费、税款及毛/净损益；贡献排名限实际策略资产，全为负差就说明负差最小，不把未持有资产的零值当改善。不能把总成本、成交笔数或收益差单独当作因果证明。六项字段齐全只是机器检查，不能代替经济内容核对；不增加第二位审批人。纠正解释先保全旧版本，账户不受影响时只补复盘。
   宣称门槛通过或失败时，核对原评价函数及实际计算回执。来源发布次数、目标配置干预、实际成交有效干预、活动收益日和功效是不同量，不能相互替代，也不能把研究者保守判断写成未执行评价器的结论。若用某个计数给另一项设上界，须有当前定义下的证明并核对已知反例。未来新发布不会增加冻结旧窗口的证据；后续建议若依赖换窗口或新定义，必须明确其授权与重新预注册条件。事后发现此类错误时保留冻结结果、追加勘误并只补受影响路径，不能仅换停止措辞冒充原范围已完成。
   已有输入足够但停止推断缺证据时，先冻结定义，再执行能区分结论的最小目标检查；不要先看收益或为了流程强行放行来源不足的候选。在现有result/报告中分别写“已计算的门槛结论”“有原件依据的来源/映射缺口”“未执行”，引用相应回执或精确原件。结案前由执行者核对范围内每条路径，尤其全部受阻时检查是否还有输入已就绪却被推断跳过的路径；不新增表单或强制第二agent。
8. 先检查全部计划、比较与复盘逐项对应；`task-progress`达N≥5、M>0、R=M且没有未绑定结果，并且整体`ready=true`后才调用`research closeout`成功结案。明确要求额外参考集的任务须在mandate登记冻结`reference_matrix_ref`，由既有task-delivery登记参考矩阵结果；`research_ready`只表示5候选子项，`reference_matrix_ready`还须逐格核验账户、复盘与归档。Base/参考集不增加候选数；没有额外要求的任务维持原规则。来源/执行未准入不为凑数放行；可执行的资格失败比较仍如实分析。未达交付目标保持可continue，不能改成historical_diagnostic绕过。报告保留同cohort比较、失败、未触发路径及后续条件；收益／波动为年化时才标年化，回撤和Sharpe分别标单位。结案附结论及已有结果/报告引用，自动收齐任务报告Markdown、登记身份、归档回读并关联最终时钟。额外报告目录用`report_dirs`声明；修改docs须说明用途、状态和保留理由。NAS/MySQL失败阻止结案，可选观测失败只标缺失。
   单agent自行完成上述归档和授权报告整合，无需另开子任务。有subagent时，父任务直接派发，每条lane仅一个写入责任者，不嵌套转派后重复启动；清单/消息异常先查实际session、事件链和原派发者。各自归档，父任务引用已有回执整合，并在最终归档前刷新中央状态、lease、pending、候选及复盘数；确认从中心可找回原文和最终closeout回执后才清理worktree。报告是历史证据，建议不会自动成为当前规范。

每轮报告根README是阅读入口，候选产物放`candidates/<candidate_id>/`，回执放`receipts/`；已有冻结计划/结果只引用，不复制多种格式。一次研究脚本放`tools/research/<run_id>/`；大文件和临时回读放session对应artifacts，正式trial账户保留原目录。资金、Base、提款、角色和资格按lane合同，空账本先核实历史与真实Base再接入，不能从零重置旧研究或默认把控制组当部署策略。

恢复先刷新handoff、lease、session与原publication状态，复用`resume-publish`或已有交付尾部恢复。不要同时启动第二个恢复进程，不重算已核验账户或重复扣账。重复closeout复用内容身份；已冻结报告不能覆盖更新。继续同一任务不重开时钟；结案后的新工作另建关联任务，未知且不能恢复的故障如实受阻。

一轮研究可以得到“无合格替代，保留Base”的完整结论；持续研究不因写完一页报告自动终止，也不自动创建后台调度。不把历史收益较好说成已获准替代，不更改生产信号、原失败、曝光、预算和未来确认条件。记录研究结果和计时完整性分别是否通过。检索先用`storage search --lane LANE --run RUN_ID`或主题查询，再按SHA取原文；本地用限定docs/reports的rg补查。未命中及覆盖截断不证明新颖性。

## 当前状态读取

先读 reports/native-period-status.json 与当前需求链接；旧时点全文从 docs/history/pre-round12.references.json 按SHA取得。不要把历史前缀当最新授权。用户明确不开subagent时由Root承担全部复核，independent_reviewer=false。
