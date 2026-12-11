# Quant Research 工作契约

范围以用户当前目标为准；历史报告、旧“下一步”和其他任务暂停不构成当前授权。根契约只维护通用研究约束与阅读路由，进度、预算和运行参数留在所属任务。

## 先确定任务，再读取材料

| 任务 | 必读入口 |
| --- | --- |
| 普通文档或局部代码修改 | 本文件及直接相关代码/规格；不启动研究任务 |
| 信号层开发与工程验证 | [框架总需求](docs/research-signal-and-cohort-execution-requirements.md)及其中信号层路由 |
| 多cohort执行层开发 | 同一总需求及其中执行层路由 |
| 计时、提速或批量回测 | 总需求§8 |
| 一轮或持续lane研究 | [共同研究skill](.agents/skills/continuous-lane-research/SKILL.md)、对应lane合同；从REGISTRY确认lane |
| 趋势lane研究 | 另读[趋势skill](.agents/skills/trend-following-research/SKILL.md) |
| 历史策略拾遗与重构 | [拾遗需求与全周期验收](docs/research-framework/historical-strategy-reconstruction.md) |
| 独立回测服务、历史同周期复测或受控结果 | [服务要求](docs/research-framework/independent-backtest-service-requirements.md)和[调用及采用范围](ops/backtest_service/README.md)；只可将受信环境的完整回执用于对应已切换范围 |
| 全 lane 防前视偏差、防投机治理与反例验收 | [防前视治理需求](docs/research-framework/anti-lookahead-governance-requirements.md)（全 6 线及新 lane 通用） |
| NAS引用、归档或恢复 | [统一存储用法](docs/unified-storage-usage.md)的对应操作 |

本机工程服务已登记的试验统一用 `ops/backtest_service/client.ps1` 提交冻结的试验 ID 和定义摘要。报告须写明环境、运行 ID 和归档产物摘要，引用前用 `verify` 核对完整角色与账表。未登记的新定义先交操作员准入；服务故障沿同一运行恢复。自行计算的收益只能用作诊断。生产采用范围以服务入口登记为准。

