# R107-C O2 allocation 交付记录

本页是 `r107-o2-allocation-design-20261211` 的小型交付索引。研究范围为
`contaminated_retest`，形成源头为 2018-01-02，V1 账户窗口至 2024-12-31；
所有收益均为描述性结果，不能作为独立样本外确认或实盘资格。V1 以普通情景
候选净 CAGR 降序排名，平局依次按冻结 definition SHA、candidate ID；先锁定
前三名，再读取 Early/Recent。连续 2020 账户由 O3 负责，O2 没有创建或读取
连续结果。

## 1. V1 候选、父与 Base

初始资金为 CNY 50,000，年化为
`(ending_NAV / 50000) ** (252 / observed_sessions) - 1`。`parent` 是精确
`2a089478`，`Base` 是不变的 `broad_liquid_20`。V1 每个候选有
candidate、parent（service `neighbor` role）、Base 三类账户，各含 normal、
2x-cost、+1-session-delay；5 个回执共 45 格。

| V1 排名/角色 | ID | 普通净 CAGR | 期末 NAV | 最大回撤 | 目标毛敞口 | 实际敞口 | 现金均值 |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 candidate | `corr-090` | 17.789% | 150,784.99 | -27.597% | 99.41% | 99.01% | 0.98% |
| 2 candidate | `corr-080` | 13.231% | 115,559.08 | -25.355% | 98.82% | 98.27% | 1.71% |
| 3 candidate | `corr-060` | 12.743% | 112,241.83 | -29.718% | 94.41% | 94.07% | 5.91% |
| 4 candidate | `corr-070` | 12.620% | 111,417.67 | -28.317% | 97.35% | 96.92% | 3.06% |
| 5 candidate | `corr-050` | 12.491% | 110,561.95 | -26.284% | 91.76% | 91.43% | 8.55% |
| parent | `2a089478` | 17.963% | 152,292.68 | -27.464% | 99.41% | 98.99% | 1.00% |
| Base | `broad_liquid_20` | 3.743% | 64,056.42 | -30.118% | 94.92% | 91.10% | 8.89% |

候选 normal / 2x-cost / +1-session-delay CAGR 及相对精确 parent 的 CAGR 差：

| 候选 | normal | 2x-cost | +1-session-delay | normal 相对 parent |
|---|---:|---:|---:|---:|
| `corr-090` | 17.789% | 16.449% | 14.832% | -0.174 pp |
| `corr-080` | 13.231% | 11.686% | 11.448% | -4.732 pp |
| `corr-060` | 12.743% | 11.220% | 9.902% | -5.220 pp |
| `corr-070` | 12.620% | 11.089% | 10.068% | -5.343 pp |
| `corr-050` | 12.491% | 11.002% | 8.349% | -5.472 pp |

五个候选均低于 exact parent；前三是冻结规则规定的 top-three lock，不是改善
资格。由于未加入 exposure-matched control，收益差同时包含分配、残余现金和
实际敞口差异，不能单独归因于 correlation。

锁定候选为 `corr-090`、`corr-080`、`corr-060`。锁定发生在任何 Early、Recent
或 continuous 结果读取之前。

## 2. 锁定候选的 Early / Recent

Follow-up 仅对前三候选运行 normal，仍各含 candidate、exact parent、Base 三格；
6 个回执共 18 格。下表为候选账户；括号中的 CAGR 差是相对同窗口 exact parent。

| 窗口 | 候选 | 净 CAGR（vs parent） | 最大回撤 | 目标毛敞口 | 实际敞口 | 现金均值 | Turnover | 佣金 CNY |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Early | `corr-090` | 16.890% (-3.195 pp) | -18.473% | 97.27% | 96.72% | 3.27% | 73.538 | 2,558.80 |
| Early | `corr-080` | 11.765% (-8.319 pp) | -21.172% | 97.27% | 96.74% | 3.25% | 81.481 | 2,610.37 |
| Early | `corr-060` | 13.572% (-6.512 pp) | -25.822% | 95.22% | 94.79% | 5.20% | 86.546 | 2,847.56 |
| Recent | `corr-090` | 14.709% (-5.210 pp) | -19.195% | 97.86% | 95.20% | 4.79% | 54.461 | 1,787.12 |
| Recent | `corr-080` | 13.538% (-6.380 pp) | -19.810% | 97.86% | 95.09% | 4.90% | 52.446 | 1,723.44 |
| Recent | `corr-060` | 5.672% (-14.246 pp) | -20.050% | 91.43% | 88.88% | 11.10% | 50.517 | 1,522.82 |

