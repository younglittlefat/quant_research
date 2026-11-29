# FIRE 候补历史拾遗

本次核查历史清单中的 16 个银行现金流候补。各格沿用 100 万元空仓起账、真实部署 I9A3、原必要对照、整股及板手、股息税和实际月提款。周期为 2020 至 2026 各年独立账户及一个连续账户，2026 年截至 9 月 30 日。普通、双费、延后两个交易会话、提款、双费提款沿原角色矩阵运行，反向诊断保留原普通情景。

信号先由冻结代码和数据重新形成，再与扩期归档逐列逐行比对。实际资金账户由本机独立 `engineering` 服务生成并签发。首次独立年度与已有原结果的逐表复测分列。供应商财报仍为留存版本，首次市场发布的精确值版本待证。所有周期均保留其历史曝光状态。[中心原周期清单](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/central-cells.json>) · [服务入口](../../ops/backtest_service/README.md)

本机服务实例为 `fire-reserves`。当前安装归档包含 128 个标准格及 6 个换股情景。正式取数仍从中央原任务各格的当前 `result_ref` 进入，签名服务通过运行 ID 核验证据。[安装归档及摘要](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/release-evidence/fire-reserves-05.freeze.log>) · [形成材料归档](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/reconstructed-source-archive.json>)

首批七项已完成 56 个标准格，40 个原合同比较已切换。逐件核对后删除旧散件 2,320 个，共 90,568,948 字节。[中央交付和删除汇总](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/fire-reserve-rollup-after-58.json>)

## FIRE49-02 经常利润下限的营业利润率

形成时对正收入公司，将营业利润及扣非归母利润取较低值再除以营业收入。对行业及规模、流动性、Beta、波动暴露做残差排序，股票袖权重 75%。直接父策略使用营业利润率，同池必要对照保留近邻配置，反向诊断反转排序。营业利润与扣非归母利润跨税前、税后和损益归属口径，差异包含名次选择、税率及少数股东权益差异。[原复盘](../research-0d4f356739444377a9715bd929d3f4c9/candidates/FIRE49-02/review.md) · [来源证明](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-a1-calendar-corrected/FIRE49-02/source-proof.json>)

| 周期 | 候选累计收益 | 同池对照 | 父营业利润率 | I9A3 | 候选最大回撤 | 运行 ID |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 2020 | -1.72% | 3.71% | 6.60% | -0.96% | -18.57% | `213c6481f6f2441286f90340af0cd490` |
| 2021 | -4.14% | 7.55% | -0.34% | -0.08% | -9.68% | `6fb2cf63e5f64a6b9483ea2dc1373d65` |
| 2022 | -12.46% | -12.76% | -12.49% | 4.69% | -20.55% | `0cf5dd06fffe45208356d2a014b12cc4` |
| 2023 | -6.43% | -10.35% | -8.46% | 13.26% | -11.95% | `51b26fa97ae34f9784729527bc6edee7` |
| 2024 | 17.92% | 6.52% | 11.55% | 27.68% | -17.68% | `fb2899b05bf845558641581aa4366a95` |
| 2025 | 29.17% | 6.05% | 30.06% | 18.66% | -9.79% | `b3ca9d6da8e5496983048f73637b6266` |
| 2026 | -14.73% | 14.41% | -12.81% | 3.61% | -21.55% | `b4727e4eeb4e46c59f9ec03123fded5f` |
| 连续 | 12.31% | 19.12% | 25.21% | 86.09% | -40.23% | `8a919c99c22c4a85b33f470f61b2e15a` |

连续账中候选普通期末为 112.31 万元，父策略为 125.21 万元，I9A3 为 186.09 万元。候选双费、延迟累计收益为 8.98%、10.83%。001203.SZ 与 002625.SZ 分别贡献 16.19 万元及 9.60 万元，组合仍有抵消这些贡献的亏损。候选普通交易费 28,686.80 元，双费为 56,586.70 元。候选的年度正差集中在若干阶段，2026 年对同池必要对照落后 29.13 个百分点。连续账显示来源、组合风险及收益差都不足以支持替代 I9A3。

