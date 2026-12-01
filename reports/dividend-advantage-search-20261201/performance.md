# 分红研究的机器墙钟与加速验收

2026-12-01。用户要求先优化分红 lane 已观察到的机器耗时，再恢复[更优策略搜寻](README.md)。目标为同样的冻结工作量、相同金融结果和资源约束下，尽量将耗时降至原来的十分之一。性能验收开始时，A 已在旧版本提交，B 和 C 已冻结。下文按实际服务事件回读历史时钟和两版加速结果。

## 三种历史负载的最终实测

从普通客户端首次受理计到独立服务首次成功签发。三组运行保留原有账户数量、签名校验和金融限制。新金融作业一次只跑一组。

| 相同冻结负载 | 旧机时 | 优化后 | 整笔提速 | 正确性 |
|---|---:|---:|---:|---|
| 首轮 DIV01–05，384 本 | 40 分 26 秒 | 3 分 44 秒 | **10.85 倍** | 全部 384 本重算；376 本的 3,008 张表逐字节一致，8 本原行情缺口一致 |
| 混合股票 A，352 本 | 54 分 53 秒 | 4 分 43 秒；修复零碎股后的复测 5 分 06 秒 | **11.63 倍；复测 10.78 倍** | 全部 352 本重算，2,816 张表及税后经济指标一致 |
| 双 ETF DCS01，96 本 | 1 分 58 秒 | 28.86 秒 | **4.08 倍** | 768 张表、ETF 分配和全部归档结果一致 |

首轮全量重测 `2c85b3f35f17419287e09ea0e4ea970f` 的回放阶段为 2,192.22 → 123.30 秒，核验 145.47 → 71.15 秒，归档签发 85.00 → 27.40 秒。排除归档的实际回放加核验提速 **12.02 倍**。优化后 2,904 个不同归档内容均已登记，旧版的运行前目录状态未采集。若仅把优化后的签发成本替换为旧版 85.00 秒，同一首轮相当于约 **8.63 倍**；这一数值是敏感性估算。A 批对应估算为 9.82 倍。真正未见策略 B、C、D 的签发时钟分别为 350.09、332.87、297.04 秒，各有约九成内容对象首次写入；它们没有旧版本同负载实测，按实际秒数报告。[首轮逐账户签名和复算](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/signed-DIV-first-round-final/comparison.json>)

## 历史实测

| 工作量与证据 | 机器墙钟 | 能作的比较 |
| --- | ---: | --- |
| 首轮 DIV01–DIV05，末版旧执行，384 本 | 1,029.06 秒 | 当时每个候选的 32 本分别记 70.47、151.16、114.58、20.91、76.27 秒，含回放、核账、写表、表摘要；其他角色、共享准备和尾段另计。前一完整版为 1,020.66 秒。两个中止版本只留有 246、67 本账户的局部计时。 |
| 共享独立服务重测同一首轮，384 本 | 2,426.13 秒 | 信号重建及账户回放 2,192.22 秒；独立核账 145.47 秒；正式归档与签发 85.00 秒；队列和转换 3.44 秒。第一项占 90.36%。376 本可用账本的 3,008 张表与旧版一致，8 本原有缺口保留。[签名与计时](../dividend-income-20261201/README.md) |
| DCS01–DCS05，各 96 本，共 480 本 | 首笔提交至末笔签发 524.75 秒 | 五笔串行，后四笔提交后在队列等待约 116、217、312、417 秒。每笔回放 50.02–54.99 秒，核验 41.13–47.05 秒，两部分都值得优化。DCS01 随后独立复测 112.23 秒。[双 ETF 实测](../dividend-core-satellite-20261201/README.md) |
| 混合股票 A 批，352 本 | 原服务 3,293.23 秒 | 固定研究身份及旧发行快照见[搜寻记录](README.md)。记录到签发的总墙钟和各服务阶段；普通客户端验签、独立报告、人工解释和中央登记另计。独立年度数量、实际持仓和成交数都影响规模，跨批直接相除没有同工作量含义。 |

## 开工前固定的对比口径

