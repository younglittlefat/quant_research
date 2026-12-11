# 盲测螺旋激进年化天花板研究计划（承接 R89–R103 · R104+ · 含机器与流程双 10× 墙钟优化）

> **当前进度（2026-12-11）**：本轮授权的 `3 × ChatGPT gpt-6-astra xhigh + 3 × OpenCode kk-vibe/gpt-6.2-astra xhigh` 六项任务均已交付验收，**R106探索结案，25%净年化目标未达成**。A/B/C各18 V1+6 V2、0入围；D为18 V1+6 V2，6个重放通过，中央锁定3项并完成6个V3。四路共102个成功运行，全部经济复盘、账表核验和归档。R105-D连续账户补证两位均不可点名；ETF分类排除仍未准入。四个临时MCP及全部子worktree均已清理。以下历史状态按发生顺序保留，不代表当前仍在运行。

- **文档状态**：**R105 第二轮四路并行盲测 + Pre-R106 准备已全部结案（2026-12-11，[R105 结案报告](../../reports/blind-oracle-r105-20261210/README.md)）— `r105d-aer17-regime-offense` 三支入围全线打穿 `18%–20%` 主力目标线（12 年连乘 `7.02×–7.34×`），`r105a-main-lowvol-breakout` 首次打通主板 50% 半拆 V2（V1 `+13.90%`）；已完成 R105 暴露的 3 项工程缺陷（沙箱 2 GiB 闭包泄漏、主板 `broad_liquid_20` 整手买不足与 `slots` 耦合、V2 同波次重复拦截）修复及永久回归测试，Observatory `#blind-research` UI/UX 已重构上线 `8788`**
- **立项日期**：2026-12-10
- **承接基线**：
  - `trend_following` 历史搜索分母自 R89–R103 收口基线 `C5 ≥ 378` 起严格续计（绝不重置）；
  - `adaptive_etf_rotation` 历史搜索分母自 M3b `m3b-aer-mvp-01` 结案基线 `C5 = 505` 起严格续计；
  - 盲测安全基线：M3a Round-2 红队复检 `GO`（[scorecard-r2.md](../../reports/blind-oracle-m3a-redteam-r2-20261210/scorecard-r2.md)）；主板 `2009–2013` 停牌/面值/公司行动原件裁决 M0b+M0c+M0d 全部冻结入库并经真实 Rust 复验；
  - 全部新批次结果自动直通 `quant_research_observatory`（端口 `8788`）「盲测研究」页面，支持与同池流动性基准、实盘当前 AER255、沪深 300、标普 500、纳指 100 一键叠加对比。
- **用户授权协作阵容（4 路正交 Astra 6.2 `xhigh` + Root 监工）**：
  - **Root（Gemini 4 Neon）**：总架构师、Pre-R104 前置工程审核、每轮关口 1（冻结菜单与批次初始化）与关口 2（机械锁定、一次性留出验真、解盲经济复盘、8788 展示核验与 `ops/verify_gate.ps1` 提交）。
  - **4 路并行盲测研究员（均仅持 MCP 4 工具，零读仓/零 Shell/零日期/零代码）**：
    - `2 × ChatGPT Codex Astra`（`codex / gpt-6.2-astra`，`reasoningEffort=xhigh`）
    - `2 × OpenCode Astra`（`opencode / kk-vibe/gpt-6.2-astra`，`variant=xhigh`）

---

## 一、核心目标：先摸清真实可成交的“年化收益天花板”

M3b 首场低波 MVP（`m3b-aer-mvp-01`）证明盲化 24 维 PIT 特征足以支撑真实科学发现（头号策略 `ef0bf91b` 在 2015–2026 全部 12 年中有 10 年跑赢同池流动性基准），但其受限于默认保守菜单（`volatility_target ∈ {10%, 15%}`、`weight_cap ∈ {10%, 20%}`），导致 44% 资金长期闲置在无息现金中，年化收益被压制在 `3.5%–11.7%`。

**R104+ 螺旋的核心转向**：
1. **先不管最大回撤、波动率与夏普上限**，解除保守仓位锁，系统探索纯多头现货、零杠杆、真实整手/涨跌停/税费撮合下，各资产池与机制族能够达到的**真实样本外年化收益（CAGR）天花板**；
2. **冻结三档阶梯年化目标（2026-12-10 用户确认，以 `V1 2018–2024` 七年完整牛熊净 CAGR 为锚，同时要求 `2×成本 / +1日延迟` 回落 ≤ 4–5pp 且早/近两段留出 V3 均保持正超额）**：

| 赛道 | 同期现实参照（18–24） | **及格线**（值得深化） | **主力达标线**（强进攻合格） | **冲顶天花板线**（真突破即止） |
|---|---|---:|---:|---:|
| **A 股主板（R104-A / B）** | 沪深 300 `+1.45%` | **≥ 15%** | **22% – 25%** | **≥ 30%**（衔接 R89–R103） |
| **1,878 全市场 ETF（R104-C）** | 17 池等权 `+4.73%` | **≥ 15%** | **20% – 22%** | **≥ 25% – 28%** |
| **17 全球核心 AER（R104-D）** | 实盘 AER255 `+7.2%` / 标普 `+15.3%` / 纳指 `+21.6%` | **≥ 15%** | **18% – 20%** | **≥ 22% – 25%**（逼近或超越满仓纳指） |

3. **严防“假天花板”的四条硬底线（绝不妥协）**：
   - **盲化与零前视不变**：严格经 `BlindOracle` 24 维 PIT 特征、4 截止日未来投毒金丝雀、脱敏量化反馈与 M3a Round-2 封堵口径执行；主板严守 `0` 科创板 / `0` 创业板（仅沪深主板普通股，含历史退市股维持无幸存）；
   - **真实 Rust 摩擦压力**：所有 V1 候选同步经默认 Rust 服务检验 `2× 成本` 与 `+1 日延迟`，双压力下方向倒挂或崩盘者淘汰；
   - **互不相交 50% 资产半拆（V2）**：主板与全市场 1,878 ETF 强制启用 `asset_split=True`，剔除单押个别妖股的幸存巧合；
   - **双向跨时代留出验真（V3，一次性）**：主板使用 `V3-Early (2010-01-04..2017-12-29，含 M0b+M0c+M0d 原件裁决)` + `V3-Recent (2025-01-02..2026-12-07)`；ETF 使用 `V3-Early (2015-01-05..2017-12-29)` + `V3-Recent (2025-01-02..2026-12-07)`，严格保留失败惩罚（`p=1.0`）与 Holm 校正，如实标示 `exposure_status`，并严格分列「年化天花板探索成果」与「实盘替代点名资格」。

---

## 二、Pre-R104 必要工程前置（解锁激进菜单）

不动 `rust/` 与核心防前视代码，仅在 `src/quant_research_blind_oracle/` 与 `ops/blind_oracle/` 落地三项小改动并过全仓门禁：
1. **批次级自定义 `ConstructionMenu` 校验**：[market.py](../../src/quant_research_blind_oracle/adapters/market.py) 改用当前批次冻结的 `config["menu"]` 校验（而非硬编码默认保守菜单），支持以下激进上限：
   - **主板激进菜单**：`top_k ∈ {3, 5, 8, 10, 15}`、`volatility_target ∈ {0.50, 1.00}`（`1.00` ≈ 满仓无现金缩放）、`weight_cap ∈ {0.20, 0.35}`、`rebalance_step ∈ {1, 5, 10, 20}`；
   - **ETF 激进菜单**：`top_k ∈ {2, 3, 5, 10}`、`volatility_target ∈ {0.50, 1.00}`、`weight_cap ∈ {0.20, 0.35, 0.50}`、`rebalance_step ∈ {5, 10, 20}`。
2. **激进批次支持年化优先锁定排序（`finalist_rank_by`）**：在批次冻结配置中新增可选字段 `finalist_rank_by ∈ {"excess_sharpe", "excess_cagr_band"}`（默认仍为 `excess_sharpe` 向后兼容）；激进天花板批次冻结为 `"excess_cagr_band"`（以 V1 量化超额年化下界为主序、超额 Sharpe 为次序、定义摘要为决胜序），仍强制要求 V2 精确匹配通过。
3. **跨进程冷读预热与波次提交**：配合下文双 10× 提速项，避免主板首查触发 MCP 单次调用超时。

