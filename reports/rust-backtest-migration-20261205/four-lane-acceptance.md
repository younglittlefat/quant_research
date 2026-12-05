# 四条研究线的逐账验收样本

2026-12-05 在主仓库独立回读工程签名回执。下表给出新版本可重复使用的参考事件。签发时的安装、运行与冻结定义列在文后。每个参考运行均已核对获准计划、完整角色、签名、归档清单以及成员的 SHA-256 与字节数。

| 研究线与账户 | 原账中可直接检查的行为 |
| --- | --- |
| 趋势 R85，TS85-09 对 TS82-05 | 连续户及 2020–2026 七个独立年度户，各含候选、对手和普通、双滑点、延迟三种情景，合计 48 格。连续普通候选在 2020-01-03 买入 518880.SH，订单 `2020-01-03-0` 请求 29,600、成交 29,300、取消 300，执行价 3.40048。三种情景的单边滑点分别为 25、50、25 bps。 |
| FIRE66-01，连续候选提款户 | 81 个提款日，两个交易日触发强制卖出，未满足提款金额均为零。2020-01-02 提款 3,333.3333333333335 元，对应同日负向外部现金流，投资账户净值为 996,666.6666666666 元，家庭总财富为 1,000,000 元。2021-12-01 提款 3,400 元、强制卖出一次，外部现金流为 −3,400 元。另一个强制卖出日为 2023-06-01。 |
| AER235-02，连续普通候选 | 248 条非零请求里，32 笔买单、41 笔卖单零成交。2020-01-21 卖 510300.SH 100 股和买 513100.SH 100 股均因 `policy_below_min_notional` 零成交且佣金为零。冻结请求、成交、原因与现金均能对照。 |
| 红利 DSD01，连续普通候选 | 417 条税批次中有 13 条补税为正。601328.SH 在 2020-07-14 支付每股红利 0.315 元；8 月 3 日卖出 1 月 2 日取得的 20,800 股，应扣 655.20 元，8 月 4 日实扣。该账户所有证券合计在 8 月 3 日应付 1,865.12 元、当日实扣为零，次日实扣 1,865.12 元，应付余额归零。 |
| 红利 DSD02，同一签名批次，连续普通候选 | 2021-01-04 卖出 601328.SH 共 19,900 股。对上述同一红利事件，FIFO 税账列出 2020-01-02 批次 7,000 股，税率为零，以及 2020-07-01 批次 11,800 股，税率为 10%，次日扣 371.70 元。两项是享有该次红利且在这笔卖单中处置的股数；总卖出量另取订单账。 |

## 签名参考

安装名相对于本机 `%LOCALAPPDATA%/QuantResearch/BacktestEngineering/releases/`。对照使用实际策略角色、周期和情景。仅以 `candidate` 匹配会漏掉 R85 的 `candidate_09` 以及红利的具名角色。

| 参考账户 | 安装名及 runner | 运行 ID | 定义 SHA-256 | 签名包 SHA-256 |
| --- | --- | --- | --- | --- |
| 趋势连续，`LC-TS85-continuous` | `live-cost-20261204-58de89505` / `trend_round` | `ca0ff89a22ef4f47b2e377e68b3fb1a8` | `216a0458db4d82492aec197e672ba399b639b9bed2254eb29d4b2af216913b23` | `38dade2553fef8dae5416e6cf8ede5f07999e7afde0c4d253db80d9e7574175d` |
| FIRE，`LC-FIRE66-01-continuous` | `live-cost-fire-history-20261204-4ed` / `fire_historical_cost` | `736de4fd73a842b2bf47d57e1a814def` | `129b506c9f1f767cb8dd73b8a653e2a79468b088189107c3e1b15cad6eb440e0` | `e29f3d58f35ffec7ef5f310c2e3f68d637ff9fa42e34ecbbe6a4bf6d78223858` |
| AER，原费率历史作业，试验 ID 末段 `AER235-02` | `census-07` / `historical` | `3fbd46a346ef4e8abbb1a2f4b9e6b39c` | `98e5b919c797af05afbabc5d0000ea218d528cd7c83509c342d0357667c5686d` | `79b813827b694d71be87561bd58814b4824558be467659f1ca169e76b7ce5797` |
| 红利，`dividend-advantage-search-20261201-d:batch` | `live-cost-dividend-same-20261204-a46dcd1` / `dividend_search` | `4d3f634a526b479fba7baa0efc3466e0` | `09cddce373bc78eefd570ff23b5774451c4b52281eec8cfec2b0a3dcb0a93174` | `3a7328c6a08d9d1032172891385a9fcd904f049bb2544be3d44e3f249d73dd99` |

