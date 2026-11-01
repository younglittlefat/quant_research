# 研究信号框架：使用与接手

实现位于 `src/quant_research_signals`，仅在 `codex/signal-cohort-requirements` 工作树。它生成目标和形成回执；账户、费用、成交、提款、独立核验及研究交付继续使用原工程。[多 cohort 执行层](../cohort-execution-layer.md)仍为设计，生产未安装、未切换。

**先读[本轮结论、失败和证据索引](../../reports/signal-layer-20261101/README.md)。** 新旧计算一致、保存金样一致、完整账户核验和收益门通过是不同结论。历史缓存回执不一致不能算框架验收通过。门槛见[总需求](../research-signal-and-cohort-execution-requirements.md)，金融语义见[信号规格](../research-signal-layer.md)。

## 实际接口

```python
from quant_research_signals.adapter import (
    build_signal, build_signals, legacy_output, source_identity, fingerprint,
)
from quant_research_signals.model import SignalSpec, AdmittedInput, Calculation
```

- `build_signal(spec, view)`：一个定义，与批量入口使用相同的强制验证。
- `build_signals(specs, view)`：多个定义共享**同一个**已准入输入视图。先验完全部规格，计算后确认输入未被修改，才返回结果。不同输入不能硬拼为同一视图。
- `legacy_output(bundle, role)`：复制原格式 `targets, details`，保留 `decisions/receipt` 及原有实施声明；历史声明缺失时不虚构。解释和新身份留在 bundle，不插入旧金融载荷。

`SignalSpec` 绑定原定义、函数、实际参数、输入 SHA、准备后值指纹、源码闭包、时钟、角色、限制及 `environment_identity()`。原定义至少含 `item_id/lane/hypothesis/formula/formula_key/comparison`；继承的 AER 定义使用原 `experiment`。它不是按候选 ID 派发的万能配置。

`AdmittedInput.values` 是显式传入的 DataFrame/Series/Index/数组/字典；`references` 每项必须含 `path/sha256/bytes`，使用现有 `CentralStore/verify_ref` 取得并核验。文件引用和准备后值指纹都必须匹配。数据资格仍由原来源准入承担；填字段不能证明首次发布 PIT，也不能把人工构造值称为已准入来源。

`SignalBundle` 保存角色目标、实际决策日期、原回执、实施声明、解释和身份。诊断按形成日报告目标变化、可评估时的 Base 差异、指纹及低活动提示；不把目标变化叫换手，不据此淘汰策略或复用账户。没有真实 Base 或日历不完整时记未评估。

## 模块与组合

| 模块 | 职责 |
| --- | --- |
| `model.py` | 规格、输入、纯计算结果、输出类型 |
| `operators.py` | 两个 AER 共用的原写法协方差风险、Base 上限、配权；分组选择与财务残差 |
| `aer.py` | `claims`、`announced_cash` 机制，保留各自来源时钟、预热、资格与控制 |
| `native.py` | ETF 轮动、趋势确认、财务残差、FIRE、月度行业排名和行业风险预算组合 |
| `pit.py` | 先筛 cutoff 可见版本，再选修订；观察期与发布事件计数分开 |
| `adapter.py` | 引用/源码/环境核验、批量入口、诊断、原格式适配；此层允许 IO |

纯模块不导入旧 provider、数据库、账户、调度或 SDK。来源准备仍归所属源适配器，不能把复制进新目录的旧 provider 当复用成果。至少两个真实调用方语义和数值顺序相同才新增公共算子。

```python
from quant_research_signals import native
mechanism = native.trend_confirmation
parameters = {"key": "creation_confirmation"}
# sector_rank 与 sector_risk_budget 是不同的组合构造，不能混成 risk_match 开关。
```

机制返回 `Calculation`，不能读取文件/收益、派发账户或修改共享输入。必要中间量单独解释；金融 payload 的列、dtype、NULL、索引和顺序不改。预热、缺数、现金、非形成日及完整目标快照按原机制分别实现。

以下是规格构造方式；`definition/values/refs/limitations/clock` 必须来自具体冻结合同和来源准备，不能用本段代替准入：

```python
from quant_research.continuity.contracts import environment_identity
view = AdmittedInput(values, refs, tuple(limitations))
spec = SignalSpec(
    definition=definition, mechanism=mechanism, parameters=parameters,
    input_hashes={**{k: r["sha256"] for k, r in refs.items()},
                  "prepared_values": fingerprint(values)},
    code_files=source_identity(), clock=clock,
    roles=("candidate", "control", "reverse"),
    limitations=tuple(limitations), environment=environment_identity(),
)
bundle = build_signal(spec, view)
targets, details = legacy_output(bundle, "candidate")
```

批量调用 `build_signals(specs, view)` 共享输入核验和准备，不缓存不同 cohort 的真实账户。单定义固定核验成本可能高于旧纯函数；收益报告须保留单调用与批量适用范围。

## 新策略的强制流程

1. 走所属 lane 的历史检索、来源/PIT、假设、Base/控制及合同冻结。纯工程不建研究 task。
2. 优先只增加定义和纯机制。新来源、数值顺序或执行能力变化单列，不靠改名或参数变体绕准入。
3. 看结果前固定输入、角色、金样、时钟、代码闭包及计时边界。原定义里的早期输入与后来 cohort 的有效扩展输入分别追溯，不能混用。
4. 比较原函数、保存目标、回执、实际 decisions 和实施声明，再核代表账户全部表及原独立核验。同目标可能有不同回执：必须使用现有 runner 同时绑定二者的账户身份。
5. 测代码/步骤、准备＋计算、内存及接手成本。候选配置变短不能抵消新增公共维护量；旧流程已共享的代码不能按策略数重复计作旧成本。
6. 按总需求记录 G/B/A 的通过、失败、未知。失败不填 passed；留工作树，不改生产路由。安装后的 G4/G6 另验。

