# 主板趋势定型原型转影子部署方案（档位 B · 2026-12-10）

- **状态**：**已部署验收通过并完成事前承诺登记（2026-12-10）** — 双仓已提交（`quant-research@b36af7ac1` + `backtesting@bb53bfc75`）；事前承诺已绑定至 `b36af7ac1` 落盘；运行中后端将在今晚 `22:20` 例行 `QuantResearch-Daily-backend` 重启时自动重载生效（盘中交易窗内零打断）。
- **目标**：将 R89–R103 主板无前视螺旋沉淀的 **3 个最极简定型原型**，按档位 B 接入 `G:/git/backtesting` 每日信号调度、NAS MySQL 影子账本与 `quant_research_observatory` 看板，以 **100% 排除前视偏差与研究选择偏差** 的方式进入真实未来样本外影子验证，**零触碰券商/同花顺实盘资金与现网 6 个实盘策略**。
- **关联文档**：[R89–R103 螺旋研究总结（已结束）](trend-debiased-aggressive-30-spiral-20261208.md) · [每日交易与数据调度](../../ops/daily/README.md) · [防前视治理需求](anti-lookahead-governance-requirements.md)

---

## 一、冻结影子标的、时间表与事前承诺

### 1.1 三个独立 10 万元影子策略（共用 1 个引擎、1 套数据刷新）

| `strategy_id` | 显示名称 | `selector_id` | 复用冻结纯函数（零重写） | 历史开发参考（已暴露，2020–2026-12-07） |
|---|---|---|---|---|
| `trend_mainboard_ts99_01_shadow` | 主板趋势 TS99-01 深回调（影子） | `ts99_01` | `quant_research_signals.dynamic_stock_r98.recent_pullback(slots=5, pullback_q=0.25)` | 连续 +27.92% CAGR / 早段 +3.28% / 单股 7.33% |
| `trend_mainboard_ts102_01_shadow` | 主板趋势 TS102-01 缩量（影子） | `ts102_01` | `quant_research_signals.dynamic_stock_r102.r102_01_turnover_contraction(slots=5, contraction_q=0.25)` | 连续 +27.20% CAGR / 延迟 +22.18% / 7年 +16.49% / 早段 +3.67% |
| `trend_mainboard_ts99_04_shadow` | 主板趋势 TS99-04 平滑回调（影子） | `ts99_04` | `quant_research_signals.dynamic_stock_r99.path_pullback(slots=5, path_cutoff=0.20)` | 7年独立 +26.11%（6/7 正年）/ 连续 +20.76% / 早段 +10.06% |

### 1.2 不可变策略与执行口径（与 Rust `trend_stock_round_v1` 对齐）
- **股票池**：严格沪深主板普通 A 股（`boards=["main"]`，排除科创 `688*`/`689*`、创业 `300*`/`301*`、北交所 `43*`/`83*`/`87*`/`92*` 与 CDR `689009.SH`），`lookback=60`（61 个交易日 `[t-60..t]`），上市满 `100` 个交易日，按形成日 `t` 当日 `namechange` 历史名称排除 ST/`*ST`，主板内 20 日均成交额 `P20` 流动性过滤，收盘涨停禁新买（`close >= up_limit - 1e-4`）。
- **调仓节奏与事前承诺**：
  - 首个未来形成日：`anchor_date = "2026-12-10"`（offset `0`，收盘后形成、次日 `2026-12-11` 开盘首次建仓；此后每 **20** 个上交所交易日调仓一次，非调仓日维持影子持仓并按日收盘盯市）。
  - 事前承诺：`first_prospective_session = "2026-12-11"`（严格晚于 `2026-12-10` 登记时刻，满足 `precommitment.py` 的 `committed_at < first_prospective_session` 硬校验）。由 Root 在最终提交后用 `src/quant_research/core/precommitment.py::record_precommitment` 绑定真实 `git_commit` SHA 登记至 `reports/prospective-commitments/trend-mainboard-shadow-registry.json`（开发阶段先跑单测覆盖，不提前写未提交的假 SHA）。
