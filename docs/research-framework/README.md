# 研究信号框架：使用与接手

历史策略的筛选、重建、签发、旧结果删除和十倍提速目标见[历史策略拾遗与重构需求](historical-strategy-reconstruction.md)。全 6 条已注册 lane 及未来新 lane 的防前视偏差、防投机治理与 17 项通用反例验收见[全 Lane 防前视治理需求](anti-lookahead-governance-requirements.md)。跨 lane 盲化研究与防预训练记忆/选择偏差基础设施设计见[跨 Lane 盲研黑箱设计开发需求](cross-lane-blind-oracle-requirements-20261210.md)。

FIRE 研究按送转股份可用日计算实付股息时，普通信号入口 `prepare_fire_financials(..., paid=True)` 会使用公共的支付事件索引。需要三年历史或逐月现金流的新机制，先把冻结事件按原顺序以事件 ID 去重，将登记日、支付日和送转股份可用日转为时间戳，再构造 `quant_research_signals.fire.PaidCashHistory(actions)`，再对各自的价格表和形成日调用 `profiles(frame, dates=...)`。换事件快照就新建索引。采用经济除权日的机制继续使用 `ex_date_paid_features`。每个候选自行生成目标，资金回测交独立服务。[首算对照与适用范围](../../reports/reserve-first-compute-20261130/README.md)

FIRE、AER、趋势公共入口及选定历史代表已通过工程验收，结论见[三条 lane 开发需求与验收](fire-aer-trend-research-readiness-20261111.md)§8；最新周期输入、正式批次绑定与首轮研究仍须完成。公开声明、命令、年度主评价及恢复方法见[三条 lane 使用入口](three-lane-entry.md)；完成状态与采用边界以需求文档进度为准。下文 v41 等记录为对应历史里程碑，实际生效合同从中央读取。

2026-11-14完成三lane真实Base原生生成的本轮工程验收：17个新代表账户与最终0回放恢复通过，FIRE同输入纯计算耗时减少69.67%。源码用途、逐lane周期、AER来源版本差异、代码增量及下一步边界见[原生Base实施报告](../../reports/three-lane-native-base-20261113/README.md)。最新执行市场与正式批次采用仍按实际范围绑定，工程验证不冒充正式研究。

纯信号位于 `src/quant_research_signals`，公开适配、冻结与批编排位于 `src/quant_research_signal_runtime`。代码已在 main，原 `codex/signal-cohort-requirements` 工作树已清理；账户、费用、成交、提款、完整独立核验和研究交付沿用原工程。[多 cohort 执行层](../cohort-execution-layer.md)的FSTA基础批入口已实现，工程验收见[整改记录](workflow-remediation-20261106.md)。

当前按[总需求](../research-signal-and-cohort-execution-requirements.md)和[有限采用计划](composition-remediation.md)接手。此前中央v41里程碑已接入c63529bb6的公共入口，真实Base六表exact、完整N及归档回读通过。第11轮五个新候选×8cohort、584个原生账户及40份经济复盘在69a3342f3完成，旧tools执行0；结案发现的周期编号衔接由c63529bb6修复。来源采用用户批准的留存版本可见口径，历史限制继续记录。用户已批准的FSTA有限默认范围沿公开入口研究，其他lane扩面与完整执行层提速继续按证据判定。逐项效率、失败和收尾见[五项整改记录](workflow-remediation-20261106.md)及[第11轮报告](../../reports/research-fsta-workflow-20261106/README.md)。前轮v39结果和原8小时失败见[工程报告](../../reports/signal-formal-integration-20261105/README.md)。2026-11-06起main已快进收敛到本分支，金融身份过渡、一次性恢复分支过期条件、批输入检查与复盘草稿见[收敛记录](mainline-convergence-20261106.md)；其他lane恢复研究前须先做其中列出的续接；3840补录已退役。

2026-11-09用户选定执行层方向：五条lane共用一份执行骨架（cohort、目标、证据门槛、账户、Base、核验、登记），角色、比较、证据门槛与资格由各lane合同声明；现行campaign行为作为默认规格须逐字节复现。设计与待决的趋势语义见[执行骨架与评价规格](execution-skeleton-evaluation-spec-20261109.md)，实施会改变全局身份，须另行授权并重新准入。2026-11-10用户授权实施；第3a步（评价函数抽取）与第3b步（与lane无关的cohort批入口`continuity.cohort_batch`、按角色provider的`continuity.provider_campaign`、目标差异门槛与合并回执）已完成并exact验收，记录见该文§7；该历史节点的3c/3d尚未完成；2026-11-12有限提速实验及最终回归的最新状态见本文首段开发需求第8节，实际准入从中央读取。

