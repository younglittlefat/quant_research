# FIRE、AER、趋势：同一公开研究入口

三条 lane 新研究的 Base 版本、预计首次计算、前两候选复用与结案耗时由公开入口记录。操作与字段见[墙钟归因与持续诊断](../../reports/research-clock-20261119/README.md)。

本页对应[开发需求](fire-aer-trend-research-readiness-20261111.md)。三条lane的公共入口及选定历史代表已通过工程验收；最新周期来源、正式批次绑定和首轮研究尚待完成，实际采用范围、最终提交与中央版本见该文§8。不能把本页或工程 fixture 当作新研究授权。

## 定义一次，按合同展开

三条 lane 都使用现有 `quant_research.cli research batch-*`，声明 schema 为 `signal_role_batch_v1`。`role_batch` 只把各 lane 的 provider 绑定到现有 `cohort_batch`、`ProviderCampaign`、runner 和研究账本，不另建任务、调度器或评价脚本。

| lane | provider_module | 机制及原评价 |
| --- | --- | --- |
| `trend_following` | `quant_research_signal_runtime.trend_provider` | `signals.trend`；`benchmark_trial_v1`，年度主评价 `annual_benchmark_v1` |
| `adaptive_etf_rotation` | `quant_research_signal_runtime.aer_provider` | `signals.aer`；`aer_descriptive_v1`，原事件块及功效 |
| `bank_fire_cashflow` | `quant_research_signal_runtime.fire_provider` | `signals.fire`；`fire_household_v1`，原家庭账户及资格 |

研究者填写一份声明，不编写 provider、派发、账户映射、恢复、评价或收尾脚本。新机制写在所属纯信号模块，组合现有 preparation 和算子；不得导入 tools，也不得把旧轮次脚本复制到 NAS/CAS 后执行。

声明的最外层字段是 `schema/output_root/account_cache/items`。`items` 以候选 item_id 为键，每项包含：

- `definition`：完整原 Experiment。必须逐 cohort 等于实际 candidate SignalSpec.definition，不能借用别的候选标签。
- `provider_module`、`provider_input`：上表模块及其输入。输入按 `cohorts[name]` 提供 `view={references,formats,limitations}`、`specifications={role:spec}` 及 lane 的 Base 配置。函数采用完整具名路径；身份由实际文件计算，不能手填 code_files 或 input_hashes。
- `evaluation_spec`：`schema=campaign_evaluation_spec_v1`、`evaluator` 和 lane 的原 `gate`。AER 的 criteria 必须等于生效合同，必需袖套资本可行性在账户前检查。
- `feasibility_ref`：已有来源/分类可行性卡的文件引用。
- 趋势另需 `pooled_evaluation={evaluator:annual_benchmark_v1,annual_cohorts:[cash_start_2020,…,cash_start_2026],continuous_cohort:continuous}`，这里省略号表示实际 JSON 必须列满七项。

可行性卡沿用原枚举，不创造 `historical_reconstruction` 等分类。历史补录只接受 `inherited/duplicate`；获批改变经济定义的重建可按继承旧机制登记，同时用显式定义绑定区分新旧CID，不因此声称旧NAV等价。来源为 `available/bounded_gap/unavailable/unknown`，版本资格为 `verified/conditional/unknown`；`proceed_historical`需要完整可用输入和已检查的真实事件数。入口在冻结任何provider之前检查所有卡，派发时再次核验同一规则。正式准备及验证必须经已提交的CLI入口；内联Python只用于构建输入、只读审计等辅助工作。

`scope.task_seconds`从中央任务原`started_at`计时，包含此前来源、等待和开发，不能当作“从这次batch开始”的余额。冻结前核对已用墙钟；如现行授权允许有界预算修订，另存声明并保留原失败、总时钟和理由，不修改冻结原件或新开任务重置时间。

`provider_input.scope` 是原有限范围，包含账户模型、资金、进程/内存、行数/会话/定义数上限、prepare_seconds、task_seconds、预算依据、停止规则和限制。2026-11-13 用户授权后，新声明的 `process_tree_rss_bytes` 可设为 `8589934592`（8 GiB）；仍最多两个账户进程，首次较大输入保持1进程并记录实际峰值。冻结、正式任务绑定、worker 预算和执行后检查使用同一声明值。旧清单继续执行原4 GiB预算，旧失败保留；通用账户入口默认预算未变。未知测量不填零。跨 cohort 工作进程复用的 ABBA 耗时比为 0.9804，未达到 0.80；该实验功能已移除，沿用每 cohort 独立准备和派发。最新输入准备及真实 Base 缺口见[2026-11-13记录](../../reports/three-lane-input-readiness-20261113/README.md)。

