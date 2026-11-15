# 旧 backtesting 各 lane 历史前列策略复核（2026-11-15）

本报告回答“旧 backtesting 研究中各 lane 收益风险前列策略，是否值得用 quant_research 重新实现并补标准周期”。只做查库、原文回读与筛选，未修改框架、未发起回测、未改中央研究状态。

## 结论与建议

1. 之前补测的 AER245/253/254、趋势 T42-09/T42-15、FIRE65/66/68 等 8 个策略，**不等于旧 backtesting 各 lane Top10**。不能据此宣称历史优胜策略已全部补齐。
2. **不建议每个 lane 机械重写前十名。** 数字榜中混有短窗口、低暴露、负对照、残差收益、不同费用与资金、重复研究和已被反证的定义。新框架能够统一实现和回测，不能自动修复这些问题。
3. 但也**不把“旧门禁没过”一律等同于没有研究价值**。先选择来源/执行能恢复且统一周期具有新增信息价值的少数代表，风险改善方案也有价值，无须全都达到旧“年化提高 1 个百分点”等晋级条件才值得复测。
4. 第一批建议：**AER I77-D01、趋势 I24-A03、FIRE BFI21A2**。若范围包括其他旧 lane，再加 **EMN42-B1 的原生迁移及缺失 3 个周期**（已有 5 格只在口径核对通过后复用）。这是复测优先级，不是实盘推荐，也未授权开始实施。
5. 趋势 I12-C03 排在有条件队列：历史数字突出，但后续复核暴露来源不完整、近期零干预、小资金无法交易期货等问题。先核载体、资本及历史来源，不能先大规模重写再发现无法成交。

| 优先对象 | 原报告年化 | 最大回撤绝对值 | Sharpe | 原始窗口 | 复测理由与边界 |
| --- | ---: | ---: | ---: | --- | --- |
| AER I77-D01 | 18.85% | 13.78% | 1.789 | 2017-08-24—2026-05-08 | 5bps/side；原报告明确留作研究种子。先恢复可执行目标，再作标准年度账户 |
| 趋势 I24-A03 | 15.77% | 18.84% | 0.986 | 2020-08-14—2025-12-01 | 原参考 15.66%/35.40%/0.733；风险改善值得复核，不能忽略成本与匹配控制失败 |
| FIRE BFI21A2 | 10.36% | 5.38% | 1.564 | run Base 窗口 2018-11-22—2026-06-05 | 85% Base、10% 511010、5% 518880；简单配置参照。Base 为 10.58%/5.63%/1.496；收益略降，非新 alpha |
| EMN42-B1 | 40.45% | 24.32% | 1.243 | 2024-03-26—2026-04-21 | 旧实际执行版本；中央投影已有 2020—2024 五格旧历史结果；先核能否复用，否则也须原生重跑。高年化不能外推到长历史 |
| 条件项：趋势 I12-C03 | 28.94% | 16.46% | 1.157 | 2020-08-14—2025-12-01 | 必须先解决资本/期货可成交与来源覆盖；不以旧高分直接纳入小资金新研究 |

I24-A03 是迁移价值判断，不是推翻原晋级结论：原失败项含 `active_q10`、`cost20_direction`、`matched_negative_controls`。标准复测应保留真实 Base、简单同风险参照及原必要控制，用于回答“降风险后是否仍有独立价值”。若只是重复一个更简单组合的收益，就保留简单组合。

## 数据范围与限制

- 从 MySQL 提取 2,916 个研究 run、12,109 个 item、4,998 个 window、440,579 条所选绩效指标，以及 2,535 份 summary 索引；它们是研究/条目/窗口/指标数量，**不是独立策略数量**。
- 额外追查 1,121 份 method_results / method_metrics / same_risk_gate_matrix 文档索引，成功读取 1,048 份、22,629 行原始表格记录。失败 73 份索引（64 个不同 SHA），原因包括原路径不可用、对象未登记等。本轮未完成所有替代路径的恢复。
- 旧数据有些内联在 MySQL，有些由 MySQL 指向归档文件；读取原路径时核对 SHA。不能只查规范化 metric 表，部分 BFI、AER76/77、CB 等记录会漏掉。
- 本文是**可恢复证据范围内的历史前列筛查**，不宣称无遗漏全库总榜。尤其缺失原表、缺少实际账户、单位或费用尚未唯一确定的记录，不能成为精确可投资排名。
- Top10 默认按原报告 Sharpe 排序，同时列年化、回撤；另给年化前列补充。并未发明跨 lane 综合分数，也不假设各报告 Sharpe、年化算法、资金、费用与现金流相同。跨周期行不可直接作投资排名。
- 排除显式 diagnostic_only / negative_control、debug run；按 item/机制标识合并重复报告。不同定义指标相同不直接认定公式相同，保留行并提示。CCE/FSTA/PFE 数字表保留明显参照/残差条目用于解释“为什么不能照榜迁移”，这些不算合格策略。
- 费用已有 run 主口径时优先该口径；旧表不完整时保留未知，不补造费用。以下不是经过统一费用重算的结果。

## 已知旧数据陷阱（本轮已核）

- AER iter76/77 原脚本把比例直接写入 `annual_return_pct`、`max_drawdown_pct`。本报告按原生成代码校正：I77-D01 是 **18.85%** 年化，不是 0.1885%。未改原数据库或冻结文件。
- 小盘 O15C3 的 72.51% 年化来自 **2024-08-26—2025-12-31**，不能套用规范化元数据中其他长周期。该窗口 Base 约 77.23%，候选反而落后约 4.71 个百分点。
- 小盘 O64 的约 92.66% 年化 / Sharpe 3.92 来自 56 日、3 次调仓的 debug，本报告不纳为策略 Top10。
- PFE74-D05 的 Sharpe 3.40 是残差/记分板语义，不是能下单投资的组合；PFE80-C01 等也是合成或残差证据。不能据此安排十个真实策略迁移。
- 趋势 I12-C03 后续实际回放并未复现原 headline 数字：500 万资金同历史窗口约 25.66% 年化、16.86% 回撤、Sharpe 1.071；报告同时披露引擎/资产集合/资金差异。2026-05-08—08-28 来源未完整、候选状态零活动；1 万元历史账户期货交易数为零。不能缩放旧净值来代表小资金账户。

## 中央登记的周期覆盖：不等于已完成原生迁移

当前 `ObservatoryData` 中以 lane + item/已登记别名作严格匹配。下列命中均为 `origin=legacy_recovered`、`native_definition=false`、`definition_refs=[]`，公式登记为 `historical-policy` 或 `historical-intention`，**不能据此认定已用本轮新信号框架原生实现**：

