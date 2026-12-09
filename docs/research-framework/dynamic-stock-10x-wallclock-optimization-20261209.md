# 动态个股（方案 B · R94+）8×–10× 墙钟提速方案与验收

- **立项日期**：2026-12-09
- **所属主线**：[趋势无前视激进进攻螺旋研究计划](trend-debiased-aggressive-30-spiral-20261208.md)（方案 B 沪深 A 股 / R96+ 沪深主板）
- **前序对照文档**：[动态 ETF 与四线订单服务 10× 提速方案与验收](dynamic-etf-10x-wallclock-optimization-20261208.md)（M1–M5、O1–O4 与 P1–P10）
- **核心前提**：
  1. **零降准**：严格维持全市场无幸存动态池、U1–U17 / U6 / U7 / 全量物理前缀、Rust 独立重形成认证与 8 张 Parquet 账表逐行 exact；不放宽任何 PIT、费用、涨跌停或碎股保守 `floor` 口径；
  2. **留足工作站资源余量**：Python 并发严格对齐 Rust [resource_governor.rs](../../rust/backtest-service/src/resource_governor.rs) 的自适应余量思路，**绝不占满 CPU 核心或物理内存**，不影响同机交互应用；
  3. **纯工程任务纪律**：本优化不创建中央研究 task、不写入生产研究库；全部 A/B 实测在独立工程输出根完成。

---

## 一、R94 / R95 实测墙钟解剖与瓶颈定位

基于 [R94 结案回执](../../reports/research-6af444c8c7c44e13b751219a8f50a2ee/closeout.json) 与 [R95 结案回执](../../reports/research-75b020b725324c5aa967736f81e0ce64/closeout.json) 的真实生产计时（5,482 只 A 股，9 周期，R95 启用 O2 复用 108 户 R94 被动 + 新算 270 户）：

| 阶段 / 口径 | R95 实测耗时 | 占比 / 现状诊断 |
| --- | ---: | --- |
| **整轮任务总墙钟** | **4,990.1 s（83.2 min）** | 其中 `unclassified` 达 **3,688.1 s（61.5 min，74%）**：含中途遇阻停顿等人工/Root 裁决 + 未挂中央时钟的客户端 `prepare_batch`（9 周期 × 4 世界）与报告 |
| **中央登记机器墙钟** | **1,301.2 s（21.7 min）** | 加上客户端未登记的四世界形成与报告，单轮纯机器总算力约 **25–30 min** |
| `order_signals`（服务端信号重形成） | 并集 **1,059.8 s** / 独占 **782.3 s** / 累计 **1,696.5 s** | **第一瓶颈（占中央机器 81%）**：9 个周期在独立临时目录里重复流式验签 **1.47 GB `stock-source.zip`**（9×1.47 = 13.2 GB 读盘）、逐月解 Parquet、逐日 5,482 股 `frame.reindex` 与 `np.median(20×N)` 重建池；叠加客户端 9×4=36 遍，单轮合计跑 **45 遍 `prepare_cohort`** |
| `order_input_archive` | 并集 **159.7 s** | 9 周期重复打包/入库高度重叠的 `stock-market.zip` 与输入对象 |
| 中央交付与结案（`closeout_prepare` + `delivery_register` + `economic_review_register` + `evidence_archive`） | 68.3 + 45.7 + 31.7 + 30.8 ≈ **176.5 s** | 个股线尚未完整吃满 R93 验证过的 O1 合批与 CAS 去重投影 |
| `order_replay` / `order_audit` / `order_seal`（Rust 核心） | 独占 **3.3 s** / **8.8 s**（并集 50.1 s）/ 并集 **56.3 s** | **Rust 回放与核账本身极快，已不是主瓶颈** |

**优化空间与务实目标**：
- 对比 R95 总墙钟（83.2 min）：消除中途停顿 + 机器提速 → 目标 **6–8 分钟（10×+）**；
- 对比纯机器墙钟（~25–30 min）：落地 S1–S4 + R96 起主板缩池（5,482 → 3,407 实体）→ 目标 **2.5–4.0 分钟（7×–10×）**（受 NAS 归档/回读 ~1.5–2 分钟物理下限约束）。

---

## 二、工作站资源余量硬约束（对齐 Rust `resource_governor.rs`）

本机规格：**28 逻辑处理器 / 31.8 GiB RAM**。Python 侧所有并行形成、池重建与批次准备必须通过统一的自适应资源守护模块（`src/quant_research_signal_runtime/resource_governor.py`）动态定核，严格沿用 [resource_governor.rs](../../rust/backtest-service/src/resource_governor.rs) 同一套不占满原则：

