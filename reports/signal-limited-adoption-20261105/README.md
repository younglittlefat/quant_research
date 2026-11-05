# 信号层有限采用：FSTA 接入与实际验证

2026-11-05，单 Root，无 subagent。实施起点 `10e322ef27e40d8d5a0116f935f5c7f6b9450d05`，所有源码修改在 `codex/signal-cohort-requirements` worktree。执行依据为[有限采用计划](../../docs/research-framework/composition-remediation.md)；使用入口见[provider README](../../docs/research-framework/provider-entry.md)。

结论：FSTA 历史权重信号已经接通冻结 provider、现有账户与完整交付恢复；工程正确性验证通过，存在明确复用收益。正式中央版本/Base/来源尚未接通，首轮至少5个新候选没有执行，整体采用目标未达成。不能把10个旧定义复现或两个工程账户记为正式研究，也未切主工作区。

## 1 范围与实现

初始查询五个注册 lane，只有 FSTA 无 active task/pending/lease。AER、趋势、EMN 有原历史补录任务，FIRE 另有原研究任务；未竞争 owner、恢复旧任务或创建新研究 task。FSTA 原始快照可直接核验，故选其权重路径；最新正式研究来源仍须另验，未因速度选样。

冻结 scope：资本1亿元、调整连续单位模型、串行；每表≤400000行、≤3000会话、≤10定义；冷准备≤120秒，父子进程总峰值RSS≤4GiB；工程预算2小时。32GiB内存机器初始约10.3GiB可用，保留至少4GiB余量。原始工程输入为2017-01-03至2026-06-09；独立年度账户为2025-01-02至2025-12-31。正式5候选×8cohort×14角色的8小时预算仅为未派发计划，不是测得工时。本次数值不成为全项目默认门槛。

| 文件 | 本次用途 |
| --- | --- |
| `src/quant_research_signal_runtime/provider.py` | `freeze/load/prepare`；固定范围、输入、函数、传递依赖、环境、快照、cohort及实施声明；`SignalFSTA` 消费已生成目标，复用原 replay/audit/account_jobs |
| `src/quant_research_signal_runtime/__main__.py` | 真实 CLI 工程检查；核实际 worktree、原 prepare、输出根、身份与实施要求；不创建研究/账户/PUBLIC |
| `src/quant_research_signal_runtime/__init__.py` | 新 IO 边界包，纯信号包继续不依赖账户/数据库 |
| `src/quant_research/continuity/representative.py` | 修复已存账户恢复时报告丢失 replay-only 审计字段的问题；旧附加字段从已核 manifest 取得，当前复核字段优先 |
| `tests/test_signal_provider.py` | 冻结入口、新进程、缺预算/依赖、输入指纹、能力、账户快照、cohort及旧 Base 拒绝反例 |
| `tests/test_research_session.py` | 原恢复用例加入真实审计差异与当前复核失败反例；不允许用旧 passed 覆盖失败 |
| `tests/engineering/signal_provider_integration.py` | 本次10定义金样、真实账户、故障注入恢复、年度独立起账、执行来源与资源观测 |

没有改纯信号公式、费用/成交引擎、金融核验阈值或原50优化指标；金融 runtime 身份与冻结 packet 一致。新 provider 的实际源码/packet SHA另入候选及账户身份，不靠移出 runtime 扫描范围漏绑定。共享模块修复只涉及交付恢复，不要求重算未受影响金融历史。

## 2 定义与正确性验收

以下为既有机制接入，不是本轮新研究，也没有新增逐策略 provider/helper：

| 定义 | 原机制键 |
| --- | --- |
| FSTA08-01 | underwater_persistence |
| FSTA08-02 | signed_amount_pressure |
| FSTA08-03 | residual_predictable_pressure |
| FSTA08-04 | downside_impact_asymmetry |
| FSTA08-05 | overnight_intraday_disagreement |
| FSTA09-01 | residual_downside_semideviation |
| FSTA09-02 | relative_downside_impact |
| FSTA09-03 | annual_profitability_level |
| FSTA09-04 | positive_session_breadth |
| FSTA09-05 | dividend_price_trap_filter |

