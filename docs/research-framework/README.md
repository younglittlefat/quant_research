# 研究信号框架：使用与接手

实现位于 `src/quant_research_signals`。当前只在 `codex/signal-cohort-requirements` 工作树；账户、费用、成交、提款、完整独立核验和研究交付沿用原工程。[多 cohort 执行层](../cohort-execution-layer.md)仍为设计，未安装生产、未切换。

先读[本轮结果](../../reports/signal-composition-20261101/README.md)和[三阶段验收口径](composition-remediation.md)。[旧 50 样本结果](../../reports/signal-layer-20261101/README.md)及其中回执、来源失败继续保留。信号精确、账户完整 N、效率过门、允许采用分别判断。

## 实际工作流

冻结定义和准入数据 → `read_inputs` → 显式 preparation → 纯机制与公共算子 → `SignalBundle` → `legacy_output` → 原账户入口。

`read_inputs(references, formats, limitations)` 只读已准入的 parquet/JSON，核 SHA 和 bytes；读法、日期列及 JSON key 也进入输入指纹。它不证明来源准入、首次发布 PIT 或真实成交能力。来自当前修订版本的数据继续保留原限制。

`SignalSpec` 绑定原 definition/experiment、实际函数、参数、准备函数及参数、输入引用和值指纹、源码、环境、时钟、角色与限制。定义至少含 `item_id/lane/hypothesis/formula/formula_key/comparison`，不能用候选名字代替公式或历史分类。

`build_signals(specs, view)` 是批量入口：先验所有规格，按准备函数及参数共享准备；返回前检查原输入和共享准备都没被修改。仅同一已准入视图才能成批。不同原始风险面板、Base、窗口或时钟不能为了缓存合并。原函数调用和输出的顺序、dtype、NULL、列序、浮点写法继续属于合同。

同批规格应复用一次 `input_hashes`、`code_files` 和 `environment` 的绑定。单定义用 `build_signal`，验证相同。不要把纯函数几毫秒的时间当完整公开路径性能。

```python
from quant_research.continuity.contracts import environment_identity
from quant_research_signals import adapter, aer, preparation
from quant_research_signals.model import SignalSpec

# 下列输入来自本候选已冻结的研究合同，不是看回测后补填。
view = adapter.read_inputs(references, formats, limits)
input_hashes = {**{k: r['sha256'] for k, r in references.items()},
                'prepared_values': adapter.fingerprint(view.values)}
code_files = adapter.source_identity()
spec = SignalSpec(
    definition, aer.drought, {}, input_hashes, code_files, clock,
    ('information', 'fixed_soymeal'), tuple(limits),
    environment=environment_identity(),
    preparation=preparation.aer_panels,
    preparation_parameters=prep_parameters,
)
bundle = adapter.build_signal(spec, view)
targets, details = adapter.legacy_output(bundle, 'information')
# 原 runner 接收 targets/details，保留原资本、费用、情景及完整 N。
```

AER 例子的原始输入键为 `base/returns/observed/drought_release`；准备参数包含 `execution_codes/window` 及原输出列、回执常量、实施声明。来源资格、两次可见报告相邻七天、21 日有效期、80/20 配权和独立 Base 风险上限在具名函数中，不能把它改成共同最小风险上限。

## 可组合能力及边界

| 模块 | 实际职责 |
| --- | --- |
| `model` | `SignalSpec/AdmittedInput/Calculation/SignalBundle` |
| `adapter` | 引用、文件、内存函数、参数、环境和输出核验；读取输入；股票/行业的现有 src 数据适配 |
| `preparation` | 财报可见日、形成网格、价格与风险面板；不读文件 |
| `operators` | 原数值顺序的风险窗口、独立 Base 上限、全角色共同上限、绝对风险上限、残差、分组限额、面板取值 |
| `aer` | 发布量、事件和 Base 叠加；共同发布循环与不同源规则分开 |
| `equity/fire/sector/trend` | 财务与价格公式、共同选股与配权、月份/20 日/日频策略日历、实际控制和父策略 |
| `native/pit` | 前一批原生组合及可见版本选择；保留原行为 |
| `holdouts` | 冻结公共核心之后接入的本轮 10 个私有机制；验证扩展能力，不是新的策略注册系统 |

纯模块不得导入旧工程、数据库、账户、调度或 SDK，不得执行 `tools`，也不得通过动态加载或 CAS 恢复执行旧工具代码。IO 适配器复用当前 `src` 的 `stocks.annual_source` 和 FSTA 源特征；这些现有模块也必须进入 `source_identity(shared_preparation=True)`。金融计算不藏进测试 harness。

新增机制优先在所属模块写纯函数，复用实际相同的语义；新来源规则、不同运算顺序或不同控制保留具名实现。新增文件须纳入实际导入及源码身份，不能漏报依赖。当前只支持有限非负权重；不支持的 `policy_inputs` 仍拒绝，实际持仓/成交状态策略仍走原每账户新实例协议。

两个容易误用的边界：

- FIRE 历史研究的财报同日排序与当前修正后的排序不同。新研究默认 `report_ties='newest_fiscal'`；只有复现原件才能显式用 `frozen_pandas_order`，并带 `same-day fiscal tie` 限制。不能把复现旧顺序称为修复了历史科学问题。
- 换手带现金控制可以没有决策日。默认拒绝空决策；只有显式声明 `allow_empty_decisions=True`、完整日历目标全为零且保留观察回执时允许。无决策不是清仓指令，也不是缺数据的通行证。

