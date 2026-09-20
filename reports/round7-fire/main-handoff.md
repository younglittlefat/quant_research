# FIRE 接回 main 的操作说明

本轮继续同一任务 `research-45483c7bfbbf429a84db1d2fe63ee8b1`，开始时间固定为 `2026-09-19T14:49:15.135819+00:00`。父任务合入最终提交、核对 NAS 回执和独立验收后，再接回 main、撤销临时 worktree。不得新建 task、init、重新执行已有账户或成功 closeout。

## 先核对已交付的实际字节

入口是 `receipts/final-archive.json`：其中给出全量 artifacts 和 reports 的 CAS bundle、异目录回读路径、MySQL `operational_review/round7-fire` 版本，以及公共 `reference_plan_ref` / `reference_result_ref`。每个 ref 的路径只用于定位，SHA 才是原件身份；原路径退役后用 `CentralStore.resolve(sha256)` 取回。不要改写冻结定义内旧路径来迁移文件，这会改变定义 SHA 和账户身份。

`receipts/top10-summary.json` 是父文档汇总入口，按 10 个固定策略提供共同筛选窗、延长全窗、2026 年窗口的收益/风险、同 cohort Base 与国债差值。每个策略 `matrix.md` 列全 156 格；逐格六项经济解释、实际账户和原件引用在 artifacts/reviews/matrix。`matrix-summary.md` 提供可直接阅读的汇总。49 个筛选账户（含未入选者）和 1,560 格正式矩阵均应在 final-artifacts-archive 的全表回读计数中出现；这是 1,609 条账户引用，去重为 1,599 个账户身份，其中 10 个筛选账户在正式矩阵同身份复用。正式矩阵新增计算为 1,550 个，不能把引用数当作新执行数。

## 将原任务接回 main

先确认没有本轮执行进程、lease 或 pending trial，再在 `D:/git/quant-research` 使用原 Python 环境：

```powershell
$env:PYTHONPATH='D:/git/quant-research/src'
& D:/git/quant-research/.venv/Scripts/python.exe -m quant_research.cli research continue --lane bank_fire_cashflow --run-id research-45483c7bfbbf429a84db1d2fe63ee8b1
```

此操作从中心恢复原 session，仅刷新运行源码和工作目录。核对 run_id、started_at、status=active 和原 timing_path 不变；不能把 `origin_workspace` 当作待覆盖的现用目录。原全局计时文件仍在 main 的 `artifacts/research-sessions/<run_id>/timing.jsonl`，不要覆盖或重新开始。

`receipts/clock-handoff.json` 给出实际读取的每个日志原路径、SHA、main_path、是否需要迁移及缺失日志列表。先通过 SHA 把需要迁移的 worker 日志取回 main_path，已有文件必须核对相同 SHA。原 `timing-links.jsonl` 字节先保全到 CAS；main 的可写链接投影只合并现有有效 main 链接及映射后的 R7 链接，并按 `(run_id, path)` 去重。不能把同一日志的旧 worker 路径和迁移路径同时保留为有效链接，否则目录并存时会重复计时，旧目录撤销后又会形成假缺口。原主时钟不改。原 8 进程筛选中断遗留阶段的真实终止时间未知，不补造时长。

## Base 与参考集分别核对

正式研究的 deployed Base 沿用现有中央 benchmark：策略 `bank_fire_i9a3_exdiv_reentry_margin_veto`，CAS 冻结的 round6-fire/candidate_provider.py 和显式依赖模块，输入根目录 `D:/bt_shared_data/quant_research/round5-fire-snapshots-v3`，fire 身份 `07137b5c0649fba201715e44b5bc411fad36fbbff993da7f8b0ad6211f12fb18`。其原研究窗口 2022-01-04—2025-12-31。接回前已用 main 源码进行一次只读真实 prepare，得到 969 个交易日、12,855 行目标；详情见 `receipts/main-base-prepare.json`。旧 provider 路径不存在时公共加载器从 CAS 读取已冻结原件，不改 benchmark。

26×6 的长期参考集沿用 Round6 另一份完整原件：`D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4/reference-snapshot-v2`，fire 身份 `c2fc9843b01040ec3731e2a20e32334f2dc30964f3affbd5ee22afa2bf3b6807`。已冻结目标、26 个准确交易日历和 6 情景均由公共 reference plan 绑定。此前 252 个参考账户按相同身份复用；其原件仍在 Round6 NAS bundle 中。不得用正式研究短窗口覆盖长期矩阵窗口，也不必为了目录迁移重建目标。

撤销 worktree 后，再在 main 实际执行 `research task-progress --lane bank_fire_cashflow` 并只读 prepare 中央 Base。预期 N=M=R=5、research_ready=true、参考集 completed=reviewed=1812/1872，只有原国债 60 格缺失且 errors 为空，整体 ready=false。若出现目标、日历、账户或归档错误，先按 SHA 恢复缺少原件，不能通过缩短计划范围消除报错。

## 未完成事项

原国债 60 格仍是“期初全额买入”与既定 1% ADV 容量冲突，等待用户明确基准口径。继续复用已有账户，保留失败和原时钟。历史 Top10 是已暴露窗口内的对照材料，未取得新样本外、功效或正式替代资格，生产配置未改变。本轮不写 Round8。