| 项目 | 实际结果及边界 |
| --- | --- |
| 金融载荷 | 10/10定义、65/65角色的 targets/receipts/decisions/原 implementation 精确一致；对照为既有冻结金样，不由本次代码生成 oracle |
| 完整历史账户 | FSTA08-01 candidate 在原窗口新执行一次，完整 N 通过；与原保存账户5张账表 exact，没有容差、删行或身份列改写 |
| 独立现金账户 | 同定义2025年账户，243会话，首日现金1亿元、NAV=1、持仓0；连续账户同日有持仓；完整 N 通过 |
| 年度来源解释 | 完整历史来源支持113个形成日；年度只有11个形成日，`standalone_support_passed=false`，保留描述性限制；不是独立来源资格/PIT/OOS 晋升 |
| 中断恢复 | 持久化账户和账表比较后故意中断归档；修复后沿原目录/身份完成报告、归档、回读；恢复新增 replay=0，完成后重复 prepare=0 |
| 冻结旧版 | `test_frozen_old_new_old_with_actual_provider_loader` 实际加载旧→新→旧，旧结果不被当前模块替换，共享 runtime 不变 |
| 实际入口 | 最终 CLI 在本 worktree 通过；错误 checkout、本地输出及覆盖已有输出被拒绝；非 mock，不代表中央正式派发通过 |
| 禁执行旧 tools | 新进程预载模块清单、Python exec 审计事件和固定依赖闭包检查，实际验证/账户执行均为0次旧 tools/CAS旧工具执行；旧源码仅只读定位原合同 |
| 相关测试 | 81项最终通过；初跑80通过、1项NAS Git目录所有权环境失败，精确目录进程级例外后单项通过；不修改全局 Git 配置 |

65组金样绑定 `provider-256b1e625e9a.json`；最终 `ceca3554b2fa` 仅提前拒绝错误 cohort、追加真实 Base exact 和正式 Base 身份检查，信号模块/公式/载荷计算未变。最终版本另实跑了 CLI、代表账户、年度账户和负例；复用有效65组金样，不为检查性改动重复整批回测。

旧版本无 implementation 的信号载荷仍原样 exact。新账户的 v2 月频实施声明在生成目标前另行冻结，明确加入账户身份；不是修改旧金样让其通过。旧75定义/313角色证据及16条旧回执冲突维持原结论。

## 3 效率与维护成本

| 工作 | 墙钟 | CPU | 同时父子进程峰值RSS |
| --- | ---: | ---: | ---: |
| 10定义金样及一次实际 prepare | 107.995秒 | 108.609秒 | 713.33MiB |
| 其中10定义共享信号生成 | 52.285秒 | 未独立测 | 不另算峰值 |
| 最终公开 CLI | 44.301秒；其中 prepare 41.360秒 | 未独立测 | 未独立测 |
| 代表恢复尾部 | 58.176秒 | 56.469秒 | 429.21MiB |
| 独立2025账户全链 | 47.615秒；其中 prepare 42.820秒 | 47.297秒 | 417.71MiB |

以上是注明边界的单次绝对实测，不是配对 A/B。CPU为被测Python进程的`process_time`，RSS观测含其同时子进程。批量十定义与单定义工作量不同，不能拿二者相除声称提速；子步骤嵌套，不相加。最终准备与实测 RSS 均在冻结容量内；早期逐调用 profiler 的147.649秒超时保留为失败，不纳入速度通过。

真实复用收益：10个定义共用1份 provider，逐策略新增 provider/私有 helper 为0；实际调用复用 `prepare_sector_inputs`、原公共排名/配权/输出及原账户引擎。适配账户时不再调用旧 FSTA 构造器重复生成特征；一次定义准备已生成各角色，后续账户消费该结果。恢复时确实省去已成功账户的重算，公共报告缺陷只修1处。

新增成本同样计入：产品包3文件共368物理行，既有交付模块净增5行；新测试171行、工程 harness 241行，原恢复测试增14行。这些是本次增量，包含文档字符串/空行，不能与旧有效行/AST口径混算。没有删除旧 tools，原50共享摊销 AST 仅降6.5%、有效行增11.8%的旧结论未改。

尚无新研究候选维护量、完整研究墙钟、旧人工步骤或人工工时的可比实测；不填零，不声称代码减半/整轮加速百分比。工程编排、返工及验证成本也未从结论中隐藏。

## 4 失败、修复与剩余工作

| 实际问题 | 处理与保留证据 |
| --- | --- |
| 初次来源探针未找到相对凭据文件 | 网络调用0；改用既有凭据机制/已有绝对位置，不复制或输出凭据；原失败保留 |
| 新进程未加载冻结依赖需要的 stocks 模块 | 公共入口显式导入必要模块；补干净解释器测试；`validate-first.json` 保留 |
| 逐调用 profiler 使准备超过120秒 | 改为模块清单、exec事件及固定代码闭包核查，保持120秒预算；`validate-imports-fixed.json` 保留 |
| 原保存规格缺新账户实施声明 | 生成目标前冻结月频声明，单列旧载荷与新账户元数据；`validate-exec-audit.json` 保留 |
| 成功账户重试时报告附加审计不同 | 修复公共代表交付尾部；当前复核优先，增加失败反例，原账户不重放；`representative-final-entry.json` 与 interruption 保留 |
| NAS Git fixture所有权检查 | 仅测试进程信任一个精确目录；原 pytest失败和单项复测均保留 |
| CLI首次误认统一存储根层级 | 按实际 `archive_root/quant_research/tests` 修正，真实正反例重验；原CLI失败日志保留 |
| 清理NAS测试Git对象时遇只读属性 | D盘副本先逐文件核SHA/bytes，再仅在已核绝对路径的测试目录中处理只读属性；按原映射续接，未重拷或删除正式账户；原失败保留 |

