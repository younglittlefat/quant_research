# 共用执行骨架与各 lane 评价规格：设计（2026-11-09）

2026-11-11 接手入口：[FIRE、AER、趋势开发需求与验收](fire-aer-trend-research-readiness-20261111.md)。该文承接本文 §8，记录最新缺口、后续阶段和验收；本文保留已完成工程及用户决策依据。用户随后已授权实施和验收后一次准入；最新实施、实验失败及实际启用范围以接手文档第 8 节为准。

历史阶段状态（截至本记录原实施日；后续见上述接手文档）：方向由用户 2026-11-09 选定；用户 2026-11-10 授权开始实施。第 5 节第 1 步、第 3a 步与第 3b 步（3b-1 至 3b-5）已完成（第 7 节）；第 3c 步（提速）与第 3d 步（回归与重新准入）未实施。第 3 步起改变全局身份，各 lane 须在第 3 步做完后一次重新准入。上游：[总需求](../research-signal-and-cohort-execution-requirements.md)、[执行层规格](../cohort-execution-layer.md)、[趋势试点记录](trend-pilot-20261108.md) §11–§14。

## 1 决定

方案 A 原定把 FSTA 批入口里与 lane 无关的部分抽出，只给 FSTA 和趋势用（试点记录 §11）。阶段 1 之后读代码发现，现有的多 cohort 执行是两条路径，评价各自写死在代码里（第 2 节）。用户 2026-11-09 决定：

- 五条 lane 共用一份执行骨架。cohort、目标、账户、Base、核验、归档、登记与恢复都只实现一次，性能优化也只做一次。
- 评价部分由各 lane 在合同里声明：角色、比较、证据门槛、资格。改规格属于合同修订，不是工程改动。
- 这取代 §11 的"仅 FSTA 与趋势"范围，也取代"在账本里另建多 cohort 试验"的建议，后者会造出第二条多 cohort 路径。

## 2 现状：两条路径各自写死了什么

| 方面 | campaign（`runner.run_campaign`，FSTA 经 `workflow.run_batch`，AER/EMN/FIRE 期间覆盖经 provider 池） | 普通试验（`continuity.execution.compute/evaluate`，趋势现行） |
| --- | --- | --- |
| 角色 | `adapter.account_jobs`/`target_directions`，默认 candidate/control/reverse 加 cost/delay，FIRE 另加提款；交付合同另加 `base:*` 真 Base | mandate 的 benchmarks（真 Base、`mechanism_control`）加 trial 的 `control:*`，各 normal/cost/delay |
| 目标来源 | 同一 adapter 按方向 1/0/-1 生成；FSTA 把真 Base 放在 control | 每个角色一个独立 provider |
| 证据门槛 | 候选与 control 目标不同的形成日不足 12 个，就在账户前报错（[runner.py:802](../../src/quant_research/runner.py)，描述性协议除外）；按单个 cohort 计 | 无 |
| 判定比较 | 候选对 control（normal/cost/delay）、对 reverse、对 `base:*`；块推断（20 日块、2000 次、种子 731）；逐年窗口 | 候选对每个 benchmark、每个情景：收益差、波动增量、回撤增量、夏普差，阈值取 mandate criteria；对 `control:*` 只比较不判定；块推断 |
| 资格 | 结果里的 `qualification` 字典（干预数、块数、协议） | 合同的资格 provider：PIT、执行、容量、风险暴露、负控制、切换 |
| 账本 | `register_campaign`、`register_campaign_comparison`、`record_delivery`，可连跑 | 计划 → compute → evaluate → 复盘；同一时间只允许一个未决 trial |
| cohort | `run_batch` 对每个 (item, cohort) 调一次 `run_campaign`；`LANE` 写死 FSTA | 单窗口；有期间覆盖策略时必须绑定 provider 池（`require_binding`），FSTA 的例外 `_limited_signal_serial` 写死 |

campaign 已经能由 adapter 注入角色。没注入的是门槛、比较和资格。

## 3 目标结构

### 3.1 执行骨架（一份实现，五条 lane 共用）

- **批入口。** 任务、发布核验、cohort 集合、观测与资源预算、恢复。由 `run_batch` 泛化，去掉 FSTA 专有部分。
- **一个候选的全部 cohort 作为一个单元，分四个阶段：**
  1. 目标：全部 cohort 先算完；记录的缺口登记为缺口，不当失败。
  2. 证据门槛：按 lane 规格声明的层级计数。
  3. 账户：worker 并行、真 Base、后台核验与发布。
  4. 评价与登记：每个 cohort 单独登记比较。

  门槛放在账户之前，所以不过就一个账户都不跑，不暴露收益。
- **provider 约定。** 每个 (cohort, role) 一个冻结 provider，依赖只列出该 cohort 读取的引用，逐次准备仍完整核验这些引用（R-12）。趋势已按此实现（998f538c1）。
- **账本。** 沿用 campaign 的登记：一个候选计划一次、复盘一次；经济复盘仍覆盖每个已回测候选。
- **性能优化只在骨架里做：** 按 cohort 限定依赖、减少核验中重复的 SMB stat/realpath、跨 cohort 复用 worker、单进程批跑。

### 3.2 评价规格（lane 合同里声明的数据，进入身份）

| 字段 | 内容 |
| --- | --- |
| `roles` | 角色名 → 目标来源（同一 provider 的方向，或独立 provider）与情景（normal/cost/delay/提款） |
| `evidence_gate` | 计数的角色对；计数规则（任何差异，或实质差异即最小权重差）；层级（`per_cohort`，或在声明的 cohort 集合上合并）；阈值；不足时报错停止还是标"证据不足" |
| `comparisons` | 判定比较（角色对、情景、阈值来源）与只描述的比较 |
| `inference` | 块长、抽样次数、种子、族大小 |
| `evaluator` | 具名评价函数：`campaign_v1`（现 `run_campaign` 的结果）或 `benchmark_trial_v1`（现 `execution.evaluate`），以及资格 provider |

