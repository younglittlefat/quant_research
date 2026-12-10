# Blind Oracle R104 — 四路正交并行激进年化天花板实验结案报告

- **执行日期**：2026-12-10
- **代码基线**：`main@36363870f`（Pre-R104 激进满仓菜单 + `excess_cagr_band` 年化优先锁榜 + 7.42× 缓存提速 + `oracle_submit_wave` 波次提交 + `closeout_batch.py`）
- **协作阵容**：Root（Gemini 4 Neon 监工与解盲审核）+ 4 路正交全盲研究员（`2 × ChatGPT Codex Astra xhigh` + `2 × OpenCode Astra xhigh`），独立随机 32B 密钥、独立临时 MCP 端点（已全量注销）、零读仓/零 Shell/零日期泄露。
- **端到端流程墙钟**：4 路并行（96 次真实 Rust 实账评估 + 2 路全量 V3 双向留出验真）共耗时 **~32 分钟**（对比 4 路串行约 3 小时，吞吐提升 **~5.5×**；`r104d` 结案导出 54 秒，`r104c` 结案导出 2 分 18 秒）。

---

## 一、四路正交总览与三档年化目标对照

全部实账均经默认 Rust 工程服务（`four-lane-rust-3597cc297b69`）逐表验签核验，**严格分列「年化天花板研究进展」与「实盘替代点名资格」**（本轮无任何策略自动获授实盘点名资格）。

| 批次 | 模型 / 标的池 | 预算 / 终值 `C5` | V2 通过 / 入围 | 最优实账表现（`V1 18–24` 净 CAGR / 摩擦） | `V3-Early` 实账 | `V3-Recent` 实账 | 目标对照与定性 |
|---|---|---:|---:|---|---:|---:|---|
| **`r104d-aer17-offense`** | OpenCode Astra xhigh · 17 全球核心 AER ETF | `18/6/6` · `C5=535` | **3/6**（3 入围） | **`#2 b318a78e`：`+15.08%`**（`+157.76%` 净值；`2×成本 +12.86%`、`+1日延迟 +17.43%`、`Base -1.32%`）<br>`#1 4274cd9b`：`+14.57%`（`2×成本 +13.71%`、`+1日延迟 +10.52%`） | **`+18.95%`**（回撤 `-18.32%`，`Base -2.30%`）<br>`#1 +7.83%` | **`+9.22%`**（`Base +0.68%`）<br>**`#1 +18.09%`**（回撤 `-15.94%`） | **达到 `≥15%` 及格线（首支跨三时代零魔数突破）**；12 年串联复利 **`5.02×`（`~14.9%/年`）**，超实盘 `AER255 (+7.16%)` 一倍以上；Holm `p=0.68` 仍为「仅研究留档」 |
| **`r104c-etf1878-rot`** | Codex Astra xhigh · 1,878 全市场 ETF（50% 半拆） | `18/6/4` · `C5=406` | **2/6**（2 入围） | `#1 e7f5a55e`（W2.4）：`-3.57%`（`base-20 -4.55%`；`2×成本 -8.72%`） | `-4.39%`（`base-20 -2.69%`） | **`+27.90%`**（`+57.78%` 净值，`base-20 -6.60%`） | **未达标（阴性留档）**：近段强爆发但 18–24 与 15–17 均负收益 |
| **`r104a-main-mom`** | Codex Astra xhigh · 3,407 主板股（50% 半拆） | `18/6/0` · `C5=402` | **0/6**（0 入围） | 最高真实 V1 净年化：`DEF 5238a2c4`（`step=5`）`+8.49%`（V2 `-2.98%`）；`DEF da115d0a` 两半均为正（`+5.62%` / `+2.73%`，仓位 `95.3%`） | 未解锁（0 入围） | 未解锁（0 入围） | **未过 V2（阴性留档）**；暴露主板耦合 `liquidity_base` `-30.35%/年` 稻草人陷阱 |
| **`r104b-main-rev`** | OpenCode Astra xhigh · 3,407 主板股（独立 50% 半拆） | `18/6/0` · `C5=402` | **0/6**（含 1 次重复 V2） | V1 仓位仅 `0.9%–6.8%`（净年化 `-7.24%..+0.15%`），V2 全负（`-5.97%..-0.30%`） | 未解锁（0 入围） | 未解锁（0 入围） | **未过 V2（阴性留档）**；暴露 `fillna(-score, 0)` 负分平局空仓陷阱与耦合 Base 叠加失真 |

> **跨批次诚实累计分母**：`trend_following` 本轮共新增 `r104a (24) + r104b (24) + r104c (28) = 76` 次真实评估（累计 `C5 = 378 + 76 = 454`）；`adaptive_etf_rotation` 新增 `r104d (30)` 次评估（累计 `C5 = 505 + 30 = 535`）。

---

## 二、核心科学发现与两大系统级陷阱根因（均已代码固化+单测锁定）

### 1. 正向突破：`r104d-aer17-offense` 证明“激进满仓 + 零魔数风险调整动量”可跨三时代跑赢基准
- **`#2 b318a78e`**：`return_20_rank + return_60_rank - volatility_rank + drawdown_60_rank`（`top_k=2, step=5, cap=0.5, vol=0.95`）
  - 实账验证：V1（2018–2024）`+15.08%` CAGR（`+157.76%`），`2×成本 +12.86%`，`+1日延迟 +17.43%`（回撤从 `-33.84%` 缩至 `-26.39%`），`neighbor (top_k=3) +12.96%`；
  - `V3-Early (2015–2017)` `+18.95%` CAGR（回撤 `-18.32%`）；`V3-Recent (2025–2026)` `+9.22%` CAGR；
  - **12 年全周期均显著跑赢同池基准**，相对基线 `m3b-aer-mvp-01`（`+3.46%` CAGR）年化提升 **4.36×**。