- 趋势 I23-A03：2/8，已完成 2021、2022。
- 趋势 I24-A03、I24-C01、I24-A01、I24-A04：各 1/8，仅 2021。
- EMN42-B1：5/8，已完成 2020—2024；缺 2025、2026、全期连续账户。
- 本表 AER、FIRE 前十没有找到可验证的同名/登记别名映射，**不能认定已迁移完成**。也不能仅凭未匹配就断言某个改名后的等价公式绝不存在；下一步应以公式/目标一致性确认身份。
- 覆盖分母 8 = 2020—2026 七个独立年度现金起账账户 + 一个全期连续账户。2026 是按冻结数据截止日的年内窗口，不能称为已经完成未来的 2026 全年。过去已冻结到 9 月 30 日的结果，不自动改称覆盖到今天。
- “已完成”来自当前中央研究投影；本轮没有把所有旧账户订单再次审计一遍，复用前仍核定义、费用、输入和执行口径是否相同。

## 各 lane 历史 Sharpe 前列明细

以下每行给原报告数据和本次处置建议；“未找到确切映射”表示无法据现有登记证明其标准周期已完成，不等于收益为零或策略不存在。

### 趋势
| 序号 | 旧策略标识 | 原年化 | 原最大回撤 | Sharpe | 原窗口 | 建议 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | I12-C03 | 28.94% | 16.46% | 1.157 | 2020-08-14—2025-12-01 | 条件复测；后续回放来源不完整、近期零干预；1 万元账户历史期货成交为零，先解决载体/资本 |
| 2 | I24-A03 | 15.77% | 18.84% | 0.986 | 2020-08-14—2025-12-01 | 优先复核风险价值；已有 1/8。年化接近参考、回撤改善明显；仍须保留成本及匹配控制反证 |
| 3 | I24-C01 | 13.27% | 23.02% | 0.962 | 2020-08-14—2025-12-01 | 次于 I24-A03；同旧窗口年化更低、回撤更大，先测代表，不批量复制 |
| 4 | I23-A03 | 23.68% | 28.12% | 0.903 | 2020-08-14—2025-12-01 | 低优先补齐/裁决；已有 2/8，但复盘认定不稳定、过拟合尾部；不得重开后抹去旧反证 |
| 5 | I12-B05 | 19.80% | 24.61% | 0.872 | 2020-08-14—2025-12-01 | 后备；活动收益尾部与成本方向失败，若复测需明确新增信息价值 |
| 6 | I24-A01 | 12.38% | 23.37% | 0.840 | 2020-08-14—2025-12-01 | 次于 I24-A03；同旧窗口年化更低、回撤更大，先测代表，不批量复制 |
| 7 | I11-A04 | 16.12% | 30.17% | 0.840 | 2020-08-14—2025-12-01 | 不优先；历史坏窗口、活动收益或成本失败，先由风险改善代表回答统一周期问题 |
| 8 | I11-A01 | 15.19% | 29.18% | 0.831 | 2020-08-14—2025-12-01 | 不优先；历史坏窗口、活动收益或成本失败，先由风险改善代表回答统一周期问题 |
| 9 | I11-A03 | 15.59% | 32.53% | 0.829 | 2020-08-14—2025-12-01 | 不优先；历史坏窗口、活动收益或成本失败，先由风险改善代表回答统一周期问题 |
| 10 | I24-A04 | 12.93% | 20.52% | 0.818 | 2020-08-14—2025-12-01 | 次于 I24-A03；同旧窗口年化更低、回撤更大，先测代表，不批量复制 |

### AER
| 序号 | 旧策略标识 | 原年化 | 原最大回撤 | Sharpe | 原窗口 | 建议 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | I77-D01 | 18.85% | 13.78% | 1.789 | 2017-08-24—2026-05-08 | 优先复测；原报告保留研究种子，需重建真实 ETF 目标，不能把收益序列路由直接当成交账户 |
| 2 | R03_cost5 | 1.18% | 0.72% | 1.776 | 2021-07-01—2026-07-16 | 不优先；年化仅 1.18%，有效干预少，主要体现低暴露 |
| 3 | I77-D04 | 18.25% | 9.93% | 1.685 | 2017-08-24—2026-05-08 | 后备；收益/回撤仍有意义，但原报告判为组件支配，先核对是否已有更简单组件 |
| 4 | I152-C04 | 3.80% | 2.48% | 1.673 | 2021-07-01—2026-07-16 | 先补合法历史来源；形成日覆盖低于 75%，不直接跑满 2020 |
| 5 | I169-D01 | 3.80% | 2.48% | 1.673 | 2021-07-01—2026-07-16 | 不批量迁移；五定义主指标相同，旧经济/广度/对照失败，不等于五个独立收益来源 |
| 6 | I169-D02 | 3.80% | 2.48% | 1.673 | 2021-07-01—2026-07-16 | 不批量迁移；五定义主指标相同，旧经济/广度/对照失败，不等于五个独立收益来源 |
| 7 | I169-D03 | 3.80% | 2.48% | 1.673 | 2021-07-01—2026-07-16 | 不批量迁移；五定义主指标相同，旧经济/广度/对照失败，不等于五个独立收益来源 |
| 8 | I169-D04 | 3.80% | 2.48% | 1.673 | 2021-07-01—2026-07-16 | 不批量迁移；五定义主指标相同，旧经济/广度/对照失败，不等于五个独立收益来源 |
| 9 | I169-D05 | 3.80% | 2.48% | 1.673 | 2021-07-01—2026-07-16 | 不批量迁移；五定义主指标相同，旧经济/广度/对照失败，不等于五个独立收益来源 |
| 10 | I152-B03 | 4.60% | 2.45% | 1.608 | 未逐项列明—未逐项列明 | 原报告未见统一结论 |

AER I169-D01—D05 均被旧研究关闭；五条数字相同，不构成五份独立有效证据。R03 虽 Sharpe 高，但原年化低于其 Base，不能只按 Sharpe 称“更优”。

