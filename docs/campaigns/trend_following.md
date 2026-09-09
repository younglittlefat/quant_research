# trend_following / 42

每个编号计一个独立机制。控制、成本、延迟和提款情景不重复计数。

## T42-01 · 申购确认趋势延续

申购确认趋势延续能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：creation_diffusion; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：shares, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`62b6c7ea62155218409b035c919b303140cf38cb5728f9bd949c494ed668a257`

## T42-02 · 赎回吸收后的趋势韧性

赎回吸收后的趋势韧性能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：redemption_absorption; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：shares, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`23ec1666aa7db6afd8ea4cbf96f0f3253a3b31c493a5e4f50a8b9b82b4a1dba3`

## T42-03 · 净值增长与溢价推动的趋势区分

净值增长与溢价推动的趋势区分能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：20-session change of available NAV, adjusted for declared splits; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：shares, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`900bf2508c5199acf5266a770e8f394d4f67403a0c651d27e5eab4c3c328d499`

## T42-04 · 盘中成交承接与隔夜跳空的延续差异

盘中成交承接与隔夜跳空的延续差异能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：20-session log close/open minus log open/pre_close; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：etf_quotes, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`e22f918c487f2156a6ccc3ef6cc5d6dcbc4ecb85f28b52402d0bb1e76d014b30`

## T42-05 · 成交活跃度扩散是否支持持续趋势

成交活跃度扩散是否支持持续趋势能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：liquidity_attention; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：etf_quotes, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`44133056744e109967f08b9a56efeb09eee6402044072dc93985651d04785754`

## T42-06 · 资金撤离和加速回撤的联合趋势失效

资金撤离和加速回撤的联合趋势失效能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：20-session creation fraction plus 20-session drawdown; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：shares, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`a73a7996befe8e4607821d51f17a1d489b1dfae98f26c7730fc2c2a392b81cd9`

## T42-07 · 国内股票广度对独立资产趋势的确认

国内股票广度对独立资产趋势的确认能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：fraction of domestic equity families in positive 63-session trend × domestic exposure; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：etf_quotes, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`30e8863df6e0aeef1b41fd42f642cc9e3405be5eedf4a91c81d64593a36bcc3e`

## T42-08 · 资金条件与债券趋势持续性

资金条件与债券趋势持续性能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：negative 20-session SHIBOR change × duration exposure; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：shibor, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`cf9986f20c0c172795b3f330fa04251530549d4dda8f3becd7eef00641072719`

## T42-09 · 信用扩张对国内股票趋势的确认

信用扩张对国内股票趋势的确认能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：credit_absorption; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：margin, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`6ae282ad589f081acccd9350d00f51acb16d8fc124428ecc28c48c15d013e801`

## T42-10 · 汇率收益是否支持海外ETF趋势

汇率收益是否支持海外ETF趋势能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：currency_translation; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：fx, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`f4339694aa1507a03711ede9c3edd1a2546b071807372a0d87dbdf030742e1d1`

## T42-11 · 实物商品对生产企业趋势的领先确认

实物商品对生产企业趋势的领先确认能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：upstream_transmission; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：etf_quotes, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`2612c0544b46e1cfb2ba964e68ff77824f9a9f8191a715afbe65a60b0a796d47`

## T42-12 · 估值久期与增长风格趋势失效

估值久期与增长风格趋势失效能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：negative real-yield change × growth exposure; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：treasury, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`b75ec9f593f263cb3dafd06bf21c4f3340d0f9cb6cfef4da5647fe1801efcbc9`

## T42-13 · 通胀补偿与实物资产趋势延续

通胀补偿与实物资产趋势延续能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：inflation_real; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：treasury, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`5e48e6112fedd2f65d23fbd16350729f42c4f07041b086a0cece06574984efc9`

## T42-14 · 制造业需求扩张是否支持周期趋势

制造业需求扩张是否支持周期趋势能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：demand_cycle; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：pmi_initial, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`4da0e27e73a42f1a758c86bfeb81686ecd70e65fb3892c1fdd1f6af70006a176`

## T42-15 · 股债等资产共振对趋势组合失效的预警

股债等资产共振对趋势组合失效的预警能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：hedge_diversification; 63/126-session positive trend; top 4; feature-confirmed weights; every 5 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：etf_quotes, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`10036a4e9c5261d5ad5fb3748cbee8063888f2d0074d5906d10240d395816ac7`
