# 优化后固定任务独立验证

2026-09-16，独立 `gpt-5.6-sol / xhigh` agent 在
`D:/git/quant-research-worktrees/efficiency-after` 完成固定 AER 工程重放。
本报告只记录优化后 worktree 的实测，不读取或比较优化前 agent 的结果。
本次是历史诊断重放，没有创建经济试验、写 lane 事件、改变样本暴露、统计确认、
研究结论、部署资格或生产信号。

## 冻结身份

| 项目 | 实际值 |
|---|---|
| Git 分支 | `codex/efficiency-after` |
| Git 提交 | `e76bf27ebd8e8a9fb3e6dfbaf931ab5637f8fe62` |
| 公共驱动 SHA256 | `cf7dc0a5bc20c7d1fc31721c3c88c1f8cd2164efebce5d43a5dd85082c3ea953` |
| 公共协议 raw SHA256 | `5fe45fc91f6e82aa47996942c697f487aaaabf3790a4ae294e05b7ca1d46c418` |
| 公共协议 canonical content | `dead4e950d8ce8e81ac97040769220a02521d5c34ad7cee56bf0367a02b64752` |
| 运行编号 | `efficiency-after-20260916` |
| 唯一 operational key | `cross_lane/efficiency-after-20260916` |

实际解释器为 `D:/git/quant-research/.venv/Scripts/python.exe`；源码导入来自本
worktree 的 `src`，工具导入来自本 worktree 的 `tools`。所有 Python 进程显式使用
UTF-8、`-B`，且固定任务开始前确认环境中没有 `QR_RESEARCH_CONTEXT`。

## 结果与完整性

默认 `run` 在全新 `after-001` 中一次完成，进程退出码为 0。

| 检查 | 冷端 | 热端 | 结果 |
|---|---:|---:|---|
| 账户任务／唯一账户 | 36 / 36 | 36 / 36 | 通过 |
| 新计算 | 36 | 0 | 通过 |
| 共享缓存复用 | 0 | 36 | 通过 |
| replay 事件 | 36 | 0 | 通过 |
| 当前账户审计 | 36 | 36 | 通过 |
| 历史账户精确匹配 | 36 | 36 | 通过 |
| 历史账表精确比较 | 252 | 252 | 通过 |
| `item_id` 身份列校验及派生映射 | 144 | 144 | 通过 |

两个 worker 的36个账户 ID 集合相同。每侧均有36份 manifest 和252张 Parquet
账表；相对文件集合相同，288/288 个对应文件逐字节相同。协议要求的金额、净值、
持仓、费用、日期、dtype 和索引精确比较由固定驱动通过；只映射每个 item 自身绑定
account identity 的派生列。最终报告含18行候选／真实 Base 配对经济结果。

固定输入核验每个 worker 均覆盖21个引用、1个539文件快照及192,722,493字节。
两项候选的4个 provider 角色均从声明 SHA 的冻结入口和依赖加载；continuity runner、
account runner、storage 和 evaluation 均来自本 checkout。冷、热 worker 的运行身份
SHA 均为 `c2b26b4eace7711e1a6e2b0680e4c7cc9be8d955f55241dfc9c959370cb00475`。

## 实测时间与 CPU

公共驱动的完整 orchestration task 为 230.963811 秒。下列阶段为 inclusive span；
父子阶段不相加，CPU 只表示记录该阶段的进程范围。

| 阶段 | wall 秒 | CPU 秒 | 计数／说明 |
|---|---:|---:|---|
| 冷 worker 外层 | 117.870591 | 0.000000 | 子进程单独计时 |
| 冷 input_restore_verify | 0.558680 | 0.078125 | 21引用、1快照 |
| 冷 signal_prepare | 5.822999 | 2.078125 | 2 specs、4 roles |
| 冷 account_execution | 85.938733 | 19.500000 | 36新算、0复用 |
| 冷 account_audit_readback | 24.630420 | 7.015625 | 36账户、252表 |
| 热 worker 外层 | 60.263875 | 0.000000 | 子进程单独计时 |
| 热 input_restore_verify | 0.534866 | 0.203125 | 21引用、1快照 |
| 热 signal_prepare | 5.859255 | 2.250000 | 2 specs、4 roles |
| 热 account_execution | 28.889175 | 3.500000 | 0新算、36复用 |
| 热 account_audit_readback | 24.089702 | 4.906250 | 36账户、252表 |
| report | 1.786393 | 0.359375 | 36账户、18配对行 |
| nas_freeze | 16.832328 | 0.171875 | 588成员 |
| nas_readback | 33.949090 | 4.984375 | 588成员完整回读 |
| operational_review | 0.138558 | 0.031250 | 唯一键写入并回读 |

