# 研究速查与接手入口

2026-09-12 最新：65—67 号 HKMA 来源检查完成，两 API 各 1,288 行、Base 区间各 1,242 行。六日核对发现五个 API／官网值冲突，一个官网自身残差；完整可用时间、原 H17 的 OIS 及来源资格仍未通过，A205 未设计。中心 broad_search、无 lease／待执行；67／68 项已用（53 工程／14 研究尝试），余 1 研究计划、2 尝试、36 请求，工程额度满。先读[港元来源复盘](../reports/aer-hkma-review.md)及中心 compact handoff；不要重复已完成脚本或用倒填值替代原来源。新工程必要性须按既有授权同账本有界修订。完整评价 0、未来确认 0／2、部署 0。以下保留旧冻结状态。

2026-09-12 最新：60—63 号完成 21 季度／441 行普通附息国债原公告条件读取；64 号 A204 招标前一日减仓相对 Base／星期控制仅有 2／3 次原规则抽样干预，未过目标门槛，0 账户、收益 N/A。原首发版本及实际发行资格仍未认证，来源失败与修复分别保留。中心 broad_search、无 lease／待执行试验，64／64 项用尽（50 工程、14 研究尝试），余 1 次尝试、80 请求；下一轮 205，新试验须先同账本有界修订。完整评价 0、未来确认 0／2、部署 0。先读[本批复盘](../reports/aer-treasury-auction-review.md)及中心 compact handoff，不重复 60—64 或调参重跑 A204。同 lane 中心查询串行执行，避免已观察到的行锁死锁。以下保留较早状态。

2026-09-11。正式状态以 NAS MySQL 为准，Git 是带日期的冻结说明；数据库失败不降级为本地权威。

最新：57—59 号将国债季度附件补至 23／23，覆盖真实 Base 所涉 21 季度，但部分公告时间仍未准入；未设计 A204。移动页附件及中文 URI 解析错误、旧盘点漏掉 2026Q3 的问题均已保留并修复。中心 broad_search、无 lease／待执行试验；59／60 项已用（46 工程、13 研究尝试），工程额度 0、余研究 1，另余 2 尝试、96 请求。新来源工程计划仍须同账本有界修订。完整评价 0、未来确认 0／2、部署资格 0，详见[来源补齐及时间复盘](../reports/aer-treasury-source-completion-review.md)。来源原件、解析代码实际版本及原失败不可重跑或覆盖。以下为更早状态。

最新：55／56 号国债发行来源检查得到 16／22 季度的可读附件，六季度缺口及发布时间边界保留，未设计 A204。中心 broad_search、无 lease／待执行试验；56／56 项用尽（43 工程、13 研究尝试），剩余 5 尝试、148 请求，下一经济轮次仍 204。新计划须先同账本有界修订，不能凭 broad_search 状态忽略零计划余额。完整评价 0、未来确认 0/2、部署资格 0，见[来源复盘及验收](../reports/aer-treasury-calendar-review.md)。以下为更早状态。