趋势输入还带原 `deployed_base` 和每 cohort 的 Base 账表引用；AER 带 `base_config/window`；FIRE 带 `snapshot_root/window/signal_roles`。具体字段由各 provider.freeze_declaration 校验。正式声明还需 execution_admission_ref，当前实测有限范围记录见需求进度8.7；它不能替代新来源与完整周期准入。真实可读的工程声明见本次需求文档证据索引中的 trend/public-fixture/input.json、AER provider-input.json、FIRE 冻结输入；它们是历史工程载荷，不能换个 run_id 就冒充最新研究输入。

## 周期、角色和资格

AER 默认要求所有 cohort 具有相同信号角色。只有附加历史对照存在有证据的来源缺口时，可在 `provider_input` 显式声明 `role_scope={mandatory:[...], supplemental:[...], absent:{cohort:{role:{reason,evidence_ref}}}}`。`mandatory` 必须包含 candidate、原活动门的主要控制及研究要求的其他必要控制；真实 Base 仍由公共入口逐 cohort 强制保留，不放入这两张列表。声明不改变候选、完整周期或原资格分母。

每个缺失附加角色须有非空原因及可核SHA的原证据，不能把必要控制移入 supplemental 来绕过比较。未声明的角色、未知 cohort、漏报缺失或为实际存在角色虚报缺失都会拒绝。公开 provider 根据各 cohort 的实际角色生成绑定，将范围和缺失证据写入冻结 packet；公共 roles manifest 保留同一声明，复盘必须列出缺失附加对照及其影响。没有该声明时保持原相同角色规则。

周期汇总沿用该冻结声明：先核 campaign、候选定义、评价规格、实际 cohort/provider 绑定、全部三情景角色与配对，再从跨年度一致性签名中排除已声明的附加角色。实际存在的附加角色，其资金、费用、延迟和执行身份必须逐情景与候选一致；全部实际账户仍需通过起账与日历核验。完整范围及缺源证据保留在签名中，必要控制和真实 Base 不可排除。无声明仍执行原角色完全一致规则；这一汇总处理不重算账户或改变资格。

这项表达能力不豁免必要资产参与、源就绪、整手资本或真实成交检查，也不把未执行的附加对照记作完成账户；改变条件未触发的处理口径仍需原研究定义的明确裁决。

本次 AER255 用户授权的零触发描述性比较，在 `items[id].provider_input.cohorts[name]` 加 `conditional_observations={"candidate":{"instrument":"510300.SH","authorization_ref":{"path":"授权原件路径","sha256":"原件SHA256","bytes":原件字节数}}}`。授权原件须为 `aer_conditional_observation_authorization_v1`，包含明确用户回答、原 task 的 `run_id`、精确 `cells` 和 `original_frozen_plan_ref`；当前仅涵盖 AER255-02/cash_start_2022、AER255-04/cash_start_2020。provider 绑定原 CID、SignalSpec、金融模块代码、真实 Base 和源，不修改 `required_instruments/new_trade` 或原公式。

实际政策 receipt 必须覆盖完整 formation 日历，首个 ready 日等于 `signal_start`，此后持续 source/risk ready 且原始权益配置始终为零。缺源、正 raw 被风险上限压零、整手不足、意外权益订单/持仓或缺必要核心均拒绝。账户保存、回读、审计和交付重验照常执行；`descriptive_condition_not_activated` 保留权益 `passed=false`、原参与要求未观察及全部原资格限制，即使开发门通过也不开放 `full_candidate_replay_allowed/deployment`。它不是 `historical_supplement` 或附加旧控制缺席声明。新旧 provider 身份分别沿各自原 batch.json 恢复，不将已完成账户强配新 plan 或重跑。

### 原生生成真实 Base（2026-11-13 开发）

本次实现和验收进度见[原生 Base 报告](../../reports/three-lane-native-base-20261113/README.md)。下表说明入口，不表示全部来源和最新账户已经准入。候选仍按上面的 SignalSpec/角色声明；不要复制这些 Base 生成器到轮次脚本。

