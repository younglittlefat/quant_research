# Rust 安装的旧研究客户端兼容性

`client.ps1` 从已选安装读取端口、提交构建和当前计划。仅含 Rust 运行时的安装在 `installation.json` 中用 `client_release` 指定本机保留的受信旧 Python 安装名。这个客户端仍使用现有 backtesting 解释器和已安装源码。`client_token_file` 支持独立存放研究令牌，原安装可继续使用 `key_file` 同目录中的 `client.token`。[研究客户端](../../ops/backtest_service/README.md#研究客户端)

## 隔离安装验证

PowerShell 7.6.9 和 Windows PowerShell 5.1 各通过一例，合计 47.77 秒。测试将 `LOCALAPPDATA` 指向临时工程目录，在其中建立 Rust 样式安装、保留的 Python 安装和两个独立的签名身份。Rust 样式安装没有 `src`，其令牌文件与签名密钥路径分开。环回 HTTP fixture 校验客户端请求，归档目录查询使用本地 SQLite fixture，文件读取和 SHA-256 核对使用现有 `CentralStore`。[验证代码](../../tests/test_backtest_client.py)

| 检查 | 结果 |
| --- | --- |
| 当前计划与提交 | 列出当前安装的计划。提交使用当前构建和当前令牌，构建不符时拒绝。 |
| 红利定义、状态与结果 | `prepare-dividend` 保留定义原始字节，`status` 与 `result` 按旧客户端格式读取。 |
| 历史签名与完整包 | 当前端口同时返回新旧两个合成回执。`verify` 按各自构建加载原计划及公钥，核对各两项逻辑角色、签名归档摘要和全部包成员。旧版点名入口仍使用旧版令牌。不直接属于账户证据的额外成员在同长度篡改后也被拒绝。 |
| 验签源码路径 | 直接调用 `verify.py` 会解析当前安装的客户端源码，优先于 `PYTHONPATH` 中的同名模块。PowerShell 入口和直接验签均拒绝带上级路径的 `client_release` 及指向安装目录外的 Windows junction。 |

现有服务的提交鉴权和登记计划测试另通过两例。实际 Rust 服务监听、MySQL 和 NAS 阶段以服务联调证据为准。这次使用合成回执和包成员，未启动现役服务、真实金融 runner 或恢复流程，也未写入正式状态。

## 隔离工程安装与正常启动

现有 `start.ps1` 增加 Rust 正常启动分支。它以 `installation.json` 里的 `rust_engineering_root_identity` 识别隔离工程安装，核对前缀、端口和 `qr-backtest.exe` 的 SHA-256，分别构造 `serve CONFIG PORT` 与 `worker CONFIG RELEASE`。启动继续使用 `start_hidden_task.ps1`。每项 Rust 任务的控制目录保存一份经校验的无窗口启动器和各自日志；该调度包装仍依赖 `pythonw.exe`。Python 安装继续使用其 `host.py` 及随版本冻结的启动器。[启动入口](../../ops/backtest_service/start.ps1) · [后台无窗口启动](../../docs/background-no-window.md)

PowerShell 7.6.9 和 Windows PowerShell 5.1 共通过两例，合计 11.13 秒。验证执行真实 `start.ps1` 和 `start_hidden_task.ps1`，由 fixture 代收计划任务操作，逐项核对任务名、登录触发器、工作目录、完整命令行、启动器摘要与日志路径。旧 Python 调用也通过。已有任务占用、Rust 前缀不适用或二进制摘要不符时均在注册前被拒绝。fixture 未注册实际任务，也未启动服务进程。[启动定义检查](../../tests/test_backtest_start.py)

| 落地条件 | 当前证据 |
| --- | --- |
| 版本安装和正常启动 | 沿用隔离工程布局和既有启动入口。运营方登记独立 NAS 根及 Windows 目录身份、匹配的新构建计划、签发与审计身份，并向计划任务提供既有 `MYSQL_*` 环境。已有 `release.py` 和 `freeze_release.py` 固定使用旧 Python 构建校验。 |
| 复用原队列与 NAS | Rust `initialize`、`serve` 和 `worker` 仍要求隔离 `qr_bt_eng_rust_*` 和登记 NAS 测试根。现有 `activate.ps1` 使用 Python 初始化并管理旧任务，因此隔离启动分支未接入旧队列或旧版本指针。 |
| 旧回执与研究客户端 | 原公钥、原登记计划、原签名和账表引用各自保留。命令 `verify` 从对应安装消费已取得的 envelope。旧 HTTP run ID 查询仍需访问持有原运行的队列。Rust 研究端通过 `client_release` 取得受信旧客户端源码。 |
| 仅提供 Rust 的部署 | 工程服务直接执行 Rust 二进制。现有调度包装和部分运营命令仍有 Python 依赖，当前隔离启动证据未验收仅含 Rust 和系统组件的环境。 |

本次只核对正常启动定义。没有变更现役服务、NAS 或正式队列，没有执行切换、作业恢复或回切演练。
