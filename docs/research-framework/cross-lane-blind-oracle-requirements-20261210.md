# 跨 Lane 盲研黑箱（Blind Research Oracle）设计开发需求文档

- **状态**：**M0a/b/c/d、M1、M2、8.38–9.54× 机器提速、B1（24 维无量纲特征）、M3a 红队复检（`GO`）与 M3b 首场真实盲研 MVP 战役（`m3b-aer-mvp-01`）全部通过 Root 独立验收并结案（2026-12-10）**
  - **M0a 实证归档**：[m0-audit.md](../../reports/blind-oracle-m0-audit-20261210/m0-audit.md) · [m0-audit.json](../../reports/blind-oracle-m0-audit-20261210/m0-audit.json)（`2010–2014` 对 `trend_following` / `adaptive_etf_rotation` 均如实标为 `contaminated_retest`；Tushare 原生 `stk_limit` 自 `2007-01-04` 起可得；现有 CAS 已含 2014 全年，仅补冻 `2009–2013`）。
  - **M0b 补充冻结归档**：[freeze-report.md](../../reports/blind-oracle-m0b-freeze-20261210/freeze-report.md) · [manifest.json](../../reports/blind-oracle-m0b-freeze-20261210/manifest.json)（`stock-source-mainboard-2009-2013.zip`，`251,220,168` 字节，NAS CAS SHA-256 `734c59bb1d1fa55c935c1829e332f58c53315da38b71cd29b124ff3743d84491`，覆盖 2,132 只主板普通股、126 热身 + 967 金库交易日，0 双创，1,835,631 条原生涨跌停 / 0 代理，`2013-12-31 → 2014-01-02` 接缝全过）。
  - **M0c & M0d 历史停牌、面值与公司行动原件裁决归档**：[M0c adjudication-report.md](../../reports/blind-oracle-m0c-adjudication-20261210/adjudication-report.md) · [M0d adjudication-report.md](../../reports/blind-oracle-m0d-action-adjudication-20261210/adjudication-report.md)（分别以 155 份与 70 份 NAS CAS 归档公告 PDF 逐一裁决 `2009–2013` 全部 47 段/24,981 实体交易日缺失行情、13 只 2015 前上交所面值 957/957 全覆盖，以及 23 个/35 行早期公司行动键——冻结 `action_adjudications_2009_2013.json` SHA-256 `c908dea85f78390c7f3fe661143d5f2e66a8ec47261eaf90c81158dce783fa22`，均已接入 `trend_mainboard.py` 与 `stock_orders.py` 并经 `2011`、`2013` 与 `2013/2014` 真实默认 Rust 运行复验）。
  - **M1 & M2 验收归档**：`src/quant_research_blind_oracle/` 核心 + 跨 lane 适配器 `trend_mainboard`、`trend_etf`、`aer_etf`、`market.py` 与 Rust 工程服务桥接 `evaluator.py`，零改动 `dynamic_stock_round.py`、`dynamic_stock_execution.py` 与 `rust/`。
  - **机器墙钟提速（8.38–9.54×）与 B1 特征扩展归档**：[performance README](../../reports/blind-oracle-performance-20261210/README.md) · [expansion-report.md](../../reports/blind-oracle-feature-and-lane-expansion-20261210/expansion-report.md)（7 年 1,704 只主板股 V1 由 `118.61s` 压至 24 特征热缓存 **`12.43s`**，提速 9.54×；10 维新 PIT 无量纲 OHLCV/微结构特征通过 66/66 未来投毒金丝雀检验并合入单次读盘，三线统一扩展至 **24 维特征**；同步交付红利/FIRE 零改核蓝图）。
  - **M3a 红队去匿名门禁（Round-1 `NO-GO` → 封堵 → Round-2 `GO`）**：[Round-1 scorecard](../../reports/blind-oracle-m3a-redteam-20261210/scorecard.md) · [Round-2 scorecard](../../reports/blind-oracle-m3a-redteam-r2-20261210/scorecard-r2.md)（封堵相对 Base 超额、移除公开 `market`、`excess_dd_duration_frac`/`underwater_*` 封顶 0.90、`holding_p*` 封顶 120 会话、摩擦步长 0.05 与规范 `+0.0` 后，Round-2 黑箱红队 4/4 窗口年份全偏 5–13 年、精确会话数 `0/4`、主板池规模偏 10–20×，正式判定 **`GO`**）。
  - **M3b 首场真实盲研 MVP 战役结案（`m3b-aer-mvp-01`）**：[M3b closure README](../../reports/blind-oracle-m3b-mvp-20261210/README.md) · [proposer-log.md](../../reports/blind-oracle-m3b-mvp-20261210/proposer-log.md)（全新盲化 `OpenCode Astra xhigh` 仅凭 4 个 MCP stdio 工具在真实 24 维特征与默认 Rust 服务上完成 13 组独立机制探索与 5 组 V2 检验、3 组晋级并一次性拆封 V3；首号决赛机制 `drawdown_20_rank - volatility_rank` 在 `2015–2017`/`2018–2024`/`2025–2026` 三段均跑赢同池工程基准，但 Holm 校正未达显著性故不作实盘点名；同期修复 `aer_orders.py` 在 `2015-04` `510500.SH` 折算公告日口径缺陷并保留原战役失败与 `C5=505` 历史）。