两个评价函数都从现有代码原样抽出，输出逐字节不变。统计函数（`paired_metrics`、`block_evidence`）本来就共用。

### 3.3 默认规格就是现行行为

- FSTA、AER、EMN、FIRE 用 `campaign_v1`，角色与方向沿用现值；门槛为 `per_cohort`、任何差异、12、报错停止。
- 验收：四条 lane 在新骨架下，`result.json`、账表、登记内容逐字节、逐表 exact。负载分别是：
  - FSTA：W8（FSTA11-02 × 8 cohort，120 个账户）；
  - AER、EMN、FIRE：lane-readmit 的重放预检，再加各一个有代表性的 campaign。
- 期间覆盖进度按比较窗口、candidate_id、有资金账户、复盘与执行签名计数，骨架须保持这些输入不变。

## 4 趋势的规格：待用户决定的研究语义（须在看任何候选收益前冻结）

- **评价：** `benchmark_trial_v1` 加趋势资格 provider，保留趋势原评价。角色是候选、真 Base 与全部对照，各 normal/cost/delay。
- **真 Base：** v93 现行部署是 Source85 路由链；新 provider 的 base 角色读保存的原生 Base 表。revise 之前先定用哪一个。
- **证据门槛**（12 次门槛来自 AER 的功效设计：20 日块、单侧 α=0.05/4、年化 1pp 最小效果、80% 功效，配 12 次有效干预、42 个活跃日）：
  - 事实（工程根 `period1/interventions-targets-only.json`，只看目标，未看收益）：
    - 趋势每个整年形成 13 次，2026 年 9 次；
    - 原生 Base 没有目标，不能按目标差异计数；
    - TREND61 的全部候选在 `continuous` 与 `cash_start_2020` 都是缺口，有目标的是 2021–2026 六个整年；
    - 只有 COLOSS-BUDGET-REPAIR1 和 PATH-JACKKNIFE 声明了 `direct_parent`：
      - COLOSS 逐年 9/9/8/9/7/8 次，合计 50；
      - PATH-JACKKNIFE 逐年 2/3/2/1/1/2 次，合计 11；
    - 其余三个试验没有 `direct_parent`；相对 `parent7`、`parent_corr` 等对照，整年 12–13 次，2026 年 9 次。
  - 建议：
    - 计数对象是每个候选在设计时声明的"隔离机制的对照"：有 `direct_parent` 就用它，否则由设计指明；
    - 层级是互不重叠、各自空仓起账、候选已准备的整年 cohort 合并计数（连续窗口与整年重叠，不同时计入）；
    - 计数规则是实质差异，最小权重差由合同给定；
    - 阈值先沿用 12，日后按同一功效方法、用趋势自己的配对收益波动重算，再写入合同；
    - 不足时整个候选在账户前停止；单个 cohort 不足只标"证据不足、仅描述"。
  - 按这个建议：
    - PATH-JACKKNIFE 合计 11 次，仍不足，整体停止。它与父策略几乎一样，证据确实少。
    - COLOSS 合计 50 次，通过。逐 cohort 计数会把它每一年都挡掉。（这是按任何差异计的；按实质差异计为 0 次，见 §8 第 1a 步结果。）
    - 其余三个按逐 cohort 计数，2026 年永远不过；合并计数则通过。
- **范围：** 新规则只用于新研究。AER 等此前在 12 次门槛停止的候选按原规则保留，不重判。其他 lane 是否改用合并计数另行决定，默认不变。

## 5 实施顺序与授权

1. **已完成，不动全局身份（阶段 2）。** 趋势 provider 按 cohort 限定依赖（998f538c1），并对照金标准账户做单遍复核（结果见试点记录 §14）。
2. **用户决定。** 第 4 节各项。
3. **须另行授权（全局身份变化）：**
   - a. 抽出 `campaign_v1` 与 `benchmark_trial_v1`，行为不变，四条 lane 回归 exact；
   - b. 骨架：`run_batch` 泛化为与 lane 无关，四个阶段，评价规格进入计划与身份，`_limited_signal_serial` 改为"走骨架的 lane"；
   - c. 同批做 SMB 往返减少与跨 cohort 复用 worker；
   - d. 四条 lane exact 回归后，做一次重新准入。
4. **趋势：** 执行准入、新 provider 版本、lane 合同修订（规格与 Base），之后才开首轮研究。

## 6 风险与约束

- 改动面覆盖四条 lane 正在用的路径。所以先做 3a 的纯抽取，结果逐字节相等后再动骨架；每一步单独回归，不合并验收。
- 计时与回归运行期间不改 src（runtime 身份）。
- 趋势的机器时间取决于它声明的角色集合：保留"对照全部对照"时，每个 cohort 仍约 20–25 秒（估算）。这是语义选择的成本，骨架省不掉。

## 7 实施记录

### 7.1 第 3a 步：抽出评价函数（f2d0b3a2e，2026-11-10）

**改动。**
- 两段评价原样移入 `quant_research.core.evaluation`：
  - `target_interventions` 与 `campaign_gate_v1`：12 次门槛；
  - `campaign_v1`：control、cost、delay、reverse 比较，块推断，逐年窗口，资格记录，真 Base 比较，FIRE 家庭结果；
  - `benchmark_trial_v1`：mandate 基准判定、对照比较、资格 provider、确认交接、推断与状态。资格 provider 和交接核验以函数注入，评价函数本身不做 IO。
- `runner._run_campaign` 与 `continuity.execution.evaluate` 改为调用它们；`runner.daily` 保留为 `daily_returns` 的别名。
- 账户身份涉及的文件（各 adapter 的 `computation_dependencies`）都没有改，账户地址不变，保存的账户照常复用。运行时身份变了，所以各 lane 须在第 3 步做完后重新准入。在那之前，各 lane 不能用新代码开研究。