[生产准备收敛](../../reports/signal-readiness-20261105/README.md)、[抽象与扩展验证](../../reports/signal-abstraction-20261102/README.md)、[收敛验证](../../reports/signal-convergence-20261101/README.md)、[五例接手](../../reports/signal-adoption-20261101/README.md)、[50 个组合策略结果](../../reports/signal-composition-20261101/README.md)及原生回执、来源失败继续保留。旧优化门失败不改判通过，也不再单独阻断所有有限采用；信号精确、账户完整 N、优化目标、实际允许范围分别记录。

换股合流尾差修复及恢复已完成，65项相关测试和新代表六表exact通过；全部相关测试去重106项。02的2个成功账户按原NI回读，原失败/恢复均复盘，成功账户重放0。五项机制共35行，复用公共职责，但产品/验证总体净增1014/1127行，没有整体降幅或A/B提速证据。实际入口、当前CLI与恢复规则见[provider说明](provider-entry.md)，正式结果见[本轮报告](../../reports/research-fsta-signal-20261105/README.md)。

## 实际工作流

机器慢时先看统一入口产生的 `machine.jsonl`（自动加入原 timing-links）和 `python -m quant_research.cli efficiency --logs ... --out ...` 的 `performance_diagnostics`。它分别列完整操作、账户回放占比、热点与内容复用计数，不把未覆盖时间算成人工工时，也不新增研究阻断。已验证复用和严格A/B的范围见[机器优化需求](machine-performance-evolution-20261116.md)。

冻结定义和准入数据 → `read_inputs` → 显式 preparation → 纯机制与公共算子 → `SignalBundle` → `legacy_output` → 原账户入口。

`read_inputs(references, formats, limitations)` 只读已准入的 parquet/JSON，核 SHA 和 bytes；读法、日期列及 JSON key 也进入输入指纹。它不证明来源准入、首次发布 PIT 或真实成交能力。来自当前修订版本的数据继续保留原限制。

`SignalSpec` 绑定原 definition/experiment、实际函数、参数、准备函数及参数、输入引用和值指纹、源码、环境、时钟、角色与限制。定义至少含 `item_id/lane/hypothesis/formula/formula_key/comparison`，不能用候选名字代替公式或历史分类。

`build_signals(specs, view)` 是批量入口：先验所有规格，按准备函数及参数共享准备；返回前检查原输入和共享准备都没被修改。仅同一已准入视图才能成批。不同原始风险面板、Base、窗口或时钟不能为了缓存合并。原函数调用和输出的顺序、dtype、NULL、列序、浮点写法继续属于合同。

同批规格使用一次 `adapter.specification_identity(view, shared_preparation=...)` 绑定 `input_hashes/code_files/environment`，避免各策略复制身份脚手架。它只生成当前身份，不是通过证书；公开执行仍重验文件、内存函数、环境和输入突变。单定义用 `build_signal`，验证相同。不要把纯函数几毫秒的时间当完整公开路径性能。

新输入身份使用 `buffers-v2:`：JSON 原生子树整批编码，数值面板按原始 buffer；tuple、非字符串键、dtype、轴与对象列继续绑定。执行前后重新计算，不缓存可变输入的“通过”状态。旧无前缀和 `buffers-v1:` 规格仍按各自算法核对，输出指纹未改；未知前缀拒绝。同批混合旧新规格也逐种核验。启动解释器前固定 `PYTHONHASHSEED` 为该 lane 生效版本的值（FSTA 示例为0；三条 lane 见专用入口）；冻结入口同时核环境变量和实际 hash probe，在进程内补变量不能补救已启动的随机种子。