R85 每份回执均按计划验签 87 个账户。下表行数只统计 TS85-09 与对手两个角色、三种情景的 `fills.parquet`；部分成交和零成交都保留。八个周期共计 1,103 行。每个周期各自的定义和签名包见[NAS 费率对照件](<//FNOS/backtesting_archive/quant_research/tests/live-execution-cost-20261204/>)中的 `LC-TS85-*.json` 的 `definition_sha256` 和 `after`。

| 周期 | 参考运行 ID | 六格委托行数 |
| --- | --- | ---: |
| 连续 | `ca0ff89a22ef4f47b2e377e68b3fb1a8` | 551 |
| 2020 | `b2d2a38f308a4ddba10328bc9e04c373` | 54 |
| 2021 | `20ac925dbe7b431595c253151cf3a746` | 84 |
| 2022 | `eb88f431e90743ca80c991b9220b6590` | 65 |
| 2023 | `363ffb5b385d4a9fb877597597fabc69` | 96 |
| 2024 | `f6df02fa68004be7a0a6026a0f948c8a` | 103 |
| 2025 | `0a3215e0825f4bd0b08689b156e34d51` | 72 |
| 2026 | `16b19fdcdbc14f81addbe668f3edcd25` | 78 |

## 客户端对账复核

[逐账对照工具](../../ops/backtest_service/compare_signed_books.py)从两个安装及其工程账库只读验签，再按角色、周期、情景配对。默认核对双方所有账户和所列 Parquet 表。摘要不同时精确比较列、类型、索引、行序和数值。指定单表或字段时，结果写明选取范围；缺少账户、表或指定字段均会报告。数值差异按原签行序定位，给出行号、两侧值以及原账可用的日期、证券和订单标识。输出中的 `equal_in_selection` 只描述所选账表，对定义、来源与研究采用资格应另核签名合同。

以下示例在仓库根执行，核对 AER 旧签与既有 Rust 工程回执的整张订单表。

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
$installed = Join-Path $env:LOCALAPPDATA 'QuantResearch/BacktestEngineering/releases'
$left = Join-Path $installed 'census-07'
$right = Join-Path $installed 'rust-standard-order-eac6fee77b'
& D:/miniconda3/envs/backtesting/python.exe -s -B -m ops.backtest_service.compare_signed_books --left $left 3fbd46a346ef4e8abbb1a2f4b9e6b39c historical --right $right 1cac01d5d69a4612b3294116cabe276a historical --roles candidate candidate --cohort continuous --scenario normal --table order_ledger.parquet
```

| 实际复核 | 结果 |
| --- | --- |
| AER 原签对独立还原旧费率的运行 `62e28613863b401090390dc045ce2309` | 12 个角色格、84 个表引用全部签名字节相同。 |
| AER 原签对上例已有的 Rust 工程运行 | 候选普通连续账户的订单、持仓、每日净值、公司行动及分红权益五表逐列值相同，订单共 248 行。完整比较退出码为 1，另外 11 格仅见于原签；已配对的格中 `formation_receipt.parquet` 与 `frozen_targets.parquet` 也仅见于原签。比较整张订单表退出码为 0。新接口的订单输入与形成依据应按其签名成员另行核对。 |
| AER 原签订单表作内存差错试验 | 把 2020-01-21 的 513100.SH 买单成交量从 0 改为 100，工具定位到原表从零计数的第 5 行、`filled_shares`、对应证券与两侧数量。签名原件未写入。 |
| AER 签名回执作内存篡改试验 | 原回执通过验签，仅修改内存副本的首个账户情景后，同一信任锚返回 `invalid_attestation_signature`。 |

以上为历史参考及对账工具的工程验证。四条线新版本的安装号、普通客户端提交、签名矩阵和独立账务复核结果需按各自新运行记录。

## 开发中构建的独立复核

2026-12-05，逐份通过安装信任锚、登记计划、完整角色与 NAS 签名成员核验。下表均为工程环境，runner 为 `historical`，各自安装名为 `rust-complete-research-` 加表中后缀。四个构建合计签发 210 个账户格，其中红利占两份回执。FIRE66 的本轮提款验证另待成功回执。

| 安装后缀 | 试验与周期 | 账户格 | 运行 ID | 签名包 SHA-256 |
| --- | --- | ---: | --- | --- |
| `556d29703b13` | R85，2026 年独立现金户 | 87 | `58edaf68bf8647ca805d886b103ee03c` | `090b3ba3c0e7b398e196040c483f1722c7c9866328b3daa66d93f010959cea67` |
| `0043bc741f67` | AER235-02-R2，连续户 | 15 | `54c65ecc388d4a9cb1af78843db74e0a` | `5beb0d6104889dca33b113da85540bf55e619383651471147237cb9dd54737be` |
| `86acab9bb955` | 红利 DCS02，连续及七个独立年度 | 96 | `a871b55024ad46afa3bb020281a9fd72` | `0c93e32d7c8fd84ce5dedb63120f3d1629ce750a6d9203bfd7da401551ba6f21` |
| `fab394828eba` | 红利 DSD01，连续户，候选、Base 与直接控制 | 12 | `2c4acf5522af4c80aae761cbc2eba84e` | `8339cef8f2955c73f5470af2d7a49d1a998b9297238e07e94f18ef5c7e3b200d` |

- 趋势 2026 新签与同周期原签的角色、周期、情景集合完全一致。独立调用原收集器使用的 `check_cost_attestation`，原签通过，新签返回 `trend signed execution-cost attestation differs from the plan`。新签的 `audit_version` 为 `cash_orders_v1`，没有原消费合同要求的费用政策、情景滑点与配对评价。后续需从该次签名账和受信合同核算这些字段，并验收现有收集与复盘路径。此项验证限于该校验函数。[费用校验](../../src/quant_research_backtest_service/trend_round.py) · [收集器](../../ops/backtest_service/publish_trend_round.py)
- 红利 DSD01 新签对本报告所列原签，三个角色各四种情景，八类账户表共 96 张逐列值相同，含税批次和订单。每个角色格的原签均引用同一张共享的 `formation.parquet`，新签缺这个成员。形成证据应按新研究的准入合同核对。
- AER235-02-R2 连续户另与同版本对手组的参考签名 `717e11b344a14dcc858c27b3ff91019d` 核对（安装 `rust-aer-paired-053567197b`，runner 为 `aer_reconstruction`）。候选、已部署策略、固定五年、固定十年、匹配对照的三种情景完全配对。五类资金表共 75 张与参考签名字节相同。按新签形成声明逐角色定位、核对账户引用的 SHA 和字节数后，冻结目标和形成回执共 30 个账户级引用逐值相同，实际为五个角色的 10 个命名成员。普通候选 248 笔请求含 32 笔买单、41 笔卖单零成交。此构建的回执仍缺原生配对评价。

- DCS02 对照旧工程安装 `rust-dcs-2d2034aced` 的 `d10c8b71a7e14f46828baf1d48fc00fb`。签名矩阵覆盖八个周期共 96 格，所有八类表共 768 张逐列值相同。旧签另有账户评价和配对比较；这两个字段在上述通用订单中间版本的签名评价里缺失。

### R85 费用校验修正后的回执

安装 `rust-complete-research-42fa1e2ff575`，试验 `rust-orders-LC-TS85-cash-start-2026`，工程运行 `ece5cb60d9c146b9b59bb6f1ab77a1ab`，签名包 `aafa43b2921e6437ab8f3046a220bdfe33a1013df29b504f24387aa594d22f63`。重新核验获准计划、87 格和 NAS 实物后，原费用函数通过，普通、成本和延迟情景分别为 25、50、25 bps。

本次复核时该临时安装的 HTTP 端口已无法连接。把该次普通客户端留存的 `verify` 与 `result` 两份实际响应交给原收集函数 `_service_receipt`，保留签名、计划和完整归档核验，复现 `trend_signed_account_manifest_absent`。87 格中没有一格提供收集器所需的 `accounts/<computation_id>/manifest.json`。该构建的签名评价也缺少配对比较、活动计数和趋势归因等原复盘字段。整轮读回仍待验收。

### FIRE66 首次全矩阵回放失败

工程安装 `rust-complete-research-6469635c277e` 的 `82a33b7e54154f699fffa20404b4e86f` 冻结 26 个账户格，终态 `replay_failed`，作业事件记录 `native_replay_process_failed`，子进程记录 `invalid_cash_orders_contract`。回放目录只有首个账户的空目录。按计划和输入摘要重新计算账户身份，定位为连续候选普通户，579 笔请求，合同单边滑点 5 bps。

该股票账户生成 `raw_open_price` 和 `slippage_cny`，本次形成订单路径却向 Parquet 编码器传入 `explicit_slippage=false`，使选取的订单列与行内容冲突。可用于复测的原签包含 578 行非零滑点。2020-01-13 的 511010.SH 成交 2,900 份，原始开盘价 119.699 元，执行价 119.7588495 元，滑点金额约 173.56355 元。修正应覆盖首格和其后的提款强卖格，验收以修正构建的独立签名账为准。[账户与价格列](../../rust/backtest-service/src/stock_cash_account.rs) · [账表编码](../../rust/backtest-service/src/stock_cash_tables.rs)

### 原评价与提款账的工程复测

| 样本及工程安装 | 运行 ID | 签名包 SHA-256 | 验签后与原签对照 |
| --- | --- | --- | --- |
| FIRE66 连续户，`rust-complete-research-84789cda614e` | `fc98792222134eb3baa5fb781e443744` | `6ebaf9477c6d8fb7cf367d32b2b358a75f94d44b1df8f9dcc8811b0414c0d288` | 26 格八种资金与执行表共 208 张逐列值相同。原签每格另有冻结目标与形成回执。两种形成表在此构建中尚未落入账户证据。全程 700.69 秒。 |
| R85 的 2026 年独立户，`rust-complete-research-81d4a153fa3b` | `070df5bb8fda472796b437143f26bda5` | `ed52e9640a39835debab5d27bb1d1abd5c810e7d82232c5b4d32b4b6fd9b3d82` | 87 格的活动、完整趋势归因、9 个候选的配对比较、日期与本金合同均与原签相同。用 Python 原费用对账函数从新账重算配对结果，通过精确相等检查。重新形成使用了当前研究代码，抽核 TS85-09 的账户身份中有四个源码摘要与原冻结版本不同。 |
| AER235-02-R2 连续户，`rust-complete-research-bd277acd03ce` | `2cf4e83f798e45688fe37384884d95b6` | `021e3a76c01ed5a7642e8795b27c28f8dfab45fe78ad9589c69b5a742ed66a3d` | 15 格投入 Rust 公共订单执行。配对比较、成交活动和完整的 `stress_reference` 与原签 `717e11b344a14dcc858c27b3ff91019d` 逐字段相同。 |

FIRE 本次构建为 `b3b8b6d9bf32df2224a88de0efcf2d30a885e1c921e4de257072012190a7ebf5`。上表趋势和 AER 共用构建 `a55d0827ea2cf693a797446e94de3edac284a6a4a40c9fe1e7996fe3e5448b49`。上述运行均由工程环境签发。

### 主动红利与 FIRE 形成证据复签

两次工程运行共用构建 `b4787aee96c7b014a69553223e44bdae216216e8503fd28cbf528b70d668726f`。

- 红利 DSD01 在 `rust-complete-research-399eb3c4e8d1` 签发运行 `d2f6b597e4704fa1becc4edc08adea99`，签名包 `5c8d533879e355e052e4a16ce2bc16e4fea05fdb3237ed97edf2e29353438f2d`，用时 125.62 秒。候选、被动基准、去机制对照各四种情景。按各账户签名引用读回八种原始账表、共享形成表和冻结输入日历，原服务的 `dividend_search.evaluate` 在 12 格均通过目标、订单及资金审核。原复盘的 `dividend_search_review.recalculate` 在同 12 格重算净收益、风险、现金、分红及 FIFO 补税，全部通过。[原评价](../../src/quant_research_backtest_service/dividend_search.py) · [原复盘](../../src/quant_research_signal_runtime/dividend_search_review.py)
- FIRE66 在 `rust-complete-research-07c6149357b9` 签发运行 `9b804a3e27f54154bb402066aff25e25`，签名包 `7f53bed979b848d491d526ad212324c522307e1503cfd6e415747fcc0304ebd4`，用时 727.81 秒。26 个账户均通过客户端和 Rust 验签。与原签逐格核对后，208 张资金及执行表逐列值相同，26 张冻结目标与 26 张形成回执均与原件字节相同。新包在 `research/` 下另附了共享的形成证据。

### 同一安装的普通研究入口

`rust-complete-research-a0014f38f398` 使用工程构建 `03b1404249da48f65a18a4b3ebe685ad110a9bfab96e22366afaf3e169c53c66`。各计划经操作员形成订单、普通客户端 `prepare-orders` 登记，再以 `submit` 排队、签发，并用普通客户端和 Rust 分别验签。

| 样本 | 工程运行 ID | 签名包 SHA-256 | 读回结果 | 端到端用时 |
| --- | --- | --- | --- | --- |
| 趋势 R85，2026 | `5783b5ed284d44abb1a18233951fdab2` | `9c6c1c17a89eaef84961675b7ef320549d51f5a056a39273dc3cf99ecdf50458` | 87 个原冻结账户身份一致，原收集与复盘函数读取所有账户，9 个候选配对、成交活动、趋势归因和完整压力结果与原签逐字段相同。 | 494.15 秒 |
| 红利 DSD01，连续 | `bd217c6096bf4f0c8aebcb3499322c7a` | `654fe77322e4f9dcd6b3c8c456e4787109e7bbe1ad45fa6c5126a4bea3499098` | 12 格原服务评价及原复盘资金重算均通过。 | 109.72 秒 |
| AER235-02-R2，连续 | `b2b34caeecc04fa39164203022489864` | `9d9a67c5a5e7d2fa10ac75ee1fb7a7d0aa838ed04553f7f1c3d059bda9708e3b` | 15 格的配对评价、成交活动和压力结果与原签完全相同。9 月版 C889 的 1,636 个交易日目标权重与此历史部署角色逐值相符。原历史执行配置标记 1,636 个目标日，原生 C889 其中 1,627 日返回实际指令。新研究使用原生指令日单独验收。 | 216.31 秒 |
| FIRE66，连续 | `1f8a0a1601914780a8b3bfdd15ffd151` | `909652251381a109577d42f9a623c428078f7a6baba3e0726827a991a4706e21` | 与原签逐格核对，208 张账户表的值相同，52 张冻结目标和形成回执的字节相同。候选提款户有 81 个提款日、2 个强卖日，未满足提款为零。 | 730.85 秒 |
| 红利 DCS02，八周期 | `831e9d6b230343bc86117a96a8830690` | `85364000c015aa3c63476f68c5b72178b73dda7eec352c99b75f73c6a766243f` | 96 格的 768 张账户表逐列值相同。账户评价、配对比较和压力结果与原签完全一致；原服务的配对函数从新签评价重新计算也完全相同。 | 260.75 秒 |
| 趋势 R85，2025 | `ad466954327343549265ab65f84cc9a5` | `2ee422873ce36c14c4a3933de63b08f5198e7bcebe4bf1b38821fbb7b64cfecb` | 原收集与复盘函数读回全部 87 格，9 个候选的比较、成交活动、归因和压力结果与原签完全一致。 | 472.87 秒 |

### 新冻结定义的同构建签发

四份工程声明使用同一安装 `rust-complete-research-a3f093fe3f0c`、构建 `b8e5b2133cb60462d8420694e36d6eeb8306f71e7b865db926d982e3c41c7a5e`。用现有样本构造接口回归输入，操作员按冻结声明摘要准入，经普通客户端提交、独立核账、工程签发、客户端及 Rust 验签并读回账户。共 113 格。登记的声明、实际输入和原始订单见每份签名包。所有运行均在隔离工程环境。

| 线与覆盖 | 冻结声明 SHA-256 | 运行 ID | 签名包 SHA-256 |
| --- | --- | --- | --- |
| 趋势，2026 年，5 个候选及其对手和控制，三情景共 66 格 | `db0a3314a96b9829fce0e161606dc5443f5d62c78fedcaa0a4e3f37736857319` | `9f7aa2153cec420987010884eddb855b` | `498b95b22c7eaac4429ea8c68111f63a12f5f4cad224eeb82ba4b84f7c07907e` |
| FIRE，2020 年，六个角色及合同规定的提款、压力与反向对照，共 26 格 | `f7eeca62b85f79436ea7af5d64c203b836d345f765f55e5ecaeddb24820bc027` | `563cd1e2b60e47c8aa4ebab43162cc3c` | `e3cb7eb78eda39c9fc113ffacff4cba50a254637167ae9d68180498afec86259` |
| AER，2020 年第一季度，候选、原生 C889 实际指令日、匹配控制，三情景共 9 格 | `791ecff5e2c5bed0aae3d4c566ba0b04fec307fc4d8bf1a0da9c1559bf90e003` | `124a8949a4594770bb662e91af6d44f6` | `f63db2a89a6e48610ffffb7740ba953411e949dcf07840de3156cc0e8c1d3b3d` |
| 主动红利，2020 年，候选、510880.SH 被动基准、去机制控制，四情景共 12 格 | `6af07fc049040b6acc0bdc9d358d304185b35b057dcda82236fa65b780981a2c` | `c6ab95cc8ffc4433a8dfb9b349632c62` | `be0212b8b436b69a42bab4820aee738c6693066ed11f9bc85106e751c1cfb968` |

普通客户端的提交、签发与读回路径分别耗时趋势 290.56 秒、AER 36.94 秒、红利 63.33 秒。这三个计时从操作员准备步骤开始，冻结源声明的时间另计。FIRE 首次提交进入队列，同期另有工程作业占用 worker；沿相同幂等键取回原运行后核验成功，最后一次操作用时 154.12 秒。该数字只计最后一次调用。主动红利的 12 格另用原服务评价与原资金复盘函数从新账重算通过。

另经[现金流复盘入口](../../ops/backtest_service/review_order_cashflows.py)验签并重算两种定义。FIRE 新定义 26 格的现金勾稽最大残差为 1.05×10⁻⁹ 元，候选提款户全年实付 40,000 元；历史 FIRE66 的 26 格最大残差为 5.36×10⁻⁹ 元。AER 新定义 9 格的原逐日证券损益归因最大残差为 8.87×10⁻¹² 元，历史 R2 的 15 格为 2.99×10⁻¹¹ 元。

新定义复盘报告已按工程安装的 CAS 回读。FIRE 现金勾稽摘要为 `73e4ea8e0ce46e6911875cb7f6a167107f512804ae4acf6c34bc2f8b5160d259`，AER 归因为 `24164ebea1f0fd33927c0dd6265314fa1d4fe92de2ffa15b8f92cbf09012bae5`，主动红利原复盘为 `d464302cf1c0689c73123964da96cf9fc87d65e496895a91d6951b6d679cc67e`。历史 DCS02 的 768 表复核记录在旧样本同构建的工程 CAS，摘要为 `acea32412f94bfe4f2ea087f3713a41553560eec3965e167d0e572bbcb9c2cfb`。

服务、订单准入、原复盘、C889 与签名比较等 Python 回归分两组执行，分别通过 105 和 97 项，各跳过 1 项。另有一项旧 provider pool 测试使用本地测试目录作为资金池输出，当前版本和换回 `4d1baae67` 的原绑定模块均报 `pool output must be NAS UNC`。该项单独执行，未计入上述通过数。

### 趋势 R85 八个周期的完整复盘

同一工程安装 `rust-complete-research-a0014f38f398` 签发连续户和七个独立年度的 696 个账户格。原收集器按冻结计算身份读回全部账户，原复盘函数验证每个周期 9 个候选的净收益、回撤、夏普、配对比较、成交活动、趋势归因和压力结果。用原函数按配对交易日加权重算的 354 个候选、对照和情景组合，结果与旧签重算逐项相同。

TS85-09 与固定对手 TS82-05 在普通、成本、延迟三种情景共 48 个账户。各户的成交、现金、日净值、持仓、目标、决策、执行合同和公司行动共 384 张表逐列值相同，成交表保留 1,103 行。按原签行序核对，包括未成交及部分成交。八周期工程 CAS 汇总 SHA-256 为 `694a64147d193f11b7ea5d47c49bdc174a19e66ea5be4edd0278f08c0e9cd8cb`，其中可定位每个周期的原签、逐表对照以及年度交易日权重。

| 周期 | 账户格 | 工程运行 ID | 签名包 SHA-256 | 端到端秒数 |
| --- | ---: | --- | --- | ---: |
| continuous | 87 | `f8e11fb670ac4f87bca5b2d698b77485` | `7a0a390b9dacbf44748b445a3615faf1b3fa990d32edd498ce4f2dcdc0312c06` | 2461.21 |
| 2020 | 87 | `9d760ceabac54da3bf75019500af2896` | `8d15b01314d67c0d4f790d96fa98d3e24db0b5ddbf8624117b1dfb2aa5b557f9` | 409.10 |
| 2021 | 87 | `78a06c6fb0584dd592e348700640e750` | `ff43e955bbf570b4f3dbd84d81dc7a4b5987bda05684facc84ae5732e32a1b25` | 426.51 |
| 2022 | 87 | `8ee81599ca7b4150aab0f7e500598235` | `b9f126847aa57350846f30c325c1ed0d7d1d15ff2a2807c30c6b1400b231d84a` | 448.84 |
| 2023 | 87 | `59166e5af8284e2caa700ed93fcacd48` | `6e0569af327546254388b94afe40599eaafae3bf218739e2d2ce1c4af5fc206b` | 480.20 |
| 2024 | 87 | `5e458f90d55a4bf4a86086f7fdf0e80d` | `9798995de3264a3ad4d668be62455df5fd7fd81aaeb9717bce70be3345c0444b` | 478.47 |
| 2025 | 87 | `ad466954327343549265ab65f84cc9a5` | `2ee422873ce36c14c4a3933de63b08f5198e7bcebe4bf1b38821fbb7b64cfecb` | 472.87 |
| 2026 | 87 | `5783b5ed284d44abb1a18233951fdab2` | `9c6c1c17a89eaef84961675b7ef320549d51f5a056a39273dc3cf99ecdf50458` | 494.15 |