Early/Recent 均为已暴露历史上的 contaminated retest，不能改变 V1 锁定。三名
候选在两个窗口均低于同窗 parent；没有创建 continuous-2020 plan 或结果。

## 3. 失败、验证与计时

- V1：5/5 Rust receipts、45/45 account cells，`verify --tables` 全部成功，
  `formation_authenticated=true`，失败 0。
- Early/Recent：6/6 Rust receipts、18/18 account cells，`verify --tables` 全部
  成功，`formation_authenticated=true`，失败 0。
- Root 独立复核：11 runs、63 account cells、693 个表引用，报告指标 0 差异；
  O2 本地最终交叉核验同样为 0 failure。
- Rust build：
  `3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039`。
- V1 形成/登记秒数：`corr-060` 4.044/2.105，`corr-070` 3.060/2.105，
  `corr-080` 3.044/2.126，`corr-090` 3.071/2.094；`corr-050` 的冻结记录
  没有保留形成/登记计时，按 unknown 记录，不能填零。
- Early：`corr-090` 1.363/0.353，`corr-080` 0.706/0.333，`corr-060` 0.665/0.319。
- Recent：`corr-090` 1.107/0.231，`corr-080` 0.564/0.257，`corr-060` 0.576/0.250。

## 4. 文件、来源与恢复

本地账户证据根为
[`D:/quant-engineering/blind-oracle-r107-20261211/o2/account-stage`](D:/quant-engineering/blind-oracle-r107-20261211/o2/account-stage)。
其中包含以下完整交付组：

- V1：`v1-plans-frozen.json`、`v1-submissions.json`、`v1-verification.json`、
  `v1-economic-review.json`、`v1-economic-review.md`、`v1-shortlist-lock.json`，
  以及五个候选目录的 `registration.json`、`verified-receipt.json`、形成/策略/行情输入。
- Early/Recent：`early-recent-plans-frozen.json`、`early-recent-submissions.json`、
  `early-recent-verification.json`、`early-recent-economic-review.json`，以及六个
  follow-up 目录的 registration/receipt/形成/策略/行情输入。
- 原始 handoff：[`locked-candidate-handoff.json`](D:/quant-engineering/blind-oracle-r107-20261211/o2/o2-handoff/locked-candidate-handoff.json)、
  [`locked-candidate-handoff.md`](D:/quant-engineering/blind-oracle-r107-20261211/o2/o2-handoff/locked-candidate-handoff.md)、
  [`locked-candidate-handoff-amendment.json`](D:/quant-engineering/blind-oracle-r107-20261211/o2/o2-handoff/locked-candidate-handoff-amendment.json)。原 handoff SHA 为
  `d08428d5b740356102c1b62acaffea6f60f36cb7942b22473376f671cf3f2e78`；amendment SHA 为
  `fa7bb027053f381698d832a122eb77f319b8a558dccf66e0a341c88eb32af96c`。
- Amendment 明确 V1 controls：parent target
  `820c3e94e8f342e0031276eba4c588a72034d46cca47a2d23ccaebe8ed72eacd`，Base target
  `4b67dc8a3b2b3f66dcd3b0ae5dd2abc462fde0f72f396f0f8008f4d1838dc987`。
- 实际消费的 formation、服务、验证与复核来源包括
  `ops/blind_oracle/aer_orders.py`、`ops/blind_oracle/r107_allocation_targets.py`、
  `ops/backtest_service/{admit_research_orders.py,formed_research_orders.py,service_client.py,verify.py}`，
  以及 Root integration freeze 中列出的 AER、market、signal、测试源文件。
- 可复用复核/归档入口：
  [`ops/blind_oracle/r107_o2_account_review.py`](../../../ops/blind_oracle/r107_o2_account_review.py)。

