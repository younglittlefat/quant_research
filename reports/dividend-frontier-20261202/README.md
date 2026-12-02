# 分红策略挑战 DSV03

**已结束。** 15 个新候选中，按实付股息重配银行仓位的 DSZ04 达到事前增收标准。100 万元普通账户税后年化 19.965%，最大回撤 11.171%。回撤距容许上限仅 0.0183 个百分点，双倍成本与延迟成交情景均未保住增收门槛。[结果、七个独立年度与压力测试](results.md)

目标是找到在同资金、同周期、同执行规则下满足[双路径判据](criteria.md)的分红策略。这批历史已经用于研究，所有新结果按历史探索解释。

2026-12-02 中央登记的分红母会话仍为 active，已通过 continue 记录新授权；挑战以单独的冻结文件和研究编号登记，沿用原首轮被动签名账户。基准账、选择依据及来源见[DSV03 原报告](../dividend-active-challenger-20261201/qualified.md)。累计实收净分红、波动、盈利集中度与执行压力随结论披露。

首批拟检验用不同派息收入来源分散直接银行风险，以及重配既有派息仓的收益增量。机制和直接控制在首批冻结中列明。旧批 W 有自己的条件和比较对象；本次不会将尚未产生账户的旧计划当作已完成研究。

## 已有证据与首批结果

对既有签名批次按新目标重看，280 条角色记录有 269 条可计算（118 条正式候选、122 条对照、29 条被动参照），其余 11 条保留原限制。重复角色和控制均计为记录，未计为新策略。可计算的记录无双路径命中。最接近的 T 批波动骤升控制税后年化 19.844%，最大回撤 11.841%，离增收路线的回撤上限还差 0.652 个百分点。

| 首批 X，100 万元普通连续账户 | 税后年化 | 最大回撤幅度 | 累计实收净分红 | 相对直接控制目标不同的月数（共 84） |
|---|---:|---:|---:|---:|
| DSV03 | 17.360% | 10.689% | 638,445.79 元 | — |
| 510880 | 8.539% | 19.604% | 361,622.30 元 | — |
| DSX01 | 15.265% | 11.817% | 531,422.69 元 | 84 |
| DSX02 | 14.656% | 12.002% | 512,674.68 元 | 72 |
| DSX03 | 18.184% | 10.893% | 659,195.78 元 | 38 |
| DSX04 | 15.608% | 10.388% | 580,279.25 元 | 27 |
| DSX05 | 16.925% | 11.876% | 616,602.20 元 | 79 |

