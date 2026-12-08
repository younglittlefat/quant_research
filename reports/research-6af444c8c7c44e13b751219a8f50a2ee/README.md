# R94 沪深 A 股趋势研究

## 方案 B 与实盘 A+C

| 候选 | 累计净差 | C3 SE | 50 bps 未倒挂 | 延迟未倒挂 | 未通过或未取得证据的门槛 | 方案 B | family_mix | t43 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TS94-01 | 21.238% | 76.445% | True | True | continuous, annual, cost, delay, ordinary_excess, early | miss | False | False |
| TS94-02 | -0.672% | 14.972% | False | False | continuous, annual, cost, delay, cost_vs_direct, delay_vs_direct, ordinary_excess, early | miss | False | False |
| TS94-03 | 5.746% | 13.135% | True | True | continuous, annual, cost, delay, ordinary_excess, early | miss | False | False |
| TS94-04 | 0.167% | 16.036% | False | False | continuous, annual, cost, delay, cost_vs_direct, delay_vs_direct, ordinary_excess, early | miss | False | False |
| TS94-05 | -0.206% | 12.561% | True | True | continuous, annual, cost, delay, ordinary_excess, early | miss | False | False |

表中百分数仅用于展示。每项门槛使用未舍入原值。C3 使用 20 会话环形区块及 1,000 次重抽。直对的服务名以 -control 结尾，对应方案中的 01C 至 05C。Passive-liquidity-10/20 是各取流动性前 20 名、每 10/20 会话调仓的实账。

## 2020 起连续户

| 角色 | 普通 CAGR | 累计净收益 | 最大回撤 | 50 bps CAGR | +1 日 CAGR | 年双边换手倍数 | 成交笔数 | 正权重零请求席位 | 有请求未成交原因 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Passive-equal-10 | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.0 | 0 | 599421 | {"frozen_formation": 164} |
| Passive-equal-20 | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.0 | 0 | 299261 | {"frozen_formation": 89} |
| Passive-liquidity-10 | -7.978% | -43.793% | -51.776% | -8.685% | -7.736% | 5.53 | 995 | 2601 | {"frozen_formation": 184} |
| Passive-liquidity-20 | -6.842% | -38.804% | -49.731% | -7.249% | -6.092% | 3.985 | 714 | 1214 | {"frozen_formation": 71} |
| TS94-01 | -14.647% | -66.629% | -81.541% | -18.442% | -14.277% | 15.688 | 505 | 65 | {"frozen_formation": 8, "target_out_exit": 1} |
| TS94-01-control | -26.242% | -87.867% | -90.558% | -26.322% | -24.816% | 8.789 | 302 | 164 | {"frozen_formation": 9} |
| TS94-02 | -21.376% | -81.109% | -89.213% | -23.067% | -20.901% | 8.259 | 300 | 157 | {"frozen_formation": 9} |
| TS94-02-control | -20.978% | -80.436% | -90.520% | -21.394% | -20.604% | 7.72 | 283 | 171 | {"frozen_formation": 3} |
| TS94-03 | -26.811% | -88.501% | -91.972% | -29.477% | -25.322% | 21.817 | 501 | 34 | {"frozen_formation": 3, "target_out_exit": 1} |
| TS94-03-control | -33.772% | -94.247% | -95.904% | -37.543% | -32.919% | 29.016 | 700 | 144 | {"frozen_formation": 6, "target_out_exit": 1} |
| TS94-04 | -24.736% | -86.043% | -89.745% | -27.028% | -27.157% | 11.557 | 534 | 413 | {"frozen_formation": 33, "target_out_exit": 1} |
| TS94-04-control | -24.867% | -86.210% | -89.529% | -24.851% | -24.264% | 9.336 | 449 | 445 | {"frozen_formation": 27, "target_out_exit": 1} |
| TS94-05 | -17.389% | -73.385% | -86.169% | -17.869% | -17.487% | 7.999 | 373 | 202 | {"frozen_formation": 5} |
| TS94-05-control | -17.297% | -73.179% | -83.712% | -19.231% | -18.066% | 7.911 | 360 | 213 | {"frozen_formation": 4} |

## 独立年度户