后续来源核对：USDA 主题属于旧 I194-H11。官方历史发布值不能补齐原合同的报告前库存消费比调查中位数；未设计 A204、未新增计划／回测，54／56 预算和原结果不变。见[USDA 历史与来源核对](../reports/aer-usda-history-review.md)。复用主目录虚拟环境时须显式设置 worktree 源码并核对实际模块路径，按[统一存储命令](unified-storage-usage.md#在backtesting中接手)执行。

最新：53 号修复原页“金融机构”解析句式后，外币数量 63 份发布／62 个月完整，52 号失败和扣账保留。54 号 A203 六账户必要载体均实现，四项开发功效全失败；普通 −0.514%／年，Base +0.624%、控制 −0.601%，全窗口 N/A。中心 broad_search、无 lease／待执行试验，已用 54／56 项（41 工程、13 研究尝试），剩余 2 个研究计划；下一轮 204，完整评价 0、未来确认 0／2。详见[外币数量复盘](../reports/aer-fx-quantity-review.md)，不要反转、放大或替换 A203 载体重试。以下保留较早状态。

后续历史复核：月末现金流已有 I194-R12，I87 日历／到期方向也已重开，不能因旧检索未命中而重立。`storage search` 已覆盖指定合同与 NAS 机制卡，并返回扫描缺口；本 lane 仍有 10 份旧文档未在当前 NAS 目录登记，不代表全历史已检索。预算及 51 项原试验不变，详见[历史检索复盘](../reports/aer-history-search-review.md)。

最新中心为 `broad_search`，无 lease、无待执行试验。50 号取得存款四分项的 62 个月变化量。51 号 A202 的固定期限控制从未买入 511010.SH，原三项功效通过不能认证机制比较；第四项功效也未过，全窗口 N/A。原六账户及统计保留，中心复盘追加必需配置失败。开发入口新增显式 `required_instruments`、首次正目标整手可行性和实际买入／持仓检查；旧一次性脚本保留其原评价器哈希，不直接重跑。已用 51 项（39 工程、12 研究尝试），52 项预算／39+13 分配不变，剩余 1 个研究计划、10 次尝试、240 次数据请求，下一轮 203。9 个 development parent 是机械计数；完整评价 0、未来确认 0/2、部署资格 0。先读[财政存款及 A202 复盘](../reports/aer-fiscal-maturity-review.md)，再读中心状态，不重复运行 25—51 号。A201 及旧消耗见[上一批](../reports/aer-credit-investment-review.md)。本次测试目录已移至 `D:/quant-research-temp-20260911/a202-verification` 待手动删除，原位置移空。下文为较早阶段。

```powershell
./.venv/Scripts/quant-research.exe research handoff --lane adaptive_etf_rotation --compact
./.venv/Scripts/quant-research.exe storage search --lane adaptive_etf_rotation --query funding
```

用户随后明确要求在 worktree 持续探索并先验证 8000 积分内数据。本次在同一账本有界追加 24 项计划，原消耗和科学门槛未重置。冻结时点为 broad_search，无 lease、无待执行试验：已用 41 项计划（32 工程、9 研究尝试），6 个已复盘开发母方向，完整候选评价 0、未来确认 0/2、review_ready 0，下一经济轮次 200。详情见[本批研究与来源复盘](../reports/aer-data-ready-research-review.md)、[A199 复盘](../reports/aer-continuous-information-review.md)、[商品指数来源核对](../reports/aer-commodity-source-review.md)及[追加依据](adaptive-etf-data-ready-continuation.md)。

工作区为 `D:/git/quant-research-worktrees/aer-iter197`、分支 `codex/aer-iter197`；中心引用含该工作区的冻结材料。先确认中心身份与 lease，不在原工作区重复运行已完成的 25—41 号脚本，也不删除正式材料或工作区来清理测试文件。

实际部署 Base 是已核实的 adaptive_etf_rotation_top1 当前规则逐日前缀；原 30 账户与补齐行情后的 30 账户分别保留。精确身份、Cohort 收益风险和限定范围见 [Base 复盘](../reports/aer-cohorts-v1/base-review.md)及[最终研究／来源复盘](../reports/aer-cohorts-v1/source-and-funding-review.md)。A01／A02／A12 均未通过原开发功效门槛，全窗口候选收益为 N/A。

前次框架改进和最终验证见[实施与验收](framework-hardening.md)。新代码需要显式冻结新的运行版本才能执行原 lane；旧证据仍按旧代码身份恢复。annotate-work 仅补历史工作的分类及证据引用，不改原 plan、账簿、消耗、失败或样本曝光。

2026-09-11 后续清理：用户授权将此前保留的五个测试临时目录移至 `D:/quant-research-temp-20260911`，供用户手动删除。搬移及逐文件哈希核验完成，原位置均已移空；[搬移回执](../reports/aer-cohorts-v1/temporary-transfer-20260911.json)与 NAS 清单保留。历史删除拒绝记录仍有效，但不再表示这些目录还留在工程内。

新增 A197 在 609 日无实质干预；A198 有 23／20 次实际干预，但普通开发收益低于 Base，四比较功效均不足。均为 inconclusive，全窗口候选收益 N/A。43 载体已数据准入，未纳入的 7 个载体不能先设计后补数。`storage search` 现在同时召回持续账本中的旧开发失败，读精确定义再提出下一项。

34 号复核保留 iter152 汇总 15 项来源通过与逐项 10 项阻塞的冲突，以精确逐项合同为准；其余 5 项也没有替代资格。A198 原生账户复算确认，按当前噪声假设再加 252 日仍不足以修复开发功效。期权文档积分门槛不等于新数据准入；集合竞价单独权限、历史始于 2025 年，不能认证 2021—2023 开盘容量。不要重跑这些旧定义或把一个短新增窗口当作统计修复。

下一步先确认中心剩余预算和状态。历史首发、严格开盘容量、真实候选完整评价、未来确认和影子／切换资格仍未完成，工程回归不能替代它们。没有新增自动唤醒任务。

其他 lane 的正式已发布判断仍为五 lane 共 75 项、3 观察、2 执行阻塞、70 关闭、部署 0；本次未开展其他 lane 研究。按 lane 读取[深度报告](../reports/second-pass-v1/README.md)，或用 `python tools/research_status.py --lane LANE` 查询中心；离线输出必须明确标为历史快照。

操作入口：[统一存储](unified-storage-usage.md)、[持续研究](continuous-research-usage.md)、[开发进度](development-plan.md)、[架构](architecture.md)。旧版本的详细判断与入口全文保存在[交接历史](agent-handoff-history-20260911.md)，其中“当前／未启动／正运行”仅描述当时阶段，不能覆盖本页或中心状态。

36 号 PCF 实际六次请求已完成：两只代表 Base ETF 在 2021／2023 必要日期均空响应，2026 年有数据；未设计新策略。35 号零请求启动失败及预留消耗保留。见[PCF 准入检查](../reports/aer-pcf-source-review.md)。随后同账本把 4 个未用研究名额转为工程，总计划仍为 48；目前工程 32/32、研究 9/16。

37／38 号取得上期所 2023／2024 方案、锡变更通知及易盛 22 期 CCW／53 个去重换月事件。玻璃 2023-12-01 新旧均 FG405 的原表冲突未裁决；上期所 2024 权重表日期为周日也未擅改。来源尚未获得原 R07 完整准入。接续先读[商品来源复核](../reports/aer-commodity-source-review.md)，易盛列表已含完整正文，不重复下载现有详情或重建旧聚合点位。

39／40 号核对原 R07 的 60 个月末和 185 个近月投影，原始玻璃冲突影响四个月末的来源可信性，不能仅凭名义换月已结束认证新合约。2024 上期所 PDF 此前已保存，本批为同哈希重复核验。39 完成后状态分类被拒，40 追加显式资格诊断收敛，原成功结果未重写。A199 的 6 个原生开发账户完成，普通年化 −1.650%，Base +0.624%，控制 −1.551%；功效约 2%—13%，不得开放全窗口或调参。开发执行器已防止完成后错误再次调用已释放 lease 的 fail；旧账户继续绑定原代码哈希。

最新历史修订：先读 [late-history-review](../reports/aer-late-history-review.json)。未带 iter 编号的 `five_round_development_v3` 有75命名定义、152账户、0准入，并非75独立机制；A198与其A03／A04／A05相关，A199与A01／A07相关，不把组合公式当独立新alpha。中心的6个development parent仅是账本计数。后续 `storage search` 同时做空查询的最新lane批次发现和机制／中文公式检索，不能只靠英文主题或iter编号。旧可变Git投影的证据引用已在新增复盘中按原哈希从NAS恢复，原引用及原报告字节保留。