**oracle。** `tests/engineering/evaluator_oracle.py` 逐字保存 782981d73 的原内联代码，外层只包装自由变量。新函数必须与它逐字段相等。

**验收（全部 exact）。**

| 检查 | 范围 | 结果 |
| --- | --- | --- |
| 单元差分（`tests/test_evaluators.py`） | 合成账户 36 例：覆盖描述性与非描述性协议、块不足、单日年度切片、历史缺席、未激活规则、状态型输入、真 Base、FIRE，以及门槛的宽表、长表与报错；普通试验覆盖探索与确认、研究与工程、有无资格 provider、交接、样本不足 | 36/36 |
| 真实数据重算（`tests/engineering/evaluator_replay.py`） | 从保存账户按 SHA 读回，原代码与新函数各算一遍，再对照保存文件：FSTA 第 11 轮 40 个；期间覆盖工作根中 AER 242、FIRE 210、EMN 11、FSTA 65 个 | 568/568 新＝原＝保存 |
| 同上，普通试验 | TREND61 的 5 个试验：状态、判定、比较、推断、资格 | 5/5 新＝原＝保存 |
| 端到端 FSTA（`execution_b3.py`） | W8（FSTA11-02 × 8 cohort）走 `run_campaign` | 120/120 账户与生产 exact；8/8 cohort 的评价字段与生产 `result.json` exact；186.6 秒 |
| 端到端趋势（`trend_pilot.py run/compare`） | TREND61 单窗口走 compute/evaluate，5 个试验 | 108/108 账户；评价的状态、判定、比较、推断与资格判定 exact |
| 已有测试 | 与 campaign、试验评价相关的 43 个测试文件 | 除 5 项外全部通过。这 5 项在改动前的代码上同样失败：测试把输出写到本机临时目录，而代码要求 NAS UNC 路径，与本改动无关 |

**范围与遗留。**
- 工作根里 19 个趋势结果都是早先 QA 留下的测试夹具。其中 2 个是故意损坏账户的夹具，读不出账户，记为错误；其余 17 个 exact。
- 真实数据里没有历史缺席、未激活规则或状态型输入的结果，这三个分支只由合成差分覆盖。
- 发现一个工程脚手架问题（与本改动无关）。W8 的冻结生产请求引用了两个已清理工作树中的本地文件（81 个引用中 26 个）：
  - 父进程在离线范围之外准备，能从 CAS 恢复这些文件；
  - `run_campaign` 在离线范围内自动启动的账户 worker 不能恢复，报 "offline evidence is missing"。
  - 所以 `execution_b3.py run` 的默认单进程方式在 EP-8（bed13ceeb）之后已无法运行，本次 W8 改用 `--account-workers 2`：worker 在进入离线范围前启动。
  - 失败的两次运行（`W8-3a-serial`、`W8-3a-serial-r2`）保留在工程根。
  - 第 3b 步改骨架时一并修正：自动 worker 要么继承父进程的离线证据映射，要么在离线范围前启动。

**证据。** 工程根 `\\FNOS\backtesting_archive\quant_research\tests\execution-skeleton-20261110` 含 provider、协议、W8 两次失败与一次成功的运行、TREND61 单窗口、重算报告、测试日志与批次脚本。已用 `closeout archive-readback` 归档：2,906 个文件、333 MB，回读到 `D:\cleanup\execution-skeleton-20261110-readback`。回执为 `\\FNOS\backtesting_archive\quant_research\tests\execution-skeleton-20261110-archive.json`（SHA 2e920a04…）。

**下一步（第 3b 步）。** 骨架：
- `run_batch` 泛化为与 lane 无关；
- 分目标、门槛、账户、评价四个阶段；
- 评价规格进入计划与身份，默认规格逐字节复现现行 campaign；
- 修正上面的自动 worker 离线问题。

做完后与第 3c 步的提速一起，按第 3d 步做四条 lane 回归，再做一次重新准入。

### 7.2 第 3b 步的拆分（2026-11-10，读代码后确定，开工前写下）

**读代码后的事实。**
- `run_campaign` 已是各 lane 共用的"每个 cohort 一次 campaign"内核：目标、实施检查、门槛、账户、真 Base、评价与登记。它被两种批方式调用：
  - FSTA 的 `workflow.run_batch`：逐个 (候选, cohort) 准备 provider，再调 `run_campaign`。这个入口写死 FSTA：`LANE`、packet 布局，以及 provider 配置里的 item、role、cohort。
  - AER、EMN、FIRE 走 provider 池：`campaign_accounts` 在 `run_campaign` 里代算账户。它们的信号层 provider 还没有（D4），所以在扩面之前继续用池。它们与骨架共用的是 `run_campaign`、评价函数与评价规格。
- campaign 的角色已能由 adapter 注入（`account_jobs`、`target_directions`），门槛与评价还没有。
- 换成另一个评价函数时，下游也要跟着改：信号层报告读 `base_comparisons` 等字段，经济复盘的事实也从结果里取。这些随趋势接入一起改。
- W8 脚手架默认方式失败（§7.1），只影响工程运行：生产 batch-run 不在离线范围内，自动 worker 能从 CAS 恢复文件。所以修在脚手架，不改中央存储的离线语义。

**拆分（每步单独回归、提交）。**