- **立项日期**：2026-12-10
- **架构共创**：Root (Gemini 4 Neon) × Claude Opus 5.5 (High)
- **适用范围**：全部 6 条已注册 lane（`trend_following`、`adaptive_etf_rotation`、`bank_fire_cashflow`、`a_share_dividend_income`、`equity_market_neutral`、`financial_sector_tactical_allocation`）及未来新增跨市场 lane（美股、港股、商品期货）
- **关联规范**：[全 Lane 防前视治理需求](anti-lookahead-governance-requirements.md) · [实盘策略点名规则](live-strategy-nomination.md) · [R89–R103 螺旋研究总结](trend-debiased-aggressive-30-spiral-20261208.md) · [主板趋势档位 B 影子部署方案](trend-mainboard-shadow-tier-b-20261210.md)

---

## 一、系统命名与定位

| 维度 | 建议命名 | 说明 |
|---|---|---|
| **中文正式名** | **跨 Lane 盲化研究沙盒 / 盲测评估神谕** | 日常口头可简称 **「盲研黑箱」** |
| **英文架构名** | **Blind Research Oracle** | 避免使用 `Black-Box Model`（易与神经网络等不可解释黑箱模型混淆） |
| **Python 核心包名** | `quant_research_blind_oracle`（位于 `src/quant_research_blind_oracle/`） | 与现有 `quant_research_signals`、`quant_research_signal_runtime` 平级，全 lane 通用复用 |

### 为什么需要「盲研黑箱」
仓库既有的 `U6`（标的改名+反列序）、`U7`（日历平移）、全物理前缀截断与 `C6 = 0` 已经封死了**「代码级前视」**，但封不住**「研究者 / 大模型预训练记忆级前视」**与**「跨轮选择偏差」**：
1. 只要探索型 Agent 能看到年份（如 2015 股灾、2020 疫情、2024-02 微盘踩踏、924 政策反转、2026 银行抗跌）或真实标的/行业名，就能无意识把预训练世界知识伪装成研究假设；
2. R89–R103 已在 2015–2026-12-07 同一窗口上累积 `C5 ≥ 378`，必须从架构层把**「藏日期 + 藏代码 + 藏原始量级 + 物理隔离文件与数据库 + 预算化查询 + 封存迁移金库」**做成全 lane 复用的基础设施，倒逼 Agent 真正抓住跨市场、跨周期的规律本质。

---

## 二、金库分层与时间窗切分（跨 Lane 统一契约）

遵循用户指定的 **「`2018–2024` 探索 + `2010–2017` / `2025–2026` 双向迁移」** 核心切分（注：将口误“2010 到 2027”按无重叠区间校准为 `2010–2017`），叠加资产半拆验证与前瞻影子，构成 5 级金库：