候选、同池对照、营业利润率父策略和 I9A3 在连续提款情景均实付 286,109.71 元。净股息覆盖率分别为 27.21%、15.64%、24.72%、55.03%。候选强卖两笔，对照六笔，父策略和 I9A3 均为零。期末资产加累计取出的现金为 105.13、111.28、117.06、163.28 万元。候选净分红现金较同池对照高，家庭财富较低。费用、现金储备与收益差同时保留。[八格完整签名摘要及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE49-02/FIRE49-02-result.json>)

2020 至 2023 为四个首次独立年度，中央诊断 `research-fire-reserves-salvage-20261129` 的 FIRE49-02 交付引用八格原件。2024、2025、2026 及连续格的全部角色通过原账户逐表、逐角色配对指标核对，当前中央原任务 `research-period-fire-20261009` 的四条交付改用新签名结果。每格运行及签名产物可按上表运行 ID 回读。[中央诊断交付](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE49-02/central-delivery.json>) · [四格切换回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE49-02-apply.json>)

四格切换后通过中央正式结果及观察台账户的默认读取核验。已逐成员确认旧件的生产存储恢复对象和当时引用，仅删除四个原结果 JSON 及其 924 个独占旧账表、清单文件，共 32,724,558 字节。仍由中心引用的四份经济复盘保留。[删除及读回回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/FIRE49-02-loose-retirement-applied.json>)

## FIRE43-01 会计篮子的股票风险预算

沿用原会计篮子，每期等比例缩放目标股票权重，使权重与各股 120 日波动率乘积之和不超过 6%。国债袖比例为 17.5% 和 7.5%，余额为现金。必要对照保持同一股票篮子、固定 25% 股票袖，另保留原 75% 股票袖父策略、反向控制及部署 I9A3。[原复盘](../research-92f234c3451648efa72bbf0583fe06df/candidates/FIRE43-01/review.md) · [来源证明](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-a1-calendar-corrected/FIRE43-01/source-proof.json>)

| 周期 | 候选累计收益 | 同篮子固定 25% | 75% 股票父策略 | I9A3 | 运行 ID |
| --- | ---: | ---: | ---: | ---: | --- |
| 2020 | 0.63% | 0.67% | -3.06% | -0.96% | `382cb372318546f49ef3bca494607bb7` |
| 2021 | 1.79% | 2.34% | 4.67% | -0.08% | `54ac67fa4aca420291b0cbf8c1c940ec` |
| 2022 | -2.78% | -6.73% | -20.84% | 4.69% | `9a39ce62b54a47faa5b21a885a25864b` |
| 2023 | -0.91% | -2.26% | -8.62% | 13.26% | `1cf06015361e4f9ea18afde5fce90688` |
| 2024 | 5.55% | 7.53% | 14.94% | 27.68% | `49ba6e9befce468dbaac2f1a9368ec2f` |
| 2025 原 v5 合同 | 4.34% | 9.10% | 27.47% | 18.66% | `6ca96aad86d84d4783ba77b2ca9f19d4` |
| 2026 | -0.09% | 0.01% | -1.44% | 3.61% | `5444078e6b9346a597af6b3692638a29` |
| 连续 | 11.79% | 16.80% | 22.13% | 86.09% | `6f0ed1eb33644ca9be3f6bf25cb5d9ff` |

候选连续普通账年化波动率 3.48%，同篮子对照和 I9A3 分别为 6.73% 和 6.96%。三者最大回撤依次为 -5.93%、-13.73% 和 -6.07%，日均现金占比依次为 64.22%、51.91% 和 16.24%。候选两只国债 ETF 合计贡献 5.09 万元，费用为 5,507.86 元。候选仅在 2022 和 2023 年的累计收益领先同篮子对照，候选连续双费及延迟累计收益为 11.21% 和 11.44%。

三者连续提款账均实付 286,109.71 元，无强卖，净股息覆盖率依次为 4.53%、7.14% 和 55.03%。资产加已提现金为 108.74、111.49、163.28 万元。现金比例提高加深与 I9A3 的长期财富差，样本内回撤优势不足以支持替代。2020–2024、2026 及连续格已切换。表中 2025 v5 原登记缺少中央经济复盘绑定，保留原结果，发布的后续换股合同另有固定身份。[八格签名及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE43-01/FIRE43-01-result.json>) · [六个年度切换](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE43-01-six-annual-apply.json>) · [连续格切换](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE43-01-continuous-apply.json>)

