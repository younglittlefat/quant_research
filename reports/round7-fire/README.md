# FIRE Round7：历史同条件筛选与长期对照

筛选池在查看本轮收益前冻结：Iter09–15和BFI33/34的68条不同真实目标策略；其中49条完成原生回测和经济复盘，19条因511270持仓日期原价缺失未完成、不参与排序。这不是全lane历史最佳证明。

共同cohort：2019-01-02至2025-12-31，1699个交易日；各账户100万元独立空仓起账、原价/整手/10bps/T+1/1%前序ADV20，不提款。排序规则为Calmar、Sharpe、实际账户成本（交易费用加股息追税）、同分时策略ID。

相对Base/国债差值按未四舍五入的原始指标计算，表格保留两位；因此显示10.37%与10.52%时，原始差值四舍五入仍可能为-0.14个百分点。金额差同样用原数计算。

## 已冻结Top10

| 策略 | 年化收益 | 年化波动 | 最大回撤 | 相对每日Base年化差 | Calmar |
| --- | ---: | ---: | ---: | ---: | ---: |
| 每日Base | 10.52% | 6.50% | -5.99% | — | — |
| 国债买持 | 2.95% | 2.03% | -4.89% | -7.56pp | — |
| [已公告分红保护卖单](candidates/I12A5_c5_visible_dividend_order_protection/screen.md) | 10.38% | 6.68% | -5.69% | -0.14pp | 1.824 |
| [防守到期后双信号续期](candidates/I11C5_one_month_defense_expiry_dual_signal_renewal/screen.md) | 10.37% | 6.65% | -5.69% | -0.14pp | 1.823 |
| [小额交易合并与净额调仓](candidates/I12A2_c5_min_trade_band_netting/screen.md) | 10.38% | 6.65% | -5.70% | -0.14pp | 1.820 |
| [银行仓位按剩余趋势分配](candidates/I13C4_bank_sleeve_residual_trend_budget/screen.md) | 10.23% | 6.46% | -5.70% | -0.29pp | 1.794 |
| [银行目标分阶段调整](candidates/I12A3_c5_adv_participation_staged_execution/screen.md) | 10.56% | 6.61% | -5.89% | +0.05pp | 1.793 |
| [债券久期与回撤预算切换](candidates/I12B4_duration_drawdown_budget_router/screen.md) | 10.36% | 6.65% | -5.80% | -0.16pp | 1.786 |
| [融资与北向双压力续期](candidates/I12C2_margin_northbound_dual_pressure_renewal/screen.md) | 10.63% | 6.55% | -6.10% | +0.11pp | 1.743 |
| [提款顺序风险代理与再加仓](candidates/I13D5_sequence_risk_guardrail_re_risk_condition/screen.md) | 10.73% | 6.68% | -6.16% | +0.21pp | 1.741 |
| [融资与北向压力到期预算](candidates/I13C2_margin_northbound_dual_pressure_expiry_budget/screen.md) | 10.62% | 6.55% | -6.14% | +0.11pp | 1.730 |
| [按现金闲置代价部署缓冲金](candidates/I13D2_cash_buffer_opportunity_cost_deployment/screen.md) | 10.62% | 6.55% | -6.20% | +0.10pp | 1.714 |

## 全部已回测筛选策略

未入选的结果同样100%复盘，不删除亏损或弱结果。下表是收益风险描述，不是正式替代资格。

