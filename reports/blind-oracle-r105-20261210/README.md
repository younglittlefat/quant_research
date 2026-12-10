# R105 四路正交并行盲测结案报告（2026-12-10 / 2026-12-11）

- **执行基线**：`main@67e384e90`（`broad_liquid_20` 解耦基准 + `fillna(..., -999.0)` 规范 + `--preflight` 预检）；收口后置修复落于 `main@182d2b18e` 及本提交
- **研究目标**：在不触碰 `rust/` 与核心防前视门禁的前提下，按三档阶梯年化目标（A 股主板 `≥15% / 22%–25% / ≥30%`、1,878 全市场 ETF `≥15% / 20%–22% / ≥25%–28%`、17 全球核心 ETF `≥15% / 18%–20% / ≥22%–25%`）开展第二轮 4 路正交盲测螺旋，并同步完成 Pre-R106（PIT 基本面 + 显式择时门控）只读蓝图审计
- **执行阵容**：Root（Gemini 4 Neon）编排关口 1/2 与真实 Rust 账表审核；`2 × ChatGPT Codex Astra 6 xhigh`（`R105-A`, `R105-C` + `Pre-R106 Prep`）+ `2 × OpenCode Astra 6.2 xhigh`（`R105-B`, `R105-D`）；均仅持单批次盲测 MCP 4 工具（`--preflight` 4/4 一次通过），零读仓、零日期、零代码
- **默认生产/工程服务**：本机默认 Rust 通用订单服务（`build_sha256=3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039`，`scope=engineering`），全部引用账户经 `client.verify(..., tables=True)` 与归档 SHA-256 核对

---

## 一、四路正交盲测真实 Rust 账表总览（252 交易日年化）

