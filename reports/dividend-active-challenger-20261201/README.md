# 分红策略挑战固定六槽

**本次搜寻已找到达标策略。** [DSV03 股息核心与跨行业风险分散](qualified.md)通过全部 13 项，成为下一轮历史研究的主动比较基准。100 万元账户的税后年化 17.360%、最大回撤 10.689%、实收净分红 638,445.79 元。DSV01 同样通过，按事先冻结的同批选择顺序列第二。[结果、七个年度和压力表现](qualified.md) · [原始独立服务签名索引](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/signed-historical-deliveries.json>)

2026-12-01。上一轮的固定六槽给农业银行、交通银行、工商银行、邮储银行、建设银行和中国银行各留六分之一，未满足派息资格的槽位配置上证红利 ETF。用户指定它为本轮主动研究基准，继续寻找能同时提高税后总收益和现金收入、降低回撤的策略。510880 作为固定被动参照继续展示。[分红线合同](../../docs/research-framework/a-share-dividend-income-lane.md) · [原基准的年度与压力账户](../dividend-advantage-search-20261201/qualified.md)

## 开始时冻结的比较标准

基准身份为 D 批 `control_DSD01`，独立服务运行 `8032ab92f71c4f88b2a558fe83ab1baa`，签名回执产物 SHA-256 为 `3a7328c6a08d9d1032172891385a9fcd904f049bb2544be3d44e3f249d73dd99`。普通连续账户 100 万元，从 2020-01-02 至 2026-11-30；2020 至 2026 年各自空仓起账，2026 只到 11 月末。保留普通、双倍可变成本、成交额外延迟一交易日、50 万元普通成本四种独立情景。按原精度逐对比较，表中数值仅供阅读。

| 100 万元普通连续账户 | 固定六槽 | 候选须达到 |
|---|---:|---:|
| 已扣实际费用和已发生税款的年化总收益（252 个交易日折算） | 14.77894% | 至少 16.77894% |
| 最大回撤幅度 | 14.38625% | 至多 11.38625% |
| 累计实收净分红 | 448,672.72 元 | 至少 493,540.00 元（按分展示） |

沿用上一轮的其余高标准，比较对象统一换为同情景固定六槽。普通连续年化波动不增、夏普不降；六个完整独立年中至少四年区间收益领先，删除最好超额年度后其余五年的平均超额仍为正。双倍可变成本和延迟成交的连续账户分别要求年化领先至少 0.5 个百分点、回撤不加深、实收净分红不下降。50 万元和 2026 部分年度逐格披露。各项使用未舍入值；缺少决定性公司行动、交易或税务证据的账户保留限制。胜出角色须穿透核对原始成交、权益、银行或其他行业集中和派息来源，全部回测过的候选均作经济复盘。

同步展示实际经过 2,524 天的自然年复合收益及是否领先 2 个百分点，固定六槽的自然年值为 14.16788%。净分红计已到账减已缴税；另报潜在税、收益中的价格贡献和连续账户各年现金流。历史样本中的研究比较与下一段未观察行情分开标识。

若同一批出现多个通过者，先排除在三项主指标上均没有优势且至少一项更差的角色。剩余角色以三项改善幅度各自除以冻结要求（年化 2 个百分点、回撤 3 个百分点、实收相对增加 10%），取三个比例中最小值较大者，使“全方位”选择反映最弱一项。仍相同则比较双倍成本及延迟两种情景中较小的净年化优势，完全同流优先采用规则较简单者。此顺序在 N-R3 首次独立成绩及 Q、P 新账户产生前记录，只用于合格者之间的选择；每一原门槛及真实账本验算照旧。

## 执行与墙钟

用新框架的形成日可见特征和具名信号组成策略；每批五个不同的经济机制，先在 Git 和中央登记规则、控制角色及失败条件，再从冻结原件重建信号。通过共享独立服务 `reserves` 派发和签发。签发后同时核对固定六槽和 510880 的同阶段原始账户，保留角色、周期、情景差异和受限记录。上轮 E 的启动条件未满足，本轮单独冻结新定义与对手。