1. 对完整历史、同一实现边界使用服务生命周期的接受、开始回放、开始核验、开始归档、成功签发。逐笔等待及重叠区间分开，原回执缺少的细分保留未知。程序 A/B 使用优化前 Git `ab0f39ed3` 或实际签发该作业的冻结版本、同一 Python 环境与 SHA 固定输入。输入原件摘要为 `51ca639c465e6dbb668d1e4a7222b5e87de7f1c76f828a6f299fba92dce42947`。信号和账表实验只用旧试验及纯源目标。
2. 先在有代表性的首轮股票、ETF 和机制对照定位 CPU、Parquet、网络 I/O、重复读取及相同配置重复计算。微基准按相同资源做交替测试，记录原始秒数、工作量、重复次数、冷/热条件和内存。开发时用一个数值线程，整批同时运行一个金融服务作业。第一次解析的收益、同批复用、已有结果的读取和冷算四者分别记录。
3. 结果验收覆盖 84 个形成月、证券、权重和下单优先级，实际账户逐表比较 `daily_equity / orders / positions / tax_ledger / corporate_actions / corporate_action_issues / accounting / targets`。金额、顺序、类型、不可用账户及其原因为逐值相等；Parquet 字节如有编码差异，另外报告。不同账号的签名和计算身份按各自发行版本核验。共享后端只有在完全相同的经济账户定义及目标下才能复用结果。现金、股数、税龄及待收分红各账户独立。
4. 通过代表用例后，优化版共享服务重放已冻结 A 批，352 本逐格对齐并比较接受至签发墙钟。后续同类试验从统一的信号、现金账户和服务入口自动获得改进。十分之一目标按整批实测判断，局部加速、重复读取或使用更多 CPU 的比值单列。若仍有显著热点，先检查可安全消除的机器工作，再判定恢复研究的条件。

## 进展

- 复核旧服务回执、首轮三个阶段及双 ETF 每笔作业的排队区间。一个已签名股票对照连续账户的初次采样中，公司行动准备约占 72%，重复解析日期 10,049 次。同一市场的多资金、多情景账户反复承担这一成本。正在测量优化及其适用范围。
- 第一轮服务核验后的 3,008 张原账存在相同的空问题表等对象；376 本完整账户的身份全都不同。只有逐表读取或经过经济身份核对的同角色复用可以计入对应收益。B、C 中已知有相同机制控制，A 批中不存在完全相同的整期角色，成交次序也须纳入身份。

### 账户与证据链实测

同一台 Windows 主机、相同历史输入、进程内重复测试。表中每行单独计时，不能相加或据此推算整轮倍数。原始逐次记录存放在[性能证据目录](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance>)。

| 同工作量 | 原版 | 新版 | 验收 |
| --- | ---: | ---: | --- |
| 6 本原签名账户，用覆盖不同机制的账户中位墙钟相加，单 P 核、3 对交替 | 11.747 秒 | 2.269 秒 | **5.18 倍**。进程 CPU 时间 10.141 → 2.016 秒，48 张表的各列、顺序、类型及审计结果一致。含税后换股、部门对照、被动 ETF 和份额合并。被动单 ETF 账的 CPU 基本持平。[逐本记录](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/core-ab-final.json>) |
| 双 ETF 6 本原签名账户，5,748 账户日，48 张表的编码写入、读回、独立核账和汇总，8 次交替 | 3.780 秒 | 1.137 秒 | **3.33 倍**。写入 1.919 → 0.356 秒，读回 0.662 → 0.580 秒，核账与汇总 1.187 → 0.214 秒。48 个 SHA 和完整金融摘要一致。[逐次记录](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/dcs-io-audit-balanced.json>) |
| 研究方从服务归档回读 6 本原签名账户，包括独立核账，8 次交替 | 0.379 秒 | 0.287 秒 | **1.32 倍**。先核实际读取字节的 SHA，再解码同一份数据。服务签发时钟之外的收益。[逐次记录](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/consumer-read-balanced.json>) |