恢复的 2025 换股合同两个取整端点均已逐表精确复测并各自切换。普通候选账户登记 2,600 旧股，登记、锁定与解禁逐账对应 348 或 349 新股。候选期末分别为 1,055,712.90、1,055,748.00 元，必要对照为 1,116,775.35、1,116,810.45 元。每格基准保持 1,186,582.80 元。两个端点保留整数分配条件。[向下取整回执及经济复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE43-01-2025-floor/FIRE43-01-result.json>) · [向上取整回执及经济复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE43-01-2025-ceil/FIRE43-01-result.json>) · [正式切换](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE43-01-2025-exchanges/0-apply.json>)

## FIRE44-01 基准银行袖的风险均衡

原候选对部署 I9A3 的银行袖调整配置，保留原同篮子控制、反向对照和真实 I9A3。实际执行保留日度覆盖来源、原角色矩阵和原始两交易会话延迟。源重建用相同日期及原公式补出 2019 年 12 月 30 日，供 2020 年首日的延迟角色领取。[原阶段复盘](../research-8041167d364c420ba638b72fd19bf45e/candidates/FIRE44-01/final-partial-review.md) · [来源证明](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-fire44-a3/FIRE44-01/source-proof.json>)

| 周期 | 候选累计收益 | 同篮子对照 | I9A3 和父策略 | 运行 ID |
| --- | ---: | ---: | ---: | --- |
| 2020 | -1.09% | -1.19% | -0.96% | `0092068269664888b4ca328af8921e95` |
| 2021 | -0.17% | -0.45% | -0.08% | `eee9bb2ca629473eafe159dc69787e55` |
| 2022 | 3.18% | 3.04% | 4.69% | `0998837a775c4adc92e11aa0824f8bd1` |
| 2023 | 12.39% | 12.66% | 13.26% | `66582683e3de4be287cfb05b39c6d64b` |
| 2024 | 26.87% | 26.57% | 27.68% | `8da72f33ad4a41ffa2c25c00146f3755` |
| 2025 | 18.55% | 18.36% | 18.66% | `e1f3b2ec27d648a69d3d9dc5beb79a03` |
| 2026 | 2.67% | 2.44% | 3.61% | `48610dec5ad947f8bcee5905ae52053c` |
| 连续 | 78.78% | 77.40% | 86.09% | `71c9ccd42d8448cd88d8d09ed75d462f` |

连续期候选累计较同篮子对照高 1.37 个百分点，较 I9A3 低 7.31 个百分点，七个独立年度均落后于 I9A3。连续普通最大回撤依次为 -6.30%、-6.52% 和 -6.07%，年化波动率依次为 6.96%、7.05% 和 6.96%，交易费为 25,985.24、23,119.76、25,333.79 元。候选的黄金 ETF 和农业银行贡献 26.28 和 11.84 万元，其双费和延迟累计收益为 74.95% 和 79.11%。

三者连续提款账均实付 286,109.71 元，无强卖。净股息覆盖率依次为 52.31%、51.80% 和 55.03%，资产加已提现金为 157.37、156.44、163.28 万元。同篮子的小幅改善不足以支持替代 I9A3。每格 21 个逻辑角色、16 本独立账户，父策略与基准的同账户别名逐角色核对。[八格签名及账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE44-01/FIRE44-01-result.json>) · [2020 切换回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE44-01-02-apply.json>) · [其余七格切换回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE44-01-03-apply.json>)

## FIRE54-01 历史实付现金的月度分散

用形成时点已支付分红衡量现金收入的月度分布，保留同池、父策略和反向控制。原复盘已发现现金总金额和到账分布随有限名单变化而同时变化，八格比较保持这一识别限制。2020–2023 和 2026 为首次独立现金起账，其余三格精确复测原合同。[原复盘](../research-72edbcb2e5f447c7aa50f53de44eb71e/candidates/FIRE54-01/review.md) · [重建来源](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-a1-calendar-corrected/FIRE54-01/source-proof.json>)

