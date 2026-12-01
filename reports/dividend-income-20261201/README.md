# A 股现金分红研究 · 首轮

本轮比较跨行业持续派息、股息覆盖、税后换股、派现 ETF 和股票/ETF 分散组合。每个账户独立投入 100 万元现金，另用 50 万元考察整手和最低佣金。2020-01-02 至 2026-11-30 的连续账户共 1,674 个交易日，七个独立年度另算。[策略与对照](freeze.md) · [基金公告核对](etf-source-audit.md) · [研究合同](../../docs/research-framework/a-share-dividend-income-lane.md)

## 100 万元能收到多少股息

按普通成本的连续账户，跨行业持续派息组合实收净分红 392,949.22 元，比买入并持有上证红利 ETF 的 361,622.30 元多 31,326.92 元。两者在六个完整自然年（2020—2025）分别平均每年收到约 5.46 万元和 4.86 万元，含股息和价差的全期年化总收益分别为 4.92% 和 8.54%。税后换股组合年化最高，为 8.90%，最大回撤为 25.39%。分散组合平均投资仓位 85.8%，回撤最小，为 13.90%，年化为 4.87%。按事前约定，同时比较现金收入、总财富和回撤，五个候选均未胜过被动 Base。[完整结果、年度与情景比较](results.md) · [逐账户数据及证据摘要](results.json)