公司行动的常规日期走统一日期解析；异常格式保留原解析行为。成交约束仍检查小额订单、近期反向交易和递延订单。确定超过这两个金额阈值的订单跳过无效历史扫描，成交后仍进入其他订单可见的历史。写账、核账和独立报告复用同一种单表传输，共享独立服务工作进程采用已有的性能核设置，并把实际设置和进程 CPU 秒数写入签名阶段回执。同一批内只有完整目标流、买入顺序和普通执行规则都相同的角色可共用一次回放；每个逻辑账户仍单独出表和核验。

另做了两个反向检验。缓存分笔红利税中间数对慢账的 CPU 节约 11.5%，但行业对照墙钟略增，保留原税账实现。155.8 MB 的冻结 ZIP 共 2,554 个成员，暖读下先复制到本地再复验耗时约 1.98 秒，直接展开约 1.86 秒，沿用原方式。[税账实验](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/potential-prototypes-ab.json>) · [ZIP 实验](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/zip-ab.json>)

另用同一核心交替八次测试，48 张混合账表、2,085,335 字节的 NAS 编码写入与读回从 3.695 秒降至 1.122 秒（3.29 倍）。两个不同的真实年度账户和一个完全相同的普通策略角色，从回放开始到三份账均核验完毕从 6.101 秒降至 2.746 秒（2.22 倍），24 张表全匹配原签名。另将相同旧代码放在两种 Windows 执行设置下，DSS01 公司行动准备耗时 1.756/8.398 秒，DIV01 年度账户耗时 1.414/6.857 秒。实验同时涉及核型、节能与优先级，历史服务实际用过哪些核尚无记录。新服务只复用项目原有的性能核与节能设置，维持单作业及计划任务的原优先级。[混合 I/O](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/service-io-48-signed.json>) · [角色复用](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/service-accounts-3-signed.json>) · [Windows 执行设置](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/service-cpu-placement-signed.json>)

### 同一来源在三个研究批次的形成日重建

在同一性能核、一个数值线程，分别从旧 Git `ab0f39ed3` 和新 Git `1bf589898` 的源码重新生成。每个批次每版各一遍。84 个月的 409,011 行原始特征、16,824 行首轮目标、覆盖表，以及下列三个批次各自的候选和机制对照目标逐格一致，含顺序及类型。目标行数均不含公共被动角色。

| 批次 | 本批目标行 | 原版墙钟 | 新版墙钟 | 原版 CPU | 新版 CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| A，小股票池 | 15,730 | 50.304 秒 | 28.684 秒 | 43.531 秒 | 25.266 秒 |
| B，较宽股票池 | 13,304 | 43.241 秒 | 36.106 秒 | 37.453 秒 | 31.219 秒 |
| C，行业机制 | 11,154 | 40.801 秒 | 34.802 秒 | 35.719 秒 | 29.922 秒 |

财报按公告与报告期一次排序，取各形成日仍有资格的期间。只为这些报告聚合分红覆盖金额，完整的现金派付记录继续参与股息计算。三批财报阶段合计 16.699 → 4.154 秒，股息面板 38.935 → 33.699 秒。A 批还按当时可见的公司行动版本复用价格历史，三批信号总 CPU 从 116.703 降至 86.406 秒。[A 原版](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/baseline-sharedpanel-A.json>) · [A 新版](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/final-sharedpanel-A.json>) · [全部逐次记录](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance>)

### 第一版完整服务验收

共享服务 `reserves` 切换到 `1bf589898`，沿用同一端口、签名密钥、串行工人、输入及使用权限。本次在原 81 个计划之外预先登记 B、C，验收时继续只运行原有 A 和 DCS01。优化前后的研究原件分别保留；性能复测使用单独的运行 ID。发行快照为 `033b517f822ec6aea5697f480d7935fe4c4af28863f495810c03f8bacd126e22`。

