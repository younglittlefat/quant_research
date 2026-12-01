# 分红 lane 新历史研究基准：股息核心与跨行业风险分散（DSV03）

100 万元从 2020-01-02 持有到 2026-11-30，共 1,674 个交易日。DSV03 和 DSV01 都通过相对原固定六槽的全部 13 项。按公布成绩前确定的同批择优规则，DSV03 排第一。从此处起停止新候选派发。[事前门槛](README.md) · [两条策略的完整定义](round-v/freeze.md) · [签名账户报告](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/review.md>)

| 100 万元普通连续账户 | DSV03 股息核心与跨行业风险分散 | DSV01 两种收入配置各半 | 原主动基准：固定六槽 | 被动：上证红利 ETF |
|---|---:|---:|---:|---:|
| 税后年化总收益（252 交易日） | **17.360%** | 17.769% | 14.779% | 8.539% |
| 税后年化总收益（实际日历） | 16.635% | 17.025% | 14.168% | 8.195% |
| 最大回撤 | **10.689%** | 10.954% | 14.386% | 19.604% |
| 累计实收净分红 | **638,445.79 元** | 665,153.21 元 | 448,672.72 元 | 361,622.30 元 |
| 年化波动率 | 14.894% | 15.110% | 16.057% | 16.315% |
| 夏普 | 1.149 | 1.158 | 0.939 | 0.584 |
| 期末净资产 | 2,896,058.10 元 | 2,963,769.26 元 | 2,498,365.68 元 | 1,723,382.52 元 |

![DSV03、固定六槽和上证红利 ETF 的连续净值与回撤](qualified-nav.png)

**DSV03 相对六槽的三项改善**分别为年化高 **2.581 个百分点**、回撤浅 **3.697 个百分点**、实收多 **189,773.07 元（42.30%）**。按实际日历折算，年化亦领先 2.467 个百分点。把三项改善分别除以 2 个百分点、3 个百分点和 10% 的要求，以最小的一项衡量同时胜出的余量。DSV03 最弱的一项达到门槛的 1.2323 倍，DSV01 为 1.1442 倍。DSV01 多收分红、期末财富也更高，DSV03 的优势在回撤。两个事前机制对照也诊断通过 13 项，保留其控制身份；其中 DSV03 的直接对照用等权风险来源，年化 17.681%、回撤 10.757%、实收 645,306.57 元。协方差分配对这个直接对照只减少 0.068 个百分点回撤，替代六槽的整体收益不能全部归因于它。[全部角色与自然历成绩](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/review.md>) · [独立择优](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/independent-final-selection.json>) · [五个直接对照](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/direct-control-qualification.json>)

## 资金实际买什么

每个月末把本金的三分之二交给以大行和公共网络为主的收入组合。该组合主要持每股权益增长的大行，在大行近一季的含息表现转负时转持公共事业、交通、电信等网络龙头，同时留有盈利改善股预算及红利 ETF 仓位。其余三分之一在三种来源间分配：盈利和股价同时改善的企业、走势相对强的行业、公共网络。分配依据是以过去 126 个交易日观测到的共同波动，在事前固定的七种仓位组合中选样本波动最低者。月末统一合并同一只股票，次一交易日按真实委托、市场约束、股数和账户现金成交。[月度信号实现](../../src/quant_research_signals/dividend_defensive_diversification.py) · [形成时钟及 84 月独立核查](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/formation-clock-audit.json>)

普通连续账户全期持有过 41 只证券。股票分红 448,338.98 元，基金分红 220,003.40 元，已缴红利税 29,896.59 元。按到账和实际缴税归因，银行净分红约 31.73 万元，公共网络约 7.10 万元，其他股票约 3.01 万元，ETF 约 22.00 万元。银行占直接股票毛分红的 75.2%。期末全部持股按当日立即清算的补税口径还要计 4,773.13 元，清算净值 2,891,284.97 元。净分红已经计入净值。

