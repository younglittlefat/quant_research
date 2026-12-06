# 研究效率记录与复用操作

趋势、FIRE、AER、红利的新回测使用[四线日常研究入口](../ops/backtest_service/README.md#四线日常研究)。`research run` 提交冻结的 Rust 订单计划，返回运行 ID。历史查询沿原中央交付或旧实例签名读回。

## 全周期覆盖与历史补证

新研究及获授权历史补证遵守[全 lane 周期规则](research-period-coverage.md)。中央 mandate 绑定 `period_coverage_policy` 后，新 task 收益前用 `research task-period-plan --lane LANE --input plan-ref.json` 冻结官方日历、实际 cutoff、来源、阶段及历史清单。`task-progress` 的 `period_coverage_ready` 另检全期连续和每年独立现金账户，年度切片不能充独立起账。普通新研究仍五候选/全复盘；`task --scope historical_supplement` 只用于授权的旧策略补证，不领取新轮号且必须覆盖全清单。旧任务继续其原合同，缺口不算完成，详见规范。

旧清单仅有 `legacy_provenance_instance` 时，恢复原定义后使用 `research task-definition-bindings --lane LANE --input binding-ref.json` 追加关联；输入为 `{"binding_ref":{"path":"…","sha256":"…"}}`。绑定文件 schema 为 `historical_definition_bindings_v1`，指定 lane、原 `period_plan_ref` 及 bindings：每项含 `inventory_candidate_id`、原条目规范哈希 `inventory_entry_sha256`、`original_run_id`、`original_item_id`、完整 `experiment`、`recovery_evidence_refs` 和 `reason`。原条目来源与恢复证据均须逐哈希核验。只允许在对应资金比较、campaign或本任务trial登记前追加；原清单、周期分母和时钟保持。重复、冲突和原生实验重绑被拒绝。该关联仅解决旧来源身份与执行实验身份的对应，不证明定义语义、来源、原生执行或科学资格已通过。

## Round11的比较与参与声明

按[公共研究skill](../.agents/skills/continuous-lane-research/SKILL.md)执行。历史发现收益依赖少数股票时，有经济依据的新配置规则可以成为改进候选；只删除事后赢家重算属于诊断，不计新候选。复盘明确判断变化，保护两个独立探索名额。

新provider可在以下声明中增加 `version: 2` 与 `participation: {代码: "holding"或"new_trade"}`，模式必须覆盖全部必要资产并在收益前冻结。持有型无需制造新买单，但新规则目标退出后的残仓及仅预热持仓不能通过；轮动/新增交易仍要实际发生。旧声明/回执按旧语义核验。

公共economic-review的 `account_summary` 绑定真实账户和日历，分别提供全期、新规则执行期及候选相对参照差异。均值分母包括零持仓日；新规则期不重置起账。费用、税款和提款按原生引擎分列，缺失分类保持未知；读账解释不能取代原科学门槛。先冻结组合价值或信号增量主张，再使用摘要解释混淆，只有能改变决定时补必要控制。

AER抽点定向反例已证实：检查点间进入退出及延迟跨边界会被旧定义漏掉。新任务仅在收益前修订中央 `criteria.activity_definition="event_blocks_v2"` 并冻结新评价器时采用：逐会话实质目标变化超过原阈值、变化后仍有实质主动配置，按固定原点20会话区块最多计1次，接受事件起点至少间隔20会话；有效成交按原信号形成日关联，允许已冻结延迟跨区块。日常小幅缩放不累计成事件，目标变化但未成交不计有效干预。12次、原活动阈值、80%功效和1pp效应不变，区块计数不等于独立功效。旧无声明合同继续 `checkpoints_v1`，不得改写旧计数或资格。

## 新任务检查与接续

公共要求见[研究skill](../.agents/skills/continuous-lane-research/SKILL.md)；开发及实机结果见[Round10](research-efficiency-round10-requirements.md)。新task的history_ref含`previous_completed_task`，从中心上轮任务取得trial及campaign交付/复盘原件引用；接手仍需精确检索相关更早历史，索引不证明全历史覆盖或新颖性。已有字段记录失败边界、采用/不沿用理由、强参照与最小下一步，不增加知识库。

新私有provider在冻结代码返回的details中声明：

```python
details['implementation'] = {
    'signal_start': 'YYYY-MM-DD',  # 新规则首次信号日期，排除共同Base预热
    'required_instruments': [],   # 只列假设必须实际实现的载体；原计划解释空列表
}
```

`decisions`仍是账户引擎实际使用的信号形成日历，不能用60日元数据掩盖每日目标。候选资产/频率从中央合同核验，真实Base例外只适用其角色。新检查回执绑定目标、形成原件、合同及日历，并进入账户身份；旧账户身份不覆盖。第一普通账户保存后检查新规则期必需持仓，缺实现则原账户保留、必须经济复盘、不能充五项，补修复或不同方向。其他条件未触发不一律失败，低功效或负收益也不取消完整比较义务。原生ETF/股票/FSTA账表保持原格式。

75%股票等历史设计不是永久约束；候选不必长得像Base。每项在原选题卡写目标关联、简单强对照和证伪条件，在原review写当前判断、未排除解释和能改变决策的最小检查。已有数据补机制证据与取得正式资格分别说明；旧控制已曝光，不改名为新候选或样本外。

## 共同任务入口

首次接入空账本时，依次区分合同合法、目标表可读、真实Base执行preflight、代表账户七步归档回读。既有`tools/research/round5-onboarding/prepare.py::check_base_readiness`只读检查这些结果；缺回执就不能标ready/init。已有未完成任务核对后修订并continue，不重建历史或时钟。代表账户不抵扣5个研究候选。

用户给lane和目标，agent按公共skill使用以下入口。它们保存操作上下文，不修改中心经济状态、预算、生产信号或历史失败。普通 `run`、direction/plan/claim及经济worker不接受省略上下文来跳过检查。

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
python -m quant_research.cli research task --lane adaptive_etf_rotation --goal "寻找有证据替代Base的策略"
python -m quant_research.cli research continue --lane adaptive_etf_rotation
python -m quant_research.cli research task-stage --lane adaptive_etf_rotation --phase history_reading
python -m quant_research.cli research task-stage --lane adaptive_etf_rotation --span-id 返回的编号
```

在实际仓库/worktree根目录执行，Python可以复用已有虚拟环境，但源码必须来自该工作区。入口先核对实际导入目录；错用editable安装的另一checkout会在任务/经济写入前拒绝，报出预期与实际目录。只读handoff/status仍可诊断。无源码的工程fixture产物目录不受checkout限制；冻结经济provider依旧由原SHA/依赖映射核验，不要求改成当前代码。

历史诊断用 `task --scope historical_diagnostic`，不会因此获得新经济试验资格。跨worktree恢复可在 `continue` 带原 `--run-id`，程序从中心恢复上下文；原日志缺失仍标未知，不新造开始时间。命令前的环境/工作区设置时间单列，无法还原的不估算。

一轮任务在登记经济工作前，用现有`task`或`continue --input scope.json`传`{"round_scope":"本轮问题、筛选范围、交付和结束条件"}`。由agent读取历史后确定，用户无须写操作提示。所有注册lane的新研究默认至少5个不同候选完整比较、所有已回测候选经济复盘100%；round_scope不能降低这个下限，它也不是最多尝试次数。修改范围在报告解释，中心保留原版本；scope、目标和结果不能替代正式trial预注册。

同一未完成任务用continue；已结案后的新一轮用task。旧方向next_action及重开门槛保留其适用范围，不能覆盖新用户的全lane目标。新轮仍须处理当前pending、核查相关历史并解释筛选与结束依据。正式运行使用登记后的trial与公共claim/preflight，plan_hash属于含登记元数据的正式trial，不与原输入JSON直接比较。

新研究task返回中心分配的`round_key`及`round_number`。本轮所有新候选的Experiment.round_number、trial和campaign均沿用它；候选ID单独区分。continue和重试不领取新号，handoff.next_round是下一个新task的号码，工程Round9也不是lane研究轮号。旧活动任务保持原冻结编号，历史编号补正只追加有原件支持的映射与上界，不改旧账户/曝光/计数。

选题按[公共skill第3步](../.agents/skills/continuous-lane-research/SKILL.md)执行：在round_scope写默认“2个已有改进＋2个独立探索＋1个灵活候选”，收益前说明必要调整。沿用已有卡和hypothesis/historical_delta/falsifier说明经济来源、历史差异和如何证伪；Base是比较对象，不要求独立探索从Base改出来。真实Base比较之外，只补足回答关键问题的父策略、历史领先项或机制对照，并披露资金闲置/资产池/风险暴露差异。语义质量由研究者读原件判断，字段齐全不是质量证书；不增设评分、审批或台账。完整负结果可交付，预筛不计入五候选，全部已回测候选仍须复盘。

新正式方案和报告放session返回的`reports/<run_id>/`，产物放artifacts/NAS；不要逐步骤新建docs。当前长期规则才修改docs。单agent完成自己任务的归档、回读与授权报告整合；有子任务时子agent归档、父任务引用其回执整合，二者都不依赖创建额外任务。

程序接口 `continuity.session.session_scope(ledger)` 绑定根任务，并向现有子进程传递环境上下文。ResearchTiming与RunStore自动登记日志位置；根任务汇总读取这些明确关联，不按编号后缀猜父子。读取旧日志可用 `summarize(paths, task_links={child: {'run_id': root, 'lane': lane}})`，原始文件不改。首份目标证据与首份收益证据分列；完整比较账户及审计齐全才记录returns。结果、runner、复盘按同一candidate/comparison身份只计一次；未知身份不按名称后缀猜测。账户和思路无事件时显示未知。

完整代表验证由 `continuity.representative.validate_delivery(prepare, root=..., reference_root=..., reference_account=..., cost=..., delay=..., store=CentralStore(), bindings=...)` 生成：prepare调用已有准入入口；对一个真实账户执行回放、审计、所有账表精确比较、报告和NAS恢复。账户编号列只在核验两个实际编号后映射，资金列不忽略。回执绑定实现、原输入/依赖引用、交易模型和资金，改变后须重新验证；只发生归档故障时复用账户。调用者从现有同类案例选代表，不能为生成回执绕过经济门槛。

以下动作使用 `research ACTION --lane LANE --input 文件.json`。文件由agent根据实际产物生成；用户无须填写。引用统一为程序生成的 `{path, sha256}`。

| ACTION | JSON内容 |
|---|---|
| task-validation | `ref`：上述代表回执引用 |
| task-review | `trigger`：程序返回编号；`reason`、`gap`、`alternative`：继续理由、缺口、替代路径 |
| task-delivery | `item_id`、`classification`、`status`（completed/blocked）、`result_ref`；正式试验带`trial_id`；campaign或多attempt用`comparison_id`定位，经济复盘完成后增加`economic_review_ref` |
| economic-review | 单次试验用`trial_id`，campaign或多attempt用登记返回的`comparison_id`；另传人读`report_ref`、六项`analysis`、详细分析的`evidence_refs`和`output`；重读账户核对指标，返回供task-delivery使用的ref，不重新执行策略 |
| task-evidence | `evidence_kind`（targets/returns）、`evidence_refs`；原生prepare/runner已有自动事件，孤立诊断用这个入口绑定证据 |
| target-check | AER同坐标目标表引用 `base`、`target`；收尾再传 `expected` 核对同一回执结构 |
| closeout | `conclusion`、`evidence_refs`，可追加明确 `log_paths`、`report_dirs`（workspace内reports任务子目录）和`document_metadata` |

结案检查本轮新trial是否都有交付，并自动合入delivery结果引用、本任务报告目录的Markdown。Git工作区只检查本任务起点后变动的docs；归档不会扫描或搬动整个仓库。新增／修改docs须在`document_metadata`按仓库相对路径说明`purpose`、`status`（current/proposal/historical/unknown）和`retention_reason`，或将单轮文件归位reports。标题从一级标题读取，用途缺省为标题；报告状态默认历史，不推断科学资格。其他已有Markdown引用也进入文档登记，未知状态保留unknown。

`research task-progress --lane LANE`无需input，显示N（全部必要比较完成的不同候选）、M（本轮已产生候选账户）、R（已复盘候选）及逐项缺口。新普通研究只在N≥5、M>0、R=M、所有计划已绑定且归档回读成功后完成；0/0不算100%，有6个回测只复盘5个不通过。相同候选全部预登记cohort都须完成；改名、相同实现、控制、压力与重试不加数。原资格失败不等于没有回测结果；数据/账户非法不能计入完整比较。旧完成回执仍按原版本读取。

用户明确要求额外参考集时，mandate的`reference_matrix_ref`绑定冻结计划：策略身份/定义引用、全部cohort交易日、资金、必要情景及每格预先准备的account_id。结果沿用`task-delivery`，`item_id`以`reference-matrix:`开头，`result_ref`指向`reference_matrix_result_v1`结果，绑定计划SHA及逐格manifest/复盘引用；同一策略可用一份分格复盘JSON，不复制账户identity全文。公共`reference_delivery.py`核验实际账户日历、审计、账表哈希/结构、收益指标、六项经济解释、人读报告及NAS回读；`research_ready`、`reference_matrix_ready`与整体`ready`分别显示，closeout复用同一检查。参考集不进入N或效率机制数。Round6旧cohort引用在正式矩阵补齐前继续阻止整体结案，不因旧格式被忽略；普通无额外参考集任务无需新增流程。

策略定义JSON须包含`strategy_id`及原目标表`targets_ref`；目标随cohort变化时使用`targets_by_cohort`逐项引用。检查实际目标内容与账户identity、持久化`frozen_targets`是否一致，名称或不同JSON哈希不能增加策略数。FIRE已有Round6额外范围还核对原26个cohort、6种情景和部署/国债/历史10策略角色；计划的`calendar_ref`与`calendar_source_ref`分别引用原`market.json`和snapshot manifest，账户来源须与其一致。更新计划不能自行缩减原交付范围。

六项`analysis`字段为`hypothesis`、`pnl_drivers`、`risk_and_regimes`、`cost_and_exposure`、`controls_and_qualification`、`decision`，均由研究者根据真实证据写解释。`report_ref`指向候选review.md；`evidence_refs`引用现有AER/trend/FSTA归因或适用现金流分析，不复制其大文件。工具绑定原生账户指标、cohort和报告身份，机器校验不能替代人读内容审查。补复盘可用新item_id关联原trial，保留原交付，不改写旧报告。

新 `task` 从中心最近的同 lane 已结案研究查找长期参考。原结案/冻结结果完整、计划 SHA 与经济口径一致，自动添加一个带原任务回执的继承参考交付；返回的 `reference_inheritance` 说明是否接续及未接续原因。继承不带入旧候选数量，当前任务仍须 N≥5、R=M；计划/本金/执行/对照变化不能冒充同一参考，真实缺失或损坏仍由当前 `task-progress`/closeout 阻止。没有参考矩阵的 lane 无额外要求。

closeout 证据按每个声明的本地路径验哈希，再按 SHA 合并归档登记，使用批量目录查询并重新核验 NAS 字节。去重只限一次操作；回执 `evidence_archive` 保留声明数量、路径数、唯一对象数及缺失本地路径的恢复数，`storage_measurements` 保留连接和耗时。阶段/数量写 stderr，不污染 stdout 的 JSON；失败仍按原幂等流程修复，不重新开始任务。

首个候选产生完整比较后，先完成它的六项经济复盘，再继续其余候选；此时对照冻结公式、实际目标/订单、直接父策略，核对术语、阈值与作用层级，区分交易费、税款及毛/净损益。贡献排名只含实际策略资产，全为负差就写负差最小，不把未持有资产零值当改善。后续候选逐一复盘；不从首份直接复制经济结论。此顺序沿用已有报告与记录，不要求新审批人或新表单；自然语言因果仍由研究者负责，不能将字段齐全当成内容已验证。

来源可行性卡 `effective_events` 的数量必须附带明确研究事件单位。仅有来源可用日/形成网格时在 `coverage` 说明，事件数保持未知，先沿用 `bounded_probe` 补查；正式 campaign 仍须达到原 `proceed_historical` 门槛，不冒充有效干预或功效。旧冻结字段存在歧义时另存解释及真实评价回执，不覆写历史或为改术语重跑账户。

标准campaign直接登记原计划与原生账户，不重复创建正式trial；程序从中央`mandate.target`准备真实Base，只有目标、账户条件等完全一致才复用控制组，否则补Base自己的匹配账户。正式trial的新token重试使用独立目录，沿用原比较身份与候选计数；每个有账户的attempt仍须复盘。显式`repair_of`只有经济定义、cohort、Base、执行和控制不变才可补齐原比较，其他预登记cohort仍各自完成。归档恢复保持原路径/SHA，只在原worktree已退休时按已冻结证据投影；原目录存在但账表损坏时报告缺口。

FSTA的`research_base`表示有原件支持的历史研究比较对象，不等于已部署或研究冠军。该lane接入与原生14角色边界见[接入报告](../reports/research-efficiency-round5-fsta-onboarding/README.md)。空账本不得把历史控制组擅自升级成Base。

正式持续执行自动在首个账户前登记comparison清单；自定义已冻结driver用`session.register_comparison(ledger, trial_id=..., account_root=..., accounts={role: {account_id, identity}}, candidate_role=...)`。AER新描述性协议在trial冻结`comparison_protocol: descriptive_comparison_v1`，并将实际`aer_development_evaluation.py`、`aer_a12_decomposition.py`、`closeout.py`源码引用加入data_refs；调用时才加协议会被拒绝。新协议交付普通/成本/延迟账户，原4项普通/成本功效及12次门槛不变。预检失败先修复登记问题，不接着执行不存在的trial。

新产物：本轮README汇总进度和比较表；候选报告放`reports/<run_id>/candidates/<candidate_id>/`，已有冻结plan/result直接引用，回执放`receipts/`；一次性代码放`tools/research/<run_id>/`。操作性数据/回读放`artifacts/research-sessions/<run_id>/`对应子目录，正式账户沿用`artifacts/continuous-research/<lane>/runs/...`。只创建实际需要的文件，不强制导出多份plan/result/CSV。

统一result和耗时摘要只冻结一次同内容目录并恢复核对；失败重试复用归档与账户。任务结束事件单独归档，不重写冻结证据；最终回执的`task_status/final_timing/final_clock`关联实际结束，原结案前摘要仍保留。最终回执在写入最终clock和publication版本后，其自身SHA也登记NAS/MySQL并回读，再保存completed session。旧遗漏只有在原字节或同SHA Git原件存在时才能补存；不重造回执。NAS文件及MySQL记录回读后才能结案。结案后有新结果应开启关联新任务。可选日志或CPU失败显示缺失，不掩盖原研究错误。

`storage search --lane LANE --run RUN_ID --query "主题" --out 路径`将完整查询保存到文件，控制台返回SHA引用；不带out保持原返回。`research run`只回紧凑handoff与本次outcome，完整历史保留在中心。

`storage search --lane LANE --run RUN_ID --query "主题"`返回现有历史结果及任务文档条目，包含路径／SHA、用途、原任务、记录版本和覆盖截断。搜索覆盖最多500份匹配的现有结案记录版本；未登记旧文档与Markdown全文不在此查询范围。本地全文用`rg -n "主题" docs reports`补查。`storage object --sha256 SHA`核验并取得NAS原文，工作区撤销后也可读取；文档的current是登记时快照，当前规范仍读Git和适用中心合同。

实际勘误或补验报告可在其`document_metadata`条目中明确填写`related_run_ids`，用途说明与原任务的关系。按旧run查询时会同时找到原报告和关联报告，并各自保留真实run_id、哈希及版本。关联不是自动覆盖或晋级；只在有实际证据时填写，不按日期推断替代关系。

已知经济模块由provider `dependency_modules` 映射到声明引用。`dependency_mode: frozen`在现有独立worker中恢复指定字节，准备后核对实际模块；公共runner/storage仍为本次版本。非已知的Python依赖必须明确映射，不能靠旧文件哈希推断导入成功。不支持在并发线程中替换模块，也不加载任意第三方包版本。

`CentralStore.measurements` 分列建连次数/时间、目录查询次数/时间、文件暂存及恢复复制/哈希时间。目录查询统计范围为对象登记与恢复，不假装覆盖全部业务SQL；嵌套耗时不可相加。NAS恢复批量查目录，每个源对象和复制文件仍核验SHA。

下面保留第一轮的低层工具说明；持续任务优先使用上述公共入口，不另开一份总时钟。

2026-09-16，第一轮实现。适用于注册表中的五条 lane，也覆盖真实 AER 持续研究与历史趋势 worker。金融公式、资金、费用和资格门槛保持原合同。前后实测结果另见执行计划链接的最终报告。

## 1. 每批从开始研究到完成归档使用一个任务编号

整个任务第一次查资料前启动计时，完成研究、复盘和归档后结束。不要每次恢复都重开起点。命令行 `run` 自动记录的是该次程序运行范围；它不能代替包含研究者设计、沟通和等待的完整任务时间。

```powershell
quant-research timing start --path D:/research/task/timing.jsonl --run-id aer-round-example --lane adaptive_etf_rotation
# 工作期间，子进程沿用这个任务编号；各进程写自己的文件。
$env:QR_RESEARCH_CONTEXT = '{"run_id":"aer-round-example","lane":"adaptive_etf_rotation"}'
# 完成研究、复盘、NAS冻结及MySQL回读后：
quant-research timing finish --path D:/research/task/timing.jsonl --run-id aer-round-example --lane adaptive_etf_rotation --status completed
```

例子路径须替换成实际任务目录。首次进程启动前的工作如果没有计时，保留缺口，不补造时间。同一记录已开始或已完成会拒绝重置；失败重试用独立尝试目录，仍归入原任务。完成整个任务后再冻结完整耗时包，回执放在包外，避免归档后继续修改冻结文件。

Python 入口使用 `adapters.storage.ResearchTiming` 的 `activate()` / `stage()`。研究设计、来源、信号、账户、核对、报告、归档分别包一层阶段；已知等待显式记录为 `waiting`。可附 `expected_seconds`、新/继承思路数、`code_ref`、`input_ref`、`trial_id`、`parent_mechanism` 和 `rework_reason`。这些字段记录实情，不推测模型内部思考时间。试验资源结算与这些实测秒数是两套不同用途的记录，不能混加。

## 2. 先做一份有依据的可行性判断

先使用 `storage search --lane ... --query ...` 取中心历史；保存查询结果及哈希。在大量补录之前，记录思路、历史引用、来源状态、覆盖年份、更新频率、真实信息次数、发布时间可靠程度、这次能回答的问题、处理结论和下一步。

`quant-research feasibility --input CARD.json --out CHECKED.json --workspace WORKSPACE` 只检查说明与证据完整性，不计算候选收益。`proceed_historical` 要求来源完整且存在真实事件；`bounded_probe` 用于有限补查；`stop` 表示暂不继续。季度数据展开成日频不会增加季度事件数。没有设置所有 lane 通用的最低事件数，原功效及晋级检查仍执行。

新持续研究 mandate 设置 `efficiency_policy.require_feasibility=true`，`direction` 和 `plan` 读取同一份 `feasibility`。新账户计划需要 `proceed_historical`；来源补查可以使用 `bounded_probe`。旧 mandate 不强行补写，历史记录继续可读。普通 `run --feasibility FILE` 接受以 item_id 为键的判断表，并在市场数据加载前检查。

## 3. 冻结交付范围，复用有效账户

若原生campaign在生成任何workload和账户之前因工程或输入缺口失败，修复后仍是同候选、同Base经济规则、同金额/窗口/角色，可调用现有`session.link_campaign_repair`显式绑定旧/新plan和原失败引用。程序冻结并复核原零执行证据，只有对应的新完整比较才能消除旧未执行项；原失败保留。已经生成账户的尝试必须继续登记其结果和复盘，不能通过此接口丢弃。

普通批次和持续研究在账户计算前写 `workload.json`，记录角色、场景、实际账户地址和不同账户数。普通批次还有逐项 `delivery.json` 及整体 `delivery-summary.json`；中断或 limit 停止不会删除未交付行。持续研究仍逐试验执行，失败从中心失败记录追溯，不能将缺价当成策略负结果。独立思路数与参数、cohort、场景和重试数分开。

普通入口沿用 `--account-cache`；持续研究在新 mandate 明确填写绝对路径 `account_cache`，请求会核对与冻结合同一致。只有身份一致才复用；仍复制到本次 run 并执行资金审计。复制阶段改用文件哈希、Parquet 行数及字段核验，避免仅为复制而反复解码整套账表。实际消费与最终核对仍读取完整账表。Windows读者短暂占用输出文件时，只有限重试原子替换，最多额外等待0.175秒；不重做账户，持续失败保留错误。

数据准备使用一次 `Snapshot.reuse_scope()`。作用域首次完整验哈希，后续确认同一清单及文件元数据未变；不跨任务跳过验证，不共享可变 DataFrame。普通多 lane Context 继续复用已有共同准备，持续研究中的候选与 Base 使用同一验证作用域。

旧历史脚本及冻结运行包仍按其原始哈希保留。当前历史 AER 入口取消全局替换 Snapshot 类，改用局部作用域；趋势 worker 自动传递 lane 和思路编号。新脚本版本需要新登记合同，不能拿旧 driver_ref 直接运行。历史趋势按整个批次记录起止，子 worker 只记录阶段，不能把多个子任务时间加成父任务总历时。

## 4. 一份日志生成摘要和明细

```powershell
$logs = Get-ChildItem -LiteralPath D:/research/task -Filter *.jsonl -Recurse | Select-Object -ExpandProperty FullName
quant-research efficiency --logs $logs --out D:/research/task-efficiency
```

只传计时/事件日志，不要混入其他 JSONL 数据。输出 `efficiency.json`、`overview.csv`、`phases.csv`、`attempts.csv` 和中文摘要。仅生成报告不会调用账户计算。

总历时使用有效任务起止；覆盖时间按阶段区间取并集，父子和并行阶段不重复计数。阶段工作量保留包含子阶段的原值，不能相加当成总历时。无时间、无账户量、无 CPU 记录均显示未知；没有观测的 lane 也不推断为暂停或零消耗。暂停状态以中心 handoff 为准。首份可比较证据由完成核验后的 `evidence_available` 事件记录，不把第一张账户表当成完整比较。

工具提供来源工作超过30分钟、超过同口径估计两倍，以及已有至少三个同类账户后超过其中位数三倍的提醒。同类账户由明确的 `comparison_key` 标识，不能把不同窗口、缓存状态或市场混在一起。连续三次没有可执行思路、连续一小时没有新证据仍由研究者在阶段结束时检查并记录处理理由；当前工具不自动推断研究进展，也没有常驻服务。同一问题合并说明，提醒不恢复已取消的内部资源上限。

## 5. 验证范围与尚不能声称的结果

公共账户层、普通五 lane 入口、持续研究、真实 AER 历史入口和趋势历史 worker 已接入。账户保存/复用、旧记录兼容、失败、时间重叠、可变输入隔离等用工程测试验证；真实 AER 前后对照由独立同模型 agent 执行。股票/FIRE/FSTA 与趋势沿用各自的经济与现金流测试，不为计时重跑全部历史。

旧任务的缺失设计/等待时间无法恢复；新入口接入不等于每条 lane 已有完整真实整轮计时样本。批次早停后继续无关思路仍由现有逐试验流程和研究者负责，不新增调度器。真实批次需要同时交付原计划中的受阻项、准确性检查、NAS/MySQL回执和限制说明。第一轮实测不支持长期平均或P95承诺。

多lane子任务由父任务直接派发，一条lane仅一个写入者；消息not found先核实实际session/工作区/事件链，不能据此重派。最终状态在归档前刷新，原失败与追加更正分开保存。