两笔实际账可以从公告核对到金额。简单高息股票对照 2026-05-20 持有索菲亚 7,900 股，05-21 收到 6,320 元。06-01 卖出时该批持股未满一个月，06-02 补扣 1,264 元，这一笔留下 5,056 元。被动账户 2026-01-20 持有上证红利 ETF 488,600 份，01-21 除息形成应收，01-26 到账 69,869.80 元。[索菲亚实施公告](https://pdf.dfcfw.com/pdf/H2_AN202605121822220538_1.pdf) · [上证红利 ETF 分红公告](https://www.sse.com.cn/disclosure/fund/announcement/c/new/2026-01-16/510880_20260116_DSHH.pdf)

本金会改变成交。在 2020-01-02 的首笔买入中，受过去 20 日平均成交额 1% 的单日容量限制，100 万元和 50 万元被动账户各成交 119,500 份。两户当日收盘仓位分别为 35.0% 和 69.8%，余款留到月度再投资时按实际价格买入。连续账户年化分别为 8.54% 和 7.90%。交易成本也会影响排序。可变佣金率和滑点加倍后，税后换股组合年化从 8.90% 降至 7.28%，同期被动账户为 8.51%。

全期共 83 个月，DIV01 有 50 个月收到现金，被动 ETF 为 7 个月。按预定的正贡献口径，DIV01 的已证实企业股息占 93.0%。银行是它最大的直持派息行业；若只把该行业现金派息减半、保持持仓和价格路径，全期税后收入约少 3.03 万元。DIV04、DIV05 的基金现金确已到账，但现有资料不足以把其中多少归为底层企业股息。

另核对了实际持有的 9 只 ETF 的场内折溢价。以同日未复权收盘价除以公布的单位净值，再按当日基金持仓市值加权；只纳入当日所有所持基金数据齐全的日期。被动账户、DIV04 和 DIV05 的 1,674 个持有日均可匹配。DIV04 折溢价中位数为 -0.011%，第 5 至 95 百分位为 -0.134% 至 +0.144%。这是收盘估值诊断，策略在开盘成交。历史每次费率变动缺少完整版本，组合收益已包含基金层面的费用。特殊股息和普通股息若缺逐笔分类，金额均随原公告计入，不能据此认定未来会重复发放。[单位净值字段](https://tushare.pro/document/2?doc_id=119)

## 复核方法

研究目录为 `\\FNOS\backtesting_archive\quant_research\research\dividend-income-20261201`。在主库将 `PYTHONPATH` 设为本次源码的 `src`，使用项目 Python 环境。`$round` 指向该研究目录，`$tokenFile` 为既有市场数据凭据文件。对已有冻结包可直接执行后两条命令，账户按各自身份及校验和恢复。

```powershell
python -m quant_research_signal_runtime.dividend_sources "$round/input" --cutoff 20261130 --token-file $tokenFile --stage static
python -m quant_research_signal_runtime.dividend_sources "$round/input" --cutoff 20261130 --token-file $tokenFile --stage events
python -m quant_research_signal_runtime.dividend_sources "$round/input" --cutoff 20261130 --token-file $tokenFile --stage formations
python -m quant_research_signal_runtime.dividend_sources "$round/input" --cutoff 20261130 --token-file $tokenFile --stage verified-formations
python -m quant_research_signal_runtime.dividend_market "$round/input" --token-file $tokenFile
python -m quant_research_signal_runtime.dividend_research references $round --token-file $tokenFile
python -m quant_research_signal_runtime.dividend_research prepare $round --token-file $tokenFile
python -m quant_research_signal_runtime.dividend_research run $round
python -m quant_research_signal_runtime.dividend_report $round $release reports/dividend-income-20261201
python -m quant_research_signal_runtime.dividend_etf_valuation $round $release --token-file $tokenFile
```

`$release` 为 `4ac0f80a927a2963f9df12b239c35a9862cee28636f829df40234979afc73c7b`。`prepared/manifest.json` 绑定行情、来源、月末特征、目标、公司行动与缺口。每个研究账户保留实际订单、持仓、现金、应收、补税及日净值。正式服务的范围通过 `ops/backtest_service/client.ps1 plans --lane a_share_dividend_income` 查询。本轮准入申请为 `protocol/service-admission-request-4ac0f80a927a.json`，源码和冻结输入包位于同一目录，手工核对与账户归档位于 `final-audit/`。正式采纳须取得相应服务的准入和签名。

首次运行发现退市检查把多年前已清仓的股票判为仍有待处理权益。修正为核验退市时实持股数后，用相同输入重放。首版已写出的 67 个账户与修正版逐一对账，469 份金融账表摘要完全一致，4 份退市检查记录得到纠正。两个版本及逐项证据均保留在原研究目录。

第二版已写出 246 个账户时，逐笔审阅发现普通成本连续 Base 存在 15 笔卖出；原因是调仓器用开盘价把持仓调回百分比预算。此后仅在既定形成日以可用现金买入 510880。其他身份按冻结信号中的优先顺序下单，资金不足时保留真实成交差异。第三版的 384 个账户得到 372 个可核账结果，另外 12 格均为派现 ETF 等权对照。末版采用原冻结公告的基金合并比例和进位规则，同本金重新计算。四个发行沿用相同形成数据、候选公式、窗口及入选阈值。

## ETF 等权对照的公司事件

2025 年普通等权账户在 3 月 7 日登记持有易方达上证 50 ETF（510100）44,400 份。按公告比例 0.49719902 乘以总份额，再按投资者账户向上取整，3 月 10 日结转为 22,076 份，现金分配为零。该独立年度的四个情景分别按各自实持份额重放。[基金份额合并结果公告](https://www.sse.com.cn/disclosure/fund/announcement/c/new/2025-03-10/510100_20250310_F7LV.pdf)

连续期和 2026 年的等权对照持有新华中证红利低波动 ETF（560890），2 月 13 日起停止交易、进入清算。管理人公布每份 1.1788 元清算款、3 月 20 日发放，具体到账时间以销售机构为准。资金清算期缺可核实的逐日账户估值及实际可用日，这两个周期的四种情景共 8 格保留失败。五个候选与被动 Base 均未持有该基金。DIV04 对被动 Base 可比较全部周期，对等权 ETF 则仅能比较 2020 至 2025 六个独立年度。[停牌及清算公告](https://www.sse.com.cn/disclosure/fund/announcement/c/new/2026-02-11/560890_20260211_EAUE.pdf) · [清算资金发放公告](https://www.sse.com.cn/disclosure/fund/announcement/c/new/2026-03-13/560890_20260313_T7BV.pdf)

## 核账与计时

最终共 384 格，来自 5 个候选、7 个对照、8 个周期和 4 种情景。其中 376 格通过，8 格受上述清算事件限制。额外以日净值和现金流水独立重算了五个候选及两个主要对照共 56 个普通成本格；被动 Base 的 32 个账户逐个检查买入记录，卖出数量均为零。与份额合并修正前的结果逐一核对，其他 11 个身份的 352 个账户、2,464 份金融账表摘要和全部收益摘要一致。108 项针对现金、信号、报告以及既有股票/ETF 路径的自动化测试通过。

最终版串行运行耗时 17 分 09 秒，账户回放、核账及写出累计 16 分 28 秒。第三版串行运行耗时 17 分 01 秒；前两次提前停止的运行分别测得 67 格共 2 分 13 秒、246 格共 10 分 39 秒的账户处理时间。四次累计账户处理时间为 45 分 40 秒。原始资料采集和人工逐公告核验缺少独立秒表记录。各次沿用同一冻结源包和形成日目标，最终 384 格均从各自初始现金重放。

中央 MySQL 任务 `dividend-income-20261201` 已读回工程结果归档及独立服务准入待办。账户包中的 3,394 个文件逐件回读校验，账户包 SHA-256 为 `2ae11e18cc78a772e43eaa64144a4362edb3f8d8ebb41bf648806e01a8e6ab2d`。汇总回执 SHA-256 为 `ff02544bce37210c0947d5a6ba4f5e1505cb40e9a91942f8b8532e9020dbf206`。
