# 研究速查与接手入口

2026-09-12 后续：共同窗口38已完成17窗口／204账户及NAS12账户／96表恢复，原候选普通四项10/17、三路径及对照6/17、正式替代0；[来源更正后的共同复盘](../reports/trend-history-capital-v1/corrected-common-review.md)及共同参照已登记中心。来源39以49次供应商请求补得近期大宗交易与股东增减持的完整查询区间，原始截断、失败和重复行均保留，数据仍须公式准入。批次40已启动473个原候选、15个历史窗口、3条路径，共934组唯一策略及对照；实际进度和lease查中心。两个近期窗口及其余205个定义尚未完成，不得把目标准备比例当作全任务完成率。

2026-09-12 验收37完成：94只ETF/LOF通过来源执行检查，1,472次原生信号重算、三条1,473天完整10万元Base、新进程双向成交审计及NAS八表恢复均通过，已知停牌期间禁止开盘成交为0。普通／双倍滑点／T+2期末净值相对旧来源分别变化284.43／293.77／6,553.16元；必须重建17个共同窗口，不能沿用旧基准收益。473个历史候选目标哈希未变。510190的2022-03-02仍缺证，其他日期和窗口须显式按范围验收。`tools/trend_history_common_correction.py`准备执行同17窗口／204账户来源更正，先从中心核对实际登记及lease。来源更正入口按研究计费，要求原完成记录附有更正证据、来源实际变化且原公式／本金／费用／规则不变；旧完成与失败账目均保留。

2026-09-12 来源及计数更正：批次34因交易所已证实的开盘停牌冲突，在575／929组完成后停止，中心登记数据失败、保留全部预算消耗。原计数漏掉负数记录的卖出，双向复核后已归档历史包26,190账户中有9,060笔禁止开盘成交；旧T22共同Base及对照另有54笔。旧数值、错误计数和审计身份保留，但更正来源后的共同基准和受影响账户必须重新验证或执行。详见[追加计数更正](../reports/trend-history-capital-v1/source-correction-review-v2.md)及其链接的原复盘。同一678项／17窗口任务继续，来源验收和33只已选早期标的补录先于新的候选账户；先用中心handoff核对实际lease，不按下段旧阶段状态直接重跑。

本 worktree 的趋势跟踪任务已在唯一中心 `lane:trend_following` 登记。接手先运行 `research handoff --lane trend_following --compact`。2026-09-12 用户授权[历史潜力策略10万元复测](trend-history-capital-requirement.md)，中心已恢复该任务。库存23及恢复27已冻结678个潜力条目，未登记历史仍未知。验收31完成473个ETF候选的执行来源覆盖、51个既有10万元Base账户审计、完整8表重建及3条执行哨兵；原始目标缺失、早期净值代理、衍生品和近期公式延展继续处理。42个候选涉及原代码的次日可用性掩码，缺陷随诊断保留，不获得时点资格。批量研究入口为 `tools/trend_history_batch.py`，必须先核对中心lease和计划，不能重跑已登记定义／窗口或重置预算。下面的 AER 说明属于另一 lane。

此前2026-09-11的10万元标准化及原17个cohort/204账户重测已完成；普通四项10/17、三路径及对照6/17、正式替代0，完整[新本金结果与复盘](../reports/trend-capital-v1/README.md)已归档。资金配置见 `src/quant_research/data/trend_backtest.json`。保留旧1万元账户及所有失败；复测22作为已完成参照按哈希复用。

2026-09-12 检索复核：当前候选与旧 lane 全部策略的统一10万元横向排名尚未完成，不得称为全 lane 最优。跨工作区查询、NAS报告精确版本及比较范围见[检索与范围说明](../reports/trend-capital-v1/comparison-scope.md)。本分支的代码、skills与文档尚未合并main；查询应包含中心连续研究记录，不能只读旧发布列表。

2026-09-11。正式状态以 NAS MySQL 为准，Git 是带日期的冻结说明；数据库失败不降级为本地权威。

```powershell
./.venv/Scripts/quant-research.exe research handoff --lane adaptive_etf_rotation --compact
./.venv/Scripts/quant-research.exe storage search --lane adaptive_etf_rotation --query funding
```

当前 adaptive_etf_rotation 的原 24 项预注册额度已用尽，paused，无 lease、无待执行试验。已完成 3 个开发母方向的回测与诊断复盘，完整候选评价 0，未来确认 0/2，review_ready 0；下一轮尚未启动。新增工程维护不增加额度，不改变旧 193—195 未完成配额。

实际部署 Base 是已核实的 adaptive_etf_rotation_top1 当前规则逐日前缀；原 30 账户与补齐行情后的 30 账户分别保留。精确身份、Cohort 收益风险和限定范围见 [Base 复盘](../reports/aer-cohorts-v1/base-review.md)及[最终研究／来源复盘](../reports/aer-cohorts-v1/source-and-funding-review.md)。A01／A02／A12 均未通过原开发功效门槛，全窗口候选收益为 N/A。

本次框架改进和最终验证见[实施与验收](framework-hardening.md)。新代码需要显式冻结新的运行版本才能执行原 lane；旧证据仍按旧代码身份恢复。annotate-work 仅补历史工作的分类及证据引用，不改原 plan、账簿、消耗、失败或样本曝光。

2026-09-11 后续清理：用户授权将此前保留的五个测试临时目录移至 `D:/quant-research-temp-20260911`，供用户手动删除。搬移及逐文件哈希核验完成，原位置均已移空；[搬移回执](../reports/aer-cohorts-v1/temporary-transfer-20260911.json)与 NAS 清单保留。历史删除拒绝记录仍有效，但不再表示这些目录还留在工程内。

下一步先确认中心暂停原因与预算；追加研究需新的明确预算授权。历史首发、严格开盘容量、真实候选完整评价、未来确认和影子／切换资格仍未完成，工程回归不能替代它们。没有自动唤醒任务。

其他 lane 的正式已发布判断仍为五 lane 共 75 项、3 观察、2 执行阻塞、70 关闭、部署 0；本次未开展其他 lane 研究。按 lane 读取[深度报告](../reports/second-pass-v1/README.md)，或用 `python tools/research_status.py --lane LANE` 查询中心；离线输出必须明确标为历史快照。

操作入口：[统一存储](unified-storage-usage.md)、[持续研究](continuous-research-usage.md)、[开发进度](development-plan.md)、[架构](architecture.md)。旧版本的详细判断与入口全文保存在[交接历史](agent-handoff-history-20260911.md)，其中“当前／未启动／正运行”仅描述当时阶段，不能覆盖本页或中心状态。