| 子步 | 内容 | 验收 |
| --- | --- | --- |
| 3b-1 | `run_campaign` 的门槛与评价改由评价规格分派。规格来自 adapter 的 `evaluation_spec`，不声明即默认（现行行为）；声明时规格写入 `plan.json`，进入身份，不声明则计划字节不变。未知或多余字段在任何目标计算之前拒绝 | 现有测试；默认计划逐字节不变；声明默认规格时结果与不声明完全相同；W8 |
| 3b-2 | 批入口与 lane 无关：`run_batch` 的通用循环（待做 cohort、发布核验、worker、观测与预算、已完成登记）抽出，lane 只提供绑定（某候选某 cohort 的 provider 请求、可行性卡）。FSTA 绑定逐字节复现现行行为 | `test_signal_workflow` 等；FSTA 批的 dry run |
| 3b-3 | 趋势接入：趋势 provider 提供 campaign adapter。角色来自按 cohort 冻结的各角色 provider，真 Base 走交付合同的 `base:*`，评价为 `benchmark_trial_v1` 加趋势资格 provider；报告与复盘读新结果 | 8 个 cohort 的账户对照金标准 exact；单窗口的评价与普通试验路径 exact |
| 3b-4 | 合并层级的证据门槛：批入口先算一个候选全部 cohort 的目标并计数，冻结门槛回执，再逐 cohort 跑 campaign；campaign 的门槛规则核对回执中本 cohort 的计数与自己重算的一致 | 合成夹具：合并通过、合并不过（一个账户都不跑）、计数不一致时拒绝 |
| 3b-5 | W8 脚手架：运行改为必须用显式账户 worker（默认 2），worker 在离线范围之前启动（实测后的方案，见 §7.3） | W8 120/120 |

3b-3 的评价语义（角色集合、门槛的计数对象与阈值、真 Base）仍待用户按第 4 节决定。3b-3 和 3b-4 只实现机制：先用中性夹具验收，趋势的具体参数在合同修订（第 4 步）时冻结。

### 7.3 第 3b-1 步与 3b-5 步（8326d55b7，2026-11-10）

**3b-1。** `run_campaign` 读取 adapter 可选的 `evaluation_spec`（`campaign_evaluation_spec_v1`：评价函数与门槛规则按名字给出，门槛参数只收该规则接受的），经 `CAMPAIGN_GATES`、`CAMPAIGN_EVALUATORS` 分派。
- 声明的规格写入 `plan.json`。不声明时用默认规格（`campaign_v1` 加 `campaign_gate_v1`），计划字节不变，已有 campaign 照原样续跑。
- 格式不对的规格在任何目标计算之前拒绝；评价函数不能写入 runner 自己的结果字段。
- 新增测试 `tests/test_campaign_evaluation_spec.py`，共 11 项：
  - 默认计划不含规格；
  - 声明默认规格时，规格进入计划，结果字段与不声明完全相同；
  - 7 种格式错误都在目标计算前拒绝；
  - 已冻结、未声明规格的 campaign 不能带着规格续跑；
  - 评价函数不能写 runner 的字段。

**3b-5（与原计划不同）。** 原计划把冻结请求中指向已清理工作树的引用改指 CAS 对象。实测不够：worker 还会解析冻结输入文件内部引用的已清理文件（例如 `pilot-gaps/c286/.../three-rights-source.json`），不改冻结原件就无法改指。所以撤回了这个改法，没有提交。

改为：`execution_b3.py run` 必须用显式账户 worker（默认 2，传 1 时直接拒绝并说明原因）。显式 worker 在离线范围之前启动，与生产 batch-run 一致。EP-8 之后的单进程默认方式在离线工程模式下本来就跑不通；B8 例外下，W8 的计时以两进程为准。

**验收。**

| 检查 | 结果 |
| --- | --- |
| 相关 43 个测试文件（含新增） | 636 通过；失败的 5 项与 §7.1 相同，在改动前的代码上同样失败 |
| W8（显式 2 个 worker） | 120/120 账户与生产 exact；8/8 cohort 的评价字段 exact；193.4 秒 |
| TREND61 单窗口 5 个试验 | 108/108 账户；评价 exact |

**证据。** 工程根 `\\FNOS\backtesting_archive\quant_research\tests\execution-skeleton-3b-20261110`，含 W8 两次失败与一次成功的运行、worker 探针、TREND61 与测试日志。已用 `closeout archive-readback` 归档：2,902 个文件、333 MB，回读到 `D:\cleanup\execution-skeleton-3b-20261110-readback`。回执为 `\\FNOS\backtesting_archive\quant_research\tests\execution-skeleton-3b-20261110-archive.json`（SHA 6e9111ea…）。

### 7.4 第 3b-2、3b-3、3b-4 步（2026-11-10）

**3b-2：批入口与 lane 无关。** 新模块 `quant_research.continuity.cohort_batch` 有三个阶段，lane 只提供绑定对象：
- `settle`：已登记且结果完整的 cohort 交付一次，其余待做，按矩阵顺序；
- `pooled_receipts`：只在合并层级门槛时运行，见 3b-4；
- `dispatch`：每个待做 cohort 一次 campaign，依次是发布核验、冻结请求、启动账户 worker、准备、campaign、资源预算检查。

绑定提供的是 lane 自己的部分：发布核验、已登记尝试的定义核对、完成判定、证据引用形式、可行性分类、cohort 根目录、冻结请求与 worker 准备规格、准备（返回 campaign adapter 与可行性卡）、其余 campaign 选项。
- FSTA 的 `workflow.run_batch` 改用 `_FSTABatch` 绑定。每一步检查与写入的顺序、内容都没变，dry run 也不变。
- W8 脚手架（`execution_b3.py run`）改用同一个 `dispatch` 加工程绑定，FSTA 在真实数据上也走这条循环。

**3b-3：趋势接入。**
- **`quant_research.continuity.provider_campaign.ProviderCampaign`**，与 lane 无关。一个候选在一个 cohort 上，每个角色由自己的冻结 provider 准备一次：
  - 角色是 `candidate`、mandate 的全部 benchmark 和 `control:*`，顺序与普通试验的 `definitions` 相同；
  - 角色之间的比较条件与 `compute` 相同：来源、日历、引擎类型、执行会话一致，另加资金与账户代码一致；
  - 账户任务名为 `角色:情景`（normal、cost、delay），资格 provider 看到的名字与普通试验相同；
  - 评价输入写入 `plan.json` 的 `evaluation_inputs`，进入身份：mandate SHA、角色、情景、试验类型、各角色 provider 的哈希。
