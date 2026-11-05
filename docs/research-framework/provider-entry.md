# FSTA 冻结信号入口

2026-11-05；本页对应 `quant_research_signal_runtime`。使用前先读[框架 README](README.md)的定义、来源与纯函数约束。本入口已在当前 worktree 实测；中央正式 task/Base 尚未迁移，不表示已获默认采用资格。结果和失败见[接入报告](../../reports/signal-limited-adoption-20261105/README.md)。

## 职责与已验证范围

`quant_research_signals` 只生成信号；`quant_research_signal_runtime.provider` 负责冻结/读取和现有 FSTA 账户适配；`quant_research.continuity` 继续管理任务、账户身份、恢复和交付。没有新账本、服务、调度器或账户引擎。

当前只验证 FSTA 的非负权重、原调整连续单位模型、1 亿元、串行执行，以及冻结包内声明的 cohort。10 个 FSTA08/09 定义共用一个入口。未覆盖的退市后权益、特殊估值延续、原始股数及新来源须沿既有合同接入，不能靠沿用 `status=passed` 扩权。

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
)
provider['config'].update(item_id=candidate_id, role='candidate', cohort=cohort_name)
```

这是接入模板，变量必须来自真实研究合同，不能拿示例替代审批。`freeze` 不运行机制、不看收益；它核完整定义、函数依赖、输入与账户快照一致性，复制信号模块，冻结 packet 和 provider 字节。共享金融 runtime 仍按原身份核验。`source_refs` 的 SHA 可读不等于来源已获准。

`scope` 必须包含规则 `signal_limited_adoption_v1`、lane、`weights`、`fsta_adjusted_units`、资本、并发、准备/任务时间上限、父子进程总 RSS 上限、行数/会话数/定义数上限、容量依据、停止规则和限制。采用当前任务事前预算；不得复制本次 120 秒/4 GiB 为全项目默认阈值。入口检查预算声明及准备耗时，任务整体时钟/资源观测仍归原执行流程，不是新增自动杀进程服务。

`cohorts` 为名称到 `{start, end}` 的映射，首尾须在准入交易日历中。每个账户独立现金起账，特征仍可使用起账前已可得的预热数据。实施声明在目标生成前按原生形成日历冻结。必需资产列表可以为空，但研究合同须说明为何没有固定必需载体；不能为绕过参与检查删资产。

请求必须给 `lane/execution/window`，provider 配置必须给 `item_id/role/cohort/packet_ref`。选择角色不复制 provider 文件。冻结目录不可覆盖；更新生成新身份，旧任务继续恢复原字节。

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

正式研究继续用原 `python -m quant_research.cli research task/continue/direction/plan/claim/run`，不是本工程检查命令。本次中央 version 36、旧 Base 和来源范围仍受阻，不能照抄工程请求中的 `purpose=engineering_fixture` 去做正式研究。

## 账户与恢复

`prepare` 为所选定义生成一次所有角色，`SignalFSTA` 直接消费这些目标，沿用 `FSTAResearch.replay/audit/account_jobs`。不会再次调用旧 FSTA 特征构造器。控制目标还须与原快照真实 Base exact。目标、回执、决策日、实施声明、provider/packet SHA、资金及账户窗口都进入实际身份链。

短年度账户沿用原完整历史来源支持，单列自身支持情况；本次 2025 年 11 个形成日不足独立来源资格，只证明独立起账及账表正确，不冒充新来源/PIT/OOS 证据。

中断后沿原 `validate_delivery` 或研究 continue 机制接尾部，先核成功账户再复用。已完成代表回执重复调用不准备、不回放。报告保留原 manifest 的引擎附加审计，同时以当前复核字段为准；当前失败不能被旧 passed 覆盖。不要删除原账户、覆盖冻结报告、换 run_id 或重跑 NAV 来消除恢复错误。

工程 harness 是 `tests/engineering/signal_provider_integration.py`，支持 `freeze/validate/representative/annual`。其样本与输入仅对应本次复现；`--attempt` 使用新名称，失败保留。恢复示例使用原 `--root/--provider` 加新 attempt；不要为了演示重新执行已完成账户。旧依赖升级/恢复另由 `test_frozen_old_new_old_with_actual_provider_loader` 验证。

## 当前故障定位与下一步

| 拒绝/故障 | 处理 |
| --- | --- |
| 实际导入不在本 worktree | 启动前设置本树 `PYTHONPATH`，核 `__file__`；不改共享 editable 安装 |
| frozen runtime/environment/dependency 不符 | 依原 SHA 恢复；新版本正式迁移单独留证，不能重写旧证书 |
| request differs from frozen cohort | 核请求窗口与包内 cohort；不可把截取净值当独立账户 |
| formal Base 未绑定新 provider/cohort | 完成真实 Base 的来源、账户等价及中央版本迁移；禁止执行旧 tools 兜底 |
| finite definition/cohort 或截止期不符 | 补当前范围的来源证据及正式准入；不借旧有限许可新增候选 |
| 账户完成、报告或归档失败 | 复用原账户修交付尾部；本次恢复回放增量为 0 |

下一步先解决中央运行时/真实 Base 与截至最近完整交易日的来源接入，再执行至少 5 个不同候选、完整同 cohort 比较和全部经济复盘。当前无需再重写全历史策略、建设 P3 服务或重跑未受影响的 75 定义。