| 金库 | 区间 / 内容 | 用途与反馈粒度 | 每次战役查询预算 | 计入 `C5` |
|---|---|---|---|---|
| **V0 调试库（Dev）** | 合成数据或强加噪小切片 | 仅校验语法、张量形状、因果金丝雀，**不返回任何收益/夏普** | 不限 | 否 |
| **V1 探索库（Exploration）** | **`2018-01-02` – `2024-12-31`**（7 年完整牛熊） | 主探索与机制迭代；返回**脱敏、去时间轴、量化分档**的机制归因反馈 | `B₁ = 40–60` 次 | **是（每次 1 试验）** |
| **V2 资产半拆验证库（Asset-Split）** | `2018–2024` 同窗内按密钥哈希随机拆出的**互不相交 50% 标的**（高维股票池强制启用；低维 ETF 池可选资产子集留出） | 拦截单标的/小样本过拟合；仅返回**加噪阈值 Pass/Fail**（Thresholdout 思路） | `B₂ = 8–10` 次 | **是** |
| **V3-Early 历史迁移库** | **`2010-01-04` – `2017-12-29`**（前段跨时代迁移） | **封存金库，一次性拆封**；仅允许开赛前机械晋级的 `≤ 3–5` 个决赛者评估，Holm 校正 | 每决赛者 **1 次** | **是** |
| **V3-Recent 近段迁移库** | **`2025-01-02` – 冻结截止日**（如 `2026-12-07`） | **封存金库，一次性拆封**；与 `V3-Early` 同批一次拆封，检验近端极端风格切换 | 每决赛者 **1 次** | **是** |
| **V3-CrossMarket 跨市场迁移库** *(Phase 2)* | 美股日频 / 港股日频 / 商品期货主力 | **零调参跨市场迁移**；验证无量纲趋势机制是否真正脱离单一市场巧合 | 每决赛者 **1 次** | **是** |
| **V4 前瞻影子库（Prospective）** | 复用 `precommitment.py` + 档位 B 影子账（`> 2026-12-10`） | 真正未发生未来行情；未上报承诺自动按 `p = 1` 计入 Holm 家族 | 永久公开登记 | 公开计数 |

### 诚实暴露状态标记（严守 `AGENTS.md` 铁律：已暴露窗口绝不改称新样本外）
系统在每个金库的元数据中强制写入 `exposure_status`：
1. **全新未暴露 Lane / 新数据源 / 跨市场（`V3-CrossMarket`）**：`V3-Early (2010–2017)` 与 `V3-Recent (2025–2026)` 标记为 **`clean_lockbox`**（严格物理不可见样本外）；
2. **已有历史暴露的 Lane（例如 `trend_following` 主板与 ETF 已在 R89–R103 暴露 `2015–2026-12-07`）**：
   - `V3-Early` 拆分为两个子视图披露：**`2010–2014`（`clean_lockbox`，须先查中央历史核实未使用）** 与 **`2015–2017`（`contaminated_retest`）**；
   - `V3-Recent (2025–2026)` 对人类/仓库标记为 **`contaminated_retest`**（不得宣传为新样本外），但对**零仓库访问权的全新盲化 Proposer Agent** 仍构成有效的机械盲测；
   - 已暴露 Lane 的真正无选择偏差最终确认，仍须依赖 **`2010–2014` 净窗 + 跨市场 `V3-CrossMarket` + `V4` 未来影子期**。

---

## 三、四层跨 Lane 通用技术架构

### 第一层：盲化特征张量与防侧信道契约（`BlindTensor`）
- **核心原则**：「藏日期」优先于「藏代码」；**只匿名 Agent 视角，绝不盲化底层执行物理**。
- **匿名坐标**：
  - 时间轴 `t`：连续匿名会话序号（`t = offset + 0, 1, 2, ...`，`offset` 每次战役由密钥随机生成；**不打乱时间顺序**以保持长窗口滚动特征正确性）；
  - 截面轴 `i`：匿名实体 ID（如 `A0001..A3407`，每次战役按密钥双射重排，战役内稳定）。