候选连续期累计收益 57.08%，同池对照、父策略及 I9A3 分别为 56.12%、69.44%、86.09%。候选最大回撤 -15.30%，年化波动率 12.37%，较 I9A3 分别多 9.23 和 5.41 个百分点。603929.SH 贡献 18.69 万元，普通交易费 25,069.72 元，双费和延后两会话累计收益为 53.48% 和 58.67%。候选在 2021、2023、2024 和 2026 四个独立年度领先必要对照，其余三年落后。

连续提款中四组均实际支付 286,109.71 元。候选净股息覆盖 19.57%，同池、父策略及 I9A3 分别覆盖 18.98%、20.59% 和 55.03%。候选无强卖，同池一笔、父策略三笔、I9A3 无。资产加已提现金为 141.11、142.86、152.85、163.28 万元。费用和来源集中度之外，实际组合回撤及家庭财富差也未支持替代 I9A3。[八格签名及全账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE54-01/FIRE54-01-result.json>)

三个原合同格及 FIRE-R6-03 的七个独立年度已切换，通过中心对比、观察台和签名 NAV 的默认读取。FIRE54-01 三格的 696 个独占旧散件共 28,779,118 字节已删除，逐件保留生产归档恢复对象并复核默认入口。[十格切换及读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE54-R6-pass-v2/readback.json>) · [删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE54-R6-preflight.applied.json>)

## FIRE-R6-03 资产周转与现金自筹扩产

七个独立年度及一个连续期精确复测。候选普通累计收益只在 2023–2024 两个独立年度领先同池对照。旧连续账累计为 -18.36%，对照与 I9A3 为 28.57% 和 86.09%，最大回撤分别为 -36.48%、-31.61% 和 -6.07%。三组连续提款均付出 286,109.71 元，候选六笔强卖，对照三笔，I9A3 无。候选净股息覆盖 18.64%，低于对照 22.30% 和 I9A3 55.03%。连续账含以下实际股权估值限制，描述性差额不足以支持采用。[原复盘](../round6-fire/candidates/FIRE-R6-03/review.md) · [重建来源](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-late-a1/FIRE-R6-03/source-proof.json>) · [八格签名及全账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE-R6-03/FIRE-R6-03-result.json>)