| 约束项 | 硬规则（与 Rust `Config::default()` 一致） | 目的 |
| --- | --- | --- |
| **物理内存预留** | `reserve = max(25% × total_ram, min(8 GiB, 50% × total_ram))`（本机固定至少留出 **8 GiB** 可用 RAM） | 杜绝系统换页与交互应用卡顿 |
| **高负载即时退避** | `memory_load_pct ≥ 85%` → 降为 **1 worker**；`cpu_busy_pct ≥ 75%` → 降为 **1 worker**；`cpu_busy_pct ≥ 60%` → 限流 **≤ 2 workers**；遥测不可用 → 退回 **1 worker** | 同机打开其他工作/浏览器/IDE 时自动让路 |
| **CPU 与进程硬上限** | `cpu_cap = max(1, logical_cpus // 4)`（本机 ≤ 7），且受 `hard_max_workers`（默认 **4**，环境变量 `QR_BACKTEST_MAX_WORKERS` 钳制于 `1..8`）与 `1 + usable_ram // bytes_per_worker` 联合取小 | 任何时刻 CPU 利用率留足 ≥ 75% 余量 |
| **后台进程优先级** | Windows 工人进程启动时显式调用 `SetPriorityClass(BELOW_NORMAL_PRIORITY_CLASS = 0x00004000)`，并与 `OMP_NUM_THREADS=1 / OPENBLAS_NUM_THREADS=1 / MKL_NUM_THREADS=1` 绑定防隐式多线程爆炸 | 避免 NumPy/BLAS 在多进程内叠加超订占满 28 核 |
| **观测披露** | 每次批运行记录资源决策原因（`within_headroom` / `cpu_busy_throttled` / `ram_reserve_clamped` / `high_memory_load`）、实际并发数及父子进程合计采样峰值 RSS | 用证据而非口号证明余量安全 |

---

## 三、S1–S4 零降准提速改造清单（兼落地 `boards=["main"]`）

| 编号 | 改造内容 | 涉及模块 | 预计提速贡献 | 正确率与防前视边界 |
| --- | --- | --- | ---: | --- |
| **S1** | **源包一次验签 + 紧凑列式内存映射缓存 + 向量化 `rebuild_pool` + 落地 `boards=["main"]`**：① 按 `(packet_sha, action_sha, halt_sha, boards, maturity)` 一次校验 1.47 GB `stock-source.zip` 与双裁决包并生成只读紧凑列式缓存（列式 `float64/uint8/bool` 矩阵，零逐日 `frame.reindex` 与重复月 Parquet 解压）；② 把 `rebuild_pool` 从逐日 pandas 循环改为紧凑 NumPy 滑窗中位数与 `quantile(0.2)` 向量化计算，一次预构整段日期的主板 `eligible`、`median_amount20_cny` 与 `market_factor` 并在 9 周期子区间零拷贝切片复用；③ 服务端 `form_stock_study` 仍从冻结源独立验证，同进程/本地只读验证缓存严格核对 `(path, size, mtime_ns, sha256)`，源文件任何字节改动即重新全量验签；④ 按 R96 关口 1 批准规格落地可选 `boards: ["main"]` 协议/市场字段（缺省完全兼容 R94/R95 全 A 路径）。 | `src/quant_research_signal_runtime/dynamic_stock_round.py`、`ops/backtest_service/dynamic_stock_orders.py`、`ops/backtest_service/dynamic_stock_round.py` | `order_signals` 与客户端形成 **5×–10×**（消灭 9×1.47 GB 重复读盘与 45 遍重复逐日重建池） | `PYTHONHASHSEED=0` 下 `normal/u6/u7/prefix` 目标、`factor_trace`、理论等权与 `stock-market.zip` 100% exact；`boards=["main"]` 在入口过滤实体，策略仍 100% 匿名过 U6 |
| **S2** | **受资源守护约束的多进程并发 + 最小面板零冗余切片**：① 接入 `resource_governor.py`（默认 `≤ 4` 后台优先级 worker + BLAS 单线程锁定），按 LPT 会话数降序并行执行客户端 9 周期/四世界形成与服务端 `prepare`（打破 Python GIL）；② 优化 `SignalWindow.choose` 切片与重复排序/分位热路径，只传递信号声明的最小列集，避免每格冗余 DataFrame 拷贝。 | `src/quant_research_signal_runtime/resource_governor.py`、`dynamic_stock_round.py`、`ops/backtest_service/dynamic_stock_orders.py` | 在 S1 基础上再提 **2×–3.5×** | 并行与单核在 `PYTHONHASHSEED=0` 下输出逐位一致；任何高负载自动退避至 1–2 worker |
| **S3** | **`order_input_archive` 内容去重 + O1/O4 打通个股全流程**：① `form_stock_study` 归档输入对象前按已存在 CAS `(sha256, bytes)` 跳过冗余拷贝与重哈希，避免 9 周期重复归档大文件；② 将 R93 已验的 O1 中央合批（session 写次数压至 ≤ 4）与 O4 同进程已验 SHA 账表缓存完整接入 `dynamic_stock_round.py` 的 `fund_batch / diagnostics / write_report / collect / closeout`。 | `ops/backtest_service/dynamic_stock_orders.py`、`ops/backtest_service/dynamic_stock_round.py`、`ops/backtest_service/dynamic_round_delivery.py` | 压缩 `order_input_archive`（160 s）与中央交付/报告（~175 s）**2×–4×** | 首次读盘仍全字节验 SHA；归档对象、MySQL 最终状态与未舍入评分卡逐字节一致 |
| **S4** | **原生开关与向后兼容验证**：复用当前默认 Rust 构建 `four-lane-rust-3597cc297b69`（不改动账本核心语义，保留 R94/R95 已验回执 100% 兼容）；补齐 R96 关口 1 要求的 `nonempty → OFF → OFF → ON`（含跌停锁定残留）原生账表验证用例。 | `tests/engineering/`（纯测试与回归） | 消除 R96 首次现金开关边界风险 | 历史回执 `2ff33c06`（R94）与 `fcea37bd`（R95）`verify --tables` 全过 |

