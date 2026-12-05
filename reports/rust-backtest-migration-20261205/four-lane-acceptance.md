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