### FIRE
| 序号 | 旧策略标识 | 原年化 | 原最大回撤 | Sharpe | 原窗口 | 建议 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | BFI09D1_visible_dividend_stability_quality | 11.47% | 7.95% | 1.590 | 未逐项列明—未逐项列明 | 先核实际容量/执行；原报相关门失败，不能直接把组合曲线视作可执行账户 |
| 2 | BFI09C1_high_pledge_burden_veto | 11.24% | 6.10% | 1.587 | 未逐项列明—未逐项列明 | 先核实际容量/执行；原报相关门失败，不能直接把组合曲线视作可执行账户 |
| 3 | BFI21B1_target_7pct_vol_bond_buffer | 9.91% | 5.44% | 1.578 | run Base: 2018-11-22—2026-06-05 | 先核实际容量/执行；原报相关门失败，不能直接把组合曲线视作可执行账户 |
| 4 | BFI21A2_85_10_5_bond_heavy_sleeve | 10.36% | 5.38% | 1.564 | run Base: 2018-11-22—2026-06-05 | 优先作配置参照：85% Base +10% 国债 ETF +5% 黄金；非新增 alpha，重算真实成交与费用 |
| 5 | BFI07B5_manager_diversified_flow_breadth | 10.46% | 5.15% | 1.560 | 未逐项列明—未逐项列明 | 后备；容量可行但费用/经济改善失败，后续结案亦含执行失败 |
| 6 | BFI13B2_dividend_yield_momentum_paydate_quality | 10.98% | 6.48% | 1.554 | 未逐项列明—未逐项列明 | 先核实际容量/执行；原报相关门失败，不能直接把组合曲线视作可执行账户 |
| 7 | BFI21D2_public_fund_benchmark_equity_step_up | 9.88% | 4.85% | 1.552 | run Base: 2018-11-22—2026-06-05 | 不单独优先；原非重复门失败，活动收益相关约 0.993 |
| 8 | BFI13C3_low_vol_dividend_hold | 10.98% | 6.57% | 1.552 | 未逐项列明—未逐项列明 | 先核实际容量/执行；原报相关门失败，不能直接把组合曲线视作可执行账户 |
| 9 | BFI13B5_large_liquid_dividend_anchor | 11.06% | 6.33% | 1.550 | 未逐项列明—未逐项列明 | 先核实际容量/执行；原报相关门失败，不能直接把组合曲线视作可执行账户 |
| 10 | BFI13B3_pb_trough_rebound_with_positive_momentum | 11.06% | 6.71% | 1.548 | 未逐项列明—未逐项列明 | 先核实际容量/执行；原报相关门失败，不能直接把组合曲线视作可执行账户 |

多数 BFI 原 method 表没有逐项起止日；本报告不借用其他 run 日期填补。BFI21A2 的 source/capacity/execution 标志为真，但该摘要还显示零年换手/费用，不能代替新框架真实订单、调仓费用审计。I12B2 等较老路由不在本次可恢复表的 Sharpe 前十，可作条件后备；原高相似性和容量限制仍在。

### EMN
| 序号 | 旧策略标识 | 原年化 | 原最大回撤 | Sharpe | 原窗口 | 建议 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | EMN01-E4 | 46.80% | 8.02% | 1.589 | 2024-07-23—2026-04-20 | 短期 forward-return/proxy smoke，不是标准实际账户；先证实历史数据 |
| 2 | EMN02-C1 | 46.85% | 7.25% | 1.532 | 2024-07-23—2026-04-20 | 短期 forward-return/proxy smoke，不是标准实际账户；先证实历史数据 |
| 3 | EMN42-B1 | 40.45% | 24.32% | 1.243 | 2024-03-26—2026-04-21 | 优先原生迁移并补缺；已有 5/8 是旧历史恢复，须核可复用性；本行旧绩效窗口仅 2024 起 |
| 4 | EMN05-D4 | 39.46% | 8.56% | 1.223 | 2024-07-23—2026-04-20 | 短期 forward-return/proxy smoke，不是标准实际账户；先证实历史数据 |
| 5 | EMN07-C1 | 34.79% | 17.33% | 1.175 | 2024-04-24—2026-04-20 | 研报来源短窗口；保留原 no_same_risk/short_watch 状态，不倒灌至 2020 |
| 6 | EMN07-C3 | 32.28% | 19.11% | 1.165 | 2024-01-19—2026-04-20 | 研报来源短窗口；保留原 no_same_risk/short_watch 状态，不倒灌至 2020 |
| 7 | EMN07-C2 | 33.12% | 17.59% | 1.127 | 2024-04-24—2026-04-20 | 研报来源短窗口；保留原 no_same_risk/short_watch 状态，不倒灌至 2020 |
| 8 | EMN07-C5 | 31.73% | 17.42% | 1.066 | 2024-01-19—2026-04-20 | 研报来源短窗口；保留原 no_same_risk/short_watch 状态，不倒灌至 2020 |
| 9 | EMN07-C4 | 27.85% | 18.48% | 0.963 | 2024-01-19—2026-04-20 | 研报来源短窗口；保留原 no_same_risk/short_watch 状态，不倒灌至 2020 |
| 10 | EMN15-B4 | 11.35% | 14.14% | 0.769 | 2021-01-04—2026-03-20 | 可保留候选，需核原始订单和来源；不优先扩 lane |

名称虽为 equity_market_neutral，部分结果实际是中盘多头/横截面代理，不等于可实现市场中性账户。EMN42-B1 表内取实际执行版，替换 forward-return proxy 口径。

### 小盘股
| 序号 | 旧策略标识 | 原年化 | 原最大回撤 | Sharpe | 原窗口 | 建议 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | O15C3 | 72.51% | 12.13% | 2.792 | 2024-08-26—2025-12-31 | 先补 PIT 来源和同周期 Base；主要为 2024 起短窗口，不因高收益整体重写 |
| 2 | O14C1 | 61.48% | 11.39% | 2.637 | 2024-08-26—2025-12-31 | 先补 PIT 来源和同周期 Base；主要为 2024 起短窗口，不因高收益整体重写 |
| 3 | O46B2 | 68.63% | 16.17% | 2.615 | 2024-07-29—2026-05-15 | 先补 PIT 来源和同周期 Base；主要为 2024 起短窗口，不因高收益整体重写 |
| 4 | O46B4 | 72.56% | 21.25% | 2.412 | 2024-07-29—2026-05-15 | 先补 PIT 来源和同周期 Base；主要为 2024 起短窗口，不因高收益整体重写 |
| 5 | O46D2 | 65.18% | 16.90% | 2.359 | 2024-07-29—2026-05-15 | 先补 PIT 来源和同周期 Base；主要为 2024 起短窗口，不因高收益整体重写 |
| 6 | O20B3 | 60.95% | 13.61% | 2.189 | 2024-07-01—2025-12-31 | 先补 PIT 来源和同周期 Base；主要为 2024 起短窗口，不因高收益整体重写 |
| 7 | O46C1 | 62.74% | 17.77% | 2.141 | 2024-07-29—2026-05-15 | 先补 PIT 来源和同周期 Base；主要为 2024 起短窗口，不因高收益整体重写 |
| 8 | O46C2 | 62.46% | 17.65% | 2.137 | 2024-07-29—2026-05-15 | 先补 PIT 来源和同周期 Base；主要为 2024 起短窗口，不因高收益整体重写 |
| 9 | O46D1 | 62.39% | 18.42% | 2.136 | 2024-07-29—2026-05-15 | 先补 PIT 来源和同周期 Base；主要为 2024 起短窗口，不因高收益整体重写 |
| 10 | O46B5 | 62.01% | 20.24% | 2.070 | 2024-07-29—2026-05-15 | 先补 PIT 来源和同周期 Base；主要为 2024 起短窗口，不因高收益整体重写 |

