# 共用执行骨架与各 lane 评价规格：设计（2026-11-09）

状态：方向由用户 2026-11-09 选定；用户 2026-11-10 授权开始实施。第 5 节第 1 步与第 3a 步已完成（第 7 节），其余未实施。第 3 步起改变全局身份，各 lane 须在第 3 步做完后一次重新准入。上游：[总需求](../research-signal-and-cohort-execution-requirements.md)、[执行层规格](../cohort-execution-layer.md)、[趋势试点记录](trend-pilot-20261108.md) §11–§14。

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
    - COLOSS 合计 50 次，通过。逐 cohort 计数会把它每一年都挡掉。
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
