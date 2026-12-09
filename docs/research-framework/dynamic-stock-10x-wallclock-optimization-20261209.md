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
| **物理内存预留** | `reserve = max(total_ram // 6, min(6 GiB, 50% × total_ram))`（2026-12-09 按用户指令由 8 GiB 下调至本机固定至少留出 **6 GiB** 可用 RAM，`dynamic_stock_orders.dispatch_capacity` 同步按精确字节守住 6 GiB 红线） | 杜绝系统换页与交互应用卡顿，同时为同机常驻观测服务留出合理空间 |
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

---

## 六、跨轮次墙钟演进总表（R89–R97）与跨资产池性能复用/提前发现规范

> 供后续 Agent 快速查询历史提速成果、复用边界，并在切换新资产池或新驱动前提前拦截性能退化。

### 6.1 两轮提速 A/B 验收与生产实轮总账（全量零降准 Exact）

| 轮次 / 基准 | 资产池与规模 | 启用优化代际 | 中央总墙钟（实轮） | 机器 / 工程 A/B 墙钟 | 精确性与资源余量实证 | 证据入口 |
| --- | --- | --- | ---: | ---: | --- | --- |
| **R89（优化前基线）** | 全市场 ETF（1,878 只，58.6 MB） | 无（10.47 GB 重复 JSON） | **179.4 min**（10,762.7 s） | 服务 4,818.3 s（A/B 基线） | 378 主户 + 99 补测 | [R89 报告](../../reports/research-e8b8482bc16e41d2b8b3aeb6c739cd0b/README.md) |
| **ETF 阶段 2.5 A/B** | 同 R89 13 作业 411 户 | **M1–M5**（共享紧凑包 69.5 MB，150.7×） | — | **357.3 s（13.49×）** | **3,288/3,288** Parquet exact；P1–P6 全绿 | [ETF 10× 验收](dynamic-etf-10x-wallclock-optimization-20261208.md) |
| **R90–R93（ETF 实轮）** | 全市场 ETF（1,878 只） | M1–M5 → 阶段 7a 补 **O1–O4**（2.17×） | **15.3 min**（R90）→ **12.7 min**（R93） | 机器 375–383 s；O1–O4 A/B 179.0 s | R93 3,024/3,024 表 exact；P7–P10 全绿 | [O1–O4 验收](../../reports/dynamic-etf-3x-o1o4-benchmark-20261209/README.md) |
| **R94（个股首轮基线）** | 沪深全 A（5,482 只，**1.47 GB**） | 复用 Rust 紧凑引擎与 O1；未做 S1–S3 | **167.4 min**（10,043.6 s） | 资金批 1,098.9 s；客户端未缓存 | 378 主户（含 108 全 A 被动） | [R94 报告](../../reports/research-6af444c8c7c44e13b751219a8f50a2ee/README.md) |
| **R95（个股次轮基线）** | 沪深全 A（5,482 只，1.47 GB） | 复用 R94 108 被动（O2）；未做 S1–S3 | **83.2 min**（4,990.1 s） | 端到端形成→报告 **3,964.2 s（66.1 m）** | 270 新户 + 108 O2 复用；含停顿与 45 遍重算 | [R95 报告](../../reports/research-75b020b725324c5aa967736f81e0ce64/README.md) |
| **个股 S1–S4 冷启动 A/B** | 同 R95 9 周期 270 新户 | **S1–S4** + `resource_governor.py` | — | **644.3 s（10.7 m，6.15×）**；客户端 **14.02×** | **2,160/2,160** 表 exact；RSS 2.85 GiB；可用 RAM ≥ **11.46 GiB**；P12–P16 全绿 | [R95 工程 A/B](../../reports/dynamic-stock-10x-benchmark-20261209/README.md) |
| **R96（主板首战实轮）** | 沪深主板（3,407 只，`boards=["main"]`） | S1–S4 + 主板缩池（新算 378 户含 108 主板被动） | **23.6 min**（1,418.1 s，较 R94 **7.08×**） | 中央机器 **13.4 min**（803.4 s） | 378 户全过；并发 ≤ 4；可用 RAM ≥ **9.44 GiB** | [R96 交接](../../reports/research-644eb1b63d8a472ebd54de47a41e6fa5/gate2-handoff.md) |
| **R97（主板次战实轮）** | 沪深主板（3,407 只） | S1–S4 + **R96 108 被动原生 O2 复用** | **26.3 min**（1,580.6 s，含 3 组 W2/LOO） | 中央机器 **14.5 min**（867.6 s） | 270 新户 + 108 复用（新算被动 0）；并发 ≤ 4；可用 RAM ≥ **10.14 GiB** | [R97 交接](../../reports/research-6491d5c7308c45adb13433c61b505a5b/gate2-handoff.md) |
| **R98（主板三战实轮）** | 沪深主板（3,407 只） | S1–S4 + **R96 108 被动原生 O2 复用** | **38.0 min**（2,281.3 s，含出账前人工授权停顿 + 3 组 W2/LOO） | 中央机器 **13.8 min**（826.2 s） | 270 新户 + 108 复用（新算被动 0）；并发 ≤ 4；可用 RAM ≥ **9.49 GiB** | [R98 交接](../../reports/research-a0c9861295a0451a8776637011f937fe/gate2-handoff.md) |
| **R99（主板四战实轮）** | 沪深主板（3,407 只） | S1–S4 + **R96 108 被动原生 O2 复用**（含 `10/20` 双节奏） | **65.4 min**（3,921.1 s，4/5 候选触发 12 组 W2/LOO 共 +72 户；未分类 38.8 m） | 中央机器 **26.3 min**（1,579.5 s，其中 `order_signals` 837.7 s） | 270 主账 + 72 补测 + 108 复用（新算被动 0）；并发 ≤ 4；可用 RAM ≥ **7.99 GiB** | [R99 交接](../../reports/research-42f5b1855fb743cf92b3026089d89c32/gate2-handoff.md) |
| **R100（主板五战·Tier A 首秀）** | 沪深主板（3,407 只） | S1–S4 + O2 复用 + **Tier A（A1 补测合批 + A2 单遍观察 + A3 中央合批）** | **27.2 min**（1,629.8 s，较 R99 **−58.4% / −38.2 m**；9 组补测合批 1 作业仅 **270.0 s**） | 中央机器 **11.2 min**（674.0 s，其中 `order_signals` **227.6 s**，A3 45 复盘+交付 **75.9 s**） | 270 主账 + 54 补测 + 108 复用（新算被动 0）；并发 2；峰值 RSS **1.78 GiB**；可用 RAM ≥ **11.24 GiB** | [R100 交接](../../reports/research-608ca9e09c42456f824e406c205482ed/gate2-handoff.md) |
| **R101（主板六战·Tier A 次战）** | 沪深主板（3,407 只） | S1–S4 + O2 复用 + **Tier A（A1+A2+A3）**（含出账前 ~7 m 书面修订停顿） | **34.2 min**（2,054.4 s；扣 ~6.8 m 人工修订等待后有效运行 **~27.4 min**；9 组补测合批 **274.8 s**） | 中央机器 **11.5 min**（689.7 s，其中 `order_signals` **256.8 s**，A3 45 复盘+交付 **75.9 s**） | 270 主账 + 54 补测 + 108 复用（新算被动 0）；并发 2；峰值 RSS **1.39 GiB**；可用 RAM ≥ **10.12 GiB** | [R101 交接](../../reports/research-86fa0555a75a4cf4819e7d1ef9740c7b/gate2-handoff.md) |
| **R102（主板七战·6 GiB 放宽 4 并发新纪录）** | 沪深主板（3,407 只） | S1–S4 + O2 复用 + **Tier A + 6 GiB 红线（4 并发）** | **25.5 min**（1,528.8 s，**创主板全历史新低**；5/5 触发 **15 组补测共 90 户**合批 1 作业仅 **327.7 s**，较 R99 65.4 m 降 **61.0%** 且多算 18 补测户） | 中央机器 **10.7 min**（642.7 s，其中 `order_signals` **207.1 s**，A3 45 复盘+交付 **72.8 s**） | 270 主账 + **90 补测** + 108 复用（新算被动 0）；**并发 4**；峰值 RSS **1.54 GiB**；可用 RAM ≥ **11.30 GiB** | [R102 交接](../../reports/research-719aa7013ca248c19aeab476eb9ef2aa/gate2-handoff.md) |