### 可转债
| 序号 | 旧策略标识 | 原年化 | 原最大回撤 | Sharpe | 原窗口 | 建议 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | iter05/C2 | 20.48% | 25.92% | 1.164 | 2018-08-01—2026-05-15 | 暂缓整体迁移；需转股、强赎、退市、交易单位等执行支持；历史未获晋级 |
| 2 | iter06/D4 | 20.32% | 25.28% | 1.159 | 2018-08-01—2026-05-15 | 暂缓整体迁移；需转股、强赎、退市、交易单位等执行支持；历史未获晋级 |
| 3 | iter06/D2 | 21.21% | 28.17% | 1.154 | 2018-08-01—2026-05-15 | 暂缓整体迁移；需转股、强赎、退市、交易单位等执行支持；历史未获晋级 |
| 4 | iter10/B3 | 22.09% | 25.12% | 1.144 | 2018-08-01—2026-05-15 | 暂缓整体迁移；需转股、强赎、退市、交易单位等执行支持；历史未获晋级 |
| 5 | iter06/B4 | 18.45% | 23.20% | 1.129 | 2018-08-01—2026-05-15 | 暂缓整体迁移；需转股、强赎、退市、交易单位等执行支持；历史未获晋级 |
| 6 | iter06/D1 | 20.16% | 28.33% | 1.129 | 2018-08-01—2026-05-15 | 暂缓整体迁移；需转股、强赎、退市、交易单位等执行支持；历史未获晋级 |
| 7 | iter06/D3 | 19.92% | 28.58% | 1.128 | 2018-08-01—2026-05-15 | 暂缓整体迁移；需转股、强赎、退市、交易单位等执行支持；历史未获晋级 |
| 8 | iter06/A2 | 21.19% | 27.26% | 1.124 | 2018-08-01—2026-05-15 | 暂缓整体迁移；需转股、强赎、退市、交易单位等执行支持；历史未获晋级 |
| 9 | iter07/C2 | 20.08% | 30.52% | 1.121 | 2018-08-01—2026-05-15 | 暂缓整体迁移；需转股、强赎、退市、交易单位等执行支持；历史未获晋级 |
| 10 | iter07/C5 | 18.51% | 23.53% | 1.115 | 2018-08-01—2026-05-15 | 暂缓整体迁移；需转股、强赎、退市、交易单位等执行支持；历史未获晋级 |

短标识 C2/D4 等跨轮次会复用，所以加 iter 编号，不按裸 C2 合并。旧主表窗口为 2018-08-01—2026-05-15、费用 30bps；迁移需要可转债专有执行语义，不能为了榜单先搭一套新服务。

### 被动流 PFE
| 序号 | 旧策略标识 | 原年化 | 原最大回撤 | Sharpe | 原窗口 | 建议 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | PFE74-D05 | 29.78% | 0.84% | 3.401 | 2019-12-10—2026-04-13 | 排除可投资策略榜：残差、合成控制或零活动收益记分板 |
| 2 | PFE80-C01 | 31.28% | 15.14% | 1.872 | 2019-12-10—2026-04-13 | 排除可投资策略榜：残差、合成控制或零活动收益记分板 |
| 3 | PFE75-A03 | 33.47% | 9.20% | 1.819 | 2019-12-10—2026-04-13 | 排除可投资策略榜：残差、合成控制或零活动收益记分板 |
| 4 | PFE80-A01 | 33.47% | 9.20% | 1.819 | 2019-12-10—2026-04-13 | 排除可投资策略榜：残差、合成控制或零活动收益记分板 |
| 5 | PFE74-C05 | 33.47% | 9.20% | 1.819 | 2019-12-10—2026-04-13 | 排除可投资策略榜：残差、合成控制或零活动收益记分板 |
| 6 | PFE76-B03 | 36.35% | 42.54% | 1.488 | 2019-12-10—2026-04-14 | 不优先；原组件/安慰剂/标签等失败，且多条是同一旧曲线重述 |
| 7 | PFE81-A03 | 36.35% | 42.54% | 1.488 | 2019-12-10—2026-04-14 | 不优先；原组件/安慰剂/标签等失败，且多条是同一旧曲线重述 |
| 8 | PFE81-C03 | 29.62% | 36.40% | 1.474 | 2019-12-10—2026-04-14 | 排除可投资策略榜：残差、合成控制或零活动收益记分板 |
| 9 | PFE75-B02 | 25.49% | 26.09% | 1.428 | 2019-12-10—2026-04-13 | 排除可投资策略榜：残差、合成控制或零活动收益记分板 |
| 10 | PFE75-A05 | 27.83% | 39.60% | 1.374 | 2019-12-10—2026-04-14 | 排除可投资策略榜：残差、合成控制或零活动收益记分板 |

本节是原数字前列的审计观察名单，含上表已明确标出的参照/残差/参数条目，**不是十个已验证可投资、独立机制的策略**。

### 金融行业 FSTA
| 序号 | 旧策略标识 | 原年化 | 原最大回撤 | Sharpe | 原窗口 | 建议 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | FSTA03_month_end_top2_cost20 | 5.41% | 55.60% | 0.325 | 未逐项列明—未逐项列明 | 参考/参数变体，非十个独立机制；低收益且大回撤，不优先整批迁移 |
| 2 | frozen_2017_10bb6c9d_month_end_cost20 | 4.64% | 51.20% | 0.311 | 未逐项列明—未逐项列明 | 参考/参数变体，非十个独立机制；低收益且大回撤，不优先整批迁移 |
| 3 | FSTA02_month_end_top2_cost20 | 3.66% | 58.59% | 0.285 | 未逐项列明—未逐项列明 | 参考/参数变体，非十个独立机制；低收益且大回撤，不优先整批迁移 |
| 4 | FSTA03_20_trading_day_top2_cost20 | 2.58% | 61.57% | 0.249 | 未逐项列明—未逐项列明 | 参考/参数变体，非十个独立机制；低收益且大回撤，不优先整批迁移 |
| 5 | FSTA02_20_trading_day_top2_cost20 | 2.31% | 63.09% | 0.249 | 未逐项列明—未逐项列明 | 参考/参数变体，非十个独立机制；低收益且大回撤，不优先整批迁移 |
| 6 | FSTA03_month_end_top3_cost20 | 2.49% | 49.14% | 0.241 | 未逐项列明—未逐项列明 | 参考/参数变体，非十个独立机制；低收益且大回撤，不优先整批迁移 |
| 7 | FSTA03_stress_scale_lag252_month_end_top2_cost20 | 1.27% | 59.75% | 0.216 | 未逐项列明—未逐项列明 | 参考/参数变体，非十个独立机制；低收益且大回撤，不优先整批迁移 |
| 8 | FSTA02_consensus_lag252_month_end_top2_cost20 | 1.12% | 53.68% | 0.216 | 未逐项列明—未逐项列明 | 参考/参数变体，非十个独立机制；低收益且大回撤，不优先整批迁移 |
| 9 | frozen_2017_41619a7e_month_end_cost20 | 0.65% | 48.76% | 0.212 | 未逐项列明—未逐项列明 | 参考/参数变体，非十个独立机制；低收益且大回撤，不优先整批迁移 |
| 10 | frozen_2017_095c4caa_month_end_cost20 | 1.05% | 44.70% | 0.203 | 未逐项列明—未逐项列明 | 参考/参数变体，非十个独立机制；低收益且大回撤，不优先整批迁移 |

