# FSTA 冻结信号入口

2026-11-06；本页对应 `quant_research_signal_runtime`。先读[框架 README](README.md)。中央v39已接入本入口及真实Base，第10轮五候选×8cohort已完成比较和复盘，用户已批准同范围有限默认采用，原整轮超时留史。新公共批入口的整改验收见[实施记录](workflow-remediation-20261106.md)。[早期接入](../../reports/signal-limited-adoption-20261105/README.md)与[本次进展](../../reports/signal-formal-integration-20261105/README.md)分别留史。

## 职责与已验证范围

`quant_research_signals` 只生成信号；`quant_research_signal_runtime.provider` 负责冻结/读取和现有 FSTA 账户适配；`quant_research.continuity` 继续管理任务、账户身份、恢复和交付。没有新账本、服务、调度器或账户引擎。

当前范围为FSTA非负权重、原调整连续单位、1亿元、串行及冻结cohort。10个FSTA08/09迁移定义及真实Base保留原金样；当前Source准入限FSTA08-01与FSTA10五项、2020至2026-11-05的全程及逐年独立现金账户，含五换股链、七权益及两项现金权利。新来源、原始股数或超出截止期仍须各自准入。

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

## 已实跑的 worktree 命令

在本 worktree 根目录运行，复用既有凭据环境。`BT_ARCHIVE_ROOT` 是共享根，例如 `\\FNOS\backtesting_archive`；证据子目录由统一存储约定放在 `quant_research/tests`。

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

上例使用新输出名，存在时会拒绝覆盖。工程描述符及请求与当前v39金融代码一致；正式描述符`provider-execution-admitted.json`在同一packet上保留真实Base登记元数据。此命令通过与研究相同的 `continuity.execution.prepare` 核真实模块、冻结依赖、目标和实施声明；不创建研究任务、不回放账户、不写 PUBLIC。它拒绝其他 checkout、NAS生产输出根/本地输出根和已有输出。没有 `skip-check` 或手填通过证书入口。早期`cli-root-fixed.json`只证明其冻结旧版本，不能直接用当前源码重跑旧包。

正式研究沿原task/continue、登记、账户和交付。`efficiency_policy.execution_mode=signal_limited_serial_v1`仅用于有限范围的FSTA原生14角色campaign及适用父策略；旧补录和普通三情景trial仍走原pool。当前v39已实际派发；`engineering_fixture`不构成研究许可。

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

原生runner会执行task/历史/代表验证、真实Base、完整N和交付门。上例不设置私有`_ledger`来绕过门，也不另建时钟。当前任务冻结编排为NAS正式根的`dispatch_candidate.py`，配`provider-execution-admitted.json`；原`run_candidate.py`及失败尝试保留。先核同根progress/result与中央task，完成账户不重算。普通派发须给`--attempt`、`--provider`，恢复才增加`--recovery-ref`；不能用旧v37包搭配新内核。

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

`batch-freeze`所读配置含`references/formats/limitations`、`snapshot_root/source_refs/market_ref`、`scope`、`specifications`、`item_ids`、`base_config/base_metadata`、`feasibility_refs`、`output_root/account_cache`。specifications逐项提供SignalSpec的研究定义、具名mechanism、parameters、clock、roles、limitations和preparation及其参数。输入指纹、源码和环境由入口生成。旧`quant_research_signals.adapter`的准备函数现在使用`quant_research_signal_runtime.adapter`。

冻结前沿原task入口完成历史、来源及周期登记，机制与实际依赖先提交Git。Base配置使用`role=control, match_experiment=true`，元数据提供`strategy_id/reference_refs`。取得新provider后，使用batch-validate复用原代表核验API，通过原中央版本准入流程绑定真实Base和代表证据，再运行该批。request_ref引用明确的Base请求，reference_root/account来自已准入保存账户，输出归本任务NAS根。来源可见时点、截止日、模型和资本由当次合同核定。

`task-period-plan`的JSON字段为`plan_ref`。官方日历须逐自然日覆盖2020-01-01至本轮as_of所在日，实际账户截止取最近完整交易日。代表参照优先从前次已完成任务的validation_ref定位，核对其真实账户窗口和本金，Base身份参考列表可能仍指向更早的代表窗口。

来源组装配置可显式提供`retained_market_ref`。某定义全部请求cohort已有来源时，入口逐项核原窗口、截止、定义、原始报价SHA、实际执行面板身份和原估值模型准入后复用其原引用。新增定义继续使用新来源审阅。该处理保留有效Base来源的原身份，现金权利账继续逐字段exact。

feasibility_refs指向研究者填写的就绪卡。`effective_events`可预先声明实际计数或填null，由入口依据冻结评分的有效非恒定横截面计算并核对，probe单独保留。统计功效由研究者按原合同判断。

`batch-review`输入含`run_id`和`reviews`数组。每项提供`comparison_id, classification, result_ref, analysis, evidence_refs, output`，以及已有`report_ref`。`status`默认为`completed`，失败尝试明确填写`blocked`并引用其原失败交付。需要生成报告时，顶层提供`report_path/title/introduction`，每项提供`label`。analysis沿原经济复盘字段填写。已有报告与登记逐字或逐引用核对，重试接原记录。

`batch-run`复用已登记比较前核对完整定义及冻结Base provider，来源或实现不同须有相应新身份。`batch-collect`保留恢复前的`prior_attempts`及失败账户观察，重复采集会重新核证据和指标，匹配时返回原文件引用，本次耗时单列在返回值中。

同一比较先部分失败后成功时，blocked复盘单独登记为`:economic-review:blocked`，completed仍沿`:economic-review`，原失败及其分析继续保留。

当前实际只读命令示例使用已结案任务。

