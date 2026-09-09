# bank_fire_cashflow / 40

每个编号计一个独立机制。控制、成本、延迟和提款情景不重复计数。

## F40-01 · 应收占用与利润兑现

应收占用与利润兑现能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：-accounts_receiv / total_assets; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`c30670941156349f7d84383b8e1f32a0c7184d88a0999f8408d42d001aebe858`

## F40-02 · 供应商信用的经营融资价值

供应商信用的经营融资价值能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：accounts_pay / total_assets; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`ad027857f73b9defd9db68f5fe142ab54a5044de317ba1131a59345ce06cbe22`

## F40-03 · 客户预付款与订单兑现

客户预付款与订单兑现能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：(contract_liab or adv_receipts) / total_assets; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`60a78415197ed55220b8b63024a3d3b5b91bac9244a43fff928e4841c47b4a79`

## F40-04 · 研发支出转化为经营利润

研发支出转化为经营利润能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：operate_profit / revenue × rd_exp / revenue; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：income_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`c5bc76e4587e120ad71b2762bb582a295f888685f5d8c42795b6692ba7183b28`

## F40-05 · 毛利与企业定价能力

毛利与企业定价能力能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：(revenue - oper_cost) / revenue; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：income_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`142ad7826adb8ae6d974ec270c44a5bcb4f6c0043b3e00072ff0580f767c0676`

## F40-06 · 期间费用约束与股东回报

期间费用约束与股东回报能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：-(total_cogs - oper_cost) / revenue; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：income_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`fcfa95d8f1802bfb8ae3f89cef178e5b0ffdd1e3bff2019a2ece06d52a088d16`

## F40-07 · 少数股东分配对上市股东收益的影响

少数股东分配对上市股东收益的影响能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：n_income_attr_p / positive n_income; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：income, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`3fba4d9295dad86fcd0008b89e538aff45e3acc31f5f98fa8e87be4c0f2195e0`

## F40-08 · 扣非收益的可持续性

扣非收益的可持续性能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：profit_dedt / abs(n_income_attr_p); top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：eps_supplement, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`51c9c491a1de2d899a5eeeec0710d2e84084581a5437fd53475aae12a9078cfd`

## F40-09 · 财务杠杆与再融资脆弱性

财务杠杆与再融资脆弱性能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：-debt_to_assets; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：indicator, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`57c753058f82e97e4c54bfb77123a591370ccad085a051a41fc0720f45b5f419`

## F40-10 · 在建工程与已投产资产的兑现

在建工程与已投产资产的兑现能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：-cip / (fix_assets + cip); top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`d1b9b135f963587e51cf762ea98a4350a81d443e74d3c89fed9734c7c106499b`

## F40-11 · 资产使用效率与经营回报

资产使用效率与经营回报能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：revenue / total_assets; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：income_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`b3440a2207b4d33a6a746c4d98aa613b369181f077dbdf24524b47c7bcb652a8`

## F40-12 · 无形资产承载的估值脆弱性

无形资产承载的估值脆弱性能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：-intan_assets / total_assets; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`f436bbaa42d6682d8697afada49648ca17d6c1738033b3f7049355b678d0b9ba`

## F40-13 · 扩产是否由经营现金自我支持

扩产是否由经营现金自我支持能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：(n_cashflow_act - c_pay_acq_const_fiolta) / total_assets; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：cashflow, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`6e6ecf019fde42dbfff269083ef01d7e9cd3fceab9f7f636117d77f0872b2d9d`

## F40-14 · 可分配现金与市值的回报补偿

可分配现金与市值的回报补偿能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：n_cashflow_act / (circ_mv * 10000); top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：cashflow, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`565c83fe3abdb9bb04acfdfe78da194d5b6d28710bb08593c8d7159d2e4489b1`

## F40-15 · 库存占用与营运资本压力

库存占用与营运资本压力能提高固定家庭支出规则下、税费后的可投资资产回报，而非靠减少提款获胜。

- 公式：-inventories / total_assets; top-10 residual score; quarterly formation; 75% equities and 25% government funds; fixed 8% reserve/4% withdrawal
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`5e2c3cf8eec8ef7865b92caf3a065395cf4387c1b146d9104198136f5ff02006`
