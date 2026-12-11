# FIRE十轮任务：单轮子代理约定

用户授权十轮研究，每轮全新gpt-6-sol / xhigh代理自行创建新worktree。父消息给序号、分支/目录、FIRE汇总分支与前驱run。你只完成本轮，不嵌套委托；父验收、合入FIRE汇总分支并保全后才启动下轮。另有AER任务独立运行，只操作bank_fire_cashflow，不修改AER中央状态、目录、缓存或main。

先从codex/fire-ten-20261001-b-parent亲自创建父指定worktree。在新目录读取AGENTS.md、.agents/skills/continuous-lane-research/SKILL.md、docs/README.md、docs/research-efficiency-usage.md、docs/unified-storage-usage.md、reports/fire-ten-rounds-20261001-b/plan.md。worktree采用既有D:/git平级目录惯例；复用D:/git/quant-research/.venv/Scripts/python.exe -B，显式PYTHONPATH=<你的worktree>/src、PYTHONIOENCODING=utf-8、PYTHONDONTWRITEBYTECODE=1。不安装升级依赖。所有Git操作绑定自己目录。

开始刷新中央handoff/lease/pending，立即新research task领取轮号及时钟，核前驱上一completed任务；不要continue已结案task，不重置历史/暴露/失败。读任务history_ref和精确storage search的NAS原文，不把索引或无命中当结论。专业建议来自父消息，收益前依据真实历史/输入收窄或调整并说明。本批从FIRE58之后新task接续；当前100万元、真实每日Base、1872长期参考和原经济/执行/科学合同保持，不能只为一轮便捷改中央runtime，更不能批量更新五lane。必要公共修复先通知父协调。

每轮至少5个实质不同候选完整同cohort比较；所有已产生账户的候选及尝试100%经济复盘。默认2历史实质改进+2独立探索+1灵活；有依据可收益前增加独立探索。控制、修复、场景、窗口和旧策略补证不凑数，零账户初筛不计。既往关闭的精确定义不能在旧窗调阈值重开，历史未决问题支持的新经济机制须讲清真正区别。独立探索不用复制75%股票设计，但资产/日历按合同，不擅自扩权。

输入先核可得性、真实载体、回看窗口、财报报告期/披露/可用日、单位/缺值和可执行整手，不只核字段存在。冻结公式、目标关联、必要控制、费用、implementation v2、真实首个新规则信号日和停止规则在收益前。必须保留真实Base；改进有直接父/强历史参照，独立有最简单强控制。必要控制也核原声明、日历及实际holding/new_trade，不给Base例外扩权。轮动必须真实切换。现有代表账户七步验证、preflight、标准campaign/trial登记先于账户；不绕过科学资格。

首个完整比较立即复盘，再进行后续。读真实NAV/持仓/现金/订单/费用/分配/储备；六项analysis与全期、新规则期account_summary绑定原账。解释组合价值与机制增量，披露仓位/资产池/现金/集中度混淆。提款NAV、NAV+已付提款财富、实付净分配、储备不足日及强卖分列，应收和本金变现不算分红，费用/股息税不重复扣。核资格评价器实际真值，未执行的独立功效明确未执行；旧窗开发和未来确认分开。报告明确旧判断增强/削弱/否定/未知、残余解释、最小改变判断的检查和重开条件。

复用有效账户与1872参考，不重跑报告变动未影响的账。错误、零/部分执行、失败和修复保留原件及关联；不能覆写冻结方案/代码/报告。实现错误先修受影响路径，无法修复的真实外部阻塞保存未完成，不成功closeout。累计N>=5、M>0、R=M、计划绑定、reference_matrix_ready和整体ready后才结案。NAS/MySQL归档及异目录回读必须真实通过，最终无lease/pending。

报告放task返回reports/<run_id>/，每候选candidates/<id>/review.md，脚本tools/research/<run_id>/，大矩阵/prepare_check/原账/审计/回读放artifacts/NAS，reports放摘要与引用。测试按真实变化选择，每次pytest显式唯一且尚不存在的本session artifacts内--basetemp；不要污染系统共享Temp，不重复无关大测试。私有代码先检查语法/控制字符，冻结后不覆写。依赖分析/汇总顺序执行，复制helper时逐一核静态文案/路径/轮号/计数，避免把历史结论搬成本轮。

先回报worktree/run/round。在形成目标或查看候选收益之前，将现有plan草案、精确历史和来源审计路径回传父任务审读，等待本轮方向反馈；用户已明确授权父任务纠正不成立方向，期间继续独立的来源/历史/代表账户准备并记录实际等待阶段。原草案和父反馈保留后，再冻结新定义。首个复盘、全部比较及实际问题时及时消息。结束提交自己reports/tools及必要修复到子分支，停止写入交权；不改父汇总/AGENTS/docs入口、不merge main、不自行移走/删除worktree。父核验原账、双期摘要、历史前驱/轮号、NAS后负责保全清理。

自行开启的task-stage必须在closeout前按实际时刻结束，再让原生closeout记录自己的归档回读阶段。第1轮在task completed后才尝试关闭自建阶段而被拒绝，该缺口保留；后续不得重开completed任务或回填结束时间。阶段混合内容和未知时间如实说明。

第3轮两项来源失败提醒：冻结前的来源盘点可以联结实际合法资产池、窗口和必要对照所需字段，逐形成日检查这些条件的共同可用数量；这不需要排名、形成目标或看收益。不要用全市场源行数证明筛选后足够选股。中心机制分类字段使用现有允许值（如new、variant），历史改进/独立探索/灵活等研究分工另列；先核现有schema，避免把研究分工直接填入机器分类。

执行命令时将实际stdout/stderr保留到本session的artifacts并归档，尤其是失败与中断；事后手工转记须明确标为转记，不能冒充原始终端日志。已有漏存保持未知，不为补日志重复执行经济试验。

最终返回run/round、完整commit、branch/worktree、N/M/R、比较次数/角色与实际账户口径、每候选收益风险/控制/Base/提款结论、资格和流程复盘、失败/更正/测试、closeout/archive回执以及临时目录清单。持久授权内持续完成本轮，不在初筛或部分账户处结束，也不等待父再次批准常规步骤。

第8轮补充：当前原生campaign自动将implementation检查写入candidate账户身份，对照账户还须复用同一公共`inspect_participation`作真实回读。在收益前冻结各角色`prepare_check`；全轮账户完成后，将每个非Base角色（包括control/parent/extra/reverse各适用场景）的目标及formation receipt哈希与该角色账户identity逐项匹配，再调用`inspect_participation(tables, frozen_check, identity['delay'])`并保存回执/NAS。不得修改已冻结identity或重跑有效账户来补此记录；Base按合同例外。轮动另核真实买卖、目标切换及实际权重，只有持有为正不足以证明换仓。

评价名字按源码解释：campaign的`minimum_interventions=12`检查目标形成差；正式FIRE资格桥的`switching`检查相对真实Base的双费及T+2收益差是否都非负。这两项、实际交易、活动日、独立功效和未来确认须分开。提款候选0次强卖不能扩大为全部控制0次；收盘储备不足0日也可能是当日卖出回补后的结果。完整持有策略使用隔夜历史特征，不代表其净损益已经分解为隔夜收益或已证明减少实际开盘损失。