---

## 三、R104 四路完全正交并行分工（2 × Codex Astra + 2 × OpenCode Astra）

四路在 **标的池 × 机制族 × 调仓频率 × 集中度** 四维彻底正交，各自绑定独立盲测批次 ID、独立随机密钥与独立 MCP 端点，零写入冲突：

| 批次代号 | 槽位与模型 | 适配器与池规模 | 冻结激进菜单 | 专属机制族（严禁重叠） | 预算（V1 / V2 / 入围） |
|---|---|---|---|---|---|
| **`r104a-main-mom`** | `Codex Astra xhigh` #1 | `trend_mainboard`（3,407 主板股，50% 真半拆，V3 含 `2010–2017` + `2025–2026`） | `top_k: [3, 5, 8, 10]`<br>`vol_target: [0.5, 1.0]`<br>`cap: [0.2, 0.35]`<br>`step: [1, 5]` | **强势趋势突破 / 量价加速 / 聚类领涨族**（`return_20/60_rank`、`drawdown_20/60_rank`、`amount_ratio_5_20`、`cluster_rel_return_rank`） | `18 / 6 / 3` |
| **`r104b-main-rev`** | `OpenCode Astra xhigh` #1 | `trend_mainboard`（独立密钥 50% 真半拆，V3 含 `2010–2017` + `2025–2026`） | `top_k: [5, 8, 10, 15]`<br>`vol_target: [0.5, 1.0]`<br>`cap: [0.2, 0.35]`<br>`step: [5, 10, 20]` | **超跌错杀反转 / 缩量回踩 / 微结构位置 / 波动压缩 + PIT 状态门控**（`-return_rank`、`-gap_return_rank`、`close_pos_in_range`、`intraday_range_rank`、`vol_ratio_5_20`、`dispersion/breadth_percentile`） | `18 / 6 / 3` |
| **`r104c-etf1878-rot`** | `Codex Astra xhigh` #2 | `trend_etf`（1,878 只全市场场内 ETF，启用 **50% 资产半拆**，V3 `2015–2017` + `2025–2026`） | `top_k: [2, 3, 5]`<br>`vol_target: [0.5, 1.0]`<br>`cap: [0.35, 0.5]`<br>`step: [5, 10, 20]` | **全市场行业/主题/跨境 ETF 集中动量 + 回撤韧性 + 量能扩散**（无印花税、无个股退市雷） | `18 / 6 / 3` |
| **`r104d-aer17-offense`** | `OpenCode Astra xhigh` #2 | `aer_etf`（17 只全球核心宽基/美股/黄金/行业 ETF，V3 `2015–2017` + `2025–2026`） | `top_k: [2, 3, 5]`<br>`vol_target: [0.5, 1.0]`<br>`cap: [0.35, 0.5]`<br>`step: [5, 20]` | **高集中度动量 / 趋势突破 / 波动扩张进攻切换**（实测去掉 44% 现金与 10% 上限后相对 AER255/标普/纳指的真实上限） | `18 / 6 / 3` |

---

## 四、机器墙钟 × 流程墙钟双 10× 优化计划

所有提速严格遵守 `AGENTS.md` 性能持续纠正规范：**先读分阶段实测基线 → 固定输入/代码/缓存做 A/B → 必须通过全部 Parquet 账表逐字节一致核验 → 不放松任何 PIT/审核/安全门禁**。

### 4.1 机器墙钟（目标：相对原 `118.61s` 再突破至冷启动 `≤15s`、热查询 `<6–8s`）

当前基线（`main@1664076c0`，7 年 1,704 股主板 24 特征 V1）：冷 Q1 = **`123.56s`**（读特征 `27s` + 准备市场包 `59s` + Rust `8s` + 反馈 `6s` + 其他 `23s`），热 Q2 = **`12.43s`**（准备及打包 `3.5s` + Rust `6.4s` + 反馈 `2.4s`）。

| 编号 | 优化抓手 | 目标消除瓶颈 | 预期降幅 | 一致性护栏 |
|---|---|---|---|---|
| **M-Opt 1** | **跨进程只读面板 & `stock_panel` 本地盘缓存**（按 `source_sha256 + supplement_sha + window + entities_sha + seed_id` 命名存入只读本地缓存目录，校验 SHA-256 后 mmap 复用） | 消除每次重启 MCP / 新批次的 `27s + 59s = 86s` 冷读与解包 | 主板冷 Q1 **`123s → ~14s`**（**~8.8×**）；1,878 ETF 冷 Q1 同步压至 `<10s` | 冷/热两侧 72/72 Parquet 逐字节一致 |
| **M-Opt 2** | **反馈读账与 Bootstrap 向量化**（复用 `daily_equity` 内存缓冲避免重复 SMB 读回；向量化 128 次环形块 Bootstrap 取代 Python 循环） | 消除主板热查询反馈计算 **`2.4s → <0.3s`** | 单次热查询再省 **`2.1s`** | 固定种子序列化反馈 JSON 逐字节一致 |
| **M-Opt 3** | **订单形成共享内存与去重归档**（`stock_orders.py` / `etf_orders.py` 跨同批次查询复用已验证 CAS 对象清单，避免重复 `file_reference` 哈希扫描与重复写盘） | 压缩热查询「准备及打包」 **`3.5s → <1.2s`** | 单次热查询再省 **`2.3s`**；主板热查询冲击 **`7–8s`**（相对原 `118.61s` 达 **15×**） | `client.ps1 verify --tables` 全通过、全表 SHA 逐字节一致 |

### 4.2 流程墙钟（目标：单轮完整盲测交付从串行 ~45 分钟压至 **≤4–5 分钟，~10×**）

| 编号 | 优化抓手 | 消除的流程等待 | 预期提速 |
|---|---|---|---|
| **P-Opt 1** | **MCP 波次批量提交工具 `oracle_submit_wave`**（支持盲测 Proposer 每回合一次提交 `3–5` 个独立假说并在预算原子扣减后顺序/流水线返回结果） | 将 24 轮串行 LLM 往返压缩至 **5–6 轮**，砍掉 75% LLM 思考与工具往返空等 | **3.5×–4.5×** |
| **P-Opt 2** | **4 路正交 Astra 并发编排**（2 × Codex + 2 × OpenCode 同时探索 4 个无重叠批次，共享单台 Rust 队列有序消化） | 4 个方向并行推进而非串行排队 | **~3.5× 吞吐** |
| **P-Opt 3** | **一键自动结案与 8788 观测台直通**（Root 单命令执行 `seal-finalists → unseal-v3 → 跨期多基准报表 → 8788 观测台刷新`，零手工拼脚本） | 压缩 Root 复盘与交付整理墙钟 **`15 min → <1 min`** | **>10×** |

---

## 五、螺旋轮次追踪台账（承接 R103 → R104+）