```powershell
& $taskPython -B -m quant_research.cli research batch-inspect `
  --lane financial_sector_tactical_allocation `
  --input '\\FNOS\backtesting_archive\quant_research\tests\signal-workflow-remediation-20261106\inspect-input.json'
```

正式派发绑定Git提交、源码字节和冻结packet。新provider的正式路径要求`source_release`。旧冻结provider按其原字节恢复。研究输出归本任务NAS目录，工程只读采集输出归NAS tests目录。

下一轮Root机械投入使用已有`research task-stage --phase root_mechanical`返回的span_id，在主动操作结束时用`research task-stage --span-id ...`关闭。等待区间单列，研究分析另记。计数、未知区间和整轮时间按整改记录R05披露。

## 账户与恢复

`prepare` 为所选定义生成一次所有角色，`SignalFSTA` 直接消费这些目标，沿用 `FSTAResearch.replay/audit/account_jobs`。不会再次调用旧 FSTA 特征构造器。控制目标还须与原快照真实 Base exact。目标、回执、决策日、实施声明、provider/packet SHA、资金及账户窗口都进入实际身份链。

短年度账户沿用原完整历史来源支持，单列自身支持情况；本次 2025 年 11 个形成日不足独立来源资格，只证明独立起账及账表正确，不冒充新来源/PIT/OOS 证据。

中断后沿原 `validate_delivery` 或研究 continue 机制接尾部，先核成功账户再复用。已完成代表回执重复调用不准备、不回放。报告保留原 manifest 的引擎附加审计，同时以当前复核字段为准；当前失败不能被旧 passed 覆盖。不要删除原账户、覆盖冻结报告、换 run_id 或重跑 NAV 来消除恢复错误。

金融内核修复后，不能把旧成功账户改标为新版本。当前换股合并卖出尾差修复由 `continuity/campaign_recovery.py` 限定原/新内核SHA、原失败、完全相同的研究定义/来源/资金/角色及已保存manifest；公共 `run_campaign(..., execution_recovery_ref=proof_ref)` 在独立恢复目录登记新计划，保留成功账户的原NI和字节，仅缺失账户使用新身份。原失败与恢复比较关联同一要求，两个尝试都须复盘。该入口仅支持这一已验证的修复对，不是任意跨版本复用开关；普通新研究无需此参数。正反例见 `tests/test_campaign_execution_recovery.py`，正式采用状态以本轮报告为准。

优先读取公开 `prepare` 返回的完整依赖回执。直接核依赖时，`provider_dependencies` 必须进入并正常退出 `with` 后才读取回执；只创建context manager没有执行检查，在块内取长度也尚未得到最终计数。

工程 harness 是 `tests/engineering/signal_provider_integration.py`，支持原 `freeze/validate/representative/annual` 及真实 Base 的 `freeze_base/validate_base/representative_base/audit_base`；原2025现金起账用 `freeze_annual_base/audit_annual_base`。两个audit入口读取原保存账户，核6角色、目标/执行/估值身份和完整N，回放为0，不是新七步代表回执。冻结版本也绑定market引用与cohort，避免不同输入撞到同一目录。`--attempt`不覆盖失败；不要为演示重算成功账户。旧依赖old→new→old另有实际加载测试。

原2025来源包装已按原SHA `8d515652…` 和10607字节恢复，原引用可从NAS解析。恢复保留日期、路径字面量、引用字段顺序及CRLF；仅语义相似不能冒称原件。行政配置曾把嵌套引用排序，不能直接拿其字段顺序重新序列化。该恢复不扩大原有限定义/cohort许可；同一Base多个角色引用同一manifest时按内容身份去重，不能当作多个账户。

研究启动若仅写出 `history.json/timing.jsonl` 后失败，可在原 task 的 `--input` 中指定 `recover_start: true` 并给原 `--run-id`。入口核原历史、时钟及中央尚无该任务；保留首个时间。中央已有任务必须 continue；其他半完成状态拒绝猜测恢复。第10轮实际按此规则恢复，未重置时钟。

## 当前故障定位与下一步

| 拒绝/故障 | 处理 |
| --- | --- |
| 实际导入不在本 worktree | 启动前设置本树 `PYTHONPATH`，核 `__file__`；不改共享 editable 安装 |
| frozen runtime/environment/dependency 不符 | 依原 SHA 恢复；新版本正式迁移单独留证，不能重写旧证书 |
| request differs from frozen cohort | 核请求窗口与包内 cohort；不可把截取净值当独立账户 |
| formal Base 未绑定新 provider/cohort | 完成真实 Base 的来源、账户等价及中央版本迁移；禁止执行旧 tools 兜底 |
| finite definition/cohort 或截止期不符 | 补当前范围的来源证据及正式准入；不借旧有限许可新增候选 |
| membership source changed | 保留旧版本；先明确修订何时可见及 Base 口径，不追溯改写历史，不忽略修订冒充最新来源 |
| 账户完成、报告或归档失败 | 复用原账户修交付尾部；本次恢复回放增量为 0 |

先查中央任务状态。未完成时使用 `research continue --lane financial_sector_tactical_allocation --run-id research-fsta-signal-20261105`，保留原开始时间与成功账户；已结案则从原closeout接续历史，按新授权创建下一task，不能重开本轮时钟。新候选/截止期须冻结自己的定义、Source、周期和provider，旧包不是无限范围许可。工程4小时超时保留；正式8小时按原整轮计时判定。未受影响的75定义不重跑。

结案的普通需求/README只登记用途、状态、SHA和Git保留理由，不自动归档其正文；实际作为冻结输入显式传入的文档，以及本任务经济复盘等研究报告仍随证据归档。该边界由`continuity.documents.collect_documents`及定向用例约束。
