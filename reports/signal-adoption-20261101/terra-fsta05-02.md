# FSTA05-02 工作树试接首版

状态：信号目标、回执与日期的有限工程复现已通过；**实施声明绑定、完整独立账户核验和收益门未完成，不具备采用资格**。未创建研究任务、派发回测、重放账户或修改生产。基线 `15ed27e98ce2c9ecf1b6b91367bbe49a7dd519ad`，工程工作树 `codex/terra-signal-adoption`。

## 冻结和实际改动

原结果、计划、快照、19 条账户角色路径、代码引用和适用时钟在实施前冻结。原始快照 canonical identity 为 `1847067567812d81242b8d5871308f0ebffa5bdec258baa2d8c61ae95ec08433`；cohort 为 2017-01-03 至 2026-06-09，原 research Base 为 `fsta_nonbank_equal_weight_control_v1`，初始资金 1 亿元。原始策略、来源限制、费用和比较角色不变。工程冻结包 `8c55888a73588bd026ed59460c841fe116c5f09e1861eb9d9c53fff56e839928` 已用现有 `CentralStore.freeze_tree/restore_tree` 按 schema 1 异目录回读，引用记录使用 `bytes`，归档对象使用 `byte_size`。

新增 `preparation.sector_turnover`：从原始 Base、日历、价格和 `daily_basic` 构造原形成网格与对齐换手面板，并保留重复日证券行及重叠冲突子行业的拒绝。新增 `sector.turnover_stability`：63 日窗口、至少 40 期、pandas 默认 `ddof=1`、`1e-12`、一交易日滞后；形成日按 1%／99% 截断后复用既有月度分行业排序。新增的准备和机制属于公共核心变更，不称冻结核心后的留出。`composition_isolated.py` 只在显式规格中接受其他定义数及准备身份范围；旧规格默认仍为 50 项和原身份范围。

冻结原 `fsta_round5.py:add_features` 和原 `lanes/fsta.py` 的 `build_features`、`FSTAResearch.targets` 用作 A 端；旧依赖按原 SHA 加载。A 端通过只读输入构造目标函数所需的 Base、日历和 snapshot，不构造原账户市场或重放账户。因此这是信号计算的对照，不是完整原生产入口验收或性能测量。B 端从同一冻结视图经过 `read_inputs`、新准备、`build_signal` 和 `legacy_output`；准备及计算阶段的执行源由 `SourceGuard` 检查。

## 验证与保留问题

- 在最终源码身份下，六个原函数角色的 targets、receipt、decisions 以及新输出中保留的适用 trace 字段与原计算逐值、dtype 和顺序一致；旧 trace 的无关候选特征不纳入新 trace。
- 19 条原账户及 Base 情景路径分别核对保存的 `frozen_targets`、`formation_receipt`、`decision_dates`，均一致。情景不是额外策略。候选源快照和各账户 manifest 已按 SHA／bytes 核验。
- 冻结旧 `FSTAResearch.targets` **没有返回 implementation 字段**；19 条保存账户身份也没有绑定 `implementation_check`。B 的旧格式同样不返回该字段，只证明缺席行为一致，不能称实施声明已核实。原结果中一度使用的 `original_targets_receipt_decisions_implementation_trace: exact` 指两侧均缺席，不能作为声明存在或账户绑定的证据；最终记录将其改为 `not returned`。
- 将最终源码与规格归档并恢复到只含 `src` 的新进程；六角色输出指纹与上述逐值验证一致，监测到旧 tools／CAS 源码执行为零。发布物 SHA `5a90ea12d0239763bdb98dc325920b43ac520c52be3ffbb7381e6e8df7298a4c`。这不是安装后的 G4／G6 验收。
- 修复子行业检查后的相关定向集 41 项通过；随后只改合成 fixture 的日期以消除 pandas 警告，三项相关单测再次通过。两组有重叠，不相加。该反例检验一项历史子行业冲突拒绝，不能据此声称所有来源／PIT 门均已通过。
- 代表保存账户的完整独立 N 尚未在本任务复核；历史归档回读不替代本次核验。原连续单位、调整价及历史探索窗口限制保留。

首次正确性对照把较新 FSTA 版本的实施声明误加到旧函数，导致 `validation-01` 失败；该失败及原源码身份保留，随后按冻结旧版修正。`validation-02` 在有效快照上通过，但进一步查旧代码发现新准备遗漏原 `membership_map` 的重叠子行业冲突检查；该通过记录不能证明来源检查完整。补回检查并添加反例后，`validation-03` 对最终源码重新完成六角色／19 路径对照及隔离。Root 明确两轮限制用于有实质修复的最终配对测量，不阻止必要正确性修复；这是一次流程帮助，不是实现答案。

## 尚未完成

尚未按实际调用闭包和共享调用者计算 B1，也未建立旧人工机械步骤基线；活动旧 tools 未退役，B7 不能填通过。未协调运行固定 AB/BA/AB 全路径配对计时及进程树同时 RSS，B2/B8 未测；隔离运行打印的单次时间不是性能成绩。实施声明缺口不能用空声明补齐。实际形成、成交、载体、来源和账户完整 N 尚须按原门核验；结果未安装、未验收、未采用。

本次开发从 2026-11-01 20:11:04（Asia/Shanghai）开始记录；此首版记录截至 20:26:57，墙钟约 15 分 53 秒，包含查阅、等待及返工；有效人工时间未知，不填零。Root 已预先建立工作树、核对源码导入并报告基线 27 项测试；其最初 NAS 测试目录缺失导致的 19 个 setup error 已另留原 XML。本次另接受上述一次流程澄清，没有独立外部审阅。

## 证据与运行入口

独立工程根 `\\FNOS\backtesting_archive\quant_research\tests\signal-adoption-20261101\terra\fsta05-02`。最终证据包 `e0967f9fcb039e8be7ec496edf00890fada32ff2a46a027a79e477d6b9b31c1d` 含冻结及验证回执、两次旧版本记录、冲突缺陷记录、最终隔离结果及测试 XML／日志；28 文件经逐文件 SHA／bytes 异目录回读。验证程序源码包 `5f40143bbe9d39f62e9c6fc8a093dd4e6a0a35a483f06bc8164bfd8747376047` 绑定最终对照结果。早期 `release` 与 `evidence` 目录保留，不覆盖。

一次性冻结／对照入口是 `tests/engineering/signal_adoption.py freeze-fsta` 与 `validate-fsta --attempt 03`，均拒绝覆盖已有目录。隔离入口是最终发布物的 `release-membership/readback/composition_isolated.py --output NEW_NAS_PATH`，以 `python -s -B` 和冻结的 `PYTHONHASHSEED=0` 启动；其输入规格固定为本候选，不是原 50 样本脚本的现成覆盖。更改代码或环境后必须生成新身份并重验，不得覆盖或复用旧回执冒充最终结果。