趋势研究若需从已冻结的部署引擎与逐日行情重新生成基准扫描，用 `tools/trend_native_runtime.py --runtime <runtime.json> --workers <n>`。新冻结的来源会检查扫描实现、行情和配置，在兼容引擎上自动选用加速路径。走独立服务重放该部署版本时，登记的策略共用内存回调，每个账户按自身资金和持仓下单。普通 `trend_deployed_base_v1` 声明继续由下表的原生 provider 处理。工程实例、已登记策略和验签命令见[独立服务操作入口](../../ops/backtest_service/README.md)。

| lane | 具名计算与来源边界 | 公共 provider 的声明 |
| --- | --- | --- |
| 趋势 | `signals.trend_components` 生成三个现行组件的状态信号，`trend_deployed` 处理打分、配权与风险，`trend_orders` 处理订单；`runtime.trend_deployed` 负责报价投影及当前账户状态桥接 | `deployed_base={schema:trend_deployed_base_v1,manifest_ref:REF}`；manifest 绑定当前配置、20只固定顺序池、实现验证及每个 cohort 的来源。原生方式的 `base_accounts` 为空；保留旧保存账表方式供历史恢复 |
| FIRE | `signals.fire_deployed.i9a3_targets` 实现 I9A3；`runtime.fire_deployed` 留存8张源表、验证并生成每日目标 | 每个 cohort 可加 `deployed_base={source_ref:REF,validation_ref:REF}`。同一声明在一次 freeze 内只生成一份完整流，再供各 cohort 使用；账户仍由现有 FIRE 引擎负责 |
| AER | `signals.aer_deployed.compute_decision` 运行真实每日模型；`aer_deployed_components` 保留该模型的实际运算；`runtime.aer_deployed` 留存25路来源并按物理前缀生成 | 先用 `runtime.aer_deployed.freeze_base` 生成一份已完整校验的 `base-manifest.json`，每个 cohort 用 `native_base_ref` 引用；`base_config` 继续声明执行 Snapshot、载体和会话来源。不同候选不要重新生成相同 Base 流 |

趋势的组件信号可以复用报价输入，但最终目标和订单必须读取**本账户**持仓、现金与成交状态。独立年度、成本和延迟不能复用其他账户的决策或按比例缩放净值。FIRE 的部署目标有月度状态和逐日延续，源计算从原2015起点开始，起账日期只决定账户边界。AER 每日拟合/标签成熟/递归 shadow 使用当日前缀；不能用一次全史拟合替代逐前缀模型。

用户本次批准的 C889 扩展仅适用于真实 AER Base：588000 上市前保留有类型空历史；2020-01-02至01-14原模型未成熟的九日保持 `NO_NEW_INSTRUCTION`，空账户继续现金，不生成预测或目标。该路径要求原政策引用及200日成功、9日失败的严格核对。它不改变新候选的数据要求、旧失败、历史暴露或晋级资格。`finite_c889_representation` 旧五 CID 分支保持原义；新流不能冒充旧保存账户证书。

三条路径都保留来源版本、源码、配置和验证引用。纯计算不读DB或旧工程；旧代码只用于 Git 内的工程对照程序。完整流或账户尚未生成时不能只凭一个通过日期登记完成。生成中断沿同一来源、日期清单和源码身份续跑；修改来源或公式后需新冻结版本，不能覆盖已冻结原件。

AER原生声明须省略`view.references.base`及其format，由provider从`native_base_ref`自动派生并共享；显式提供唯一且完整的`base_config.execution_codes`。不要同时给`account_schema`或`finite_c889_representation`。执行Snapshot仍须有真实`execution_marks`和`capacity_amounts`，新Base不豁免缺价、缺载体、成交容量或信息时点核验。`native_base_ref`是Base生成证据，不是最新执行市场准入证书。

先按 lane 研究合同完成历史检索、来源准入、task/continue、周期计划、定义和可行性卡。FIRE79 必须 continue 原任务及原时钟；本次工程没有继续它的经济回测。

