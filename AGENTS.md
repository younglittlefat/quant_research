# Quant Research 工作契约

2026-09-13 主干整合：趋势研究代码、10万元资金配置、报告及退役索引已合入本main，后续从D:/git/quant-research接手。中心trend_following保持暂停；两个lane的内部资源上限已按用户要求取消，累计用量、失败和统计确认规则不变。旧worktree的产物原样迁到本目录artifacts，冻结证据不改写；运行路径投影、验证与worktree撤销状态见reports/trend-mainline-merge-v1/README.md。下面带日期的趋势及AER阶段记录只描述当时状态，不能覆盖中心handoff。

本 worktree 的趋势跟踪任务：标准回测本金为 **10 万元人民币**，统一读取 `src/quant_research/data/trend_backtest.json`。2026-09-11 原17个cohort/204账户同资金独立起账重测完成并归档；普通四项10/17、三路径及对照6/17、正式替代0，见[10万元复盘](reports/trend-capital-v1/README.md)。旧1万元证据和失败按原合同保留。接手先读中心 `research handoff --lane trend_following --compact`、[趋势任务要求](docs/trend-continuous-requirement.md)及 `.agents/skills/trend-following-research/SKILL.md`；本次有界任务结案后暂停。资金变更只覆盖回测，不改变生产账户。下面的 AER 状态属于另一 lane。

2026-09-11 最新：真实 Base 的原30账户和补齐行情后的30账户已核对；A01／A02／A12同风险开发功效均不足，全窗口候选收益N/A。159948停牌来源与估值／禁止开盘成交修复完成，失败预算保留。RESEARCH-RECOVERY-22已完成42账户／294表NAS恢复及新进程同任务验收；原24项预注册预算用尽，中心状态paused、无lease、无待执行试验。最新[研究与来源复盘](reports/aer-cohorts-v1/source-and-funding-review.md)；先读中心handoff确认lease及最终暂停状态，下文是较早阶段记录。

本工程承载独立量化研究框架。项目知识和开发进展在Git维护；正式状态及证据按下述中心存储合同保存。父目录中的通用记忆与社交工作流不作为本项目开发流程。

0.6.0存储规则优先于下方历史版本说明：正式记忆与lane状态使用NAS MySQL；证据使用NAS哈希归档；本地JSON/Git报告是冻结投影，SQLite只允许工程fixture。先读docs/unified-storage-usage.md。`storage search`必须用于提出新方向前的历史检索，`research handoff --lane`用于恢复；不得换工作区重置预算。数据库不可达时不能静默把本地缓存当权威。原始研究判断、旧轮次及缺失证据边界保留，见reports/storage-v1。

- 本次初版由主 agent 亲自完成，禁止 subagent 或委托研究。
- 查询研究结论或接手 lane，先读 `docs/agent-handoff.md`；可用 `python tools/research_status.py` 读取既有权威结果，无需先加载完整开发日志。
- 开始或恢复工作先读 `docs/development-plan.md`；设计以 `docs/architecture.md` 为准。
- 保留 backtesting 的科学边界、历史轮次与失败记忆；旧平台的目录、基类、报告格式通过迁移接口转换，不自动进入新内核。
- 内核不得导入旧工程、数据库、调度器、Web API 或 Agent SDK。
- 研究执行、证据资格、归档状态分别记录。来源失败或账目错误不能计为完成的负结果。
- 每个研究子项必须有独立经济机制；参数变体、控制组和数据准备不占研究配额。
- 先冻结假设、来源、公式、比较、样本、费用及判断规则，再查看候选收益。已经看过的数据不能重新称为独立样本外。
- 凭据只经本地已有安全机制读取，不进入代码、产物或日志。默认复用既有市场数据写入链路。
- 中文使用 UTF-8，通过 apply_patch 或显式 UTF-8 原子写入；提交前做文本健康检查。
- 所有测试与结论绑定实际代码、配置和数据快照。发现旧结果错误时保留差异原因，不能为了数值一致复制错误。
- 本任务授权研究、必要补录和初版 Git 提交；不包含实盘交易、生产信号变更或外部消息。

当前主干main、版本0.6.0。中心决策与reports/latest.json冻结投影按lane登记：原四lane为second-pass-v1，新增FSTA为fsta-round02。75项经济卡、375个代表窗口完成，3观察、2执行阻塞、70关闭、部署0。FSTA虽有06/05/13方向线索，收益/Sharpe/容量仍未完整通过；禁止凭改善数值自动晋级。

持续研究入口为docs/continuous-research-usage.md及research handoff --lane。外围事务账本保存方向、广域探索、试验/样本和预算；固定评价器重算账户，未来确认一次封存。2026-09-11用户已选择adaptive_etf_rotation，原lane从waiting_data恢复；实际函数1262日及30账户/210表重建通过，A12开发功效不足已保留inconclusive；109条已证实缺失行情正按SOURCE-REPLAY-13在独立研究副本重建，见reports/aer-cohorts-v1/research-review.md。首发时点及晋级资格仍未认证；原reports/aer-continuous-v1诊断和旧失败保留。其他lane未启动，合成演练不推进真实轮次。恢复须先检查中心有效lease、绑定真实Base与lane执行资格、核对历史轮次；不得重复运行或用fixture资格替代真实证据。正式研究使用跨工作区全局唯一的MySQL lane账本，不得新建空账本重置尝试。

0.4工程优化和预测记录见docs/optimization-usage.md及reports/optimization-v1。先用memory命令按机制/失败层召回旧证据；相关命中仅提示，同lane精确定义仍须重开。共享缓存须显式指定、完整审计、复制到本run。数据重开需旧/新来源的实际消费投影差异。learning日志追加预测/验证/带理由的修订，不覆盖原反例；工程支持或反证不能替代策略研究。OPT-P01速度条件通过、峰值内存条件反证；OPT-P02和FSTA06容量命题待验证。

原四lane回测仍为initial-v2/snapshots-v2，后续研究用已裁决snapshots-v3；FSTA使用snapshots-fsta-v4、独立连续份额模型，需显式1亿元资本，不能冒充整手/分红税/ADV约束已实现。历史重放和新研究有不同身份；新发布使用tools/publish_research.py同步登记与负记忆，勿手工只改一边。禁止把FIRE零国债持仓或EMN04旧观察结论当有效晋级依据。