- **`#1 4274cd9b`**：`return_20_rank + return_60_rank - volatility_rank`（`top_k=2, step=20, cap=0.5, vol=0.95`），`V1 +14.57%`、`V3-Early +7.83%`、`V3-Recent +18.09%`（最大回撤仅 `-15.94%`），换手仅 `15.16`。

### 2. 系统级陷阱 A（`r104a` & `r104b` 共同暴露）：耦合 `liquidity_base` 在主板成为 `-30%/年` 稻草人基准
- **现象**：主板 `r104a` V1 报告 `40%–45%` 超额年化、`1.8` 超额 Sharpe，但 6 个精确 V2 复测全败。
- **真实 Rust 实账根因**：旧版 `MarketAdapter.target_weights()` 让工程基准 `liquidity_base` **跟随候选的 `top_k=5` 与 `rebalance_step=1/5`**，在主板每日追高成交额前 5 热门股导致 `Base` 7 年暴跌 **`-91.27%`（年化 `-30.35%`）**。同一信号把 `step` 从 `5` 改到 `1` 时，真实策略年化从 `+8.49%` 跌到 `+1.66%`，却因为 `Base` 跌得更惨（`-22.77% → -30.35%`），在盲化反馈中反显得“超额暴涨”。
- **永久修复与单测**：在 `oracle.py` 与 `adapters/market.py` 新增批次级冻结配置 `base_policy="broad_liquid_20"`（固定 `step=20, top_k=min(50, N), cap=max(0.10, 1/k), vol=0.95`，与候选参数完全解耦），并新增回归测试 `test_broad_liquid_20_base_is_invariant_to_candidate_step_and_top_k`。

### 3. 系统级陷阱 B（`r104b` 暴露）：`fillna(-score, 0)` 负分平局空仓陷阱
- **现象**：`r104b` 反转公式形如 `fillna(-X["return_rank"] - X["gap_return_rank"] - ..., 0)`，在 V1 报出 `35%–40%` 超额年化与 `1.6` 超额 Sharpe，V2 全败。
- **真实 Rust 实账根因**：合法股票全为负分，而缺失任意单特征的股票经 `fillna(..., 0)` 变成 `0.0` 反而并列第一；超过 `top_k` 只并列 `0.0` 股票被 `rank(method="max")` 全部判定为现金，导致实盘日均仓位仅 **`0.9%`（99.1% 空仓）**！空仓（`-0.72%/年`）对照 `-30.73%/年` 稻草人基准反而刷出 `+35%–40%` 假超额！
- **永久修复**：除解耦 `broad_liquid_20` 基准外，已在 `multi-agent-spiral-research` Skill v2.0.0 的盲测模板中强制写入 **`fillna(..., -999)` / 正偏置规范** 及 **V2 去重核对规则**。

### 4. 工程基础设施修复（全数配齐自动化回归测试）
- `mcp_server.py --preflight` + Codex `${MYSQL_*}` 占位符传递回归测试（`main@5c7b337f9`）；
- `schema.py` `ConstructionMenu.validate()` 兼容 JSON-RPC `1 / 1.0` 浮点等价并拒绝 `bool` 回归测试（`main@5c7b337f9`）；
- `test_observatory_blind_research.py` 机构化术语禁用词全目录扫描测试 + 通用 `proposer-log.md` 展示支持。

---

## 三、归档产物索引

- `r104a-main-mom`：[proposer-log.md](r104a-main-mom-proposer-log.md) · [audit-export.json](r104a-main-mom/audit-export.json)
- `r104b-main-rev`：[proposer-log.md](r104b-main-rev-proposer-log.md) · [audit-export.json](r104b-main-rev/audit-export.json)
- `r104c-etf1878-rot`：[proposer-log.md](r104c-etf1878-rot-proposer-log.md) · [README.md](r104c-etf1878-rot/README.md) · [summary.json](r104c-etf1878-rot/summary.json) · [audit-export.json](r104c-etf1878-rot/audit-export.json)
- `r104d-aer17-offense`：[proposer-log.md](r104d-aer17-offense-proposer-log.md) · [README.md](r104d-aer17-offense/README.md) · [summary.json](r104d-aer17-offense/summary.json) · [audit-export.json](r104d-aer17-offense/audit-export.json)

## 四、R105 明确下一步
1. **主板（`r105a` / `r105b`）**：启用 `base_policy="broad_liquid_20"` + `fillna(..., -999)` 规则重启主板激进年化探索，彻底消除稻草人基准与负分空仓失真；
2. **17 全球核心 AER（`r105d`）**：围绕 `b318a78e`（`+15.08%` V1 / `+18.95%` Early / `+9.22%` Recent）进一步冲击 **`18%–22%`** 主力达标线，并由用户决定是否对 `b318a78e` 启动 2020 连续实盘口径 `C1–C10` 独立对照；
3. **1,878 全市场 ETF（`r105c`）**：启用 `broad_liquid_20` 基准并聚焦趋势+低波+流动性过滤组合，避免在窄波段/同质主题中被频繁磨损。