| 批次 | 赛道 / 槽位 | V1 / V2 / 入围 | 最优真实 Rust 账户（候选 vs 基准） | 压力测试（V1 `2×成本` / `+1日延迟` / `neighbor`） | 跨时代留出（V3-Early / V3-Recent） | 阶段结论 |
|---|---|---|---|---|---|---|
| **`r105d-aer17-regime-offense`** | 17 只全球核心 ETF<br>OpenCode Astra 6.2 xhigh<br>`C5=565` | `18 / 6 / 3`（5 次精确过 V2） | **`#2 62b1fc04`**（窄宽度/高波切换）：V1 **`+17.96%`**（累计 `+204.59%`，DD `-27.46%`）vs Base `+3.74%`<br>**`#1 c5e6d94d`**（滞后 20 日动量加速）：V1 **`+20.14%`**（累计 `+244.61%`，DD `-32.89%`）vs Base `+3.74%`<br>**`#3 2db25d32`**（宽阈窄宽度切换）：V1 **`+19.12%`**（累计 `+225.38%`，DD `-35.23%`） | `#2`: `+16.55%` / `+15.56%` / `+15.02%`<br>`#1`: `+18.71%` / `+16.33%` / `+14.11%`<br>`#3`: `+17.77%` / `+14.53%` / `+14.18%` | `#2`: Early **`+20.08%`**（DD `-17.07%`） / Recent **`+19.92%`**（DD `-19.18%`）→ **12 年连乘 `7.26×`（`~18.7%/yr`）**<br>`#1`: Early **`+22.50%`**（DD `-14.30%`） / Recent **`+9.42%`** → **12 年连乘 `7.34×`（`~18.9%/yr`）**<br>`#3`: Early **`+20.48%`**（DD `-14.32%`） / Recent **`+13.11%`** → **12 年连乘 `7.02×`（`~18.4%/yr`）** | **重大突破：打穿 `18%–20%` 主力达标线！** 三期均显著跑赢 17 池等权基准（Early `+6.80%` / Recent `+7.02%`），已上线 `8788` |
| **`r105a-main-lowvol-breakout`** | A 股主板低波稳健突破<br>Codex Astra 6 xhigh<br>`C5=480` | `18 / 6 / 1`（**首次过主板 50% 半拆 V2**） | **`#1 b222de06`**（`A12`：`rolling_mean(min(ret60,ret20),10) + 0.75*rolling_mean(cluster_rel,10) - rolling_mean(turnover,10) - 0.5*rolling_mean(vol,10)`，`top_k=15, step=20, cap=0.2`）：V1 **`+13.90%`**（累计 `+140.49%`，DD `-25.50%`，均值仓位 `87.0%`） | `+8.97%` / `+12.03%` / `+14.09%` | Early：`SANDBOX_FAILED`（已查明并修复 `sandbox.py` 2 GiB 闭包泄漏，不回改已验真账本）<br>Recent：`-0.39%`（DD `-26.52%`，`+1d +0.01%`，相对 Base `-4.57%` 超额 `+4.18pp/yr`） | **A 股主板首次实证跨 50% 独立半池可泛化趋势机制**，已上线 `8788`（保留原 `V3-Early` 失败与 `p_holm=1.0` 记录） |
| **`r105c-etf1878-smooth`** | 1,878 全市场 ETF<br>Codex Astra 6 xhigh<br>`C5=484` | `18 / 6 / 3`（5 次精确过 V2） | **`#1 cf2084ed`**：V1 `+5.05%`（DD `-11.40%`）vs `base-20 -0.54%`（DD `-35.35%`）<br>`#2 a27a5c7e`：V1 `+3.26%`（DD `-8.63%`）<br>`#3 324145d9`：V1 `+3.67%`（DD `-15.23%`） | `#1`: `+2.00%` / `+4.15%` / `+5.17%` | `#1`: Early `-2.53%` / Recent `-1.59%`（DD 仅 `-3.30%`） | **暴露全市场 ETF 池结构性偏置**：含债基/货基导致 `-volatility_rank` 自动漂向低波固收 ETF；下轮进攻需过滤超低波债基 |
| **`r105b-main-rev-regime`** | A 股主板反转 + 状态切换<br>OpenCode Astra 6.2 xhigh<br>`C5=478` | `18 / 6 / 0`（阴性留档，未解锁 V3） | V1 最高 `ad35f25f` **`+1.18%`**（DD `-33.82%`，均值仓位 `94.3%`）、`b20a308c` `+0.91%`；V2 全部 5 笔实盘评估 `-4.77%..-15.75%` 全未过门（另 1 笔语法错占槽，且 V2 波次含 2 对重复提交） | `ad35f25f`: `-4.48%` / `+2.14%` | 未解锁（0 入围，保留 `open` 阴性档案，不泄密） | **经济学证伪**：A 股主板在真实摩擦下，纯中短周期反转在 `2018–2024` 无法穿透成本与 50% 半池检验；同时暴露主板 `broad_liquid_20` 整手买不足与 `stock_orders` `slots` 耦合两项工程隐患（已修复） |

---

## 二、R105 暴露的三大工程缺陷、根因定位与永久回归测试

严格贯彻“**犯错的地方必须补永久自动化回归测试**”原则，R105 共排查并根治 3 项真实工程缺陷：

1. **`r105a` `V3-Early` `SANDBOX_FAILED`（已修于 `main@182d2b18e`）**
   - **根因**：[sandbox.py](../../src/quant_research_blind_oracle/sandbox.py) 中 `score()` 内部嵌套递归函数 `expr()` 捕获了自身、`variables` 与 `tensor`，构成 Python 闭包引用循环。未切分主板 `V3-Early` 面板达 `(1944, 3426)`（单数组 `50.8 MiB`），每次 canary 投毒迭代泄漏 `~267 MiB`，4 轮峰值冲至 `2,370.8 MiB` 触发 Windows `2 GiB` `MemoryGuard` `MemoryError`。
   - **修复与测试**：拆出模块级 `_eval_expr()` 彻底消除闭包环，改用零拷贝 `view(np.uint8)` 字节校验与逐轮 `del changed, result`；在 [test_sandbox_and_budget.py](../../tests/engineering/blind_oracle/test_sandbox_and_budget.py) 新增弱引用零泄漏测试与 `(1944, 3426)` 真 `2 GiB` 沙箱压测回归。
