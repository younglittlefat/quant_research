# 五例信号接手：反馈后版本

这是 `15ed27e98` 基线上的工程接手，非新研究、正式部署或独立样本外。FSTA 首版固定于 `b18ef5009`；本文及其后代码已收到 Root 对复用、声明、窗口和测量边界的反馈，不称冷启动或外部独立审阅。首版发现的错误、失败回执和冲突行业反例仍在[首版记录](terra-fsta05-02.md)及 NAS 原目录。

## 当前结果

本表的“保存路径”指对应原信号角色的既有账户引用；Base、账户账务与执行来源由 Root 独立读取原账本核验。精确比较不改变原研究的科学结论。

| 定义 | 新路径及复用 | 原计算和保存信号路径 |
| --- | --- | --- |
| FSTA05-02 | `prepare_sector_turnover` 调用公共换手准备和原 `membership_map`；`sector.turnover_stability` 复用月度排序 | 6 角色、19 路径 exact。原合同、runner 和冻结目标均无 implementation 载荷，缺席与原接口一致。 |
| TREND58-SESSION-ABSORPTION | `prepare_trend_session` 核原来源链，`trend_prices` 准备隔夜/日内相关，`trend.session_absorption` 复用原风险与加权算子；两个父控制沿用已有组合 | 6 个 provider 角色、18 条信号账户路径 exact；3 条部署 Base 为状态账户，未伪造成目标矩阵。 |
| FIRE57-03 | `prepare_fire_incremental` 从原 stocks 表准备双年报，窗口由合同传入；`fire.incremental_gross` 复用财务残差、限行业选股和固定债券袖 | 4 角色、16 路径 exact；另有 5 条真实部署 Base 路径。冻结旧 source-only 帧独立保留。 |
| EMN54-01 | `prepare_stock_inputs` 的原字段、双年网格和 `equity.fifty_names` 组合出周转资金释放；角色集显式为候选、匹配、反向 | 原 2024—2026 年、501 日 cohort 的 3 角色、7 路径 exact；另有 3 条 EMN42 Base 路径。该快照身份为 `3d622627…`，未把另一个 2020 cohort 的来源身份冒充为本例。 |
| A197-01 | `aer.tracking_cost` 复用共同风险上限，保留费用、对角控制及零波动约定；角色声明可分别有值或缺席 | 原 2026 与 2025 各 2 角色、6 信号路径 exact。2026 原回执零干预；同定义 2025 原回执有 2 次 information retained、0 次对角控制 retained，其原 provider 目标/回执另作 exact。每个 cohort 的 reverse 映射到真实 Base，不做符号反转。 |

Root 完成的原保存账户 N 在 NAS `root/{fsta-saved-n-shared-runtime,trend-saved-n,fire-saved-n,emn-saved-n,aer2026-saved-n,aer2025-saved-n}/summary.json`：依次 19/14、21/21、21/21、10/10、12/9、12/9，合计 95 路径、84 唯一账户，零重放。此为 Root 工作，非本 agent 首次独立完成。原已暴露窗口、当前修订财报和各项来源/时点限制没有被这次工程比较消除。

公共代码实际变化包括按角色的 implementation 声明、风险上限零波动与总额参数、股票准备窗口和 `fifty_names` 可选角色；默认旧行为保留。`annual_report_grid` 本体未改变，`prepare_stock_inputs` 增加 EMN 字段模式；`fifty_names` 默认角色未变，受影响的既有调用包括 EMN55、EMN56 及其调用该函数的留出。`native._financial_selection` 新增起始日参数并保留原默认，影响原 FIRE/股票调用；`common_risk_cap` 新参数默认保留原语义，影响原 AER 共同上限调用。最终集成后 Root 需重跑受影响旧样本。

## 原始准备与成本范围

FIRE 的 `source_checkpoint_v2.py` 是顶层脚本，不是可直接调用的原准备函数。已冻结 stocks/fire 原快照全部条目、原脚本、FIRE55 前驱及相关旧模块；只执行原脚本首个输出写入之前的语句，并将得到的帧与独立保存的原 `source-frame-v2.parquet` 比较。诊断中原中间帧及四角色输出均 exact；第一次诊断运行期间验证器输出目录检查被修改，故该次验证器身份不能当成全程稳定证明，必须以后续稳定 SHA 结果为准。

