---
name: continuous-lane-research
description: Start or continue one round or sustained research in any registered quant-research lane, with central history, task timing, representative validation and durable closeout. Trigger on a broad lane research goal; the user need not name the skill or provide workflow details.
---

# 持续研究共同流程

用户只给研究方向和目标即可。读取 `docs/README.md` 和 `docs/research-efficiency-usage.md` 的实际命令；从 `lanes/adapters.py::REGISTRY` 确认lane，再读取其合同和已有专用skill。新lane也必须先有合同和标准适配器，不能靠改名跳过关口。

命令使用本工作区的源码：在仓库根目录设置`PYTHONPATH=<本工作区>/src`，再用已有Python环境执行`python -m quant_research.cli`。task/continue会在写入前拒绝另一个checkout的意外导入。记录的公共运行时与已核验的冻结经济provider可以不同，后者仍走原依赖验证。普通单agent在当前项目工作；仅需隔离时创建worktree。

1. 接手后立即 `research task --lane LANE --goal "本次目标"`；已有未完成任务则 `research continue --lane LANE`。任务生成根编号、历史索引、原合同引用和总时钟，不修改中心暂停状态或授权。跨worktree恢复可带原 `--run-id`，保留原时钟和缺口。读取返回的历史索引及中心handoff，先处理原有待执行、失败恢复和反思。
   用户要求“一轮”时，在经济登记前用同一task/continue的`--input`保存简短`round_scope`：研究问题、筛选范围、交付及结束条件。范围变化在报告解释，中心保留原session版本。范围不是资源硬上限或固定候选数；不能因为没有替代而无限扩大，也不能用任意少量检索冒充充分筛查。“持续到找到”沿用其持续目标，真实受阻时说明未完成部分。
   新用户目标授权的是本次lane研究；已暂停或已结案的旧任务不能继续其时钟。处理真实pending后，从全lane相关历史与可用输入确定新一轮范围，不机械照抄旧next_action：某个旧方向的重开条件只约束该方向，不意味着其他独立方向都被禁止。在既有范围/报告中说明为何选这些路径、排除什么以及为何足以结束本轮；未完成的旧任务才用continue恢复。
   从本session绑定的mandate核对`target/benchmarks`、真实`strategy_id/reference_refs`、资金及费用；用现有合同验证入口，不另填Base登记表。研究最佳与部署策略分别标明，同cohort独立起账比较。缺失或冲突据实受阻，不能挑较弱快照。新方案／报告放返回的`report_directory`，数据和日志留artifacts/NAS；冻结方案仍须在看目标与收益前按原流程登记。
2. 设计、历史阅读、沟通或等待开始时使用 `research task-stage --lane LANE --phase reading` 等命令；结束时提交返回的span-id。没有记录的过去时间保持未知。新子进程在 `session_scope` 内启动，自动继承根任务和日志清单。
3. 选题先执行 `storage search --lane LANE`，读取精确旧文档和原件。研究卡写历史引用及分类：new、inherited、variant、reopening、duplicate或unknown；同时评估数据、时点、有效样本及原功效门槛。代码只核查引用和分类存在，经济差异必须由研究者解释。旧机制换名不算新机制；数据未就绪不先凑满候选数。
4. 使用 `continuity.representative.validate_delivery` 对已有准入的代表账户验证准备、回放、保存、审计、身份列映射比较、报告、NAS和回读，再用 `research task-validation` 登记回执。选择同交易模型、资金和适用边界；本次代码不同或回执缺步骤会失效。可以先验证一个已有Base，不得为测试流程放行经济门槛失败的候选。失败时复用已核验账户，完成剩余交付。
5. 通过公共direction/plan/claim/run或标准campaign入口研究。入口强制检查上下文、历史和代表回执。冻结provider使用明确模块映射和公共加载检查；执行在现有独立worker进程中进行，不能在并发线程里替换模块。保留旧冻结文件，不能忽略新门槛冒充当前资格。
   研究脚本沿用已登记trial及公共preflight/claim的身份，不把原输入JSON哈希与含登记元数据的plan_hash比较，也不重写一套状态恢复。需要核对提交内容时比较其原字段；冻结结果中的plan_hash取正式trial。非必要不把稳定Base入口改到临时worktree；按SHA恢复旧原件，退出前核验后续执行不会依赖待撤销目录。