- **影子账本结算规则（收盘后按真实开盘价结算，无需脆弱的 09:30 实时抓取守护）**：
  - **盘前时间锁证**：`09:00 signals` 正常按前一日收盘数据生成并持久化 `daily_signal_run` 与 `daily_signal_order_intent`（含 `signal_module_sha256`、`quant_research_commit` 与 09:00 前完成时间戳），证明 100% 盘前无前视形成；
  - **盘后真实开盘结算**：当日 `22:30 refresh` 刷新当日真实 `open_price`、`close_price`、`up_limit`/`down_limit`、`suspend_d` 与 `stock_dividend` 后，`after-close`（非阻塞于券商对账）调用单一函数结算当日待执行的影子订单：
    - 100,000 元独立现金起账、100 股整手、500 元最低单额；
    - 方向性停牌/涨停拒买/跌停拒卖；
    - 先卖后买、按实际 `open_price` 计入单边 **25 bps** 滑点、10 bps（最低 5 元）佣金、法定 5 bps 卖出印花税与 0.1 bps 过户费；现金不足时按匿名等比例缩量至整手；
    - 除权除息日按 `stock_dividend` 入账现金分红与送转股；收盘按真实 `close_price` 盯市；
    - 以 **`source = "research_shadow_ledger"`** 写入 `daily_signal_portfolio_snapshot`（与实盘 `ths_portfolio_sync` 严格分源，按 `as_of_date` 幂等，永不混入实盘总资金与同花顺对账）。

---

## 二、反防御性编程与反过度工程红线（监工硬约束）

本次开发必须严格遵守以下精简边界，Root 验收时凡发现冗余抽象或无故膨胀将直接要求删减：

1. **零新建数据库表、零新建常驻服务、零重写前端**：全部复用现有 MySQL 表（`instrument_daily`、`stock_daily_basic`、`stk_limit`、`suspend_d`、`stock_info`、`stock_dividend`、`research_emn52_namechange`、`daily_signal_*`）及现有 `quant_research_observatory` 看板的 `shadow_strategies` 区域。
2. **一引擎一数据流，拒绝三份拷贝**：
   - 3 个影子策略共用 **1 个**纯信号模块 `trend_mainboard_shadow.py`、**1 个** `engine_id = "trend_mainboard_shadow_daily_signal"`、**1 个**数据刷新配置 `refresh_profile = "trend_mainboard_shadow_live"`；
   - 在 `daily_signal_strategy_data_dependencies` 中按 `refresh_profile` 去重，确保每晚全主板增量数据只拉取 **1 次**（绝不拉 3 次）。
3. **拒绝过度抽象与无意义封装**：
   - 禁止新建抽象基类、工厂模式、通用插件注册框架、自定义重试框架、独立缓存层或新配置 DSL；代码风格直接对齐 `src/quant_research_signals/live/t43.py`（~53 行）与 `web_api/services/nominated_t43.py`（~59 行）——用直接、清晰、扁平的纯函数。
4. **拒绝静默兜底（Silent Fallback）与重复校验**：
   - 必需表最新日期缺失或行情不完整时，在数据边界一次性明确返回 blocker，**禁止**静默回退旧日期、用前收冒充开盘价或伪造价格；
   - 已有表结构或上游已保证的不变量不写层层冗余 `try/except` 吞异常。
5. **严禁触碰受保护核心与现网实盘路径**：
   - 禁止修改 `src/quant_research_signal_runtime/dynamic_stock_round.py`、`dynamic_stock_execution.py` 或任何 Rust 源码/构建；
   - 禁止修改 `auto_trade_daily_signals.py` 实盘下单逻辑与现网 6 个实盘策略的配置；所有影子条目必须锁定 `signal_level: "research_shadow_signal"`、`auto_trade_allowed: false`、`ths_sync.cash_mode: "disabled"`、`ths_sync.include_latest_signal_symbols: false`（`requires_ready_batch` 自动为 `False`，绝不阻塞现网 `ready` 批次）。
6. **严禁测试污染生产库与生产文件**：
   - 所有单元测试必须使用临时目录 + `BT_DAILY_SIGNAL_STATE_MYSQL_SYNC=0` / mock DB，跑完后核对生产 MySQL 无任何测试脏行。

---

## 三、双仓极简改动清单

### 3.1 `D:\git\quant-research`
1. **新增 `src/quant_research_signals/live/trend_mainboard_shadow.py`**（目标 ≤220 行）：
   - 纯函数：`formation(signal_date, sessions, anchor_date="2026-12-10", step=20)`、`target_weights(panel, selector_id)`、`decision(...)`、`generate(...)`（直接调用既有 `recent_pullback` / `r102_01_turnover_contraction` / `path_pullback`，零公式重抄）；
   - 纯函数：`settle_shadow_day(snapshot, pending_orders, open_quotes, close_quotes, dividends, as_of_date, ...)`（确定性结算开盘成交 + 分红送转 + 日终盯市，返回新快照字典，不碰 IO/DB）。
2. **微调 `src/quant_research_observatory/live.py` & `lookahead.py`**（目标合计 ≤40 行）：
   - `fetch_live_daily` 中，实盘策略继续只查 `source = 'ths_portfolio_sync'`；对 `signal_level == 'research_shadow_signal'` 的策略额外允许读取 `source = 'research_shadow_ledger'` 快照，使其自动在看板 `shadow_strategies` 展示真实影子 TWR 曲线、净值、回撤与持仓；
   - `_load_live_backtest_audit` 直接读取已提交的 R99 / R102 `scorecard.json`（零硬编码收益数字）为 3 个影子策略挂载去前视历史基准；`LIVE_AUDIT_NOTES` 如实标注“零前视已暴露开发历史 `C5≥378`，已转未来影子验证”。