连续格的五个候选情景分别持有德邦 4,600、4,500、4,600、2,900、2,800 股，旧账在 3 月 31 日摘牌后持股仍在、估值为零。符合资格并有效申报后，19 元现金选择权对应税费前 87,400、85,500、87,400、55,100、53,200 元。申报于 2 月 9 日至 12 日主动完成，发行人确认 2 月 26 日前已过户，有效申报人资金随后五个工作日内到账。保有路径经确权、托管和退市板块账户衔接到 `400289`。末个留存成交日 9 月 24 日价 15.05 元，五种库存对应描述性市值 69,230、67,725、69,230、43,645、42,140 元。本期仍缺五个工作日的行情成因，实际确权、可卖容量和到账日待证。连续格保留原结果和权益限制，独立年度均未出现该终端持仓。[现金选择权公告](https://static.cninfo.com.cn/finalpage/2026-01-31/1224960240.PDF) · [交割公告](https://static.cninfo.com.cn/finalpage/2026-02-26/1224983946.PDF) · [股份确权](https://www.nesc.cn/plat_files/upload/png_upload/20260409/202604091775712676166.pdf) · [82 条留存日线及限制](../all-lane-period-coverage-20261006/pilot-fire/c12/README.md)

## FIRE-R8-01 应收质量与经营现金率

形成时要求可得应收质量及经营现金率同时靠前，原会计数据可用期约束及同池、反向对照均保留。原八个周期、每格 16 个角色分别精确复测。2020–2024 和 2026 六格未出现未处理的期末换股部位，已切换并完成观察台及中央默认读回。[原复盘](../research-719e6baea4d447dbbbfcebf603489589/candidates/FIRE-R8-01/review.md) · [来源证明](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-late-a1/FIRE-R8-01/source-proof.json>) · [八格签名及全账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE-R8-01/FIRE-R8-01-result.json>) · [六格切换及默认读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE-R8-01/readback.json>)

旧 2025 和连续格五种候选情景均持仓 `601989.SH`，摘牌后至期末股份仍在且记为零值。发行人按 2025 年 9 月 4 日登记持股，每股换 0.1339 股中国船舶 `600150.SH`，普通流通股 9 月 16 日起可交易。四个修订账户矩阵独立按实际股数出账。2025 年普通持有 16,900 股，两个整数端点解禁 2,262 或 2,263 股；连续普通持有 15,600 股，解禁 2,088 或 2,089 股。登记、权益锁定、估值、解禁及出场均入账，零碎分配保留整数端点条件。[换股实施公告](https://static.cninfo.com.cn/finalpage/2025-09-04/1224636691.PDF) · [股份上市公告](https://static.cninfo.com.cn/finalpage/2025-09-12/1224653312.PDF)

| 周期 | 旧普通累计收益 | 向下取整 | 向上取整 | 同池对照 | I9A3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2025 | 27.4689% | 35.4306% | 35.4341% | 26.1191% | 18.6583% |
| 连续 | 15.1245% | 22.1261% | 22.1330% | 63.3642% | 86.0899% |

两种取整下，候选普通、成本及提款角色均在 9 月 19 日卖出所得新股，延迟角色在 9 月 22 日卖出。候选登记日以前及当天的 NAV 逐列一致，基准、同池与反向角色未发生活动权益，原字段的订单、持仓、现金、NAV 和形成材料均逐表核对。连续旧账和两个整数端点的累计提款均为 286,109.71 元。候选连续资产加已提现金从 108.27 万元变为 113.11 或 113.10 万元，家庭提款的强卖笔数从四笔变为三笔。换股修复带来可见收益及现金差异，连续幅度仍显著低于同池对照和 I9A3，连续普通回撤为 -43.13%。四格含已知历史暴露，历史经纪商实际分配待证。两个受影响的旧正式结果保存其局限，修订端点作为同候选的情景证据。[向下取整的两格](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE-R8-01-exchange-floor/FIRE-R8-01-result.json>) · [向上取整的两格](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE-R8-01-exchange-ceil/FIRE-R8-01-result.json>) · [权益和成交对账](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/FIRE-R8-01-rights-reconstruction.json>)

## FIRE58-01 收入资本的统一准入和续存

对收入资本的准入、续存及合法不足时的价格补位使用原冻结约束，保留同池近邻、父策略和反向诊断。2020–2023 和 2026 为首次独立现金起账，2024、2025 和连续格按原合同精确复测，三格已切换并读回。原比较中准入盈利条件与合法价格补位的独立贡献无法识别，历史暴露照常记录。[原复盘](../research-eb07bfd254b7436fac6c1fef342cef2d/candidates/FIRE58-01/review.md) · [来源证明](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/source-late-a1/FIRE58-01/source-proof.json>) · [三格切换及读回](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/adopt-FIRE58-01/readback.json>)

候选连续期累计 39.26%，同池 38.68%，父策略 42.60%，I9A3 86.09%。候选最大回撤 -20.19%，强于同池累计收益的 0.59 个百分点伴随多 3.76 个百分点回撤。双费和延后两会话累计收益为 35.29%、32.96%。候选在 2022、2023、2025、2026 四年领先同池，另外三年落后。候选 511010.SH、601126.SH 贡献 7.42 万和 6.07 万元，连续普通费用 33,912.32 元。

连续提款中四组均实付 286,109.71 元。净股息覆盖率依次为 27.42%、27.57%、26.20%、55.03%，前三组均各发生两笔强卖，I9A3 无强卖。资产加已提现金为 129.26、130.11、133.28、163.28 万元。候选在连续普通账的微弱近邻优势未保持到家庭账户，原候选无替代资格。[八格签名及全账户复盘](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/review-FIRE58-01/FIRE58-01-result.json>)

三个已切换原合同的 696 个独占旧件共 29,065,272 字节已删除，恢复对象和观察台签名 NAV 回读均通过。[删除回执](<//FNOS/backtesting_archive/quant_research/tests/salvage-reserves-20261129/fire/retirement-FIRE58-01-preflight.applied.json>)
