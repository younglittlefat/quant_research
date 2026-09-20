# 511010国债ETF期初买持（原容量合同）：百万元完整对照复盘

策略身份：`511010_initial_buy_hold`。references阶段规定26个独立起账cohort×6情景；已完成并经济复盘96格，未完成60格。

期初用允许的资金尽量一次买入511010国债ETF，整手与费用剩余留现金，分红现金不再投资；提款情景另保留原8%现金准备并按需卖出。继续遵守原1%ADV20，初日不能全额成交的格子仍失败。 本账户2019-01-02至2025-12-31共1699交易日，独立100万元空仓起账；正常情景。

所有cohort均100万元空仓重起，重叠窗口不增加独立统计样本数。正常/费用/延迟不提款；另三个提款情景保留初始8%现金准备、首年4万元并每年递增2%。

## 主要经济结论

以下主比较使用2019-01-02至2025-12-31共同筛选窗口，其余所有窗口及情景逐格列于表中。

累计净收益21.67%、年化收益2.95%。实际持仓损益贡献：511010.SH +216,738元。贡献是账面分解，不能单独证明因果超额收益。相对每日Base：年化收益差-7.56个百分点、波动增-4.47个百分点、回撤幅度增-1.11个百分点。 相对国债买持：年化收益差+0.00个百分点、波动增+0.00个百分点、回撤幅度增+0.00个百分点。

年化波动2.03%，最大回撤-4.89%，Sharpe 1.446。最差账户年度切片2025累计0.69%；年度切片没有重新起账，不增加独立样本数。

账户成本合计990.97元，其中交易费用990.97元、股息追税0.00元；实际成交1笔，平均仓位99.23%、现金0.77%。相对每日Base，账户总成本差-32,152.63元（交易费差-23,894.30元、股息追税差-8,258.33元），成交笔数差-3230笔。交易费用和股息追税按实际发生从账户扣减。该费用差不是完整的超额收益因果分解，持仓和后续成交路径也会改变。期末账户1,216,738.23元，含累计提款财富1,216,738.23元；提款0.00元、未满足0.00元、储备不足0日、被迫卖出0次。提款情景沿用初始8%储备、首年4万元并每年加2%。

全矩阵最大回撤出现在2019-07-01__2024-06-28/双倍费用，为-4.91%，同期年化收益3.26%。这不是将不同起点账户拼接成一条收益。

最高累计账户成本出现在extended_full_to_T/提款及双倍费用：交易费2,437.08元、股息追税0.00元，合计2,437.08元。窗口长短不同，不能仅以累计费用高低判断策略优劣。

相对自身同cohort正常情景，最弱压力结果为2024-01-02__2024-12-31/提款及双倍费用，年化差-0.57个百分点。压力会改变后续持仓路径，不能将差值全解释成纯费用或纯延迟贡献。

提款账户中，最多未满足提款0.00元；储备不足日数范围0—22，被迫卖出次数范围1—24。逐格实际提款、现金比例、贡献和税费拆分均在对应机器复盘。

比较绑定相同cohort、本金、真实原价、整手、10bps基础费用（加费情景20bps）、T+1或T+2及1%此前ADV20容量。早期历史目标配方沿用原5bps计划参数，它影响目标选择；本次账户实际扣10bps/20bps，两者用途不同，不改配方迎合本轮收益。已暴露历史和当前版本输入只能作描述性比较；本次49项排序不是独立样本外检验，未计算新的统计功效或未来确认，也没有因此获得正式替代资格。

复用Round6同身份参考账户，补公共结束门所需的目标与经济解释绑定；没有重跑，也不计新候选。

## cohort实际范围