现金流覆盖的非金融派息股每个月都有可选证券（每月 8–65 只），DSX01 仍落后 DSV03。选择盈利相对强势时增配的 DSX03 改善年化 0.824 个百分点，回撤加深 0.204 个百分点。银行拥挤才引入非银行派息股的 DSX04 回撤浅 0.302 个百分点，年化降低 1.752 个百分点。X 的五项都未达标，启动已预先冻结的 Y 批。X 服务受理至签发 263.99 秒，其中账户回放 111.82 秒、核验 111.97 秒、归档签名 37.27 秒。完整客户端报告首次在服务发行目录缺少报告依赖，改从同一 Git 提交的完整审阅快照读取后通过；金融账户沿原运行号复用，服务失败重试为零。[X 冻结](round-x/freeze.md) · [X 签名复算](<//FNOS/backtesting_archive/quant_research/research/dividend-frontier-20261202/round-x/review.md>) · [形成审计](<//FNOS/backtesting_archive/quant_research/research/dividend-frontier-20261202/round-x/formation-audit.json>) · [服务计时](<//FNOS/backtesting_archive/quant_research/research/dividend-frontier-20261202/round-x/machine-clock.json>)

## 第二批 Y

| 机制 | 税后年化 | 最大回撤幅度 | 净分红 | 相对直接对照变化月数 |
|---|---:|---:|---:|---:|
| DSY01 增量分两期确认 | 15.434% | 11.517% | 505,878.56 元 | 84 |
| DSY02 当前目标风险预算 | 16.476% | 10.978% | 570,910.94 元 | 51 |
| DSY03 收入来源相对强弱 | 19.219% | 17.286% | 675,868.92 元 | 74 |
| DSY04 超重部分再投低共同跌幅网络股 | 18.831% | 11.294% | 716,212.52 元 | 51 |
| DSY05 个股价格确认 | 17.501% | 11.841% | 669,892.24 元 | 35 |

DSY04 把单股上限释放的资金投向共同下跌程度较低的网络派息股，相比将这部分留现金的直接对照，年化高 0.879 个百分点，最大回撤相同。与 DSV03 比，年化高 1.471 个百分点、回撤加深 0.605 个百分点，两项都未达到增收路径。分期买入与更早降仓也损失收益。Y 的全部 352 本账户完成，服务受理至签发 252.72 秒，失败重试为零。两批累计十个候选均完成了八周期、四情景。第三批检验已签 T 组合的收益是否能在更分散或市场广度转弱时有防守的配置中保留。[Y 冻结](round-y/freeze.md) · [Y 签名复算](<//FNOS/backtesting_archive/quant_research/research/dividend-frontier-20261202/round-y/review.md>) · [控制身份审计](<//FNOS/backtesting_archive/quant_research/research/dividend-frontier-20261202/round-y/formation-audit.json>) · [服务计时](<//FNOS/backtesting_archive/quant_research/research/dividend-frontier-20261202/round-y/machine-clock.json>)


## 第三批与停止条件

Z 批共五个候选，以原 T 高收益组合和 DSV03 为对照。DSZ01 年化 19.555%、最大回撤 11.295%，其回撤越过上限；DSZ04 同时满足收益增量和回撤容差，其他候选均未命中。Z 服务受理至签发 234.57 秒。三批服务派发总计 751.28 秒，832 本首次计算、224 本复用完全相同的有序目标，三批均无服务失败重试。上述服务墙钟不含方案编写、部署、客户端复算、来源审计及登记时间。AA 备选草稿在命中后停止，金融派发为零。[Z 冻结](round-z/freeze.md) · [Z 独立服务复算](<//FNOS/backtesting_archive/quant_research/research/dividend-frontier-20261202/round-z/review.md>) · [Z 计时](<//FNOS/backtesting_archive/quant_research/research/dividend-frontier-20261202/round-z/machine-clock.json>)


财务和运行复核完成。Z 中的 DSV03、三个原 T 波动对照和原 T 全投对照，均对回各自原始签名的 32 本账户、每本 8 张表。收益策略的原报价、逐笔成交、实付股息及税批次对回 96 本账户。分红相关自动化回归 330 项通过。2026-12-02 北京时间 13:32:57 提交事前判据，14:25:58 收到 Z 批签名结果，两者间约 53 分钟；源审、经济登记及归档另耗时间，各研究人员投入没有完整单独计量。三批已从中央回读，并核对持久存档后清除服务端 9,510 个临时文件、230,884,015 字节；清理后重新验签了 Z 的 352 本账户。本机审阅快照和未派发草稿集中在 D 盘 cleanup，宿主策略阻止删除临时快照。[Z 的原 T/V 对照](<//FNOS/backtesting_archive/quant_research/research/dividend-frontier-20261202/round-z/historical-control-parity.json>) · [清理回执](<//FNOS/backtesting_archive/quant_research/research/dividend-frontier-20261202/round-z/worker-retirement.json>)

中央 MySQL 结案键为 `a_share_dividend_income/dividend-income-20261201/dividend-frontier-20261202/search-closeout`。可从索引找回 15 个候选结果、逐批签名账户和来源审计。[整轮归档索引](<//FNOS/backtesting_archive/quant_research/research/dividend-frontier-20261202/search-closeout.json>)

2026-12-02 分红 Z 批的公共派息特征、独立复算回执、正确性与墙钟见[性能验收](performance.md)。
