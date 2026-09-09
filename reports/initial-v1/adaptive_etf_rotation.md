# adaptive_etf_rotation · 第 196 轮

15/15 个独立子项完成原生账户回放、成本/延迟/反向控制、持久读回和逐项复盘。全部历史数据为探索样本；本报告不授权部署。

| 子项 | 机制 | 净年化 | 对照年化 | 增益(pp) | 最大回撤 | Holm p | 判定 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| A196-01 | 资金期限溢价与债券久期 | 3.90% | 2.52% | 1.38 | -20.15% | 1.000 | watch_insufficient_evidence |
| A196-02 | 融资收紧下的资产流动性迁移 | 5.04% | 2.52% | 2.52 | -25.02% | 1.000 | watch_insufficient_evidence |
| A196-03 | 大中盘估值差的配置补偿 | 2.16% | 2.52% | -0.36 | -27.26% | 1.000 | close_exact_design |
| A196-04 | 通胀补偿重估与实物资产 | 0.69% | 2.52% | -1.83 | -29.70% | 1.000 | close_exact_design |
| A196-05 | 已公布制造业景气与周期利润 | -2.77% | 2.52% | -5.30 | -40.17% | 1.000 | close_exact_design |
| A196-06 | 融资偿还压力与金融中介盈利 | 1.74% | 2.52% | -0.78 | -33.27% | 1.000 | close_exact_design |
| A196-07 | 未对冲海外资产的汇率传导 | 2.13% | 2.52% | -0.39 | -27.62% | 1.000 | close_exact_design |
| A196-08 | 一级申购向资产价格扩散 | -2.34% | 2.52% | -4.86 | -31.36% | 1.000 | close_exact_design |
| A196-09 | 赎回供给被二级市场吸收 | 4.06% | 2.52% | 1.53 | -32.41% | 1.000 | close_exact_design |
| A196-10 | 本地基金公布净值偏离回归 | 3.48% | 2.52% | 0.96 | -26.46% | 1.000 | close_exact_design |
| A196-11 | 实物商品与生产企业的利润传导 | 4.83% | 2.52% | 2.30 | -31.52% | 1.000 | close_exact_design |
| A196-12 | 下跌共振变化后的分散化价值 | 6.34% | 2.52% | 3.82 | -13.21% | 1.000 | watch_insufficient_evidence |
| A196-13 | 成交扩散与价格发现 | 0.19% | 2.52% | -2.33 | -32.96% | 1.000 | close_exact_design |
| A196-14 | 负收益尾部结构与风险补偿 | -1.40% | 2.52% | -3.92 | -40.93% | 1.000 | close_exact_design |
| A196-15 | 同指数载体的流动性竞争 | 1.06% | 2.52% | -1.46 | -31.10% | 1.000 | close_exact_design |

## A196-01 · 资金期限溢价与债券久期

收益增益 1.38pp；波动增量 -5.80pp；回撤损失增量 -7.06pp。高成本/额外延迟增益分别 1.85/2.76pp；年度相对表现最好在 2026，最差在 2024。

区块重采样平均主动收益年化95%区间 [-6.64%, 7.02%]。实际形成干预 53 次、有效主动日 1221、成交 186 笔；费用 1373.51 元，平均投资比例 69.0%。

未通过：all_years_noninferior;holm_15_significant。下一步：保留前瞻验证线索，先解决统计与数据版本边界。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-01。窗口标签是复盘信息，未用于改变信号。

## A196-02 · 融资收紧下的资产流动性迁移

收益增益 2.52pp；波动增量 -2.25pp；回撤损失增量 -2.18pp。高成本/额外延迟增益分别 2.00/3.99pp；年度相对表现最好在 2021，最差在 2022。

区块重采样平均主动收益年化95%区间 [-8.20%, 12.25%]。实际形成干预 62 次、有效主动日 1221、成交 328 笔；费用 2446.67 元，平均投资比例 97.0%。

未通过：all_years_noninferior;holm_15_significant。下一步：保留前瞻验证线索，先解决统计与数据版本边界。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-02。窗口标签是复盘信息，未用于改变信号。

## A196-03 · 大中盘估值差的配置补偿