---

## 四、新增性能损失与正确性反例测试契约（P12–P16，接入 `ops/verify_gate.ps1`）

| 反例编号 | 拦截的具体退化 / 错账 | 最小反例构造与必须断言 |
| --- | --- | --- |
| **P12｜工作站资源余量与自适应退避反例** | Python 并发硬编码占满 28 核、忽视 8 GiB RAM 预留，或未设后台优先级/BLAS 线程上限导致系统卡死 | 对 `resource_governor.decide_workers` 注入五组合成主机状态（正常 28 核/20 GiB 可用、CPU=65%、CPU=80%、RAM 负载=88%、可用 RAM<8 GiB、遥测缺失）：断言返回 `≤4`、`≤2`、`1`、`1`、`1`、`1` 且原因码精确；断言工人环境锁定 `OMP/OPENBLAS/MKL_NUM_THREADS=1` 且 Windows 后台优先级生效。 |
| **P13｜源包重复验签与 45 遍逐日重建池反例** | 同批 9 周期或四世界对 1.47 GB `stock-source.zip` 重复全字节哈希，或每周期重复全量 `rebuild_pool` | 在小型合成 `qr-stock-source-v1` 包上计数底层全包 SHA 扫描次数与 `rebuild_pool` 调用次数：断言同批 3 周期 × 4 世界中全包 SHA 扫描 `== 1`、池重建按缓存键复用 `== 1`；篡改源包 1 字节后立即触发重校验并报错拒收。 |
| **P14｜向量化池重建与多进程四世界 exact 反例** | 向量化滑窗中位数/分位、列式缓存或多进程调度引入浮点序差、行序漂移或 U6/U7 泄密 | 在含停牌、退市、补录裁决与极值边界的合成多月包上，对比旧逐日参考路径与新向量化+并发路径在 `PYTHONHASHSEED=0` 下的 `normal/u6/u7/prefix` 目标网格、`factor_trace`、理论等权与 `stock-market.zip` 内容，断言逐项 exact。 |
| **P15｜`boards=["main"]` 主板隔离与零泄密反例** | 剔除科创板/创业板仅在事后过滤，导致被剔除板块的高成交额/极端涨跌污染主板 `P20` 阈值或 `market_factor` | 在含主板 + 科创板（`688*`）+ 创业板（`300*`）的合成包中，将科创/创业标的注入 100× 极端成交额与涨跌幅：断言 `boards=["main"]` 下主板 `P20`、成员掩码、`market_factor`、被动与主动目标与不含双创的纯净包 **100% 逐位一致**，且所有目标/订单/持仓零双创代码；缺省 `boards` 与旧全 A 路径 100% 一致；非法 `boards` 值被显式拒绝。 |
| **P16｜现金开关 `nonempty→OFF→OFF→ON` 与跌停锁定残留反例** | `changes_only=true` 下空目标 `{}` 未发出清仓指令、重复 OFF 发出多余委托、或跌停卖不出导致错账 | 通过当前默认 Rust 构建 `four-lane-rust-3597cc297b69` 运行合成个股账户，依次触发开仓 → OFF（含一只一字跌停锁定无法卖出）→ 再次 OFF → 重新 ON：断言首 OFF 发出显式 0 权重卖单、跌停股按规则拒卖并保留真实持仓与现金恒等、重复 OFF 零多余目标行、再 ON 后干净承接并按未舍入资产重算。 |

---

## 五、固定输入 A/B 验收标准与实测结果（2026-12-09 Root 独立核验通过）