| 角色 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | 会话加权年化 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Passive-equal-10 | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% |
| Passive-equal-20 | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% | 0.000% |
| Passive-liquidity-10 | 8.931% | -1.652% | -23.939% | -3.873% | -15.074% | 5.697% | -11.623% | -5.854% |
| Passive-liquidity-20 | 8.588% | -2.923% | -25.861% | -3.517% | -12.676% | 6.945% | -14.823% | -6.214% |
| TS94-01 | -5.482% | -39.248% | -45.888% | -38.296% | -40.255% | 2.775% | -42.404% | -29.665% |
| TS94-01-control | -68.085% | -22.248% | -39.585% | -40.171% | -49.298% | -0.028% | -51.266% | -38.518% |
| TS94-02 | -4.755% | 9.382% | -35.484% | -41.825% | -48.111% | -1.458% | -49.790% | -24.261% |
| TS94-02-control | -7.759% | 5.423% | -39.378% | -40.120% | -62.480% | -34.254% | -47.681% | -32.121% |
| TS94-03 | 16.271% | -23.107% | -55.584% | -30.560% | -42.240% | -7.758% | -13.697% | -22.444% |
| TS94-03-control | -11.000% | -31.290% | -67.544% | 34.282% | -38.860% | 40.338% | -37.044% | -15.620% |
| TS94-04 | -39.677% | -8.299% | -62.724% | -53.523% | -38.528% | -20.729% | -55.414% | -39.645% |
| TS94-04-control | -39.601% | -9.782% | -68.140% | -46.545% | -51.165% | -32.101% | -53.054% | -42.776% |
| TS94-05 | -3.862% | -4.458% | -32.460% | -47.008% | -50.107% | -33.829% | -25.362% | -28.160% |
| TS94-05-control | -7.695% | -9.279% | -38.108% | -47.008% | -46.872% | -31.175% | -28.954% | -29.855% |

## 2015–2019 独立户日历 CAGR

| 角色 | 调仓会话 | 本户 | 理论全池 | 资金全池 | 资金流动性前 20 |
| --- | --- | --- | --- | --- | --- |
| Passive-equal-10 | 10 | 0.000% | -0.010% | 0.000% | -14.752% |
| Passive-equal-20 | 20 | 0.000% | 0.278% | 0.000% | -12.394% |
| Passive-liquidity-10 | 10 | -14.752% | -0.010% | 0.000% | -14.752% |
| Passive-liquidity-20 | 20 | -12.394% | 0.278% | 0.000% | -12.394% |
| TS94-01 | 20 | -23.546% | 0.278% | 0.000% | -12.394% |
| TS94-01-control | 20 | -27.241% | 0.278% | 0.000% | -12.394% |
| TS94-02 | 20 | -27.588% | 0.278% | 0.000% | -12.394% |
| TS94-02-control | 20 | -19.620% | 0.278% | 0.000% | -12.394% |
| TS94-03 | 10 | -2.783% | -0.010% | 0.000% | -14.752% |
| TS94-03-control | 10 | -44.445% | -0.010% | 0.000% | -14.752% |
| TS94-04 | 10 | -19.042% | -0.010% | 0.000% | -14.752% |
| TS94-04-control | 10 | -24.480% | -0.010% | 0.000% | -14.752% |
| TS94-05 | 20 | -18.979% | 0.278% | 0.000% | -12.394% |
| TS94-05-control | 20 | -22.994% | 0.278% | 0.000% | -12.394% |

## 全段诊断

| 候选 | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | C9 | C10 | C5 累计 N 下界 | C6 深度 | 最大单股正利润份额 | 邻域补测数 | LOO | C2 剔除 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TS94-01 | flagged | flagged | flagged | flagged | unverified | observed | unobserved | observed | observed | observed | 311 | 0 | 8.436% | 0 | 未触发 | 未触发 |
| TS94-02 | observed | flagged | flagged | flagged | unverified | observed | unobserved | observed | observed | observed | 311 | 0 | 17.197% | 0 | 未触发 | 未触发 |
| TS94-03 | observed | flagged | flagged | flagged | unverified | observed | unobserved | flagged | observed | observed | 311 | 0 | 8.335% | 0 | 未触发 | 未触发 |
| TS94-04 | flagged | flagged | flagged | flagged | unverified | observed | unobserved | observed | observed | observed | 311 | 0 | 11.715% | 0 | 未触发 | 未触发 |
| TS94-05 | flagged | flagged | flagged | flagged | unverified | observed | unobserved | observed | observed | observed | 311 | 0 | 11.966% | 0 | 未触发 | 未触发 |