本节是原数字前列的审计观察名单，含上表已明确标出的参照/残差/参数条目，**不是十个已验证可投资、独立机制的策略**。

### 商品周期股票 CCE
| 序号 | 旧策略标识 | 原年化 | 原最大回撤 | Sharpe | 原窗口 | 建议 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | pit_nonferrous_equal_weight_month_end_top3_cost20 | 4.86% | 17.83% | 0.487 | 2017-01-03—2026-05-14 | 含等权、无状态和打乱控制；不能占独立策略名额，不优先扩 lane |
| 2 | pit_nonferrous_equal_weight_month_end_top5_cost20 | 4.86% | 17.83% | 0.487 | 2017-01-03—2026-05-14 | 含等权、无状态和打乱控制；不能占独立策略名额，不优先扩 lane |
| 3 | stock_momentum_only_20_trading_day_top5_cost20 | 9.75% | 60.98% | 0.434 | 2017-01-03—2026-07-08 | 含等权、无状态和打乱控制；不能占独立策略名额，不优先扩 lane |
| 4 | pit_nonferrous_equal_weight_20_trading_day_top3_cost20 | 9.18% | 56.87% | 0.421 | 2017-01-03—2026-07-08 | 含等权、无状态和打乱控制；不能占独立策略名额，不优先扩 lane |
| 5 | pit_nonferrous_equal_weight_20_trading_day_top5_cost20 | 8.96% | 54.56% | 0.420 | 2017-01-03—2026-07-08 | 含等权、无状态和打乱控制；不能占独立策略名额，不优先扩 lane |
| 6 | stock_factor_no_commodity_state_20_trading_day_top5_cost20 | 6.58% | 56.38% | 0.363 | 2017-01-03—2026-07-08 | 含等权、无状态和打乱控制；不能占独立策略名额，不优先扩 lane |
| 7 | state_date_shuffle_seed_2017_20_trading_day_top5_cost20 | 6.08% | 56.38% | 0.347 | 2017-01-03—2026-07-08 | 含等权、无状态和打乱控制；不能占独立策略名额，不优先扩 lane |
| 8 | exposure_symbol_shuffle_seed_2017_20_trading_day_top5_cost20 | 5.93% | 56.84% | 0.343 | 2017-01-03—2026-07-08 | 含等权、无状态和打乱控制；不能占独立策略名额，不优先扩 lane |
| 9 | state_date_shuffle_seed_2017_month_end_top5_cost20 | 5.87% | 55.20% | 0.341 | 2017-01-03—2026-07-08 | 含等权、无状态和打乱控制；不能占独立策略名额，不优先扩 lane |
| 10 | exposure_symbol_shuffle_seed_2017_month_end_top5_cost20 | 5.78% | 56.12% | 0.338 | 2017-01-03—2026-07-08 | 含等权、无状态和打乱控制；不能占独立策略名额，不优先扩 lane |

本节是原数字前列的审计观察名单，含上表已明确标出的参照/残差/参数条目，**不是十个已验证可投资、独立机制的策略**。

## 年化收益前列补充

避免只看 Sharpe 漏掉高收益高风险定义，下列列出各 lane 原年化排序中未进入上面十行的记录（同样仅限已恢复的 method 表及明确补入的摘要，不代表所有规范化记录均已成功回读）；其收益仍不可跨窗口/费用直接比较。AER76/77 已作上述单位校正。

### 趋势
| 年化位次 | 策略 | 年化 | 最大回撤 | Sharpe | 窗口 | 原报告标签/失败项 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 3 | I23-A01 | 20.83% | 37.39% | 0.817 | 2020-08-14—2025-12-01 | sharpe_uplift_0p10;drawdown_preservation;bad_window_improvement_3of4;bad_window_flip;active_q10;i09_daily_path_correlation;matched_negative_controls;pbo |
| 5 | I23-A04 | 19.73% | 36.92% | 0.777 | 2020-08-14—2025-12-01 | sharpe_uplift_0p10;drawdown_preservation;bad_window_improvement_3of4;bad_window_flip;positive_window_preservation;active_q10;cost20_direction;i09_daily_path_correlation;matched_negative_controls;pbo |
| 6 | I23-A02 | 17.76% | 34.61% | 0.722 | 2020-08-14—2025-12-01 | sharpe_uplift_0p10;bad_window_improvement_3of4;positive_window_preservation;active_q10;cost20_direction;i09_daily_path_correlation;matched_negative_controls;pbo |
| 7 | I11-C05 | 16.88% | 33.75% | 0.774 | 2020-08-14—2025-12-01 | bad_window_flip;negative_window_breadth |
| 8 | I24-C02 | 16.78% | 31.16% | 0.786 | 2020-08-14—2025-12-01 | sharpe_uplift_0p10;bad_window_flip;active_q10;cost20_direction;i09_daily_path_correlation;matched_negative_controls |
| 9 | I10-C01 | 16.25% | 35.58% | 0.745 | 2020-08-14—2025-12-01 | i09_a01_frontier;base_bad_window_flip;negative_window_breadth;negative_active_gap_budget;pbo |

### AER
| 年化位次 | 策略 | 年化 | 最大回撤 | Sharpe | 窗口 | 原报告标签/失败项 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | I76-C02 | 19.66% | 16.76% | 1.578 | 2017-08-24—2026-05-08 | closed |
| 2 | I76-C04 | 19.59% | 16.58% | 1.570 | 2017-08-24—2026-05-08 | closed |
| 5 | I76-C01 | 17.31% | 10.31% | 1.546 | 2017-08-24—2026-05-08 | closed |
| 6 | I76-D04 | 16.90% | 16.71% | 1.521 | 2017-08-24—2026-05-08 | over_intervention_closed |
| 7 | I76-D05 | 16.90% | 16.71% | 1.521 | 2017-08-24—2026-05-08 | component_dominated_closed |
| 8 | I76-E01 | 16.90% | 16.71% | 1.521 | 2017-08-24—2026-05-08 | closed |
| 9 | I76-E02 | 16.90% | 16.71% | 1.521 | 2017-08-24—2026-05-08 | closed |
| 10 | I76-E03 | 16.90% | 16.71% | 1.521 | 2017-08-24—2026-05-08 | closed |