`legacy_output` 保留原 targets、decisions、receipt、implementation 和必要 trace；解释及新身份放 bundle。多个角色可以使用 `role_implementation` 指定原合同各自的声明；显式 `None` 表示该角色没有声明，未映射角色沿用 bundle 的默认声明，未知角色拒绝。诊断的目标变化不是真实换手。FSTA trace 保留当前公式及父公式所需字段，不复制其他未使用候选的特征列；金融载荷仍须精确。

FSTA05-02 使用 `adapter.prepare_sector_turnover`、`preparation.sector_turnover` 和 `sector.turnover_stability`，并复用原 `membership_map` 的行业冲突检查。原计划、runner 和冻结目标均不要求或返回实施声明，缺席行为与旧接口一致；Root 对 19 条原保存账户路径完成独立 N。第一次接手、反馈后的五例比较、未完成门及可复核入口见[试接记录](../../reports/signal-adoption-20261101/terra-fsta05-02.md)和[后续集成记录](../../reports/signal-adoption-20261101/terra-five-followup.md)。本轮扩展了公共代码，不是核心冻结后的留出，也未安装生产。

## Agent 必须执行的流程

1. 先按 lane 合同检索历史、准入来源、冻结假设/公式/Base/必要控制/时钟/费用/cohort。纯工程不创建研究 task。
2. 冻结有效输入和完整原计算依赖，核最终研究版本；相近文件名、早期草稿、控制和版本不充候选数。先固定金样、计时边界和停止条件，再看结果。
3. 使用公开入口。原函数、保存金样、decisions、实施声明逐项精确比较；不能只比 NAV 或只比 candidate。已有旧账户回执冲突、来源错误必须单列。
4. 新路径在只含冻结 src 和数据的新进程通过；禁止旧 provider 执行。不能只扫描 import 字符串。冻结源码升级后重启解释器；磁盘新 SHA 不证明内存函数已更新。
5. 测完整准备+公开信号路径、逐 lane 配对时间、同时总 RSS，以及含私有准备/特征/helper/共享摊销的维护量。共享旧代码只计一次，配置变短不等于维护量减半。
6. 代表账户沿用完整 N、原来源及载体检查；成功账本先核再复用，不为工程性能重算 NAV。不通过就保留 worktree，不切默认，不发布正式结果。

公共入口会拒绝缺/错 SHA、漏报依赖、过期内存函数、环境不符、缺时钟/角色、输入突变及不支持能力。它是可信 Python 工程边界，不是运行恶意插件的沙箱。研究假设是否成立仍需要研究者判断。

## 本轮可复核运行入口

本机解释器是 `D:/miniconda3/envs/backtesting/python.exe`。先绑定本工作树源码并核位置；复用解释器不等于采用本 checkout：

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONHASHSEED = '0'
$taskPython = 'D:/miniconda3/envs/backtesting/python.exe'
& $taskPython -B -c "import quant_research_signals; print(quant_research_signals.__file__)"
```

`tests/engineering/composition_inventory.py` 和 `composition_inputs.py` 恢复本轮已冻结清单与引用，不派发研究。不要重复覆盖 `inventory.json` 或输入合同。

| 验证 | 入口及约束 |
| --- | --- |
| 三条纵向链 | `composition_validate.py --run NEW_NAME` |
| 股票/财务/行业 | `composition_native.py --family emn55 --run NEW_NAME`；另有 emn56/fire48/fire49/fsta08/fsta09；`--holdouts` 只取该组预选留出 |
| AER/趋势 | `composition_macro.py --family aer --run NEW_NAME`；另有 trend05/trend08；同样支持 `--holdouts` |
| 公共核心冻结核对 | `composition_release.py verify_core`；只读，不把当前 SHA 重写成冻结值 |
| 隔离运行 | 用报告指向的恢复发布物内 `composition_isolated.py --output NEW_PATH`，以 `python -s -B` 启动；只保留冻结 src 和解释器库路径。不能用忽略启动 hash seed 的 `-I/-E` 冒充同环境 |
| 配对性能 | `composition_benchmark.py --run NEW_NAME --batch-inputs`；固定 AB/BA/AB，所有慢样本保留；同代码/配置已有有效测量不得重跑挑最快 |
| 维护量 | `composition_cost.py` 后接 `composition_cost_reconcile.py`；实际调用闭包按真实调用者分摊，同共享函数跨冻结模块版本只计一次，原 trace 保留 |
| 保存账户完整 N | `composition_accounts.py --run NEW_NAME`；零回放，原来源错误照常阻断 |
| 最终门判断 | `composition_golden_metadata.py --run NEW_NAME`、`composition_report.py`；缺测不算通过，未全过门退出码为 1 |

上述命令位于 `tests/engineering`，是本轮固定样本的工程验收程序，不是生产研究调度入口。输出根为 `\\FNOS\backtesting_archive\quant_research\tests\signal-composition-20261101`，已有尝试拒绝覆盖。检查失败先读对应 JSON/完整日志，只重做受影响验证，不能通过换名抹掉失败。

定向边界测试：`test_signal_contracts.py`、`test_signal_no_tools.py`、`test_signal_preparation.py`、`test_composition_isolation.py`、`test_composition_batches.py`；计数归属反例为 `test_composition_cost.py`。原状态/实施回归为 `test_stateful_policy.py`、`test_fsta_monthly_implementation.py`。临时根须是新的独立 NAS 工程目录，禁默认本地 scratch。

只归档实际冻结源码、输入、账户、测量及验证证据，使用现有 `CentralStore.freeze_tree/restore_tree`，核 schema=1、逐文件 SHA 和 bytes。AGENTS、README、需求和普通开发记录仅由 Git 留史。清理须保留仍被引用的原件，并记录 D 盘 cleanup 映射。