| 服务计时 | 混合股票 A 原版 | A 第一版 | 双 ETF DCS01 原版 | DCS01 第一版 |
| --- | ---: | ---: | ---: | ---: |
| 排队至开始 | 3.35 秒 | 1.55 秒 | 1.74 秒 | 1.65 秒 |
| 数据准备、信号生成和全部账户回放 | 2,917.63 秒 | 166.33 秒 | 54.99 秒 | 12.77 秒 |
| 独立核验 | 288.33 秒 | 148.76 秒 | 47.05 秒 | 20.74 秒 |
| 归档签发 | 83.54 秒 | 34.12 秒 | 13.80 秒 | 3.23 秒 |
| **普通客户端提交至首次成功签发** | **3,293.23 秒** | **350.96 秒，9.38 倍** | **117.78 秒** | **38.50 秒，3.06 倍** |

A 第一版运行 `aaf659c30a074c1fa1ea13684faedc36`，原版 `27c8bb894e9749cc8f0e0c251ee0eae8`。352/352 个逻辑账户全部重新起账，未复用任何账户。2,816 张账表 SHA、字节、审计与全部经济指标一致，独立验签两份发行，再从原始账本复算税后分红、净值和风险。整包 SHA 相同，为 `96d0cf2e7674eb65ebe89af379ab7c646e01ab7a52990820ab74ae035db90923`。原版封存期间抽样 96 个唯一对象有 85 个首次出现；第一版签发时已有同字节对象。排除封存及队列后，两次都实际回放和核验的阶段从 3,205.96 降至 315.10 秒（10.17 倍），整批报告采用包含封存的 9.38 倍。单个工人以原 BelowNormal 优先级运行，峰值工作集约 674 MiB。[逐账户核验](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/signed-A-parity.json>) · [进程采样](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/shared-worker-measurements-A.jsonl>)

DCS01 第一版运行 `e5ecfcacd7874be59315e1eabaadc71a`，原版 `e32630b85e074185bfedff5477efbef5`。96/96 个账户、768 张账表、960 条证据引用及完整 866 个归档文件均一致。共享服务此前同账带的复测用时 112.23 秒，以这笔为参照则提速 2.92 倍。第一版提交前共享归档已经有全部 623 个唯一对象；原始运行的系统页缓存状态未知。两类回测均无失败或重试。[完整对账及原始事件](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/signed-DCS01-optimized/comparison.json>)

A 第一版账户计算、账表编码和写入分别为 79.24、7.98、18.25 秒，账表读回与解码为 56.10 秒，逐账户独立核账为 8.92 秒。将这一轮实际数据带入第二步，仅检查同一角色重复准备的事件与目标、以及核验中等待 NAS 的占用，随后按同一冻结身份再次验收。

第二版的独立小样比较同一核上真实的五个账户配置。DSS01 五账用时从 1.62 降至 1.30 秒，税后换股 DIV03 从 1.71 降至 1.39 秒，被动 ETF 从 0.24 降至 0.19 秒。各套资金、税龄、权益数量、现金、订单与八张账表逐值相同。同一冻结市场只校验一次源条款，同一角色共享只读目标；依费率决定换仓的规则仍按费率分开准备。[三角色逐次结果](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/prepared-role-ab.json>)

按每本八张表验证 NAS 四路只读时，第一项冷热混合试验的总墙钟改善，但“双 ETF 超过半数单账更快”只有 12/24，未通过该分项。另取两组与第一次不重合的各 24 本，在两边都预热后逐户做 ABBA/BAAB。混合账表读解码 1.335 → 0.922 秒，双 ETF 1.298 → 0.859 秒，两组各 24/24 账户变快。每次最多读取同一账户的四张表，仍按原顺序在单线程解码和抛错。普通客户端的签名回读也使用协议已有的大小及 SHA 校验，在同为四路的 DCS01 试验中 1.507 → 0.318 秒，五类负例均拒绝。客户端原本允许最多八路，此数字只涵盖相同四路上限；该收益发生在签发之后。[新样本股票](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/prefetch-confirm-mixed-A-prime.json>) · [新样本 ETF](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/prefetch-confirm-DCS01.json>) · [客户端原始计时](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/ordinary-attestation-dcs01-abba.json>)

### 最终版在共享服务的完整重测