```python
from quant_research_signal_runtime import adapter
from quant_research_signals import aer, preparation
from quant_research_signals.model import SignalSpec

# 下列输入来自本候选已冻结的研究合同，不是看回测后补填。
view = adapter.read_inputs(references, formats, limits)
identity = adapter.specification_identity(view)
spec = SignalSpec(
    definition, aer.drought, {}, **identity, clock=clock,
    roles=('information', 'fixed_soymeal'), limitations=tuple(limits),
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
| `signal_runtime.adapter` | 引用、文件、内存函数、参数、环境和输出核验，读取输入及复用现有src来源适配 |
| `preparation` | 财报可见日、形成网格、价格与风险面板；不读文件 |
| `operators` | 原数值顺序的风险窗口、独立 Base 上限、全角色共同上限、绝对风险上限、残差、分组限额、面板取值 |
| `aer` | 发布量、事件、Base 叠加；整仓轮换共用 `whole_base_rotation`，评分与发布源规则为具名函数 |
| `equity/fire/sector/trend` | 财务与价格公式、共同选股与配权、月份/20 日/日频策略日历、实际控制和父策略 |
| `native/pit` | 前一批原生组合及可见版本选择；保留原行为 |
| `holdouts` | 历史导入名称，公式实现在所属lane模块，新定义使用所属lane的函数 |

纯模块不得导入旧工程、数据库、账户、调度或 SDK，不得执行 `tools`，也不得通过动态加载或 CAS 恢复执行旧工具代码。IO 适配器复用当前 `src` 的 `stocks.annual_source`、FSTA 源特征及 `market_inputs.stock_actions`；这些现有模块由运行适配层绑定到 `source_identity(shared_preparation=True)`。金融计算不藏进测试 harness。

新增同类策略先定位下列组合，不复制准备、形成与回执循环：

| 需求 | 已有组合及必须保留的差异 |
| --- | --- |
| 行业月频价格/估值因子 | `adapter.prepare_sector_market` → `preparation.sector_panels` → 具名公式 → `sector.ranked_monthly_result`；显式选择高低开收价/基本面字段，同时执行原行业冲突检查 |
| 仅用行业价格/成交量 | `adapter.prepare_sector_prices` → `preparation.sector_price_statistics` → 具名公式 → `sector.ranked_monthly_result`；复用行业/残差/金额口径，省去未消费的财报及宏观特征计算；直接父策略用 `parent_score` 明确传入 |
| 相邻年度财务与真实现金收益 | `adapter.prepare_fire_financials` → 财务公式 → `fire.factor_portfolio`；原年度可见性、排序、因子池和 50/35/15 配权顺序保持 |
| 已支付股息与送转股 | `fire.paid_yield` 在原合同窗口的形成网格上每 12 个日期取一次，按送转股可用日折算，并检查前三年支付记录的有效性。`adapter.prepare_fire_financials(..., paid=True)` 自动调用。合同按经济除权日折算且只检查过去 365 天支付记录时，使用 `fire.ex_date_paid_features(frame, actions, dates=formation_dates)`，其中 `formation_dates` 是合同指定的 `pd.DatetimeIndex`。两种算法都按本次事件重算。 |
| 支付后持有延续 | 上述可用日准备 → `fire.margin_retention`；每次调用从空的选股状态开始，账户另行记录真实持仓。 |
| 整仓 ETF 定期轮换 | `preparation.aer_panels` → `aer.whole_base_rotation`；`day_night_scores` / `return_sign_scores` 分别表达公式，共享 20 会话形成、逐日资格与全角色共同 Base 上限 |
| 趋势螺旋按 20 会话形成 | `trend_spiral.calculate_trend_targets` 接收冻结会话、形成日、同序价格／成交额／观察掩码和纯规则 `rule(view, day)`。规则返回完整目标及形成事实，由入口生成逐日目标、实际形成日、回执和实施声明。 |
| 发布事件叠加 | `aer.release_overlay` + 具名 source rule；明确最少发布数、`age`、是否仅形成日检查新来源及风险上限类型 |

`release_overlay(age=None)` 明确表示原合同没有失效年龄，不能用极大天数近似。A201 的三条月度来源只在下一次形成/恢复时检查，使用 `minimum_releases=3, source_on_refresh=True`；日频发布验证和有限失效年龄仍为旧调用的默认行为。不能为复用接口悄悄改变源检查日。

趋势螺旋规则可调用 `trend_spiral.trend58_parent(view, day)`，依序取得 TREND58 目标、入选掩码、有效掩码和信号强度。重用原配权时调用 `trend_spiral.allocate_trend_weights(view, day, selected, score=None)`。省略评分时使用 63 会话年化波动率的倒数，自定义评分须在入选标的上有限且为正。历史冻结代码仍可导入原私有名称。年度资金账、同角色跨轮对账及完整计时可按任务 ID 查询。[独立服务和验收记录](trend-service-efficiency-20261203.md)

趋势进攻专项的拟议收益标准、首批五个方向和启动条件见[趋势进攻螺旋研究计划](trend-offensive-spiral-20261203.md)。

自第 86 轮起，按单边 25 bps、双年化至少 30%、回撤至多 30%、夏普至少 1.12 追踪[趋势进攻探索进度](trend-offensive-30-30.md)。

自第 89 轮起，按全市场无幸存动态 ETF 全集（R89–R93）及无幸存沪深 A 股/R96+ 沪深主板全集（R94+）、放开调仓频率、不限风险、严格无前视（U1–U15/U6/U7/C6=0）与 2015–2019 跨周期稳健性推进[趋势无前视激进进攻螺旋计划](trend-debiased-aggressive-30-spiral-20261208.md)；对应的 10× 机器墙钟提速方案与验收分别见[动态 ETF 10× 提速方案与验收](dynamic-etf-10x-wallclock-optimization-20261208.md)与[动态个股 8×–10× 提速方案与验收](dynamic-stock-10x-wallclock-optimization-20261209.md)（其中[§6 跨轮次墙钟演进总表（R89–R97）与跨资产池性能提前拦截规范](dynamic-stock-10x-wallclock-optimization-20261209.md#六跨轮次墙钟演进总表r89r97与跨资产池性能复用提前发现规范)汇总了各轮实测提速成果、复用边界及新增资产池前的四项性能预检）。

新增机制优先在所属模块写纯函数，复用实际相同的语义；新来源规则、不同运算顺序或不同控制保留具名实现。新增文件须纳入实际导入及源码身份，不能漏报依赖。当前只支持有限非负权重；不支持的 `policy_inputs` 仍拒绝，实际持仓/成交状态策略仍走原每账户新实例协议。

两个容易误用的边界：

- FIRE 历史研究的财报同日排序与当前修正后的排序不同。新研究默认 `report_ties='newest_fiscal'`；只有复现原件才能显式用 `frozen_pandas_order`，并带 `same-day fiscal tie` 限制。不能把复现旧顺序称为修复了历史科学问题。
- 换手带现金控制可以没有决策日。默认拒绝空决策；只有显式声明 `allow_empty_decisions=True`、完整日历目标全为零且保留观察回执时允许。无决策不是清仓指令，也不是缺数据的通行证。

`legacy_output` 保留原 targets、decisions、receipt、implementation 和必要 trace；解释及新身份放 bundle。多个角色可以使用 `role_implementation` 指定原合同各自的声明；显式 `None` 表示该角色没有声明，未映射角色沿用 bundle 的默认声明，未知角色拒绝。诊断的目标变化不是真实换手。FSTA trace 保留当前公式及父公式所需字段，不复制其他未使用候选的特征列；金融载荷仍须精确。

FSTA05-02 使用 `adapter.prepare_sector_turnover`、`preparation.sector_turnover` 和 `sector.turnover_stability`，并复用原 `membership_map` 的行业冲突检查。原计划、runner 和冻结目标均不要求或返回实施声明，缺席行为与旧接口一致；Root 对 19 条原保存账户路径完成独立 N。第一次接手、反馈后的五例比较、未完成门及可复核入口见[试接记录](../../reports/signal-adoption-20261101/terra-fsta05-02.md)和[后续集成记录](../../reports/signal-adoption-20261101/terra-five-followup.md)。本轮扩展了公共代码，不是核心冻结后的留出，也未安装生产。

FSTA 的 `ranked_monthly_result` 对缺失因子保留原规则：分位排名填 0.5，再按原子行业预算归一化；整组全缺失才回到该组 Base 权重。不能把部分缺失解释成全部回 Base 或清仓。

## Agent 必须执行的流程

1. 先按 lane 合同检索历史、准入来源、冻结假设/公式/Base/必要控制/时钟/费用/cohort。纯工程不创建研究 task。
2. 冻结有效输入和完整原计算依赖，核最终研究版本；相近文件名、早期草稿、控制和版本不充候选数。先固定金样、计时边界和停止条件，再看结果。
3. 使用公开入口。原函数、保存金样、decisions、实施声明逐项精确比较；不能只比 NAV 或只比 candidate。已有旧账户回执冲突、来源错误必须单列。
4. 新路径在只含冻结 src 和数据的新进程通过；禁止旧 provider 执行。不能只扫描 import 字符串。冻结源码升级后重启解释器；磁盘新 SHA 不证明内存函数已更新。
5. 按冻结范围核实际工作量、整轮耗时及同时总 RSS 预算；准备+公开信号路径、配对比值及含私有/helper/共享摊销的维护量继续披露。共享旧代码只计一次，新增候选不扩大原50成本分母，配置变短不等于维护量减半。
6. 代表账户沿用完整 N、原来源及载体检查；成功账本先核再复用，不为工程性能重算 NAV。适用正确性、来源、版本/恢复或资源硬门失败，停止受影响范围的新派发；实际入口/安装未验证不采用。优化比例未达不全局阻断其他合格路径。

公共入口会拒绝缺/错 SHA、漏报依赖、过期内存函数、环境不符、缺时钟/角色、输入突变及不支持能力。它是可信 Python 工程边界，不是运行恶意插件的沙箱。研究假设是否成立仍需要研究者判断。

上述金样比较适用于工程迁移。新机制没有旧 oracle 时，先做公式小例、因果与边界反例，再按 lane 合同完成真实 Base／控制、完整核验及经济复盘；迁移清单不算新研究。该历史节点的 FSTA 正式来源/入口迁到v39，首轮5个不同候选×8cohort已交付，见[接入报告](../../reports/signal-formal-integration-20261105/README.md)。参数、控制、cohort及重试不凑候选数。

历史工程接手发现的约束如下；冻结核心留出规则只约束当次留出实验，不能当作所有新机制永不扩展核心的要求：

- 对照原函数时，既检查有效数据结果，也检查它原来会拒绝的数据。FSTA 的历史行业冲突检查不能因新公式不直接消费行业面板而消失；沿用现有 `src` 检查，不能复制一份长期维护。
- “原合同不要求、原输出没有声明”与“合同要求但证据缺失”分别处理。前者须有原计划、runner、输出的证据；后者保持未通过。历史接口缺席不豁免新研究的实施要求。
- A/B 必须覆盖各自真实必要的原始准备；原流程自己读数据时，harness 不额外把 B 的所有输入先读一次。缓存中间帧只可用于标明边界的正确性比较；要测完整路径，先恢复原准备并对独立中间金样 exact。
- 验证采用新输出目录并指向原失败/上一版本，不能固定成“第 01/02/03 次”才可运行。最终测量版本预算不限制必要的正确性修复；诊断不能混进正式性能三对。
- 同一策略在不同 cohort 的规格绑定窗口、Base 与输入；保存结果还要标识对应 view。两个 cohort 不计成两个策略，两个来源相同的输入也不证明可以复用账户。
- 验证器自身也要保留实际源码，不能只在结束时记一个 SHA。保存账户 N 的入口现在自动保存验证器字节并核起止一致；原成功账本与完成验证是两件事，缺核验证据时只补核验阶段。
- 订单追溯先读原账户 manifest 的表名和列：AER 使用 `order_ledger` / 宽目标面板，FSTA 使用 `trade_ledger` / 长目标表。保留各自原 schema，不能猜统一列名。现金逐笔复核也遵从冻结引擎的运算顺序；例如原 ETF 是 `cash -= quantity * price + fee`，不能改成两次减法后用容差抹平差异。
- 新留出先固定完整清单，再冻结公共核心；私有文件内已有函数也核 AST 不变。接入失败不替换样本，不把原 55 个回归样本重新叫留出。本轮单 Root 自检不计独立冷启动接手。
- 冻结后检查必须调用 `composition_release.verify_frozen_core(冻结文件)`，同时核公共 SHA 和旧私有函数 AST。只核公共文件曾漏掉修改私有 helper 的行为，本轮保留失败、恢复原函数并重新验证受影响项。A201 的公共修复会使原冻结门拒绝当前 checkout，这是正确行为；原 9 项通过证据绑定修复前的冻结发布物，修复后版本只作回归。
- FIRE57-01 的原形成状态依赖真实股息事件，不能给 A 端空 actions。冻结原 raw checkpoint，并先与其保存中间帧精确核对；正式计时 A/B 都包含必要原始准备及 `stock_actions`。单纯重用中间帧的对照只证明注明边界的正确性。
- 不添加动态模块发现来省注册步骤；`test_signal_no_tools.py` 会拒绝动态脚本桥接。不同角色的真实父策略必须随候选一起核验，不能只验证主公式。

## 本轮可复核运行入口

本机解释器是 `D:/miniconda3/envs/backtesting/python.exe`。先绑定仓库 main 源码并核位置；复用解释器不等于采用本 checkout：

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

这组 `composition_*` 命令绑定此前冻结的公共核心。本次接手扩展核心后，`verify_core` 对当前 checkout 拒绝是预期行为；恢复原发布物复核原证据，不能覆盖旧冻结值。当前版本的新接手入口为：

| 验证 | 当前入口 |
| --- | --- |
| 冻结原件与单例对照 | `signal_adoption.py validate-CASE --contract CONTRACT --receipt RECEIPT --out NEW_DIR --prior PRIOR_RESULT`；CASE 为 fsta/trend/fire/emn/aer；FIRE 完整原始准备另给 `--raw-contract/--raw-receipt` |
| 原保存账户完整 N | `signal_adoption_accounts.py --contract CONTRACT --output NEW_DIR`；FIRE、EMN、AER 必须给原 `--snapshot-root`，缺参在创建输出前拒绝；原成功账本只读，零回放 |
| 当前源码对照、规格和发布物 | `signal_adoption_finalize.py validate\|release\|compare --manifest MANIFEST`；三项是依次执行的独立子命令，release 和 compare 之间运行恢复目录的 `composition_isolated.py` |
| 闭包成本与正式配对 | `signal_adoption_measure.py --manifest MANIFEST --out NEW_DIR`；`--trace` 测调用闭包，`--profile` 保存 cProfile；两项互斥且不判性能通过。均不带时才固定 AB/BA/AB；worker 拒绝覆盖已有输出 |

前轮 MANIFEST 为 NAS `signal-adoption-20261101/root/final-cases.json`，六个切片、五个原定义；输出必须位于 NAS `tests/signal-*` 的独立工程根内，合同/回执 SHA 不符拒绝。finalize 的旧 50 金样固定于此前证据，其余规格按所选清单从当前源码生成，再做隔离比较。新增研究必须冻结自己的定义与准入，不能直接套这份历史试验清单；这些入口也不是另一套研究账本。具体命令、发布物与未通过项见最新报告。

收敛轮另用 NAS `tests/signal-convergence-20261101`：`cases.json` 保持原 5 定义/6 切片；`holdout-cases.json` 仅含已接入 4 个；`holdout-selection.json` 才是完整 10 个分母；`verification-cases.json` 合并用于正确性回归。`final-code.json` 是本轮身份，不能改旧 `verify_core` 证书。旧 50 配对允许显式 `composition_benchmark.py --destination NEW_DIR --batch-inputs`；新代码成本调用 `composition_cost.main(destination=NEW_DIR, frozen_code=...)`，缺少新冻结身份时仍检查旧冻结核心。QA/成本由 `run.py`、正式计时由 `measure.ps1` 派发，命令与结果保留在各 `*-execution.json`；不重复运行已经成功的阶段。

定向边界测试：`test_signal_contracts.py`、`test_signal_no_tools.py`、`test_signal_preparation.py`、`test_composition_isolation.py`、`test_composition_batches.py`；计数归属反例为 `test_composition_cost.py`。原状态/实施回归为 `test_stateful_policy.py`、`test_fsta_monthly_implementation.py`。临时根须是新的独立 NAS 工程目录，禁默认本地 scratch。

匹配顺序、排除和不可复用由 `test_signal_matching.py` 约束；趋势公式的未来数据因果反例在 `test_signal_holdout_causality.py`。本轮增加 `test_signal_input_identity.py`、`test_signal_income_events.py`、`test_signal_whole_base_rotation.py`、`test_signal_release_clocks.py`、`test_signal_freeze_boundaries.py`，分别约束 buffer/旧指纹、支付/送转股和局部状态、逐日资格/全角色上限、形成时钟及冻结/输出根。定向反例与真实金样相互补充。

2026-11-05 补充：`test_signal_input_identity.py` 核三代身份兼容、JSON 类型和数值字节；`test_signal_preparation.py` 核报价列投影后的可见日、价格、重叠及主输入缺失拒绝；`test_signal_risk_windows.py` 核独立观察日历和列序。只读历史规格不重写输入哈希；升级源码后对未改金样重新运行隔离输出，不把旧版本通过回执重新标成新版本。

## 上一轮验证与历史引用

独立根为 `\\FNOS\backtesting_archive\quant_research\tests\signal-abstraction-20261102`。`cases.json` 包含此前 5 定义/6 切片、此前 4 项、本轮补全 6 项和新留出 10 项，共 25 定义/26 切片；旧 50 项单独保留。因此全量发布物为 75 定义/76 切片。维护量和性能继续按这五组分别计算，不合并分母。

实际合同路径由清单指定：原错误 seed 的 `inputs/` 留作失败证据；有效新合同在 `inputs-fixed/`，AER 角色/结构纠正后在 `inputs-corrected/`。不要凭文件夹名字选择“最新”。冻结 AER 家族可调用 `signal_family_inputs.freeze_aer_selection`，以明确 item/cohort/输入映射取原引用，原回执确定实际角色；该函数不是自动策略发现或研究准入。

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')+';'+(Join-Path (Get-Location) 'tests/engineering')
$taskRoot = '\\FNOS\backtesting_archive\quant_research\tests\signal-abstraction-20261102'
# 以下只读已完成结果，不重复运行成功金融阶段。
& $taskPython -B -c "import json,pathlib; p=pathlib.Path(r'$taskRoot'); print(json.loads((p/'acceptance-summary.json').read_bytes())['status'])"
```