### 6.2 哪些优化被跨池复用，为什么切到个股仍出现新瓶颈？

1. **直接复用且持续生效的公共底座**：
   - **Rust 账本与回放核心（M1–M5）**：共享紧凑输入、单解码并发回放与独立核账在 5,482 股上仍仅需 **3–36 秒**（已彻底不是瓶颈）；
   - **跨回执 O2 被动复用**：在 R95（复用 R94 全 A 108 户）与 R97（复用 R96 主板 108 户）直接零开销复用 108 户被动；
   - **O1 中央合批与 O4 账表缓存**：可直接沿用到新资产驱动，只需在驱动入口接入，不需重写核心机制。
2. **切到个股后出现新瓶颈的两大真实根因**：
   - **规模跃迁放大原本被掩盖的 Python 准备路径**：ETF 源包仅 58.6 MB（1,878 只），单次全包 SHA + 逐日 pandas 重建池耗时可忽略；切到全市场 A 股后，源包暴涨 **25×（1.47 GB）**、实体扩至 **5,482 只**，9 周期 × 4 世界 + 9 次服务端重形成共触发 **45 遍重复读盘与逐日重建池**，瞬间把客户端形成拉爆至 2,821 s（47 分钟）；
   - **新建驱动入口漏接已有优化**：个股驱动 `dynamic_stock_orders.py` / `dynamic_stock_round.py` 初版未接入 CAS `(sha256, bytes)` 归档去重与批内只读列式共享缓存，导致 `order_input_archive` 多花 160 s 且客户端/服务端无法共享已验列数据。

