# 失败、修正与证据边界

本轮起点 `45d8f346c`。工程证据根为 `\\FNOS\backtesting_archive\quant_research\tests\signal-composition-20261101`。下述失败不会由后续通过覆盖；普通说明文档只由 Git 留史。

| 事项 | 原因、处置和保留位置 |
| --- | --- |
| 有效版本识别 | FSTA09 的最终第五机制是 `dividend_price_trap_filter`，最终来源为 `study_v2.py`；早期 `study.py` 的 `dividend_coverage_persistence` 不计本轮样本。最终来源、引用及账号由中心记录绑定，见 `inventory.json`、`discovery/` 和 `inputs/`。 |
| FIRE 初次金样不一致 | 冻结旧研究的 `fire_complements` 先于 `stocks` 加载，捕获了当前模块。A、B 一致仍不等于金样正确。叶依赖先加载，并检查捕获模块身份；另显式复现历史 pandas 同日财报排序。失败在 `native/initial/fire48/failure.json`，修复验证在 `native/closure-fixed/fire48/`。 |
| 历史财报排序限制 | 当前新研究默认最新 fiscal 排序；历史复现须显式 `report_ties='frozen_pandas_order'` 并携带限制。此次工作证明复现一致，不声称消除了旧研究的科学局限。冻结原件未改写。 |
| 隔离检查启动错误 | 首次把 NAS 根中的 `quant_research` 子串误判成模块路径；第二次把 pandas 的 `core/tools` 误判成项目 tools；之后又将 dataclass 动态生成代码当普通源文件/任意动态项目计算。改成实际模块和来源核验，增加允许真实 dataclass 工厂、拒绝任意 exec 的反例。公共金融核心未改动。 |
| 环境启动选项 | `-I/-E` 忽略启动 hash seed，不能声称与冻结环境相同。最终用 `-s -B`，显式收窄模块路径，保留 `PYTHONHASHSEED=0`。 |
| 内存探针 | 环境没有 psutil，使用 Windows 原生只读计数器。最初“只有一个子进程”的探针假设不成立，未触碰的零页也不能代表驻留内存；改为触碰 32 MiB、核真实子 PID 和全部后代。最终探针在 `memory-probe.json`。指标仍是同时采样总 RSS，没有改为相加独立峰值。 |
| 首次完整性能矩阵 | `benchmark/final/` 是首次矩阵的历史目录名，不代表最终验收通过。按旧 family/单定义分组、重复绑定输入，导致多个 lane 变慢。全部三对记录、日志及原 harness 冻结保留。 |
| 批量配置优化 | 仅同 lane、重名输入同 SHA/同读法可合批；共享一次绑定，准备仍按函数和参数隔离。`benchmark/batched/` 为新配置的完整 AB/BA/AB，不能从两轮挑最快值。公共核心 SHA 未变，输入/时钟/公式/原角色没有放宽。 |
| 验证程序启动错误 | 新合批反例测试缺一个右括号，pytest 收集失败；账户审计结果含 numpy bool，严格 JSON 序列化首次失败。修正测试语法，复用现有 `storage.json_value` 处理审计标量。旧脚本在 `verification-startup-failures/`，失败日志为 `tests-final.log`、`accounts-initial.log`；修复后 72 项测试通过，39 个唯一保存账户完整 N 通过。 |
| 保存身份补验 | 最初把未保存的 Index.name 假设为 None，导致 FIRE 日期指纹假失败；按原 API 的 `receipt.formation_date` 恢复名称后，206 个角色日期全部一致。没有更改实际目标或决策。首测 `golden-metadata.json` 保留，修正核验为 `golden-metadata-identity.json`。 |
| 实施声明证据缺口 | 55 个非空输出声明没有在对应旧账号身份中绑定：AER 10 个控制、EMN56 的 15 个控制/父/反向、FIRE 的 30 个控制/父/反向。缺失不能解释成空声明；记录 unknown 并阻断完整合同验收。原计算记录中“saved … implementation”的宽泛标签应以这份补验为准。 |
| 共享代码计数纠正 | 原 trace 按整个文件 SHA/行号记来源，把 FSTA 两个模块版本中 AST 完全相同的五个共享函数重复计入 A。按既定“旧共享函数只计一次”规则，合并同逻辑模块/限定函数名/精确 AST 的真实调用者；A 为 1931→1832 AST，B 仍 1545。原计数与实际执行脚本保留于 cost，正式解释为 cost/reconciled，金融和性能没有重跑。 |
| 第三方归属计数纠正 | 逐函数复核又发现旧 trace 的 `/tools/` 子串匹配误纳入 pandas/core/tools，双方各 9 函数、268 AST。修复 trace 以复用已有来源分类器，增加并通过归属反例测试；从已保存 trace 推导 cost/owned，A=1564、B=1277。cost/reconciled 与 summary.json 是中间解释，最终为 cost/owned、summary-owned.json、closeout-owned.json；总定向测试为 73。 |

隔离发布物依次为 `release.json`、`release-guard-fixed.json`、`release-isolation-final.json`、`release-path-isolated.json`、`release-verified-guard.json`；最后一份已成功运行原分组的 50 定义。最终合批发布物及验证见本报告索引。

首两次隔离启动失败没有单独落下完整 NAS 日志，留下的是工具返回和冻结脚本；不补造日志或把它们改成通过。后续失败记录为 `isolated-final.json/.log`、`isolated-path-final.json/.log`，成功记录为 `isolated-verified.json/.log`。本轮有效性能矩阵保留所有 worker 原始日志。

金样的 parquet 读取会规范化 object 缺失标量。保存表比较沿用真实 parquet 持久化表示，保留 dtype、字段、行列顺序和浮点 exact；原函数与新函数在内存中另做精确比较。趋势的宽目标使用冻结账号身份中的目标/回执指纹，不能拿成交后的 long 表冒充原计划。

FSTA 辅助 trace 保留当前候选及必要父公式字段，不复制同脚本其他未使用候选的特征列；targets、decisions、receipt 和 implementation 的金融载荷不得据此放宽。AER 单控制案例的旧通用 `reverse` 账号槽位实际承载 deployed Base，不能解释成经济意义上的反向策略。

工程留出是公共接口冻结后的扩展检查。作者能够读取原研究文件，且本轮是同一 Root 自检，因此它不构成盲测、独立审阅或金融样本外证据。没有新增研究 task、账户回放、PUBLIC 或生产安装。

AER 原 `generate` 返回目标和来源回执；工程 A 端按冻结合同拼接序列化字段及实施声明。因此 A/B 的 implementation 一致不能替代旧控制账户完整调用合同的证据。保存目标、回执精确、39 个代表账本完整 N、实施声明身份是否完整，是三个不同结论。
