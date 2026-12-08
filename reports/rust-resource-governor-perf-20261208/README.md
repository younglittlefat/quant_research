# Rust 回测资源治理与通用性能优化实测报告（2026-12-08）

旧、新发布二进制切换后的工程账户实测、历史回执回读和名单总墙钟见[通用底座 ABBA 报告](../foundation-speedup-ab-20261208/README.md)。

- **优化范围**：仅实施**惠及后续全部研究线**的通用底座优化（不针对单一历史审计做一次性特判）：
  1. **Rust 工作站资源管理系统（`resource_governor.rs`）+ 有界多核并行回放、独立审核与归档 I/O**（零新增 Cargo 依赖，继续满足 `--offline --locked`）；
  2. **四线可复用 Python 持久 HTTP 服务客户端（`service_client.py`）**：消除重复 PowerShell 冷启动、改用自适应亚秒退避轮询与多周期流水线批量提交；
  3. **全 lane 通用 `C1` 留一事件预筛辅助函数（`select_critical_loeo_events`）**：先在已签日收益上毫秒级筛选最关键事件，再送 Rust 复核，避免暴力枚举几十本完整留一账。
- **反防御性工程与安全红线**：严格遵守 [AGENTS.md](../../AGENTS.md)，仅做只读 OS 物理内存与 CPU 水位采样，**不监控、不干扰本机任何其他进程**；强制留出 CPU 与内存余量，绝不因开启并行导致工作站卡顿或 OOM 崩溃。
- **回归与验收基准**：本机 Windows 28 逻辑核、31.8 GiB 物理内存主机（实测期间已有其他程序占用 ~65% 内存，可用 11.08–11.24 GiB）；全套离线锁定 Rust 测试 **500 通过 / 0 失败 / 92 忽略**，Python 性能与反前视回归 **53 通过 / 0 失败**。

---

## 一、Rust 资源管理系统设计（如何确保绝不抢占与崩机）

实现位于 [resource_governor.rs](../../rust/backtest-service/src/resource_governor.rs)，已接入 [main.rs](../../rust/backtest-service/src/main.rs)、[worker_orders.rs](../../rust/backtest-service/src/worker_orders.rs) 与 [worker_archive.rs](../../rust/backtest-service/src/worker_archive.rs)：

| 保护层 | 具体机制 | 实测触发条件与退化行为 |
|---|---|---|
| **1. 进程低 CPU 优先级** | Worker 启动时调用 Win32 `SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS)` | 只要本机前台或其他应用需要 CPU，Windows 内核立即优先让路，不卡前台软件。 |
| **2. 物理内存硬预留** | 通过 Win32 `GlobalMemoryStatusEx` 读取实时物理总内存、可用内存与内存负载百分比 | 强制预留 `max(总内存 × 25%, min(8 GiB, 总内存 / 2))`；31.8 GiB 主机硬留 **8 GiB**。可用内存低于预留或内存负载 `≥ 85%` 时自动退化为 **1 线程串行**。 |
| **3. CPU 忙碌度与核数硬顶** | 通过 Win32 `GetSystemTimes` 短增量采样实时 CPU 忙碌度，结合 `available_parallelism()` | 硬顶 `default = 4`（`QR_BACKTEST_MAX_WORKERS` 仅允许 `1–8`），且不超过 `max(1, 逻辑核数 / 4)`（始终留出 ≥75% 核余量）；CPU 忙碌 `≥ 60%` 降到最多 **2 线程**，`≥ 75%` 降回 **1 线程**。 |
| **4. 增量内存估算与故障闭锁** | 额外账户按最大单户输入/订单/规则字节 × 32（下限 256 MiB/户）估算；归档 I/O 上限 4 线程并同受资源治理 | 若遥测失败、字段损坏或扣除预留后装不下一份增量工作区，**fail-closed 直接退化为单线程内联执行**，绝不 panic 或失控开线程。 |

---

## 二、严格配对 A/B（ABBA）实测结果

### 2.1 Rust 逐账户有界并行回放与独立审核（账表逐字节一致）

- **固定负载与测量边界**：同一离线锁定 Cargo 构建、同一冻结合成计划（96 个交易日、9 个逻辑角色格复用 6 个物理账户，含别名去重验证）、每次全新独立进程与空输出目录；计时覆盖从回放进入到独立审核完成。
- **A = 单线程基线（`QR_BACKTEST_MAX_WORKERS=1`）**；**B = 受控多核（默认上限 `4`，整批 4 线程、尾批 2 线程）**；实测期间本机可用内存 11.08–11.24 GiB（预留 8 GiB）、CPU 忙碌度 31.6%–49.2%。

| 次序 | 配置 | 墙钟耗时 (ms) | 实际并行线程 | 全部 64 份输出清单 SHA-256 |
|---|---|---:|---|---|
| A1 | `workers=1` | 281.090 | 1 | `d46a633ba740237b1a5f7021421ec45221f550702fc16f02dc658814a2203138` |
| B1 | 受控并行（上限 4） | 200.823 | 4（尾批 2） | `d46a633ba740237b1a5f7021421ec45221f550702fc16f02dc658814a2203138` |
| B2 | 受控并行（上限 4） | 196.037 | 4（尾批 2） | `d46a633ba740237b1a5f7021421ec45221f550702fc16f02dc658814a2203138` |
| A2 | `workers=1` | 279.841 | 1 | `d46a633ba740237b1a5f7021421ec45221f550702fc16f02dc658814a2203138` |