新策略从输入准备到输出必须零 `tools` 代码依赖，包括传递导入、动态加载和执行从 NAS/CAS 取回的旧工具源码。需要的准备/特征能力归入 `src`；旧工具只在隔离的旧版对照端使用，不能作为新实现的兼容回退。保留旧路径/SHA 作来源元数据不等于执行旧代码。当前原生特征准备仍复用原 `src`，两例 AER 的准备还在工程 harness；它们不能冒充已完成的通用准备适配器。

单策略减量要计专有特征、准备、私有 helper 和共享摊销，不能只展示两行函数绑定。实际统计见[代码复用审计](../../reports/signal-layer-20261101/reuse-audit.md)：这批 50 定义有 48 个旧版已经共享 `src` 目标函数，不能当作 50 个独立 `tools` 脚本的减量证明。

本入口目前只支持这些样本的有限、非负权重，拒绝 `policy_inputs` 和负权重；不能凭 lane 名称推断支持卖空。历史有状态回放仍走原 `requests/on_fill`、每账户新实例和原准入，不能转成事后目标矩阵；拒绝测试不代替十个策略验证。

## 冻结依赖与恢复

此包作为**候选冻结依赖**，不加入共享 `quant_research` 金融 runtime。包、机制、算子和 adapter 都须进入 `code_files` 与原 provider 的显式 `dependency_modules`；共享 runtime 原有未知模块拒绝保持。

用原 `provider_dependencies(..., strict=True)` / `provider_call`，不新造 import 系统。装载顺序为包、model、operators、pit、aer、native、adapter，入口也须有 SHA。包内函数在调用时明确导入依赖，避免旧模块保留新算子的引用。

`source_identity()` 只用于冻结当前 checkout；执行旧 spec 必须读取原 `code_files`，不能用今日目录重建。公共入口核文件 SHA、实际内存函数代码和静态传递依赖。改磁盘源码但没重启 Python 会拒绝，不能给旧内存函数盖新文件 SHA。

[源码冻结与异目录恢复回执](../../reports/signal-layer-20261101/interface-freeze.json)只归档了实际工程输入的七个源码文件；普通 README、AGENTS、需求仍只用 Git 留史。旧/新/旧加载、缺依赖、错 SHA、导入后改源码反例见 `tests/test_signal_contracts.py`。

## 已执行的验证入口

在本工作树 PowerShell 执行；先核导入位置：

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONHASHSEED = '0'
$taskPython = 'D:/miniconda3/envs/backtesting/python.exe'
& $taskPython -B -c "import quant_research, quant_research_signals; print(quant_research.__file__); print(quant_research_signals.__file__)"
```

定向测试覆盖公开/批量调用、核验不可跳过、未来追加、修订/冲突/过期、回执身份、原状态边界及 FSTA 月度实现：

```powershell
& $taskPython -B -m pytest tests/test_signal_contracts.py tests/test_stateful_policy.py tests/test_fsta_monthly_implementation.py -q -p no:cacheprovider --basetemp '\\FNOS\backtesting_archive\quant_research\tests\signal-layer-20261101\handoff-demo'
```

另加两项依赖回归：检查整个信号包没有脚本执行桥，并在禁用 `tools` 导入及旧 provider 加载的条件下调用真实公共入口；本次两项通过。后续新增准备适配器也须纳入完整调用路径检查。

```powershell
& $taskPython -B -m pytest tests/test_signal_no_tools.py -q -p no:cacheprovider --basetemp '\\FNOS\backtesting_archive\quant_research\tests\signal-layer-20261101\reuse-audit-fixtures'
```

本轮真实输入/金样复现入口，固定本轮工程根，**不是新研究入口**：

```powershell
& $taskPython -B tests/engineering/signal_p1.py
& $taskPython -B tests/engineering/signal_native.py --stage p2 --family etfs
& $taskPython -B tests/engineering/signal_native.py --stage p2 --family stocks
& $taskPython -B tests/engineering/signal_native.py --stage p2 --family sectors
& $taskPython -B tests/engineering/signal_native.py --stage p2 --family etfs --holdouts
& $taskPython -B tests/engineering/signal_native.py --stage p2 --family sectors --holdouts
```

ETF/趋势保存回执冲突会使对应命令非零退出；报告仍分列新旧计算、保存目标和保存回执。这是证据问题，不能忽略。源码被修改、环境缺失/改变、引用损坏也必须失败。恢复先读回执，仅重做受影响验证。

`signal_benchmark.py --run final` 固定 A/B、B/A、A/B 三对新进程，保留准备、计算、CPU、峰值和逐角色输出指纹；已有输出拒绝覆盖。不得重复跑到快为止。`signal_audit.py --stage p1` 或 `--stage p2` 读取保存账本，不重算成功账户；P2 的历史来源／载体缺口仍须阻断。全部回执齐备后，`signal_report.py` 检查冻结 SHA、50 定义覆盖及三对输出一致性并生成汇总。

接手须查到：假设与实际函数/参数；信息可见与首次执行；Base/控制；缺失/锚点/初始化；订单到持仓现金链；工程运行和恢复入口。查不到写未知，不能靠测试数量补足。正式归档、task/continue、trial/publication 及 closeout 沿用原流程。
