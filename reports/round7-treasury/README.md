# Round7：理论期初国债参考完成

用户选择后的国债156格全部新算并复盘；每日Base156及固定Top10的1560格复用并追加与新国债比较，共1872格。原五研究候选仍5/5、100%复盘，理论参考不凑数。

新国债普通场景100万元首日扣费买最大整手，提款场景保留8%现金储备。国债理论参考不限制容量，真实策略仍1%ADV20。所有情景仍有价格、费用、分红及现金账；这不是保证无风险收益。

## 策略索引

| 策略 | 回测/复盘 |
| --- | ---: |
| [511010国债ETF理论期初买持 / 511010_theoretical_initial_buy_hold_v1](candidates/511010_theoretical_initial_buy_hold_v1/theoretical-comparison.md) | 156/156 |
| [当前每日部署Base / bank_fire_i9a3_exdiv_reentry_margin_veto](candidates/bank_fire_i9a3_exdiv_reentry_margin_veto/theoretical-comparison.md) | 156/156 |
| [已公告分红保护卖单 / I12A5_c5_visible_dividend_order_protection](candidates/I12A5_c5_visible_dividend_order_protection/theoretical-comparison.md) | 156/156 |
| [防守到期后双信号续期 / I11C5_one_month_defense_expiry_dual_signal_renewal](candidates/I11C5_one_month_defense_expiry_dual_signal_renewal/theoretical-comparison.md) | 156/156 |
| [小额交易合并与净额调仓 / I12A2_c5_min_trade_band_netting](candidates/I12A2_c5_min_trade_band_netting/theoretical-comparison.md) | 156/156 |
| [银行仓位按剩余趋势分配 / I13C4_bank_sleeve_residual_trend_budget](candidates/I13C4_bank_sleeve_residual_trend_budget/theoretical-comparison.md) | 156/156 |
| [银行目标分阶段调整 / I12A3_c5_adv_participation_staged_execution](candidates/I12A3_c5_adv_participation_staged_execution/theoretical-comparison.md) | 156/156 |
| [债券久期与回撤预算切换 / I12B4_duration_drawdown_budget_router](candidates/I12B4_duration_drawdown_budget_router/theoretical-comparison.md) | 156/156 |
| [融资与北向双压力续期 / I12C2_margin_northbound_dual_pressure_renewal](candidates/I12C2_margin_northbound_dual_pressure_renewal/theoretical-comparison.md) | 156/156 |
| [提款顺序风险代理与再加仓 / I13D5_sequence_risk_guardrail_re_risk_condition](candidates/I13D5_sequence_risk_guardrail_re_risk_condition/theoretical-comparison.md) | 156/156 |
| [融资与北向压力到期预算 / I13C2_margin_northbound_dual_pressure_expiry_budget](candidates/I13C2_margin_northbound_dual_pressure_expiry_budget/theoretical-comparison.md) | 156/156 |
| [按现金闲置代价部署缓冲金 / I13D2_cash_buffer_opportunity_cost_deployment](candidates/I13D2_cash_buffer_opportunity_cost_deployment/theoretical-comparison.md) | 156/156 |

## 原件与验收

[用户选择与完整场景](authorization.md)；[冻结回执](receipts/freeze.json)；[复盘索引](receipts/reviews.json)。

NAS与独立验收回执完成后追加。旧96成功/60失败、所有旧报告和旧SHA保留。生产不变，零合格替代。