新研究列满 2020–2026 各独立年度、连续账户和原合同其他日期组合。每个年度以合同资金空仓起账。2026 截止日应为冻结时可验证的最新官方交易日。旧Source85保存账户截至2026-09-30；本轮原生路径另验证了20只实际Base池至11月13日的2026/连续六账户。该验证不覆盖94只候选池的最新来源，也不自动修订中央合同；候选所需完整市场仍按实际范围准入。

每个 cohort 的角色需包括 candidate、真实 Base、全部 mandate benchmarks 及必要 controls。配置中的 `base` 自动映射到 mandate.target；普通控制加 `control:` 前缀。FIRE 普通角色必须包含 normal/cost/delay/withdrawal/withdrawal_cost，反向控制按原合同只取 normal，缺项拒绝。

正式趋势批强制：绝对目标权重差严格大于 0.05，整年合计至少 12 次，最近直接父策略为 `control:direct_parent`，无此控制时采用已批准的 `control:parent7`。不足不运行账户。年度收益、波动及 Sharpe 差按有效交易日加权；统计块不跨独立年度，功效只用年度内部完整块，弃尾日期留在证据中。逐年及最差年度回撤单列，连续账户独立检查回撤和 ES。单年功效不足不会再次变成年度合并判定的逐年否决；PIT、容量、确认等原资格限制保留。

## 同一组命令

在实际 checkout 设置 PYTHONPATH 为该目录的 src，启动解释器前设置生效版本记录的 PYTHONHASHSEED 和数值线程配置，不跨 lane 统一。当前 AER/FIRE 为种子 20261020、四项数值线程为1；趋势为种子0、四项线程环境变量未设置。以实时中央版本为准，不能在进程启动后补设种子。下面 `$run`、`$lane`、`$root` 指已准备的任务、lane 及该任务 NAS 研究根。输入文件首次创建后不覆盖；修复另存并保留原失败。

```powershell
python -m quant_research_signal_runtime.batch_inputs input --action batch-freeze --output "$root/freeze-command.json" "run_id=$run" "input_ref=@$root/declaration.json" "destination=$root/frozen"
python -m quant_research.cli research batch-freeze --lane $lane --input "$root/freeze-command.json"
```

冻结要求可执行源码已提交。随后使用 `batch-representative-template` 生成真实 Base 请求、七步验证输入及具体 revise 输入，经 `batch-validate` 和原准入流程处理，不手写准入通过标记。任务 validation、定义绑定和原流程义务照常执行。代表金样必须同来源、周期、资金及情景，不能用相近收益代替。

```powershell
python -m quant_research_signal_runtime.batch_inputs input --action batch-run --output "$root/dry-run.json" "plan_ref=@$root/frozen/batch.json" 'dry_run=true'
python -m quant_research.cli research batch-run --lane $lane --input "$root/dry-run.json"
python -m quant_research_signal_runtime.batch_inputs input --action batch-run --output "$root/run.json" "plan_ref=@$root/frozen/batch.json"
python -m quant_research.cli research batch-run --lane $lane --input "$root/run.json"
python -m quant_research_signal_runtime.batch_inputs input --action batch-collect --output "$root/collect.json" "run_id=$run" "output=$root/collected.json"
python -m quant_research.cli research batch-collect --lane $lane --input "$root/collect.json"
```

实际按候选推进可在 run/collect 输入加 `item_ids` JSON 数组。每个已回测候选及时做经济复盘，不等整轮机器工作结束才写解释。`batch-review-template` 从已登记结果和 collected 引用生成草稿，研究者填写原 ANALYSIS_FIELDS 后通过 `batch-review`；框架不会替研究者生成经济结论。趋势 collected 另有 annual_evidence，复盘草稿引用年度主证据。最后 task-progress 必须确认原交付完整，再走原 closeout 和 archive-readback。

## 选定历史策略的缺格补录

用户明确批准改变不可执行的旧定义时，须用新的经济 CID，保留原定义、失败与历史成绩。已有 `historical_definition_bindings_v1` 同时支持有原件的旧代理重建，以及原生父策略的显式 `authorized_executable_reconstruction` 关系：后者必须绑定完整原 Experiment、原 inventory 哈希、用户授权原文、语义差异及 `original_nav_equivalence=false`。原 item_id 可保留作追溯标签，CID 由 `continuity.delivery.candidate_identity` 的金融语义字段计算，不能用 `Experiment.design_hash` 代替。登记发生在经济比较前，不修改原 CID、原账表或失败，不把新结果描述成原定义缺格已补齐。

