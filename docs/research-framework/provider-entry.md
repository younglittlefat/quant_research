# FSTA 冻结信号入口

2026-11-06。本页对应 `quant_research_signal_runtime`。先读[框架 README](README.md)。中央v41已接入c63529bb6源码，真实Base六表exact及正式准入通过，第11轮五候选×8cohort、584账户与40份复盘完成。候选执行版本为69a3342f3，c63529bb6补齐周期编号衔接并完成新版代表接入。用户已批准同范围有限默认采用。公共入口验收与效率缺口见[实施记录](workflow-remediation-20261106.md)，实际输入和结论见[第11轮报告](../../reports/research-fsta-workflow-20261106/README.md)。[早期接入](../../reports/signal-limited-adoption-20261105/README.md)与[前轮进展](../../reports/signal-formal-integration-20261105/README.md)分别留史。

## 职责与已验证范围

`quant_research_signals` 只生成信号；`quant_research_signal_runtime.provider` 负责冻结/读取和现有 FSTA 账户适配；`quant_research.continuity` 继续管理任务、账户身份、恢复和交付。没有新账本、服务、调度器或账户引擎。

当前范围为FSTA非负权重、原调整连续单位、1亿元、串行及冻结cohort。10个FSTA08/09迁移定义及真实Base保留原金样。v41任务provider绑定FSTA11五项与FSTA10-02控制代表的有限来源、2020至2026-11-05的全程及逐年独立现金账户，含五换股链、七权益及两项现金权利。历史FSTA08-01及FSTA10其他定义按原冻结版本恢复。新候选来源、原始股数或超出截止期须各自准入。

## 冻结一个候选批次

先按 lane 合同完成历史阅读和来源准入，冻结完整 `Experiment` 与 `SignalSpec`。定义、纯机制、参数属于候选；下列公共流程不得逐策略复制。

```python
from quant_research_signal_runtime.provider import freeze

# specs/view 由公开信号 API 构建；尚未运行目标或收益。
provider = freeze(
    specs, view,
    snapshot_root=admitted_snapshot_directory,
    scope=frozen_scope,
    destination=new_frozen_directory,
    source_refs=admitted_source_references,
    cohorts=frozen_cohort_windows,
    required_instruments=required_instruments,
    market_ref=admitted_market_reference,  # 真实 Base 的执行/估值来源，不是可选省略的特殊权益
)
provider['config'].update(item_id=candidate_id, role='candidate', cohort=cohort_name)
```

这是接入模板，变量必须来自真实研究合同，不能拿示例替代审批。`freeze` 不运行机制、不看收益；它核完整定义、函数依赖、输入与账户快照一致性，复制信号模块，冻结 packet 和 provider 字节。共享金融 runtime 仍按原身份核验。`source_refs` 的 SHA 可读不等于来源已获准。

`scope` 必须包含规则 `signal_limited_adoption_v1`、lane、`weights`、`fsta_adjusted_units`、资本、并发、准备/任务时间上限、父子进程总 RSS 上限、行数/会话数/定义数上限、容量依据、停止规则和限制。采用当前任务事前预算；不得复制本次 120 秒/4 GiB 为全项目默认阈值。入口检查预算声明及准备耗时，任务整体时钟/资源观测仍归原执行流程，不是新增自动杀进程服务。

`cohorts` 为名称到 `{start, end}` 的映射，首尾须在准入交易日历中。每个账户独立现金起账，特征仍可使用起账前已可得的预热数据。实施声明在目标生成前按原生形成日历冻结。必需资产列表可以为空，但研究合同须说明为何没有固定必需载体；不能为绕过参与检查删资产。

当前研究沿用公共 `period_coverage.POLICY`：2020～冻结截止年的每年独立现金账户，加一个2020起的连续账户；另从原账计算逐年切片、按月滚动12/36个月及事前冻结的阶段分析。切片继承持仓，不能冒充新起账。本轮2026只有1月5日至11月5日；三个阶段为2020～2022、2023～2024、2025～截止日。FSTA另保留2023至截止日和最近两年比较；旧资格条件的2017～2019缺失仍明列，不能填零或称完整晋级通过。每个候选、Base及必要控制必须使用同一周期清单；账户身份、实际日历和经济复盘都要核对，不能仅检查计划里有八个名称。

