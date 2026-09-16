---
name: continuous-lane-research
description: Start or continue sustained research in any registered quant-research lane, with central history, task timing, representative validation and durable closeout. Trigger on a broad lane research goal; the user need not name the skill or provide workflow details.
---

# 持续研究共同流程

用户只给研究方向和目标即可。读取 `docs/research-efficiency-usage.md` 的实际命令；从 `lanes/adapters.py::REGISTRY` 确认lane，再读取其合同和已有专用skill。新lane也必须先有合同和标准适配器，不能靠改名跳过关口。

1. 接手后立即 `research task --lane LANE --goal "本次目标"`；已有未完成任务则 `research continue --lane LANE`。任务生成根编号、历史索引、原合同引用和总时钟，不修改中心暂停状态或授权。跨worktree恢复可带原 `--run-id`，保留原时钟和缺口。读取返回的历史索引及中心handoff，先处理原有待执行、失败恢复和反思。
2. 设计、历史阅读、沟通或等待开始时使用 `research task-stage --lane LANE --phase reading` 等命令；结束时提交返回的span-id。没有记录的过去时间保持未知。新子进程在 `session_scope` 内启动，自动继承根任务和日志清单。
3. 选题先执行 `storage search --lane LANE`，读取精确旧文档和原件。研究卡写历史引用及分类：new、inherited、variant、reopening、duplicate或unknown；同时评估数据、时点、有效样本及原功效门槛。代码只核查引用和分类存在，经济差异必须由研究者解释。旧机制换名不算新机制；数据未就绪不先凑满候选数。
4. 使用 `continuity.representative.validate_delivery` 对已有准入的代表账户验证准备、回放、保存、审计、身份列映射比较、报告、NAS和回读，再用 `research task-validation` 登记回执。选择同交易模型、资金和适用边界；本次代码不同或回执缺步骤会失效。可以先验证一个已有Base，不得为测试流程放行经济门槛失败的候选。失败时复用已核验账户，完成剩余交付。
5. 通过公共direction/plan/claim/run或标准campaign入口研究。入口强制检查上下文、历史和代表回执。冻结provider使用明确模块映射和公共加载检查；执行在现有独立worker进程中进行，不能在并发线程里替换模块。保留旧冻结文件，不能忽略新门槛冒充当前资格。
6. 每阶段后检查耗时提示，下一计划前处理必要复盘：写继续理由、剩余缺口及替代路径。来源超过30分钟、连续三次来源步骤未到经济试验、证据停滞一小时、同类账户异常或超过估时两倍触发检查。不是隐藏预算；获授权且仍有价值的工作继续。
7. 每项结果用 `research task-delivery` 登记completed或blocked、分类及精确结果引用。目标证据和收益证据分开；未核验旧结果不计本次完成。正式经济试验仍走原publication，先读中心结果，补反思，再决定下一项。
8. 达到用户目标或出现真实等待条件时，调用 `research closeout`，附结论及已有结果/报告引用；自动汇总计时并归档回读，重复调用复用同一内容。实际NAS/MySQL失败阻止结案，可选观测失败只标缺失。继续同一任务不重开时钟；结案后的新工作另建关联任务。

持续研究不因写完一页报告自动终止；也不自动创建后台调度。不把历史收益较好说成已获准替代，不更改生产信号、原失败、曝光、预算和未来确认条件。记录研究结果和计时完整性分别是否通过。