银行排序重建可复用 `fire_inputs.retain_bank_daily/freeze_bank_selection_inputs` 的来源留存和现有声明入口；`signals.fire.bank_selection_features` 只计算已注入数据。`dividend_momentum_banks`、`announced_dividend_banks` 使用真实 Base 的银行预算，保持非银行及现金目标，账户仍由原 FIRE 引擎执行。配股等另需决策的公司事件不能被普通分红标准化成功所掩盖，须按实际目标/持仓核验。

用户授权的旧策略补录使用独立 `historical_supplement` task，冻结选定原 CID 清单与原周期；旧研究任务和已退役项目不因此恢复。公开声明仍使用原 item_id，入口经 `supplement_admission` 对照完整原 Experiment，并将其解析为清单中的经济身份。

历史批次允许只提供可执行候选及其缺失 cohort；任务完整清单与八周期分母保持。`batch-collect` 明列 `unexecuted_cohorts`，只对本任务已注册比较生成复盘草稿。已有旧完成证据仍在原中央任务中，不能把未在本任务执行的格标成新完成。普通新研究继续要求完整周期；历史补录使用原评价声明，不能借历史 scope 修改公式或降低原门槛。`campaign_v1` 的统一角色名经显式映射进入原评价函数，数值计算不改。

AER 旧账表如存在计算列与序列化列不同，可在 cohort 显式提供 `account_schema`，其 `schema=aer_saved_account_schema_v1`，另含 `base_targets_ref/base_receipt_ref/execution_marks_ref/capacity_amounts_ref`。四件原件必须覆盖当前窗口；市场两表必须属于 Base 的原 Snapshot。额外载体必须被原账表证明始终精确为零，原计算列和规则不扩容。仅独立空仓起账、完整执行源首次有效报价前、历史目标始终严格零的缺价前缀允许按旧账户语义保留；报告继续列出缺价和缺键，不生成价格或交易。该选项不适用于修复真实持仓缺价，也不改变纯信号风险输入的可行性要求。

迁移旧来源时，先让每个实际 cohort 的 Base、候选和控制经过公开 `execution.prepare` 的无账户验证，再冻结用于真实代表及批量派发的最终提交。只验证纯公式或 `freeze_declaration` 无法覆盖执行会话、源预检与账户序列化。最终仍需实际代表账户全表精确比较；无账户检查不计为回测结果。

2026-11-12 首次选定八策略的实际记录见[补录与压力实测](../../reports/selected-history-backfill-20261112/README.md)。它不替代最新截止日来源准入，也不将历史结果升级为正式策略替代资格。

该批已完成 22 个新增金融比较及全部经济复盘，合并原有 38 格为 60/64；三格 AER 2020 来源不足、一格原 AER253/2023 实现失败保留。三个有限补录任务按 task-retire 保存证据并结束，不冒充全周期 ready。统一入口实际产生 398 个新唯一账户并核验复用 46 次，零派发续跑通过；这些是复用证据，不是同负载提速百分比。

实际 AER254 continuous 峰值为 4,323,135,488 字节，超过冻结 4 GiB，原命令资源检查失败保留。账户在该末尾检查前已经完成并登记，后续 collect/review 只完成经济证据，不消除资源失败。后续采用必须同时读金融结果及资源 observation/task-review，不能用已登记或零派发续跑冒充内存达标。2026-11-13起新输入可按上述8 GiB授权冻结预算，不再为通过旧4 GiB线先做额外瘦身；新输入的实际资源仍须测量。FIRE 的冻结目标流裁剪速度不代表原始基本面信号的重新计算速度。

## 中断时

用原 run_id、原 period_plan 和原 batch.json 再运行同一 batch-run。已成功账户先核完整 manifest/账表再复用；评价/登记后的中断补登记，collect/review 重试复用原结果。输出路径不能自行更换成新任务，不能重置 FIRE79 原时钟。身份、源码或来源变更拒绝混用；真正执行恢复沿原 recovery_ref，不覆写被冻结的请求。

缺来源、候选定义不覆盖周期、预算超限或资格失败都保留真实原因。工程正确、历史研究完成、科学替代资格和正式采用分别报告；普通文档在 Git 留史，不另做 NAS 文档归档。