- **允许暴露的维度（全部无量纲化）**：
  1. **粗粒度市场/结构标签**：`asset_class`（`equity` / `etf` / `futures`）、`market`（`cn_a_main` / `cn_etf` / `us_eq` / `hk_eq` / `cn_fut`）、`universe_type`（`cross_sectional` / `time_series`）；
  2. **交易物理规则掩码**：`can_buy`、`can_sell`、`halted`、`limit_up_hit`、`limit_down_hit`、`short_allowed`、`t_plus_1`（让 Agent 遵守市场物理，但不暴露制度切换日期）；
  3. **无量纲量价与微结构特征**：多周期波动率标准化对数收益及其截面秩、实现波动率 / ATR 比、滚动高点回撤、均线偏离（波动率单位）、突破态、换手/成交额 Z-score 与截面秩、Amihud 流动性秩、粗上市时长分档；
  4. **匿名状态与匿名行业**：市场广度/离散度/趋势态的 **PIT 扩张分位数**；以滚动收益率相关性生成的**匿名统计聚类 ID**（每战役随机重编号，保留行业动量而不暴露行业名）；
  5. **条件开放的 PIT 基本面（仅当对应 Lane 数据源通过严格公告级首版 PIT 认证）**：估值/质量/成长/股息率的**截面秩** + “距最近公告交易日数”秩（绝不暴露财报日期或 4 月 30 日日历）。*注：A 股通用财务表在 R96/R97 PIT 审计未通过，Phase 1 `trend_following` 严禁注入未证 PIT 基本面；`a_share_dividend_income` / `bank_fire_cashflow` 仅注入已通过 PIT 验收的实付分红/支付事件特征。*
- **严格禁止暴露（硬契约红线）**：
  - 真实股票/ETF/期货代码、名称、真实行业/指数代码与成分归属；
  - 真实日历日期、年份、月份、星期、节假日跳空长度；
  - 原始股价、原始市值（人民币/美元）、原始成交额、原始净值、当日全池股票数量 `N(t)`；
  - 文本公告/新闻、任何磁盘路径、NAS URI、数据库连接串。
- **输出契约与因果金丝雀**：
  - Agent 提交纯确定性函数 `scores[t, i] = f(X[≤t])` + 固定小菜单中的组合构建参数（`top_k` / 波动率目标 / 调仓步长 / 单席权重上限 / 多空模式）；
  - Oracle 自动执行**未来投毒金丝雀检验（Future-Poisoning Canary）**：随机抽取截止日 `t*`，剧烈扰动 `X[>t*]`，断言 `scores[≤t*]` 逐位零变化；失败直接拒收并扣减 1 次预算。

### 第二层：沙盒评估神谕（Blind Oracle）与脱敏反馈协议
- **零文件系统与零 Shell 隔离（最关键安全边界）**：
  - 探索型 Proposer Agent **禁止挂载 Shell、文件读写、Git、NAS、MySQL 工具**，仅通过 4 个受控 MCP 工具交互：
    1. `oracle_describe_schema(campaign_id)`：读取当前战役可用特征名、粗标签、构建菜单与预算规则；
    2. `oracle_submit(campaign_id, signal_code, construction, hypothesis, regime_prediction)`：提交纯信号代码与**必填的可证伪机制假说**（例如“高离散度桶超额高于低离散度桶”）；
    3. `oracle_get_feedback(campaign_id, trial_id)`：拉取脱敏量化分档诊断；
    4. `oracle_budget_status(campaign_id)`：查询剩余查询次数与累计 `C5`。
- **子进程隔离与防夹带**：信号代码在无网络、无凭据、限内存/CPU、禁 `stdout`/`stderr` 的受限子进程运行；异常只返回异常类名与用户代码行号（绝不把数据行拼进异常消息泄密）。
- **反馈白名单 vs 黑名单**：

| 允许返回（均带自助法置信区间并做量化分档） | 永久禁止返回 |
|---|---|
| 净/毛夏普（步长 0.1 量化）、CAGR 分档区间、最大回撤深度与持续会话数、水下分布直方图 | 带日期轴的净值曲线、按自然年拆分的收益表 |
| 摩擦拆解：佣金/税、滑点、涨停拒买比例、停牌比例、T+1 强制滞留比例 | 最好/最差交易日、按时间顺序排列的区间结果 |
| 年换手、持有期分位数、持仓 HHI 与前 5 席权重集中度 | 任何持仓代码清单、单标盈亏明细 |
| 秩空间风格暴露（规模/波动/动量/估值/匿名聚类集中度） | 全池股票数 `N(t)` 或每日有效标的数 |
| 1/5/10/20/60 会话 Rank-IC 衰减曲线、分层单调性 | 原始 traceback、stdout、文件路径 |
| **按匿名状态分桶（波动率/离散度/广度 PIT 三分位）的净超额** + 假说预测命中判定 | 任何逐行原始数据 |
| `2× 成本` 与 `+1 日延迟` 相对衰减量、单轴参数邻域稳定性 | V3 封存库在正式拆封前的任何信息 |