收益增益 -0.36pp；波动增量 -2.81pp；回撤损失增量 0.05pp。高成本/额外延迟增益分别 0.79/1.26pp；年度相对表现最好在 2024，最差在 2025。

区块重采样平均主动收益年化95%区间 [-13.75%, 12.60%]。实际形成干预 62 次、有效主动日 1221、成交 137 笔；费用 944.31 元，平均投资比例 98.3%。

未通过：useful_return;drawdown_noninferior;sharpe_uplift;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-03。窗口标签是复盘信息，未用于改变信号。

## A196-04 · 通胀补偿重估与实物资产

收益增益 -1.83pp；波动增量 -0.23pp；回撤损失增量 2.49pp。高成本/额外延迟增益分别 -2.35/-2.75pp；年度相对表现最好在 2021，最差在 2022。

区块重采样平均主动收益年化95%区间 [-11.37%, 8.37%]。实际形成干预 50 次、有效主动日 1201、成交 333 笔；费用 2425.87 元，平均投资比例 89.9%。

未通过：useful_return;drawdown_noninferior;sharpe_uplift;higher_cost_gain;extra_delay_gain;beats_inverse_information;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-04。窗口标签是复盘信息，未用于改变信号。

## A196-05 · 已公布制造业景气与周期利润

收益增益 -5.30pp；波动增量 0.49pp；回撤损失增量 12.96pp。高成本/额外延迟增益分别 -5.39/-4.95pp；年度相对表现最好在 2021，最差在 2025。

区块重采样平均主动收益年化95%区间 [-19.28%, 9.85%]。实际形成干预 61 次、有效主动日 1221、成交 278 笔；费用 2078.29 元，平均投资比例 92.8%。

未通过：useful_return;volatility_noninferior;drawdown_noninferior;sharpe_uplift;higher_cost_gain;extra_delay_gain;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-05。窗口标签是复盘信息，未用于改变信号。

## A196-06 · 融资偿还压力与金融中介盈利

收益增益 -0.78pp；波动增量 -1.32pp；回撤损失增量 6.06pp。高成本/额外延迟增益分别 -1.09/0.59pp；年度相对表现最好在 2021，最差在 2025。

区块重采样平均主动收益年化95%区间 [-8.09%, 5.95%]。实际形成干预 51 次、有效主动日 1221、成交 300 笔；费用 2182.08 元，平均投资比例 87.5%。

未通过：useful_return;drawdown_noninferior;sharpe_uplift;higher_cost_gain;beats_inverse_information;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-06。窗口标签是复盘信息，未用于改变信号。

## A196-07 · 未对冲海外资产的汇率传导

收益增益 -0.39pp；波动增量 -0.33pp；回撤损失增量 0.41pp。高成本/额外延迟增益分别 -0.55/0.78pp；年度相对表现最好在 2023，最差在 2025。

区块重采样平均主动收益年化95%区间 [-6.64%, 5.53%]。实际形成干预 30 次、有效主动日 1001、成交 278 笔；费用 2047.18 元，平均投资比例 90.0%。

未通过：useful_return;drawdown_noninferior;sharpe_uplift;higher_cost_gain;beats_inverse_information;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-07。窗口标签是复盘信息，未用于改变信号。

## A196-08 · 一级申购向资产价格扩散

收益增益 -4.86pp；波动增量 -2.44pp；回撤损失增量 4.15pp。高成本/额外延迟增益分别 -5.25/-4.25pp；年度相对表现最好在 2026，最差在 2025。

区块重采样平均主动收益年化95%区间 [-16.95%, 7.09%]。实际形成干预 62 次、有效主动日 1221、成交 328 笔；费用 2288.92 元，平均投资比例 87.0%。

未通过：useful_return;drawdown_noninferior;sharpe_uplift;higher_cost_gain;extra_delay_gain;beats_inverse_information;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-08。窗口标签是复盘信息，未用于改变信号。

## A196-09 · 赎回供给被二级市场吸收

收益增益 1.53pp；波动增量 0.66pp；回撤损失增量 5.20pp。高成本/额外延迟增益分别 0.99/3.93pp；年度相对表现最好在 2026，最差在 2024。

区块重采样平均主动收益年化95%区间 [-8.52%, 11.57%]。实际形成干预 58 次、有效主动日 1221、成交 349 笔；费用 2574.85 元，平均投资比例 92.9%。

