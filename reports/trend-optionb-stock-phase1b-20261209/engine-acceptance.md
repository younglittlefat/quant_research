# 阶段 8b｜沪深 A 股个股趋势订单引擎验收

2026-12-09，工程环境 `engineering`，源码基线 `476a2056e`，已发布默认版本 **`four-lane-rust-515b0d93b58e`**。实际可执行文件 SHA-256 为 `515b0d93b58e22d68ea6139d54601738d2e0f41b33227b44b0d5c972da7f98b2`。工作树含本次未提交修改。验收使用 10 万元空仓起账、盘前数量时钟 `PreOpenV2`，覆盖普通、50 bps 滑点、延迟一个会话三种情景。

## 撮合与资金

| 反例 | 观察到的订单或账表 |
|---|---|
| F1 开盘封板与滑点 | 同一日，涨停开盘的 A 卖成、C 拒买，跌停开盘的 B 拒卖且保留持仓、D 买成。E 的开盘价在带内，滑点后的买价越过上限，订单记录 `slippage_stock_price_limit`。F 缺限价而拒撮，G 有免限证据并成交。 |
| F2 匿名缩量 | 三只股票盘前分别请求 3,400、3,200、3,188 股。按实收现金统一缩量后成交 2,900、2,800、2,812 股，剩余 50.96 元。第三只是科创板。双射改名并反转市场列后，订单、目标、逐股持仓、资金账和净值逐行 exact。 |
| F3 买不起留空 | 4 席各 25,000 元。入选的 300 元普通股请求和成交均为 0，第五名未产生订单。其他股票按实际开盘成交，收盘现金 14,404.80 元。 |
| F4 税费与企业行动 | 在三处费率边界逐笔复算买卖费用。股息在 2024-02-06 除息确认应收 1,170 元、02-08 到账，送转股在 02-09 可用后才卖出。另一持仓退市后估值为零，保留数量和受影响问题行。 |

股票买单按元数据取合法单位。普通与创业板最小 100 股、步长 100 股，科创板最小 200 股、步长 1 股、每单最高 50,000 股。无法卖出的持仓继续占席。缩量同时考虑滑点、最小佣金、容量、可用现金和合法手数，尾款留在现金账。

