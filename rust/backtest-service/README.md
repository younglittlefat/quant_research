# Rust 独立回测服务

这里实现独立回测服务的 Rust 接替。目标、迁移范围和切换验收见[需求与迁移方案](../../docs/research-framework/rust-backtest-service-requirements-20261205.md)。

## 工程版本的能力

- 本机 HTTP 接入使用现有 `config.json`、Bearer 摘要、冻结计划和 MySQL 作业表。旧客户端可提交、查询状态和取回同主体有权限的结果。
- 事务内保留幂等与状态事件。运营端可初始化作业表、按原运行 ID 重试失败，以及按旧安装信任锚校验 Ed25519 签名、完整角色矩阵、MySQL 对象目录和 NAS 成员的 SHA-256 及字节数。
- 可列出旧安装批准的试验并按研究线、试验和 cohort 筛选。原生趋势资金内核可从已形成订单或冻结收盘目标出发，按交易日重建成交、持仓、公司行动和现金净值。
- 隔离工程队列仍由冻结 Python worker 完成签发路径。趋势状态型信号生成、其他账户载体、完整独立金融核验、签发、原生分红准入和生产切换仍列在迁移清单。配置了 `dividend_prepare` 的发布物会在启动时给出明确错误。

## 代码布局

| 文件 | 职责 |
| --- | --- |
| `wire.rs` | 重复字段检查、协议身份和与 Python 对齐的规范 JSON |
| `plan.rs` | 仅从运营方目录及配置读取已批准计划，包括已登记分红研究 |
| `http.rs` | 仅绑定环回地址、鉴权、受限请求与结果投影 |
| `queue.rs` | 参数化 MySQL、幂等提交、CAS 和披露事件 |
| `attestation.rs` | 用安装公钥、运行身份、目录与对象内容校验签名回执 |
| `trend_ledger.rs` | 从旧趋势签名账表重建每个交易日的现金、持仓、应收和 NAV |
| `trend_replay.rs` | 趋势 v2 账户的目标定量、成交、费用、公司行动和日终估值 |

## 构建和检查

```powershell
Push-Location rust/backtest-service
cargo test --locked
cargo build --release --locked
Pop-Location
```

Rust 可执行文件自身使用 `MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_USER`、`MYSQL_PASSWORD` 和 `MYSQL_DATABASE`。沿用环境提供的授权。配置中的 `tokens` 字段存 SHA-256 摘要。工程服务仅接受 `engineering` 环境和 `qr_bt_eng_` 表命名空间。

运营命令如下。

```text
qr-backtest initialize CONFIG
qr-backtest serve CONFIG PORT
qr-backtest retry CONFIG RUN_ID
qr-backtest plans RELEASE [--lane LANE] [--item ITEM] [--cohort COHORT]
qr-backtest verify RELEASE ENVELOPE RUN_ID TRIAL_ID DEFINITION_SHA256
qr-backtest reconcile-trend RELEASE ENVELOPE RUN_ID TRIAL_ID DEFINITION_SHA256
qr-backtest replay-trend INPUT SHA256
```

- 工程联调使用全新 MySQL 前缀和 NAS 工程根。以[现行服务入口](../../ops/backtest_service/README.md#本机工程部署)创建安装并准入样本。启动冻结 Python worker 作为本里程碑的账户对照，再在同一隔离实例用 Rust 提供 HTTP 接口。长驻任务使用[无窗口入口](../../docs/background-no-window.md)。
- `client.ps1` 用隔离发布物的名称与端口进行 `plans`、`submit`、`status`、`result` 和 `verify`。同一请求键与内容返回原运行 ID，异内容冲突。
- Rust 的 `verify` 读取旧或联调客户端取得的单个原始签名 envelope JSON。传入签发该结果的受信安装目录和显式试验、运行 ID 与定义摘要。命令输出的 `artifact` 对应所有成员都已核读的归档包。
- `reconcile-trend` 使用相同验签和回读入口，读取已签 `trend_cash_share_v2_decimal` 原始 Parquet，按原成本或现行改价合同核对情景、形成到成交的交易日延迟、订单数量、佣金、滑点和账表。
- `replay-trend` 是工程回放入口，读取 SHA-256 固定的 UTF-8 JSON。公共字段为 `schema`、`initial_cash`、`delay`、`slippage_bps`、按升序的 `sessions`、按日和证券索引的 `quotes`、`corporate_actions`。选择 `qr-trend-v2-formed-orders-v1` 自带按形成日组织的 `orders`，或选择 `qr-trend-v2-close-targets-v1` 自带按调仓日组织的 `targets`。前者各笔指定证券、方向与份额，后者各日指定证券和目标权重。报表包含 `daily_account`、`fills`、`positions` 和 `corporate_actions`。这些工程输出不进入服务签发。
- 当前版本仅用于隔离验证。现役重跑的排空、全功能等价、恢复、性能和回切演练通过后，才按[采用验收](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#实施顺序与评审门)启用正式入口。

## 已通过的工程联调

Windows 本机独立安装通过现有客户端提交、重复提交、查询、取回和双方验签。隔离 AER 作业的 15 个逻辑账户和完整评价与历史签名结果一致。Rust 另验回旧趋势回执的 21 个逻辑账户及其全部账表。详情、运行 ID 和 NAS 证据摘要见[迁移进展](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#开发与验收进展)。