Root 已归档的账户 readback 引用为 CAS
`61a341038716a203822f80ddec4c83874c4deb77f1d670b4971279370c52a7b6`
（32,793 bytes），主树引用为 `allocation/root-account-readback-ref.json`。
O2 元数据、原始 handoff/amendment、计划/锁定/经济复盘、实际消费 source/script
另由以下最终归档回执覆盖：
[`D:/quant-engineering/blind-oracle-r107-20261211/o2/o2-evidence-archive-receipt-v6.json`](D:/quant-engineering/blind-oracle-r107-20261211/o2/o2-evidence-archive-receipt-v6.json)。该归档包含 109 个文件，
bundle SHA 和逐文件 readback 结果以该回执为准；逐文件清单见
[`artifact_bundle.json`](D:/quant-engineering/blind-oracle-r107-20261211/o2/o2-evidence-archive-v6/artifact_bundle.json)，
恢复树为
[`D:/quant-engineering/blind-oracle-r107-20261211/o2/o2-evidence-readback-v6`](D:/quant-engineering/blind-oracle-r107-20261211/o2/o2-evidence-readback-v6)。

恢复/复核命令（PowerShell，从 repo root）：

```powershell
$env:PYTHONPATH = "$(Resolve-Path 'src');$(Resolve-Path '.')"
$env:BT_ARCHIVE_ROOT = '\\FNOS\quant\backtesting_archive\quant_research\research\four-lane-rust'
$py = 'D:/miniconda3/envs/backtesting/python.exe'

& $py -s -B ops/blind_oracle/r107_o2_account_review.py audit `
  --evidence-root 'D:/quant-engineering/blind-oracle-r107-20261211/o2/account-stage' `
  --protocol-root 'reports/blind-oracle-r107-20261211/allocation'
```

从既有归档恢复到新目录，使用原 bundle SHA 和它实际登记的 CAS 根；不依赖原
O2 工作树或本地账户证据目录。恢复包的交接目录名为 `handoff`，复核时显式传入：

```powershell
& $py -s -B -c "from quant_research.adapters.central import CentralStore; s=CentralStore(prefix='qr_', archive_root=r'\\FNOS\quant\backtesting_archive\quant_research\research\four-lane-rust'); print(s.restore_tree('1d9f63c8f973d325a55ebf7b05ed505198665462f919eb1f2f0bc3e9931b2419', r'D:/quant-engineering/r107-o2-restored'))"
& $py -s -B ops/blind_oracle/r107_o2_account_review.py audit `
  --evidence-root 'D:/quant-engineering/r107-o2-restored/account-stage' `
  --protocol-root 'D:/quant-engineering/r107-o2-restored/protocol/allocation' `
  --handoff-root 'D:/quant-engineering/r107-o2-restored/handoff'
```

该只读复核继续通过原回执引用读取 NAS 上的实际账表，需原归档可达。它不重新
签发服务回执；Root 已另外逐运行用实际服务 `verify --tables` 核验。

`archive` 是从现有本地证据创建新归档的命令，不能代替上述恢复。它要求当前
源码与收益前冻结的 19 文件一致，防止把后改代码当成实际消费源码。确需重新
归档时，指定新的、尚不存在的 D 盘 source/readback/receipt 路径：

```powershell
& $py -s -B ops/blind_oracle/r107_o2_account_review.py archive `
  --evidence-root 'D:/quant-engineering/blind-oracle-r107-20261211/o2/account-stage' `
  --protocol-root 'reports/blind-oracle-r107-20261211/allocation' `
  --repo-root (Resolve-Path '.') `
  --archive-source 'D:/quant-engineering/blind-oracle-r107-20261211/o2/o2-evidence-archive-v7' `
  --readback 'D:/quant-engineering/blind-oracle-r107-20261211/o2/o2-evidence-readback-v7' `
  --receipt 'D:/quant-engineering/blind-oracle-r107-20261211/o2/o2-evidence-archive-receipt-v7.json' `
  --archive-root $env:BT_ARCHIVE_ROOT
```

该命令只验证、冻结和读回已有证据，不提交服务作业、不创建连续账户。