提交 `7d68930aa`，发行快照 `b2f9ad4b6fce988d0881c6b51d65001741d6c5cff3053a4797dae3fc8bd8f2e1`，计算构建 `0898b4b68bbfa274af384159588b27631c85402b7818959032eed73b1bdbce83`。原共享实例继续服务 83 个计划。混合股票 A 运行 `2eaa982401f14e488343fa52f603448c`，从提交到签发 **283.15 秒（4 分 43 秒）**，原版 3,293.23 秒，第一版 350.96 秒。完整历史重放实测 **11.63 倍**。352 本账户全部独立起账，账户结果复用数为零。新旧回执共同指向相同原始账包，普通客户端全量核验 352 本。

| 混合股票 A 的机器阶段 | 原服务 | 第一版 | 最终版 |
| --- | ---: | ---: | ---: |
| 排队至开工 | 3.35 秒 | 1.55 秒 | 1.44 秒 |
| 生成信号与回放 | 2,917.63 秒 | 166.33 秒 | 141.17 秒 |
| 独立核验 | 288.33 秒 | 148.76 秒 | 109.05 秒 |
| 归档签发 | 83.54 秒 | 34.12 秒 | 31.30 秒 |
| **首次受理至首次签发** | **3,293.23 秒** | **350.96 秒** | **283.15 秒** |

相同 2,816 张表（104,880,766 字节）的读回解码从第一版 56.10 秒降至 21.27 秒，计算 352 本账户从 79.24 秒降至 53.75 秒。工人的峰值工作集 675.92 MiB，保留原优先级；同一时刻只计算一个金融作业。最终版重新生成信号、回放、独立核验合计 250.23 秒，对应原版 3,205.96 秒，**12.81 倍**。原版归档较冷，两个优化版本均已存在同内容对象；11.63 倍限于这次完整历史重测。若按原版的 83.54 秒收取归档成本而保留新版实测的其他阶段，约为 335.39 秒、9.82 倍，此为敏感性估算。新策略首次运行另记实测。[最终签名及账包](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/signed-A-final>) · [最终进程采样](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/shared-worker-measurements-final.jsonl>)

独立交叉验收逐户读取两个发行包，最终 A 的 352/352 本、2,816/2,816 张表及所有收益、风险和税后分红逐项一致，零受限、零计算身份差异。DCS01 终版运行 `f833e6aaa194448b8ee559e579818a6c`，96 本共用三个角色的只读目标定义，组内账户独立起账。回放 11.05 秒、核验 12.78 秒、归档签发 3.02 秒，提交至签发 **28.86 秒**，相对原版 117.78 秒为 **4.08 倍**，相对共享实例的 112.23 秒为 3.89 倍。两次验签复核了 768 张账表、960 个证据引用和全部 866 个文件，税后经济摘要及整包哈希完全一致。该双 ETF 计算量小，其独立核验和签发仍占 15.81 秒，实际整笔没有达到十倍。两个终版作业均零失败、零重试。现有研究客户端自动使用上述实现，可以恢复新策略搜寻。[A 终版逐户对账](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/signed-A-final-parity.json>) · [DCS01 终版回执和原始时钟](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/signed-DCS01-final/comparison.json>)

B 批首次运行 `07e5e64059d8432fa3351ad2b8de38b7` 于 21:01:58 在首本连续账户回放中止，约 67.59 秒后返回失败，未签发金融结果。遇到零碎送股时，原引擎需要给该账户追加权益处理不明的诊断。共享市场条款后误将账户诊断容器也改成只读，A 和双 ETF 都未触发此分支。修复使每本账户取得独立的可追加问题列表；已核条款只读共用。回归覆盖两个连续账户遇到相同零碎送股，结果逐表匹配原引擎，附加问题不串账。保留原冻结定义、失败运行与事件，修复后的发行另行验签。[原失败回执与栈](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/round-b/attempts/07e5e64059d8432fa3351ad2b8de38b7>)