- **固定 A/B 边界**：完全复用 **R95 冻结协议（`e12b34a7...aaf`）、信号源码（`dynamic_stock_microstructure.py`）、1.47 GB `stock-source.zip`、双官方裁决包、沪股面值包**，默认 Rust 构建保持 **`four-lane-rust-3597cc297b69`**（`3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039`）不动；在独立工程输出根（未创建中央研究任务、未写生产中央库）执行两轮完整 9 周期四世界 + 270 户新账 + R94 108 户独立验读对照（因优化后真实 `program_identity` 已更新，默认 Rust 按安全规则禁止跨程序原生 O2 复用，工程报告独立验读并对照 R94 108 户且如实披露边界；R96 主板首次生成主板 108 户被动后，R97+ 即按同一新 `program_identity` 无缝原生 O2 复用）。完整运行 ID、逐周期计时、资源采样与清理映射见 [R95 动态股票管道工程验收报告](../../reports/dynamic-stock-10x-benchmark-20261209/README.md) 与 [summary.json](../../reports/dynamic-stock-10x-benchmark-20261209/summary.json)。

| 验收指标 | R95 同机基线 | 第一组（含中断恢复） | 共享缓存冷启动 270 户 | 冷启动提速 / 结果 | 状态 |
| --- | ---: | ---: | ---: | ---: | :---: |
| 客户端四世界形成 `prepare_batch`（9 周期） | 2,821.20 s | 214.82 s（13.13×） | **201.20 s** | **14.02×** | **通过（超 10×）** |
| 服务端 `order_signals`（9 周期并集 / 累计） | 1,059.76 s / 1,696.54 s | 536.42 s / 765.84 s | **306.98 s / 431.01 s** | **3.45× / 3.94×** | **已披露剩余瓶颈** |
| `order_input_archive`（9 周期并集） | 159.71 s | 27.84 s（5.74×） | **42.77 s** | **3.73×** | **通过** |
| 资金阶段（含失败尝试） / 首准备至末核验 | 1,138.13 s / 1,136.78 s | 661.69 s / 707.79 s | **439.92 s / 436.09 s** | **2.59× / 2.61×** | **通过** |
| 报告生成 `write_report` | 1.37 s | 1.58 s | **1.33 s** | **1.03×** | **通过** |
| **可计量机器阶段合计 / 端到端（形成→报告）** | **3,960.70 s / 3,964.23 s** | **878.08 s / 930.25 s** | **642.46 s / 644.29 s** | **6.16× / 6.15×** | **有条件通过（未达 8× 目标，已准入启用）** |
| 270 户新账 × 8 表 = 2,160 张 Parquet Exact | R95 原归档 | 2,160/2,160 exact | **2,160/2,160 exact** | 逐行、类型、顺序及文件 SHA 完全一致；9/9 目标/因子/未舍入评分卡一致 | **通过** |
| 108 户被动独立验读对照 & 历史回执兼容 | R94 `2ff33c06` / R95 `fcea37bd` | 108 户独立验读通过 | **108 户独立验读通过** | 两份历史回执均通过 `verify --tables` | **通过** |
| 工作站余量（最大并发 / 进程+服务峰值 RSS / 最低可用 RAM） | — | 4 形成 + 3 准备 / 3.00 GiB / 10.62 GiB | **4 形成 + 3 准备 / 2.85 GiB / 11.46 GiB** | 客户端峰值仅占整机 14.5% CPU，低于正常优先级 + BLAS 锁 1 线程，预留远超 8 GiB 底线 | **通过** |
| P12–P16 反例 + Windows NT ChangeTime 补丁 + `verify_gate.ps1` | — | — | **187 项全绿（153.29 s）** | 含主板隔离、跌停锁定残留及等长改写+还原 `mtime` 防篡改修复 | **通过** |
| NAS 归档回读与临时目录清理 | — | — | 主包 1,490 文件（`c7d40c4d...ca4`）+ 补测 8 文件（`4126375d...7ed0c`）逐个验 SHA | 已移交 `D:\cleanup\dynamic-stock-10x-benchmark-20261209` | **通过** |

> **剩余瓶颈披露**：冷启动 644.29 s（10.7 分钟）较 R95 基线 3,964.23 s（66.1 分钟）实测提速 **6.15×**（客户端达 **14.02×**），低于 8× 端到端理想目标的原因已精确定位——资金阶段占可计量机器时间 **68.5%（439.92 s）**，其中服务端 `order_signals` 并集占 **306.98 s**（独立进程内重形成仍受 5,482 股信号切片与 3 线程余量限流约束）。切至 R96 沪深主板（3,407 实体，缩池 ~38%）后单轮纯机器预计自然落入 **~6–8 分钟**，工程投入产出比已足够支撑高效连续螺旋推进，故直接准入启用。