### 6.3 提前发现与拦截跨池性能回退的四项硬检查（新资产池 / 新驱动准入必过）

以后只要**新增资产类别、切换大股票池（包体积 ≥ 5× 或 标的×会话 ≥ 3×）或新增独立驱动入口**，在开跑首轮正式 9 周期研究前，必须先过以下四关：

1. **单周期缩比外推（5–15 秒低成本预检，严禁盲跑 9 周期）**：在最大单周期（如 `continuous_2020`）上先测 1 遍 `verify_packet + prepare_cohort + order_signals`，直接乘以 `4 世界 × 周期数 + 服务端重形成次数` 计算预计总墙钟与总读盘字节；若单轮预计读盘 `> 10 GB` 或客户端形成 `> 5 min`，先做列式共享与向量化再开首轮。
2. **源冻结验收自带“真实规模压测 + 扫描计数反例”**：新源准入不仅跑 10 只标的的逻辑单测，必须复跑类 **P11（5,000 标的真实规模内存/解码/回放压测）**与类 **P13（断言同批多周期全包 SHA 扫描 `== 1`、逐日池重建 `== 1`、篡改 1 字节拒收）**。
3. **批前工作量与复用核对（`batch-freeze` 预检）**：开跑前强制核对并打印「预计新算账户数 vs O2 原生复用账户数」、「输入总字节与重复归档数」、「当前 `program_identity` 是否无意变动导致 O2 失效」，避免跑完才发现被动全重算。
4. **新驱动公共优化对齐清单（Parity Checklist）**：每新增一套资产研究驱动，逐项核查是否全部接齐：① O1 中央合批、② O2 被动复用 + `require_passive_reuse` 硬拦截、③ O4 账表按 SHA 缓存、④ S1 源包一次验签 + 共享只读列式缓存 + 向量化池重建、⑤ S3 CAS 按 `(sha256, bytes)` 归档去重、⑥ `resource_governor.py` 工作站余量守护（≤4 后台进程、≥8 GiB RAM 预留、BLAS 锁单线程）。
5. **每轮结案常驻 10× 墙钟复盘（2026-12-09 用户指令）**：每轮回测结案后，固定复核该轮机器墙钟与总流程墙钟是否具备 10×（或显著量级）优化空间；可委派空闲 Agent 在隔离 `worktree` 做只读日志剖析与方案起草，由 Root 审阅记档后批准实施（例如 R99 因 12 组触发式 W2/LOO 补测令总墙钟升至 65.4 min、`order_signals` 升至 13.96 min，正结合 OpenCode R96–R98 专项审计一并评估）。

---

## 七、R96–R99 墙钟复盘与 Tier A 零破坏提速批准方案（2026-12-09 15:40 Root 批准实施）

基于 ChatGPT Codex Astra 只读审计报告 [R96–R99 墙钟审计与优化方案](../../reports/wallclock-10x-audit-r96-r99-20261209/audit-and-proposal.md)（SHA-256 `b636f365...524c`），Root 逐项核实实测数据并作出正式立项裁决：

1. **核心诊断结论（实测归因）**：
   - R99 总墙钟由 R96/R97 的 23.6–26.3 min 暴涨至 **65.35 min（3,921.1 s）**，其中 **12 组串行 W2/LOO 补测独占 34.20 min（2,052.23 s，占比 52.3%！）**——含注册机器 **17.35 min（1,040.98 s）** 与客户端重复形成 **12.71 min（762.82 s）**；
   - 另两项显性可消除大头：出账前重复核验封装耗 **559.80 s（9.33 min）**，5 候选逐一调用中央登记/复盘/进度/归档耗 **204.14 s（3.40 min）**；
   - **10× 物理边界如实披露**：在已完成 S1–S4 的主板基线上，纯靠软件改造将常规轮机器墙钟再压 10×（至 80–87 s）尚无物理依据；但 **Tier A 零破坏改造**可直接消除重补测轮次（R99/R100）约 **30–40 min** 的纯重复开销，把 65 min 级重补测轮压缩回 ~15–20 min（**~3×–4×**），且 **100% 保持 `program_identity()` 不变、原生 O2 复用 R96 108 户主板被动**。
