# Rust 独立回测服务

日常研究使用[四线默认派发及历史查询](../../ops/backtest_service/README.md#四线日常研究)。本文中的具名工程安装用于重现实验。当前 Rust 可执行文件和两套在用安装均无需公钥或私钥。回放后独立读账，发布 `qr-backtest-result-v2`。[部署验收](../../reports/rust-backtest-migration-20261205/keyless-receipts.md)

Windows 从仓库根运行 `ops\backtest_service\cargo.cmd build --release --locked --offline --manifest-path rust/backtest-service/Cargo.toml`。该入口加载 MSVC 及本机固定安装 `%LOCALAPPDATA%\QuantResearch\Toolchains\rust-1.100.1-msvc`。没有固定安装时使用 PATH 中的 Cargo。编译缓存可通过 `CARGO_TARGET_DIR` 单独指定。本次工具链的离线包、源件映射及取回命令见[恢复记录](../../reports/rust-backtest-migration-20261205/cleanup-recovery.md)。

本地 Cargo 套件、四线普通订单入口、隔离 MySQL 故障测试和 R85 已签账户的重验命令见[工程回归入口](../../tests/engineering/README.md#四条研究线的-rust-通用订单回归)。

这里实现独立回测服务的 Rust 接替。一期迁移趋势、FIRE、AER 和红利四条研究线及共用能力，每条线对照 10 个不同策略的代表账务。其他研究线进入二期。本次禁止开展中断恢复、续作、回切及相关演练。[需求、迁移范围与切换验收](../../docs/research-framework/rust-backtest-service-requirements-20261205.md)

当前先交付通用订单工程框架，供新研究开发及工程回测；选中样本尚未全部经过新订单入口的签发对照。后续还需验证未覆盖的历史账户合同、受信行情来源和权限隔离。需要正式受信回执的研究继续使用现有已采用服务。[本轮交付和 TODO](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#本轮提前交付与后续工作)

## 工程版本的能力

- 通用订单入口不按 lane 或策略名称限制：各角色分别提交订单与账户输入，Rust 日频开盘现金引擎按申报顺序撮合并生成账表，由 worker 调用独立审核，按落盘账表核对后归档。支持同一标的同日多笔、开盘价与开盘限价、资金竞争、T+1、停牌、价格限制、公司行动和适用的股息税。行情及账户输入由提交者提供，签名回执不认证行情来源。依赖账户状态的策略可先使用本地逐日交互生成订单，再通过普通服务提交和独立核账。
- 通用订单的隔离工程作业 `ef44b05af35042089db05ce3a61e205b` 覆盖候选及空仓 Base 两个账户和 13 笔合成委托；独立核账、普通客户端取回、新旧验签与签名源文件均通过。归档包 SHA-256 `f43a2eded9a9b72b5e1f775ec80ab1367ae53f4e55da158a163bdc5bf04d0d72`，工程证据摘要 `732a647c449f559a0560abbfc17342ec4280f74d0ac4540616d081840b5053fa`，端到端墙钟 19.13 秒。服务构建为 `8c74dbbba0741958650f63be0679357c5f56a73cf95e99f4ce6a32cc8c6b90d2`；联调后客户端增加同一路径仅一次读取共享输入，由定向测试覆盖。该样本不是 40 个真实策略通过新订单入口的对照。
- 逐日状态驱动订单也完成一笔隔离工程作业 `4c8ed628e9184308820a6418ec949913`：本地交互生成 3 日、13 笔订单，按输入原字节摘要提交后独立重放、核账、归档，并由旧客户端和 Rust 双方验签。回放与签发账表的委托及每日资金一致，包括分红小数的半分钱边界。签名包 SHA-256 `c75418b023db951d329305633c3b9210c918052083aeee95c25e7c05b6c04ab3`，工程证明 SHA-256 `63106c00385af192bd2ee4cffd38c572f93a7cd76954a8c3ff43d87158f2fa4b`；全部墙钟 18.26 秒，逐日交互 0.043 秒。该样本是合成验证，不证明 40 个历史策略已通过通用入口。
- 首个真实历史订单账户 `FIRE66-01` 已通过普通客户端提交、独立核账、签发及双端验签，签发账表与旧签对照结果一致。工程运行 `ba205c73ab38431d93ff3be290356680`，签名包 SHA-256 `a1a49fd8ae71ca1b4b7c51d096b10c06188ee814c72784decd1910f08c848e9a`，工程证明 SHA-256 `7afbfb003a71905cd8aea0b6ebf1f4a141ea00d5b53a6210b58f4cb18b0ed472`，墙钟 30.44 秒。此账户使用旧签决策委托和目标，范围与差异见[对照记录](../../reports/rust-backtest-migration-20261205/README.md#fire66-通用订单工程验证)。
- `FIRE54-01`、`FIRE65-02`、`FIRE69-03`、`FIRE70-05` 的连续候选普通账户随后分两批通过同一接口、独立核账、双端验签及旧签账表对照，1,914 笔非零原始委托和对应成交、现金、持仓、净值、公司行动及税务的共同字段一致。两批合计墙钟 70.07 秒，工程证明 SHA-256 `2c9b579debf746320b5fad28699fd25c2f24b75e9cfe5e0721b3df4caa66339b`。[逐账户记录](../../reports/rust-backtest-migration-20261205/README.md#fire-四个通用订单工程验证)
- ETF 标准订单使用同一普通客户端和独立审核。`AER235-02` 的 248 笔原始委托、1,636 日净值、1,757 行持仓、238 行公司行动和 73 项分红权益与旧签共同字段逐项一致；其中 73 笔原委托未成交，未用成交数量代替原始请求。工程运行 `1cac01d5d69a4612b3294116cabe276a`，签名包 SHA-256 `4552da2e9432ec3a77e0d3f83bf86fb8d51dea1cd164271456cd8efb61eca5de`，证明 SHA-256 `19a5489d1b9d330e157352f7b092a5bbce69f68dad003ab15de77ec6a8b611e3`，墙钟 21.62 秒。旧客户端与 Rust 验签通过，已从验签结果直接读回账表。
- `plans` 可列出旧安装批准的试验；`verify` 按旧安装信任锚校验签名、角色矩阵、MySQL 目录及 NAS 成员字节；`reconcile-trend` 可对部分已签趋势账表重建资金核对。历史签名和原运行 ID 保持原样。
- `replay-trend` 是独立工程诊断入口：除已形成订单或冻结目标外，实验性 TREND62 路径可以校验并读取原始行情、事件和周期，从账户当日状态生成 Base 并回放。它不代表通用 runner，不能签发或发布。
- 趋势选定的 10 个策略各有代表账户与旧签账表对照。TREND62 和 T43 已核对原生形成；其余 8 个原有对照使用旧签目标，不代表原始信号已迁移。8 个账户的 64 张表、367,656 个字段完全一致，并核验了 4,729 个账户日、899 笔成交和 479 项公司行动。
- 后续从 10 个策略的旧签决策中提取形成时的原始委托，保留各自执行延迟及成本，再按趋势旧合同重放；2,858 笔委托对应的现金、成交、持仓和公司行动共 40 张账表均与旧签逐字段一致。T45 单独工程证明 SHA-256 `8794e817323dd61e1d7a56f7abe16cf01e1169388731bf704738297835e86246`，另 7 本证明 SHA-256 `ae70322de930ba475616391a251f75fcf0eb559b7860847eb28dfa4b5ed68f0c`，T43 与 TREND62 证明 SHA-256 `5cce2eeeca5482ab1c98f9b47e1f28e79bedd4c035b4a718796c6e97e9dd7303`。这是 `replay-trend` 诊断，不是通用订单入口的新签回执。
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
| `plan.rs`、`orders_preparation.rs` | 读取历史计划；为经认证的通用订单提交冻结输入和计划 |
| `http.rs` | 仅绑定环回地址、鉴权、受限请求与结果投影 |
| `queue.rs` | 参数化 MySQL、幂等提交、CAS 和披露事件 |
| `attestation.rs` | 按成功作业、登记计划和归档对象验证新旧回执 |
| `trend_ledger.rs` | 从旧趋势签名账表重建每个交易日的现金、持仓、应收和 NAV |
| `trend_replay.rs`、`trend_base*.rs`、`trend_signal*.rs` | 实验性趋势行情、账户状态、决策、资金回放及账表审核；覆盖范围见工程证据 |
| `aer_blas.rs`、`aer_selector.rs`、`aer_formation.rs`、`aer_market.rs`、`aer_core*.rs` | 实验性 AER 信号和冻结市场适配；原生库需按固定摘要配置 |
| `etf_account.rs`、`stock_cash_account.rs` | ETF 与股票现金账户构件 |
| `dividend_core_signal.rs`、`dividend_search_signal.rs`、`stock_cash_market.rs` | DCS 月度信号、部分股票选股排序及一期现金账户的冻结输入适配 |
| `dividend_definition.rs`、`stock_cash_ledger_audit.rs` | DCS v2 定义检查与共用现金账表核对；审核边界见工程证据 |
| `worker*.rs`、`queue.rs` | 现有队列的正常领取及单 owner、工程 CAS、计划分派和工程验证；`worker_orders.rs` 负责通用订单 |
| `dividend_preparation.rs` | 根据受信模板和原始定义字节派生分红计划；工程实例可按配置启用准备入口 |
| `native_sealing.rs` | 工程归档和签名构件。TREND62、FIRE、AER 及 DCS02 各有一笔真实工程作业已签发 |

## 构建和检查

```powershell
ops\backtest_service\cargo.cmd test --offline --locked --manifest-path rust/backtest-service/Cargo.toml --test trend_signal_formation_native
ops\backtest_service\cargo.cmd build --release --offline --locked --manifest-path rust/backtest-service/Cargo.toml
```

从仓库根执行以上命令。构建入口与 Rust 安装启用入口会先运行 `ops/verify_gate.ps1 -Full`，通过后才开始构建或启用安装。

Rust 可执行文件自身使用 `MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_USER`、`MYSQL_PASSWORD` 和 `MYSQL_DATABASE`。沿用环境提供的授权。配置中的 `tokens` 字段存 SHA-256 摘要。工程服务仅接受 `engineering` 环境和 `qr_bt_eng_` 表命名空间。

2026-12-05 本机已启动隔离工程安装 `rust-standard-order-research` 的服务和正常 worker，使用独立 MySQL 工程前缀及 NAS 工程根，未修改现有默认实例。新终端执行以下命令选定它；若当前终端已经设置 `QR_BACKTEST_INSTANCE`，先清除该变量。

```powershell
Remove-Item Env:QR_BACKTEST_INSTANCE -ErrorAction SilentlyContinue
$env:QR_BACKTEST_RELEASE_NAME = 'rust-standard-order-research'
```

启动证明 SHA-256 `ca1ac2a7bef69f3df1681448b0a1b33a6f9c2879019db5579fecf9d409e7a73b`；运行 `6ea0af60ddcf47faa814d824129e1a90` 的股票和零费用 ETF 两个账户通过独立审核、签发、双端验签及账表读取。该安装仅供工程使用，不改变现有正式研究入口。

通用订单使用现有客户端，例如在选定 Rust 工程安装后执行：

```powershell
& ./ops/backtest_service/client.ps1 submit-orders --spec ./rust/backtest-service/examples/order-spec.json
```

示例使用合成的 [股票账户行情输入](examples/order-input.json) 和 [两角色订单](examples/order-spec.json)，ETF 使用 [账户输入](examples/etf-order-input.json) 和 [订单规格](examples/etf-order-spec.json)。`input_file` 可相对规格文件；每个账户独立声明 `role`、`cohort`、`scenario`、输入和订单。订单以 `trade_date`、`ts_code`、`side`、正整数 `quantity` 和 `price` 表示；`price.rule` 为 `market_open` 或含 `limit_price` 的 `open_limit`，后者对模拟开盘价施加限价，不保证按限价成交。`trade_date` 是实际开盘执行日；股票账户要求 `delay=0`，未成交部分在当日结束。结果沿用 `status`、`result`、`verify`。服务收到并规范化的行情输入和订单随账户结果签入归档，同一输入在多个角色间只上传一次。

ETF 输入外层为 `{"schema":"qr-etf-orders-v1","account":{...}}`，采用冻结账户中声明的费用及权益规则。`cost_bps` 为 0–9999 的整数名义总成本基点，默认佣金率为 3 基点、最低佣金 5 元；可在 `execution_policy` 声明 `commission_rate` 和 `min_fee`，剩余基点作为滑点费用，佣金率不得超过名义总成本。零费用账户需同时声明 `cost_bps: 0`、`commission_rate: 0` 和 `min_fee: 0`。普通订单默认不启用历史最低委托金额和反向交易限制，历史账户可显式启用。ETF 的净值、订单和持仓表分别是 `daily_equity`、`order_ledger`、`holding_ledger`；股票对应 `daily_equity`、`orders`、`positions`。

提交结果包含 `run_id`、`trial_id` 和 `definition_sha256`。作业成功后，`verify` 加 `--tables` 会先完成签名和所有归档成员核验，再返回每个角色、周期和情景的 Parquet 路径和摘要；路径可直接交给研究代码读取，无需额外复制账表。

```powershell
$submitted = & ./ops/backtest_service/client.ps1 submit-orders --spec ./rust/backtest-service/examples/etf-order-spec.json | ConvertFrom-Json -DateKind String
& ./ops/backtest_service/client.ps1 status $submitted.run_id
$verified = & ./ops/backtest_service/client.ps1 verify $submitted.run_id $submitted.trial_id $submitted.definition_sha256 --tables | ConvertFrom-Json -DateKind String
$verified.accounts[0].tables | Where-Object { $_.name -in @('daily_equity.parquet', 'order_ledger.parquet') }
$nav = ($verified.accounts[0].tables | Where-Object { $_.name -eq 'daily_equity.parquet' }).path
& D:/miniconda3/envs/backtesting/python.exe -c "import pandas as pd, sys; print(pd.read_parquet(sys.argv[1]).tail())" $nav
```

示例须先选定隔离工程安装并启动服务及 worker；仅在 `status` 为 `succeeded` 后验签读表。新试验使用自己的试验 ID、账户行情和订单。返回的路径指向已核验的 NAS 对象，供读取时须保持 NAS 可达。

工程签名只认证提交的行情、订单与账务核验之间的一致性，未证明行情来源或正式采用资格。40 个已选策略虽已有旧路径代表账务对照，目前有五个 FIRE 和一个 AER 策略的候选账户通过此新接口对照，不能据此认定一期替代完成。

为复现必要的历史目标执行合同，账户可选填 `legacy_file`，内容为 `qr-legacy-formation-v1`、形成目标、形成到执行的交易日延迟和 `source_sha256`；可同时填 `legacy_sha256` 固定该文件原字节。此合同启用旧账户的最低委托额、近期反向交易限制和清仓例外，独立审核按形成时点及实际持仓重建例外。普通订单不受这些规则影响；是否使用合同由账户输入决定，不按策略或 lane 限制。`source_sha256` 是提交方的来源声明，本接口不凭此认证原始文件；签名归档实际收到的合同内容。

股票策略需要根据账户状态下单时，使用与工程服务同一构建运行 `qr-backtest replay-order-days INPUT SHA256`。进程每个交易日输出一行 `opening` JSON，包含开盘账户现金、可用现金、应收、应付股息税、持仓、上一日权益和委托；策略从 stdin 回一行当天标准订单数组，无委托时回 `[]`。最后一行 `completed` 含输入摘要和完整账表。每个账户独立交互，并按实际发送顺序汇总其订单；普通提交规格的该账户可加 `input_sha256`，使用 `completed` 返回的原文件 SHA-256，客户端据此拒绝输入文件变化。ETF 暂不支持此逐日交互，依赖 ETF 账户反馈决定下一笔订单的策略继续使用适用的现有流程。

`sellable_quantity` 表示已解锁份额，仍须经过停牌、价格限制和容量等撮合规则。交互每个交易日只接收一批开盘委托，不反馈当日上一笔成交供再次决策；不输出当日行情。换股锁定权益会列为不可卖持仓。显式订单的换股目前只支持独立审核已覆盖的 FIRE 601989 floor/ceil 合同；其余换股合同尚不能签发。普通服务签名不认证本地交互过程、策略代码或信号时点；本地账户反馈结果与签名账户的对应关系需按冻结输入和订单自行核对。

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
qr-backtest replay-order-days INPUT SHA256
```

- 写入、服务和 worker 命令目前使用独立工程安装、MySQL 前缀和 NAS 工程根。真实 TREND62 工程计划已通过 `client.ps1` 的 `plans`、`submit`、`status`、`result` 和 `verify`。长驻任务使用[无窗口入口](../../docs/background-no-window.md)。
- Rust 的 `verify` 读取客户端取得的单个原始回执 JSON。传入签发该结果的受信安装目录和显式试验、运行 ID 与定义摘要。命令输出的 `artifact` 对应所有成员都已核读的归档包。
- `reconcile-trend` 使用相同验签和回读入口，读取已签 `trend_cash_share_v2_decimal` 原始 Parquet，按原成本或现行改价合同核对情景、形成到成交的交易日延迟、订单数量、佣金、滑点和账表。
- `replay-trend` 是工程回放入口，读取 SHA-256 固定的 UTF-8 JSON。公共字段为 `schema`、`initial_cash`、`delay`、`slippage_bps`、按升序的 `sessions`、按日和证券索引的 `quotes`、`corporate_actions`。选择 `qr-trend-v2-formed-orders-v1` 自带按形成日组织的 `orders`，或选择 `qr-trend-v2-close-targets-v1` 自带按调仓日组织的 `targets`。前者各笔指定证券、方向与份额，后者各日指定证券和目标权重。报表包含 `daily_account`、`fills`、`positions` 和 `corporate_actions`。这些工程输出不进入服务签发。
- 早期版本仅用于隔离验证。一期实际路径的逐账表对照、独立审核与签发、旧客户端、队列排空和代表性能验证通过后，才按采用验收启用一期正式入口。[采用验收](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#实施顺序与评审门)

## 已通过的工程联调

Windows 本机独立安装通过现有客户端提交、重复提交、查询、取回和双方验签。该次协议联调使用 Rust HTTP 和冻结的 Python worker，隔离 AER 作业的 15 个逻辑账户和完整评价与历史签名结果一致。Rust 另验回旧趋势回执的 21 个逻辑账户及其全部账表。

Rust 正常 worker 在工程前缀 `qr_bt_eng_legacy_fixture_9028e8f92fde_` 上复用旧 Python schema 和 MySQL `qr:backtest:` 命名锁，未新增表。旧 Python 验回工单 `e04c74ee190f41f0b90c003e1a7a8bc6`，六条状态事件的 SHA-256 均通过核对。此次联调限隔离队列，未操作生产，也未进行资金回放、恢复、续作或回切。工程证据 CAS SHA-256 `c06978202db7642207c215dbf14b421efa11d5803b8365dd6ed40261d2086d38`。[迁移进展](../../docs/research-framework/rust-backtest-service-requirements-20261205.md#开发与验收进展)