请求给 `lane/execution/window`，配置给 `item_id/role/packet_ref`；`cohort` 可显式给出或由请求窗口唯一匹配，零个/多个匹配均拒绝。角色复用同一 provider。冻结目录不可覆盖；新身份不替换旧任务原件。

`market_ref` 使用 `signal_fsta_market_v1`，声明完整 `preparation_window`、board 原件/行情、换股来源和各 cohort 的 `window/locked_source_ref`（多定义用 `locked_source_refs`）。先准备完整原始市场面板，再截 cohort；保留行身份和因果估值。每个有限来源仍执行原 FSTA 准入，不能把年度净值缩放成独立账户。

新增估值来源由调度合同的 `valuation_policy_refs[item_id]` 绑定有限政策，核祖先、原单位/现金权益/持有人假设、全部旧报价和审查证据；候选config不能自批。当前Source已准入，仍保留历史可见性、陈旧报价及公告覆盖限制。行业修订遵用户批准的留存版本可见口径；默认无版本输入仍拒绝追溯变化，不能借可选参数自行改变历史Base。

provider及packet引用用 `provider.reference(path)`，包括 `bytes`；普通task的 `session.reference`只有path/SHA，不能直接充作该接口的完整引用。`SignalBundle`角色输出在`targets`，不是`weights`。这两个边界已有本轮失败记录，不再用临时脚本猜字段。

`RunStore.freeze(name, payload)`返回规范化内容哈希。调用后用`provider.reference(root/name)`生成CLI的`input_ref`，其path、文件SHA和bytes均来自实际保存文件。第11轮第五项复盘曾误把该返回值用作引用，原失败请求与纠正输入均保留。可直接参考该任务已实跑的review-input-FSTA11-05-corrected.json格式，候选数据与研究判断仍由本轮研究者填写。

## 第10轮历史接入命令

本节供按第10轮冻结源码恢复原证据。新研究使用下节公共批入口，第11轮实际JSON见其研究根。

在仓库根目录（main）运行，复用既有凭据环境。`BT_ARCHIVE_ROOT` 是共享根，例如 `\\FNOS\backtesting_archive`；证据子目录由统一存储约定放在 `quant_research/tests`。

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONHASHSEED = '0'
$taskPython = 'D:/miniconda3/envs/backtesting/python.exe'
$evidenceRoot = '\\FNOS\backtesting_archive\quant_research\tests\signal-limited-adoption-20261105\formal-integration\execution-recovery'
$formalRoot = '\\FNOS\backtesting_archive\quant_research\research\research-fsta-signal-20261105'
& $taskPython -B -m quant_research_signal_runtime `
  --provider (Join-Path $formalRoot 'provider-execution-recovery.json') `
  --request (Join-Path $evidenceRoot 'representative-request.json') `
  --workspace . `
  --output (Join-Path $evidenceRoot 'cli-agent-check.json')
```

上例使用新输出名，存在时会拒绝覆盖。工程描述符及请求与该轮v39金融代码一致；正式描述符`provider-execution-admitted.json`在同一packet上保留真实Base登记元数据。此命令通过与研究相同的 `continuity.execution.prepare` 核真实模块、冻结依赖、目标和实施声明；不创建研究任务、不回放账户、不写 PUBLIC。它拒绝其他 checkout、NAS生产输出根/本地输出根和已有输出。没有 `skip-check` 或手填通过证书入口。早期`cli-root-fixed.json`只证明其冻结旧版本，不能直接用当前源码重跑旧包。

正式研究沿原task/continue、登记、账户和交付。`efficiency_policy.execution_mode=signal_limited_serial_v1`仅用于有限范围的FSTA原生14角色campaign及适用父策略；旧补录和普通三情景trial仍走原pool。第10轮v39及第11轮v40已实际派发；`engineering_fixture`不构成研究许可。

真实Base配置为`role='control', match_experiment=True`，按实际候选选择对应有限Source，仍逐定义核控制目标与真实Base exact。候选配置必须去掉`match_experiment`。同一cohort的Base只有在源、目标、回执、费用、时点等实际账户身份相同后才能别名复用。

```python
from quant_research.continuity.execution import prepare
from quant_research.continuity.session import session_scope
from quant_research.runner import run_campaign