2. **Root 批准立即实施的 Tier A 工程范围（纯工程不建研究 task，严禁改受保护运行时与 Rust）**：
   - **A1（最高优先级）｜兼容市场触发式补测合批**：在 `ops/backtest_service/dynamic_stock_round.py` 中，先汇总全部主账触发的同市场/同输入 `continuous_2020` W2 邻点与 LOO 变体清单，为每个变体分配独立角色键并保持精确 `override_role` / `override_day` / 参数与三情景，**合并为 1 个共享市场多角色作业**提交默认 Rust 服务（12 次冷形成/登记/核验/归档 → 1 次！），不兼容范围（如单股剔除改源或改 `listing_sessions`）自动分桶；
   - **A2｜单遍四世界客户端形成 + 独立身份观察器**：在 `ops/backtest_service/dynamic_stock_orders.py` 提供可插拔、隔离状态的只读身份观察接口，在正常/U6/U7/全量物理前缀形成一遍内同步完成每列输入与每条输出目标的实体映射绑定，消除出账前重复读盘形成（559.80 s 封装）；
   - **A3｜跨 5 候选合批中央复盘与交付登记**：在 `ops/backtest_service/dynamic_round_delivery.py` 与 `src/quant_research/continuity/` 将 5 次串行 `economic_review_register` / `delivery_register` 合批为单次 45 复盘与 45 交付原子登记，同次操作内按摘要复用不可变计划与回执核验；
   - **工作站余量收紧（回应 R99 7.994 GiB 轻微触线）**：在不修改 `dynamic_stock_round.py`/`dynamic_stock_execution.py` 摘要前提下，在 `ops/backtest_service/` 派发前按未舍入字节核查实际可用内存，严守 **≥8.00 GiB** 底线与 ≤4 并发。
3. **暂缓 Tier B 决策**：暂不改动 `src/quant_research_signal_runtime/dynamic_stock_round.py` 或 `dynamic_stock_execution.py`（避免打断 R96 108 户 O2 复用并触发一次性 378 户刷新），待 Tier A 落地并跑完 R100 实轮观测剩余 `order_signals` 耗时后，再按实测回本轮数 `ceil(F/S)` 决定是否立项 Tier B。
4. **Tier A 固定输入 A/B 验收标准与实测结果（2026-12-09 Root 独立核验通过，P17/P18/P19/P21 全绿）**：
   - **跨 Lane 通用优先准则（2026-12-09 用户常驻指令）**：所有墙钟最优先的优化措施必须沉淀为**跨 lane 通用公共基础设施**（如本批 A3 直接落在全 6 线共用的 `src/quant_research/continuity/session.py` + `formed_service_delivery.py` + `ops/backtest_service/dynamic_round_delivery.py`，A1/A2 与 ≥8.00 GiB 资源余量守护落在通用批服务层 `ops/backtest_service/`），绝不写死在单一 lane 私有脚本内；对单策略或专项测试出现的明显性能劣化则顺手一并修复。
   - **冻结 R99 12 组触发补测（72 户 × 8 表 = 576 张 Parquet）固定输入 A/B 实测**（[工程报告](../../reports/tier-a-supplement-batching-benchmark-20261209/README.md) · [summary.json](../../reports/tier-a-supplement-batching-benchmark-20261209/summary.json)）：
     - **墙钟**：`2,052.23 s（34.2 min，12 串行作业）→ 294.55 s（4.9 min，1 合批作业）` = **`6.97×`**（计入 `31.01 s` 源包预热为 `325.56 s = 6.30×`；两次全冷客户端缓存实测 `308.19 s = 6.66×` / `314.64 s = 6.52×`），单轮重补测立省 **~29 分钟**；
     - **机器墙钟**：`1,040.98 s（17.35 min）→ 154.09 s（2.57 min）` = **`6.76×`**；
     - **零损精确性**：全部 **576/576 张 Parquet 账表**在 schema、行序、数值与字节 SHA-256 上与 R99 串行原件 **100% 逐字节一致**；全部 12 条未舍入 W2/LOO 诊断记录一致；
     - **原生 O2 与零破坏**：受保护 `dynamic_stock_round.py` / `dynamic_stock_execution.py` 与 `four-lane-rust-3597cc297b69` 摘要逐字节不变；R96 9 组 **108/108 被动账户**全通原生验签，合批作业新算被动为 **0**；
     - **A2/A3 核验**：36 个客户端四世界全部经可插拔 `identity_observer` 单遍通过（复核已存证明仅 `6.27 s`）；A3 离线合批重放逐字节复现全部 **45/45** R99 经济复盘与交付链接；
     - **工作站余量与门禁**：最终回放最低可用内存 **`11.307 GiB`**（三次实验最低 `10.665 GiB`，严格高于 `8.00 GiB` 底线），峰值客户端+服务 RSS **`3.060 GiB`**，最大并发 `4`；`ops/verify_gate.ps1` **212 项测试全绿**（含 P17/P18/P19/P21）；6 份 NAS 证据包独立恢复验 SHA 通过，临时目录移交 `D:\cleanup\tier-a-supplement-batching-20261209`。