- **runner 按角色取 adapter（`runner.role_adapter`）。** 准备检查、账户身份、回放、并行任务都用本角色自己的 adapter；其他 adapter 不受影响。
  - 并行任务带上角色名，worker 按角色准备。
  - 只准备了单一 adapter 的 worker 收到带角色的任务会直接拒绝。原因是账户身份不记录 provider 的回放模式（例如原生 Base 读保存表），换错 adapter 时身份核对查不出来。
- **评价。** `benchmark_trial_v1` 加入 campaign 评价函数表：
  - 日收益的构造与普通试验的 evaluate 完全相同，`session_returns` 现由两边共用；
  - 资格 provider 用原 mandate 的，请求字段与 evaluate 相同；
  - 试验状态记为 `judgment`，campaign 自己的 `status` 仍由 runner 写；
  - 有交付合同时另算 `base_comparisons`。
- **真 Base 走交付合同的 `base:*`。**
  - `prepare_base` 用候选角色的 adapter 核对引擎类型；
  - `comparison_spec` 的候选账户是 `candidate`，没有它时取第一个候选任务（`candidate:normal`），现有 campaign 不变；
  - 账本夹具上，`base:*` 三个情景都等价到 mandate Base 角色自己的账本，不另算账户。
- **趋势 provider。**
  - `SignalTrend` 声明账户代码依赖 `markets/trend_account.py` 与 8 张账表。
  - 普通试验的账户身份显式绑定整个运行时和 provider，不读这两个字段，所以不受影响。
- **报告。** `reporting.collect_comparison` 遇到 `benchmark_trial_v1` 的结果时转给 `collect_benchmark`：核对每个账户的 manifest 与审计，从保存账本重算全部比较（含 `base:*`），与保存结果逐项相等，再给出复盘事实。
- **与普通试验的有意差别。**
  - **账户地址不同。** campaign 的账户身份绑定目标、形成收据、决策日、来源、引擎类、执行会话、资金、成本与延迟、账户代码，不绑定整个运行时与 provider 哈希。所以账户地址与普通试验不同。输入完全相同的两个角色共用一本账，例如夹具里与 Base 同目标的现金对照；趋势各角色的收据带各自配置的哈希，不会重合。
  - **资格 provider 收到的审计不同。** 收到的是 `execute_account` 的审计（回放审计加新规则参与检查），不是 evaluate 用固定审计者对每本账的再审计。各角色 adapter 的审计者指纹已要求一致；趋势的资格 provider 只读审计状态。

**3b-4：合并层级的证据门槛。** 新门槛规则 `target_difference_gate_v1`，每个参数都必须显式给出，没有默认值：
- `pair`：候选和一个对照角色；
- `minimum`：非负整数；
- `above`：算一次差异的最小总权重差，必须为正；
- `level`：`per_cohort` 或 `pooled`；
- `on_shortfall`：`stop` 或 `descriptive`；
- `cohorts`：仅合并层级需要，参与合并的 cohort。

其他规则：
- 声明了的门槛不因描述性协议而豁免。
- `campaign_v1` 只接受 `campaign_gate_v1`，`benchmark_trial_v1` 只接受新规则，因为各自的资格记录按自己的门槛定义。

合并层级的过程：
1. 批入口先对候选的每个 cohort（含已完成的，续跑时冻结出同一份回执）只准备计数对的两个角色并计数，记录的缺口记为缺口。
2. 冻结 `gate-receipt.json`。参与合并的 cohort 窗口不得重叠，以免同一形成日计两次。
3. 合并不足时，这个候选一个账户都不跑。
4. 否则每个 cohort 的 campaign 自己重算计数，必须等于回执中本 cohort 的数，并核对回执就是由它自己的计数算出的。回执引用与本 cohort 名写入 `plan.json`。

**验收（全部 exact；src 为 3d8d04d75，运行期间不改 src；1cd4f7738 只给工程检查加了每个 campaign 自己门槛记录的核对）。**

