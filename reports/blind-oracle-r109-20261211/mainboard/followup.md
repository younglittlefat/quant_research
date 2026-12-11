# E4、E1、E2 后续窗口形成交接

O1 可从 [形成清单](bt-archive://quant_research/sha256/b8/e1/b8e14b187623e78ce8f2f3a47ffe5016074b86f37bd274d43e246e9103bc8579) 按 SHA-256、bytes 领取每个窗口的 targets、entries、audit、runtime。targets 内含完整 calendar、universe、grids。七个角色固定为 E4、E1、E2、M4、M1、M2、base，E/M 各 5 席、Base 15 席，原生 pre_open_v2，10 万元现金独立起账。形成不读取未来开盘成交或账户收益。每份目标及原生消费包均已归档并按原始字节回读。

| 窗口 | 完整账户范围 | 64 会话预热 | 会话数 / 形成池实体数 | E4 / E1 / E2 新增席次 | 原生行情引用 |
| --- | --- | --- | ---: | ---: | --- |
| Early | 2010-01-04 至 2017-12-29 | 2009-09-25 至 2009-12-31 | 1,944 / 3,426 | 1,385 / 1,924 / 1,233 | [Early](bt-archive://quant_research/sha256/d3/0e/d30e4035b38bdb749de61c02c8b3cfc206ae2ca2f7d4f1dc36ad43ce059986b1) |
| Recent | 2025-01-02 至 2026-12-07 | 2024-09-26 至 2024-12-31 | 467 / 3,407 | 441 / 466 / 465 | [Recent](bt-archive://quant_research/sha256/82/f1/82f17c597ba69c74829a5a9c09d47c4b1cddaffbbeffcb0ec7aad192280e61e5) |
| Continuous | 2020-01-02 至 2026-12-07 | 2019-09-26 至 2019-12-31 | 1,679 / 3,407 | 1,519 / 1,678 / 1,664 | [Continuous](bt-archive://quant_research/sha256/3c/65/3c650f2aa55602d7342705ecda66e9ec5f8099e326b4b3da50d04ab5c919447e) |

Early 在 2013-12-31 与 2014-01-02 之间衔接补包与主包。1,031 个补包会话、976 个主包会话进入形成输入，包含 64 日预热，不含末日无后续开盘的收盘。补包的 2,132 个主板协调实体与主包的 3,407 个实体按 ID 去重，按时段使用各自目录及当日 listed 标记。两包按各自原始 SHA 绑定已裁决整日停牌区间清单，分别为 47 段与 51 段，先核 known_at ≤ start_date，再按已确认区间处理。该数字是原包裁决数。原生早期运行时同样绑定早期面值及公司行动裁决。2009–2013 缺乏原生规则的历史 IPO 首日仍由既有订单入口按缺少可证限价处理。

三窗均独立从首收盘建仓。预热只提供历史收盘观察，不带入旧账户仓位、席位或净值。形成脚本允许只计算锁定角色；在完整原 V1 上，三项事件、三项控制及 85 次 Base 调仓重建与封存目标逐项相同。进一步用默认五定义重放全部 10 个候选和匹配控制，目标、所有 6,923 次新增记录及状态审计完全相同，归档 fc37cb737bccfea4e4f34899a210dcc8bc293801e5a664bdbd19df9c3220f024（489 字节）。原 V1 形成脚本的精确字节仍可通过 target-ref.json 的 source_script 还原。[形成代码](bt-archive://quant_research/sha256/79/c5/79c5fd6ff5ea140773447ff6005137b61e1a550763f19834946546b6e697cdd7)

O1 使用各窗 runtime 作 market_ref，行情引用中的 shared_market 作 form_stock_books 的 shared 参数，stock-market.zip 放入对应形成目录。每包的目录、原生行情代码顺序、交易日、100 股单位和 source_ref 已核，代码并集取自该窗七角色实际网格。候选、控制保持原角色名以便逐笔匹配。源包、目标、行情均可从中央研究 CAS 回读，D 盘交接目录为 D:/quant-engineering/blind-oracle-r109-20261211/mainboard/followup-{early,recent,continuous}。账户由 O1 唯一提交；本交接只形成网格和行情输入。[行情封装](bt-archive://quant_research/sha256/a8/c0/a8c0b31d6ee7e92a5b82caf97b9b67f78ae357a62f500fd89f3e30f37a0aa6d3)