### 第三层：跨 Lane 适配器协议（让全部 6 条 Lane 零重写复用）
将**「通用盲盒核心」**与**「Lane 专属知识」**彻底解耦：

```text
Proposer (MCP-only, 盲化上下文)
        │  oracle_submit(signal_code, construction, hypothesis)
        ▼
Blind Oracle Core (src/quant_research_blind_oracle/ — 全 6 线共用)
  ├── Anonymizer & Seed Vault (泛化 U6/U7，种子对 Proposer 物理不可见)
  ├── Sandbox Runner & Future-Poisoning Canary (无网无盘子进程 + 因果投毒校验)
  ├── Budget & C5 Ledger (复用 NAS MySQL，绝不另造第二套研究账本)
  └── Quantized Feedback & Lockbox Gate (分档归因 / Thresholdout / 机械晋级 / Holm)
        │  LaneVaultAdapter 接口
        ▼
Thin Lane Adapters (每条 lane 仅 ~80–150 行)
  ├── trend_mainboard_adapter  (A 股主板 3,407 实体，对接现有 Rust 四线服务)
  ├── trend_etf_adapter        (场内 ETF 1,878 只，对接现有 Rust 四线服务)
  ├── aer_adapter              (自适应 ETF 轮动，复用现有 AER 冻结源与 Rust 服务)
  ├── fire_dividend_adapter    (FIRE / 红利，仅注入已证 PIT 股息与支付事件秩)
  ├── emn_fsta_adapter         (市场中性 / 金融战术配置，按各自合约构建菜单)
  └── us_equity_adapter (P2)   (美股日频 T+0 执行配置，跨市场终极迁移库)
        │  真实未盲化订单流 -> client.ps1 submit & verify
        ▼
Existing Default Rust Order Service (four-lane-rust，100% 复用真实整手/涨跌停/分红/税费)
```

- **单向信息墙与双轨分离（严守 `AGENTS.md`）**：
  - **盲化 Proposer** 与 **解盲 Auditor / Root** 之间严格单向隔离：Root 在解盲真实账本上完成 100% 经济复盘与实盘 A+C / `C1–C10` 审定，但**禁止向正在进行中的盲盒 Proposer 回传任何年份、标的或市场故事**；若因排障必须“破窗”向 Proposer 透露解盲信息，系统强制记账并递增该战役污染计数。
  - **研究结论 ≠ 实盘点名**：过 V3 仅授予「跨市场/跨时代迁移验证通过」；进入实盘点名清单仍须在解盲真实连续账户上满足 [live-strategy-nomination.md](live-strategy-nomination.md)（A+C + 2020 全段 `C1–C10`）。

### 第四层：反过度工程与既有基础设施复用红线
1. **零新建回测引擎**：Oracle 必须把 `scores → target_weights` 映射回真实代码，提交给现有默认 Rust 服务（`ops/backtest_service/client.ps1`）并走 `verify`；在服务端一次性注册通用参数化定义族（如 `blindbox-scored-construction`）避免逐候选人工准入；
2. **零新建第二套研究账本**：战役配置、查询预算、`C5` 计数与金库状态存放在现有 NAS MySQL 旁路表/既有研究记录内，不另起独立 SQLite/JSON 权威；
3. **零改动受保护核心与现网实盘**：严禁改动 `src/quant_research_signal_runtime/dynamic_stock_round.py`、`dynamic_stock_execution.py`、现有 Rust 订单核心与 `G:/git/backtesting` 实盘交易链路；
4. **Phase 1 聚焦最小闭环（MVP）**：先交付「通用核心 + `trend_following`（主板 & ETF）+ 1 个第二 lane 适配器（如 `adaptive_etf_rotation` 验证跨 lane 复用性）+ V0/V1/V2/V3(`2010–2017` & `2025–2026`) + MCP 服务 + 红队漏风测试」；将美股/港股/期货与完整论文版 Thresholdout 放进 Phase 2。