正式准备检查实际执行了三项拒绝，非根据名称推断：

1. 中央 FSTA version 36 的 runtime/environment 仍是旧冻结口径，`MySQLResearchLedger.preflight()` 拒绝当前 worktree；04:07 UTC回读仍为同版本且无 pending/lease。
2. 中央真实 `fsta_nonbank_equal_weight_control_v1` Base 仍指向旧 tools router；最终新 provider 拒绝执行它。不能用本次原始快照控制账户替代当前 Base 的延续来源/权益定义。
3. 实际调用原 `admit_locked_valuation_source`，将旧来源用于新 `FSTA10-01/continuous` 被拒绝；其许可只属于原定义/cohort，截止2026-09-30。交易日历与600030.SH样本API可读到2026-11-04，但尚未构成全套最新行情、权益及特殊估值输入。

因此：阶段1完成；阶段2的 worktree 工程接口、历史账户及恢复通过，中央正式接入未完成；阶段3未执行，正式 N=M=R=0，没有 task/PUBLIC/default-adoption。也没有把其他lane的历史任务暂停当成本次研究授权。

后续只修这条实际路径：核真实 Base 的新 provider 等价及中央版本迁移，补最新完整交易日所需来源/权益与新定义许可，随后执行至少5个不同候选、完整同cohort比较及100%经济复盘，再据整轮实测决定同范围默认采用。没有理由再要求全历史重写、P3服务、全lane比例门通过或继续增加准入表单。

## 5 证据、恢复与清理

工程根：`\\FNOS\backtesting_archive\quant_research\tests\signal-limited-adoption-20261105`。`scope.json` 在测量前冻结；`start.json`、各 attempt 日志/JSON/XML、`formal-readiness.json` 和 `final-central-check.json` 保留原失败与未执行范围。

最终 provider 描述符 SHA：`2cc5ed0786693dfcefcc3f0d5de2897a1c498559701d37b33830d96f32a78ebf`；代表完成回执 SHA：`87173c016965080f632dfec8a2056cac9af8e588020a49ff857d25e3f78ecb0b`。完整账户ID分别为 `1e595fa926b832b6fcc2904cbbac0917850d211f5e45d2f17ec40daff7cebf0a` 和 `9698b0fd75bf3957c8fc843f84ffbbacc771380d4ad8b0e23e89846a4e71db89`。

代码与工程证据包 `b10bd0a0a855cdd1a439fa58ff5f586f960f483df9251dece092581364a8c9b8`：518文件、16378130字节，经既有 `freeze_tree/restore_tree` 异目录逐文件SHA/bytes核对，耗时57.566秒。先查了实际SQL schema，引用用`bytes`、对象用`byte_size`。其中365个源码/验证器文件是实际恢复快照，不是365个新增文件。

已清理11组临时目录/文件，共2216文件、57780584字节，移至 `D:\cleanup\signal-limited-adoption-20261105`。包含pytest fixture、旧账户恢复副本、归档/回读重复副本和本树pytest缓存；逐文件映射 SHA 为 `7e7e273f157c8d8669e8595550b323ddb6972c9b5f709090c7c7dfac75d62f95`，NAS根和D盘各留一份。清理后再次验证冻结依赖、代表回执、年度成功账户及源码快照均通过，没有丢失继续执行所需原件。

`closeout.json` SHA为 `cd3afe750c9331e57441ae8c775592d281a883412b5a43ba9c1c0140464ab55b`。从已记录开始至工程证据/清理核验就绪的墙钟6019.838秒（100.33分钟），在2小时工程预算内；此前阅读时间未知，未填零，后续文档提交尾部不混入该计时。总CPU和人工工时未完整测量。该closeout是工程记录，`overall_goal_achieved=false`，不创建正式研究结案。

只归档实际冻结代码、配置、原始来源探针、账户、完整验证/失败日志；AGENTS、README、需求、报告等普通文档归档数为0，只交Git。用户原有未跟踪审阅文档保持原SHA，未纳入本次提交。根契约加总需求/信号规格的必读材料合计24926 UTF-8字节，未超过25000字节目标。