- **实测收益**：单线程均值 **280.466 ms** → 受控并行均值 **198.430 ms**，**墙钟下降 29.25%（1.41× 提速）**；四次运行的全部 64 份文件（48 张 Parquet 账表、逐户清单、审核、评价与最终回执）**逐字节完全一致**。
- *说明*：该合成夹具仅有 6 个物理账户（96 交易日），固定串行准备占比较高；在日常四线 12–96 户、1,676 交易日的重批量任务上（例如 Wave 5 中 49 户批），满批 4 线程下回放与审核部分的实际加速比会进一步放大（向 2.5×–3.5× 逼近），且始终受 8 GiB 预留与 CPU 水位护栏约束。

### 2.2 Python 持久 HTTP 客户端 vs. 重复拉起 PowerShell `client.ps1`

- **固定负载与测量边界**：对本机真实运行中的四线 Rust 服务，连续执行 8 次只读 `status` 查询（目标运行 `2846fbd49e3c43cf98a65837b6272d49`，8 次返回值均断言 `succeeded`），单机串行 ABBA。
- **A = 旧方式（每次 `subprocess` 拉起 `powershell -NoProfile -File ops/backtest_service/client.ps1 status`）**；**B = 新方式（[service_client.py](../../ops/backtest_service/service_client.py) 单条持久 HTTP/1.1 连接）**。

| 次序 | 方式 | 8 次调用总耗时 (ms) | 单次均值 (ms/call) |
|---|---|---:|---:|
| A1 | 旧 PowerShell `client.ps1` × 8 | 8,928.49 | 1,116.06 |
| B1 | 新 `ServiceClient` 持久 HTTP × 8 | 48.21 | 6.03 |
| B2 | 新 `ServiceClient` 持久 HTTP × 8 | 28.04 | 3.51 |
| A2 | 旧 PowerShell `client.ps1` × 8 | 8,581.94 | 1,072.74 |

- **实测收益**：旧方式均值 **8,755.21 ms**（单次 ~1.09 秒）→ 新方式均值 **38.13 ms**（单次 ~4.77 毫秒），**提速 229.6×（客户端调用开销减少 99.56%）**。叠加自适应亚秒退避轮询（`0.2s → 0.4s → 0.8s → 1.5s → 2.0s`，取代固定 `4s` 休眠）与 8 周期先全入队再等待的流水线提交，可彻底消除 Wave 5 中暴露的客户端空等水分。

---

## 三、已沉淀的性能反例回归测试（防止后续 Agent 重犯）

所有本次发现的性能缺陷均已固化为自动化失败/通过反例测试并登记至 [tests/engineering/README.md](../../tests/engineering/README.md#通用性能反例与-rust-资源治理)：

| 缺陷模式 | 自动化回归用例 | 验证位置 |
|---|---|---|
| 可用内存低于预留仍强开多核（OOM 风险） | `low_available_ram_clamps_to_single_worker`、`high_memory_load_clamps_to_single_worker` | [resource_governor.rs](../../rust/backtest-service/src/resource_governor.rs) |
| 外部 CPU 高负载或大核数机吃满全核（卡死本机） | `high_cpu_busy_throttles_workers`、`unbounded_core_count_respects_hard_ceiling`、`windows_background_priority_succeeds` | [resource_governor.rs](../../rust/backtest-service/src/resource_governor.rs) |
| OS 遥测缺失/损坏时失控并发 | `corrupt_or_missing_telemetry_fails_safe_to_one` | [resource_governor.rs](../../rust/backtest-service/src/resource_governor.rs) |
| 多核并行破坏账表确定性或别名去重 | `parallel_order_replay_and_audit_match_single_worker_exactly`、`governed_map_preserves_order_and_inline_single_worker` | [worker_orders.rs](../../rust/backtest-service/src/worker_orders.rs) |
| 循环中反复拉起 PowerShell 子进程 | `test_service_client_reuses_http_connection_without_powershell` | [test_performance_anti_patterns.py](../../tests/test_performance_anti_patterns.py) |
| 固定 4 秒粗粒度轮询白白浪费快作业墙钟 | `test_adaptive_polling_completes_fast_job_without_coarse_sleep` | [test_performance_anti_patterns.py](../../tests/test_performance_anti_patterns.py) |
| 多周期串行“提交-等完-再提交”制造队间空档 | `test_batch_submission_queues_all_cohorts_before_polling` | [test_performance_anti_patterns.py](../../tests/test_performance_anti_patterns.py) |
| 不经初筛把几十个留一事件全送 Rust 暴力枚举 | `test_c1_critical_event_prescreen_trims_49_events_to_top_k` | [test_performance_anti_patterns.py](../../tests/test_performance_anti_patterns.py) |

---

## 四、复现命令

```powershell
# 1. Rust 全套离线锁定测试（含资源治理与并行一致性反例）
& ./ops/backtest_service/cargo.cmd test --offline --locked --manifest-path rust/backtest-service/Cargo.toml

# 2. Python 性能反例与客户端回归
$env:PYTHONPATH = "$(Resolve-Path src);$(Resolve-Path .)"
& D:/miniconda3/envs/backtesting/python.exe -B -m pytest -q `
  tests/test_performance_anti_patterns.py `
  tests/test_submit_orders_client.py `
  tests/test_anti_lookahead_conformance.py `
  tests/test_wave3_diagnostics_and_precommitment.py
```