| 检查 | 范围 | 结果 |
| --- | --- | --- |
| 已有与新增测试 | 相关 71 个测试文件，含新增 `tests/test_provider_campaign.py` 28 项：普通路径与 campaign 账本和判定相等、各角色用自己的 adapter 回放、逐 cohort 不足即停（一个账户都不算）、描述性不足照记、续跑时评价输入变了拒绝、角色集合校验、账本夹具上的 `base:*` 交付与报告（伪造结果拒绝）、单一 adapter 的 worker 拒绝带角色的任务、13 种门槛参数错误、评价函数与门槛的配对、合并回执（通过、不足、计数不一致） | 886 通过、30 跳过。14 项失败与 1 个收集错误在改动前的代码（181457eb1 的导出副本）上同样出现：§7.1 的 5 项，`test_round12_flow` 1 项，`test_round13_structural_fixture_storage` 8 项（需要 NAS 上 round13 的测试命名空间）；收集错误是 `test_trend_accounting_extension` 导入 tools/research 的脚本 |
| W8：FSTA11-02 × 8 cohort 走 `cohort_batch.dispatch` | 冻结生产请求，工程绑定 | 新代码共跑 4 次（端到端 2 次、下面的 A/B 2 次），每次 120/120 账户与生产 exact，8/8 cohort 的评价字段（比较、成本、延迟、反向、推断、逐年窗口、干预数，以及去掉协议标记后的资格记录）与生产 `result.json` exact |
| TREND61 单窗口，5 个试验 | 普通试验路径（compute/evaluate）对照归档 oracle；再用同一组 provider 跑 campaign，对照普通路径 | 普通路径：108/108 账户，评价的状态、判定、比较、推断与资格 exact。campaign：108/108 账本，判定、检查、比较、推断、资格与每本账的完整审计 exact |
| TREND61 × v93 的 8 个 cohort，5 个试验，合并与逐 cohort 两种层级 | 每个试验 6 个 cohort 可准备；`continuous`、`cash_start_2020` 是候选缺口，按原记录的原因再次拒绝。账本对照金标准账户（`golden1`，SHA 82d5bf88），Base 角色对照目录里保存的 Base 账表与金标准 Base 审计；每个 cohort 再与同一 provider 上的普通试验路径对照 | 每种层级 648/648 账本对照金标准 exact（候选审计多出的新规则参与检查单独核对为 passed）；每种层级 30/30 个 cohort 的判定、检查、比较、推断、资格、账本与审计与普通路径 exact |
| 同上，门槛计数 | 对照 period1 保存的仅目标计数（`interventions-targets-only.json`），计数对是 `direct_parent`（COLOSS、PATH-JACKKNIFE）或 `parent7` | 合并回执 40/40 行一致（30 个计数、10 个缺口）；两种层级下每个 campaign 自己的门槛记录 60/60 一致（规则、计数对、层级、计数、通过；合并层级另核本 cohort、合并总数与回执行）。合并总数：CLOSE-VWAP 73、COLOSS 50、GAP-RISK 74、LIQUIDITY-RECOVERY 74、PATH-JACKKNIFE 11 |
| 计时用的普通试验运行 | 下面 A/B 中新代码的 20 次 TREND61 单窗口运行，对照归档 oracle | 20/20 exact |

工程规格的门槛是 `minimum` 0：只记录计数，不挡任何东西。这是工程夹具，不是研究决定；趋势的计数对、阈值与层级仍待用户按第 4 节决定。

**效率。** 本次运行期间，机器上其他项目的进程占用大量 CPU：每次运行前整机 CPU 为 54–69%（28 个逻辑核）。相隔十几分钟的绝对耗时可差 ±25%，例如同一份旧代码的 PATH-JACKKNIFE 先 36.1 秒、后 53.2 秒。所以下面只比相邻运行，不与 §7.1、§7.3 的绝对秒数比。所有运行都是两个进程，峰值内存都在 4 GiB 预算内。

*3b 没有拖慢现有路径。* 旧代码 181457eb1 与新代码交替运行：主 checkout 只在两次运行之间切换，没有新建 worktree，两边各自冻结 provider。

| 路径 | 方式 | 新 / 旧 |
| --- | --- | --- |
| TREND61 普通试验（单窗口 compute/evaluate） | 每个试验相邻 4 次，按新旧旧新或旧新新旧，起始一方按试验交替 | 每个试验每方取两次的平均，5 个试验合计 222.9 秒对 229.8 秒，为 0.97；逐试验 0.92–1.00，都在噪声内 |
| W8（FSTA，旧代码为脚手架自己的循环，新代码为 `cohort_batch.dispatch`） | 新旧旧新 | 第一对相邻：新 233.4 秒、旧 241.9 秒。第二对的新一次（262.7 秒）落在负载升高的时段，同时段旧代码的趋势试验从 36 秒升到 53 秒；旧一次为 218.4 秒。代码未变的两段（账户回放与审计、缓存发布）新旧均值相等（1.01）。没有看到骨架的开销，但两对不足以排除 5% 以内的差别 |

*新路径对普通试验路径。* 端到端运行中，每个试验先跑普通路径，紧接着跑 campaign，用同一组 provider。

| 范围 | 普通路径 | campaign | 比值 |
| --- | --- | --- | --- |
| 单窗口，5 个试验 | 212.0 秒 | 140.3 秒 | 0.66（逐试验 0.64–0.68） |
| 8 个 cohort（各 6 个可准备），5 个试验，逐 cohort 门槛 | 963.8 秒 | 611.9 秒 | 0.63 |
| 同上，合并门槛 | 963.8 秒 | 673.7 秒，其中门槛阶段 93.1 秒（计数 70.7 秒，其余是缺口核验） | 0.70；不计门槛阶段为 0.60 |

- 每个 cohort 的平均耗时：普通路径 32.1 秒（compute 19.5 秒、evaluate 11.8 秒），逐 cohort campaign 20.4 秒（准备 8.9 秒、campaign 9.9 秒）。普通路径的 evaluate 要重新准备，并对每本账再审计一遍；campaign 在同一次准备里回放、审计并评价。
- 峰值内存：单窗口 campaign 1.52–1.75 GiB，普通路径 1.45–1.70 GiB；8 个 cohort 的各路径不超过 1.20 GiB；W8 不超过 2.10 GiB。
- 剩余的大头，第 3c 步的对象：
  - 账户在 NAS 上的写入与回读。合并层级每个试验回读 22–24 秒，普通路径 12–15 秒；写入两边都约 15 秒。
  - 合并门槛阶段为计数，每个 cohort 再准备一次候选与对照，每个试验约 18 秒；campaign 随后又准备一遍。把计数阶段准备出的目标交给 campaign 复用，须先说明怎样保证 campaign 核对的仍是自己准备的目标，不能只为提速放松。
- 3b 的目标是共用骨架，不是 1/10。campaign 约为普通路径的 0.6–0.7，1/10 仍未达到。

**证据。** 工程根 `\\FNOS\backtesting_archive\quant_research\tests\execution-skeleton-3b-complete-20261110`：
- `dev`：未提交代码上的 COLOSS 冒烟；
- `w8`：provider、协议，以及两次运行和它们的评价字段对照；
- `single`、`period`：TREND61 的冻结、普通路径、两种层级的 campaign 与全部对照；
- `ab`：新旧代码各自的冻结与交替计时运行；
- `scripts`：批次脚本、日志、测试日志、效率汇总。