该 checkpoint 的写入前源码范围是第 1—75 行，其中含顶层准备和多个候选共用计算，不能漏记，也不能把 75 行都算作 FIRE57-03 私有公式。被实际调用的原 FIRE55 `_previous` 为 6 行、`_payment_features` 为 63 行、`features` 为 111 行；FIRE57 v3 `features` 为 41 行、`adapter` 为 48 行。这些是各函数物理源码范围，含其他候选和共用职责，不能直接相加当单策略维护量；调用闭包、活动份数与五候选共享摊销由 Root 的测量入口核定。工程验证/配置代码也须计成本，不能只统计产品函数。

原 FIRE A 使用完整旧快照及 checkpoint 前缀；B 从同一 stocks 身份读取实际所需表并完成公开准备。原输入身份和原中间帧逐值绑定，但两侧读取量不同；最终配对计时须明确这项实际边界并由 Root 判定可比性，不把预备帧起点的单次时间冒称全路径成绩。反馈后的工程验证器 `signal_adoption.py` 为 739 个物理行，新增共用 A/B 调用文件 `signal_adoption_ab.py` 为 278 个物理行；它们包含冻结、恢复和适配，不是金融核心闭包的替代计数。所增测试及配置必须与这些文件一并计入维护成本。

## 可复核入口和待完成门

解释器 `D:/miniconda3/envs/backtesting/python.exe`，在本工作树将 `PYTHONPATH` 指向自身 `src`，设置 `PYTHONHASHSEED=0`，以 `-s -B` 运行。`tests/engineering/signal_adoption.py validate-{fsta,trend,fire,emn,aer} --contract CONTRACT --receipt RECEIPT --out NEW_DIR --prior PRIOR_RESULT` 使用同一套原比较、保存表、序列化与身份检查；不覆盖旧尝试。FIRE 原始路径另传 `--raw-contract` 和 `--raw-receipt`。原 A/B 无金样比较入口为 `signal_adoption_ab.run_side(case, contract, 'A'|'B', require_full_path=True, fire_raw=...)`，或 `signal_adoption.py run-side`；FIRE A 无 raw 合同时拒绝声称全路径。

各冻结合同在 NAS `terra/fsta05-02/freeze/contract.json`、`terra/trend58-session-absorption/freeze/contract.json`、`terra/fire57-03/freeze/contract.json`、`terra/emn54-01/freeze/contract.json`、`terra/a197-01/freeze/contract.json`、`terra/a197-01-2025/freeze/contract.json`；对应 receipt 均为各父目录 `freeze-receipt.json`。FIRE 全原始补充合同/回执分别为 `terra/fire57-03/raw-freeze/contract.json` 与 `raw-freeze-receipt.json`。各目录的 `validation-integrated/result.json` 是共用验证器先前对照；TREND 后续源码身份结果为 `validation-final/result.json`，FIRE 稳定原始准备复验使用 `validation-raw-02`。FSTA、EMN、A197 的 `validation-integrated` 绑定最新共享源码调整之前的身份，最终集成必须重验。旧尝试、失败和这些 prior 不能覆盖。

定向测试 `pytest-integrated-02` 为 38 项通过；两个解释器/日期表示错误分别保留在 TREND58 `validation-01.log` 和 FIRE `validation-01/failure.json`。TREND 原系统解释器缺 pyarrow，未进入计算；FIRE 第一次把原 JSON 日期列表误当带索引名称的对象，原函数的索引仍严格比较。首版后 Root 还明确了修复轮次是最终测量版本预算，提供 FSTA 共享检查边界、原声明合同事实、A/B 不应重复读取原输入及 A197 正事件恢复建议；这些均按帮助记录，不称无帮助接入。

最终 55 定义/56 cohort 新进程 src-only、旧样本回归、逐 lane 和总体维护闭包及共享摊销、活动重复职责、实际机械步骤、三对配对时间与同时进程树 RSS 均由 Root 在集成代码上继续完成；目前均未判通过。旧人工步骤与有效人工时间无可靠基线，记未知，不填零。首次提交时钟为 2026-11-01 20:28:29 +08:00；其余操作的实际有效人工时长无法可靠还原。未安装、未采用、未改生产或派发账户回放。