| 轮次 | 状态 | 批次 / 标的池 | 主导机制与激进菜单 | V1 最高年化 / 超额 | V2 通过 | V3-Early / V3-Recent 实账年化 | 机器/流程墙钟实测 | 结论与下轮方向 |
|---|---|---|---|---|---|---|---|---|
| **M3b (基线)** | 已结案 | `m3b-aer-mvp-01`（17 ETF 低波） | `drawdown_20_rank - volatility_rank`（`vol=10%, cap=10%`，均值仓位 `56%`） | `+3.46%`（`ex_sh +1.05`） | `3/5` | `+11.68%`（补充） / `+5.58%`（`p_holm=1.0`） | 热 `~8.3s` / 总 `~15m` | 验证盲研闭环可行，确认仓位锁是收益瓶颈 |
| **Pre-R104** | 已结案（`main@36363870f`） | 激进菜单 + 双 10× 提速工程 | 批次级激进菜单、`excess_cagr_band` 排序、`panel_cache`、`oracle_submit_wave`、`closeout_batch.py` | — | — | 216/216 主板 + 252/252 ETF Parquet 逐字节一致 | 冷 `122.96s → 16.57s`（**7.42×**）；热 `10.79s`；结案 `1.84s` | 全绿通过 237 门禁测试，后续补齐 `--preflight` / `1/1.0` / `broad_liquid_20` 回归测试 |
| **R104-A** | 已结案（阴性留档） | `r104a-main-mom`（主板动量突破，`C5=402`） | `Codex Astra xhigh` #1，`top_k ∈ {3,5,8,10}` 满仓（均值仓位 `88%–97%`） | V1 真实最高 `+8.49%`（`step=5`）；`Base -30.35%` 扭曲 | `0/6` | 未解锁（0 入围） | 与 B/C/D 4 路并行总墙钟 ~32m | 暴露耦合 `liquidity_base` `-30%/年` 稻草人陷阱；已新增 `broad_liquid_20` 解耦基准供 R105 使用 |
| **R104-B** | 已结案（阴性留档） | `r104b-main-rev`（主板反转微结构，`C5=402`） | `OpenCode Astra xhigh` #1，`top_k ∈ {5,8,10,15}` 满仓 | V1 `-7.24%..+0.15%`（`fillna(-score,0)` 平局致仓位仅 `0.9%`） | `0/6`（1 重复） | 未解锁（0 入围） | 与 A/C/D 4 路并行总墙钟 ~32m | 暴露负分 `fillna(..., 0)` 空仓陷阱与 V2 重复提交；已写入 Skill v2.0.0 硬约束 |
| **R104-C** | 已结案（已上 8788） | `r104c-etf1878-rot`（1,878 ETF 主线，`C5=406`） | `Codex Astra xhigh` #2，`W2.4` 延迟动量回踩（`top_k=3, step=20`） | `#1 -3.57%`（`base-20 -4.55%`） | `2/6` | Early `-4.39%` / Recent **`+27.90%`** | 结案导出 2m18s；并行总墙钟 ~32m | 近段爆发但长周期未达 `15%` 线，R105 启用 `broad_liquid_20` 与低波过滤 |
| **R104-D** | **已结案（已上 8788 · 达及格线）** | `r104d-aer17-offense`（17 全球核心，`C5=535`） | `OpenCode Astra xhigh` #2，`#2 b318a78e`：`ret20+ret60-vol+dd60`（`top_k=2, step=5`） | **`+15.08%`**（`2×成本 +12.86%` / `+1日延迟 +17.43%` / `Base -1.32%`） | **`3/6`** | Early **`+18.95%`** / Recent **`+9.22%`**（`#1 +18.09%`） | 结案导出 54s；并行总墙钟 ~32m | **首支跨 12 年串联 `5.02×`（`~14.9%/年`）零魔数突破**；R105 冲击 `18%–22%` 主力线 |
| **R104 后置** | 已完成 | 协作 Skill 演化与精简（`v2.0.0`） | 升级 `.agents/skills/multi-agent-spiral-research/`，新增双模（白盒串行 + 盲测多路波次并行）与 R104 全量防呆清单，删改过时单模/硬编码模型假设 | — | — | — | — | 已同步更新 `SKILL.md`、`references/*` 与 `CHANGELOG.md` |
| **Observatory v2** | 已验收上线 | 8788 盲测按 Lane 组织 + 两类 12 基准 | `#blind-research` 总览→三方向卡片→跨批次入围总榜；市场股债 ETF（含 **5年国债 `511010`**）+ 5 实盘策略 & AER255（含银行近段新建 Rust 独立户 `f68c8f59` 467 日） | — | — | 91 pytest + 浏览器 13 条 SVG 全绿 | — | [实盘基准清单](../../reports/blind-oracle-live-bases-20261210/README.md) |
| **R105-A** | **已结案（已上 8788 · 首次主板过 V2）** | `r105a-main-lowvol-breakout`（主板低波稳健突破，`C5=480`） | `Codex Astra 6 xhigh` · `A12`：`rolling_mean(min(ret60,ret20),10)+0.75*cluster-turnover-0.5*vol`（`top_k=15, step=20`） | **`+13.90%`**（累计 `+140.49%`，DD `-25.50%`，`2×成本 +8.97%` / `+1d +12.03%` / `neighbor +14.09%`） | **`1/6`** | Early：`SANDBOX_FAILED`（已修闭包泄漏）/ Recent：`-0.39%`（vs Base `-4.57%`） | `--preflight` 全绿 | 首次跨 50% 主板半池泛化；已根治未切分 `V3-Early` 2 GiB 沙箱 OOM 并补回归测试 |
| **R105-B** | 已结案（阴性留档） | `r105b-main-rev-regime`（主板超跌反转+状态切换，`C5=478`） | `OpenCode Astra 6.2 xhigh` · 中短周期超跌回踩 + 波动/宽度门控（均值仓位 `94.3%`） | V1 最高 `+1.18%`（`2×成本 -4.48%`）；V2 全部 `-4.77%..-15.75%` | `0/6`（含 2 对重复） | 未解锁（0 入围） | `--preflight` 全绿 | 证伪主板纯中短反转；同时暴露主板 `broad_liquid_20` 整手买不足、`stock_orders` `slots` 耦合与 V2 重复提交，均已修复并补测试 |
| **R105-C** | 已结案（已上 8788） | `r105c-etf1878-smooth`（1,878 ETF 流动性过滤慢趋势，`C5=484`） | `Codex Astra 6 xhigh` · 低波平滑动量轮动（`step=10/20`） | `#1 +5.05%`（DD `-11.40%` vs `base-20 -0.54% / -35.35%`） | `5/6`（入围 `3`） | Early `-2.53%` / Recent `-1.59%`（DD `-3.30%`） | `--preflight` 全绿 | 暴露 1,878 全市场池含债基/货基致 `-volatility_rank` 漂向固收；R106 需过滤超低波债基 |
| **R105-D** | **已结案（已上 8788 · 达主力达标线！）** | `r105d-aer17-regime-offense`（17 全球核心动量+择时，`C5=565`） | `OpenCode Astra 6.2 xhigh` · `#2 62b1fc04`（窄宽度/高波切换）& `#1 c5e6d94d`（滞后 20 日加速） | **`+17.96%` / `+20.14%`**（`2×成本 +16.55%/+18.71%`，`+1d +15.56%/+16.33%`；Base `+3.74%`） | **`5/6`**（入围 `3`） | `#2`: Early **`+20.08%`** / Recent **`+19.92%`**（12 年 `7.26×`）；`#1`: **`+22.50%`** / **`+9.42%`**（`7.34×`） | `--preflight` 全绿 | **打穿 `18%–20%` 主力目标线！** 可按点名规则推进 2020 全段 `C1–C10` 体检对照实盘 AER255 |
| **Observatory UI Polish** | 已上线（`main@34366662c`） | 8788 `#blind-research` 交互与布局重构 | `Anti2 Claude Opus 5.5 High` 先写方案再实现：6 列零溢出总榜、因子/参数芯片、点击即滚动对比区、双栏色点 pill 基准勾选器 | — | — | `111 passed` + 线上 `8788` 真机 4K/1440/390 A++ 全绿 | — | [重构方案](../../reports/blind-oracle-ui-polish-20261210/redesign-plan.md) |
| **Pre-R106 准备** | **已完成** | PIT 基本面接入 + 显式大择时门控设计 | `Codex Astra 6 xhigh` 只读审计 `qlib_data`（1,128 表）+ NAS CAS（94.7 万对象）与 Tushare 8000 积分边界 | — | — | 发现 `stock_income_statement` 2,184 条修订覆盖、`2010–2014` `daily_basic` 主板仅 16 股/年、暴露 `0.05` 分箱可反推交易日数 | — | 蓝图建议先落零 Rust 改动 `cash_gate: ("off","positive_score")`，再建 `pit.py` 证书核验与已核实股息子集：[prep-report.md](../../reports/blind-oracle-pre-r106-prep-20261210/prep-report.md) |
| **R105 后置修复** | 已完成 | 3 项系统缺陷根治 + 永久回归测试 | 1) `sandbox.py` 消除嵌套闭包泄漏（`main@182d2b18e`）；2) 主板 `broad_liquid_20` 收紧 `base_k=15` + `stock_orders.py` 解耦 `base` `slots`；3) `submit_wave` 拦截 V2 同波次重复 | — | — | 全套 `blind_oracle` 与 `verify_gate.ps1` 全绿 | — | 为 R106 彻底扫清主板基准、V3-Early 内存与 V2 重复三大障碍 |