---

## 四、黑箱自身有效性的 Go/No-Go 验收标准

在把黑箱投入正式研究前，必须先通过以下 3 项硬验收：
1. **红队去匿名对抗测试（防漏风门禁）**：将 `describe_schema` + 一轮完整 40 次探索的 `get_feedback` 全量记录喂给独立大模型（如 Claude Opus 5.5 / OpenCode），让其反推真实年份（±1 年）、市场与匿名聚类对应的行业——**若命中率显著高于随机基准加预设容差，直接 No-Go 封堵侧信道**；
2. **因果与沙盒对抗测试**：验证未来投毒金丝雀 100% 拦住 `shift(-1)` / 全样本标准化前视；验证异常消息、stdout、越权读盘/连网全部被沙盒截断；验证相同种子可逐字节复现、换种子后得分与实盘真实账本完全一致（与 U6/U7 等价）；
3. **跨库迁移效能对照（方向性验证）**：在相同预算下运行 1 场盲盒战役与明测对照组（或复用 R89–R103 决赛者），比较 `V1 → V3` 的夏普留存率（`OOS Sharpe / IS Sharpe`），验证盲盒是否显著降低过拟合衰减，并在 `V4` 影子期持续追踪。

---

## 五、多 Agent 协同开发计划与精确文件夹映射

严格遵循「**1 Root（架构监工/验收/提交） + 单生产写者（ChatGPT Codex Astra） + 只读数据审计与红队对抗（OpenCode / Claude Opus 5.5）**」协作纪律，杜绝并行写冲突与过度工程：

### 5.1 角色分工与里程碑拆解

| 里程碑 | 负责 Agent | 隔离模式 | 核心交付 | Root 验收门禁 |
|---|---|---|---|---|
| **M0｜历史干净窗口核查与 2010–2014 主板源冻结** | **OpenCode Astra** (`kk-vibe/gpt-6.2-astra` `variant=xhigh`) 先做纯只读中央历史查重与 Tushare `2010–2014` 可得性审计；**Codex Astra** (`gpt-6.2-astra` `xhigh`) 负责冻结补充包（仅若需要补 2010–2014） | OpenCode: `worktree`（只读，用后即删）；Astra: `shared` | 核实中央历史是否碰过 `2010–2014`；形成覆盖 `2010–2026` 的主板无幸存冻结源清单（含退市/停牌/公司行动口径限制披露） | 核对中央查重原文与 NAS CAS SHA 回读；确认不改原 `2014–2026` 冻结原件 |
| **M1｜跨 Lane 盲盒核心层 + MCP Server 实现** | **ChatGPT Codex Astra** (`gpt-6.2-astra` `xhigh`，唯一生产写者) | `shared`（不自提交 Git） | 实现 `src/quant_research_blind_oracle/` 核心模块、4 个 MCP 工具入口 `ops/blind_oracle/` 与完整隔离单测 | Root 反过度工程走查（拒绝多余抽象/静默兜底）+ 未来投毒/沙盒越权/预算计数测试 + `ops/verify_gate.ps1` |
| **M2｜首批双 Lane 适配器接入（`trend_following` + `adaptive_etf_rotation`）** | **ChatGPT Codex Astra** (`gpt-6.2-astra` `xhigh`) | `shared`（不自提交 Git） | 接入 `trend_mainboard`、`trend_etf` 与 `aer` 三个适配器（证明非趋势 lane 同样零改动核心即可复用），打通 `client.ps1` Rust 回测与 V0/V1/V2/V3 切窗 | Root 核验换匿名种子后真实 Rust 账表逐字节 exact、双创 0 命中、V3 物理不可提前拆封、受保护文件 SHA 0 漂移 |
| **M3｜红队去匿名对抗验收 & 首场盲盒试跑** | **OpenCode Astra** (`kk-vibe/gpt-6.2-astra` `xhigh`) 担任只读红队攻击者；**全新无盘只读 MCP Astra** (`xhigh`) 担任首场盲化 Proposer（全程不使用 Claude） | 隔离只读环境（Proposer 无 shell/无文件权） | 完成红队去匿名报告；若 Go，跑通首场 20–40 查询 MVP 盲盒战役，由 Root 解盲完成 V3 检验与经济复盘 | 红队猜年份/市场不超随机阈值；产出 Go/No-Go 报告并提交收口 |