5. **R100 实战验证与后 Tier A 每轮常驻墙钟复盘（2026-12-09 17:25 Root 复盘）**：
   - **实战成效验证**：R100（`research-608ca9e09c42456f824e406c205482ed`，3/5 候选触发 9 组 W2/LOO 补测共 54 户）中央结案总墙钟由 R99 的 `65.35 min` 降至 **`27.16 min`（`1,629.76 s`，−38.19 min / −58.4%）**；其中 A1 合批补测作业 `803d3217cec342238c42f4bf7fd54645` 仅耗 **`269.98 s`（4.50 min）**，A3 45 复盘与交付批写入由 `204.14 s → 75.93 s（2.69×）`，`order_signals` 独占机器时间由 `837.7 s → 227.60 s（3.68×）`，最低可用内存 **`11.24 GiB`**、峰值 RSS 仅 **`1.775 GiB`**，受保护运行时与 R96 108 户 O2 复用零回退。
   - **后 Tier A 10× 空间诚实评估**：剩余 `27.16 min` 的分布已较均衡——① `prepare_stock_studies`（9 周期 × 4 世界含全量物理前缀单遍形成与身份观察）`598.79 s`（36.7%）、② `fund_stock_studies`（9 周期主批 Rust 实算与读回，本轮受控并发上限 2）`413.65 s`（25.4%）、③ A1 合批补测 `269.98 s`（16.6%）、④ A3 中央复盘交付 `75.93 s`（4.7%）、⑤ `central_collect` `56.45 s`（3.5%），另加登记前逐席离线核验单测 `369.02 s`（6.15 min）。在保持 `program_identity()` 不变、不破坏 O2 复用且严守 4 世界全物理前缀的前提下，**当前已无再压 10×（至 ~2.7 min）的物理空间**；剩余潜在提速主要为把客户端可用内存充裕（`≥10 GiB`）时的并发从 2 放回 3–4 或跨周期共享行情缓存（合计约 1.5×–2.5×）。因此 **R100 结案后暂不因工程优化打断 R101 研究主线**，继续在 R101+ 跟踪 `prepare_stock_studies` 与 `order_signals` 占比，待出现新主导热点或需突破单轮 20 分钟以内时再择机评估 Tier B。
   - **R101 常驻墙钟复盘确认（2026-12-09 19:33）**：R101 中央墙钟 `34.24 min`（含 ~6.8 min 出账前 Gate-1 书面修订停顿），扣除人工等待后的有效运行与 R100 几乎逐秒一致（机器 `689.7 s` vs `674.0 s`、合批补测 `274.8 s` vs `270.0 s`、A3 交付 `75.91 s` vs `75.93 s`、最低可用内存 `10.12 GiB`、峰值 RSS `1.39 GiB`）；确认 Tier A 稳定复现且当前无新的 10× 空间，继续推进 R102。
   - **R102 常驻墙钟复盘确认（2026-12-09 21:55）**：6 GiB 红线解锁 4 并发后，R102 在 **5/5 候选全触发 15 组补测（90 户，比 R99 多 25%）** 的满载下仍跑出主板历史最低 **`25.48 min`（机器 `10.71 min`、`order_signals 207.1 s`、A1 90 户合批 `327.7 s`、A3 交付 `72.8 s`、最低可用 RAM `11.30 GiB`、峰值 RSS `1.54 GiB`）**；确认已贴近不破坏 `program_identity()` 下的物理下界，无新的 10× 空间，继续推进 R103。