需要新版本验证时另建独立 `tests/signal-*` 根，先冻结身份，再依次运行 `signal_adoption_finalize.py validate --manifest MANIFEST`、`release`、恢复目录的 `composition_isolated.py`、`compare`。`release` 不是生产安装。单项失败从其 `failure.json` 和 `prior` 追溯，只补受影响阶段；不得覆盖合同/回执或用当前源码验证旧证书。当前完整 N 仍复用此前 84 个唯一账户的适用证据，新接入信号对照不等于新账户完整 N。

只归档实际冻结源码、输入、账户、测量及验证证据，使用现有 `CentralStore.freeze_tree/restore_tree`，核 schema=1、逐文件 SHA 和 bytes。AGENTS、README、需求和普通开发记录仅由 Git 留史。清理须保留仍被引用的原件，并记录 D 盘 cleanup 映射。

## 2026-11-05 当前版本的接手

本轮工程证据根为 `\\FNOS\backtesting_archive\quant_research\tests\signal-readiness-20261105`。其中 `protocol.json` 和 `acceptance-summary.json` 仍按旧版口径得到 `P2_not_accepted`，不改原脚本/结果；当前有限采用按本文顶部的总需求与执行计划另行核实际接入证据，不能直接把工程入口当正式研究入口。原50成本分母不变；其余25定义参加正确性回归，六问题负载性能不外推其他负载。

`final-source-corrected/` 保存最终源码；`release/` 保存只含 src、规格和隔离程序的发布物及回读，`release/comparison.json` 对照原金样。只更新新发布物中的源码身份，旧输入指纹、公式、角色、cohort 和原金样不改。此前 `final-source/` 及其检查属于开发中版本，不改标成最终版；补充混合身份测试源码另存 `additional-verification-source/`。

完整命令与失败在 `*-command.json` 和对应日志。成本由 `run.py cost-b` 调用既有成本程序，先核旧 A 的实际源码再复用其追踪；`cost-final/owned/summary.json` 为最终口径。正式计时由 `benchmark.ps1` 直接启动 `signal_adoption_measure.py`，采样进程包含 Python 协调器及其子进程，不能额外包一层未计入的 Python。`acceptance.py` 从这些已绑定结果判门；退出码 1 表示未验收，不得改成手填通过。以上记录只供恢复和核对，不重复执行已成功阶段。
