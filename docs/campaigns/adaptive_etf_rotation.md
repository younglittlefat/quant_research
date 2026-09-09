# adaptive_etf_rotation / 196

每个编号计一个独立机制。控制、成本、延迟和提款情景不重复计数。

## A196-01 · 资金期限溢价与债券久期

资金期限溢价与债券久期能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：(SHIBOR 3m-ON) × government-duration exposure; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：shibor, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`bb014027deac4748fbb40e1c6e14933decc1991b315aa87d1d43790462e67a37`

## A196-02 · 融资收紧下的资产流动性迁移

融资收紧下的资产流动性迁移能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：20-session SHIBOR 1w change × cross-sectional log ADV; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：shibor, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`08d9ea3f3cbe9e76a269cf845246076353118318ee6a7bed66dca75b21feb47d`

## A196-03 · 大中盘估值差的配置补偿

大中盘估值差的配置补偿能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：inverse PE of corresponding domestic benchmark; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：valuation, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`dc4494ef1c102ef39c3e1a4c6bdf072d65179b3453cde50348f981cbb2c88763`

## A196-04 · 通胀补偿重估与实物资产

通胀补偿重估与实物资产能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：20-session US breakeven change × real-asset exposure; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：treasury, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`f623b80d6e3499b66e03c494e4289d5f7765db7ca484e6edc903e6ba35b60c29`

## A196-05 · 已公布制造业景气与周期利润

已公布制造业景气与周期利润能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：initial PMI minus 50 × cyclical-minus-defensive exposure; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：pmi_initial, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`2c72ab5a530cc42287270c5d4ff1f02617f00e865ef78442bd2807810f882698`

## A196-06 · 融资偿还压力与金融中介盈利

融资偿还压力与金融中介盈利能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：20-session net margin financing / balance × financial exposure; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：margin, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`70b0e97b2d3298691ab00e845d5b15fb5299d460ffaa80ccd2c15ced7280f1c7`

## A196-07 · 未对冲海外资产的汇率传导

未对冲海外资产的汇率传导能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：20-session local currency appreciation versus USD × regional exposure; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：fx, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`5f86b9c358952d6cbd136e36029da0260f8739a6f97c0504cef716062dbf2d66`

## A196-08 · 一级申购向资产价格扩散

一级申购向资产价格扩散能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：20-session sum of split-neutral fund creation fractions; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：shares, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`db8dce8ecf997be35c0748bf165e3dfb23c5da66b5c80c9928161d55dc48436d`

## A196-09 · 赎回供给被二级市场吸收

赎回供给被二级市场吸收能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：negative fund flow × positive 20-session total return; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：shares, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`bb724603d1bdb1702cc9e7ed259a5704b281e76bb240f6629ee470399661294f`

## A196-10 · 本地基金公布净值偏离回归

本地基金公布净值偏离回归能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：negative market-price / available NAV dislocation, domestic funds only; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：shares, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`cfb0a362644f46091976a5bf74d3ed6682c19a1769c758f81da5ab9c03fe9a34`

## A196-11 · 实物商品与生产企业的利润传导

实物商品与生产企业的利润传导能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：commodity-fund return minus producer-equity return × producer exposure; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：etf_quotes, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`6da2fa392d7ce0872bf502a58fdaa264c526b35b3590d25cfeefcbb0ab00d4f8`

## A196-12 · 下跌共振变化后的分散化价值

下跌共振变化后的分散化价值能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：negative 63-session correlation to domestic broad-equity return; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：etf_quotes, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`fecf7ed8d4eb73f63e9ae958f46ff6f64171fc9239a5607cd1a878ab6fe5ebc3`

## A196-13 · 成交扩散与价格发现

成交扩散与价格发现能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：20-session log ADV growth times signed total return; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：etf_quotes, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`28ebbf2aec2286ab986f84769141bea32f5b2c41f22877501ade8f7416bd72b3`

## A196-14 · 负收益尾部结构与风险补偿

负收益尾部结构与风险补偿能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：negative mean of worst 20% returns over trailing 63 sessions; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：etf_quotes, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`fcbaeab4362f5afe37915940f4640a6f27acb82ab41a090c8548e529c979d358`

## A196-15 · 同指数载体的流动性竞争

同指数载体的流动性竞争能解释同一可交易集合、相同执行条件下的后续收益差异。

- 公式：within-family log ADV advantage over other available carriers; 63-session risk-adjusted momentum plus one standardized driver; top 4; every 20 sessions
- 证伪：同条件净年化未增加1个百分点、风险恶化、成本敏感性无增益或机制反向对照未被击败；统计证据不足则保留不确定性。
- 来源：etf_quotes, etf_quotes, native_actions
- 时点：仅形成日收盘前已公布信息；财务 max(ann_date,f_ann_date) 后一个交易日；外部数据使用已有 available_at；下一交易日原始开盘执行。
- 范围：PIT 42 ETF / 27 asset families; same-index carriers family-capped
- 对照：同来源有效集合、同账户、去除此项经济信息的控制 + 反向信息控制 + 成本/延迟压力；部署Base另行同日历比较。
- 历史差异：迁移后的机制适用边界研究：冻结完整组合与原始价格税费账户；保留历史失败，非旧公式重新寻优。ETF扩大经济资产族覆盖；股票引入本轮补齐的财务明细与机制级缺失掩码；FIRE扩大可投资现金来源。已有历史样本重复使用，仅探索。
- 定义哈希：`9f5a06b2bafdbb61e43d2da3ddd170e94b2fd0c79bb3ba74ac9229082afb8348`