# 原task已continue，period plan、来源、代表验证和真实Base已登记。
# request带实际mandate/experiment/window/constraints/execution/runtime；
# candidate_provider为同一冻结packet的候选配置，feasibility来自实际来源探针。
with session_scope(ledger):
    prepared = prepare(candidate_provider, request, workspace, role='candidate')
    run_campaign(prepared['adapter'], cohort_output,
                 feasibility=feasibility, account_cache=task_account_cache)
# 原session.economic_review + record_deliveries完成复盘；task-progress核完整分母。
```

原生runner会执行task/历史/代表验证、真实Base、完整N和交付门。上例不设置私有`_ledger`来绕过门，也不另建时钟。第10轮归档编排为其NAS根的`dispatch_candidate.py`及更早`run_candidate.py`，仅用于原轮次追溯。第11轮实际派发通过下节batch-run，恢复沿同一公开入口及原比较身份处理。

## 公共批入口

新批入口由 `quant_research.cli research` 提供，Python接口位于 `quant_research_signal_runtime.workflow`。每个操作的 `--input` 都是JSON参数，引用包含实际path、sha256及接口要求的bytes。

| action | JSON参数 | 结果 |
| --- | --- | --- |
| `batch-market` | `run_id, input_ref, output` | 从明确的有限来源审阅及原冻结来源组装市场、定义级估值政策，沿原Source核验器继续准入 |
| `batch-freeze` | `run_id, input_ref, destination` | 冻结provider与批计划，返回`plan_ref`和`provider_ref` |
| `batch-validate` | `plan_ref, request_ref, output, reference_root, reference_account`，可选`cost, delay` | 真实Base沿原七步代表账户核验及归档回读，返回可用于task-validation的引用 |
| `batch-run` | `plan_ref`，可选`item_ids` | 按原任务继续候选与cohort，核完成账户并补缺失阶段 |
| `batch-inspect` | `run_id`，可选`item_ids` | 读取中央矩阵、恢复关系及保存账户，返回逐cohort状态 |
| `batch-collect` | `run_id, output`，可选`item_ids` | 从原账户生成指标JSON，包含年度、连续和原周期分析 |
| `batch-review` | `run_id, input_ref` | 生成研究者填写的复盘报告并调用原登记接口，已有登记按引用复核 |
| `batch-review-template` | `run_id, collection_ref, output_root, destination`，可选`item_ids, report_path` | 从已登记campaign与保存采集写复盘输入草稿：编号、分类、result_ref、evidence_refs和输出路径由入口给出，六个analysis段留空，未填写的草稿会被batch-review拒绝；facts列出采集中的收益差、情景、对照、费用、ADV、阶段/滚动窗口及个股盈亏差，原单位，不新增指标 |
| `batch-freeze-template` | `run_id, input_ref, destination, batch_destination` | 从研究者草稿（Base编号、候选声明/定义/就绪卡、`scope.budget_basis`）及`batch-market`结果写`batch-configuration.json`和`freeze-input.json`：共用字段取自模板provider，输入引用取自组装快照并带bytes；候选缺定义字段或沿用模板的公式/假设即拒绝；产物须通过batch-freeze检查 |
| `batch-representative-template` | `run_id, plan_ref, reference_run_id, destination, output, reason, authorization_ref`，可选`cohort, cost, delay` | 写batch-validate输入、Base请求、候选mandate及revise输入。参照账户自动定位：参照任务validation回执中须恰有一个账户同cohort、同本金且使用冻结市场中该Base定义的估值来源；否则列出各账户窗口及其来源对应的定义编号 |

金融身份变化后，lane 的生效版本用 `research lane-readmit` 重新准入，不再写一次性脚本。

- **调用。**
  - 可选先 `{"mode":"restore","spec_ref":…,"output":新目录}`：冻结 provider 按绝对路径读取的文件若在已删除的本地文件夹中，按其引用的 SHA 从 CAS（或 main 中逐字节相同的副本）放回原路径，逐个核对并记入 `restored-files.json`；遇到没有 SHA 引用的缺失文件即停止。
  - 再 `{"mode":"verify","spec_ref":…,"authorization_ref":…,"output":新目录}`：做核验并归档，不改中央。
  - 最后 `{"mode":"revise","output":同一目录,"reason":…}`：复核门槛以来没有变化后 revise，并要求预检通过。
- **spec**（`lane_readmission_spec_v1`）选三种方法之一：
  - `cached`：适用于代表账户身份不依赖改动代码的 lane。给出 `request_ref, preparation_ref, role, tables`。禁止重放；同一 mandate。可选：
    - `preload`：冻结 provider 需先加载的模块；
    - `restore_accounts: true`：保存账户与独立副本都在已删除的本地文件夹时，按 manifest SHA 从 CAS 恢复到证据目录；
    - `carry_implementation_check: true`：原 campaign 计划形成的实施检查在 prepare 中不再形成时沿用保存身份中的值；其余身份字段仍须全等，参与检查在保存账表上重跑；
    - `environment_transition: "process_field_added"`：版本登记早于环境 `process` 字段时，只允许多出该字段，其他环境字段仍须全等。
  - `replay`：给出 `freeze_plan_ref, base_request_ref, representative_ref`。按原批输入重冻 Base provider，packet 只允许 runtime、environment、release 与代码绑定不同；Base 账户重放后与上次代表逐表 exact；mandate 只换 Base provider 绑定。
    - 生效 Base provider 已是上一次 replay 重冻的结果、没有冻结计划持有它时，另给 `previous_readmission: {spec_ref, candidate_mandate_ref, result_ref}`：上一次须以同一冻结计划 replay、已 revise，且其候选 mandate 的 Base provider 等于生效的那个；`base_request_ref` 与 `representative_ref` 取上一次的输出。
  - `rerun`：适用于不能重冻的旧冻结 provider，且代表账户身份依赖改动代码。给出 `request_ref`（runtime 与 mandate 等于生效版本）、`preparation_ref`、`representative_ref`（生效版本的代表）、`role`，可选 `target_direction`、`implementation_check: "recompute_from_request"`。同一 mandate 与 provider，在当前代码上真实重放代表账户；身份只允许 `computation_files` 中已改的文件不同，各表与保存账表 exact。
    - 生效代表来自更早一次 cached 或 rerun（不是该准备的原始 Base 账户）时，另给 `previous_readmission: {spec_ref, result_ref}`：上一次须同一 lane、同一 `preparation_ref`、已 revise，且登记的代表就是本次的 `representative_ref`；重放身份与该代表相比只允许已改代码不同。
    - `implementation_check: "carry_from_previous"`：与 cached 的 `carry_implementation_check` 相同，原 campaign 计划形成的实施检查在保存请求中不再形成时沿用代表身份中的值，参与检查在重放账表上重跑。
- **拒绝条件。** 有 lease 或待定试验、src 未提交、环境与生效版本不同、runtime 未变化，都会在任何工作之前拒绝。
- **运行环境。** 须在该 lane 版本登记的环境下运行：
  - FSTA、EMN、趋势：`PYTHONHASHSEED=0`；
  - AER、FIRE：`PYTHONHASHSEED=20261020`，数值线程为 1；
  - AER、趋势、FIRE 的冻结 provider 还要把 `tools\research\all-lane-period-coverage-20261006` 加入 `PYTHONPATH`。

每个`batch-*`在调用接口前先运行`quant_research_signal_runtime.batch_inputs`检查：参数名（如把`plan_ref`写成`ref`会给出正确名称）、引用是否指向该文件（把RunStore.freeze返回的内容哈希当文件sha256会单独指出）、bytes、冻结配置键及Base设置、就绪卡、具名函数、输出目录已存在、代表参照与请求cohort/本金、复盘六段与报告来源。全部问题一次列出，不加载数据面板、不派发账户、不写中央。派发前也可单独检查，引用用`ref`生成，缺bytes且SHA正确的旧引用用`resolve`补齐，替代手写哈希代码：

```powershell
& $taskPython -B -m quant_research_signal_runtime.batch_inputs check --action batch-freeze --input freeze-args.json
& $taskPython -B -m quant_research_signal_runtime.batch_inputs ref PATH [PATH ...]
& $taskPython -B -m quant_research_signal_runtime.batch_inputs resolve --input old.json --output new.json
& $taskPython -B -m quant_research_signal_runtime.batch_inputs input --output run-ITEM.json --action batch-run plan_ref=@batch\batch.json 'item_ids=["ITEM"]'
```

`input`把`KEY=VALUE`写成命令输入，`@PATH`生成path/sha256/bytes引用，其他值按JSON解析；带`--action`时先过同一检查，失败不写文件。

## 收尾命令

`quant_research_signal_runtime.closeout`替代手写的归档回读、临时文件清理和收尾输入。只移动、不删除；所有输出文件已存在即拒绝。

| 命令 | 作用 |
| --- | --- |
| `archive-readback --root DIR [--root DIR] --readback-root DIR --receipt FILE` | 先核对象表含`byte_size`，沿`freeze_tree/restore_tree`归档并逐文件核bytes/SHA，回执登记并回读 |
| `cleanup-plan --spec FILE` | spec含`sources`（root、manifest、label，可选首级成员`members`）、`destination_root`、`plan_path`及可选`guard_files/guard_terms`；只映射已归档manifest中且bytes/SHA一致的文件，目标须为`D:\cleanup`下新目录，活动配置提到成员即拒绝 |
| `cleanup-move --plan FILE` | 先全量核路径，再移动；中断后重跑只接未移动文件，写`*-move-receipt.json` |
| `cleanup-verify --plan FILE` | 核源已移走、目标SHA一致，写`*-complete.json`，三份回执经`archive_evidence`归档 |
| `timing --session FILE --output FILE` | 读取任务投影（含`record`外层）并用原聚合器写计时摘要 |
| `closeout-template --session FILE --root DIR --output FILE` | 收集根目录json/log/xml、`--file`、归档回执所列manifest及早前计时日志为evidence_refs，列出自基线以来改动的docs；结论和文档用途由研究者填写，空值会被closeout拒绝 |
| `doc-links FILE.md ...` | 列出不存在的相对链接 |

`batch-freeze`所读配置含`references/formats/limitations`、`snapshot_root/source_refs/market_ref`、`scope`、`specifications`、`item_ids`、`base_config/base_metadata`、`feasibility_refs`、`output_root/account_cache`。specifications逐项提供SignalSpec的研究定义、具名mechanism、parameters、clock、roles、limitations和preparation及其参数。输入指纹、源码和环境由入口生成。旧`quant_research_signals.adapter`的准备函数现在使用`quant_research_signal_runtime.adapter`。

冻结前沿原task入口完成历史、来源及周期登记，机制与实际依赖先提交Git。Base配置使用`role=control, match_experiment=true`，元数据提供`strategy_id/reference_refs`。取得新provider后，使用batch-validate复用原代表核验API，通过原中央版本准入流程绑定真实Base和代表证据，再运行该批。request_ref引用明确的Base请求，reference_root/account来自已准入保存账户，输出归本任务NAS根。来源可见时点、截止日、模型和资本由当次合同核定。

`task-period-plan`的JSON字段为`plan_ref`。官方日历须逐自然日覆盖2020-01-01至本轮as_of所在日，实际账户截止取最近完整交易日。代表参照用`batch-representative-template`从前次已完成任务的validation_ref定位，入口核对账户窗口、本金及定义级来源；Base身份参考列表可能仍指向更早的代表窗口，不作参照来源。

普通研究的周期strategy_ids可使用公开批入口的候选编号。周期核验从已登记campaign的原冻结定义解析经济身份，同时核plan_ref字节、campaign哈希、comparison_id及定义哈希，要求编号与经济定义一对一。同号不同定义、多个编号重复一个经济定义或同时列编号与其哈希均拒绝。原规范化定义哈希清单继续直接核验。历史补录沿其专门来源绑定规则处理，相关用例见test_period_coverage.py。

来源组装配置可显式提供`retained_market_ref`。某定义全部请求cohort已有来源时，入口逐项核原窗口、截止、定义、原始报价SHA、实际执行面板身份和原估值模型准入后复用其原引用。新增定义继续使用新来源审阅。该处理保留有效Base来源的原身份，现金权利账继续逐字段exact。

feasibility_refs指向研究者填写的就绪卡。`effective_events`可预先声明实际计数或填null，由入口依据冻结评分的有效非恒定横截面计算并核对，probe单独保留。统计功效由研究者按原合同判断。

`batch-review`输入可由`batch-review-template`生成后只填写analysis。输入含`run_id`和`reviews`数组。每项提供`comparison_id, classification, result_ref, analysis, evidence_refs, output`，以及已有`report_ref`。`status`默认为`completed`，失败尝试明确填写`blocked`并引用其原失败交付。需要生成报告时，顶层提供`report_path/title/introduction`，每项提供`label`。analysis沿原经济复盘字段填写。已有报告与登记逐字或逐引用核对，重试接原记录。

`batch-run`复用已登记比较前核对完整定义及冻结Base provider，来源或实现不同须有相应新身份。`batch-collect`保留恢复前的`prior_attempts`及失败账户观察，重复采集会重新核证据和指标，匹配时返回原文件引用，本次耗时单列在返回值中。

同一比较先部分失败后成功时，blocked复盘单独登记为`:economic-review:blocked`，completed仍沿`:economic-review`，原失败及其分析继续保留。

结案依据task-progress的ready、period_coverage及最终closeout回执。CLI退出成功表示报告生成完成，仍须读取这些判定字段。

当前实际只读命令示例使用已结案任务。

```powershell
& $taskPython -B -m quant_research.cli research batch-inspect `
  --lane financial_sector_tactical_allocation `
  --input '\\FNOS\backtesting_archive\quant_research\research\research-fsta-workflow-20261106\inspect-input.json'