未通过：volatility_noninferior;drawdown_noninferior;sharpe_uplift;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-09。窗口标签是复盘信息，未用于改变信号。

## A196-10 · 本地基金公布净值偏离回归

收益增益 0.96pp；波动增量 -2.37pp；回撤损失增量 -0.75pp。高成本/额外延迟增益分别 0.07/0.70pp；年度相对表现最好在 2021，最差在 2024。

区块重采样平均主动收益年化95%区间 [-9.53%, 11.01%]。实际形成干预 62 次、有效主动日 1221、成交 370 笔；费用 2810.15 元，平均投资比例 94.6%。

未通过：useful_return;sharpe_uplift;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-10。窗口标签是复盘信息，未用于改变信号。

## A196-11 · 实物商品与生产企业的利润传导

收益增益 2.30pp；波动增量 0.01pp；回撤损失增量 4.31pp。高成本/额外延迟增益分别 1.83/2.34pp；年度相对表现最好在 2021，最差在 2022。

区块重采样平均主动收益年化95%区间 [-10.36%, 15.32%]。实际形成干预 62 次、有效主动日 1221、成交 304 笔；费用 2258.31 元，平均投资比例 95.5%。

未通过：volatility_noninferior;drawdown_noninferior;beats_inverse_information;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-11。窗口标签是复盘信息，未用于改变信号。

## A196-12 · 下跌共振变化后的分散化价值

收益增益 3.82pp；波动增量 -8.88pp；回撤损失增量 -14.00pp。高成本/额外延迟增益分别 4.72/4.85pp；年度相对表现最好在 2022，最差在 2025。

区块重采样平均主动收益年化95%区间 [-11.50%, 15.25%]。实际形成干预 59 次、有效主动日 1221、成交 135 笔；费用 1043.77 元，平均投资比例 91.7%。

未通过：all_years_noninferior;holm_15_significant。下一步：保留前瞻验证线索，先解决统计与数据版本边界。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-12。窗口标签是复盘信息，未用于改变信号。

## A196-13 · 成交扩散与价格发现

收益增益 -2.33pp；波动增量 -0.08pp；回撤损失增量 5.75pp。高成本/额外延迟增益分别 -3.25/-3.17pp；年度相对表现最好在 2021，最差在 2025。

区块重采样平均主动收益年化95%区间 [-13.68%, 8.92%]。实际形成干预 62 次、有效主动日 1221、成交 403 笔；费用 3063.71 元，平均投资比例 96.5%。

未通过：useful_return;drawdown_noninferior;sharpe_uplift;higher_cost_gain;extra_delay_gain;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-13。窗口标签是复盘信息，未用于改变信号。

## A196-14 · 负收益尾部结构与风险补偿

收益增益 -3.92pp；波动增量 4.45pp；回撤损失增量 13.72pp。高成本/额外延迟增益分别 -3.08/-3.72pp；年度相对表现最好在 2021，最差在 2022。

区块重采样平均主动收益年化95%区间 [-17.45%, 11.99%]。实际形成干预 62 次、有效主动日 1221、成交 203 笔；费用 1387.54 元，平均投资比例 99.4%。

未通过：useful_return;volatility_noninferior;drawdown_noninferior;sharpe_uplift;higher_cost_gain;extra_delay_gain;beats_inverse_information;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-14。窗口标签是复盘信息，未用于改变信号。

## A196-15 · 同指数载体的流动性竞争

收益增益 -1.46pp；波动增量 -1.70pp；回撤损失增量 3.89pp。高成本/额外延迟增益分别 -0.11/-0.22pp；年度相对表现最好在 2024，最差在 2022。

区块重采样平均主动收益年化95%区间 [-14.91%, 12.04%]。实际形成干预 62 次、有效主动日 1221、成交 134 笔；费用 907.72 元，平均投资比例 97.9%。

未通过：useful_return;drawdown_noninferior;sharpe_uplift;higher_cost_gain;extra_delay_gain;beats_inverse_information;all_years_noninferior;holm_15_significant。下一步：关闭本精确定义；不围绕现有阈值寻优。

逐日归因、持仓生命周期与3段事后诊断窗口见 artifacts/review/initial-v1/A196-15。窗口标签是复盘信息，未用于改变信号。