零碎送股修复版 `4e176e1b1` 在相同旧输入、相同 352 本上另做整批重测。从受理到签发为 **305.58 秒，10.78 倍**；回放 155.53 秒、核验 116.40 秒、归档 32.02 秒。逐户从签名账本复算 352 本，2,816 张完全一致。该版耗时与上次 283.15 秒的差异保留，能给出这一类负载重复运行的实际范围。两次加速复测均已有相同内容的归档对象。2022 年发行人数据修订另立研究身份以保持这组性能实验输入不变。[修复版逐账户验收](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/signed-A-fix-parity.json>)

### 新机制首次运行的成本

B 修订版首次有效运行 `2c329aaeb1b5489aa32dcccc9fe6e30c` 的首次受理至签发为 **350.09 秒**。回放 151.36 秒，独立核账 119.32 秒，归档签发 78.66 秒。11 个角色的 352 本中，320 本为独立首算，余下 32 本对应同批中有序目标和执行规则完全相同的组合。按归档前工程目录登记情况逐对象对账，2,445 个不同内容中有 2,221 个首次写入，共 79,040,818 字节。该实测展示了新数据写入的成本；旧版没有跑过同一份完整 B，故只报告绝对时间。签发后客户端约 2.45 秒观察到成功，验签 7.65 秒，取得并保存完整回执 2.11 秒，独立重算及生成报告 74.89 秒。从受理至比较报告可读共 **437.20 秒（7 分 17 秒）**。上一来源版本失败尝试另花 67.59 秒；修订来源、工程修改与独立复核工作的人工墙钟另计。[完整机器事件及归档对象对账](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/round-b-r1/machine-clock.json>) · [客户端各段实测](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/round-b-r1/client-clock.json>)

C 首次运行 `67c898f7e5ec4d2288bd072cdeaf8d4f` 从首次受理到签发为 **332.87 秒**，回放 138.80 秒、独立核账 123.18 秒、归档签发 70.18 秒。320 本首算、32 本在完全相同的角色内共享结果；2,541 个不同归档对象中新写入 2,310 个、72,920,306 字节。独立重算并出报告另用 78.84 秒。计入客户端观察成功、验签与回执读取，从受理到比较报告可读约 **444.59 秒**。[C 的服务时钟、归档与工量](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/round-c-r1/machine-clock.json>) · [客户端计时](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/round-c-r1/client-clock.json>)

D 批五种全新机制复用了同一套代码。288 本实际首算、64 本同批复用，共签发 352 本。首次受理至签发 **297.04 秒**，回放 124.70 秒、核验 115.47 秒、归档签发 55.25 秒。2,171 个不同对象中新写入 1,933 个、63,400,139 字节。独立复算及生成报告另用 61.84 秒，计入客户端观察、验签和取件后，受理至报告可读共 **391.16 秒**。D 找到达标者，后续机制的现金流与估值使用同一独立账户与签名入口。[D 完整服务事件](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/round-d/machine-clock.json>) · [D 客户端实测](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/round-d/client-clock.json>)

## 交付回归与清理

最终在主干跑通分红信号、个人账户、发行人数据修订、研究报告、出版和独立回测服务的 166 个测试，含隔离 MySQL 表上的并发提交与工人互斥。11 份已签发工单及 1 份失败工单的临时文件逐一核对大小与 SHA-256 后移除，共 30,497 个、932,349,413 字节。另核实一份未采用的工程原型无有效引用，保留 D 盘恢复副本后从工程归档下架。两项合计 1,054,358,866 字节，按逻辑文件大小计。[清理清单及回读凭据](<//FNOS/backtesting_archive/quant_research/research/dividend-advantage-search-20261201/performance/worker-retirement.json>)

清理后，普通客户端再次从共享服务验签。回读的 `artifact.sha256` 在首轮 384 本为 `5556b4bc315ecd4d9519964b6c77b5a5bc2c6edcc3216b6ef4292cf80dc663c1`，在 D 批 352 本为 `3a7328c6a08d9d1032172891385a9fcd904f049bb2544be3d44e3f249d73dd99`。两组均可从正式归档取证。四批研究的中央登记及原始首轮基准可继续按原身份查询。