| cohort | 实际首末交易日 | 交易日数 |
| --- | --- | ---: |
| 2019-01-02__2019-12-31 | 2019-01-02—2019-12-31 | 244 |
| 2019-01-02__2022-12-30 | 2019-01-02—2022-12-30 | 972 |
| 2019-01-02__2023-12-29 | 2019-01-02—2023-12-29 | 1214 |
| 2019-01-02__2025-12-31 | 2019-01-02—2025-12-31 | 1699 |
| extended_full_to_T | 2019-01-02—2026-09-18 | 1873 |
| 2019-04-01__2024-03-29 | 2019-04-01—2024-03-29 | 1214 |
| 2019-07-01__2024-06-28 | 2019-07-01—2024-06-28 | 1213 |
| 2020-07-01__2025-06-30 | 2020-07-01—2025-06-30 | 1212 |
| trailing_5y_to_T | 2021-09-22—2026-09-18 | 1211 |
| 2023-01-03__2023-12-29 | 2023-01-03—2023-12-29 | 242 |
| 2023-01-03__2025-12-31 | 2023-01-03—2025-12-31 | 727 |
| trailing_3y_to_T | 2023-09-18—2026-09-18 | 728 |
| 2024-01-02__2024-12-31 | 2024-01-02—2024-12-31 | 242 |
| 2025-01-02__2025-12-31 | 2025-01-02—2025-12-31 | 243 |
| trailing_1y_to_T | 2025-09-18—2026-09-18 | 243 |
| 2026_ytd | 2026-01-05—2026-09-18 | 174 |

## 全部已完成账户的收益风险

收益、波动均年化；回撤为净值最大回撤，Sharpe无单位。Base/国债差值为年化收益百分点，按原始精度相减后保留两位；不能用表格已经四舍五入的显示数反推。—表示同cohort原国债期初容量受阻，差值未知。