3. **新增 `tests/engineering/test_trend_mainboard_shadow.py`**：
   - 历史一致对账：在 R99 / R102 冻结最后形成日上对照 `trend_mainboard_shadow.py` 输出，断言 `TS99-01`、`TS102-01`、`TS99-04` **逐席 100% 一致**；
   - 边界与结算单测：0 双创/0 ST/涨停禁买；开盘涨停拒买、跌停拒卖、停牌跳过、先卖后买等比例缩量、除权日分红送转、非调仓日盯市、幂等重跑；
   - 看板读取单测：验证 `fetch_live_daily` 中实盘与 `research_shadow_ledger` 严格分源。

### 3.2 `G:\git\backtesting`
1. **微调 `web_api/services/quant_research_live.py`**（+5 行）：在 `dependencies` 中注册 `"trend_mainboard_shadow"` 依赖的信号模块，确保 `signal_source_sha256` 完整绑定。
2. **微调 `web_api/services/daily_signal_strategy_registry.py`**（+2 行）：新增 `TREND_MAINBOARD_SHADOW_ENGINE_ID = "trend_mainboard_shadow_daily_signal"`。
3. **新增 `web_api/services/shadow_trend_mainboard.py`**（目标 ≤220 行）：
   - 从现有 MySQL 只读拉取截至 `signal_date` 的 61 个交易日主板横截面（`instrument_daily`、`stock_daily_basic`、`stk_limit`、`suspend_d`、`stock_info`、`research_emn52_namechange`）；
   - 调用 `provider("trend_mainboard_shadow")` 生成标准信号 payload（调仓日输出目标与按影子快照估算的预案订单，非调仓日保持持仓）；
   - 提供 `advance_shadow_ledgers(settings, as_of_date)`：在收盘对账末尾（`ths_after_close_sync` 独立 `try` 块中，异常记日志绝不影响券商对账）按 `as_of_date` 幂等推进 3 本影子账并写回 `source = 'research_shadow_ledger'`。
4. **微调 `web_api/daily_signals.py` 与收盘钩子**（合计 ≤25 行）：分发 `TREND_MAINBOARD_SHADOW_ENGINE_ID` 并在收盘后调用 `advance_shadow_ledgers`。
5. **新增 `scripts/ops/refresh_mainboard_shadow_tail.py`**（目标 ≤150 行）并接入 `scripts/ops/daily_signal_strategy_data_dependencies_*.py`：
   - 新增单一 `trend_mainboard_shadow_live` profile（`required_for_ready_batch=False`，同一批次按 `refresh_profile` 去重只跑 1 次）；
   - 用 Tushare **按日整市场批量接口**（`daily`、`adj_factor`、`daily_basic`、`stk_limit`、`suspend_d`，加 `stock_basic` / `namechange` / `dividend` 增量）补齐主板尾部数据到 `requested_end_date`。
6. **配置与初始影子快照**：
   - 更新 `config/local/daily_signal_scheduler.yaml` 与 `config/local/daily_signal_scheduler.example.yaml`，加入 3 个 `trend_mainboard_*_shadow` 条目；
   - 补齐 `stk_limit`、`suspend_d`、`research_emn52_namechange`（及核验 `instrument_daily`、`stock_daily_basic`、`stock_dividend`）至最新已完成交易日（`20261209`），为 3 本影子账初始化 `CNY 100,000` 现金 / 0 持仓基线快照（`source = 'research_shadow_ledger'`）。
7. **新增 `backtesting/test/test_trend_mainboard_shadow.py`**：覆盖刷新计划去重、影子信号分发、非阻塞收盘推进、与实盘 `auto_trade --check-config` / 券商同步的完全隔离（严禁写生产库）。

---

## 四、验收标准（Root 关口验收清单）

1. **简洁度走查**：所有新增/修改文件行数紧凑、无过度抽象与防御性冗余代码、受保护文件 SHA 与 Rust 构建零变化。
2. **隔离测试全绿**：`quant-research` 的 `ops/verify_gate.ps1` 全绿；`backtesting` 新增及关联 `daily_signal` / `auto_trade` 回归全绿；生产 MySQL 无测试脏行。
3. **真实只读端到端核验**：
   - 主板增量刷新脚本实际跑通至最新已完成交易日（`20261209`），核验 `stk_limit`/`suspend_d`/`instrument_daily`/`stock_daily_basic` 覆盖完整；
   - 3 个影子策略在最新交易日只读 `dry-run` 均能产出有效主板 5 股目标（0 双创、0 ST、0 涨停买单），且与历史最后形成日逐席对账一致；
   - `auto_trade_daily_signals --check-config` 证实仅含原有实盘自动交易策略，3 个影子策略绝不进入自动下单；
   - 后端服务健康检查 `/api/health`、`/api/daily-signals/strategy-overview` 及 `quant_research_observatory.live.fetch_live_daily()` 均能读到 3 个 `shadow_strategies` 与 10 万元初始影子账及历史去前视基准。