| 排名/策略 | 年化收益 | 波动 | 回撤 | 相对Base收益差 |
| --- | ---: | ---: | ---: | ---: |
| 1. [已公告分红保护卖单 / I12A5_c5_visible_dividend_order_protection](candidates/I12A5_c5_visible_dividend_order_protection/screen.md) | 10.38% | 6.68% | -5.69% | -0.14pp |
| 2. [防守到期后双信号续期 / I11C5_one_month_defense_expiry_dual_signal_renewal](candidates/I11C5_one_month_defense_expiry_dual_signal_renewal/screen.md) | 10.37% | 6.65% | -5.69% | -0.14pp |
| 3. [小额交易合并与净额调仓 / I12A2_c5_min_trade_band_netting](candidates/I12A2_c5_min_trade_band_netting/screen.md) | 10.38% | 6.65% | -5.70% | -0.14pp |
| 4. [银行仓位按剩余趋势分配 / I13C4_bank_sleeve_residual_trend_budget](candidates/I13C4_bank_sleeve_residual_trend_budget/screen.md) | 10.23% | 6.46% | -5.70% | -0.29pp |
| 5. [银行目标分阶段调整 / I12A3_c5_adv_participation_staged_execution](candidates/I12A3_c5_adv_participation_staged_execution/screen.md) | 10.56% | 6.61% | -5.89% | +0.05pp |
| 6. [债券久期与回撤预算切换 / I12B4_duration_drawdown_budget_router](candidates/I12B4_duration_drawdown_budget_router/screen.md) | 10.36% | 6.65% | -5.80% | -0.16pp |
| 7. [融资与北向双压力续期 / I12C2_margin_northbound_dual_pressure_renewal](candidates/I12C2_margin_northbound_dual_pressure_renewal/screen.md) | 10.63% | 6.55% | -6.10% | +0.11pp |
| 8. [提款顺序风险代理与再加仓 / I13D5_sequence_risk_guardrail_re_risk_condition](candidates/I13D5_sequence_risk_guardrail_re_risk_condition/screen.md) | 10.73% | 6.68% | -6.16% | +0.21pp |
| 9. [融资与北向压力到期预算 / I13C2_margin_northbound_dual_pressure_expiry_budget](candidates/I13C2_margin_northbound_dual_pressure_expiry_budget/screen.md) | 10.62% | 6.55% | -6.14% | +0.11pp |
| 10. [按现金闲置代价部署缓冲金 / I13D2_cash_buffer_opportunity_cost_deployment](candidates/I13D2_cash_buffer_opportunity_cost_deployment/screen.md) | 10.62% | 6.55% | -6.20% | +0.10pp |
| 11. [银行与债券共跌时的黄金防守 / I10P4_gold_joint_stress_short_guard](candidates/I10P4_gold_joint_stress_short_guard/screen.md) | 10.59% | 6.57% | -6.19% | +0.08pp |
| 12. [北向负面状态及时到期 / I11C3_northbound_negative_state_expiry](candidates/I11C3_northbound_negative_state_expiry/screen.md) | 10.47% | 6.55% | -6.14% | -0.05pp |
| 13. [宏观融资压力下限制银行仓位 / I13C1_macro_funding_stress_drawdown_cap](candidates/I13C1_macro_funding_stress_drawdown_cap/screen.md) | 10.51% | 6.47% | -6.19% | -0.01pp |
| 14. [有收益余量才降低波动 / I10P5_return_floor_vol_target](candidates/I10P5_return_floor_vol_target/screen.md) | 10.48% | 6.47% | -6.17% | -0.04pp |
| 15. [银行中度回撤后确认恢复再加仓 / I10P2_bank_drawdown_recovery_budget](candidates/I10P2_bank_drawdown_recovery_budget/screen.md) | 10.47% | 6.61% | -6.18% | -0.04pp |
| 16. [曲线与久期回撤控制债券风险 / I13B3_yield_curve_duration_drawdown_state](candidates/I13B3_yield_curve_duration_drawdown_state/screen.md) | 10.53% | 6.55% | -6.26% | +0.01pp |
| 17. [融资压力消退后分步恢复仓位 / I11C2_margin_pressure_decay_release_ladder](candidates/I11C2_margin_pressure_decay_release_ladder/screen.md) | 10.38% | 6.57% | -6.20% | -0.14pp |
| 18. [银行收益不足以补偿风险时转票息 / I11A5_cash_bond_carry_vol_budget_exchange](candidates/I11A5_cash_bond_carry_vol_budget_exchange/screen.md) | 10.47% | 6.43% | -6.28% | -0.05pp |
| 19. [低估值高股息时增加新资金预算 / I13D3_monthly_contribution_valuation_accelerator](candidates/I13D3_monthly_contribution_valuation_accelerator/screen.md) | 11.37% | 7.16% | -6.86% | +0.85pp |
| 20. [四资产边际收益风险调仓 / I10P1_four_asset_marginal_sharpe_band](candidates/I10P1_four_asset_marginal_sharpe_band/screen.md) | 9.55% | 6.08% | -5.81% | -0.97pp |
| 21. [用已公告待到账分红桥接现金 / I11A3_bank_dividend_pending_cash_bridge](candidates/I11A3_bank_dividend_pending_cash_bridge/screen.md) | 10.76% | 6.68% | -6.61% | +0.24pp |
| 22. [公开银行信息冲击后小幅防守 / I13C5_post_published_bank_fact_shock_state](candidates/I13C5_post_published_bank_fact_shock_state/screen.md) | 10.37% | 6.48% | -6.40% | -0.15pp |
| 23. [除息后价格恢复即解除禁入 / I11C1_exdiv_veto_rebound_release](candidates/I11C1_exdiv_veto_rebound_release/screen.md) | 10.02% | 6.61% | -6.24% | -0.49pp |
| 24. [正动量低相关恒生ETF仓位 / I15E4_hangseng_low_corr_growth_sleeve](candidates/I15E4_hangseng_low_corr_growth_sleeve/screen.md) | 10.40% | 6.53% | -6.48% | -0.12pp |
| 25. [上涨广度确认后允许银行加仓 / I10C1_bank_breadth_add_permission](candidates/I10C1_bank_breadth_add_permission/screen.md) | 10.81% | 6.89% | -6.74% | +0.29pp |
| 26. [大跌后用上涨广度确认重新入场 / I14D2_drawdown_reentry_breadth_confirmation](candidates/I14D2_drawdown_reentry_breadth_confirmation/screen.md) | 10.78% | 6.85% | -6.73% | +0.26pp |
| 27. [分散失效时降低银行预算 / I13C3_cross_asset_vol_corr_state](candidates/I13C3_cross_asset_vol_corr_state/screen.md) | 10.50% | 6.53% | -6.56% | -0.02pp |
| 28. [按税后收入与风险比配置 / I13D4_income_risk_contribution_allocator](candidates/I13D4_income_risk_contribution_allocator/screen.md) | 10.83% | 6.69% | -6.77% | +0.32pp |
| 29. [削减股息风险后的股息估值评分 / I9C3_dividend_stability_posterior_shrinkage](candidates/I9C3_dividend_stability_posterior_shrinkage/screen.md) | 10.40% | 6.80% | -6.57% | -0.11pp |
| 30. [PMI订单与库存恢复时增配银行 / BFI33A5_pmi_inventory_cycle_wf_attack](candidates/BFI33A5_pmi_inventory_cycle_wf_attack/screen.md) | 10.27% | 6.72% | -6.56% | -0.25pp |
| 31. [股息与持续支付能力双重筛选 / I14B3_dividend_yield_sustainability_double_gate](candidates/I14B3_dividend_yield_sustainability_double_gate/screen.md) | 10.29% | 6.53% | -6.68% | -0.23pp |
| 32. [财报前谨慎买入与公布后放行 / I11C4_report_calendar_post_release](candidates/I11C4_report_calendar_post_release/screen.md) | 9.90% | 6.49% | -6.43% | -0.62pp |
| 33. [按FIRE收入缺口分配风险 / I13D1_required_return_gap_risk_budget_router](candidates/I13D1_required_return_gap_risk_budget_router/screen.md) | 9.72% | 5.95% | -6.32% | -0.80pp |
| 34. [用证券ETF分担个股压力 / I15E2_bank_etf_capacity_valve](candidates/I15E2_bank_etf_capacity_valve/screen.md) | 10.46% | 6.52% | -6.83% | -0.06pp |
| 35. [只缩放主动仓位的波动控制 / I14D4_active_overlay_vol_target](candidates/I14D4_active_overlay_vol_target/screen.md) | 10.30% | 6.47% | -6.76% | -0.21pp |
| 36. [财报信息确认质量配置 / I14B5_report_revision_quality_confirmation](candidates/I14B5_report_revision_quality_confirmation/screen.md) | 9.99% | 6.50% | -6.67% | -0.53pp |
| 37. [质量估值组合挑选银行 / I14B1_pit_quality_valuation_bank_allocator](candidates/I14B1_pit_quality_valuation_bank_allocator/screen.md) | 10.20% | 6.56% | -6.83% | -0.32pp |
| 38. [边际夏普与融资压力决定银行比例 / I9A2_a1_a5_margin_marginal_sharpe_budget](candidates/I9A2_a1_a5_margin_marginal_sharpe_budget/screen.md) | 10.28% | 6.47% | -6.97% | -0.24pp |
| 39. [股息估值质量动量联合评分 / I9C1_quality_value_dividend_barbell](candidates/I9C1_quality_value_dividend_barbell/screen.md) | 10.04% | 6.76% | -6.90% | -0.48pp |
| 40. [盈利修正只用于剔除弱银行 / I9C4_report_revision_as_veto_not_alpha](candidates/I9C4_report_revision_as_veto_not_alpha/screen.md) | 9.97% | 6.57% | -7.08% | -0.54pp |
| 41. [信用扩张与PMI确认后增配银行 / BFI33A4_credit_impulse_wf_attack](candidates/BFI33A4_credit_impulse_wf_attack/screen.md) | 9.80% | 7.05% | -7.65% | -0.71pp |
| 42. [中证500期指压力释放后增配银行 / BFI34A2_ic_equity_risk_appetite_attack](candidates/BFI34A2_ic_equity_risk_appetite_attack/screen.md) | 8.97% | 6.73% | -9.17% | -1.55pp |
| 43. [沪深300及上证50期指压力释放 / BFI34A1_if_ih_hedge_pressure_release_attack](candidates/BFI34A1_if_ih_hedge_pressure_release_attack/screen.md) | 8.17% | 6.93% | -10.98% | -2.35pp |
| 44. [国债曲线陡峭化与短端宽松 / BFI33A1_curve_steepening_wf_attack](candidates/BFI33A1_curve_steepening_wf_attack/screen.md) | 7.39% | 6.68% | -9.99% | -3.13pp |
| 45. [回购融资与成交压力恢复 / BFI33A3_repo_stress_release_wf_attack](candidates/BFI33A3_repo_stress_release_wf_attack/screen.md) | 6.78% | 6.63% | -12.74% | -3.74pp |
| 46. [ETF期权恐慌缓和后重新入场 / BFI34A3_etf_option_put_call_reentry_attack](candidates/BFI34A3_etf_option_put_call_reentry_attack/screen.md) | 6.59% | 6.65% | -12.74% | -3.92pp |
| 47. [Shibor期限利差显示流动性缓和 / BFI33A2_shibor_liquidity_wf_attack](candidates/BFI33A2_shibor_liquidity_wf_attack/screen.md) | 5.48% | 6.64% | -13.91% | -5.03pp |
| 48. [市场跌停压力缓和后增配银行 / BFI34A4_limit_down_pressure_release_attack](candidates/BFI34A4_limit_down_pressure_release_attack/screen.md) | 5.95% | 6.75% | -16.48% | -4.57pp |
| 49. [龙虎榜净买吸收后增配银行 / BFI34A5_top_list_net_buy_absorption_attack](candidates/BFI34A5_top_list_net_buy_absorption_attack/screen.md) | 4.61% | 6.75% | -15.39% | -5.91pp |

## 原失败及整改

上次8进程执行发生1项MemoryError并中断末尾12项；原异常和未完成账户文件保留到artifacts/round7-fire/screen/failed-attempts。恢复时仅补13项、改为2进程，已有成功账户复用。

19条511270失败在旧market快照、Round6 SQL原件、直接fund_daily原件均查无相应日期记录，且缺可用于合法估值的停牌/无成交证明。原失败保留，不凭下一日pre_close猜造日行情。准确策略名单及原因见ranking.json的unranked和对应候选screen.md。

固定Top10的26个cohort×6情景共1560格已全部完成并经济复盘；另复用每日Base156格和旧国债96格。完整参考集1812/1872，国债余60格仍待口径确定，当前整体任务不能结案。详见[完整矩阵汇总](matrix-summary.md)和各策略matrix.md。

股票/其他lane没有在此子任务重开研究；FIRE原任务的5候选交付维持5/5/5，筛选和参考矩阵不凑新候选。所有结果仍受已暴露历史、当前输入版本、未独立未来确认限制，生产不变。