逐批记录受理至签发、独立复算至报告、队列、信号与账户计算、核验、归档和实际首次写入。在可以直接归属到策略的阶段列出单策略秒数、账户数、复用数；共享环节保留为整批成本，并行区间不重复相加。同一冻结工作量才报告提速倍数，优化需验证信号、账表、收益税费和失败结果。上轮新的 B/C/D 每批 352 账，受理到签发 297–350 秒、到报告 391–445 秒。[性能对照](../dividend-advantage-search-20261201/performance.md)

## 进展

[逐项查看所有已登记候选的中文机制名、三项硬指标、13 条门槛和机器秒数](results.md)。

沿原中央母会话另立挑战目标。对修订来源上的 A–D 四批旧账再查了 20 个候选和 20 个直接对照。32 个普通连续账户可完整比较，8 个受限。最高年化来自固定六槽，最浅回撤为 13.24%。旧 DSC05 实收 529,130 元，已经超过本次现金门槛，但净年化只有 8.87%，最大回撤 13.41%。登记时间与如何持有股票可能分别影响现金和总财富，值得单独检验。

| 批次 | 实测结论 | 性能与去向 |
|---|---|---|
| [F　六大行内部配重、分散及漂移](round-f/freeze.md) | 5 个候选，352 本账户全部核验，0 个达到三项联合、0 个通过 13 项。以资产盈利能力配重大行的年化最高，约 15.24%，比六槽高 0.46 个百分点；以非银行分散的回撤改善最多，浅 1.06 个百分点，但年化低 2.64 个百分点。五项均超过旧被动门槛。 | 受理至签发 261.65 秒，回放 102.58、独立核验 110.98、归档 46.15 秒，独立客户端重算并生成报告 64.84 秒。256 本首算、96 本同流复用。每个候选 32 本的账户计算仅 2.42–4.25 秒，共享输入、查账和交付更值得检查。已实测到 owner 的机器耗时。[逐策略账目与压力情景](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-f/review.md>) · [逐阶段实测](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-f/machine-clock.json>) |
| [G　其他银行、组合共同下跌与收入增长](round-g/freeze.md) | 全部 352 本有效，五项均未达到三项联合。DSG02 低下行三银行实收 490,224.89 元，比六槽多 9.26%，距现金线尚差 3,315.11 元，净年化 12.765%、回撤 15.237%。相比同样三只、只按股息率选股的直接对照，其年化高 4.019 个百分点、回撤浅 7.805 个百分点。整体仍输给固定六槽。 | 各策略 32 本首算，账户引擎分别 2.59、1.42、3.45、2.22、2.56 秒。服务受理至签发 259.66 秒，回放 105.24、核验 99.25、归档 53.80 秒。受理至独立报告 372.09 秒，其中客户端复算 76.86 秒。发布时还要再验后登记，登记另计。[原始账表比较](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-g/review.md>) · [服务时钟](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-g/machine-clock.json>) |
| [H　按历史登记月份安排资金](round-h/freeze.md) | 344 本可评价，8 本受限，没有全项通过者。登记月半仓转 ETF 的 DSH04 实收 582,906.99 元，比六槽多 29.92%，年化 14.897%、回撤 13.862%，共过 7/13。DSH02 实收 711,273.42 元，但年化降至 7.45%。佛燃能源的零碎转股按全体持有人尾数排序，同尾数随机，不能从公告复原模拟账户的到账整数；DSH05 的 24 本有效账户及其余 8 本受限原账均已保留。 | 受理至签发 281.07 秒，回放 111.75、核验 110.90、归档 55.09 秒，受理至独立报告 397.77 秒。320 本首算、32 本复用。被动 256 张表与 D 相同。ETF 的七笔分配在 H01/03/04 均实际入账；核对了价格损益和补税。[五个策略的账户](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-h/review.md>) · [公司权益分派公告第 2 页](https://static.cninfo.com.cn/finalpage/2024-04-18/1219647925.PDF#page=2) · [机器墙钟](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-h/machine-clock.json>) |
| [I　不同行业竞争资金](round-i/freeze.md) | 全 352 本可评价，五项未达。DSI03 的行业收入加趋势筛选，净年化 16.208%，相对六槽高 1.430 个百分点；实收 479,382.19 元，回撤达 28.069%，集中损失出现在 2026-03-12 至 06-30。比同组取消趋势限制的对照年化高 9.590 个百分点，说明两种资金配置的风险不同。 | 352 本首算，受理至签发 258.70 秒，受理至独立报告 400.40 秒。报告核对期间另用 71.64 秒。[正式结果索引](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-i/signed-historical-deliveries.json>) · [服务时钟](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-i/machine-clock.json>) |
| [J　月内风险开关](round-j/freeze.md) | 全 352 本可评价，五项未达。DSJ02 回撤 12.225%，已浅 2.161 个百分点，离风险线还差 0.839 个百分点；年化降至 12.150%、实收 454,114.50 元。DSJ04 收到 511,748.66 元，但年化 12.781%、回撤 13.619%。五种保护均损失了部分上涨。 | 受理至签发 208.64 秒，至独立报告 315.98 秒；新增月内形成分别为 11、11、9、14、24 次。另花 16.30 秒复核 352 本的实际请求与订单，均符合普通或延迟的执行日。256 本首算、96 本复用。[收入和风险](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-j/review.md>) · [逐订单复核](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-j/intramonth-order-verification.json>) |
| [K　每股盈利、资本增长及现金覆盖](round-k/freeze.md) | 全 352 本可评价。DSK02（每股权益增长的三家大行，登记月保留 ETF）目标三个方向均改善，13 项过 9 项。税后年化 15.964%，回撤 13.147%，实收 604,351.41 元。年化仍差约 0.815 个百分点、回撤仍要再浅约 1.760 个百分点。另缺波动率及六年四胜，两种压力情景的三项都通过。 | 受理至签发 243.80 秒，受理至独立报告 364.83 秒。实际 352 本首算、0 本账户复用。将每股量正确重述且观察财报版本是本批必要工量；不可判断的值留缺。[原始账户及相对控制比较](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-k/review.md>) · [五条中央交付索引](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-k/signed-historical-deliveries.json>) |
| [L　大行比价与国债相对信号](round-l/freeze.md) | 341 本有效，11 本因配股规则缺失受限。DSL03 相对自己的直接对照，年化高 3.54 个百分点、回撤浅 3.15 个百分点，但对固定六槽只过 6/13。实收 570,703.11 元、年化 14.049%、回撤 13.910%。国债观察信号也达不到替代线。 | 服务受理至签发 242.99 秒，至独立报告 358.98 秒。352 本全部首算，原被动 256 张表逐字节相同。江苏银行、青岛银行各有配股，DSL04 的 21 本完整账户仍可逐年查看。[账户与来源](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-l/review.md>) · [五份交付](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-l/signed-historical-deliveries.json>) |
| [M　全市场七行业利润龙头](round-m/freeze.md) | 旧 R2 诊断，352 本有效。DSM02 公用事业、交通及通信龙头的回撤 9.683%、实收 560,417.76 元，年化 13.128%。DSM04 年化 16.391%、回撤 16.434%，实收 486,261.99 元。五项未达。 | 受理至签发 238.19 秒，至独立报告 353.75 秒。固定六槽与被动原账对齐，三次待核事件各 88 本对应登记日收盘均未持有当事股票。后续选股仍受来源问题影响。[原服务账户](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-m/review.md>) · [更正规则](round-m-r3/freeze.md) |
| [N　盈利与价格确认](round-n/freeze.md) | 旧 R2 诊断，352 本有效。DSN01 的年化 17.887%、实收 615,840.53 元，但回撤 17.446%。DSN04 年化 20.147%、回撤 23.055%。五项都过不了全部判据。 | 受理至签发 235.98 秒，至独立报告 353.37 秒。320 本首算，32 本为同形成复用。此前的数字不能用于更正后的晋级。[原服务账户](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-n/review.md>) · [更正规则](round-n-r3/freeze.md) |
| [O　有实际派息的六类宽基 ETF](round-o/freeze.md) | 352 本均可核。四项多收逾 10% 净分红，五项均未过收益和回撤两门。DSO01 的年化最高，15.152%、回撤 13.149%、实收 553,778.68 元；DSO02 回撤最浅，12.240%，仍差 0.854 个百分点。 | 受理至签发 226.95 秒，至独立报告 373.36 秒。320 本首算、32 本复用。O 的所有账户实际只投六家银行及八只基金，三起更正事件与其无关；在 R3 重建的 3,539 行目标与原版完全相同。[ETF 身份与拆分前置](round-o/source-preflight.md) · [352 本实持穿透](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-o/issuer-revision-account-independence.json>) · [签名交付](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-o/signed-historical-deliveries.json>) |

F 的五份逐策略结果已登记中央，受理到签发后独立报告为 362.81 秒。F/G 的固定六槽、被动 ETF 各 32 账户均已与 D 核对八类明细；被动两批各 256/256 张连原字节也相同。[F 登记索引](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-f/signed-historical-deliveries.json>) · [G 被动核验](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-g/original-control-parity.json>)

H 与 G 均在 F 结果揭晓前登记。[I](round-i/freeze.md)试验各行业在不同价格及派息周期中竞争资金，H 结案后提交。[J](round-j/freeze.md)研究月内风险变化。六槽的四次不同回撤分别达到 13.18%、12.97%、13.86%、14.39%；2024 年有一次从峰至谷不足一个月。J 保留月末目标，只在预先定义的风险状态改变时，增加下一交易日才执行的委托。方案在观察 H 的实收后提出，属于已使用样本上的探索。

K 结案后提交 [L　大行比价与国债相对信号](round-l/freeze.md)。同时，从 R1 全市场截面按各年已公告利润重建七行业龙头，发现 1,176 个入围席位中有 636 个缺旧研究包的逐日行情。已冻结[增补来源规则](leader-source.md)及 [M 的五项研究](round-m/freeze.md)。研究择时保持当月信息边界，后继包只增补这 26 家实际入围股票。预登记的候补不算已执行策略。

M 送算前，两种实现逐期复原 84 个月的 1,176 个席位，入选公司及当时可见利润逐项相同。日收盘与月截面零冲突。其中 4 席缺完整 20 日成交额均留空。输入新增 26 只股票的 51 个报价文件；26 只在最后 53 个交易日仅有供应商行情，均有收盘和涨跌停数据，另核停牌公告无对应记录。母包原有代码、行情及公司行动逐项保留。其后三个对照的 252 期目标与既有签名目标一致。M 签发后复核将新增证券作为股票计税与归因，并检查基准完整账表。M 收益前也已登记条件性候补 [N　盈利改善、价格确认及组合共同下跌](round-n/freeze.md)。[双来源交叉核验](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/leader-source-r2/derivation.json>) · [按月排名的独立复算](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/leader-source-r2/independent-selection-check.json>)

R2 另有七条公司事件限制，涉及三次实际权益。中国海油 2022-07-15 支付每股 1.00699 元，包含末期与特别股息。中国核电 2024-12-02 临时分配每股 0.02 元。两者的供应商权益跨报告期重复。顺丰控股 2024-11-07 同日分配两项，普通每股 0.40 元、特别每股 1.00 元；个人持股税前有权收到 1.40 元，而除息参考价使用 1.3939620 元。七条限制保留于封存包，独立账户按实际持仓决定是否触及。这三份实施公告可用于复核后续来源修订。[中国海油](https://static.cninfo.com.cn/finalpage/2022-07-08/1213984602.PDF) · [中国核电](https://static.cninfo.com.cn/finalpage/2024-11-25/1221831318.PDF) · [顺丰控股](https://static.cninfo.com.cn/finalpage/2024-10-31/1221573964.PDF)

三次公司事件除影响账户权益，也进入形成日收入字段。全量逐月重算发现，在 2025-04-30 至 2025-11-28 八个月中，顺丰控股进入交通运输利润前二，招商公路退出。中国海油、中国核电的原利润名次不变，部分形成日的稳定收入或过去十二月收入率变化。已登记 M、N 的同机制改源复测，旧成绩列作诊断；原 P 未运行，后续只用[更正后 P](round-p-r3/freeze.md)。修订输入必须保留旧包、三份实施公告和旧账，完整重建全部 84 期。另在 [O 批](round-o/freeze.md) 研究有实际分红的六类宽基 ETF，其持仓仅依赖六大行及合格基金。须另证三个非银行公司不会改变 O 的信号与实际账户。

[修订来源已经双人重建并回读](leader-source-r3.md)。409,011 行基础特征中，只有三只涉事股票的 90 个形成行发生了收入字段变化，R 和 510880 全部 84 期完全一致。M 只有 DSM02 的 7 期实际目标不同；N 有 4 个候选合计 10 个角色月不同。旧 M/N 的五份中央回执分别追加来源限制，修订版使用新的正式身份。O 独立通过三股票扰动试验；以后实验优先检验 [Q](round-q/freeze.md) 的盈利改善股与大行混合，然后是 [P 修订版](round-p-r3/freeze.md)。提出 Q 时尚未观察任何修订版账户成绩。[独立逐件与席位核对](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/leader-source-r3/independent-members-and-ranks.json>) · [旧资料下七个组合的同期相关性](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/old-r2-sleeve-correlation.json>)

### 更正分红来源后重新签发的两批

M 和 N 各自重跑 352 本独立账户。两个原基准的目标及账户均核过；被动 ETF 分别与原账户的 256 张表逐字节相同。每个批次有五份新的中央回执。十个候选的身份和研究规则沿用原冻结口径，在研究次数中各计一次。

| 同规则复测 | 更正后的实收与风险 | 实际机器墙钟 |
|---|---|---|
| [M-R3](round-m-r3/freeze.md) | 公共网络龙头 DSM02 有七个月改变持仓，税后年化从 13.128% 变为 13.352%，最大回撤仍为 9.683%，实收从 560,417.76 元变为 557,560.27 元。防守和现金通过，收益仍差 3.427 个百分点。其余四个候选的普通账户财务结果复现。 | 受理至签发 226.49 秒，客户端独立核算 58.64 秒，受理至报告 318.72 秒。完整核账后，归档的 2,616 个对象中只需新写 66 个。[签名与五份交付](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-m-r3/signed-historical-deliveries.json>) |
| [N-R3](round-n-r3/freeze.md) | 公司盈利与价格同时改善的 DSN02 年化 19.148%、实收 770,324.44 元，但回撤 24.820%。行业增长 DSN04 年化 20.567%、实收 627,432.68 元，回撤 23.055%。DSN05 的四个形成月变化使其年化优势由 2.023 降到 1.975 个百分点，跨回收益门槛以下。五个候选均未取得替代资格。 | 受理至签发 214.49 秒，客户端独立核算 56.49 秒，至报告 302.73 秒。320 本首算、32 本同流复用，430 个新归档对象。[签名与五份交付](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-n-r3/signed-historical-deliveries.json>) |

另查了用经营现金流覆盖利润来区分候选公司的可行性。84 个形成月中只有 12 个月会改变九分之一的持仓，能够同比的 11 个月只来自四组公司与财年事实，且可得现金流为合并口径，而利润字段为归母口径。此次未将它送入账户回测，也未计作实测策略。

### 首个同时达到三条主线的挑战者

[Q 批](round-q/freeze.md)的 DSQ04 用三等份本金分别持有每股权益增长的大行、盈利与价格同时改善的公司、公共网络龙头。100 万元普通账户的税后年化为 17.133%，比六槽高 2.355 个百分点；最大回撤 11.209%，浅 3.177 个百分点；实收净分红 657,779.74 元，多 46.61%。按实际日历计算的年化同样领先 2.250 个百分点。双倍成本、额外延迟、波动及夏普均通过。2020、2022、2023 独立账户领先，2021、2024、2025 落后；去掉领先最多的 2020 年，其余五年平均落后 0.441 个百分点。故通过 11/13，保留为三项达标的历史策略，固定六槽继续为主动基准。另四项亦各过 11/13。[独立签发及五份登记](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-q/signed-historical-deliveries.json>)

DSQ04 核过 760 笔实际成交、97 笔现金权益、517 条税批次，以及 17,854 条逐日逐证券持仓估值。现金到账总额 687,079.38 元，扣实际已缴税 29,299.64 元；期末净值 2,859,162.64 元，按期末持股补税后的净值 2,854,981.97 元。最大回撤从 2026-06-12 到 07-03。两笔最大的现金来自 510880，375,600 份乘 0.143 元得 53,710.80 元，335,900 份乘 0.142 元得 47,697.80 元；另核建发股份 30,900 股乘 0.70 元得 21,630 元。[实际原账核对](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-q/three-threshold-DSQ04-raw-audit.json>) · [基金 2026 分红公告](https://www.sse.com.cn/disclosure/fund/announcement/c/new/2026-01-16/510880_20260116_DSHH.pdf) · [基金 2025 分红公告](https://www.sse.com.cn/disclosure/fund/announcement/c/new/2025-01-16/510880_20250116_OUB0.pdf) · [建发分派实施公告](https://epaper.stcn.com/pic/202405/14/b2b19abe4f9a9a91afe01a3ae80c8ae8.pdf#page=2)

Q 受理至签发 248.06 秒，至独立报告 332.53 秒，独立客户端用 55.08 秒。288 本首算、64 本同流复用，2,277 个归档对象中有 1,830 个新对象。已核五个原组合与逐月合并的 840 个角色月，以及两个或更多组合持有同一证券时的合并股数、逐日现金与税。按冻结顺序继续 [P-R3](round-p-r3/freeze.md)，其后在确有需要时检验 [R 的跨行业相对趋势](round-r/freeze.md)。[服务阶段](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-q/machine-clock.json>) · [合并同股的原账对照](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-q/signed-merge-audit.json>)

### 识别能够跨年度领先的部分

[P 修订版](round-p-r3/freeze.md)的五份结果均已回读。DSP02 在大行下跌且网络公司上涨时转移本金，年化 16.843%、实收 617,760.43 元、六个完整年度胜四年。但回撤 13.147%、波动高于六槽，按自然日年化也只领先 1.973 个百分点。DSP04 通过两个组合的相对风险调整资金，回撤 10.577%、实收 564,261.24 元，年化仅 14.372%。一个更简单的事前对照 control_DSP02 在六个完整独立年度均获胜，年化 18.12%、净分红 672,920.32 元，最大回撤仍达 13.15%。这使得在历史收益来源较分散的组合上控制整体风险具备研究意义，已在 R 账户出结果前冻结[条件候补 T](round-t/freeze.md)。[352 本账户及五份登记](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-p-r3/signed-historical-deliveries.json>) · [持仓及各来源实收复核](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-p-r3/signed-formation-and-sleeves.json>)

P 受理至签发 251.31 秒，至独立报告 345.51 秒。机器分别用 105.17 秒回放、98.66 秒核验、46.84 秒签发归档，客户端独立复算 53.87 秒。本次 352 本全部在账户引擎首算，2,521 个归档对象需新写 1,926 个。回查发现 Q 的 352 本账含 280 种八表摘要，P 有 316 种。账户引擎的同目标复用与最终账表字节相同是两个统计口径。之后可按同一账间八表、收盘日历和初始资本完全相同的情况测复算复用，仍须分别检查每个角色的签名、归属、服务账指标及限制；这里记录的 72/36 组可复用账表不代表已经实现某种墙钟提速。[两份签名中的逐表重复计数](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/performance/q-p-signed-duplicate-inventory.json>)

### 跨行业趋势改善了年度胜数，仍有代价

[R 批](round-r/freeze.md)的五份回执都已归档。将 Q04 的大行槽换成行业相对趋势后，DSR01 在 2021 年也领先，完整年度达到四胜。但与 Q04 相比，期末少 7,991.18 元、实收少 51,728.60 元，回撤深 1.073 个百分点。DSR04 按过去协方差配置三种收入来源，回撤降至 11.030%，其余压力下实收亦足，普通净年化却只有 16.023%。DSR05 年化 17.253%、实收 607,345.80 元，回撤 13.712%，且与自己的机制对照在 32 本账户八张表上全部相同。五项均未过 13 门。另查 F 至 R 共 75 个签名直接对照（含两批历史来源复测），其中没有任何一个同时达到三条主线。[五份正式结果](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-r/signed-historical-deliveries.json>) · [全部直接对照](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/matched-controls-75.json>)

R 的服务受理至签发 248.34 秒，至独立报告 339.93 秒，独立复算 59.23 秒。288 本首算、64 本复用，涉及 DSR01 与 control_DSR02、DSR05 与其直接对照。15 个完整服务批次累计签发 5,280 本角色账户，4,832 本首算、448 本复用。逐批受理至签发的机器墙钟合计 3,646 秒，受理至客户端报告合计 5,293 秒；后者包含前者。部署、数据核对和研究者在批次间的工作另计。[R 的逐阶段计时](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-r/machine-clock.json>)

若 [T](round-t/freeze.md) 仍无合格者，[U](round-u/freeze.md)将研究两年现金流和归母利润均能覆盖各年已付股息的非金融公司。完整的当时股池与现存日线覆盖不同，U 只按此前 D 真实使用的滚动股池确定资格，防止按今天剩下的价格文件倒选股票。

### 第三种收入来源与整体预算

[T 批](round-t/freeze.md)两个候选各过 12/13。DST01 的税后年化 17.771%、实收 663,523.77 元，完整年度五胜，去除最好年度还平均领先 1.747 个百分点。它的最大回撤为 11.451%，比冻结上限深 0.0648 个百分点，按未舍入值保留失败。DST02 的年化 17.854%、回撤 10.592%、实收 673,877.11 元，三个主指标均优于先前达到三条主线的 Q04。自然年化领先六槽 2.938 个百分点，去掉最好年度仍领先 0.649 个百分点，但六个完整独立年只赢三年；其中 2021 年落后 0.091 个百分点。两者均未获完整替代资格。[五条中央登记](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-t/signed-historical-deliveries.json>)

DST02 穿透核对过 17,755 条持仓日估值、766 笔成交、418 条税批次。从冻结的市场事件反向比对登记日实际持股，全期应付款与实付账均为 95 笔。到账总额 706,936.14 元，已缴红利税 33,059.03 元，期末尚有潜在税款 4,858.60 元；期末净资产 2,977,977.60 元。银行占直接股票派息的 68.50%，另有基金派现。压力及 50 万账户也已单独签发。[持股、现金及税复核](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-t/complete-event-inventory-DST02.json>)

T 受理至签发 246.54 秒、至独立报告 329.41 秒，其中复算 54.27 秒。352 本全部首算，说明 84 个形成月中部分角色很接近并不意味着整个资金及税务路径可复用。后续先检验 [U 的两年企业现金覆盖](round-u/freeze.md)，其后再按已登记的条件决定是否提交 [V 的组合配置](round-v/freeze.md)。[逐角色计算与共享成本](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-t/machine-clock.json>)

### 完成最后两批，停止新账户派发

[U 批](round-u/freeze.md)测试非金融公司的现金流和利润能否连续两年覆盖已经实付的股息。7,071 个可交易证券月中，3,385 个连续两年覆盖。为半数本金加上第二年覆盖条件的 DSU02 相对仅看最新一年的直接对照，实收少 49,590.33 元，期末少 369,481.63 元。加入价格稳定性后 DSU04 最接近，全期年化 16.871%、回撤 12.872%、实收 512,730.07 元，仍只有 10/13 项。352 本全部可评价，288 首算、64 复用，受理至签发 269.61 秒，至独立报告 357.18 秒，客户端独立重算 56.20 秒。[U 全部签名结果](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-u/signed-historical-deliveries.json>)

[V 批](round-v/freeze.md)的 5 个候选中，3 个通过所要求的收益、回撤和实收主线，2 个通过全部 13 项。DSV03 在 2020–2023 四个独立年度领先，2024、2025 落后。双倍可变成本、额外延迟一日后仍分别年化领先 1.737、1.866 个百分点。还查了所有直接对照，DSV03 的等权直接对照也能达标。这使得跨行业与股息核心的配置收益有据可查，而小幅协方差分配效果可单独评估。V 的 352 本全首算，DSV03 单独 32 本账户计算 3.25 秒、账表编码 0.57 秒、写入 1.54 秒；DSV01 分别 3.11、0.55、1.57 秒。共享输入、独立核验、签发和报告单列。[获胜者和择优理由](qualified.md) · [逐批、逐候选的墙钟](results.md)

[W 的月内风险保护](round-w/freeze.md)在 V 结果前预登记并完成了信号与截断测试。V 签发达标后，W 的条件未触发，未在共享服务发行或提交，无金融账户。F–V 全部 18 个运行的工作目录按账本、CAS 和中央回执核实后均已清理，保留原件与实际共享发行。[18 批运行计时、归档、退役与末次验签](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/service-campaign-summary.json>)

## 固定工作量的机器实验

2026-12-02 对 R1 的 122,009,440 字节 ZIP 做 A/B/B/A。A 直接从 NAS 解包，B 先用 1 MiB 缓冲顺序复制至临时本地文件再解包。四遍分别用新目录，逐文件核过全部 2,557 项、156,949,572 个展开字节，树摘要均为 `026713486bf837d6356ee0e1dfd54bac1705114cbdfefd2f7aeb9f6eb812f350`。直接读取两遍为 2.18、2.24 秒，预复制为 3.56、3.40 秒，中位数增加 57.5%。保留原有直接读取。该实验使用系统正常文件缓存，计时限于传输、解包和准备清单检查，另行全树复核的时间单列。复算中签名与相同账表反复读取仍可单独研究。[四次机器原数及完整性凭据](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/performance/input-zip-ab.json>)

另一项核验实验对 DSM02 的 32 本签名账户（八周期、四情景）逐本读取八张原表，保留 SHA 核对，重算净值、逐日现金、股息税和风险。完成一次预热，按 B/A/A/B/A/B/B/A 重复八遍。原串行方式读表解码的中位数 0.824 秒，两条读取线程为 0.477 秒；含账户全项复算为 1.192 → 0.849 秒，提速 1.40 倍。八遍完整输出逐值相同。已在后续客户端按账户限用两个读取线程。不将这段局部收益乘到整个服务；独立账户引擎、签发与 MySQL 登记均另计。[精确工作量与八次复算](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/performance/signed-account-ab.json>) · [复现入口](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/performance/signed-account-ab.py>)

原 M 的 352 本账户也已整体重算，耗时 59.00 秒。对照存档报告，除核账程序本身的源码摘要变化，所有报告字段、收益、税款、控制、八类账表及晋级结果逐项相同。[整批核账复测](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/performance/read-parity-352-m.json>)
