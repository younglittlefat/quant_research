# FIRE58 来源扩展计划（仅来源，不生成目标或收益）

原冻结股票快照仅保留 `cashflow` 的 `n_cashflow_act`、购建现金，以及有限的 `balance_detail`；它没有销售商品收到现金、职工/税款现金支出、货币资金、短债和一年内到期非流动负债。2023 年年报的两个 Tushare VIP 端点各一个 2000 行权限探针成功，相关列的非空数见 `artifacts/research-sessions/research-eb07bfd254b7436fac6c1fef342cef2d/provider-probe.json`。探针页不能证明六年覆盖。

在 8000 积分合同内，按 2019—2024 年各年年报、`report_type=1`，分页取 `cashflow_vip` 的 `c_fr_sale_sg,c_paid_goods_s,c_paid_to_for_empl,c_paid_for_taxes,n_cashflow_act` 和 `balancesheet_vip` 的 `money_cap,st_borr,non_cur_liab_due_1y,total_assets,accounts_receiv` 及公告/报告期/修订标记。保存每页原响应、错误和 SHA；空页才确认分页终止，重复页不能当完成。仅使用实际源行和披露日及次交易日可用时点，不把当前厂商修订版说成首发 PIT。不填补缺值、不凭期末负债推断现金偿付。

完成后核覆盖、同报告期双年配对、可用日、单位、金融行业过滤和目标源池最小行数；收益前再冻结候选及控制。探针与获取均不运行 `stocks.targets` 或账户，也不观察任何收益。
