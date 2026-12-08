# 独立回测服务操作入口

## 四线日常研究

2026-12-06 起，趋势、FIRE、AER、红利的新账户计算默认由本机 Rust 服务执行，回执保留实际环境 `engineering`。从干净终端调用，无需手选安装。四线旧 Python 服务禁止新计算。其他 lane 沿用各自现役入口。[切换验收](../../reports/rust-backtest-migration-20261205/daily-cutover.md)

当前 Rust 安装使用客户端访问令牌。新回执仅含 `manifest`，格式为 `qr-backtest-result-v2`。在线 `verify` 从服务取成功结果并检查归档，从文件复核时先核对对应队列中的已完成作业。历史 v1 回执按原构建和运行 ID 查询。[版本验收](../../reports/rust-backtest-migration-20261205/keyless-receipts.md)

1. 沿用所属 lane 的冻结定义、周期、情景、候选和 Base。按下文“冻结研究经通用订单提交”形成并登记矩阵，`prepare-orders` 返回订单计划的 `trial_id` 和 `definition_sha256`。
2. 活动研究任务用 `python -m quant_research.cli research run --lane LANE --input request.json` 排队。`request.json` 含上述两项以及本次提交的 `idempotency_key`。服务计划须属于当前任务和 lane。已登记计划也可以用下面的 `client.ps1 submit` 提交。提交返回服务运行 ID；成功后用 `verify` 读表，再沿原评价、经济复盘和中央任务交付流程登记。
3. 历史查询从中央当前交付的 `result_ref` 开始。旧签结果用原实例或原安装的 `plans`、`status`、`result` 和 `verify RUN TRIAL SHA --tables`。四线独占 Python 端口已关闭，客户端在本机经原身份核对和原 MySQL、NAS 归档读回。旧策略仅在产生新账户时需要订单适配。

## 研究客户端

活动任务运行 `python -m quant_research.cli research task-progress --lane LANE --clock` 可查看截至查询时的墙钟，结案回执在 `final_timing.overview[].wall_breakdown` 保存最终汇总。在任务工作区运行形成和客户端命令，冻结计划中的任务编号、lane 与本地任务时钟匹配时自动关联。独立工程回放沿用工程计时。

任务上下文中的 `storage search` 自动记录查询时间。在独立终端替本轮查历史，可加 `--lane LANE --clock-task 当前任务编号`。`order_register_setup`、`order_submit_setup` 和 `order_readback_setup` 记录启动、路由和准备耗时。通过 `pwsh -File client.ps1` 启动专用进程时从进程创建起计，在已有终端调用时从进入脚本起计。

- `workflow_step_seconds` 给出开任务查历史、冻结、代表验证、订单形成、登记排队、正式回放、审核归档、复盘和交付九项独占秒数。同时发生且无法拆分的步骤列入 `overlap`，未归属区间列入 `unattributed`。空值表示没有观测。
- `by_category_seconds` 区分机器、明确登记的研究活动或等待、未分类区间。阅读、设计、沟通和经济复盘可沿用 `task-stage --phase reading|design|communication|research_review` 开始、用返回的 span ID 结束。程序调用的 CPU 只计当前进程，Rust 队列记录阶段墙钟。
- `exclusive_machine_stages` 可定位订单形成、依赖账户状态的逐日决策、额外压力样本、核账及封存。队列事件给出入队到领取的驻留时间、领取后的阶段区间和 worker 自报秒数。新构建在成功封存事件中另记归档文件、目录登记、归档清单和最终读回。客户端等待与 worker 执行会重叠。重试按原作业累计已观测的尝试，未结束区间在取得结束记录后归因。

默认状态与结果查询直接访问当前 Rust 实例；运行不存在时查询旧默认实例。其他历史实例按原名称显式选取。四线原位升级沿同一日常指针、队列和 NAS 根激活新构建，旧安装继续提供原始计划和构建信息。已登记到目标归档的新研究订单可以传 `orders_ref`，首次上传沿用 `orders`。[修复与验收](../../docs/research-framework/rust-order-service-simplification.md)

在主仓库使用下面的命令。客户端自动定位安装版本、端口和本机用户的令牌文件。首个命令列出当前准入的试验和定义摘要。

```powershell
& ./ops/backtest_service/client.ps1 plans
& ./ops/backtest_service/client.ps1 plans --item FIRE80-01 --cohort cash_start_2020
& ./ops/backtest_service/client.ps1 submit --trial-id $trial --definition-sha256 $sha --idempotency-key $requestKey
& ./ops/backtest_service/client.ps1 status $run
& ./ops/backtest_service/client.ps1 result $run
& ./ops/backtest_service/client.ps1 verify $run $trial $sha
```

同一提交使用同一个幂等键。结果状态为 `succeeded` 后可取回。`verify` 按已完成作业及登记计划检查运行 ID、环境、构建、角色×周期×场景以及 NAS 实际账表。同一试验重试沿原运行 ID 查询；原计算、核验、归档或签发失败的阶段和异常保留在服务日志与作业事件中。

仅含 Rust 服务运行时的安装可在 `installation.json` 的 `client_release` 中指定同一本机服务目录 `releases/` 下已受信的旧 Python 安装名。`client.ps1` 和运营方的 `admit.py` 从该安装加载客户端与准入工具源码，从所选 Rust 安装读取端口、提交构建和当前计划。运营方可通过 `client_token_file` 指定客户端令牌的绝对路径。省略该字段时继续从 `key_file` 所在目录读取 `client.token`。保留签发旧回执的安装元数据和登记计划，以便 `verify` 根据原构建查找对应计划及归档。Rust 服务进程独立使用其可执行文件和服务配置；登记计划不表示相应 runner 已完成移植。

Rust 安装的 `plans` 还显示 `rust_route`：`available_for_preflight` 表示已有对应适配器，提交时仍核对该计划的实际来源和合同；`not_migrated` 表示尚未实现。原 Python 安装的列表格式不变。

