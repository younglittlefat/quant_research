# 共用执行骨架与各 lane 评价规格：设计（2026-11-09）

状态：设计稿。方向由用户 2026-11-09 选定；除第 5 节第 1 步外均未实施。第 3 步起会改变全局身份，须用户另行授权并重新准入。上游：[总需求](../research-signal-and-cohort-execution-requirements.md)、[执行层规格](../cohort-execution-layer.md)、[趋势试点记录](trend-pilot-20261108.md) §11–§14。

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
