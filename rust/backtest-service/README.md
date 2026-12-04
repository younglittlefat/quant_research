# Rust 独立回测服务

这里实现独立回测服务的 Rust 接替。目标、迁移范围和切换验收见[需求与迁移方案](../../docs/research-framework/rust-backtest-service-requirements-20261205.md)。

## 工程版本的能力

- 本机 HTTP 接入使用现有 `config.json`、Bearer 摘要、冻结计划和 MySQL 作业表。旧客户端可提交、查询状态和取回同主体有权限的结果。
- 事务内保留幂等与状态事件。运营端可初始化作业表、按原运行 ID 重试失败，以及按旧安装信任锚校验 Ed25519 签名、完整角色矩阵、MySQL 对象目录和 NAS 成员的 SHA-256 及字节数。
- 本阶段在隔离工程队列接现有冻结 Python worker 作金融回放对照。原生账户回放、独立金融审计、签发、原生分红准入及生产切换仍列在迁移清单。配置了 `dividend_prepare` 的发布物会在启动时给出明确错误。

## 代码布局

| 文件 | 职责 |
| --- | --- |
| `wire.rs` | 重复字段检查、协议身份和与 Python 对齐的规范 JSON |
| `plan.rs` | 仅从运营方目录及配置读取已批准计划，包括已登记分红研究 |
| `http.rs` | 仅绑定环回地址、鉴权、受限请求与结果投影 |
| `queue.rs` | 参数化 MySQL、幂等提交、CAS 和披露事件 |
| `attestation.rs` | 用安装公钥、运行身份、目录与对象内容校验签名回执 |
| `trend_ledger.rs` | 从旧趋势签名账表重建每个交易日的现金、持仓、应收和 NAV |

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
qr-backtest verify RELEASE ENVELOPE RUN_ID TRIAL_ID DEFINITION_SHA256
qr-backtest reconcile-trend RELEASE ENVELOPE RUN_ID TRIAL_ID DEFINITION_SHA256
```

- 工程联调使用全新 MySQL 前缀和 NAS 工程根。以[现行服务入口](../../ops/backtest_service/README.md#本机工程部署)创建安装并准入样本。启动冻结 Python worker 作为本里程碑的账户对照，再在同一隔离实例用 Rust 提供 HTTP 接口。长驻任务使用[无窗口入口](../../docs/background-no-window.md)。
- `client.ps1` 用隔离发布物的名称与端口进行 `plans`、`submit`、`status`、`result` 和 `verify`。同一请求键与内容返回原运行 ID，异内容冲突。
- Rust 的 `verify` 读取旧或联调客户端取得的单个原始签名 envelope JSON。传入签发该结果的受信安装目录和显式试验、运行 ID 与定义摘要。命令输出的 `artifact` 对应所有成员都已核读的归档包。
- `reconcile-trend` 使用相同验签和回读入口，直接读取 `trend_cash_share_v2_decimal` 历史账户的原始 Parquet。它核对形成到成交的交易日延迟、订单数量、佣金和滑点、现金、持仓、公司行动入账、应收和净值。适用范围为已签 v2 趋势账表的重建核对。行情、决策回调与独立金融签发仍按迁移清单验收。
- 当前版本仅用于隔离验证。现役重跑的排空、全功能等价、恢复、性能和回切演练通过后，才按[采用验收](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#实施顺序与评审门)启用正式入口。

## 已通过的工程联调

Windows 本机独立安装通过现有客户端提交、重复提交、查询、取回和双方验签。隔离 AER 作业的 15 个逻辑账户和完整评价与历史签名结果一致。Rust 另验回旧趋势回执的 21 个逻辑账户及其全部账表。详情、运行 ID 和 NAS 证据摘要见[迁移进展](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#开发与验收进展)。