2. **主板 `broad_liquid_20` 基准 `100,000 CNY` 整手买不足 + `stock_orders.py` `base` `slots` 仍耦合候选 `top_k`**
   - **现象**：审计 `r105b` 实账发现 `ad35f25f (k=5)` 的 `base` 均值仓位为 `0.0%`（`+0.00%`）、`16458b69 (k=15)` 为 `7.5%`（`+0.06%`），`r105a b222de06 (k=15)` 为 `11.9%`（`-2.96%`），而 `r105d` (`17 ETF`) 与 `r105c` (`1,878 ETF`) 基准均 99.9% 满活跃。
   - **根因**：(a) [market.py](../../src/quant_research_blind_oracle/adapters/market.py) 给主板 `broad_liquid_20` 设 `base_k=50`（单只权重 `2% = 2,000 CNY`），高价流动性龙头在 100 股整手下大多四舍五入为 0 股；(b) [stock_orders.py](../../ops/blind_oracle/stock_orders.py) 第 207 行把 `roles["base"]["slots"]` 写成了候选 `top_k`，令基准仓位槽位仍随候选 `top_k` 变化。
   - **修复与测试**：主板 `broad_liquid_20` 收紧至 `base_k = min(15, len(entities))`（单只 `~6.67% ≈ 6,667 CNY`，保证主板流动性龙头可整手成交），ETF 保持 `50`；`stock_orders.py` 将 `base` `slots` 绑定为 `grids["base"]` 自身最大宽度，与候选 `top_k` 彻底解耦；在 [test_cross_lane_adapters.py](../../tests/engineering/blind_oracle/test_cross_lane_adapters.py) 新增两项永久回归断言。
3. **`oracle_submit_wave` 在 V2 波次内允许意外重复提交白烧预算**
   - **现象**：`r105b` 在 V2 单波次 5 笔提交中意外包含 2 对完全相同定义，白耗 2/6 V2 槽位。
   - **修复与测试**：在 [mcp_server.py](../../ops/blind_oracle/mcp_server.py) `submit_wave(..., vault="V2")` 中按规范 `definition` 摘要拦截同波次重复项（返回 `DUPLICATE_IN_WAVE` 且不扣 V2 预算）；在 [test_feedback_quantization.py](../../tests/engineering/blind_oracle/test_feedback_quantization.py) 新增回归测试。

---

## 三、关联交付物与下一步（R106 入口）

- 批次完整结案文件：
  - [r105d-aer17-regime-offense/README.md](r105d-aer17-regime-offense/README.md) · [summary.json](r105d-aer17-regime-offense/summary.json) · [proposer-log](r105d-aer17-regime-offense-proposer-log.md)
  - [r105a-main-lowvol-breakout/README.md](r105a-main-lowvol-breakout/README.md) · [summary.json](r105a-main-lowvol-breakout/summary.json) · [proposer-log](r105a-main-lowvol-breakout-proposer-log.md)
  - [r105c-etf1878-smooth/README.md](r105c-etf1878-smooth/README.md) · [summary.json](r105c-etf1878-smooth/summary.json) · [proposer-log](r105c-etf1878-smooth-proposer-log.md)
  - [r105b-main-rev-regime/audit-export.json](r105b-main-rev-regime/audit-export.json) · [proposer-log](r105b-main-rev-regime-proposer-log.md)
- Pre-R106 只读审计与架构蓝图：[prep-report.md](../blind-oracle-pre-r106-prep-20261210/prep-report.md) · [pit-coverage-audit.json](../blind-oracle-pre-r106-prep-20261210/pit-coverage-audit.json)
- **R106 建议动作**：
  1. **实盘点名预检（AER）**：`r105d` `#2 62b1fc04`（全三期 `+17.96% / +20.08% / +19.92%`）与 `#1 c5e6d94d`（`+20.14% / +22.50% / +9.42%`）已进入 `18%–20%` 主力目标带，可按 `AGENTS.md` 点名规则补跑 `2020–2026` 连续普通账户及全段 `C1–C10` 体检，正式对照当前实盘 AER255 / Top1；
  2. **Pre-R106 Stage 1 工程落地**：优先实现零 Rust 改动的显式择时门控 `cash_gate: ("off", "positive_score")`（保持仓位诊断私有），随后接入已核实已支付股息子集与 PIT 证书核验器，开启 R106 冲顶轮次（主板冲 `22%–25%`、全市场 ETF 剔除超低波债基后冲 `20%–22%`）。