| cohort / 情景 | 年化收益 | 年化波动 | 最大回撤 | Sharpe | Δ每日Base | Δ国债 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2019-01-02__2019-12-31 / 正常 | 2.77% | 1.66% | -1.09% | 1.655 | -6.79 | +0.00 |
| 2019-01-02__2019-12-31 / 双倍费用 | 2.66% | 1.69% | -1.10% | 1.568 | -6.55 | +0.00 |
| 2019-01-02__2019-12-31 / 延迟两日 | 2.77% | 1.66% | -1.09% | 1.655 | -6.83 | +0.00 |
| 2019-01-02__2019-12-31 / 提款 | 2.54% | 1.52% | -1.01% | 1.652 | -6.21 | +0.00 |
| 2019-01-02__2019-12-31 / 提款及双倍费用 | 2.44% | 1.55% | -1.01% | 1.563 | -5.97 | +0.00 |
| 2019-01-02__2019-12-31 / 提款及延迟 | 2.54% | 1.52% | -1.01% | 1.652 | -6.26 | +0.00 |
| 2019-01-02__2022-12-30 / 正常 | 2.63% | 2.35% | -4.89% | 1.119 | -0.75 | +0.00 |
| 2019-01-02__2022-12-30 / 双倍费用 | 2.61% | 2.35% | -4.89% | 1.106 | -0.51 | +0.00 |
| 2019-01-02__2022-12-30 / 延迟两日 | 2.63% | 2.35% | -4.89% | 1.119 | -0.75 | +0.00 |
| 2019-01-02__2022-12-30 / 提款 | 2.41% | 2.15% | -4.49% | 1.118 | -0.70 | +0.00 |
| 2019-01-02__2022-12-30 / 提款及双倍费用 | 2.38% | 2.16% | -4.50% | 1.101 | -0.49 | +0.00 |
| 2019-01-02__2022-12-30 / 提款及延迟 | 2.41% | 2.15% | -4.49% | 1.118 | -0.71 | +0.00 |
| 2019-01-02__2023-12-29 / 正常 | 2.79% | 2.18% | -4.89% | 1.274 | -2.64 | +0.00 |
| 2019-01-02__2023-12-29 / 双倍费用 | 2.77% | 2.18% | -4.89% | 1.262 | -2.37 | +0.00 |
| 2019-01-02__2023-12-29 / 延迟两日 | 2.79% | 2.18% | -4.89% | 1.274 | -2.71 | +0.00 |
| 2019-01-02__2023-12-29 / 提款 | 2.55% | 1.99% | -4.49% | 1.272 | -2.44 | +0.00 |
| 2019-01-02__2023-12-29 / 提款及双倍费用 | 2.52% | 2.00% | -4.50% | 1.255 | -2.20 | +0.00 |
| 2019-01-02__2023-12-29 / 提款及延迟 | 2.55% | 1.99% | -4.49% | 1.272 | -2.50 | +0.00 |
| 2019-01-02__2025-12-31 / 正常 | 2.95% | 2.03% | -4.89% | 1.446 | -7.56 | +0.00 |
| 2019-01-02__2025-12-31 / 双倍费用 | 2.94% | 2.03% | -4.89% | 1.436 | -7.26 | +0.00 |
| 2019-01-02__2025-12-31 / 延迟两日 | 2.95% | 2.03% | -4.89% | 1.446 | -7.71 | +0.00 |
| 2019-01-02__2025-12-31 / 提款 | 2.69% | 1.85% | -4.49% | 1.442 | -7.03 | +0.00 |
| 2019-01-02__2025-12-31 / 提款及双倍费用 | 2.67% | 1.86% | -4.50% | 1.427 | -6.73 | +0.00 |
| 2019-01-02__2025-12-31 / 提款及延迟 | 2.69% | 1.85% | -4.49% | 1.442 | -7.15 | +0.00 |
| 2019-04-01__2024-03-29 / 正常 | 2.99% | 2.17% | -4.90% | 1.370 | -3.49 | +0.00 |
| 2019-04-01__2024-03-29 / 双倍费用 | 2.97% | 2.17% | -4.90% | 1.358 | -3.21 | +0.00 |
| 2019-04-01__2024-03-29 / 延迟两日 | 2.99% | 2.17% | -4.90% | 1.370 | -3.57 | +0.00 |
| 2019-04-01__2024-03-29 / 提款 | 2.73% | 1.99% | -4.50% | 1.363 | -3.19 | +0.00 |
| 2019-04-01__2024-03-29 / 提款及双倍费用 | 2.70% | 1.99% | -4.51% | 1.348 | -2.95 | +0.00 |
| 2019-04-01__2024-03-29 / 提款及延迟 | 2.73% | 1.99% | -4.50% | 1.363 | -3.25 | +0.00 |
| 2019-07-01__2024-06-28 / 正常 | 3.28% | 2.16% | -4.90% | 1.503 | -3.42 | +0.00 |
| 2019-07-01__2024-06-28 / 双倍费用 | 3.26% | 2.16% | -4.91% | 1.493 | -3.14 | +0.00 |
| 2019-07-01__2024-06-28 / 延迟两日 | 3.28% | 2.16% | -4.90% | 1.503 | -3.49 | +0.00 |
| 2019-07-01__2024-06-28 / 提款 | 2.98% | 1.98% | -4.52% | 1.494 | -3.16 | +0.00 |
| 2019-07-01__2024-06-28 / 提款及双倍费用 | 2.96% | 1.98% | -4.52% | 1.481 | -2.90 | +0.00 |
| 2019-07-01__2024-06-28 / 提款及延迟 | 2.98% | 1.98% | -4.52% | 1.494 | -3.22 | +0.00 |
| 2020-07-01__2025-06-30 / 正常 | 3.07% | 1.75% | -1.84% | 1.740 | -7.90 | +0.00 |
| 2020-07-01__2025-06-30 / 双倍费用 | 3.05% | 1.75% | -1.84% | 1.727 | -7.59 | +0.00 |
| 2020-07-01__2025-06-30 / 延迟两日 | 3.07% | 1.75% | -1.84% | 1.740 | -8.08 | +0.00 |
| 2020-07-01__2025-06-30 / 提款 | 2.81% | 1.60% | -1.70% | 1.734 | -7.30 | +0.00 |
| 2020-07-01__2025-06-30 / 提款及双倍费用 | 2.78% | 1.61% | -1.71% | 1.715 | -6.97 | +0.00 |
| 2020-07-01__2025-06-30 / 提款及延迟 | 2.81% | 1.60% | -1.70% | 1.734 | -7.45 | +0.00 |
| 2023-01-03__2023-12-29 / 正常 | 3.27% | 1.31% | -0.96% | 2.468 | -10.57 | +0.00 |
| 2023-01-03__2023-12-29 / 双倍费用 | 3.17% | 1.33% | -0.96% | 2.357 | -10.20 | +0.00 |
| 2023-01-03__2023-12-29 / 延迟两日 | 3.27% | 1.31% | -0.96% | 2.468 | -10.98 | +0.00 |
| 2023-01-03__2023-12-29 / 提款 | 3.00% | 1.20% | -0.88% | 2.469 | -9.74 | +0.00 |
| 2023-01-03__2023-12-29 / 提款及双倍费用 | 2.90% | 1.22% | -0.88% | 2.353 | -9.30 | +0.00 |
| 2023-01-03__2023-12-29 / 提款及延迟 | 3.00% | 1.20% | -0.88% | 2.469 | -10.08 | +0.00 |
| 2023-01-03__2025-12-31 / 正常 | 3.34% | 1.51% | -1.55% | 2.188 | -17.41 | +0.00 |
| 2023-01-03__2025-12-31 / 双倍费用 | 3.31% | 1.51% | -1.55% | 2.157 | -16.99 | +0.00 |
| 2023-01-03__2025-12-31 / 延迟两日 | 3.34% | 1.51% | -1.55% | 2.188 | -17.75 | +0.00 |
| 2023-01-03__2025-12-31 / 提款 | 3.06% | 1.38% | -1.42% | 2.185 | -16.21 | +0.00 |
| 2023-01-03__2025-12-31 / 提款及双倍费用 | 3.02% | 1.38% | -1.42% | 2.153 | -15.76 | +0.00 |
| 2023-01-03__2025-12-31 / 提款及延迟 | 3.06% | 1.38% | -1.42% | 2.185 | -16.50 | +0.00 |
| 2024-01-02__2024-12-31 / 正常 | 5.95% | 1.73% | -0.86% | 3.357 | -23.02 | +0.00 |
| 2024-01-02__2024-12-31 / 双倍费用 | 5.85% | 1.74% | -0.86% | 3.269 | -22.49 | +0.00 |
| 2024-01-02__2024-12-31 / 延迟两日 | 5.95% | 1.73% | -0.86% | 3.357 | -23.38 | +0.00 |
| 2024-01-02__2024-12-31 / 提款 | 5.48% | 1.59% | -0.79% | 3.363 | -21.09 | +0.00 |
| 2024-01-02__2024-12-31 / 提款及双倍费用 | 5.38% | 1.61% | -0.79% | 3.274 | -20.61 | +0.00 |
| 2024-01-02__2024-12-31 / 提款及延迟 | 5.48% | 1.59% | -0.79% | 3.363 | -21.44 | +0.00 |
| 2025-01-02__2025-12-31 / 正常 | 0.51% | 1.43% | -1.54% | 0.362 | -18.91 | +0.00 |
| 2025-01-02__2025-12-31 / 双倍费用 | 0.40% | 1.44% | -1.54% | 0.288 | -18.47 | +0.00 |
| 2025-01-02__2025-12-31 / 延迟两日 | 0.51% | 1.43% | -1.54% | 0.362 | -19.11 | +0.00 |
| 2025-01-02__2025-12-31 / 提款 | 0.46% | 1.32% | -1.43% | 0.356 | -17.36 | +0.00 |
| 2025-01-02__2025-12-31 / 提款及双倍费用 | 0.37% | 1.32% | -1.42% | 0.283 | -16.93 | +0.00 |
| 2025-01-02__2025-12-31 / 提款及延迟 | 0.46% | 1.32% | -1.43% | 0.356 | -17.56 | +0.00 |
| 2026_ytd / 正常 | 2.53% | 0.72% | -0.32% | 3.446 | -2.72 | +0.00 |
| 2026_ytd / 双倍费用 | 2.38% | 0.77% | -0.42% | 3.047 | -2.27 | +0.00 |
| 2026_ytd / 延迟两日 | 2.53% | 0.72% | -0.32% | 3.446 | -2.89 | +0.00 |
| 2026_ytd / 提款 | 2.32% | 0.66% | -0.29% | 3.450 | -2.41 | +0.00 |
| 2026_ytd / 提款及双倍费用 | 2.18% | 0.71% | -0.38% | 3.050 | -2.06 | +0.00 |
| 2026_ytd / 提款及延迟 | 2.32% | 0.66% | -0.29% | 3.450 | -2.61 | +0.00 |
| extended_full_to_T / 正常 | 2.92% | 1.94% | -4.89% | 1.493 | -7.14 | +0.00 |
| extended_full_to_T / 双倍费用 | 2.91% | 1.95% | -4.89% | 1.484 | -6.83 | +0.00 |
| extended_full_to_T / 延迟两日 | 2.92% | 1.94% | -4.89% | 1.493 | -7.28 | +0.00 |
| extended_full_to_T / 提款 | 2.67% | 1.78% | -4.49% | 1.490 | -6.64 | +0.00 |
| extended_full_to_T / 提款及双倍费用 | 2.65% | 1.78% | -4.50% | 1.476 | -6.33 | +0.00 |
| extended_full_to_T / 提款及延迟 | 2.67% | 1.78% | -4.49% | 1.490 | -6.77 | +0.00 |
| trailing_1y_to_T / 正常 | 2.20% | 0.78% | -0.38% | 2.788 | -9.87 | +0.00 |
| trailing_1y_to_T / 双倍费用 | 2.10% | 0.81% | -0.48% | 2.569 | -9.44 | +0.00 |
| trailing_1y_to_T / 延迟两日 | 2.20% | 0.78% | -0.38% | 2.788 | -10.00 | +0.00 |
| trailing_1y_to_T / 提款 | 2.05% | 0.73% | -0.35% | 2.797 | -9.06 | +0.00 |
| trailing_1y_to_T / 提款及双倍费用 | 1.95% | 0.75% | -0.44% | 2.581 | -8.62 | +0.00 |
| trailing_1y_to_T / 提款及延迟 | 2.05% | 0.73% | -0.35% | 2.797 | -9.18 | +0.00 |
| trailing_3y_to_T / 正常 | 3.20% | 1.42% | -1.54% | 2.227 | -14.59 | +0.00 |
| trailing_3y_to_T / 双倍费用 | 3.17% | 1.43% | -1.54% | 2.194 | -14.17 | +0.00 |
| trailing_3y_to_T / 延迟两日 | 3.20% | 1.42% | -1.54% | 2.227 | -14.81 | +0.00 |
| trailing_3y_to_T / 提款 | 2.95% | 1.31% | -1.43% | 2.228 | -13.51 | +0.00 |
| trailing_3y_to_T / 提款及双倍费用 | 2.92% | 1.31% | -1.43% | 2.193 | -13.10 | +0.00 |
| trailing_3y_to_T / 提款及延迟 | 2.95% | 1.31% | -1.43% | 2.228 | -13.73 | +0.00 |
| trailing_5y_to_T / 正常 | 3.12% | 1.49% | -1.56% | 2.068 | -10.91 | +0.00 |
| trailing_5y_to_T / 双倍费用 | 3.11% | 1.50% | -1.56% | 2.052 | -10.58 | +0.00 |
| trailing_5y_to_T / 延迟两日 | 3.12% | 1.49% | -1.56% | 2.068 | -11.13 | +0.00 |
| trailing_5y_to_T / 提款 | 2.85% | 1.36% | -1.41% | 2.066 | -10.19 | +0.00 |
| trailing_5y_to_T / 提款及双倍费用 | 2.82% | 1.36% | -1.42% | 2.046 | -9.83 | +0.00 |
| trailing_5y_to_T / 提款及延迟 | 2.85% | 1.36% | -1.41% | 2.066 | -10.36 | +0.00 |

