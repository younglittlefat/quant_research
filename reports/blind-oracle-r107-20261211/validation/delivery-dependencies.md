# R107 O3 交付与源码依赖

## 补正版与原版身份

| 产物 | 原版 SHA-256 / 字节 | 补正版 SHA-256 / 字节 |
|---|---|---|
| `continuous-review.json` | `e67dd96aedeffc4a63e28aa579371b7987a6e251f80bd6220b916b173b9d89c8` / 1,562,195 | `continuous-review-v2.json`: `2e1133f80d423cd190e2e327dd30294c96a3ac17071f512dc340b6d1b1b910ac` / 1,624,147 |
| `website-projection.json` | `f46b4e314f37aeef27c5873766f479a4608a1ac7b20cb2910d986a014007868b` / 1,627,007 | `website-projection-v2.json`: `6669dba83e4dff158e61f9676fdfd1f17c4b86af068cdb2cfddc3abfa70e4d0e` / 1,670,864 |

原版 JSON 保留原字节。当前 `website-projection-ref.json` 指向补正版；原版内容仍由上表 SHA 和本地原文件定位。

补正版把 C5 标为可核累计搜索下界 655：A/B 已核计数 650，加 C 的五个 V1 候选 corr-050/060/070/080/090，不含父策略和研究 Base。九个连续运行的 84 个账户和 984 张表只作独立回读记录；其他连续或迁移历史查询未聚合，不声称最终完整计数。

## Root 最终回读

`root-final-readback.json` 的 SHA-256 为 `034310d86de9524cd4124792359b05eebe81c7e64fc62cb099a5c582855dbea4`，字节数 122,900。Root 已逐个验证 9 个原连续运行、84 个账户、984 张表；候选、父和 Base 的普通、cost、delay 四指标与原投影逐项一致。本次修订沿用此回执，没有重读账户表。

## 源码与运行依赖

| 工具 | 用途 | 输入路径参数 | 主要仓库依赖 |
|---|---|---|---|
| `review_a_accounts.py` | R107-A 已完成账户核验与复盘 | `--root`、`--campaign-dir`、`--target-distinctness`、`--output-dir`、`--scratch-dir` | `ops.backtest_service`、`quant_research.core`、`quant_research.continuity`、`quant_research_backtest_service`、`quant_research_blind_oracle` |
| `review_b_accounts.py` | R107-B 已完成账户核验与复盘 | `--root`、`--campaign-dir`、`--report-root`、`--scratch-dir`、`--before-closeout` | `review_a_accounts.py`、`ops.backtest_service`、`quant_research.core`、`quant_research_backtest_service`、`quant_research_blind_oracle` |
| `prepare_r107_c_continuous.py` | 从冻结 O2 目标形成 C 连续输入 | `--root`、`--scratch-dir`、`--market-input-dir` | 冻结 O2 `schema.py` 与 `adapters/market.py`、仓库 `quant_research_blind_oracle.adapters.aer_etf`、`quant_research_signals`、`ops.backtest_service` |
| `review_r107_continuous.py` | 连续账表复核、投影生成及已有 JSON 的只读版本修订 | `--root`、`--scratch-dir`、`--report-dir`；已有 JSON 修订使用 `--amend-existing` | 上述 A 复核辅助函数、`ops.backtest_service`、`quant_research.core`、`quant_research.continuity`、`quant_research_backtest_service`、`quant_research_blind_oracle` |

四个入口默认从自身文件位置推导仓库根，在导入仓库模块前把仓库根和 `src` 加入 Python 模块路径，也接受 `--root`。A 的目标差异输入默认使用随交付保存的 `validation/small-inputs/target-distinctness.json`；A/B 的批次输入目录可显式传入，B 的前次 closeout 快照随交付保存并可用 `--before-closeout` 覆盖。C 准备工具把输出 scratch 与既有行情输入目录分开，默认从 `validation/small-inputs/continuous-accounts/shared` 读取行情，并在提交前逐文件核对 `frozen-o2-manifest.json`。

冻结 O2 manifest 覆盖 10 个文件，包括候选策略输入、两份交接、目标引用及冻结市场/信号模块。冻结目录中的 `ops/blind_oracle/r107_allocation_targets.py` 保留原 SHA；它不是本轮运行入口。C 准备器从冻结目录动态载入 manifest 指定的 `schema.py` 与 `adapters/market.py`，AERETF 适配器取自当前仓库源码。

运行环境为仓库 `src` 与仓库根加入 `PYTHONPATH` 的 backtesting Python 环境，依赖 NumPy、pandas、PyArrow，以及本机登记的 backtest daily release、中央 MySQL/NAS CAS。服务凭据沿既有 release 配置读取；交付不包含凭据。只运行 `review_r107_continuous.py --amend-existing` 时，脚本从已有 review/projection JSON 生成补正版并验证 CAS 读回，不读取账户表。

现有账户结果表仍以 `verified-run-receipts.json`、逐账户回执及其 CAS SHA/bytes 为准。Root 最终回读 JSON 随本交付保存。

## 回归路径

从仓库根查看入口参数：

```powershell
$env:PYTHONPATH = "$(Resolve-Path .);$(Resolve-Path src)"
& D:/miniconda3/envs/backtesting/python.exe -B tools/research/blind-oracle-r107-20261211/review_a_accounts.py --help
& D:/miniconda3/envs/backtesting/python.exe -B tools/research/blind-oracle-r107-20261211/review_b_accounts.py --help
& D:/miniconda3/envs/backtesting/python.exe -B tools/research/blind-oracle-r107-20261211/prepare_r107_c_continuous.py --help
& D:/miniconda3/envs/backtesting/python.exe -B tools/research/blind-oracle-r107-20261211/review_r107_continuous.py --help
```

本次接受记录：四入口 `--help` 均成功；四个 Python 文件语法编译成功；冻结 O2 manifest 的 10 个 SHA/bytes 全部匹配；补正版含九名候选各自的 C1–C10 摘要及限制。

Root 当前展示引用另见 [root-delivery-acceptance.json](root-delivery-acceptance.json)，上表保留子代理 v2 原件身份。源码入口已集成 Git；冻结 O2、小输入和完整日志从上述 NAS 包恢复，恢复目录不是完整仓库，运行恢复后的工具时通过 `--root D:/git/quant-research` 取得公共依赖并按表中参数指定恢复输入。旧路径只作原件身份，不依赖待清理工作树。