已用 `closeout archive-readback` 归档：41,905 个文件、2.78 GB，逐个核对 bytes 与 SHA，回读到 `D:\cleanup\execution-skeleton-3b-complete-20261110-readback`。回执为 `\\FNOS\backtesting_archive\quant_research\tests\execution-skeleton-3b-complete-20261110-archive.json`（SHA 2b2d44ac…）。

**未做与原因。**
- `provider_binding._limited_signal_serial`（FSTA 研究模式免除 provider 池的准入）没有改成"走骨架的 lane"。它逐项核对 FSTA 冻结包的 schema、Base 策略号、账户模型与资金；趋势对应的字段要等趋势研究合同（真 Base、包与预算）定下来，属于第 4 步。
- 趋势的研究批入口（带任务与账本的绑定）同属第 4 步。机制已在账本夹具上验收：`base:*`、登记、交付与报告。
- 合并层级下"单个 cohort 不足、仅描述"的标记没有实现。每个 cohort 的计数与合并总数已写入结果；是否加这一参数，等用户定趋势门槛时一并决定。
- 第 3c 步的提速：SMB 往返、跨 cohort 复用 worker。

## 8 FIRE、AER、趋势：重构、提效与开新研究（2026-11-11）

**授权。** 用户 2026-11-11 全部采纳以下建议：
- 趋势评价与门槛十项：
  - 真 Base 用 Source85 路由链；评价用 `benchmark_trial_v1` 加趋势资格 provider；首轮保留全部对照与情景；
  - 门槛计数对是设计时声明的最近隔离对照（有 `direct_parent` 用它，否则 `parent7`）；按实质差异计数，最小权重差先看分布再定；
  - 合并互不重叠的整年 cohort，阈值先用 12、之后按同一功效方法重算，合并不足则整体停止；
  - 主判定用合并证据，逐 cohort 只描述；只用于趋势的新研究。
- 工程四项：做第 3c 步提速；第 3d 步在 3c 之后只做一次，写中央状态前先确认；趋势合同修订并入同一次重新准入；不再把机器时间 1/10 作为趋势的工程目标。

用户同时指定优先级：FIRE、AER、趋势三条 lane 尽快完成重构、提效，并能开始新研究。

**现状（读中央状态与代码所得）。**
- **中央。** AER 下一轮 255，FIRE 下一轮 80，趋势下一轮 62；三条 lane 都没有 pending，也没有 lease。
  - 本工作区的活动指针：AER、FIRE 指向已退休的期间补录任务，趋势第 61 轮已结案。
  - FIRE79（`research-57d530878e7d46c8849c0d64e6d5929c`）自 2026-10-06 起仍 active，绑定 v62，已有 1 次比较；原执行区已不在 D 盘。
- **身份。** 运行时身份自 3a 起已变；在一次重新准入之前，任何 lane 都不能用新代码开研究。
- **合同。** 各 lane 生效合同仍是补录期的版本，Base provider 引用已删除的本地目录；开新研究时须按合同重设 Base（[收敛记录](mainline-convergence-20261106.md)）。
- **研究方式与成本。** AER、FIRE 的研究轮走普通试验路径，每轮在 `tools/research/<run_id>/` 手写 40–55 个脚本：provider、冻结、多对照评价、复盘、收尾。例如 AER254 有 55 个，FIRE71 有 44 个。
  - 机器部分只占 FIRE 一轮的 6–14%（总需求 §8），这两条 lane 的主要成本是每轮重写这些脚本。
  - 新研究须按周期覆盖规则覆盖全部 cohort；普通试验路径是单窗口，多个 cohort 只能逐个跑。

**目标。** 三条 lane 的新研究走同一条路径，一轮不再手写 provider、评价与收尾脚本：
1. 公共 provider：候选机制是 `quant_research_signals.<lane>` 里的具名函数，各角色与真 Base 由 lane provider 按 cohort 冻结；
2. 执行：`cohort_batch` 加 `ProviderCampaign`；
3. 评价：合同声明的评价规格；
4. 复盘与收尾：公共的复盘事实与收尾入口。

**阶段。** 每个阶段开工前先写下拆分与验收，做完单独回归、提交。
1. **趋势收口。** 它离完成最近，做成的部分给另两条 lane 用。
   - a. 只用目标数据，统计计数对的权重差分布，提出最小权重差，交用户确认；
   - b. 用已暴露的第 61 轮配对收益，按 AER 的同一功效方法重算阈值；
   - c. Source85 路由链的按 cohort Base provider，与部署账户逐表 exact；
   - d. 合并判定：在 `cohort_batch` 加批级评价阶段（只读已核验的账本，在评价规格里声明），逐 cohort 结果只描述；
   - e. 研究绑定（任务、账本、登记、复盘事实），三条 lane 共用。
2. **AER、FIRE 的公共 provider**，在 signal runtime 里，本身不改金融身份。
   - 引擎沿用 src 的 `etf_account`、`cash_account`；真 Base 作为 base 角色。
   - 金标准是最后完成一轮的保存账户（AER254 的 102 条角色路径；FIRE 取最后结案一轮），逐表 exact。
   - 各 lane 现行评价（AER 的描述性协议、事件块活动定义、功效与多重检验；FIRE 的提款、准备金、被迫卖出约束与 1872 参考）抽成具名评价函数，对照保存结果逐字段 exact，不改语义。
3. **第 3c 步共用提速。** 账户在 NAS 上的回读、跨 cohort 复用 worker、核验中的 SMB stat。
4. **第 3d 步。** 五条 lane 回归 exact；三条 lane 的合同修订（改用新 provider、重设 Base、趋势规格）；之后一次重新准入。写中央之前向用户确认。
5. **交付。** 三条 lane 可从中央领取新 task；每条 lane 的首轮由用户授权开始。