## 保留的未完成格

没有猜价、改容量或替换失败的时间窗口。
- 2019-10-08__2024-09-30/normal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2019-10-08', 'required_shares': 8400, 'capacity_shares': 6100, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(72731889.8)}
- 2019-10-08__2024-09-30/cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2019-10-08', 'required_shares': 8400, 'capacity_shares': 6100, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(72731889.8)}
- 2019-10-08__2024-09-30/delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2019-10-08', 'required_shares': 8400, 'capacity_shares': 6100, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(72731889.8)}
- 2019-10-08__2024-09-30/withdrawal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2019-10-08', 'required_shares': 7700, 'capacity_shares': 6100, 'initial_budget': 920000.0, 'adv20_cny': np.float64(72731889.8)}
- 2019-10-08__2024-09-30/withdrawal_cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2019-10-08', 'required_shares': 7700, 'capacity_shares': 6100, 'initial_budget': 920000.0, 'adv20_cny': np.float64(72731889.8)}
- 2019-10-08__2024-09-30/withdrawal_delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2019-10-08', 'required_shares': 7700, 'capacity_shares': 6100, 'initial_budget': 920000.0, 'adv20_cny': np.float64(72731889.8)}
- 2020-01-02__2020-12-31/normal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 8300, 'capacity_shares': 4400, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-01-02__2020-12-31/cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 8300, 'capacity_shares': 4400, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-01-02__2020-12-31/delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 8300, 'capacity_shares': 4400, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-01-02__2020-12-31/withdrawal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 7600, 'capacity_shares': 4400, 'initial_budget': 920000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-01-02__2020-12-31/withdrawal_cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 7600, 'capacity_shares': 4400, 'initial_budget': 920000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-01-02__2020-12-31/withdrawal_delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 7600, 'capacity_shares': 4400, 'initial_budget': 920000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-01-02__2024-12-31/normal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 8300, 'capacity_shares': 4400, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-01-02__2024-12-31/cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 8300, 'capacity_shares': 4400, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-01-02__2024-12-31/delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 8300, 'capacity_shares': 4400, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-01-02__2024-12-31/withdrawal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 7600, 'capacity_shares': 4400, 'initial_budget': 920000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-01-02__2024-12-31/withdrawal_cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 7600, 'capacity_shares': 4400, 'initial_budget': 920000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-01-02__2024-12-31/withdrawal_delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-01-02', 'required_shares': 7600, 'capacity_shares': 4400, 'initial_budget': 920000.0, 'adv20_cny': np.float64(52750075.85)}
- 2020-03-02__2025-12-31/normal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-03-02', 'required_shares': 8100, 'capacity_shares': 4900, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(60053965.15)}
- 2020-03-02__2025-12-31/cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-03-02', 'required_shares': 8100, 'capacity_shares': 4900, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(60053965.15)}
- 2020-03-02__2025-12-31/delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-03-02', 'required_shares': 8100, 'capacity_shares': 4900, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(60053965.15)}
- 2020-03-02__2025-12-31/withdrawal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-03-02', 'required_shares': 7500, 'capacity_shares': 4900, 'initial_budget': 920000.0, 'adv20_cny': np.float64(60053965.15)}
- 2020-03-02__2025-12-31/withdrawal_cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-03-02', 'required_shares': 7500, 'capacity_shares': 4900, 'initial_budget': 920000.0, 'adv20_cny': np.float64(60053965.15)}
- 2020-03-02__2025-12-31/withdrawal_delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-03-02', 'required_shares': 7500, 'capacity_shares': 4900, 'initial_budget': 920000.0, 'adv20_cny': np.float64(60053965.15)}
- 2020-04-01__2025-03-31/normal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-04-01', 'required_shares': 8100, 'capacity_shares': 6800, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(84120649.45)}
- 2020-04-01__2025-03-31/cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-04-01', 'required_shares': 8000, 'capacity_shares': 6800, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(84120649.45)}
- 2020-04-01__2025-03-31/delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-04-01', 'required_shares': 8100, 'capacity_shares': 6800, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(84120649.45)}
- 2020-04-01__2025-03-31/withdrawal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-04-01', 'required_shares': 7400, 'capacity_shares': 6800, 'initial_budget': 920000.0, 'adv20_cny': np.float64(84120649.45)}
- 2020-04-01__2025-03-31/withdrawal_cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-04-01', 'required_shares': 7400, 'capacity_shares': 6800, 'initial_budget': 920000.0, 'adv20_cny': np.float64(84120649.45)}
- 2020-04-01__2025-03-31/withdrawal_delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-04-01', 'required_shares': 7400, 'capacity_shares': 6800, 'initial_budget': 920000.0, 'adv20_cny': np.float64(84120649.45)}
- 2020-10-09__2025-09-30/normal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-10-09', 'required_shares': 8200, 'capacity_shares': 5900, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(71629554.45)}
- 2020-10-09__2025-09-30/cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-10-09', 'required_shares': 8200, 'capacity_shares': 5900, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(71629554.45)}
- 2020-10-09__2025-09-30/delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-10-09', 'required_shares': 8200, 'capacity_shares': 5900, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(71629554.45)}
- 2020-10-09__2025-09-30/withdrawal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-10-09', 'required_shares': 7600, 'capacity_shares': 5900, 'initial_budget': 920000.0, 'adv20_cny': np.float64(71629554.45)}
- 2020-10-09__2025-09-30/withdrawal_cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-10-09', 'required_shares': 7600, 'capacity_shares': 5900, 'initial_budget': 920000.0, 'adv20_cny': np.float64(71629554.45)}
- 2020-10-09__2025-09-30/withdrawal_delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2020-10-09', 'required_shares': 7600, 'capacity_shares': 5900, 'initial_budget': 920000.0, 'adv20_cny': np.float64(71629554.45)}
- 2021-01-04__2021-12-31/normal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 8200, 'capacity_shares': 5800, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(70370693.2)}
- 2021-01-04__2021-12-31/cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 8200, 'capacity_shares': 5800, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(70370693.2)}
- 2021-01-04__2021-12-31/delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 8200, 'capacity_shares': 5800, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(70370693.2)}
- 2021-01-04__2021-12-31/withdrawal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 7500, 'capacity_shares': 5800, 'initial_budget': 920000.0, 'adv20_cny': np.float64(70370693.2)}
- 2021-01-04__2021-12-31/withdrawal_cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 7500, 'capacity_shares': 5800, 'initial_budget': 920000.0, 'adv20_cny': np.float64(70370693.2)}
- 2021-01-04__2021-12-31/withdrawal_delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 7500, 'capacity_shares': 5800, 'initial_budget': 920000.0, 'adv20_cny': np.float64(70370693.2)}
- 2021-01-04__2025-12-31/normal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 8200, 'capacity_shares': 5800, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(70370693.2)}
- 2021-01-04__2025-12-31/cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 8200, 'capacity_shares': 5800, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(70370693.2)}
- 2021-01-04__2025-12-31/delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 8200, 'capacity_shares': 5800, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(70370693.2)}
- 2021-01-04__2025-12-31/withdrawal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 7500, 'capacity_shares': 5800, 'initial_budget': 920000.0, 'adv20_cny': np.float64(70370693.2)}
- 2021-01-04__2025-12-31/withdrawal_cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 7500, 'capacity_shares': 5800, 'initial_budget': 920000.0, 'adv20_cny': np.float64(70370693.2)}
- 2021-01-04__2025-12-31/withdrawal_delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2021-01-04', 'required_shares': 7500, 'capacity_shares': 5800, 'initial_budget': 920000.0, 'adv20_cny': np.float64(70370693.2)}
- 2022-01-04__2022-12-30/normal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7900, 'capacity_shares': 1700, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(22342256.55)}
- 2022-01-04__2022-12-30/cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7800, 'capacity_shares': 1700, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(22342256.55)}
- 2022-01-04__2022-12-30/delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7900, 'capacity_shares': 1700, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(22342256.55)}
- 2022-01-04__2022-12-30/withdrawal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7200, 'capacity_shares': 1700, 'initial_budget': 920000.0, 'adv20_cny': np.float64(22342256.55)}
- 2022-01-04__2022-12-30/withdrawal_cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7200, 'capacity_shares': 1700, 'initial_budget': 920000.0, 'adv20_cny': np.float64(22342256.55)}
- 2022-01-04__2022-12-30/withdrawal_delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7200, 'capacity_shares': 1700, 'initial_budget': 920000.0, 'adv20_cny': np.float64(22342256.55)}
- 2022-01-04__2025-12-31/normal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7900, 'capacity_shares': 1700, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(22342256.55)}
- 2022-01-04__2025-12-31/cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7800, 'capacity_shares': 1700, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(22342256.55)}
- 2022-01-04__2025-12-31/delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7900, 'capacity_shares': 1700, 'initial_budget': 1000000.0, 'adv20_cny': np.float64(22342256.55)}
- 2022-01-04__2025-12-31/withdrawal：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7200, 'capacity_shares': 1700, 'initial_budget': 920000.0, 'adv20_cny': np.float64(22342256.55)}
- 2022-01-04__2025-12-31/withdrawal_cost：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7200, 'capacity_shares': 1700, 'initial_budget': 920000.0, 'adv20_cny': np.float64(22342256.55)}
- 2022-01-04__2025-12-31/withdrawal_delay：capacity: full initial treasury purchase exceeds1%ADV; no partial/multi-day substitute; {'day': '2022-01-04', 'required_shares': 7200, 'capacity_shares': 1700, 'initial_budget': 920000.0, 'adv20_cny': np.float64(22342256.55)}

每格机器复盘保留真实六项经济解释、所有年度切片、持仓贡献、费用/股息追税、提款与风险、manifest和原件SHA；本页汇总机制与关键现象，避免逐格重复相同资格说明。