佣金模型为成交额的 0.1%，每笔最低 5 元。2015-08-01 前沪市按成交股票面值的 0.3‰、深市按成交额的 0.0255‰ 双边计过户费。早期沪股须从输入取得面值。2015-08-01 起两市按成交额的 0.02‰、2022-04-29 起按 0.01‰。卖方印花税在 2023-08-28 从成交额的 1‰ 降至 0.5‰。压力格只将单边滑点从 25 bps 提至 50 bps，费率和最低佣金沿用普通格。[2015 年过户费调整](https://politics.people.com.cn/n/2015/0710/c70731-27282093.html) · [2022 年过户费调整](https://jrj.sh.gov.cn/SCDT197/20220429/f715759a877b4158812eb6df70ccb49e.html) · [2023 年印花税调整](https://jiangsu.chinatax.gov.cn/art/2023/8/28/art_8349_432258.html)

## F5 / P11

固定 5,000 证券 × 250 会话，5 角色各配 3 情景，共 15 户。每次运行生成的市场内容相同，ZIP 为 22,619,607 字节，SHA-256 为 `a657197e01267968631d348602d7974e270b67ec8700d409788676f24348e5a4`。每 64 证券一片，共 79 片。下表按 Rust test profile 的同输入实测。解码列含 15 户绑定，回放列含 Parquet 编码，审计列含读回和独立核账。工作集是整个测试进程的 Windows 峰值。

| 回放 / 审计线程 | 共享市场读取、解码 | 解码及绑定 | 形成订单 | 回放 | 独立核账 | 峰值工作集 |
|---|---:|---:|---:|---:|---:|---:|
| 1 / 1 | 1 | 1.579 s | 0.100 s | 0.683 s | 0.378 s | 169.5 MiB |
| 4 / 4 | 1 | 1.579 s | 0.102 s | 0.244 s | 0.127 s | 179.5 MiB |

15 × 8 张 Parquet 的摘要、字节数与 DataFrame 逐行 exact。对首户八张表分别截去一个字节均被拒收，移除一条冻结订单或清空形成目标亦被拒收。源和执行包均按 SHA-256、字节数核验。形成批和 worker 各自解码一次，worker 内回放与审计共用只读市场。基准对应合成价格、每角色四席和稀疏调仓日历，未据此推算真实 9 窗整轮耗时。

## 8a 数据与运行时

从 8a 恢复件重算整包 SHA-256 `31eec60b943679d78885b586663f9b3961255f23be75b781486450ad7b5591ef`，大小 1,469,815,454 字节。核对 5,483 个实体、3,143 个会话、41,459 行实施分红记录及 2026 年 12 月行情分片的原始字节。以 2026-12-01 至 12-07 五个会话和三席工程流动性算子实际生成执行包，3 列、1 片、1,278 字节，SHA-256 为 `d3f9a728abb146b144538b36c7c65f4412f87fabba783323315536d920a089f1`。这一步只检验适配器，未对真实源回放收益。

股票源适配先读完整形成日截面，再将实际目标证券、行动及退市记录写入唯一执行分片包。有限价、具备 `ipo_first_five` 或 `winddown_first` 证据的无限价、缺失限价分别编码，保留供应商原始上下限。停牌未知会话拒撮，可核实的全日停牌支持持仓估值。公司行动按当时可用的实施版本、登记、除权、到账与解锁日处理，已知处置缺口跟随持仓留下问题行。

公共接口 `prepare_batch` 冻结每个 cohort 的角色、程序和全池目标，服务从原包重新形成并核对。独立合成冻结包的 U6/U7、物理截断、逐日目标核对以及被改目标拒收均通过测试。 `fund_batch` 复用按会话数长窗优先派发、并行形成、跨回执被动绑定、O4 已验表读取。O1 通过现有 `dynamic_round_delivery.collect` 对已登记研究批交付。本次工程验证无中央研究任务，也未调用中央研究交付。

## 默认服务与历史回读

通过 `cargo.cmd build --release --offline --locked` 构建、`activate.ps1` 切换。两个工程作业在新默认实例完成，均通过形成认证、独立核账、归档和带表读回。首笔有候选、控制及被动三个角色，三种情景各一户。第二笔的被动三户从第一笔已完成作业验证取回，核对 24 个原账户表引用，合并评价仍有 9 户。

| 作业 | 运行 ID | 实算账户 / 原账户表 | 归档 SHA-256 |
|---|---|---:|---|
| 股票首算 | `8ba5e89f33874432a48afc300a2ad5ca` | 9 / 72 | `277117c2393419a19f134d015a6fe76db7af966389714c4dc2a7d5b89585673b` |
| 股票被动复用 | `33f8b0be1cce46198a21563606add7fa` | 6 / 48 | `4acd7d954a3363c64a69919856a1c2025f1166eb93b49b9572af17d3d4b66ec1` |

两个股票作业的试验定义摘要依次为 `5bd4e72ac487b9fbeeb8c7a20f0822e110a963fa039fb3f5f03a17910c5e834e`、`f2398792ebf9b80d773d6cb912e2e30975fe95e607f3527b38d19945cace0ce2`。复用账户集 SHA-256 为 `5843bfb4feb17b32b84c5ab632493a062c845f40c2baaa8514e528341505b6b0`。

默认客户端 `client.ps1 verify … --tables` 读回旧回执如下。两笔共 72/72 户、576 张核心账户表全部通过。完整回执另含形成证据的 Parquet 引用，分别共返回 1,512 和 840 个表引用。

| 原运行 ID | 原构建前缀 | 账户 / 核心表 | 原归档 SHA-256 |
|---|---|---:|---|
| `277db0c9457b41978be2d57610432d58` | `ac22bd1077c0` | 42 / 336 | `c02fc4f7184b259aa7d06b49fb561125cbc70889c5f6da3368732687a3950800` |
| `09ee848211ae4ace8679e036676a8e79` | `6ddfae14de14` | 30 / 240 | `e4b8a87dad41cee5b58bac23240eb35528c2d5c06c208b3372ee8df26e6bb6f6` |

全量门禁命令为 `powershell -ExecutionPolicy Bypass -File ops/verify_gate.ps1 -Full`。发布激活验收通过文档和金融模块清单检查，门禁登记的 Python 工程套件 153 项通过，Rust 单测及集成测试 514 项通过。初次失败暴露了退市持仓问题行的旧拒绝分支、旧 ETF 独立测试驱动的模块依赖，以及门禁套件清单断言。均已修复。中间工程构建 `e62ec106be61` 保留回执读回能力。最终构建另验原始开盘略越界时的反向单、滑点后价格带，以及独立反求可负担缩量比例。

运行环境为本工作树的 `src` 和 `D:/miniconda3/envs/backtesting/python.exe`，`PYTHONHASHSEED=0`。临时文件和原始计量留在 `D:/cleanup/optionb-stock-engine-20261209/`，其 `MAPPING.md` 记录位置与用途。生产工程作业证据由原服务归档。真实早期沪股需要额外冻结的面值输入，R94 候选定义、九窗收益和实盘资格均属后续阶段。

最终交接复跑用时 113.76 秒，153 项 Python 和 514 项 Rust 全部通过。O1 离线工程夹具从形成认证后的原计划构建 9 个账户、6 组同情景比较和 8 个必需表名。F4 的 C9 逐日归因另外核实应收分红 1,170 元与按出售确认的股息税 234 元。

## 改动入口

- Rust 市场解码、账户、独立核账及固化形成见 [紧凑市场](../../rust/backtest-service/src/stock_shared_market.rs)、[股票账户](../../rust/backtest-service/src/stock_cash_account.rs)、[独立核账](../../rust/backtest-service/src/stock_cash_ledger_audit.rs)、[形成合同](../../rust/backtest-service/src/stock_order_formation.rs)。
- 服务路由、受保护准入及证据发布见 [worker](../../rust/backtest-service/src/worker_orders.rs)、[订单准入](../../rust/backtest-service/src/orders_admission.rs)、[原生封存](../../rust/backtest-service/src/native_sealing.rs)。
- Python 桥接、全池形成、市场包、中央账表校验见 [批运行](../../ops/backtest_service/dynamic_stock_orders.py)、[股票运行时](../../src/quant_research_signal_runtime/dynamic_stock_round.py)、[共享写包](../../src/quant_research_signal_runtime/dynamic_stock_execution.py)、[交付核验](../../src/quant_research/continuity/formed_service_delivery.py)。
- 工程复现见 [F1–F5/P11](../../tests/engineering/test_dynamic_stock_engine.py) 和 [全量门禁](../../ops/verify_gate.ps1)。
- 其余胶合改动包括 Rust 的 `main.rs`、`plan.rs`、`worker.rs`、`worker_runners.rs` 与旧股票投影初始化 `stock_cash_market.rs`。Python 侧同步更新 `admit_research_orders.py`、`formed_research_orders.py`、`dynamic_etf_round.py` 的被动复用与共用评价、`dynamic_round_delivery.py` 的 O1 角色映射、服务 `protocol.py`、`trend_order_contract.py` 和 `test_verify_gate.py`。