2024 独立户前 42 会话的五候选原世界、U6 与 U7 账表摘要逐户一致。378 份公司行动账表共有 15 笔正零碎股余数，按账表所存浮点值精确求和为 6.33959000000003669583747978322207927703857421875 股。

## 服务回执与中央结案

中央任务 `research-6af444c8c7c44e13b751219a8f50a2ee`，默认服务 `four-lane-rust-3597cc297b69`。每行 42 个实账，各以 10 万元空仓起账。

| cohort | 运行 ID | trial | 定义 SHA-256 | 归档 SHA-256 | 零碎股笔数 |
| --- | --- | --- | --- | --- | --- |
| cash_start_2020 | 95bc16632ace4810949a4cd688483fcd | R94-cash_start_2020 | 5925bfe57dfc91aa4d9a3674379ca98ed1fb46602603f52b05b8f0e1e31889a7 | 36ac6b4219ac29f411d159d96bf35da8f43152957288e630a577923113f13632 | 0 |
| cash_start_2021 | e86a2ab4f68d4757823e260545f3be63 | R94-cash_start_2021 | 7145fc347ac5342720ce32d2c764bf44cffd978f074e372b89a9006f1dde48a7 | 81a12015cb3cfac7e42ca0f8e50ca86bd97c0b74d189dc14379ad6bdecb7f00e | 1 |
| cash_start_2022 | c0b794bc0d3d4fb69b1dec0b6adbd0d0 | R94-cash_start_2022 | b1de27cea6494e38befdce2c0cdfdddb85129375613323fa977015ecdedcfb20 | 12d358611f2578b0a3d5f591c309ce51abd54c21e5d5d292563125b1aa7eb985 | 0 |
| cash_start_2023 | e2526b5b7b474fedb88df7524c33ff76 | R94-cash_start_2023 | 62a12e3487cee168ed6b819f1537ab0b64c8c693f361d4b015f896865603f404 | 0952e54e4b806bfc50b30776c8045c7e797b01002515ee0e2d7ca95a954924d2 | 0 |
| cash_start_2024 | 95a54cb774374f68a2e6c6a715d85f2e | R94-cash_start_2024 | 32609b41716a842889202d008bec9934a4d6b603f30e179f5c20cfc4d39d4bed | f75a2590addb1ccae465693cde62a939bb7e5bbecb491ca915ff2a384a3ae9e5 | 1 |
| cash_start_2025 | 827effa0909f489d923d73291607a900 | R94-cash_start_2025 | 881e401da9bac729422211f3d4c3707287bbd7f4484cc8ee336d6fd1a24e2340 | e5fea6849a4b76f966ea175ab15a3e529d8d33433b2fa98fef12af45c727af07 | 0 |
| cash_start_2026 | 5c0393d4f0494d10933a69e0ba046285 | R94-cash_start_2026 | e7aca1bb6c754ecf25e399f37c65f9c362ff18e37f90ec32c1a298b772418474 | 7e19acefc6a85643c7e9b3bc9deb3b7f26284249dc4b9a1cadf766e32137e37b | 0 |
| continuous_2020 | 2ff33c06d8754484bd63333d28a476ea | R94-continuous_2020 | 0a8b1be3fc873bee6b3e4116390474676e2c3c59e46500ce4dc0349cdaa1980b | 56fc195615f461cd404ba3618ba6409e5011ff6a292f485cc5cb21ee4d61bc49 | 12 |
| early_2015_2019 | 8fa2ccdf412a405bbd49c1ab2c854900 | R94-early_2015_2019 | c1e0ce9e01084f54ee872911e94c8d552387395ad48eda10eec06b218526d4cd | 2cc49cb2be33304dfdce6c84345ab21454d2a58217936302e7d43e294db1fa1b | 1 |

中央结案状态和最终墙钟见[结案回执](closeout.json)，逐项账表、补测及精确数值见[机器汇总](summary.json)。[实盘逐格比较](scorecard.json) · [补测及实盘判定](gate2-handoff.md)。