### FIRE
| 年化位次 | 策略 | 年化 | 最大回撤 | Sharpe | 窗口 | 原报告标签/失败项 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | BFI09A4_incentive_after_drawdown_repair | 11.63% | 6.40% | 1.521 | 未逐项列明—未逐项列明 | Same-Risk Failed Layer |
| 2 | BFI11A5_sector_bank_report_wave_relative_strength | 11.58% | 6.51% | 1.541 | 未逐项列明—未逐项列明 | Same-Risk Failed Layer |
| 4 | BFI11A2_broker_breadth_consensus_state | 11.40% | 6.43% | 1.539 | 未逐项列明—未逐项列明 | Same-Risk Failed Layer |
| 5 | BFI11A1_report_attention_zscore_rebalance | 11.33% | 6.17% | 1.536 | 未逐项列明—未逐项列明 | Same-Risk Failed Layer |
| 6 | BFI09B4_post_unlock_absorption_reentry | 11.30% | 6.36% | 1.487 | 未逐项列明—未逐项列明 | Same-Risk Failed Layer |
| 7 | BFI09B1_upcoming_unlock_supply_pressure_veto | 11.28% | 6.17% | 1.497 | 未逐项列明—未逐项列明 | Same-Risk Failed Layer |
| 8 | BFI11C4_report_valuation_gap_alignment | 11.27% | 6.00% | 1.539 | 未逐项列明—未逐项列明 | Same-Risk Failed Layer |
| 9 | BFI09B2_unlock_type_concentration_risk | 11.25% | 6.36% | 1.496 | 未逐项列明—未逐项列明 | Same-Risk Failed Layer |

### EMN
| 年化位次 | 策略 | 年化 | 最大回撤 | Sharpe | 窗口 | 原报告标签/失败项 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 10 | EMN05-D3 | 20.80% | 28.83% | 0.722 | 2023-09-20—2026-04-20 | risk_not_paid |

### 小盘股
| 年化位次 | 策略 | 年化 | 最大回撤 | Sharpe | 窗口 | 原报告标签/失败项 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | O70D4 | 2166.81% | 5195.45% | 0.767 | 未逐项列明—未逐项列明 | 原表未列 |
| 2 | O81B2 | 2145.84% | 4929.83% | 0.740 | 未逐项列明—未逐项列明 | 原表未列 |
| 3 | O77B1 | 2140.87% | 5168.64% | 0.754 | 未逐项列明—未逐项列明 | 原表未列 |
| 4 | O82A3 | 2118.55% | 5126.56% | 0.741 | 未逐项列明—未逐项列明 | 原表未列 |
| 5 | O83B1 | 2118.03% | 5373.55% | 0.729 | 未逐项列明—未逐项列明 | 原表未列 |
| 6 | O70C1 | 2114.90% | 5142.72% | 0.741 | 未逐项列明—未逐项列明 | 原表未列 |
| 7 | O70C4 | 2088.54% | 5395.67% | 0.719 | 未逐项列明—未逐项列明 | 原表未列 |
| 8 | O81A3 | 2056.15% | 5442.21% | 0.709 | 未逐项列明—未逐项列明 | 原表未列 |
| 9 | O83B3 | 2054.89% | 5247.46% | 0.709 | 未逐项列明—未逐项列明 | 原表未列 |
| 10 | O80D5 | 2043.77% | 5538.21% | 0.694 | 未逐项列明—未逐项列明 | 原表未列 |

### 可转债
| 年化位次 | 策略 | 年化 | 最大回撤 | Sharpe | 窗口 | 原报告标签/失败项 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | iter10/B5 | 22.13% | 18.76% | 1.112 | 2024-02-01—2026-05-15 | 原表未列 |
| 5 | iter10/C4 | 20.76% | 26.80% | 1.017 | 2018-08-01—2026-05-15 | 原表未列 |
| 7 | iter06/C3 | 20.33% | 27.49% | 1.113 | 2018-08-01—2026-05-15 | 原表未列 |

### 被动流 PFE
| 年化位次 | 策略 | 年化 | 最大回撤 | Sharpe | 窗口 | 原报告标签/失败项 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | PFE76-E03 | 44.88% | 23.25% | 1.268 | 2018-12-11—2026-04-14 | not_promotion_ready |
| 2 | PFE76-A01 | 39.08% | 26.05% | 1.205 | 2018-12-11—2026-04-14 | not_promotion_ready |
| 3 | PFE76-D03 | 39.08% | 26.05% | 1.205 | 2018-12-11—2026-04-14 | not_promotion_ready |
| 4 | PFE76-D01 | 39.05% | 26.05% | 1.204 | 2018-12-11—2026-04-14 | not_promotion_ready |
| 5 | PFE76-D02 | 39.02% | 26.05% | 1.203 | 2018-12-11—2026-04-14 | not_promotion_ready |
| 6 | PFE76-D04 | 39.00% | 26.05% | 1.202 | 2018-12-11—2026-04-14 | not_promotion_ready |
| 9 | PFE76-E04 | 36.06% | 19.62% | 1.276 | 2018-12-11—2026-04-14 | not_promotion_ready |

### 金融行业 FSTA
| 年化位次 | 策略 | 年化 | 最大回撤 | Sharpe | 窗口 | 原报告标签/失败项 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 10 | FSTA01_month_end_top3_cost20 | 0.88% | 52.12% | 0.188 | 未逐项列明—未逐项列明 | 原表未列 |

### 商品周期股票 CCE
年化前十均已出现在该 lane 上表。

## 其余旧 lane

商品期货：可恢复摘要中，`gr120_reb20_g1x1_p2_50w` 为年化 3.94% / 回撤 8.43% / Sharpe 0.732；`donchian60x20_50w` 为 3.75% / 26.49% / 0.262；`ma120_50w` 为 -0.38% / 47.61% / -0.021。其余可见过滤/刹车变体也未显示足以优先新建期货执行支持的收益风险优势。未恢复出十个可同条件排名的独立完整策略，不能用单品种、参数扫描、分组归因凑数。

银行分红：旧税后/原始价/复权代理审计是同一策略的会计视图。税后事件口径约 24.38% / 12.01% / 1.429，原始价格口径约 16.61% / 14.86% / 1.021。不能把会计口径当成多个策略；其价值优先并入 FIRE 股息税与现金流核验。

## 如果安排后续复测，怎样避免再次做成迁移工程