6. 每阶段后检查耗时提示，下一计划前处理必要复盘：写继续理由、剩余缺口及替代路径。来源超过30分钟、连续三次来源步骤未到经济试验、证据停滞一小时、同类账户异常或超过估时两倍触发检查。不是隐藏预算；获授权且仍有价值的工作继续。
7. 每项结果用 `research task-delivery` 登记completed或blocked、分类及精确结果引用；涉及正式试验时关联原`trial_id`。目标证据和收益证据分开；未核验旧结果不计本次完成。正式经济试验仍走原publication，先读中心结果，补反思，再决定下一项。交付前再查最新相关历史：结果引用原parent/trial、资格失败与允许动作，不能沿用旧报告中已过时的下一步。功效或开发未过不因时间流逝自动取得未来确认资格；普通观察建议无需另造研究卡。
   宣称门槛通过或失败时，核对原评价函数及实际计算回执。来源发布次数、目标配置干预、实际成交有效干预、活动收益日和功效是不同量，不能相互替代，也不能把研究者保守判断写成未执行评价器的结论。若用某个计数给另一项设上界，须有当前定义下的证明并核对已知反例。未来新发布不会增加冻结旧窗口的证据；后续建议若依赖换窗口或新定义，必须明确其授权与重新预注册条件。事后发现此类错误时保留冻结结果、追加勘误并只补受影响路径，不能仅换停止措辞冒充原范围已完成。
   已有输入足够但停止推断缺证据时，先冻结定义，再执行能区分结论的最小目标检查；不要先看收益或为了流程强行放行来源不足的候选。在现有result/报告中分别写“已计算的门槛结论”“有原件依据的来源/映射缺口”“未执行”，引用相应回执或精确原件。结案前由执行者核对范围内每条路径，尤其全部受阻时检查是否还有输入已就绪却被推断跳过的路径；不新增表单或强制第二agent。
8. 本轮范围内事项完成或确实受阻后，先检查计划事项与交付逐项对应，明确“研究完成／路径未触发／正式替代”三种结论；未放行的新候选不为验收补算账户。报告保留同cohort比较、失败、未触发路径及后续可执行条件；收益／波动为年化时才标年化，最大回撤和Sharpe分别标单位。调用 `research closeout`，附结论及已有结果/报告引用；自动收齐本任务报告目录Markdown、登记文档身份、归档回读并在回执关联最终时钟。额外报告目录用`report_dirs`声明；本次修改docs须说明用途、状态和原位保留理由。实际NAS/MySQL失败阻止结案，可选观测失败只标缺失。
   单agent自行完成上述归档和授权报告整合，无需另开子任务。有subagent时，各自归档，父任务只整合授权报告并引用已有回执；确认从中心可找回原文后才清理worktree。报告是历史证据，建议不会自动成为当前规范。

恢复先刷新handoff、lease、session与原publication状态，复用`resume-publish`或已有交付尾部恢复。不要同时启动第二个恢复进程，不重算已核验账户或重复扣账。重复closeout复用内容身份；已冻结报告不能覆盖更新。继续同一任务不重开时钟；结案后的新工作另建关联任务，未知且不能恢复的故障如实受阻。

一轮研究可以得到“无合格替代，保留Base”的完整结论；持续研究不因写完一页报告自动终止，也不自动创建后台调度。不把历史收益较好说成已获准替代，不更改生产信号、原失败、曝光、预算和未来确认条件。记录研究结果和计时完整性分别是否通过。检索先用`storage search --lane LANE --run RUN_ID`或主题查询，再按SHA取原文；本地用限定docs/reports的rg补查。未命中及覆盖截断不证明新颖性。