```

正式派发绑定Git提交、源码字节和冻结packet。新provider的正式路径要求`source_release`。旧冻结provider按其原字节恢复。研究输出归本任务NAS目录，工程只读采集输出归NAS tests目录。

下一轮Root机械投入使用已有`research task-stage --phase root_mechanical`返回的span_id，在主动操作结束时用`research task-stage --span-id ...`关闭。等待区间单列，研究分析另记。计数、未知区间和整轮时间按整改记录R05披露。

## 账户与恢复

`prepare` 为所选定义生成一次所有角色，`SignalFSTA` 直接消费这些目标，沿用 `FSTAResearch.replay/audit/account_jobs`。不会再次调用旧 FSTA 特征构造器。控制目标还须与原快照真实 Base exact。目标、回执、决策日、实施声明、provider/packet SHA、资金及账户窗口都进入实际身份链。

短年度账户沿用原完整历史来源支持，单列自身支持情况。早期2025工程代表的11个形成日提供独立起账及账表正确性证据，独立来源资格仍须单独判断。第11轮各周期的实际形成及执行数记录在对应metrics与复盘中。

中断后沿原 `validate_delivery` 或研究 continue 机制接尾部，先核成功账户再复用。已完成代表回执重复调用不准备、不回放。报告保留原 manifest 的引擎附加审计，同时以当前复核字段为准；当前失败不能被旧 passed 覆盖。不要删除原账户、覆盖冻结报告、换 run_id 或重跑 NAV 来消除恢复错误。

金融内核修复后，不能把旧成功账户改标为新版本。当前换股合并卖出尾差修复由 `continuity/campaign_recovery.py` 限定原/新内核SHA、原失败、完全相同的研究定义/来源/资金/角色及已保存manifest；公共 `run_campaign(..., execution_recovery_ref=proof_ref)` 在独立恢复目录登记新计划，保留成功账户的原NI和字节，仅缺失账户使用新身份。原失败与恢复比较关联同一要求，两个尝试都须复盘。该入口仅支持这一已验证的修复对，不是任意跨版本复用开关；普通新研究无需此参数。正反例见 `tests/test_campaign_execution_recovery.py`，正式采用状态以本轮报告为准。

优先读取公开 `prepare` 返回的完整依赖回执。直接核依赖时，`provider_dependencies` 必须进入并正常退出 `with` 后才读取回执；只创建context manager没有执行检查，在块内取长度也尚未得到最终计数。

工程 harness 是 `tests/engineering/signal_provider_integration.py`，支持原 `freeze/validate/representative/annual` 及真实 Base 的 `freeze_base/validate_base/representative_base/audit_base`；原2025现金起账用 `freeze_annual_base/audit_annual_base`。两个audit入口读取原保存账户，核6角色、目标/执行/估值身份和完整N，回放为0，不是新七步代表回执。冻结版本也绑定market引用与cohort，避免不同输入撞到同一目录。`--attempt`不覆盖失败；不要为演示重算成功账户。旧依赖old→new→old另有实际加载测试。

原2025来源包装已按原SHA `8d515652…` 和10607字节恢复，原引用可从NAS解析。恢复保留日期、路径字面量、引用字段顺序及CRLF；仅语义相似不能冒称原件。行政配置曾把嵌套引用排序，不能直接拿其字段顺序重新序列化。该恢复不扩大原有限定义/cohort许可；同一Base多个角色引用同一manifest时按内容身份去重，不能当作多个账户。

研究启动若仅写出 `history.json/timing.jsonl` 后失败，可在原 task 的 `--input` 中指定 `recover_start: true` 并给原 `--run-id`。入口核原历史、时钟及中央尚无该任务；保留首个时间。中央已有任务必须 continue；其他半完成状态拒绝猜测恢复。第10轮实际按此规则恢复，未重置时钟。

## 当前故障定位与下一步

| 拒绝/故障 | 处理 |
| --- | --- |
| 实际导入不在本 checkout | 启动前设置本树 `PYTHONPATH`，核 `__file__`；不改共享 editable 安装 |
| frozen runtime/environment/dependency 不符 | 依原 SHA 恢复；新版本正式迁移单独留证，不能重写旧证书 |
| request differs from frozen cohort | 核请求窗口与包内 cohort；不可把截取净值当独立账户 |
| formal Base 未绑定新 provider/cohort | 完成真实 Base 的来源、账户等价及中央版本迁移；禁止执行旧 tools 兜底 |
| finite definition/cohort 或截止期不符 | 补当前范围的来源证据及正式准入；不借旧有限许可新增候选 |
| membership source changed | 保留旧版本；先明确修订何时可见及 Base 口径，不追溯改写历史，不忽略修订冒充最新来源 |
| 账户完成、报告或归档失败 | 复用原账户修交付尾部；本次恢复回放增量为 0 |

先查中央任务状态。第11轮run_id为`research-fsta-workflow-20261106`，仍有未完成尾部时对该原task调用continue；已结案则从其closeout接续历史，按新授权创建下一task。新候选和截止期须冻结自己的定义、Source、周期和provider。旧超时记录保留，正式8小时按当轮完整时钟判定，受影响验证范围由实际依赖确定。

结案的普通需求/README只登记用途、状态、SHA和Git保留理由，不自动归档其正文；实际作为冻结输入显式传入的文档，以及本任务经济复盘等研究报告仍随证据归档。该边界由`continuity.documents.collect_documents`及定向用例约束。