**为什么净分红比六槽多 18.98 万元？** 新组合从 510880 收到 220,003.40 元，六槽收到 29,029.10 元，基金派现的增量为 190,974.30 元。直接持股的税后实收反而少了 1,201.23 元。基金七次派现均在一月，能确认份额持有人的实收；基金年报披露底层股利、证券买卖损益及可分配利润，未把每一笔派现拆到这几项。不能把这 19.10 万元全部解释成底层上市公司新增的股息。全期有实收派现的月份为 39 个，原六槽为 21 个。[逐笔与行业审计](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/selected-candidate-audit.json>) · [管理人 2025 年报](https://www.sse.com.cn/disclosure/fund/announcement/c/new/2026-03-31/510880_20260331_JVU4.pdf)

期内净利润 1,896,058.10 元。按原始市价拆分，股票价差贡献 +1,542,301.55 元，ETF 价差 −213,547.18 元。买卖手续费等 71,142.06 元，滑点成本 27,402.23 元。净分红占净利润约 33.7%，历史总收益的大头来自价格。最大回撤的初始峰值在 2020-01-02，谷底在 2020-03-23。按每日净资产加权衡量，直接银行敞口平均约 58.9%。在 2026-11-30 单日，建设银行、工商银行和农业银行分别占净值约 27.55%、21.26%、20.58%，六家银行合计约 75.2%。[逐股现金、行业与财富归因](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/economic-reviews/DSV03/review.md>)

## 七个独立年度

各年度从各自 100 万元现金独立开账。下表是实际区间总收益，2026 年只到 11 月 30 日。

| 年度 | DSV03 | 六槽 | 同期差额 | 上证红利 ETF |
|---|---:|---:|---:|---:|
| 2020 | 4.957% | −7.049% | +12.006 pp | 7.220% |
| 2021 | 4.746% | 4.173% | +0.573 pp | 10.760% |
| 2022 | 5.912% | 3.991% | +1.922 pp | 1.932% |
| 2023 | 28.935% | 21.430% | +7.505 pp | 7.198% |
| 2024 | 43.272% | 46.094% | −2.822 pp | 19.265% |
| 2025 | 12.111% | 15.577% | −3.465 pp | −0.826% |
| 2026 至 11 月末 | 20.856% | 19.878% | +0.979 pp | 10.624% |

六个完整年度赢了四年。去掉领先最多的 2020 年，其余五年平均仍领先 0.742 个百分点。同期外部复权参考中，5 年国债 ETF（511010）年化 3.04%、最大回撤 4.92%，沪深 300 ETF（510300）为 1.84%、42.16%，纳斯达克 100 ETF（513100）为 19.89%、28.57%。后者收益较高，也经历了更大的下跌。外部参考采用项目原复权口径，未计候选账户的交易费用或税龄。[外部基线及口径](../dividend-income-20261201/results.md)

## 压力、规模与替代范围

| 连续账户 | DSV03 年化 / 六槽年化 | DSV03 回撤 / 六槽回撤 | DSV03 实收 / 六槽实收 |
|---|---:|---:|---:|
| 双倍可变交易成本 | 16.346% / 14.608% | 10.783% / 14.385% | 614,845.33 / 444,756.50 元 |
| 成交额外延迟一日 | 16.543% / 14.677% | 11.379% / 14.395% | 627,409.55 / 446,672.33 元 |
| 50 万元、普通成本 | 16.850% / 14.764% | 13.314% / 14.383% | 315,124.56 / 223,816.29 元 |

50 万元时回撤只比六槽浅 1.069 个百分点。正式的三条主线对应 100 万元账户，较小本金的最小交易单位和费用会改变实际路径。DSV03 成为这一轮的历史研究比较基准。80 个新候选反复使用了相同的六年多行情，未来未观察期还需单独积累证据。

## 账本与研究成本

两个合格候选各自都与原主动、被动基准合计 96 本账户进行独立原件复算。DSV03 的 96 本逐笔核了 9,529 笔成交，覆盖八周期和四情景。从原报价还原成交开盘价、买卖方向滑点、费用、净值和回撤，从全部冻结权益反向枚举登记日持仓，再与实际到账及每笔税龄比较。其普通连续账户 884 笔成交、108 笔实付款、470 条税批次。DSV01 及其两个基准的 96 本也通过相同复算，累计 8,382 笔成交；其中两个基准与第一组重叠。[首选账本原件复算](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/final-DSV03-raw-audit.json>) · [另一合格者](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/runner-up-DSV01-raw-audit.json>) · [分红实施公告复核](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/final-issuer-audit.md>)

从 F 到 V 共 18 次正式派发，80 个不同候选，另有十个候选按更正的来源复测。6,336 本签名角色账户中，6,317 本可用，19 本按实际权益限制保留；5,824 本首算，512 本同流复用。每轮、每候选的机器耗时和共享成本见[逐批结果](results.md)。受理至签发逐批合计 73 分 34 秒，受理至完整独立报告逐批合计 105 分 15 秒，其中客户端独立复算约 19 分 03 秒。V 的相应单批实测为 251.74 秒至签发、336.07 秒至完整报告。从 F 冻结到 V 的独立报告实际经过 3 小时 09 分，包含批间来源调查、准备、发布与排队，各阶段存在交叠，个人工时没有单独计量。[V 服务计时](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/machine-clock.json>) · [V 客户端计时](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/client-clock.json>)

独立核查了 15 份原公告，其中 510880 的七次分配逐份与冻结原件同一哈希。公告直接覆盖实付 302,091.39 元，占全部毛实付 45.20%。普通连续账户的全部 108 笔则按原始权益表与登记日持仓核对。[公告索引](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/final-issuer-proofs/issuer-sources.json>) · [逐笔回读](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/final-issuer-proofs/ledger-readback.json>)

签名登记覆盖 80 个不同正式候选。2 个达标，76 个有已证实的失败项，另有 2 个因权益证据限制未能判定。V 完成后停止派发，条件备选 W 未受理。复看 90 条对照记录（含来源更正的重复批）时，只有 V 批的两个事前对照通过 13 项。[全部对照诊断](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/matched-controls-90.json>)。固定 32 本账户的客户端 A/B 八次结果逐值相同，全项复算中位耗时由 1.192 秒降至 0.849 秒（1.40 倍）。本轮共清理 18 批临时运行目录中的 57,060 个文件，逻辑大小 1,148,994,901 字节，清理后经服务再次核验 V 的 352 本签名账户。[分段计时及 A/B 证据](README.md) · [服务与清理记录](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/service-campaign-summary.json>)

## 后续研究如何指定这次的基准

DSV03 已登记为分红 lane 的主动历史比较对象。中央 MySQL 登记键为 `a_share_dividend_income/historical-research-reference/20261202-v`，证书 SHA-256 为 `3932cc273652c4b0a2aac4792a00a1fccee699e79ba9835acc30c50af2578ed0`，登记版本为 `fde4f3c77441d6e957a6dda809e88c6e517b9ea9e2f05fb3528af3ce5fd616cf`。证书含原始签名、全套账户、事前规则、资金口径和本次审计。全部 18 次派发另有独立结案记录，SHA-256 为 `776c718466fa51a6a01c246ea479b904f2055df7af42fbccb46b20879f0feef3`。新研究冻结时同时写入登记键、证书哈希与复现 DSV03 的机制对照角色；沿用 510880 作为被动参照。[新基准证书](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/round-v/historical-research-reference.json>) · [整轮结案](<//FNOS/backtesting_archive/quant_research/research/dividend-active-challenger-20261201/search-closeout.json>) · [使用说明](../../ops/backtest_service/README.md)

已用正常审评入口回读中央 DSV03 证书，四情景、八周期的 32 本签名账户、256 张表的摘要均吻合原始 V 批。旧 D、V 报告仍可逐字复现。分红研究与发布相关的 280 项回归测试全部通过。

共享服务运行目录已清理并验签。另有 144,127,849 字节的本机临时审阅副本和操作文件集中在 `D:/cleanup/dividend-active-challenger-20261201`，宿主策略拒绝删除，位于 Git 仓库及活动服务安装目录之外。