- 首批只做三条主 lane 各一位代表；EMN 优先补现有缺项，已登记旧结果先核定义和执行一致性后才能复用。先登记精确旧定义与研究问题，用现有 signal/runtime/cohort 入口，不新建服务和一轮一脚本，不要求先搬完旧历史。
- 旧公式和新公式先在同一合法历史窗口核对目标及账户；来源、可交易性、现金和费用是正确性要求。若原只有组合收益代理，明确标注“重新实现可执行版本”，不宣称逐笔等价，也不直接沿用 headline。
- 标准周期为 2020—2026 逐年独立起账 + 连续账户；截止日、初始资金和费用统一冻结。同年度同现金流比较真实 Base、必要简单风险参照。其他历史约定的情景周期从现有合同恢复，不以本次八格清单取消它们。
- 对数据合法覆盖不足的年份明确不可评估，不倒灌数据、不把缺失填零、不凭新框架身份享受之前仅对具体 Base 授权的例外。尤其 AER 588000 上市前例外并未普遍授权给新候选。
- 报告逐年收益/回撤、合并年度证据、最差年度及真实连续账户回撤。趋势沿用已授权的年度合并证据主判定；不能拼接年度现金重置净值替代连续回撤。
- 旧未晋级项保留为解释材料；不把所有旧阈值升级成“禁止复测”的新门。复测完成与实盘替代分开，结果不理想也可完整结案。
- 记录共用能力复用、src 外手写代码、纯机器阶段耗时、失败/返工和全程墙钟；不为了压测重复计算已有同口径成功账户。
- 完成这一小批即可继续新研究，除非出现明确的来源/金融正确性问题，不以“全部旧 Top10 尚未搬完”继续延后。

## 证据与可追溯性

原始查库快照、方法表回读结果、当前框架索引与本次筛选行保存在：

`//FNOS/backtesting_archive/quant_research/audits/legacy-top10-screen-20261115`

关键文件：`runs.json`、`items.json`、`windows.json`、`metrics.json`、`gates.json`、`summaries-mysql.json`、`method-documents-mysql.json`、`method-rows.json`、`method-readbacks.json`、`current-framework-index.json`、`review-selected-rows.json`。

`initial-*` 和 `method-screen.json` 是中间筛选产物，存在本文已纠正的单位/范围限制，不能单独拿作最终排名。本文和 `review-selected-rows.json` 的建议栏是本次判断；原始 run、指标和失败记录保持原样。普通报告保留在 Git 工作区，本轮未提交，也未把普通文档另做 NAS 归档。

后续反证/来源说明重点 run：

- `20260617_adaptive_etf_rotation_iter77_research_retrospective`
- `20260617_adaptive_etf_rotation_iter78_path_distinct_sleeve_combo_data_probe`
- `20260728_trend_iter23_capital_supply_clearing_full_capital_replacement_deep_retrospective`
- `20260729_trend_iter24_constituent_fundamental_denominator_repricing_full_capital_replacement_deep_retrospective`
- `20260830_trend_live_window_candidate_comparison`
- `20260713_equity_market_neutral_iter42_exact_execution_base`
- `20260519_commodity_futures_combined_2018_2026_directional_retest`
- `20260520_commodity_futures_group_rotation_fixed_rule_holdout_replay`
- `20260510_bank_dividend_tax_aware_return_audit`

AER76/77 单位依据为旧生成代码 `scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter77_execution_turnover_cost_router_batch.py` 等原赋值；只读取，未调用其策略实现。

### 表格源文档

每行是 MySQL `research_artifact_document` 的 run / logical_name 与该源对象登记 SHA；详行见上述机器快照。