**顺序理由。**
- 金融核心的改动（趋势的批级判定、3c）都放在重新准入之前，一次准入覆盖全部。
- AER、FIRE 的 provider 本身不改金融身份；但接入时可能需要核心的新接口，所以也放在重新准入之前。

**须用户决定。** FIRE79 的去留：
- `continue`：作为 FIRE 在新框架上的第一轮，保留原时钟、已有比较与黄金载体范围决定；
- `task-retire`：保留全部记录，另开 FIRE80。

建议 continue：它还没有交付结论；原范围决定已在收益前冻结；按规则，未完成的任务应续完，而不是另起一轮。

### 8.1 第 1a 步结果：计数对的目标权重差（2026-11-11，只看目标，未看收益）

差异按每个形成日两边目标权重之差的绝对值之和计，与 `target_interventions` 相同。数据是 TREND61 已保存的期间目标（已暴露的旧轮，不是新候选）。证据 `\\FNOS\backtesting_archive\quant_research\tests\trend-spec-20261111\weight-gap.json`（SHA 5e763b18…），脚本在同一目录。

合并 2021–2026 六个整年的计数（`cash_start_2020` 是候选缺口）：

| 试验（计数对） | 任何差异 | >0.5% | >1% | >2% | >5% | >10% |
| --- | --- | --- | --- | --- | --- | --- |
| CLOSE-VWAP（parent7） | 73 | 73 | 73 | 73 | 73 | 71 |
| COLOSS-BUDGET-REPAIR1（direct_parent） | 50 | 15 | 2 | 0 | 0 | 0 |
| GAP-RISK（parent7） | 74 | 74 | 74 | 74 | 74 | 74 |
| LIQUIDITY-RECOVERY（parent7） | 74 | 74 | 74 | 74 | 74 | 73 |
| PATH-JACKKNIFE（direct_parent） | 11 | 11 | 11 | 11 | 11 | 11 |

- **分布是两团。** 正差异中约 10% 低于 0.4%，几乎都来自 COLOSS；四分之三在 16% 以上。2% 到 5% 之间一个也没有，所以在这个样本上，2%–5% 之间任取一值，计数都相同。
- **COLOSS 的结论要改。** 它与直接父策略的差异几乎全在 1% 以下：按任何差异有 50 次，按 2% 以上的实质差异为 0 次，合并门槛会让它整体停止。第 4 节"COLOSS 合计 50 次，通过"是按任何差异计的。
- **建议最小权重差取 5%**（总绝对差，即实际挪动至少 2.5% 的资金）。
  - 功效设计的最小效果是年化 1pp，每年 12–13 次形成；挪动不到一两个百分点的资金，很难单独贡献这个量级。
  - 在本样本上 2%–5% 结果相同，取上限更保守。
  - 按 5% 计：CLOSE-VWAP、GAP-RISK、LIQUIDITY-RECOVERY 通过，COLOSS 与 PATH-JACKKNIFE 整体停止。

**用户决定（2026-11-11）。**
- 趋势门槛的最小权重差定为 5%（总绝对权重差，`above` = 0.05），合同修订时冻结；
- FIRE79 选 continue：作为 FIRE 在新框架上的第一轮续完，在重新准入之后执行，保留原时钟、已有比较与黄金载体范围决定。

### 8.2 第 1b 步结果：趋势比较的功效（2026-11-11，已暴露的旧账户）

**12 次不是由功效公式算出的。** AER 的开发门槛是几项并列的下限：12 次实质干预、42 个活跃日，以及"20 日块、单侧 α=0.05/4、80% 功效下的最小可检测效果不超过年化 1pp"（`tools/aer_a12_decomposition.py`）。所以"按同一功效方法重算 12"无从算起。能算的是：同一方法下，趋势的比较实际能检出多大的效果。

**做法。**
- 数据：TREND61 的金标准账户（`golden1`，normal 情景）。这些是已暴露的旧轮，不是新候选。
- 按 cohort 切成不重叠的 20 日块，块不跨 cohort 边界；合并 2021–2026，每个试验 69 个块。
- 对 Base 一项用的是目录里保存的原生 Base 账表。研究用的真 Base 将是 Source85 路由链，所以这一项只作量级参考。
- 证据 `\\FNOS\backtesting_archive\quant_research\tests\trend-spec-20261111\power.json`（SHA cc47c25d…），脚本在同一目录。

| 试验 | 对计数对：80% 功效下的最小可检测效果（年化） | 对原生 Base：同上 |
| --- | --- | --- |
| CLOSE-VWAP（parent7） | 3.96pp | 11.4pp |
| COLOSS-BUDGET-REPAIR1（direct_parent） | 0.09pp | 11.8pp |
| GAP-RISK（parent7） | 6.32pp | 10.0pp |
| LIQUIDITY-RECOVERY（parent7） | 5.10pp | 10.9pp |
| PATH-JACKKNIFE（direct_parent） | 0.82pp | 10.7pp |

**含义。**
- **对 Base 的比较功效很低。** 六年合并数据只能可靠检出年化约 10pp 以上的超额；要检出 1pp，需要 7,000–9,500 个块，即几百年的数据。对 Base 的点估计领先，在这个量级以下主要是噪声。
- **对父策略的比较好一些。** 对 parent7 约 4–6pp；对几乎相同的直接父策略可到 1pp 以下，但这类候选的效果本身也小。COLOSS 正是如此，实质差异计数为 0。
- **处理（不新增门槛）。** 门槛按已定的 12 次（5% 实质差异、合并整年）不变。趋势合同修订时写明对真 Base 的实际最小可检测效果：用真 Base 重算后写入，并标明低于它的差异只作描述。合同里本来要求的未来确认与替代评审，是对 Base 领先的必要条件。