冷端四个明细阶段 CPU 合计28.671875秒，热端合计10.859375秒；这两个值不与外层
或子阶段重复相加。orchestration task 没有单独的总 CPU 观测，记为 `null`。

## 内存

| worker | peak working set | MiB | private usage | MiB |
|---|---:|---:|---:|---:|
| 冷端 | 350,543,872 B | 334.305 | 1,737,543,680 B | 1,657.051 |
| 热端 | 355,647,488 B | 339.172 | 1,720,684,544 B | 1,640.973 |

数据来自 Windows `PROCESS_MEMORY_COUNTERS_EX`，范围是对应 worker 进程生命周期；
本机观测可用，因此没有使用 `null`。

## 全过程计时、失败与干预

独立过程日志从 agent 收到任务起持续记录，失败重试不会重置起点：

| 阶段 | UTC 起点 | UTC 终点 | wall 秒 | 是否计入固定执行 |
|---|---|---|---:|---|
| environment_preparation | 2026-09-15 17:01:16.2038344 | 17:03:54.1439746 | 157.940 | 否 |
| waiting_for_public_protocol | 17:03:54.1439746 | 17:09:07.8355039 | 313.692 | 否 |
| fixed_task_after_execution | 17:09:07.8355039 | 17:13:30.6200128 | 262.785 | 是，含命令发起和退出观测 |
| 驱动自身 task clock | 17:09:30.186372 | 17:13:21.150183 | 230.963811 | 是，公共对照口径 |

固定 `run` 的失败数为0、重试数为0、`prior_attempts` 为空，未使用 resume 或恢复路径。
运行期间没有人工干预，只读取标准输出和进程退出状态；输出静止后才开始验收。
准备阶段曾有两次 `apply_patch` 静态文件暂存失败，原因分别为补丁 EOF 和换行格式；
它们发生在开始通知前，未启动账户任务或创建测量输出。随后以原始字节同步两个公共
文件并重新核对三个声明哈希，测量使用的 driver/protocol 字节没有修改。

## NAS 与中心回执

完整 evidence 目录冻结为588成员。冻结阶段记录37,014,748字节；完整恢复回读阶段
记录36,824,237字节，恢复树的每个成员哈希均通过，临时恢复副本按受限路径检查后移除。
归档清单自身 SHA256 为
`741accc17511b24f7c1d3f3af63c8d240cff04138c6fffdb695bc0aeb67ab1f5`，URI 为
`bt-archive://quant_research/sha256/74/1a/741accc17511b24f7c1d3f3af63c8d240cff04138c6fffdb695bc0aeb67ab1f5`。

`operational_review` 在唯一键下写入并回读，revision 为
`579bf812a8971cf99e7a66582a204805ce2300cec771cc6dc0eff133b2543216`。
回执明确记录 `economic_trial_created=false`，未追加 adaptive_etf_rotation lane 事件。

本地静态证据入口为
[自动报告](../../artifacts/research-efficiency-after-v1/after-001/evidence/README.md)、
[结果 JSON](../../artifacts/research-efficiency-after-v1/after-001/evidence/result.json)、
[全过程日志](../../artifacts/research-efficiency-after-v1/process-timing.jsonl)和
[operational review 回执](../../artifacts/research-efficiency-after-v1/after-001/operational-review-receipt.json)。

## 限制

这里只包含一次优化后实测，不能据此给出 P95、长期吞吐或研究生产率承诺。经济数据是
已经看过的历史诊断，不能据此改变候选状态、重新标为样本外或推断部署资格。优化前后
差异应由主任务在读取两侧完整报告后按相同阶段口径比较；本独立报告不作该比较。
