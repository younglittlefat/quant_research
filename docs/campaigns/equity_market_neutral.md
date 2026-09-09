# equity_market_neutral / 53

每个编号计一个独立机制。控制、成本、延迟和提款情景不重复计数。

## E53-01 · 应收占用与利润兑现

应收占用与利润兑现能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：-accounts_receiv / total_assets; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`48b863eeb24450757fc2ac8880f3d5158b1dbc0a87b9ae377c092521c3739aa0`

## E53-02 · 供应商信用的经营融资价值

供应商信用的经营融资价值能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：accounts_pay / total_assets; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`72cf6ef1587d104c782cdded5bc11a1c28f9e209d0ed5c78105aced73a38ad3e`

## E53-03 · 客户预付款与订单兑现

客户预付款与订单兑现能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：(contract_liab or adv_receipts) / total_assets; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`e0005b674c802b03b99784b8d475e68eb438ad0d0bfe1d811e766d11678f56ad`

## E53-04 · 研发支出转化为经营利润

研发支出转化为经营利润能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：operate_profit / revenue × rd_exp / revenue; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：income_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`b72f086680ac138971c09e887035ab0f5023955436462383278b67ec7d43c4bc`

## E53-05 · 毛利与企业定价能力

毛利与企业定价能力能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：(revenue - oper_cost) / revenue; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：income_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`92fce6ad09c62891ccb9ebf33b1ff9c7a1781933abdfc297e87a35f53fe36b08`

## E53-06 · 期间费用约束与股东回报

期间费用约束与股东回报能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：-(total_cogs - oper_cost) / revenue; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：income_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`35f4467eac71846173c328367efde414f9adfaff9157c014ef02aec817970201`

## E53-07 · 少数股东分配对上市股东收益的影响

少数股东分配对上市股东收益的影响能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：n_income_attr_p / positive n_income; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：income, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`f137215866e4f9c595e05c5d0337bbaaf958ad6a4e6be6fbf95a1a5d49470854`

## E53-08 · 扣非收益的可持续性

扣非收益的可持续性能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：profit_dedt / abs(n_income_attr_p); top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：eps_supplement, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`d2ddf56394186add0676ccd18266112a2fa5e3236eaf4cec8732c72007571870`

## E53-09 · 财务杠杆与再融资脆弱性

财务杠杆与再融资脆弱性能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：-debt_to_assets; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：indicator, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`71b65b9320f4c2e7c64232069a1969f6026b6f08e30bd55dec715c67727590a4`

## E53-10 · 在建工程与已投产资产的兑现

在建工程与已投产资产的兑现能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：-cip / (fix_assets + cip); top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`08c8d4dc7555a65fabfdb445b9250f96cefd9e7a04925aa96f7817d1f0a5fb8c`

## E53-11 · 资产使用效率与经营回报

资产使用效率与经营回报能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：revenue / total_assets; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：income_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`3bbb75d73661307264bf9c53ddc0d5d73d4331b34d042920dff381461dd6a9b8`

## E53-12 · 无形资产承载的估值脆弱性

无形资产承载的估值脆弱性能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：-intan_assets / total_assets; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`bcc93d2a86376149e71b55c31780a024b2ffc77bad17ad54f732a5a35eca1c38`

## E53-13 · 扩产是否由经营现金自我支持

扩产是否由经营现金自我支持能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：(n_cashflow_act - c_pay_acq_const_fiolta) / total_assets; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：cashflow, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`4d057ddfcdd786ef1c7efb5e44b152e7ecba1ddb8b7a2bab04fa68980052c5b7`

## E53-14 · 可分配现金与市值的回报补偿

可分配现金与市值的回报补偿能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：n_cashflow_act / (circ_mv * 10000); top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：cashflow, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`ed3132f799c0927dc9fe70e89bae40bf43ae4d14ed52a09ca71e1cad3667baf8`

## E53-15 · 库存占用与营运资本压力

库存占用与营运资本压力能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：-inventories / total_assets; top-10 residual score; every 20 sessions; long-only and industry-capped
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：balance_detail, formation_features, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 沪深主板流通市值上70%；各机制仅使用当时非缺失来源；FIRE另含固定国债ETF。
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`81c95c4d34c58b80b4cb73bed5455bec2427e87e1228dee3ea45fa785200a14f`