Rust 工程安装另支持 `client.ps1 submit-orders --spec FILE`：研究方一次提交每个角色的订单和行情账户输入，服务冻结内容后沿普通队列核账签发，不要求登记策略名称或 lane。股票策略可先通过 `replay-order-days` 每日取得开盘状态并生成订单，再按输入摘要提交；ETF 目前须提交已形成订单。`verify RUN TRIAL DEFINITION --tables` 在完整验签后按角色返回账表路径。命令、交互及股票和 ETF 示例见 [通用订单入口](../../rust/backtest-service/README.md#构建和检查)。当前范围是日频开盘，提交者提供的行情来源和本地策略时点不由该接口认证；回执不表示正式采用。原有历史计划和旧回执仍使用上面的命令。

`rust-standard-order-research` 是早期隔离工程安装。日常研究使用 `active-release-four-lane.txt` 选定的安装。显式设置 `QR_BACKTEST_RELEASE_NAME` 或 `QR_BACKTEST_INSTANCE` 会覆盖默认选择。

### 冻结研究经通用订单提交

操作员可把工程安装已登记的研究定义、行情及形成证据绑定到目标 Rust 构建。当前入口接收趋势整轮、FIRE 提款、AER 重构、红利主动选股和红利核心卫星五类源计划。源计划决定角色和情景。趋势每周期形成一份，主动红利默认形成计划内的全部账户。新策略先按所属研究线的冻结流程取得源计划。

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
& D:/miniconda3/envs/backtesting/python.exe -s -B -m ops.backtest_service.admit_research_orders `
  --source-release $sourceRelease --trial-id $sourceTrial --definition-sha256 $sourceDefinition `
  --order-trial $orderTrial --output $newOutput
$prepared = & ./ops/backtest_service/client.ps1 prepare-orders --spec (Join-Path $newOutput 'formation/admitted-spec.json') | ConvertFrom-Json
& ./ops/backtest_service/client.ps1 submit --trial-id $prepared.trial_id --definition-sha256 $prepared.definition_sha256 --idempotency-key $requestKey
& ./ops/backtest_service/client.ps1 verify $run $prepared.trial_id $prepared.definition_sha256 --tables
```

`$sourceRelease` 是持有冻结输入的安装。`$newOutput` 是本次形成的新目录，`$run` 取自普通提交的返回值。准备阶段登记不可变计划，随后用返回的订单定义摘要排队。账户身份中的策略定义、历史费用和形成源码仍由原研究合同决定。[工程验收](../../reports/rust-backtest-migration-20261205/four-lane-acceptance.md)

新机制的形成程序也可直接将 `qr-formed-research-study-v1` 冻结到源工程安装的 CAS。操作员将上例的 `--trial-id`、`--definition-sha256` 换为 `--formed-study-sha256 $studySha`。该摘要选定整份研究声明，包括以下字段。

- `task_id`、`lane`、`formation_contract` 以及互不重叠的 `candidate_roles`、`base_roles`、`control_roles`。按原冻结顺序把完整角色、周期和情景三列清单存为 `matrix_ref`。
- 把策略定义、行情版本、逐角色形成证据分别存为 `strategy_ref`、`market_ref`、`formation_ref`。CAS 引用使用 `sha256` 和 `bytes`。四条线的形成表沿用上述各自合同。趋势与红利主动选股还须携带原 `source_execution`，供现有收集器识别策略身份。
- `accounts` 与清单逐格对应，每格附 `input_ref`、`account_rule`。ETF 和股票提交该格含冻结目标的账户输入，操作员用目标构建的 `form-target-orders` 基于该账户的实际余额、持仓和可成交情况形成原始委托。已有 `orders_ref` 时必须与重新形成的请求完全一致。趋势格提供冻结的收盘决策记录、`orders_ref` 和 `account_identity`。
- AER 使用 C889 时，将公开领取请求的 `input_ref` 中的 SHA 和字节数写入策略及研究声明的 `c889_request_ref`，领取的 `native_base_ref` 写入策略。使用原 AER 的哈希种子和数值线程环境。操作员核对获准版本、实际交易日、全部载体权重与真实指令日，再把匹配的基准和目标摘要写入形成证据。

从仓库根可进一步用 FIRE 或 AER 的原复盘函数读取已签订单账户。下面的命令核对安装、运行、试验、定义和归档，再按各账户的实际起始本金重算。FIRE 返回各角色的提现、分红、费用、补税及现金勾稽，AER 返回证券损益、逐日勾稽和滚动窗口归因。

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
& D:/miniconda3/envs/backtesting/python.exe -s -B -m ops.backtest_service.review_order_cashflows $release $runId $trialId $definitionSha
```

四条线后续工程回测应使用[仓库构建入口](../../rust/backtest-service/README.md#构建和检查)生成的 `target/release/qr-backtest.exe`。从仓库根设置 `$env:PYTHONPATH = "$(Resolve-Path src);$(Resolve-Path .)"`。隔离工程安装 `rust-complete-research-88f2c2f8cd8a` 提供公共订单输入复用，每次独立审核重新打开冻结输入。研究端按前文设置 `QR_BACKTEST_RELEASE_NAME` 和提交构建摘要。部署新的独立工程安装时同步安装本仓库的提交客户端，连续户的提交准入允许等待 600 秒。

四线验收脚本可在相同条件下重跑已冻结的工程样本。参数 `case` 取 `trend`、`fire`、`aer` 或 `dividend`。传 `--run RUN` 可只读已签结果。传 `--fresh-output 新目录` 时，先为目标安装启动正常服务及单个 worker，脚本用操作员入口冻结，普通客户端排队，验签后对照原签完整账户矩阵。AER 冻结样例由脚本自动使用原哈希种子和数值线程环境。趋势样例使用 `PYTHONHASHSEED=0`。工程目录和工程前缀以安装登记为准。[可执行验收](../../tests/engineering/four_lane_order_regression.py)

引用结果时同时记录 `verify` 给出的 `scope`、`run_id`、`artifact.sha256` 和 `qualification`。历史结果的 `original_accounts_checked` 是已核对的不同账户数。`limitations` 中每一项给出有冻结证据的账户数和证据摘要，`unknown` 表示尚无相符的证据。早期签名缺此字段时，客户端显示 `qualification_source=absent_from_older_manifest`。本机工程结果不得登记为生产采用。

新构建的 `result` 和 `verify` 默认返回回执中的 `stress_reference`。agent 按 `roles[角色]` 读取。用 `verified_scenarios` 查看同周期的费用、延迟等实跑对照，用 `execution_cohort` 和 `execution.samples` 查看漏买、错过调仓、剔除标的的原生重放。每个样本列出被选日期或证券、受影响意图数和收益风险变化。`concentration.years` 给出各年盈利最集中的交易标的，`sector_concentration` 在行业来源可用时给出行业组。回撤以负数表示，回撤差为正表示变浅。结果供研究解释，缺项读 `reason`。旧签名在 `verify` 中显示 `not_recorded`。[默认口径、兼容性与验收](../../docs/research-framework/backtest-stress-reference.md)

新会话可直接复核已签发的两银行试验。下列命令只读回既有结果。它覆盖 64 个交易日、20 笔成交、39,396.40 元股息及 150.14 元 FIFO 股息补税。[独立核账记录](../../reports/independent-service-20261128/README.md)

```powershell
& ./ops/backtest_service/client.ps1 verify 2cc3e8d62032467f8e965b105d3be3eb native-cn-2024-two-banks 7b60a76cba8a727bfb5a7a5b7e4a8c7ab6521a9fca604b491da513baa2ea574f
```

原生现金账户入口接受已登记的信号定义、历史行情和市场规则快照。首个实现按每次形成时已可见的价格历史对证券排序，生成目标后在后续交易时段下单。准入的公司行动、券商有效期、交易单位和资料边界由账户配置及代码实际验证。历史兼容入口可从已核验的冻结信号重放账户；回执报告实际重算的层级。

以下旧版 Python 模板和实例操作保留用于追溯冻结合同。涉及四线的 Python 提交、准入和启动示例仅供查阅。

### 用同一市场模板试验一个新信号

研究方提交 `definition.json`，运营方从当前工程安装中选一个已登记的原生模板，并指定新试验 ID。此入口支持 `trailing_rank_v1` 的单候选信号，保留模板的全部独立周期和情景。另含 Base、控制或多个原信号的模板会被拒绝。新定义只能包含下例的字段，可以调整回看期、入选数、再平衡频率和总权重。运营准入检查每个冻结市场的信号可形成性，并沿用其历史行情、交易与交收日历、公司行动、本金、滑点、税务状态以及券商条款。

```json
{
  "schema": "qr-listed-cash-definition-v1",
  "mechanism": "trailing_rank_v1",
  "lookback_sessions": 1,
  "pick_count": 1,
  "rebalance_every": 3,
  "gross_weight": "0.50"
}
```

以下命令在仓库根目录运行。模板身份取自已登记计划。将 `$definition` 设为研究方交付的文件，`$newTrial` 设为本次的新试验 ID。

```powershell
$definitionFileSha = (Get-FileHash -LiteralPath $definition -Algorithm SHA256).Hash.ToLowerInvariant()
$approved = @(& $python -s -B ./ops/backtest_service/admit.py $release native-variant `
  --template-trial-id $templateTrial --template-definition-sha256 $templateDefinitionSha `
  --trial-id $newTrial --definition $definition --definition-sha256 $definitionFileSha | ConvertFrom-Json -DateKind String)[0]
& ./ops/backtest_service/client.ps1 submit --trial-id $approved.trial_id --definition-sha256 $approved.definition_sha256 --idempotency-key $requestKey
& ./ops/backtest_service/client.ps1 verify $run $approved.trial_id $approved.definition_sha256
```

准入参数 `--definition-sha256` 校验提交文件的原始字节。普通提交和验签使用返回值 `definition_sha256`，它绑定规范化信号定义。返回的 `admission_ref` SHA-256 同时是新计划的 `plan_revision`。它归档原模板计划、原信号定义、提交字节和规范化新定义，并逐账户绑定继承的历史来源以及原、新市场和信号引用。签发回执通过计划摘要和版本绑定该证据。核验前将 `$run` 设为普通提交返回的运行 ID，等作业状态为 `succeeded`。

### 趋势多候选、同周期研究

趋势信号使用 `quant_research_signals.trend_spiral`，来源与原生账户适配使用 `quant_research_signal_runtime.trend_spiral`。已有 `t43-salvage` 工程实例可运行操作员已准入的 `trend_round` 计划；每个 cohort 一个作业，共用对手及控制账户。新定义仍先冻结、准入，再通过普通客户端提交，不能在研究脚本内重放资金。

实盘成本复测用 `admit.py … trend-round --live-daily-cost` 和新试验 ID 登记原输入、原角色及原周期。三条情景的单边开盘价代理为普通 25 bps、成本压力 50 bps、延迟 25 bps。独立核验会检查实际扣费、价格、滑点归因和执行合同，验签结果标注日线代理的限制。历史计划仍按其登记的原合同查询和验签。[修复规格和重跑进度](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

`admit_trend_suite.py` 为全新趋势试验默认使用 25/50 bps 版本。提供原成本参考账的复现实验沿用其成本，原合同对照也可明确用 `--legacy-daily-cost`。已开始登记的整轮从首个冻结周期继承成本。冻结的真实 Base 证明和候选、对照的账户身份均绑定实际成本。中央接回拒绝混用成本的周期、旧成本的账户和与试验计划不符的签名成本声明。 [统一修复规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

T43 和 TREND58 的原合同签名使用 `admit.py … trend-historical-cost`，指定 `--prior-release`、`--prior-run` 和新 `--trial-id`。FIRE 首次独立起账使用 `fire-cash-start-cost`，已签的 FIRE 历史原合同另加 `--historical-exact-baseline`。准入保留冻结角色、日期、本金及来源，新旧回执用原账户定义和形成证据配对。仅在旧对象目录缺项时刷新可核验的只读目录，保留原摘要与运行。 [成本复测规格](../../docs/research-framework/live-execution-cost-remediation-20261204.md)

操作员准入 `trend-round` 时可用 `--reference-run RUN_ID` 指定同一 cohort 已成功签发的前序作业。前序来自另一服务构建时，同时传 `--reference-release OLD_INSTALL`。两个安装沿用同一受保护队列、档案根和签名状态目录。准入将原计划归档并加入新计划，普通提交参数仍为试验 ID 与定义摘要。

服务只复用 T43、TREND58 和七槽被动三类账户。前序签名须已记录这些对照的输入证明，而且实际代码依赖、库环境、目标、行情与权益来源、起账及成交合同须逐情景匹配。未指定前序、签名或账表不可验、任一输入不一致时，受影响账户按本轮合同首算。命中的账表仍通过本轮独立核验，回执保留本轮账户身份、前序运行和原签回执。跨 worker 进程复用要求同一已固定的 Python 哈希种子和数值线程环境。

R75 实测中这三类对照首算和保存共 10.124 秒，读取前序原件并核验复制耗时 18.596 秒。日常研究可沿用默认首算；需要跨轮账本溯源时再指定前序。连续研究的常驻 worker 会按实际行情和配置自动复用市场事实，仍独立核验每一笔账户。完整工作量、计时和复用边界见[趋势工程 A/B](../../docs/research-framework/trend-service-efficiency-20261203.md)。

创建需要跨进程复用对照的工程安装时，为前后版本使用同一组 worker 参数。`--worker-numeric-threads` 同时设置 OMP、OpenBLAS、MKL 和 NumExpr。安装把参数写入 `installation.json`，原有 `start.ps1` 或 `activate.ps1` 启动的 Python worker 会按该配置初始化。现有安装和未指定参数的新安装继续沿用启动环境。

```powershell
& $python -s -B ./ops/backtest_service/release.py $install --state-root $stateRoot --archive-root $archiveRoot --store-prefix $storePrefix --port $port --worker-hash-seed 0 --worker-numeric-threads 1
```

整轮操作与断点恢复使用[统一趋势入口](#趋势研究的整轮执行和断点恢复)。其底层 `publish_trend_round.py` 负责事前登记、验签接回原生比较、只读分析及经济复盘登记。`$folder` 是本次 NAS 原生比较目录，`$runtime`、`$definition`、`$release` 是该次冻结输入及实际安装；`$runs` 为 cohort 到已提交运行号的映射。

```powershell
python ops/backtest_service/publish_trend_round.py freeze --runtime $runtime --definition $definition --release $release --folder $folder --apply
# 用 client.ps1 提交准入计划，全部 succeeded 后接回原账。
python ops/backtest_service/publish_trend_round.py collect --runtime $runtime --definition $definition --release $release --folder $folder --instance t43-salvage --runs $runs --apply
python ops/backtest_service/publish_trend_round.py review --folder $folder --review-output $numericReview
# 研究者依据原账与数值报告填写每个 comparison 的六段解释。
python ops/backtest_service/publish_trend_round.py publish --runtime $runtime --definition $definition --release $release --folder $folder --analysis $analysis --apply
```

`collect` 直接重验中央事前登记的计划和工作量。它核对冻结定义、全部来源字节、安装、八套计划与三种情景，再验签和接回账表。首次采集时可以没有本地 `result.json`。中断后用同一运行号和原目录重试。

已登记复盘因比较双方的执行来源被判不同而缺少配对时，先核冻结计划的角色来源，以及原账和签名。在原比较合同能证明来源可比后，将中央当前每个比较 ID 对应的旧复盘引用（`path`、`sha256`）写入 JSON 映射，再给同一条 `publish` 命令增加 `--previous-reviews $previousReviews`。入口保留首次复盘文件，核对原配对、账户证据和六段解释，对补全后的比较重新验签，全部通过才提交中央修订。原引用和修订引用均可回读。[第 75 轮恢复记录](../../reports/research-28e6867cab3943bd90f7933b24915169/README.md#经济复盘登记的来源核对与恢复)

`review` 不重算资金、不写中央研究状态，读取已登记计划的冻结 mandate。它验签、读取去重账表，核对服务指标，并给出连续停止条件、七个独立年度、滚动 12/36 月及原评价器诊断。诊断使用直属机制控制、现金及真实部署 Base，不将所有市场参考另加为晋级门。停止条件满足、历史研究完成、科学资格和实盘点名分别呈现。`publish` 的六段解释须由研究者审阅，不能只填机器数字。

新趋势结果同时包含[固定区间的趋势期净收益贡献](../../docs/research-framework/trend-income-attribution.md)。每个计划绑定具体 registry SHA；同日标签、区间身份和起点跨策略共用，年度只切片。后续追加须通过 `validate_extension`，不能重算旧区间来配合策略收益。

八个作业成功后可用下列命令生成本轮计时表。入口读取冻结安装、签名检查点和服务事件，给出整批墙钟、单 worker 回放、独立核验、封存及各作业排队时间。多作业排队会重叠。遇到重试时，单独披露前次尝试的耗时及缺失项。输出放在研究任务的 `derived` 目录中。采集、数值复核、发布和结案分别读取已有客户端计时回执；尚未结束的阶段显示为空。阶段回执齐备后如需更新快照，使用新的输出文件名。

```powershell
python ops/backtest_service/trend_round_timings.py --round-dir $round --output (Join-Path (Split-Path $round) 'derived/service-timings-v1.json')
```

#### 按中央任务 ID 复核已结案轮次

用报告或中央历史中的 `research-…` 任务 ID。以下是第 75 轮的完整查询，输出写到本次工程目录。只查数值时也可省略 `--review-output`，将报告送到标准输出。计时需要原安装目录仍可读，路径变化时传入原版本的 `--installation`。

```powershell
$python = 'D:/miniconda3/envs/backtesting/python.exe'
$env:PYTHONPATH = (Resolve-Path ./src).Path
$taskId = 'research-28e6867cab3943bd90f7933b24915169'
$review = Join-Path $env:TEMP "$taskId-numeric-review.json"
$timing = Join-Path $env:TEMP "$taskId-stage-timings.json"
& $python -s -B ./ops/backtest_service/publish_trend_round.py review --task-id $taskId --review-output $review
& $python -s -B ./ops/backtest_service/trend_round_timings.py --task-id $taskId --output $timing
```

| 查询 | JSON 字段 |
| --- | --- |
| 七个独立起账年度及对应 TREND58、T43 | `candidates.<候选 ID>.independent_annual` |
| 同一周期、同一成交情景的候选与基准及控制逐账配对 | `cohorts.<周期>.comparisons.<候选 ID>`，账户及清单摘要见 `original_account_manifests` |
| 固定趋势区间净贡献及所用注册表 | `cohorts.<周期>.roles.<角色/情景>.signed_trend_attribution` 与该周期的 `trend_attribution_registry_ref` |
| 服务阶段及冻结、接回、复盘、登记、结案墙钟 | `cohorts`、`totals`、`separate_nonfinancial_wall` |

查两本原始账表时用 `compare-books`。指定报告中服务实际签名的角色。下面核对第 75 轮与第 74 轮在 2022 年独立起账、普通成交下的 TREND58，省略 `--other-task-id` 则在同一轮比较两个角色。输出含双方运行 ID、原清单及固定趋势归因，逐表标记签名字节相同、解码后精确相同、字段值或表结构不同、单侧缺表。

```powershell
& $python -s -B ./ops/backtest_service/publish_trend_round.py compare-books --task-id $taskId `
  --other-task-id research-ebee5285aed24c7b80ae26e598a08ee5 --cohort cash_start_2022 `
  --role trend58 --other-role trend58 --scenario normal
```




### A 股现金分红首轮的历史复测

共享实例 `reserves` 的 `dividend-income-20261201:first-round` 同时执行首轮五个候选和七个对照。它从原冻结输入重建每月目标，在七个独立年度和一个连续窗口分别运行普通成本、双倍成本、延迟成交及 50 万元情景。账户核验覆盖分红到账、税款、份额变化和逐日净值。已知的基金清算估值缺口在签名清单中有单独的失败记录。[结果与服务运行 ID](../../reports/dividend-income-20261201/README.md#复核方法)

### A 股现金分红的主动策略搜寻

具名选股与配置函数放在 `quant_research_signals`，形成日数据适配放在 `quant_research_signal_runtime`。研究者事前冻结机制、直接对照及使用的数据，操作员用 `admit.py INSTALL dividend-search --definition DEFINITION --definition-sha256 SHA --freeze FREEZE` 登记。共享实例 `reserves` 从原始公告、价格及财报重新生成目标，生成五个候选、五个去机制对照、一个被动 Base 的 352 本签名账户。批次状态、已提交的 run ID、发行快照及研究判断见[搜寻记录](../../reports/dividend-advantage-search-20261201/README.md)。

已提交的研究使用原 `submission.json` 查询或验签。将 `$folder` 指向 NAS 研究目录下实际提交的批次。例如 A 批使用下面的命令。

```powershell
$env:QR_BACKTEST_INSTANCE = 'reserves'
$folder = '//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/round-a'
$job = Get-Content -Raw -Encoding utf8 "$folder/submission.json" | ConvertFrom-Json
& ./ops/backtest_service/client.ps1 status $job.run_id
& ./ops/backtest_service/client.ps1 verify $job.run_id $job.trial_id $job.definition_sha256
```

签发后运行 `python -m quant_research_signal_runtime.dividend_search_review --help` 可查看独立复算入口。输入是签名回执、运营方事前固定的发行快照摘要、提交身份与首轮签名研究根。复算器核对交易、逐日现金、税后收益和原始被动账户，再按已冻结的年度及压力判据逐项输出结果。

新研究可在 `freeze.md` 选择已有独立回执的历史主动基准，同时声明本批用于复现它的控制角色。

```markdown
- 主动基准复现角色：`control_DSX01`
- 主动基准证书：`a_share_dividend_income/historical-research-reference/登记编号` `证书 SHA-256`
```

填写中央 `operational_review` 的完整键（登记编号用英文字母、数字、短横线或下划线）及证书的 64 位小写摘要。冻结和复算会校验中央登记、证书及原签名。本批控制的 32 个账户各以八张账表逐值复现注册角色。仍只声明原复现角色的冻结按固定六槽核对。首轮 510880 签名被动账和原判据继续适用。

操作员在提交回测前登记冻结，签发和复算后逐候选登记经济复盘。下例中 `$session` 是中央活动研究会话的 `lane/run_id`，`$round` 是 Git 中该轮目录的相对路径，`$commit` 是冻结文件所在的完整提交 SHA，`$folder` 是对应的 NAS 批次目录。首次冻结用 `--criteria-path` 指定该提交中的标准文件。沿用标准时用 `--criteria-from` 指定同一会话下之前冻结的研究 ID。

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
python ops/backtest_service/publish_dividend_search.py freeze --session $session --folder $folder --round-path $round --commit $commit --criteria-from $priorStudy --apply
python ops/backtest_service/publish_dividend_search.py collect --session $session --folder $folder --instance reserves --release-sha256 $pinnedRelease --apply
python ops/backtest_service/publish_dividend_search.py publish --session $session --folder $folder --release-sha256 $pinnedRelease --analysis $analysisFile --apply
```

在完整研究仓库运行这三条命令。领取已准入的计划时，`collect` 保留原运行号，等待独立服务签发，下载验签结果并逐账复算，生成 `review.json` 和 `review.md`。中断后用相同参数重跑；服务若返回失败状态，先按运行号处理该阶段。阅读报告，写好经济复盘，再用 `publish` 登记。首次复算的中央回执绑定冻结版本、发行、签名材料、原被动基准和复算代码。登记时重新验签、逐件校验账表字节并核对基准和归因源。匹配的回执可以省去第二遍现金、风险和税务复算；没有匹配回执时执行完整复算。[实测与适用范围](../../reports/dividend-frontier-20261202/performance.md)

`--apply` 执行写入，省略时执行只读核对。`$pinnedRelease` 取自操作员留存的发行 ZIP 摘要。`$analysisFile` 是以候选 ID 为键的 JSON，每项含 `classification` 以及 `hypothesis`、`pnl_drivers`、`risk_and_regimes`、`cost_and_exposure`、`controls_and_qualification`、`decision` 六段人工复盘。批索引登记为 `operational_review`；每个候选通过 `record_deliveries` 登记为该研究会话的工程签名历史观察。Base 和去机制对照随批索引保留。重复执行同一批次可回读相同证据，修改已登记内容会报告冲突。

### A 股现金分红的双 ETF 核心与卫星试验

以下记录保留旧版红利核心卫星模板、计划和回执的来源。共享实例 `reserves` 的红利计算和准备接口已关闭；新订单按文首“四线日常研究”登记。旧模板及字段可用于恢复历史合同。

五个 DCS 候选各有被动和机制对照。每个试验包含八个独立账户窗口及四个情景，共 96 个逻辑账户。运营方使用包含 `dividend_core_satellite` runner 的隔离工程安装，从冻结文件准入。入参 `$release` 指向本次工程安装，源目录和预热文件按下例传入。定义和行情先核摘要，再写入工程归档并回读。[候选、来源和比较口径](../../reports/dividend-core-satellite-20261201/freeze.md)

```powershell
$python = 'D:/miniconda3/envs/backtesting/python.exe'
$definition = './reports/dividend-core-satellite-20261201/definition.json'
$sha = (Get-FileHash -LiteralPath $definition -Algorithm SHA256).Hash.ToLowerInvariant()
$sources = '\\FNOS\backtesting_archive\quant_research\research\dividend-income-20261201'
$warmup = '\\FNOS\backtesting_archive\quant_research\research\dividend-income-core-satellite-20261201\input\510880-warmup.parquet'
& $python -s -B ./ops/backtest_service/admit.py $release dividend-core-satellite `
  --definition $definition --definition-sha256 $sha --source-root $sources --warmup-file $warmup
```

研究方选择运营方给出的实例，用 `plans --lane a_share_dividend_income` 取试验 ID 与提交摘要，沿上文普通客户端入口提交、查询和验签。冻结定义的文件 SHA 和 `plans` 返回的各候选定义摘要分别使用。信号在隔离子进程按当时可见的未复权收盘和场内派现形成。账户逐日记原价、应收和实际现金，核验阶段重新形成目标，回读账表并核对成交时钟、现金、应收、费用和整手。签名结果为该工程环境的历史证据。

同一能力范围内的新试验可向运营方提交 `qr-dividend-core-satellite-v2` 定义文件。以下例子只声明一个候选，核心设为 75%。这段配置用于演示定义格式。

```json
{
  "schema": "qr-dividend-core-satellite-v2",
  "study_id": "dividend-income-example-75",
  "core_weight": "0.75",
  "candidates": {
    "EXAMPLE01": "relative_total_return_126"
  }
}
```

候选从本节五个已实现机制中选取。同一机制在一个定义中最多出现一次。服务从机制确定固定对照，并沿用两只 ETF、全部冻结来源、八个周期及四个情景。运营方使用同一准入命令和现有实例。已使用的研究 ID 只接受相同原始字节的恢复提交。

运营方可在共享实例的受保护 `config.json` 中配置 `dividend_prepare`。字段为同一安装内已准入 v1 模板的 `trial_id`、`definition_sha256`、整个模板的规范 `plan_sha256`，以及可调用准备入口且已在模板中授权的 `principals`。缺省关闭。启用后，普通研究方在该实例上提交此前已冻结的 v2 文件。

```powershell
$env:QR_BACKTEST_INSTANCE = 'reserves'
$definition = './definition.json'
$prepared = & ./ops/backtest_service/client.ps1 prepare-dividend --definition $definition | ConvertFrom-Json -DateKind String
if ($LASTEXITCODE -ne 0) { throw '研究定义登记失败' }
foreach ($p in $prepared.plans) {
    $key = "dividend-$($p.definition_sha256)"
    & ./ops/backtest_service/client.ps1 submit --trial-id $p.trial_id --definition-sha256 $p.definition_sha256 --idempotency-key $key
    if ($LASTEXITCODE -ne 0) { throw "提交失败 $($p.trial_id)" }
}
```

服务归档提交原件，原子登记整个研究的计划。重试须使用相同文件字节。同一个研究 ID 的其他文件版本返回冲突。可用 `plans --lane a_share_dividend_income` 找回计划，并沿 `status`、`result`、`verify` 取完整回执。运营方在研究结束后用 `freeze_release.py` 归档受保护计划和安装公钥。快照包含 `plans/prepared-dividend/` 的计划清单，可将其中的试验与单独留存的签名回执、归档账表核对。

## 验收与恢复

工程运行 `25f5bcbfbd9f4729892c7fa2598b4f27` 的独立现金账本核对覆盖 36 个逻辑角色对应的 31 个账户、7,533 个账户日、17,190 笔成交、2,161 条税务批次、432 条公司行动和 103,723 条持仓。17 项核对均通过。人民币金额差异阈值为 0.01 元，最大绝对差异为净值的 `6.999 × 10⁻¹⁰` 元。股息税率和目标形成日期按精确条件核对。核对器从已验签回执绑定的归档读回账本，以其中的成交价、估值价、股息金额和股息税基为输入，独立重算费用、股息税和每日现金及净值变动。行情供应商原始报价、公告原件和税务持仓批次来源属于另行核验的输入。

核对报告为 `//FNOS/backtesting_archive/quant_research/tests/independent-service-20261128/fire-cash-journal-bound-25f5bcbfbd9f4729892c7fa2598b4f27.json`，SHA-256 为 `2dadb0ad3eb7477c3b9c3908d5db46bb7cc45b4ec54c1898e7399dc6004ca877`。该报告读取既有运行，回放次数为零。[核对器](../../tests/engineering/check_fire_cash_journal.py)

旧 Python worker 签署回放和核验阶段的检查点，签名覆盖环境、构建、试验计划、运行 ID、阶段及内容摘要。续跑先验签，再复用检查点。待恢复的旧运行需使用其原安装版本及原信任配置。已签发的结果仍按各自的原版本回读验签。

上述旧 Python worker 只接受工程环境。原生数据由已登记的运营方冻结，现金分红须带可见时间。原生信号子进程只继承有限的环境变量，仍以宿主运行账户访问系统。这些独立部署要求属于当时的 Python 设计。四线当前 Rust 运行和发布要求见本文开头。恢复检查点签名保护冻结后内容的完整性。

## 本机工程部署

Rust 迁移的独立联调命令、验收证据和切换条件见 [Rust 工程入口](../../rust/backtest-service/README.md)。

现有 Python 工程服务使用 backtesting 解释器和当前 Windows 用户既有的 NAS/MySQL 配置。安装程序将代码复制到独立版本目录并校验构建摘要。归档与运行产物使用 `backtesting_archive/quant_research/tests` 下专用子目录。私钥和 bearer 文件放到操作者预先设置专属 ACL 的目录。服务配置只存 bearer 摘要。

1. 用 `release.py INSTALL --state-root PRIVATE_DIR --archive-root ENGINEERING_NAS_ROOT --port PORT` 创建全新版本，运行 `python INSTALL/host.py INSTALL initialize` 建立工程表。已有版本和批准过的同名计划如有内容冲突会拒绝覆盖。
2. 用 `admit.py INSTALL native --drafts DIR --trial-id TRIAL --task-id TASK` 登记原生信号。每个子目录提供 `definition.json`、`history.json` 和 `market-input.json`，三者以确定性字节归档回读。参考资料可由 `tests/engineering/listed_cash_fixture.py` 生成。操作员须审核实际来源与适用市场。历史复测使用 `admit.py INSTALL history --descriptors RUN.json --scope SCOPE.json --scope-sha256 SHA`，可按 `--item`、`--cohort` 选择。金融输入与历史状态来自冻结的登记引用。
3. 用 `start.ps1 -Release INSTALL -AtLogon` 在当前用户登录后运行 API 与唯一串行 worker。默认队列的任务名为 `QuantResearch-BacktestEngineering-serve`、`QuantResearch-BacktestEngineering-worker`，使用独立工程表前缀的版本按队列名区分两项任务，控制日志位于版本目录。版本指针是 `%LOCALAPPDATA%/QuantResearch/BacktestEngineering/active-release.txt`。升级先核对无待执行和运行作业，只排空、停止本服务自己的任务。旧版本继续用于复核其签发的结果。
4. 独立调用 CLI 时指定 `QR_BACKTEST_URL`、`QR_BACKTEST_TOKEN_FILE`，从安装的源目录执行 `python -m quant_research.cli backtest`。同一 Windows 用户下的研究会话共用工程身份，无法据此区分个人。正式部署需要独立运行权限、正式信任锚及中央所有写入和消费入口的准入。
5. 用 `freeze_release.py INSTALL ENGINEERING_NAS_DIR/release-evidence/NEW_NAME.zip` 保存实际安装源码、依赖版本、验签公钥和本次批准的计划字节。命令经工程中央目录归档并逐成员回读。增补计划时使用新的快照名。升级使用 `activate.ps1 -Release INSTALL`。客户端 `verify` 会在保留的本机版本中寻找与签发构建匹配的登记计划。

### 已登记的隔离 Rust 工程安装

Rust 工程安装目录包含 `qr-backtest.exe`、`config.json`、`installation.json` 和已登记的 `plans/`。构建身份是实际可执行文件 SHA-256。安装配置绑定独立 `qr_bt_eng_rust_*` 工程表前缀、经登记的 NAS 工程根及 Windows 目录身份，`work_root` 指向该根下的 `runs/`。研究端选定旧 Python 客户端安装和令牌的方式见[研究客户端](#研究客户端)。

隔离工程表由安装目录中的 `qr-backtest.exe initialize CONFIG` 建立。完成工程登记后，现有 `start.ps1 -Release INSTALL -AtLogon` 可启动该 Rust 安装的 API 与唯一 worker，调度仍通过现有 `pythonw.exe` 无窗口包装。任务名按安装前缀区分，启动器和日志保存在安装目录下。Rust 服务进程继续从既有 `MYSQL_*` 环境机制取得凭据。[后台无窗口启动](../../docs/background-no-window.md)

旧 Python 安装使用 `release.py` 和 `freeze_release.py`。Rust 新版本沿原队列通过 `activate.ps1` 切换，日常及具名实例使用原运行 ID 读历史回执。[当前在用构建及验收](../../reports/rust-backtest-migration-20261205/keyless-receipts.md)

## 查询 27 个候补的历史复测

通过原实例的 `plans` 查询历史定义。FIRE 的实例名为 `fire-reserves`，其余候补用 `reserves`。从中央当前交付或[候补验收记录](../../reports/salvage-reserves-20261129/README.md)取得运行 ID，再用 `verify` 验签。

```powershell
$env:QR_BACKTEST_INSTANCE = 'reserves'
./ops/backtest_service/client.ps1 plans --item FSTA09-03 --cohort cash_start_2026
$env:QR_BACKTEST_INSTANCE = 'fire-reserves'
./ops/backtest_service/client.ps1 plans --item FIRE49-02 --cohort cash_start_2025
```

历史查询沿用原中央任务的当前 `result_ref`。同一策略的修订版可以使用不同的股票池、基准或权益处理规则。核对定义、比较编号和周期后，再引用该格的工程签名和限制。

## 查询与复测两项历史 ETF 轮动

两项历史 ETF 轮动使用原安装 `aer-reconstruction-03` 查回执。原 Python API 与 worker 已停用。指定原安装后可查原计划，例如：

```powershell
$env:QR_BACKTEST_RELEASE_NAME = 'aer-reconstruction-03'
./ops/backtest_service/client.ps1 plans --item AER232-04 --cohort continuous
```

按返回的试验 ID 和摘要使用 `verify`。运行 ID 可从[两项 ETF 的回执索引](<//FNOS/backtesting_archive/quant_research/tests/historical-aer-reconstruction-20261128/settlement.json>)查询。移除 `Env:QR_BACKTEST_RELEASE_NAME` 即恢复默认选择。

## 将复测设为当前历史结果

### T43 原合同与开盘修订

本机趋势拾遗使用 `t43-salvage` 服务实例，端口 18769，单独队列表前缀 `qr_bt_eng_t43_salvage_`。研究终端设置 `QR_BACKTEST_INSTANCE` 后，客户端从该实例的活动版本指针读取登记计划、端口和验签信息。历史回执按签发时的已安装版本验签。安装版本下的 `serve-logs/`、`worker-logs/` 记录两个无窗口计划任务的运行日志。

操作员用已有 `census-08` 原合同的八个周期登记 T43。`$scanProof` 指向从原部署行情和代码重新生成的 Base 扫描证明。扫描只缓存与账户无关的输入，每个账户仍用自己的实际现金、持仓和成本逐日运行部署策略。

```powershell
$proofSha = (Get-FileHash -LiteralPath $scanProof -Algorithm SHA256).Hash.ToLowerInvariant()
& $python -s -B ./ops/backtest_service/admit.py $release t43-reconstruction `
  --market-release $census08 --scan-proof $scanProof --scan-proof-sha256 $proofSha
$env:QR_BACKTEST_INSTANCE = 't43-salvage'
& ./ops/backtest_service/client.ps1 plans --item T43-CROSSASSET
```

历史查询只设置 `QR_BACKTEST_INSTANCE` 或 `QR_BACKTEST_RELEASE_NAME` 中的一项。用 `plans --lane trend_following` 查询实际登记的策略，再用原运行 ID 验签。新计算按文首默认 Rust 入口派发。

原合同试验沿用原比较 ID。`t43:opening:<cohort>` 独立记录开盘修订。它使用留存的首笔成交价代理、开盘状态和方向价格带，首笔成交可得时点及盘口成交量仍待证明。每格重算候选、真实 Base、现金和去趋势对照的 12 个账户，覆盖原三类情景。原合同签发要求回放后逐表 exact 和原配对指标一致。操作员替换仅适用于原合同的已核验回执。

### 查询 TREND58 和 FIRE68 的拾遗结果

本机 `salvage` 实例登记了 TREND58 的原合同八格和开盘修订八格。`fire-salvage` 实例登记了 FIRE68-04 的八个原合同。以下命令列出各周期的试验 ID 及定义摘要。随后可使用本页的 `submit` 和 `verify` 命令。日常查看收益时从中央原任务的当前交付读取，已签发的运行也能直接按运行 ID 取回。

```powershell
$env:QR_BACKTEST_INSTANCE = 'salvage'
./ops/backtest_service/client.ps1 plans --lane trend_following
$env:QR_BACKTEST_INSTANCE = 'fire-salvage'
./ops/backtest_service/client.ps1 plans --lane bank_fire_cashflow
```

TREND58 的开盘修订作为单独版本保留。FIRE68 的准入计划绑定重新生成的候选、四个对照及真实 I9A3 输入。服务核对目标、形成回执、决策日与原合同，按每个账户的实际现金、持仓和提款执行，并比较新旧账表和配对指标。每格的签名和实际耗时见[本次拾遗报告](../../reports/salvage-trend58-fire68-20261129/README.md)。

趋势实例 `salvage` 和 `t43-salvage` 已启用回放和独立核验的行情复用。由来源复原入口或通用历史趋势载体执行的准入策略，使用冻结账户引擎 `89659f2e…` 时可通过普通提交自动使用。计划、角色及旧签名可按原入口读回。[部署验证和四格 A/B](../../reports/trend-shared-account-20261129/README.md)

### 查询 FSTA08 和 FIRE53 的拾遗结果

FSTA08-04 的本机实例是 `fsta-salvage`（18775），FIRE53-04 的是 `fire53-salvage`（18776）。下面的查询返回每个周期的试验 ID 和定义摘要，可交给同实例的 `verify` 并指定原运行 ID。读取已有结果时使用中央当前交付；要核对签名和全套账表，按本页的 `verify` 命令传入运行 ID。FSTA08 登记的是原复权份额合同，真实整股成交的资料缺口见拾遗报告。

```powershell
$env:QR_BACKTEST_INSTANCE = 'fsta-salvage'
./ops/backtest_service/client.ps1 plans --lane financial_sector_tactical_allocation
$env:QR_BACKTEST_INSTANCE = 'fire53-salvage'
./ops/backtest_service/client.ps1 plans --lane bank_fire_cashflow
```

### 历史替换命令

已结束任务的运营方可用下列命令逐任务切换。每个 `--receipt` 指向一个已成功并独立回读的服务回执，可以重复指定。首条命令验证签名、原合同、完整角色、实际归档和收益，返回当前任务与拟写版本的摘要。第二条命令只在该任务仍处于预检所见版本时写入。整组成功交付一起更新。研究客户端没有此 HTTP 操作。

```powershell
& $python -B ./ops/backtest_service/supersede.py --release $release --lane $lane --task $task --receipt $receipt
& $python -B ./ops/backtest_service/supersede.py --release $release --lane $lane --task $task --receipt $receipt --apply --expected-revision $oldRevision --expected-proposal $newRevision
```

研究库的当前交付和看板随后使用新账户的成交、净值、真实 Base 和逐格限制。冻结审阅沿原 SHA 回读。原签名未带限制字段的早期结果，在新历史结果中明确标出从原账户证据复核的限制。切换回旧版本可先用 `--rollback-to $oldRevision` 预检，再按同样的双摘要条件提交。新的研究修改和其他接替会触发版本冲突。

## 旧散件退役

`retire_results.py sources INSTALL CENSUS --sha256 SHA` 读取固定的已验证格清单，逐项核对生产 CAS 中原 `result.json` 的摘要与字节数。保存输出后，在新版本的 `admit.py history` 增加 `--retiring-results SOURCES --retiring-results-sha256 SHA`，为引用这些原结果的登记计划绑定精确的生产 CAS 对象。旧安装的计划和原金融输入沿用原字节。

待新安装已启用且生产研究会话提交接替结果后，用 `retire_results.py preflight INSTALL SOURCES --sha256 SHA` 复核重放登记、生产会话当前引用、接替结果签名和账本归档，并保存预检输出。用 `retire_results.py apply INSTALL PREFLIGHT --sha256 SHA` 执行该预检清单。工具先核对全部备份，然后只移除清单中逐项匹配的 NAS `result.json`。原路径与备份映射、接替证明和逐件回执保存在 `G:/cleanup/backtest-service-retired/<预检文件 SHA>/`，同一清单可重试。原本已缺失的路径仅记录状态。

### 拾遗候补的首次计算

趋势候补用 `reserves`、FIRE 候补用 `fire-reserves` 查询原计划和签名。下文保留原首算的合同和性能证据。

趋势的已登记原日线合同在一个回放或核验阶段内共用行情索引。FIRE 的独立年度账户按实际不同的资金账逐本审计，再为每个角色核对目标、形成记录、费用情景及评价。本次首算实验的两组都从合同规定的期初状态开始。[首算 A/B 与适用范围](../../reports/reserve-first-compute-20261130/README.md)

规则和验收范围见[开发要求](../../docs/research-framework/independent-backtest-service-requirements.md)。


## 趋势研究的整轮执行和断点恢复

新趋势任务绑定 Rust 订单计划后，`$instance` 取 `four-lane`。已有任务按原传输引用查询和收集。操作员先用原准入工具登记构建、研究定义、八个服务计划和同周期 Base，将服务传输引用和固定周期计划绑定到该任务。后续研究 agent 在仓库根目录设置 `PYTHONPATH` 为当前 checkout 的 `src`，使用下列同一入口。任务 ID 唯一决定定义、来源、角色和周期。

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
$py = 'D:/miniconda3/envs/backtesting/python.exe'
& $py -B -m ops.backtest_service.resume_trend_round --task-id $task
& $py -B -m ops.backtest_service.resume_trend_round --task-id $task --instance $instance --apply --review-output $numericReview
& $py -B -m ops.backtest_service.resume_trend_round --task-id $task --instance $instance --apply --analysis $analysis --closeout $closeout
```

第一个研究命令只查询。第二个命令补齐冻结登记、提交缺少的周期、等待独立服务并收集验签账表，最后可写出原研究目录内的数值复盘 JSON。已确认的运行映射沿用原 `service-runs.json`，冻结、派发检查、提交、轮询等待、收集、数值复盘、发布和结案会记下各次墙钟；等待与 worker 执行重叠。结案墙钟在结案返回后生成，可用原 `trend_round_timings.py` 派生读取。要先返回运行 ID 可加 `--no-wait`。进程断开后重跑同一命令，控制程序从服务原始幂等键恢复。已失败的周期返回原 run ID 和原因，进程以非零退出；操作员沿原服务流程修复。具名实例的构建、队列及回执版本须与任务一致。

`needs_economic_analysis` 表示资金结果已就绪。研究者按已有六节格式给每个比较撰写经济复盘；`needs_closeout` 表示尚需研究结论与证据引用。最后一次调用通过原研究账本发布和结案。已结案任务只需第一条查询命令即可从中央交付与签名原件找回八个运行 ID 和产物摘要。新增机制只在框架中声明并完成原准入，每轮无需编写调度程序。验证记录见[趋势编排、复用和资产池整改](../../docs/research-framework/trend-spiral-maintainability-20261204.md)。