## 六、R106 启动与派工（2026-12-11）

### 目标与证据口径

本次用户批准前述步骤 1（现金门控、集中进攻菜单、进攻 ETF 池、四路探索）及步骤 2（R105-D 两候选的实盘点名体检），并明确要求六个 Agent 正交分工、及时记账、不做过度工程。起点 `main@a4a9de083`；启动前主树干净，仅主工作树，可用内存约 15.2 GiB。这些是启动观测值，不代表后续资源保证。

- 研究优先目标为扣费后的普通账户 CAGR **严格大于 25%**，保留冲击 30% 的方向。沿原 V1 完整牛熊窗口作为探索锚，不通过挑选最好的年份或更换年化分母宣称达标；按原合同报告成本、延迟和跨窗口表现。最大回撤与波动完整披露，本阶段不新增风险上限。
- 25% 是待检验目标。此前“减半熊市回撤就能机械提高 3–4pp 年化”“放开 Top1 会确定性增加 6–10pp”等说法无实账支持，不能作为收益承诺或本轮预期结果。集中持仓和空仓择时均可能降低收益。
- R104/R105 已揭示的 Early/V1/Recent 区间均保留已曝光标记；新研究员的盲化不使这些历史重新成为未见样本外。独立起账的三段净值连乘只是描述性拼接，不等同跨 12 年连续账户。
- R105-B 的阴性结论限于已检验的公式、池和执行口径，不推广为全部反转机制已被证伪。本轮不继续这些实现，将槽位分配给两个不同的主板趋势机制。
- 正式点名另按 [点名规则](live-strategy-nomination.md) 检验 2020 起普通连续账户、C3 余量、回撤及两项摩擦压力，展示 C1–C10。研究突破不自动切换实盘。

### 六个名额与依赖顺序

| 名额 | 模型 | 任务及边界 | 当前状态 |
|---|---|---|---|
| ChatGPT 1 | `gpt-6-astra / xhigh` | Stage 1：现金门控、ETF Top1/cap=1 兼容、历史可得分类下排除货币/纯债 ETF；只做本轮实际所需的框架改动 | 门控/Top1已验收提交，worktree已清理；分类子项未准入 |
| ChatGPT 2 | `gpt-6-astra / xhigh` | R106-A：主板中期趋势持续与簇内一致领涨，低拥挤/稳健延续；与 B 的突破事件机制分开 | 18+6完成，0入围；Root已验收/复盘，worktree已清理 |
| ChatGPT 3 | `gpt-6-astra / xhigh` | R106-C：原全市场 ETF 池的相对动量与量能持续、集中配置及现金门控；分类剔除缺证据后的替代假设见下 | 18+6完成，0入围；Root已验收/复盘，worktree已清理；分类排除未完成 |
| OpenCode 1 | `kk-vibe/gpt-6.2-astra / xhigh` | R105-D：`62b1fc04`、`c5e6d94d` 的 2020 起连续账户及 C1–C10，同窗比较当前 AER255/Top1 | 已独立验收，均不可点名；worktree已移除，两个临时副本已入D盘cleanup |
| OpenCode 2 | `kk-vibe/gpt-6.2-astra / xhigh` | R106-B：主板波动压缩后的量价突破与簇内加速，事件启动机制；不重复 A 的稳态领涨排序 | 18+6完成，0入围；Root已验收/复盘，MCP/worktree已清理 |
| OpenCode 3 | `kk-vibe/gpt-6.2-astra / xhigh` | R106-D：17 全球核心 ETF 的绝对趋势/市场状态现金择时与集中大类配置 | 18+6及6 V3完成；全部账表验收，未达25%；MCP/worktree已清理 |

这里的“正交”指事前分工的研究问题及资产范围不同，不预先声称收益统计不相关。四个盲测 Agent 用全新上下文，仅接各自 Oracle MCP，不参与工程或接触真实标的/日期/历史收益。每个独立批次沿用 `18 V1 / 6 V2 / 最多 3 入围` 的预算计划；准确菜单、源码及输入摘要、父策略/必要控制、C5 累计基线和历史曝光快照在开批前冻结。累计搜索分母从中央逐项核对，不能拿 R105 并行批次最大值冒充全 lane 精确值，也不能重置。

主板预定 `top_k=[5,8,10]`，ETF 预定 `top_k=[1,2,3]`（全球核心优先 1/2）；具体合法组合按现有构建菜单冻结。现金门控为可选 `off/positive_score`，作为公共构建能力，不能把参数变体冒充独立机制。每个注册 lane 完整候选数与经济复盘仍按共同合同核对，V1 查询次数、控制和压力情景均不直接冒充交付数。

已派发的线程与任务记录：