4. **收尾与提交（由 Root 执行）**：Astra 完成开发测试后**不在任一仓库执行 `git commit`**；由 Root 逐项复核 diff 与实测证据，提交 `quant-research` 与 `backtesting`，在提交后绑定真实 SHA 写入 `precommitment.py` 登记并清理所有临时产物。

---

## 五、部署验收记录与事前承诺摘要（2026-12-10 Root 独立复核通过）

1. **反过度工程与代码走查**：
   - `quant-research` 新增纯信号与结算模块仅 **129 行**（零公式重抄）、单测 **129 行**、看板微调 `+26/−12` 与 `+4` 行；`backtesting` 新增适配器 **192 行**、共享刷新脚本 **108 行**、单测 **120 行**，无新建表、无多余抽象、无静默兜底；受保护研究运行时文件 SHA 与默认 Rust 构建零变动。
   - Root 走查就地补齐 1 处真实边界缺陷：`settle_shadow_day` 在持仓股遭遇全天停牌（当日 `instrument_daily` 无交易行）时保留前一日估值，非停牌缺收盘价仍硬报错 `shadow_close_missing`，并补全对应单测。
2. **独立测试与实盘隔离核验**：
   - `quant-research`：`test_trend_mainboard_shadow.py` **5 passed**（含实连 NAS 冻结 `stock-source.zip` 对 `2026-11-11` 的 `TS99-01` / `TS102-01` / `TS99-04` **15/15 席位逐席一致**），`ops/verify_gate.ps1` **111 passed**；
   - `backtesting`：隔离单测 **17 passed**（完整套件 40 passed，零写生产库），5 项 pre-commit 守卫全过；
   - `auto_trade_daily_signals --check-config` 返回原有 5 个实盘策略（`blockers=[]`, `warnings=[]`），3 个影子策略完全排除在自动交易之外；
   - MySQL 核验：`instrument_daily` / `stock_daily_basic`（3,192 行）、`stk_limit`（3,194 行）、`suspend_d`（3 行）、`stock_dividend`（5 行）均已更新至 `20261209`；3 个影子策略生产库读回 **0 条伪运行 / 0 条伪意向 / 3 条 `2026-12-09` CNY 100,000 `research_shadow_ledger` 基线快照**。
3. **双仓提交与事前承诺登记**：
   - 代码提交：`quant-research@b36af7ac1` · `backtesting@bb53bfc75`（`config/local/daily_signal_scheduler.yaml` 已按 `.gitignore` 落盘本机并启用 3 个影子策略）；
   - 事前承诺登记：[trend-mainboard-shadow-registry.json](../../reports/prospective-commitments/trend-mainboard-shadow-registry.json)（`committed_at = 2026-12-10T09:51:43+08:00` 严格早于 `first_prospective_session = 2026-12-11T00:00:00+08:00`，绑定 `git_commit = b36af7ac1cfd0f6ce97748ed8e99d5e1d88c074d`）：
     - `TS99-01`：`definition_sha256 = dd0aae0e9f8881a75952fb773ce4254998f9ce9673ebf54730c11700b8839f8c`
     - `TS102-01`：`definition_sha256 = dbc4186bd5b6161065c11d77981c24f5af8a418069cbf11a79b03eb99f040925`
     - `TS99-04`：`definition_sha256 = cbdca6e132d7a62a7caad996ab345b2909bf98dbd960e7f26788a96133ab9f80`
4. **上线生效时间线**：
   - **2026-12-10 22:20**：例行 `QuantResearch-Daily-backend` 自动重启重载新代码与配置（避开今日盘中交易窗）；
   - **2026-12-10 22:30**：共享主板刷新脚本更新 `20261210` 数据并将 3 本影子现金账幂等推进至 `2026-12-10`；
   - **2026-12-11 09:00**：3 个影子策略按 `2026-12-10` 收盘数据首次盘前形成 5 股目标并落库时间戳；
   - **2026-12-11 22:30**：按 `2026-12-11` 真实开盘价（+25 bps 滑点与真实费税）结算建仓并按收盘价盯市，写入 `research_shadow_ledger`，看板自动展示首日影子净值。
