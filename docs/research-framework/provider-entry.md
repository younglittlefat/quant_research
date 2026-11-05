# FSTA 冻结信号入口

2026-11-05；本页对应 `quant_research_signal_runtime`。先读[框架 README](README.md)。本入口及真实 Base 已在当前 worktree 实测；正式第10轮任务已启动但无新候选账户，中央 v36 尚未采用新入口。[早期接入](../../reports/signal-limited-adoption-20261105/README.md)与[本次进展](../../reports/signal-formal-integration-20261105/README.md)分别留史。

## 职责与已验证范围

`quant_research_signals` 只生成信号；`quant_research_signal_runtime.provider` 负责冻结/读取和现有 FSTA 账户适配；`quant_research.continuity` 继续管理任务、账户身份、恢复和交付。没有新账本、服务、调度器或账户引擎。

当前只验证 FSTA 的非负权重、原调整连续单位模型、1 亿元、串行执行及冻结 cohort。10 个 FSTA08/09 定义共用一个入口。本次另验证真实 Base 的三条换股链、七项退市权益、截至2026-09-30的连续账户及2025独立现金账户；新来源、原始股数、其他年度范围仍须各自准入。工程回执不能扩权。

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

请求给 `lane/execution/window`，配置给 `item_id/role/packet_ref`；`cohort` 可显式给出或由请求窗口唯一匹配，零个/多个匹配均拒绝。角色复用同一 provider。冻结目录不可覆盖；新身份不替换旧任务原件。

`market_ref` 使用 `signal_fsta_market_v1`，声明完整 `preparation_window`、board 原件/行情、换股来源和各 cohort 的 `window/locked_source_ref`（多定义用 `locked_source_refs`）。先准备完整原始市场面板，再截 cohort；保留行身份和因果估值。每个有限来源仍执行原 FSTA 准入，不能把年度净值缩放成独立账户。

新增估值来源不再靠给代码追加 SHA 白名单：调度合同的 `valuation_policy_refs[item_id]` 显式绑定有限政策，校验已准入祖先、原单位/现金权益/持有人假设、全部旧原始报价和对应审查证据。候选 config 不能自批来源。未提供该字段时沿原有限白名单规则。本次只实现并验证此机制，没有批准当前新来源；七项报价旧历史一致也不等于全部公告审查完成。

## 已实跑的 worktree 命令

在本 worktree 根目录运行，复用既有凭据环境。`BT_ARCHIVE_ROOT` 是共享根，例如 `\\FNOS\backtesting_archive`；证据子目录由统一存储约定放在 `quant_research/tests`。

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONHASHSEED = '0'
$taskPython = 'D:/miniconda3/envs/backtesting/python.exe'
$evidenceRoot = '\\FNOS\backtesting_archive\quant_research\tests\signal-limited-adoption-20261105'
& $taskPython -B -m quant_research_signal_runtime `
  --provider (Join-Path $evidenceRoot 'provider-ceca3554b2fa.json') `
  --request (Join-Path $evidenceRoot 'request.json') `
  --workspace . `
  --output (Join-Path $evidenceRoot 'cli-agent-check.json')
```

原实跑输出为 `cli-root-fixed.json`；上例使用新输出名，存在时会拒绝覆盖。此命令通过与研究相同的 `continuity.execution.prepare` 核真实模块、冻结依赖、目标和实施声明；不创建研究任务、不回放账户、不写 PUBLIC。它拒绝其他 checkout、NAS 生产根/本地根和已有输出。没有 `skip-check` 或手填通过证书入口。

正式研究继续用原 task/continue、登记、账户和交付。新增 opt-in `efficiency_policy.execution_mode=signal_limited_serial_v1` 仅允许冻结预算内的 FSTA 普通研究原生14角色 campaign；不适用于旧补录任务。普通三情景 trial 的 run 仍要求 pool。本次尚无当前版本的完整正式派发回执，不能照抄 `purpose=engineering_fixture` 作为研究许可，也不能仅设置开关就宣布接入完成。

## 账户与恢复

`prepare` 为所选定义生成一次所有角色，`SignalFSTA` 直接消费这些目标，沿用 `FSTAResearch.replay/audit/account_jobs`。不会再次调用旧 FSTA 特征构造器。控制目标还须与原快照真实 Base exact。目标、回执、决策日、实施声明、provider/packet SHA、资金及账户窗口都进入实际身份链。

短年度账户沿用原完整历史来源支持，单列自身支持情况；本次 2025 年 11 个形成日不足独立来源资格，只证明独立起账及账表正确，不冒充新来源/PIT/OOS 证据。

中断后沿原 `validate_delivery` 或研究 continue 机制接尾部，先核成功账户再复用。已完成代表回执重复调用不准备、不回放。报告保留原 manifest 的引擎附加审计，同时以当前复核字段为准；当前失败不能被旧 passed 覆盖。不要删除原账户、覆盖冻结报告、换 run_id 或重跑 NAV 来消除恢复错误。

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

恢复使用 `research continue --lane financial_sector_tactical_allocation --run-id research-fsta-signal-20261105`，先核最新中央状态。当前待决为两只股票的行业历史修订可见口径；决定后补当前 Source、受影响市场/完整核验、中央版本与实际入口，再冻结至少5候选并交付全复盘。无需全历史重写、P3服务或重跑未受影响的75定义。