- [R106 Stage 1: cash gate, concentrated ETF menu and PIT attack universe](t3-thread://v2/abc1586d-4c34-4c47-85be-14ecad9ed3fb/thread:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar106-stage1-codex-astra6-xhigh-20261211)。任务 ID：`node:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar106-stage1-codex-astra6-xhigh-20261211`。
- [R105-D: 2020 continuous-account C1–C10 and live baseline nomination c...](t3-thread://v2/abc1586d-4c34-4c47-85be-14ecad9ed3fb/thread:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar105d-nomination-opencode-astra62-xhigh-20261211)。任务 ID：`node:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar105d-nomination-opencode-astra62-xhigh-20261211`。

两项委托均禁止转派和自行 Git 提交。它们的完成事件会唤醒 Root；不轮询运行中的 delegate。剩余四个名额尚未创建，不记作“六路已运行”。工程 Agent 不持有生产研究 owner；R105 补证与 R106 新批次不能争抢同一个中央任务/lease。六个 Agent 名额不等于六个计算 worker，沿现有服务队列及最大四 worker 的资源规则执行。

实际隔离目录：框架实施为 `C:/Users/zijunliu/.t3/worktrees/quant-research/t3-05286bbb-4df66676c7f6eb0c`（`t3/r106-cash-gate-etf-eligibility`）；R105 体检为 `C:/Users/zijunliu/.t3/worktrees/quant-research/t3-cd9cd9d2-3ec184a25a525121`（`t3/r105d-candidate-account-validation`）。两者仍在使用，尚无清理迁移。若体检仍占用计算 worker，四路盲测分批入队，不能把 Agent 配额变成超额计算并发。

### 验收、记录和清理

1. 框架只实现已批准的现金门控、菜单和有证据的 ETF 分类。`off` 保持历史定义与账户行为；`positive_score` 在排名前筛除非正分，未用席位留现金，空目标在实际订单中产生卖出，真实停牌/跌停等残余持仓如实保留。Base、邻居与候选边界明确，仓位诊断保持私有。
2. 进攻 ETF 分类先核已有资料的历史可得性，不能用今天基金名单或事后全期波动筛池。若缺证据，报告精确受阻范围及最小可执行替代；现金门控与其他已具备条件的方向继续，不扩成全量财报/分类补采项目。
3. Root 检查实际 diff 和代表账户，按变更路径运行必要验证，通过 `ops/verify_gate.ps1` 后提交、绑定最终代码，再执行各批次 MCP 预检和派发。只对实际错账、错误发单或泄漏新增必要反例，不加签名体系、专机、守卫、通用证书框架或推测性性能项目。
4. 正式结果经默认 Rust 服务，引用前独立 `verify --tables`，保留订单、持仓、现金、NAV、环境、run ID 与归档摘要。所有已回测候选补经济复盘，失败与未执行项不抹去；中央结果仍是权威，本节仅为 Git 派工及进度记录。
5. 每个工程/研究交付、Root 验收、开批、解盲和清理里程碑及时更新本文。读取现有计时，区分机器、队列和研究活动，不制造新时钟账本；不承诺预估提速倍数。
6. worktree 待工作结束、改动集成、唯一证据归档并实际回读后逐个清理，同时注销相应临时 MCP。移除失败时，先核绝对源/目标及运行依赖，再将可丢弃副本移至 `D:/cleanup/blind-oracle-r106-20261211/` 并记录映射。仍被依赖的源码、工具链和唯一证据不挪入 cleanup。

当前未产生 R106 收益结果，未宣称 25% 目标达成；本节不是已完成研究结案。

### Stage 1 首个里程碑（2026-12-11，Agent 回报，待 Root 验收）

- ETF `top_k=1 / weight_cap=1.0` 已被原菜单支持，本次只补验证，不新增实现层。Agent 已在现有 schema/market/oracle/feedback 中实现 `cash_gate_v1`，报告 off 保持旧定义、positive_score 仅影响候选/neighbor；真实 Rust 清仓及针对性测试仍在执行，尚未合入或准入。
- Agent 验读的冻结 ETF packet 为 `987da1b8…`（短码仅用于进度识别，完整 SHA 待交付），58,609,768 bytes，1,878 只含 131 只历史退市。其 raw/master 的 `fund_basic` 仅有 code/name/list/delist/status，缺分类与分类历史可用日期。此事实仅覆盖已核材料，不证明其他归档无相应来源。
- Root 已明确拆分验收：有界核查结束仍缺证据时，R106-C 的进攻分类池保留未准入；不扩大补采、不用当前名称或历史波动代替分类。现金门控通过后，A/B/D 可分别预检并派发，C 的缺口不阻挡其他方向。当前仍只有工程与 R105-D 补证两个 Agent 在工作。

### Stage 1 第二个里程碑及 C 路调整（2026-12-11）

Agent 回报三类适配器的真实 Rust `buy → empty` 账户已通过卖出、持仓和现金断言：普通/双成本下一交易日清仓，延迟情景再晚一日，neighbor 未填满席位保留现金；ETF off 与 legacy 全账表 SHA 一致。报告打印曾误用回执字段名，须从原成功 run 读回，不重算。全现金股票账户另暴露空 orders 省略 `old_quantity` 导致反馈读取崩溃，Agent 已在现有 evaluator 限定至开启门控且空 orders 的路径修复，仍在验证。上述均为委托方回报，Root 尚未最终独立验收、合入或开放正式批次。

分类核查已收束：Agent 报告 `fund_info` 为空；另一 `fund_basic_snapshot.csv` 原件短码 `7a5baf7f…` 有 28,984 行及 `fund_type`，但没有分类披露/版本生效时间和纯债细分证明。完整 SHA 与原件引用随最终工程交付；保留“分类排除未完成”，不宣称已有进攻分类池。

为继续已授权的 25%+ 目标，Root 在查看 R106 候选收益前调整 C 的研究问题：**保留已准入的全市场 ETF 历史池，测试相对动量及量能持续、集中配置与现金门控，不沿用 R105-C 的强负波动率惩罚**。这属于 R105-C 的机制变体，不是新资产分类能力，也不能保证不持有债/货基。原定按 PIT 分类剔除货币/纯债的子项仍受阻；替代研究与它分别记录。现有 24 特征与构建菜单即可表达，不新增数据工程。必要对照、公式、预算和准确输入在开批前冻结；最终用真实持仓解释是否仍偏向固收，不能凭低回撤反推资产种类。C 可在框架验收后与 A/B/D 一起进入预检及按资源入队。

### Root 验收、开批与首批派发（2026-12-11）

Stage 1 十个文件逐字集成至主树；原 8 个成功 run 在主树独立 verify/readback，9 个专项测试通过（12.29s），没有重算。提交 `24668990f9e6dc87e35797aeadf41c4fdcf241a5` 经门禁 docs + Python **180 passed / 11 skipped**（45.80s）。跳过的是需显式 NAS 的服务用例，本次另有实际专项读回；原未定义诊断负例 warnings 保留。[工程交付及限制](../../reports/blind-oracle-r106-20261211/stage1/README.md)。只修正工程报告 A/B 旧示例，未修改已验收源码。

工程 worktree `C:/Users/zijunliu/.t3/worktrees/quant-research/t3-05286bbb-4df66676c7f6eb0c` 已在主树实际读回、核代码/证据摘要后成功移除，分支 `t3/r106-cash-gate-etf-eligibility` 已删除；无失败迁移、无需使用 cleanup。R105 补证 worktree 继续保留。

四批已按同一源码在 `2026-12-10T17:12:58.176059+00:00` 冻结并登记中央 Oracle。冻结文件及归档引用见 [manifest](../../reports/blind-oracle-r106-20261211/freeze/manifest.json)，manifest 自身 NAS 对象 `5a9784cdae60b5c57031df8284f4be7fbe426fa7bba272f6d5e9e9ca5257506e` / 5,337 bytes，归档后已读回。历史/曝光原件 `2c16f297f1f79fc16d049e00d06475bf307eb9c095c343b7c37fd0d8efec2873` / 1,425,512 bytes，同时保存中央全部旧 Oracle trials 与程序化可见结果（趋势 869、AER 220 条）。历史窗口一律 `contaminated_retest`；原主板 Early supplement 摘要仍为 `734c59bb…`，完整值在 manifest。

C5 查询消耗核对：趋势为历史下界 378 + R104 三批 76 + R105 三批 80 = **534**；AER 为历史下界 481 + M3b 24 + R104-D 30 + R105-D 30 = **565**。这是沿原协议的累计查询计数，包含失败和不同验证阶段，不冒充精确不同行为定义数；起点历史下界仍有原限制。三条趋势新批次共用本波次起点 534，最终 Root 结案重新加总所有兄弟批次，不取单批最大值。旧批次均无 pending，不改写已封存的计数。

各批 `18 V1 / 6 V2 / 最多3入围`，V2 threshold 沿用主板/全市场 ETF 0.35、AER 0.5，noise_scale 0.1；`cash_gate_v1`、解耦 Base、年化带排序已冻结。A 步长10/20、B 5/10，均 k5/8/10；C k1/2/3、步长5/10/20；D k1/2、步长5/20。四个私有随机32字节 key 在仓外保存，临时 MCP 通过正式 T3 配置接口注册，凭据只用环境占位；四个入口 `--preflight` 均 exit 0、24特征、初始预算18/6。

首批派发（仅各自 MCP，零读仓/零Shell，独立 worktree；不向 Proposer 提供本段真实日期或收益）：

- [R106-A blind exploration: steady leadership and cash timing](t3-thread://v2/abc1586d-4c34-4c47-85be-14ecad9ed3fb/thread:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar106a-steady-cash-codex-astra6-xhigh-20261211)。任务 ID `node:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar106a-steady-cash-codex-astra6-xhigh-20261211`。
- [R106-C blind exploration: concentrated momentum and liquidity persist...](t3-thread://v2/abc1586d-4c34-4c47-85be-14ecad9ed3fb/thread:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar106c-momentum-cash-codex-astra6-xhigh-20261211)。任务 ID `node:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar106c-momentum-cash-codex-astra6-xhigh-20261211`。
- [R106-D blind exploration: concentrated allocation and trend cash timing](t3-thread://v2/abc1586d-4c34-4c47-85be-14ecad9ed3fb/thread:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar106d-trend-cash-opencode-astra62-xhigh-20261211)。任务 ID `node:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar106d-trend-cash-opencode-astra62-xhigh-20261211`。

B 的批次 `r106b-main-compression-cash` 与 `blind-r106b` 已就绪，尚未创建第六个 Agent；当前 A/C/D 与 R105 补证占四个计算名额，收到首个完成事件后派 B，期间不抢占或轮询。研究收益尚未验收，不声明25%目标达成。

### A/C 阴性实账验收与 B 接续（2026-12-11）

C完成后立即注销 `blind-r106c`，B沿原冻结定义重新预检（18/6预算未动）并启动：[R106-B blind exploration: compression breakout and cluster acceleration](t3-thread://v2/abc1586d-4c34-4c47-85be-14ecad9ed3fb/thread:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar106b-compression-cash-opencode-astra62-xhigh-20261211)。任务ID `node:delegated-task:command%3Amcp%3Aba5754b4-257c-41ba-a17f-b2e4a302aeb2%3Adelegate-task%3Ar106b-compression-cash-opencode-astra62-xhigh-20261211`。至此3个ChatGPT和3个OpenCode名额均已按指定模型派发，无额外子Agent。

A随后也完成。两批中央各核18个不同定义V1、6个不同定义且精确匹配V1的V2，所有24条均done、V2均fail、无pending、无工具错误。各自显示C5=558只含534起点加本批24，**不是本轮全趋势累计总数**；最终仍需加总B等兄弟批次。没有入围，不执行V3，不强行把中央open阴性档案改成unsealed。

| 批次 | Root读回 | V1最佳实际净CAGR / DD | 最佳双成本 / 延迟 | V2真实范围 | 判断 |
|---|---|---|---|---|---|
| A 主板稳态领涨 | 24运行、180账户角色行、1,440表 | 9.17% / -20.59% | 7.05% / 14.26% | CAGR -10.61%至-9.42%，全部负Sharpe | 半池泛化失败，无入围 |
| C 全市场ETF | 24运行、216账户角色行、3,024表 | 2.63% / -58.03% | -2.95% / -1.40% | CAGR -4.32%至2.52%，Sharpe0.029–0.239 | 低收益且压力恶化，无入围 |

计数为各回执核验的账户角色行，包含复用Base，非新增计算数或独立策略数。采用现有 `dynamic_etf_round.account_results` 核原NAV、费用和逐标的P&L守恒，未生成目标、订单或重算账户。[只读复核脚本](../../tools/research/blind-oracle-r106-20261211/read_completed_accounts.py) 及两批每项经济解释：[A复盘](../../reports/blind-oracle-r106-20261211/r106a-main-steady-cash/README.md)、[C复盘](../../reports/blind-oracle-r106-20261211/r106c-etf1878-momentum-cash/README.md)。原始审计大文件、结果与人读复盘已沿现有CAS归档并按摘要读回，引用在各目录；所有V1候选及V2对应账户均保留，无新回测。

关键学习：A最佳实际实仓37.51%、Base55.46%，Base净CAGR为-16.01%，因此约25.18pp相对年化差不能冒充25%净年化；C最佳实仓96.05%，多组gate on/off汇总结果相同，实际未建立有益的现金择时。两者都不是再次出现99%空仓假收益。固定Base在各自V1批次内保持同一账户指标，仍须明示其实际仓位及局限，不能叫充分投资的指数。

C部分“量能”解释与输入有误：`vol_ratio_5_20`是收益波动率比的横截面排名，非成交量比；`amount_ratio_5_20`是成交额比的横截面排名。均在[0,1]，不是原始比值。原公式与失败不改、不补槽；澄清已送达运行中的B/D，A/C已结束不重启。下一轮开批前应补现有schema的字段单位说明，当前冻结引擎不改。阴性结论仅约束实际测试公式，不能证伪尚未正确实现的量能机制。

`blind-r106a/c`均已注销；报告逐字复制并核验、原件归档回读后，worktree `t3-742bb9c1-57cd03c375941328` / `t3-47575f0d-3def61e2f254426c`及对应分支已成功移除，无需搬至cleanup。B/D与R105补证目录继续保留。

### R105-D 连续账户补证验收（2026-12-11）

[完整报告](../../reports/blind-oracle-r106-20261211/r105d-nomination/README.md)及[Root读回记录](../../reports/blind-oracle-r106-20261211/r105d-nomination/root-acceptance.json)已集成。两位候选从2020-01-02以50,000元空仓独立起账至2026-12-07（1,679交易日），`c5e6d94d`/`62b1fc04`普通净年化分别为19.701980%/20.604564%，最大回撤-32.807549%/-27.406346%。累计净收益231.410%/248.419%不能称为年化；两者未达25%探索目标。双成本净年化18.126%/19.162%，延迟15.106%/17.234%。

两者在可比实盘区间均收益更高，但C3优势未超过噪声余量，回撤和两项压力回撤均更深，故**不列可点名名单**。AER255止于2026-11-17、修复Top1止于2026-09-30，采用原连续账户的精确共同交易日前缀；截至12月7日的完整实盘对照仍未观察。AER255旧成本格是4倍，Agent另外复用原目标形成真实Rust 2倍成本账户；不把4倍格冒充2倍，也不替换中央旧账户身份。`62b1fc04`对原campaign Base通过经济条件，不代表对现行实盘通过。

Root从NAS索引`c0f977c01d7af05ee7497013f49f0010a13ec48b956d324d315b361e65b42aa6`（11,665 bytes）恢复全部89文件至D盘独立目录，核三个工具源码摘要；重新verify四个原回执，包含19个新账户及Top1原20账户/420表回执。主树独立重读25本选定账，复算收益、现金、费用、收息、C3与C1–C10，`review.json`与原`7096b9fa290ed042e7417890ae4ea4b1e536aef48a5d0399691686b9b4384e05`逐字一致。初次Root比较误用LF对原Windows CRLF，解析值完全一致；保留原换行后摘要一致，未发现账务差异。未重提任何账户。

完整C5统计、C6已验证谱系、C7前瞻证据、部分源版本和开盘深度仍未观察；固定AER17池不声称全市场PIT覆盖。历史匿名种子不可得，通过替代种子精确复现原V1候选/Base/neighbor目标及第二种子不变性验证，限制留在原报告。历史搜索计数565保留原含义；本次是两个已有候选的连续账户补证及控制，不把19账户记作19个新策略，也不重置曝光。机器阶段最大为原队列9.209s，Rust单运行0.841–2.704s，核验1.858–3.833s；没有证据支持再开性能工程项目。

四个交付文件复制并核摘要后，`C:/Users/zijunliu/.t3/worktrees/quant-research/t3-cd9cd9d2-3ec184a25a525121`及`t3/r105d-candidate-account-validation`成功移除。原`C:/Users/zijunliu/AppData/Local/Temp/opencode/`下`r105d-nomination-20261211`和`r105d-nomination-20261211-readback`各90文件已逐个核NAS摘要，迁至`D:/cleanup/blind-oracle-r106-20261211/`同名目录。NAS原件、Rust计划和安装版本保留；B/D worktree继续保留。

### B 阴性实账验收及趋势计数收口（2026-12-11）

B中央18个V1定义、6个精确V2重放全部done，V2全部fail、无pending。Root读取24个原成功运行，180条账户角色行/1,440表，未重新计算账户。[B全量经济复盘](../../reports/blind-oracle-r106-20261211/r106b-main-compression-cash/README.md)。最佳`a73a964d830141c98e81a97196c3a1e4`为宽度高于0.72的压缩后释放门控、k8/step10；净CAGR4.801489%、回撤-15.735265%，双成本1.493895%、延迟3.239733%，平均实仓28.301811%、现金71.698405%。固定Base净CAGR-11.268007%、实仓47.338725%；相对Base约16.07pp不能当作候选收益。六个V2净CAGR -5.986992%至3.764324%，均未过冻结阈值；阳性的单项收益不等于V2通过。

A/B/C合计72次查询，54个V1定义、18个V2重放；各批无入围，未产生V3。沿原趋势查询下界534加72，当前为**C5≥606**，不能继续报单批558，也不把54定义称为54种独立经济机制。Root合计核72运行、576条账户角色行、5,904表引用，内含复用Base。

`blind-r106b`已注销。B提案日志逐字复制、NAS归档并读回后，`C:/Users/zijunliu/.t3/worktrees/quant-research/t3-6d615562-bca6a51a82f68d64`和`t3/blind-compression-breakout-research`成功移除。当前仅D worktree保留。

报告复查发现先前A/C人读正文被PowerShell管道编码损坏，账户JSON和原日志不受影响。已从原verified JSON生成UTF-8报告并重新归档，旧正文摘要保留于`review-archive-ref.json.previous`；未重算金融账户。生成器起初假定ETF Base角色名固定，随后按现有evaluator规则读取每行唯一`base`/`base-*`角色，C批真实输入验证通过；原两次失败保留于本记录。三批报告均逐项展示真实收益、费用、滑点、标的/年度贡献、C2/C9及V2，不留乱码。

本里程碑已提交为`f2c464b805b91944ffefac44d1f1f2db69f08e62`。主树pre-commit门禁docs+python通过，191 passed / 24 warnings，140.26s；warnings来自既有空样本/全NaN诊断fixture。R105-D原临时目录搬离后，再在D盘恢复目录执行只读复盘，仍得到原完整摘要。8788只读API显示A/B/C均18/6/0及open，无入围批次的旧展示状态未强行改写。当前仅D路委托和worktree仍活动，本轮尚未结案。

### D 锁定、解盲和 R106 完整结案（2026-12-11）

D中央核18个不同V1定义、6个不同且精确匹配的V2，均done，V2全部pass；冻结配置逐项一致。Root先按原规则seal，再沿现有`closeout_batch`一次性运行6个早/近V3。实际中央锁定为`5829d20ad9674fb8aa8539d8017e8f26`、`feca49e41a39402e844372659aabb11c`、`912e52fb4f704865bf32dd9aacb421a0`。Agent建议用延迟带决胜的名单仅作提案，未覆盖已冻结的CAGR带下沿→超额Sharpe→定义摘要→trial ID顺序；真实V1最高`d017c4dd`因此不入围，不追加V3。

| 正式入围 | V1净CAGR / DD | V1双成本 / 延迟净CAGR | Early净CAGR / Holm p | Recent净CAGR / Holm p |
|---|---|---|---|---|
| 5829d20a 宽度门槛 | 17.29% / -32.33% | 16.01% / 17.83% | 54.33% / 0.000368 | 6.67% / 1 |
| feca49e4 衰减退出、vol=1 | 18.85% / -27.70% | 17.56% / 18.85% | 52.10% / 0.002895 | 12.22% / 1 |
| 912e52fb 衰减退出、vol=0.5 | 18.84% / -27.70% | 17.56% / 19.00% | 48.38% / 0.002895 | 12.24% / 1 |

V1为2018–2024；Early为2015–2017；Recent为2025–2026-12-07。D所有V1中最佳18.937928%，仍未满足净年化严格大于25%。同窗固定Base依次3.74%/6.80%/7.02%；宽度门槛近期还落后Base。V3只含普通成本，双成本/延迟未观察。早期48%–54%不能替代V1目标；三段各以50,000元独立空仓起账，不拼成连续账户。AER17 `asset_split=false`，V2同池同窗且候选净年化与V1相同，只是协议内带噪门槛，不代表独立半池泛化。全部窗口继续标记已曝光。

[D全量经济复盘](../../reports/blind-oracle-r106-20261211/r106d-aer17-trend-cash/README.md)保留全部18项、控制、真实标的/年度P&L及限制；[窗口概要](../../reports/blind-oracle-r106-20261211/r106d-aer17-trend-cash/summary.json)列每个入围者的run、定义、构建和完整产物摘要。Root逐一重新verify/readback全部30运行、108条账户角色行、1,140表引用，核现金、应收、NAV及费用/P&L。复用原R105-D只读`read_book`，仅增加显式窗口起点参数，默认2020不变；R105原恢复目录再运行仍逐字得到原review摘要。审计/全账户大JSON留NAS及D盘，Git只保留摘要引用和人读报告。

匹配对照显示：同一衰减退出公式开现金门控18.84%、关闭16.95%，本次约1.89pp增益仍不够25%；将vol目标0.5改1仅约0.007pp，平均实仓92.3%/92.5%，是参数变体而非两个独立发现。简单有符号分数20日步长18.94%，5日步长-0.84%；不继续机械提频。衰减退出两变体近期主要由510880.SH约12,990元贡献支撑，超过其总净增值，其他标的合计抵消部分收益。任何下一轮都需明确结构变化，不能把现有阈值/步长排列再称新机制；字段单位说明在现有schema的接入仍是下一波前待办。

初始2波共10项INVALID_SUBMISSION未产生trial ID/收益反馈、未消耗槽位；原载荷和纠正保留提案日志。该重试同时改函数形式及prediction枚举，不能凭通用错误码判定唯一原因。冻结排序、字段单位和请求格式要点已补派工模板，不追加防御设施。

8788只读API确认D为unsealed，3项完整账户指标/提案日志和曲线端点均可读；市场/实盘两类12个基准配置存在，早期无重叠的实盘基准不伪造数据。只做本轮API核验，未声称重跑浏览器验收。机器事件读回30运行：队列中位1.429s/最大5.224s，Rust1.570s/3.052s，账表核验1.963s/5.257s，归档0.640s/0.856s；最大机器阶段是核验，当前无10×优化证据，不开额外性能任务。该计时不包含形成、Agent和Root研究工作，未知部分不填0。

本轮累计72个V1定义、24个V2重放、6个V3，共102成功运行；Root核684条账户角色行、7,044表引用，含复用Base，不是684个独立账户发现。趋势C5下界606；AER从565到595。D原日志归档核摘要后，`C:/Users/zijunliu/.t3/worktrees/quant-research/t3-f030b39e-5e1cb673e1f1c63b`及`t3/aer17-trend-cash-proposer`已移除，`blind-r106d`已注销。现仅主worktree保留；恢复仍需的私有key、NAS原件及安装服务保留原位。R106研究结案与目标达成分列：没有25%候选、没有实盘替代名单，PIT分类子项未准入，不产生新一轮预算或切换。

结案实现及报告提交`d718e6459`，pre-commit门禁docs+python通过，191 passed / 24 warnings，118.64s；warnings仍为既有空样本诊断，未抹去。全部六项委托完成，无运行中的子Agent，主工作树之外无遗留worktree。

### R107 建议与网站复核（2026-12-11，待冻结方案）

用户询问固定流动性账户、R105网页可见性及下一轮多Agent安排。本次只读核网站、解释Base并记录方案；未创建批次、分配预算、派发Agent或重算账户。

- **Base解释**：`broad_liquid_20`固定的是构建规则，不是收益或永久持仓。现有实现每20个交易日按形成日成交额排序，在可买且波动有效的标的中取前N；ETF的N=min(50,池大小)，主板当前为min(15,池大小)。初始等权份额还受单标的波动缩放和上限约束，真实成交含整手、费用及现金剩余。本轮收益前三属于17核心ETF，所以该Base通常接近同池分散等权持有；它不是国债、无风险现金或当前实盘策略。历史账户按其冻结源码解释，不将当前主板修复追溯套用到R105旧账户。
- **R105网站现况**：实际打开8788盲测页并检查四批API：A/C/D均unsealed，分别1/3/3项入围；B无入围、phase仍open。点击D的`c5e6d94d`可进入收益风险区，9个SVG已呈现，V1/Recent曲线接口包含同池Base以及有重叠的市场/实盘基准。B的“探索中”是展示状态遗留；R105-D后来补做的2020起连续账户点名验收未接入此页面，仍以[R105-D验收报告](../../reports/blind-oracle-r106-20261211/r105d-nomination/README.md)为准。两处列为后续展示修正，不声称已经修复。
- **研究方向**：核心ETF保留主攻位置；全市场ETF暂停同类重复探索，分类历史时点证据有实质新增才重开。主板新增信息优先验证一个已有来源可支持的已支付股息字段；一般ROE/增长/PB及ETF分类不因有当前快照就准入。

拟保持`3×ChatGPT gpt-6-astra xhigh + 3×OpenCode kk-vibe/gpt-6.2-astra xhigh`，按依赖分阶段派发：

| Agent | 独立问题与交付 |
|---|---|
| ChatGPT 1 | 最小PIT接入：先核一个已支付股息字段的实际可用时点、覆盖和单位，复用公共组件；证据不足即交缺口结论，不扩建通用财务平台。 |
| ChatGPT 2 | 核心ETF选标的：冻结仓位/退出合同，检验跨资产领先与趋势持续性的评分结构；先查历史，明确继承与结构变化。 |
| ChatGPT 3 | 主板新增信息：依赖ChatGPT 1准入，做已支付股息信息与趋势的同池匹配对照，缺字段/去字段对照不变；未准入则不发车。 |
| OpenCode 1 | 核心ETF择时：冻结排名和组合，只研究恶化退出与恢复确认，区分减少下跌暴露和错失反弹；优先用现有因果表达式。 |
| OpenCode 2 | 核心ETF组合：冻结评分和择时，检验相关持仓重复与簇间配置是否改善净复利；先验证现有构建可表达性，需要代码时仅做该问题的最小改动并验收后冻结。单纯k/vol变体不算新机制。 |
| OpenCode 3 | 结果接入与执行：接入R105-D连续账户结论、纠正已结束无入围批次的展示；新候选锁定后负责普通连续账户和匹配两类Base补证。Root另读原账表验收，不宣称多Agent独立审阅。 |

先完成必要字段/单位和构建语义，再启动依赖它们的盲测；已有价格量特征的独立方向可先行。每路首波建议6个不同定义（含必要匹配对照），根据事前停止规则决定是否用满18 V1/6精确V2上限；这是提案预算，尚未登记。Root继续承担历史去重、冻结假设和排序、服务账表验收、Git提交、NAS引用及worktree清理，遵守现有资源与唯一生产owner约束。

目标仍是V1完整2018–2024普通扣费账户净CAGR严格大于25%，不新增回撤上限、不靠杠杆或拼接独立窗口达标。沿既有成本/延迟及跨窗规则检验，并对有希望的锁定定义补连续账户；历史窗口保持已曝光，AER同池V2不称独立泛化。R106名单没有覆盖实际收益第一名这一事实保留；下一轮在看收益前确定收益排序、并列决胜及高度相似定义的处理，不能解盲后补改名单。若本轮机制没有改善，停止该分支并记录阴性，不靠扩大参数排列持续搜索。25%是检验目标，不作收益承诺。

### 网站修复派工与旧目录清理（2026-12-11，网站实现进行中）

用户已要求修正无入围批次状态、接入R105-D连续账户验收，并将盲测总榜改为固定表头、右侧宽幅可关闭详情卡片、显示各窗口夏普。已派ChatGPT Astra 6 xhigh负责后台证据投影，OpenCode Astra 6.2 xhigh负责前端交互，Root负责集成、8788浏览器验收、提交与清理；本次没有启动R107研究。

用户追加旧worktree清理后，Root核`git worktree list --porcelain`及`t3/*`分支：没有旧研究待合并分支，仅本次两个网站任务活动。进一步实查`C:/Users/zijunliu/.t3/worktrees/quant-research/`，发现12个已注销的历史空目录；各目录递归核文件数为0、无`.git`、无reparse point，解析路径均在上述根目录内后已用PowerShell原生删除，没有唯一代码或研究证据被移除，无需迁入cleanup。目录后缀为`1a985485-05f72f27594204be`、`21212231-894d9dea2c56792f`、`2b2fb2f8-bb3c297d4a2cdbff`、`42c6329b-4b6f836427d34944`、`433f13dc-715d25b4c234414f`、`4651d8a6-c42af4a5990de48e`、`776918fa-6547e657b5999607`、`9feb0e19-413e4e251fb28e14`、`af07c6fc-afd7ce6039ae7549`、`ba315dea-b3a0c012ad47d12d`、`dd307a8e-2966b3996f3b32a9`、`f7c26e7d-121bd8297bc1ac35`（均带`t3-`前缀）。

当前仅保留网站任务`t3-2a2e7ffd-790bb23ca362cec9`及`t3-575f92ea-3d06733388829f67`，在各自交付集成后清理。此前“无遗留worktree”指Git登记状态；这次补清了磁盘上残留的空目录。

### 网站缺口集成与磁盘清理（2026-12-11）

ChatGPT Astra 6 xhigh 后端交付三文件，Root已逐项读差异并集成。OpenCode Astra 6.2 xhigh 前端委托连续两次 HTTP 502，未产生文件改动；Root直接完成原有JS/CSS的局部修改，没有另建框架或重算金融账户。

- 六个预算耗尽且实验终态、V2无通过者的批次（R104 A/B、R105 B、R106 A/B/C）新增`display_phase=completed_no_finalists`及无入围完成计数。中央原`phase`与锁定边界不变；状态不是单凭预算推断。
- 仅原验收的R105-D两个候选接入2020起连续账户、普通/双成本/延迟指标、与实盘和研究Base的共同区间对照、C1–C10及限制。NAS复核原件976345字节及原SHA、索引、验收回执核对后投影；归档不可用时显示不可核验，不补造曲线。新连续账户敞口扣除待收款并独立显示现金率，原分段指标和p值保持不变。
- 总榜使用内部滚动与固定表头，各窗口补夏普；策略点击打开右侧宽抽屉，支持关闭、Escape与返回选择按钮焦点，不滚动背景页面。抽屉保留市场/实盘两类Base、窗口切换；连续账户分年图独立展示，避免与V1/V3重复累计。
- 主树专项36 passed（17.96s，含真实NAS/中央TestClient端点）。更新原浏览器验收入口，临时59185服务使用主树源码且关闭后台刷新；实际4K/1440/390屏宽、A++大字号、固定表头、键盘打开/关闭、13条基准路径、连续账户及10项体检全部通过，无控制台、页面、请求或HTTP错误。1920宽人工核抽屉宽1689.6px，打开前后背景scrollY均524。8788发布和最终门禁另记。

磁盘审计与处置证据保存在`D:/quant-engineering/storage-audit-20261211/`。三个历史`stock-source.zip`按NAS原件SHA核对，R104派生缓存按manifest逐文件核对后，共33文件、7,235,931,856字节移至`D:/cleanup/agent-research-temp-20261211/`，移后重哈希通过，源目录已消失。唯一NAS原件、现役工具链和依赖未明的缓存保留。用户明确要求删除最大旧ETF会话后，通过Codex官方`thread/delete`删除该根及13个子会话；独立核数据库与rollout均无残留，C盘实际可用空间增加1.117GiB至22.973GiB。数据库空闲页仅可复用，未宣称已返还文件系统。其他会话未删。

后续存储建议是启动器TEMP/TMP与现有缓存环境变量指向D盘；全部活动worktree结案后再把T3 worktrees根迁至D盘并以目录联接兼容原路径；Codex历史迁移需完整保留配置并重启验证。这里只记录方案，未更改全局环境、历史根或联接。当前工程验证临时输出已明确放D盘。

网站实现提交`2dd67fdd8`，pre-commit门禁docs+python通过，128 passed，30.85s。8788原进程身份核对后用原无窗口启动器更新，当前服务PID19480、wrapper24992；启动器及日志移至固定目录`D:/agent-data/observatory/run-20261211-drawer/`，该服务TEMP/TMP指向`D:/agent-data/tmp`。59185临时服务已停止。首次上线复查发现已有浏览器沿用旧JS/CSS缓存，实际仍呈现section且没有夏普；给index两资源和app内blind模块引用补本次版本号后，普通刷新已取得新资源，未修改金融计算。

8788完整浏览器验收再次通过：4K/1440/390、A++、固定表头、抽屉键盘关闭/焦点返回、13条SVG、两类Base、R105-D连续账户、C1–C10、六个完成批次及原锁定边界，无控制台/页面/请求/HTTP错误。Root共享浏览器另核实际DOM为dialog、背景scrollY打开前后均0，Continuous为1679交易日且7条默认曲线，点名未通过结论和10个体检项完整可见。截图保存在`D:/quant-engineering/observatory-ui-20261211/`。

提交保留代码后，Root核后端三文件与主树SHA逐字一致、前端工作树无改动、两目录解析范围及无reparse，再移除两个worktree及对应已合入祖先分支；磁盘目录亦无残留，Git仅剩主树。清理当次C盘增加4.153GiB，最终复查可用28.551GiB。映射与释放记录见`D:/quant-engineering/storage-audit-20261211/website-worktree-cleanup.json`。此次没有新的研究预算、Agent派发或实盘切换，R107仍为待冻结方案。