趋势、FIRE、AER、红利的新账户计算统一使用默认 Rust 通用订单服务。禁止用旧 Python 回测服务或本地回放补算这四线的研究结果。活动任务按[四线研究入口](ops/backtest_service/README.md#四线日常研究)提交。历史策略沿中央 `result_ref` 或原实例的 `verify` 查询，查询无需迁移策略。

读取历史回测时以中央任务当前交付的 `result_ref` 为准。已替换格使用新服务签名的账户、收益与逐格限制。原始 SHA 用于重现冻结合同和审计，旧工作目录或归档副本不再充当该格的当前结果。

27 个历史候补的回执按[候补服务入口](ops/backtest_service/README.md#查询-27-个候补的历史复测)检索。FIRE 用 `fire-reserves` 实例，其余用 `reserves`。同名、同年可能有不同股票池或真实基准，引用时核对中央比较编号；已签回执可直接验签读回。

ETF 轮动研究使用 C889 基准时，先按[基准领取说明](docs/research-framework/historical-strategy-reconstruction.md#后续研究如何领取-c889-基准)选择与合同匹配的输入版本，通过 `batch-base-stream` 领取。将返回的 `native_base_ref` 交给候选声明，再沿原流程回测账户。

FIRE 用已支付分红选股时，按[公共信号组件](docs/research-framework/README.md)选择送转股可用日或经济除权日口径，传入本次形成日、股价与事件。走同一组件的新策略首次生成信号即可使用按日索引。

只跟随当前任务明确要求的阅读路径；参考链接不是全文必读清单。生产任务的阶段、资源与冻结窗口只约束该任务及实际受影响路径。新任务不得自动恢复已暂停任务。原生480定义／3840格补录已于2026-11-07退役，其契约、交接与Round12/13仅作历史，不约束新研究或历史策略重测、复盘。

## 研究正确性

- **实盘候选点名规则（2026-11-30，2026-12-07 增补）**：现有及后续策略统一按[点名规则](docs/research-framework/live-strategy-nomination.md)与[防前视治理需求](docs/research-framework/anti-lookahead-governance-requirements.md)列单。2020 年起普通连续账户相对当前实盘策略须累计净收益严格更高且超过 `C3` 噪声余量、最大回撤不更深、`2×成本` 与 `+1日延迟` 均不倒挂；点名行强制展示 2020 全段 `C1–C10` 体检标记（不设多 Agent 常规审阅流程）。原科学评价、功效、未来窗口与影子期保留供参考。列单后由用户点名才切换。
- 先精确检索中心历史并读相关原文；未命中不证明新颖性。新机制、继承、变体、重开、重复与未知分别说明，参数和控制不充当独立机制。
- 数据必须在实际授权范围内可得（现有Tushare为8000积分范围）；来源、发布时点、修订版本、真实载体及执行单位须有证据。凭据只经既有机制读取，不进入日志或产物。
- 看目标或收益前冻结假设、输入、公式、真实Base、必要控制、cohort、费用和停止规则；资本及角色从对应合同取得。独立cohort按规定资金空仓起账，禁止缩放旧净值冒充新账户。
- 保留真实订单、持仓、现金和NAV；PIT、经济/科学门及原评价函数不得因工程优化放宽。来源事件、目标变化、成交、活动日和功效分别核验。
- 研究完成、描述性结果、历史领先与正式替代资格分列。已暴露窗口不能改称新样本外，等待不自动产生确认资格。
- 各注册lane的新研究每轮至少交付5个不同候选的完整同cohort比较，所有已回测候选经济复盘100%；控制、情景、多cohort与重试不凑数。工程复现按工程任务规格计数，不冒充新研究交付。
- 错误、曝光、失败、累计耗时和未完成项保留；只修受影响路径，不通过换目录、账本或名字重置历史。

## 工程与执行

- 代码与文档提交须通过 `ops/verify_gate.ps1`，由 `ops/githooks/pre-commit` 自动执行；使用 `--no-verify` 须经用户明确批准。Rust 服务构建和发布须通过 `ops/verify_gate.ps1 -Full`。

- 四线 Rust 订单服务的检查应能指出它拦住的具体错账或错发。同一次操作复用不可变计划和摘要，计算及独立审核核对实际消费的字节，发布前核对最终归档。重复扫描用固定输入的读数和账表回归验证。[修复与验收](docs/research-framework/rust-order-service-simplification.md)

- **四线 Rust 回测不配置签名公钥、私钥或测试密钥。** 同机 worker 曾两次启动自身、重复计算程序摘要，再把审核结果签给自己。日常验收用默认命令提交，独立读取实际账表，按已完成作业和归档摘要核对。新增检查前，写出删掉它会产生哪笔错账或错发，再用失败样例验证。[修复及回归](docs/research-framework/rust-order-service-simplification.md)
- **防御性工程反例。** 四条研究线把默认回测引擎切到 Rust 时，agent 曾把独立审计方案里的专机、管理员权限拆分和签发密钥隔离列为切换前提，导致真实派发仍在用 Python。遇到类似任务，先用用户实际会运行的命令定义完成条件，再逐项核实旧规格的适用范围。这个案例应当检查默认派发、实际执行构建、订单与账表、历史读回。第三方防篡改背书等额外目标由用户另行提出，回执如实记录实际环境。
- 可复用逻辑放入现有src分层，依赖显式注入；纯信号和计算内核不导入旧工程、数据库、调度、Web或Agent SDK。不要复制版本后缀入口或制造另一套研究账本。
- 先区分文档、管道、金融核心或混合变更；公式、时点、核验内容和阈值属于金融语义。按实际调用及适用合同验收，不能只看旧文件是否改动。
- 先冻结有代表性的输入、对照、指标与计时边界。验证绑定实际代码、配置、输入和环境；实现、安装、验收、采用分别记录。无关文档改动不重跑金融历史。
- 在实际工作树设置PYTHONPATH为其src并核对导入位置；复用解释器不等于复用另一checkout源码。冻结provider仍按原SHA及依赖恢复。
- 有未完成研究时按原continue/恢复机制处理pending/lease；成功账户和交付先核验再复用，不竞争恢复、不重复PUBLIC。新研究在旧任务结案后按当次目标创建task；纯工程不创建研究task。
- 协作按用户当前明确授权执行；没有授权时保持单Root，后续授权可覆盖历史禁用。子agent模型和范围以用户本次指定为准，未指定时按共同skill。委托遵循共同skill的一次最多一个lane子agent、不嵌套、不与父并行金融回测；Root负责集成与真实结果审核，不伪造独立审阅。既有生产owner/CAS/租约保持；隔离worktree授权不等于第二生产owner授权。
- 不启用外部进程守卫或干扰其他项目；只读资源观测不充当外部实例许可门。后台使用已验证的[无窗口入口](docs/background-no-window.md)。并发及资源约束从适用合同读取。
- 同类错误第二次出现时，在相应src预检或机制中解决；保留原错误与修复关联，不用临时脚本反复撞同一错误。
- 性能持续纠正：先读统一入口的机器阶段、工作量及复用计数，区分规模增长、重复计算、单次算法和IO；仅对已定位热点做有界采样。固定输入/代码/缓存条件做A/B及适用账表exact，把有效优化放回现有公共组件，新增失效类型才增加代表基准。提示不新增研究门禁，不自动改公式、预算、并发或运行中冻结代码；提交并完成适用准入后才供后续研究使用。通过 batch-freeze 核 Base 版本及预计首算数，前两候选读 batch-run 的复用提示，结案把最大机器阶段带入同 lane 下一轮。[三步入口与字段](reports/research-clock-20261119/README.md)。方法与证据见[机器优化需求](docs/research-framework/machine-performance-evolution-20261116.md)。

四线研究查耗时用 `research task-progress --lane LANE --clock`；结案读 `final_timing.overview[].wall_breakdown`。先区分排队、机器执行和已登记的研究活动，再定位耗时步骤。[计时口径](ops/backtest_service/README.md#研究客户端)

四线通用订单、Rust worker 或共用行情准备发生变更时，按改动路径选择[工程回归入口](tests/engineering/README.md#四条研究线的-rust-通用订单回归)。历史性能和正确性问题按失效机制映射到[原提交及对应测试](reports/rust-backtest-migration-20261205/project-history-test-audit.md)。

## 存储、交付与清理

- 本机 Agent/研究临时文件使用 `D:/agent-data/tmp`，工程输出使用 D 盘任务目录，大研究产物仍直存 NAS；禁止在 C 盘另建计算 scratch 或 worktree。T3 worktree 根已通过目录联接落在 `D:/agent-data/t3-worktrees`，保留原 C 盘逻辑路径供应用兼容。新进程继承用户级 TEMP/TMP/TMPDIR 与缓存目录设置；显式覆盖时也须指向 D 盘，不能删除兼容联接后在原位置创建实体目录。

- cleanup 只收可丢弃副本。Rust 工具链曾随临时构建移入 cleanup，构建脚本仍指向该处，复核脚本和证据也一同滞留。工具链放固定安装位置，可复用脚本进 Git，唯一输入、证据和离线恢复包先入 NAS、按摘要读回。在原目录之外实际构建或取回后，再移交临时副本。

- NAS MySQL为正式研究状态与记忆权威；研究/回测冻结输入、合同、源码、账户、结果、审计和完整日志按合同归档。状态JSON是投影，SQLite仅用于工程fixture；NAS不可达不回退本地权威或计算scratch。
- 工程证据输出根独立于生产，不仅靠别名/mock隔离；归档沿用archive/restore API，先核schema，引用bytes与对象byte_size不混用。
- 冻结JSON读取后重新序列化，逐字保留run_id、started_at和路径；默认用Python。PowerShell确需解析时使用ConvertFrom-Json -DateKind String，并核原始字符串、SHA和bytes。
- 长期规范放docs，单轮报告放reports/<run_id>，研究大产物直存NAS；正式研究沿用trial/publication及task-delivery/closeout。所需归档/回读失败不结案，未知计时不填零。
- AGENTS、README、需求及开发/审阅记录等普通文档用Git保存历史，提交前查内容/链接/diff，用UTF-8。引用/SHA/归档历史不触发NAS；实际冻结为研究/回测输入才随证据包归档，冻结原件不改。
- 里程碑提交本任务变更，保留他人未提交文件。清理普通文档核Git/引用，研究证据另核归档/取回；无依赖临时产物移D盘cleanup，先核绝对路径并留映射，保留仍被依赖原件。
