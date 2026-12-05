# Rust 独立回测服务

这里实现独立回测服务的 Rust 接替。一期迁移趋势、FIRE、AER 和红利四条研究线及共用能力，每条线对照 10 个不同策略的代表账务。其他研究线进入二期。本次禁止开展中断恢复、续作、回切及相关演练。[需求、迁移范围与切换验收](../../docs/research-framework/rust-backtest-service-requirements-20261205.md)

## 工程版本的能力

- `plans` 可列出旧安装批准的试验；`verify` 按旧安装信任锚校验签名、角色矩阵、MySQL 目录及 NAS 成员字节；`reconcile-trend` 可对部分已签趋势账表重建资金核对。历史签名和原运行 ID 保持原样。
- `replay-trend` 是独立工程诊断入口：除已形成订单或冻结目标外，实验性 TREND62 路径可以校验并读取原始行情、事件和周期，从账户当日状态生成 Base 并回放。它不代表通用 runner，不能签发或发布。
- 趋势选定的 10 个策略各有代表账户与旧签账表对照。TREND62 和 T43 已核对原生形成；其余 8 个仍以旧签目标作为输入，不代表原始信号已迁移。8 个账户的 64 张表、367,656 个字段完全一致，并核验了 4,729 个账户日、899 笔成交和 479 项公司行动。
- FIRE 选定的 10 个策略各有代表账户与旧签账务对照。新增 7 本账户的现金、成交、持仓、净值、公司行动和税务全部一致。FIRE44 的旧资金快照有 5 个目标权重的极小尾差，修正计算顺序后仅重算形成已逐位一致。FIRE73 仍使用旧签目标。已实现的日频银行风险合同通过一笔真实隔离工程工单 `aa711b60d3764c75a574714df3a8cbe6`。旧客户端和 Rust 均通过验签，21 个逻辑角色对应 16 本资金账，160 张表和 16 组评价与旧签完全一致。原签未记录参考压力评价，新回执标为 `unavailable`。其余 FIRE 合同仍待迁移。[FIRE 工单与证据](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#2026-12-05-fire-真实工单)
- AER 的实验性信号构件已接入固定摘要的原生 OpenBLAS，以复现旧版协方差的浮点运算顺序；选定的 10 个策略均有代表账户与各自原签参考逐字段对照。其中 AER234、AER253 和 I77 仍使用旧签形成目标。独立审阅补强了分红应收、费用和成交日期检查，并对现存 21 本账户完成重新核验，证据 SHA-256 `c231d4cfba8498f6df56937b024c949a13f4fa5c7df5190a9e67d65069ec0685`。已从 12 本持久化账户重算评价，543 个字段与旧版只读对照完全一致，证据 SHA-256 `d825a8f22ab73bb9afd3a39f43c874c8f92db5132244598ce1bf36f80a40305f`。
- AER 普通 runner 的无原账对照分支（`original_comparison=false`）通过一笔真实隔离工程工单 `14308d79034a4ded8eb6876c7c0e0a0b`，完成资金回放、审核与签发，旧客户端和 Rust 均验签读回 12 个角色。旧 Python 评价在同一批新账上只读复算，360 个字段完全一致。该登记计划没有旧原账户，信号每期未就绪并回退至输入的冻结 Base，正常情景有 98 笔成交。12 本新账与同情景 AER235 旧签 Base 只读对照，72 张表、233,828 个字段完全一致。原账对照和久期重建的 AER235 隔离工单 `717e11b344a14dcc858c27b3ff91019d` 也已签发，15 格、105 张表和 2,265,718 个单元格与旧签一致；原账 pandas 身份摘要未由 Rust 重算，回执标明该限制。[AER 工单与证据](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#2026-12-05-aer-真实工单)
- 红利选定的 10 个策略各选一份连续候选账户，80 张账表、2,238,124 个字段与旧签名逐项一致，并已进行独立账务及普通委托数量审核。DCS01–05 的月度信号由 Rust 形成。DSS01、DSS04 的排序已按冻结中间特征与旧签形成逐项比较，基础特征仍未由 Rust 重建。DSB03、DSC05、DSD01 暂用已签形成目标。跨证券换股、未成交原因及其他合同的信号与评价仍待覆盖。
- 红利 `dividend_core_satellite` 已接入普通 runner。DCS02 隔离工程工单 `d10c8b71a7e14f46828baf1d48fc00fb` 完成 96 格交付和签发，既有红利客户端和 Rust 双方验签通过。与原签精确对照了 768 张表、1,971,288 个字段，并核对 96 组评价、32 组比较和压力指标。DCS01 的 `verification_failed` 工单及其只读对照单独保留。`dividend_search` 和 `dividend_first_round` 尚未接入普通入口。[DCS 工单与证据](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#2026-12-05-dcs-工单与只读核对)
- 独立工程安装已用普通旧客户端提交、查询、取回并验签一笔真实 TREND62 2020 作业。18 本资金账、21 个逻辑角色和 180 个归档成员通过旧签对照及独立账务重建。工程运行 `887df11972974336a0698e8e04e5e49a`，证据 SHA-256 `c0e9ed61a575f1c56f56b6f91efe5373377a20e2311c2dfa2d3733a2b3c110bc`。回放、审核和封存分别耗时 4.63、7.05、58.87 秒。该结果仍披露独立信号、历史首次发布和开盘成交可得性未获认证。计算、审核与签发共用 Windows 身份，当前只覆盖工程验证，正式部署仍需独立权限。
- **一期尚不能接手现役服务。** 四条线各有冻结样本通过真实工程工单；AER 原账对照和久期分支已完成一笔代表工单。其他趋势、FIRE 和 AER 入口及红利其他普通入口仍待迁移，工程安全隔离尚未达到生产要求。共用流程按已登记计划的 runner 和合同分派，复用队列、审核、归档和签发。Rust 队列已移除未被正常路径使用的恢复与检查点实现，仅保留正常工单流程。

## 代码布局

| 文件 | 职责 |
| --- | --- |
| `wire.rs` | 重复字段检查、协议身份和与 Python 对齐的规范 JSON |
| `plan.rs` | 仅从运营方目录及配置读取已批准计划，包括已登记分红研究 |
| `http.rs` | 仅绑定环回地址、鉴权、受限请求与结果投影 |
| `queue.rs` | 参数化 MySQL、幂等提交、CAS 和披露事件 |
| `attestation.rs` | 用安装公钥、运行身份、目录与对象内容校验签名回执 |
| `trend_ledger.rs` | 从旧趋势签名账表重建每个交易日的现金、持仓、应收和 NAV |
| `trend_replay.rs`、`trend_base*.rs`、`trend_signal*.rs` | 实验性趋势行情、账户状态、决策、资金回放及账表审核；覆盖范围见工程证据 |
| `aer_blas.rs`、`aer_selector.rs`、`aer_formation.rs`、`aer_market.rs`、`aer_core*.rs` | 实验性 AER 信号和冻结市场适配；原生库需按固定摘要配置 |
| `etf_account.rs`、`stock_cash_account.rs` | ETF 与股票现金账户构件 |
| `dividend_core_signal.rs`、`dividend_search_signal.rs`、`stock_cash_market.rs` | DCS 月度信号、部分股票选股排序及一期现金账户的冻结输入适配 |
| `dividend_definition.rs`、`stock_cash_ledger_audit.rs` | DCS v2 定义检查与共用现金账表核对；审核边界见工程证据 |
| `worker*.rs`、`queue.rs` | 现有队列的正常领取及单 owner、工程 CAS、计划分派和工程验证 |
| `dividend_preparation.rs` | 根据受信模板和原始定义字节派生分红计划；工程实例可按配置启用准备入口 |
| `native_sealing.rs` | 工程归档和签名构件。TREND62、FIRE、AER 及 DCS02 各有一笔真实工程作业已签发 |

## 构建和检查

```powershell
Push-Location rust/backtest-service
cargo test --locked --test trend_signal_formation_native
cargo build --release --locked
Pop-Location
```

Rust 可执行文件自身使用 `MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_USER`、`MYSQL_PASSWORD` 和 `MYSQL_DATABASE`。沿用环境提供的授权。配置中的 `tokens` 字段存 SHA-256 摘要。工程服务仅接受 `engineering` 环境和 `qr_bt_eng_` 表命名空间。

运营命令如下。

```text
qr-backtest initialize CONFIG
qr-backtest serve CONFIG PORT
qr-backtest worker CONFIG RELEASE
qr-backtest worker-once CONFIG RELEASE
qr-backtest plans RELEASE [--lane LANE] [--item ITEM] [--cohort COHORT]
qr-backtest verify RELEASE ENVELOPE RUN_ID TRIAL_ID DEFINITION_SHA256
qr-backtest reconcile-trend RELEASE ENVELOPE RUN_ID TRIAL_ID DEFINITION_SHA256
qr-backtest replay-trend INPUT SHA256
```

- 写入、服务和 worker 命令目前使用独立工程安装、MySQL 前缀和 NAS 工程根。真实 TREND62 工程计划已通过 `client.ps1` 的 `plans`、`submit`、`status`、`result` 和 `verify`。长驻任务使用[无窗口入口](../../docs/background-no-window.md)。
- Rust 的 `verify` 读取旧或联调客户端取得的单个原始签名 envelope JSON。传入签发该结果的受信安装目录和显式试验、运行 ID 与定义摘要。命令输出的 `artifact` 对应所有成员都已核读的归档包。
- `reconcile-trend` 使用相同验签和回读入口，读取已签 `trend_cash_share_v2_decimal` 原始 Parquet，按原成本或现行改价合同核对情景、形成到成交的交易日延迟、订单数量、佣金、滑点和账表。
- `replay-trend` 是工程回放入口，读取 SHA-256 固定的 UTF-8 JSON。公共字段为 `schema`、`initial_cash`、`delay`、`slippage_bps`、按升序的 `sessions`、按日和证券索引的 `quotes`、`corporate_actions`。选择 `qr-trend-v2-formed-orders-v1` 自带按形成日组织的 `orders`，或选择 `qr-trend-v2-close-targets-v1` 自带按调仓日组织的 `targets`。前者各笔指定证券、方向与份额，后者各日指定证券和目标权重。报表包含 `daily_account`、`fills`、`positions` 和 `corporate_actions`。这些工程输出不进入服务签发。
- 当前版本仅用于隔离验证。一期实际路径的逐账表对照、独立审核与签发、旧客户端、队列排空和代表性能验证通过后，才按采用验收启用一期正式入口。[采用验收](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#实施顺序与评审门)

## 已通过的工程联调

Windows 本机独立安装通过现有客户端提交、重复提交、查询、取回和双方验签。该次协议联调使用 Rust HTTP 和冻结的 Python worker，隔离 AER 作业的 15 个逻辑账户和完整评价与历史签名结果一致。Rust 另验回旧趋势回执的 21 个逻辑账户及其全部账表。

Rust 正常 worker 在工程前缀 `qr_bt_eng_legacy_fixture_9028e8f92fde_` 上复用旧 Python schema 和 MySQL `qr:backtest:` 命名锁，未新增表。旧 Python 验回工单 `e04c74ee190f41f0b90c003e1a7a8bc6`，六条状态事件的 SHA-256 均通过核对。此次联调限隔离队列，未操作生产，也未进行资金回放、恢复、续作或回切。工程证据 CAS SHA-256 `c06978202db7642207c215dbf14b421efa11d5803b8365dd6ed40261d2086d38`。[迁移进展](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#开发与验收进展)