| run | logical_name | 登记 SHA256 |
| --- | --- | --- |
| 20260611_small_cap_opt14_research_round | method_results.csv | 9365ea6fbbe05052f45d5a92f4331a23fe33786e760709837ff5ec7cf08d4714 |
| 20260612_small_cap_opt15_research_round | method_results.csv | 73805034e6c3fbad9268ac8d4412f6c73acacf497e2901d2b0b5b81d73be106e |
| 20260614_small_cap_opt20_data_supported_next_contract_round | artifact_paths/method_results | 46094749ee48505c4934488f3cb61160f31d3ae1d631b56106c6b54220a9bd5b |
| 20260616_small_cap_opt46_dual_moneyflow_round | artifact_paths/method_results | 4f854310ff84f80b46c0f4b12b61c38bdf17d3e1d385677247a807d5f6fc87bc |
| 20260617_adaptive_etf_rotation_iter76_etf_pool_defensive_leg_batch | artifact_paths/method_results | 50e92a59d35f373c6738ecdf0805e44072dc0fb65122d785dca396abd43a35b5 |
| 20260617_adaptive_etf_rotation_iter77_execution_turnover_cost_router_batch | artifact_paths/method_results | 540748110249033f8da089b482f5dd8735a0ce16592e7e26fa856ea45625f430 |
| 20260617_equity_market_neutral_iter01_cheap_smoke | artifact_paths/method_results | e282c4ff6c3f090694c6f39df7caaccf781a1a271498ea6fe2cf2f8fad51bdfd |
| 20260617_equity_market_neutral_iter02_cheap_smoke | artifact_paths/method_results | e680621e9369460fb4370a1a70a1a7f12b8119ebb79b8b668d08ad111d8a3353 |
| 20260618_bank_fire_fire_iter07_passive_flow_crowding_exact_base_round | artifact_paths/method_results | e08b0d5038693edd42e970fd607bba1bdcf7f9eaf00d407fb6ccfd7ddce07826 |
| 20260618_bank_fire_fire_iter09_governance_supply_exact_base_round | artifact_paths/method_results | 481c47857bab686b9187bdc043b64049df4c6f988a3809ce23144f870f779b98 |
| 20260618_convertible_bond_rv_iter05_round | artifact_paths/method_results | e20aedeb69f1b1718c5224edba3f72df565e832384a653e33d88ce36846b9a40 |
| 20260618_convertible_bond_rv_iter06_round | artifact_paths/method_results | 70ab404c9b06a7061cde1ded8c37c8e199221fa3b4abf33aed833037f76630d4 |
| 20260618_convertible_bond_rv_iter07_round | artifact_paths/method_results | 81fb651e7e67699ab82bb8d85910b4f6c656db91c1f2a965c6a7f04b65ec3cb5 |
| 20260618_convertible_bond_rv_iter10_round | artifact_paths/method_results | 4e387e785516096c18e7c193e10ec2356bba9ff71dffc8e6c46a04acc6b86e45 |
| 20260618_equity_market_neutral_iter05_cheap_smoke | artifact_paths/method_results | 9dcc37c6185814abcb4ff7a62eba296591282c1afedce99a321f5f2731de21d0 |
| 20260618_equity_market_neutral_iter07_cheap_smoke | artifact_paths/method_results | 68f9537a80c3d9eeb7328c6d17a7588d1016f4ea362477fe1c47748aa492d3c9 |
| 20260618_small_cap_opt70_base_mechanism_round | artifact_paths/method_results | 4118a8b1fcf4d3572282c5090c7d0e96d4aef3e99b921cf9ca5d2ddecce5e0c4 |
| 20260618_small_cap_opt77_cross_round_artifact_ensemble_round | artifact_paths/method_results | 300a0726b55b0e144275f540d143c1385423ea31a59602f3bbef170c8f3d440f |
| 20260619_equity_market_neutral_iter15_macro_flow_risk_budget | artifact_paths/method_results | 6dc81862b595e0d6ac0b27192ea82b0107c1f773655046e182b961d8ab55d9fb |
| 20260625_bank_fire_fire_iter11_research_report_attention_exact_base_round | artifact_paths/method_results | 1445467399dd6cef82b6df60ec0d6c0cdd2146718226595ebc6ba1e62743f500 |
| 20260625_bank_fire_fire_iter13_market_state_value_liquidity_round | artifact_paths/method_results | de5fef08f32f31ae99de82f552432a59b1789da0c06b57fd23d8bf40cdd92dc1 |
| 20260625_small_cap_opt80_train_only_model_round | artifact_paths/method_results | dec312a2c6c80414a5b54a62f3c4926d11f71f1ce56818a49c1133806c71f3ee |
| 20260625_small_cap_opt81_execution_friction_round | artifact_paths/method_results | 170631ad91f2270cd237ba24c63287dc63ee89b86b07ebfd956e8866633341e3 |
| 20260625_small_cap_opt82_adjustment_absorption_round | artifact_paths/method_results | 71c7c106397665b84e91b4f635d3737d060b471e70c77d2ba76d0dbf1f06756e |
| 20260625_small_cap_opt83_index_futures_risk_budget_round | artifact_paths/method_results | 95137ff0b39d118f02059e64d81b032e5e1983525006548f438c3ce19b14762b |
| 20260627_bank_fire_fire_iter21_report_distilled_income_sleeve_round | artifact_paths/method_results | 802c43b5831419900c8e9af9e67faf737f01eeefb90bed100035f6998f7d2b77 |
| 20260629_passive_flow_event_iter74_goal_round_01_reopen_state_anchor_residual_and_contract_reset | artifact_paths/method_results | 40e32ff5f4b2ff093141e27a086c84177b392be299b3c2a177326bb527925fee |
| 20260629_passive_flow_event_iter75_goal_round_02_data_supported_e04_same_calendar_production_object_proof | artifact_paths/method_results | f2681b72ca823fa4086838084dfcb1266c1d3e306c73bd93a6aec33e1a16dd26 |
| 20260629_passive_flow_event_iter76_goal_round_03_fixed_low_freedom_family_breadth_validation | artifact_paths/method_results | 0c1653cef719efeecfa22633e227f2418c8746a215d7dfd9ba293d5aee8346a5 |
| 20260629_passive_flow_event_iter80_goal_round_07_anchor_residual_and_independence_validation | artifact_paths/method_results | ac4a641a669753356793570426046205094cd70653e9969dd76f3b888a7604fe |
| 20260629_passive_flow_event_iter81_goal_round_08_deployment_boundary_or_route_closeout | artifact_paths/method_results | 9e84d151a10c7c13226f6a9a8b010deea2ad80c85f982a87b0104b6e7f9c9bf1 |
| 20260711_cce_2017_insight_cheap_smoke | artifact_paths/method_results | 117dae8ba51c4e9077947055be7359f1ceba12ace35879cc31f45e99cfc386ee |
| 20260711_cce_2017_insight_cheap_smoke | method_results.json | bafeb15df23fdb0f3d62201f38194b24ae8628e1f58ee8ccb129a04c7b2f0a89 |
| 20260711_cce_2017_insight_cheap_smoke_v3 | method_results.json | b234e1f5f3488bdd054a4f3581feb0d0fbdb119c966f49186a3e9c1db481ef6e |
| 20260711_fsta_2017_insight_cheap_smoke_v2 | artifact_paths/method_results.csv | f19e43e9f115647b688da83ddc40cb0ed304367db60284e788bfbba45be5c225 |
| 20260711_fsta_2017_insight_cheap_smoke_v2 | method_results.json | 9a44254d15d4a15c9c515c531cd6081b062759ee3cba3abcc50ceac32b38519d |
| 20260711_fsta_2017_insight_cheap_smoke_v4 | artifact_paths/method_results.csv | 889b325f7de981d77043814a661ca62b2a4e9c0f7ef98e13e3590e92a6214e34 |
| 20260713_equity_market_neutral_iter42_exact_execution_base | summary.json | 4fbe329a50a174cdbea1aa3984d14d0764cdb2d1422de4b1ec25d3e291a91c9e |
| 20260723_adaptive_etf_rotation_iter152_option_surface_retrospective_v1 | artifact_paths/same_risk_gate_matrix | 4ee38dfb2cb17bd55d1b66c7f1ce672f113c08211e65c2c60e3830db56b41822 |
| 20260723_adaptive_etf_rotation_iter152_option_surface_smoke_v1 | artifact_paths/method_results | c213f37c59eed43a9a6db8020a27766639e4717c9800c2cea9b90600590d4881 |
| 20260724_trend_iter10_constituent_realized_fundamental_capex_quality_confirmation | artifact_paths/method_results | 76d1efcc22868a7496a320d0296b3243c450fb1feca8938d0fbe76eb03ff1805 |
| 20260725_trend_iter11_common_beta_convexity_crisis_alpha_replacement | artifact_paths/method_results | 85dda698058112de75a4a77dff2e5f6b78f2624da85c44589e241eb754dd56cf |
| 20260725_trend_iter12_report_narrative_beta_polarity_replacement | artifact_paths/method_results | 9d923d05441281e686d191d3c023c7592913da64890ef0f0a1c059fb1c0d9d2b |
| 20260727_adaptive_etf_rotation_iter169_identified_flow_smoke_v1 | artifact_paths/method_results | 226e04cdc8be6477bb30aeb1d08871d0473b8ae30e87bfd27ebe8e2ba81f31b2 |
| 20260728_trend_iter23_capital_supply_clearing_full_capital_replacement_deep_retrospective | artifact_paths/method_results | 14f6a583d41b586c6183e106637785e083d2f67c25ba5a20f5d235fe821d27c5 |
| 20260729_trend_iter24_constituent_fundamental_denominator_repricing_full_capital_replacement | artifact_paths/method_results | 5b3a6593a1e3044fe754b4c3ae0531a37210a8d9d1b669a4eaf8ff322a3ea2fe |
| 20260729_trend_iter24_constituent_fundamental_denominator_repricing_full_capital_replacement_deep_retrospective | artifact_paths/method_results | 14c05cd648fea890281d9786b91ef444fe2d1452d3b26c288a97fe90174f815f |
| 20260909_iter194_broad_fifteen_v1 | artifact_paths/method_results | a9ced95f0370c2a47c927617ab920dc0c53dca476d91d7e950679adfa15da69d |