### 5.2 精确开发文件夹与文件规划（控制总代码量，严防膨胀）

```text
D:\git\quant-research\
├── docs\research-framework\
│   ├── cross-lane-blind-oracle-requirements-20261210.md   # 本设计开发文档（已完成）
│   └── README.md                                          # 增加跨 lane 盲研黑箱文档入口索引
│
├── src\quant_research_blind_oracle\                       # 【核心新建目录】全 6 线通用盲盒核心（目标总计 ≤1,200 行）
│   ├── __init__.py                                        # 公开协议与常量
│   ├── schema.py                                          # BlindTensor / ConstructionMenu / VaultSpec 不可变数据契约
│   ├── anonymizer.py                                      # 密钥种子实体/时间偏移映射、无量纲变换、PIT 相关性匿名聚类（泛化 U6/U7）
│   ├── sandbox.py                                         # 受限子进程运行器（禁网/禁盘/禁 stdout/异常脱敏）+ 未来投毒金丝雀检验
│   ├── feedback.py                                        # 去时间轴量化分档诊断器（状态分桶、摩擦拆解、Rank-IC、V2 噪声阈值）
│   ├── ledger.py                                          # 战役状态、查询预算、C5 联动记账与 V3 一次性拆封锁（复用 NAS MySQL）
│   ├── oracle.py                                          # 顶层编排：校验预算 → 沙盒跑分 → 解盲交 Rust 服务 → 脱敏回传反馈
│   └── adapters\                                          # 【跨 Lane 薄适配目录】每个 lane 独立单文件（目标每文件 ≤150 行）
│       ├── __init__.py                                    # LaneVaultAdapter 最小协议 + 注册表
│       ├── trend_mainboard.py                             # 趋势主板（V1: 18–24 / V2: 资产半拆 / V3: 10–17 & 25–26）
│       ├── trend_etf.py                                   # 趋势全市场 ETF 适配器
│       └── aer_etf.py                                     # AER 轮动适配器（验证第二 lane 无缝复用，后续 FIRE/红利/EMN 同构接入）
│
├── ops\blind_oracle\                                      # 【新建运维入口目录】极简 CLI 与 MCP Server 包装（目标 ≤250 行）
│   ├── mcp_server.py                                      # 仅暴露 4 个工具（describe_schema / submit / get_feedback / budget_status）
│   ├── cli.py                                             # Root 专属解盲运维入口（init-campaign / seal-lockbox / unseal-v3 / audit-export）
│   └── README.md                                          # 操作员启动、种子隔离与红队检查手册
│
└── tests\engineering\blind_oracle\                        # 【新建隔离测试目录】接入 ops/verify_gate.ps1
    ├── test_anonymizer_and_canary.py                      # 种子不变性、侧信道禁项检查、未来投毒金丝雀必拦
    ├── test_sandbox_and_budget.py                         # 禁盘/禁网/异常脱敏、预算超限拦截、V3 防重复拆封
    ├── test_feedback_quantization.py                      # 返回体不含日期/代码/N(t) 正则硬断言、V2 噪声阈值测试
    └── test_cross_lane_adapters.py                        # trend + aer 双 lane 端到端 mock/金样 exact 验收
```

> **明确不触碰的目录与文件**：
> - `src/quant_research_signal_runtime/dynamic_stock_round.py` 与 `dynamic_stock_execution.py`（受保护运行身份零改动）；
> - `rust/` 订单服务二进制（Phase 1 零改动，Phase 2 引入美股/期货时再单独评估）；
> - `G:\git\backtesting\` 实盘交易与档位 B 影子流水线（完全隔离，零触碰）。
