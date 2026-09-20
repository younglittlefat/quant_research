# Round7优化需求：补齐FIRE对照口径和剩余历史证据

状态：2026-09-21，**Round7已完成并正式结案：理论国债156格新算，完整参考1872/1872、经济复盘100%、整体ready=true；R7-1至R7-4均已按验收范围完成，最终回执见第5节。本轮不写Round8、不修改生产**。历史调查仍保留2份不可恢复AER原件，不能称全部历史原件已找回。原待审版及入口文件已按原字节归档，见[启动回执](../reports/research-efficiency-round7/receipts/start.json)；本次续办前版本再次保全，见[续办入口回执](../reports/round7-treasury/receipts/entry.json)。Round6已交付两条lane各5候选与100%经济复盘，但FIRE长期参考集当时仍未全部完成。研究与归档证据见[Round6第7节](research-efficiency-round6-requirements.md#7-round6实施与验收进展持续更新)及相应回执。

## 1. 背景与目标

研究流程的目标仍然是：新对话只需说明lane和研究目标，agent便能接着正确的Base、资金和历史证据，完成至少5个不同候选的完整比较，以及所有已回测结果的经济复盘。没有胜过Base是有效结论；没有交付足够回测不能标成功。

Round6实测将股票Base恢复成真实可执行账户，也修复了公共输出、候选计数和归档恢复。FIRE的难点进一步落到了具体数据和基准口径：不能把纸面收益序列当作可交易策略，也不能一边要求期初一次买满100万元，一边在未通过现行1% ADV20模型上限时忽略原容量约束。本轮只处理这些已发现的问题，不重新设计全lane工作流。

## 2. 待优化项

### R7-1 明确国债ETF基准的成交口径

**问题**：在21个沿用旧时间范围的cohort中（12个旧独立账户范围、9个旧切片升级为独立起账），511010与511260分别有10个cohort无法同时满足100万元、期初一次全额买入及原1%成交容量限制。这些失败分别对应7个和8个不同起日，不是各10个不同起点，也不表示已穷尽全历史。其他已核查国债ETF存在上市太晚或中途退市，不能直接覆盖全部旧周期。提高本金解决了买不起一手的问题，也让容量问题更明显。

Round6随后实际执行了选定的511010全部26个cohort、每个6种情景：96/156个账户完成并复盘，60个因上述10个旧cohort的入场容量受阻，5个新增周期全部通过。2019-01-02入场本来通过（目标8500股、模型容量10100股），延长到最新日的周期沿用这个通过起点，没有新增第11个失败cohort。这是原1% ADV20模型的执行边界，不表示交易所限制或市场客观上绝无成交可能。

**目标**：提供用户所要的“钱全部投入国债ETF后会怎样”对照，同时让可成交策略的比较口径可辨识、可重复。国债ETF仍有价格波动和回撤，报告称“国债ETF买持基准”，不把收益写成保证无风险。

**改哪里**：FIRE专用对照计划复用既有矩阵；此次选定口径的脚本在`tools/research/round7-treasury/`，保留原`round6-fire/`及`round7-fire/`冻结版本。新增`lanes/treasury_reference.py`专用适配器，在`markets/cash_account.py`及`core/source_audit.py`加显式理论口径，公共执行默认不变；`continuity/reference_delivery.py`核对实际身份与容量口径。

**具体怎么改（已选定）**：用户选择理论期初全买。保留原96成功/60失败，新增独立理论国债参考身份，显式修改参考合同后重算全部156格。普通场景首日以全本金扣费后买最大整手、分红留现金；提款压力场景沿用8%储备。该参考所有成交不施加ADV容量，其他实际策略仍按原1%容量。只实现选定口径，不新增分批版本。理论结果在授权后的矩阵中只承担机会成本参考角色，不成为策略可成交证据。代码与完整口径见第5节和[用户选择记录](../reports/round7-treasury/authorization.md)。

**验收**：用户选定并明确更新对照合同后，全部规定周期完成选定口径的真实计算及复盘；基准身份与费用/容量口径写入账户和对照清单。“只有未完成原因”只算诊断交付，不能算原对照集达标。此项涉及原需求取舍，审阅选择前不放宽容量执行。

### R7-2 让历史Top10建立在真实可重放策略上

**问题**：历史目录中的很多策略名实际是收益序列混合、诊断控制或同一经济策略的别名；另有两个已恢复定义在601077上市前产生其持仓权重。它们不能因为旧指标高就直接进入Top10，也不能用回填价格修成成功。

独立subagent已取回33份原件，并逐SHA补验BFI33/34的4份订单、容量账。两批10个候选的37,616笔非零交易均按委托全额成交，每策略初始8笔缺ADV也照常成交；按表内CNY单位，37,254笔超过1%容量。即使假设原ADV漏乘1000，仍有10,482笔超限。旧账户本金均1亿元，与本次100万元不同，不能将这套旧收益排名直接当作合法可执行排行榜。`adv_participation`字段是百分数，报告已按原值关系核对，不能再误当纯比例。旧BFI31–34的`source_precheck_pass`还混入正超额收益/命中率条件：20项均标失败，但17项通过各自的原覆盖检查；收益不好不等于数据不可用。详见[独立原账核查](../reports/research-efficiency-round6/top10-independent-review.md)。

**目标**：给出清楚限定候选池、按预先冻结的历史同条件筛选规则选出的部署Base以外10个不同历史策略，保留每个淘汰项的原因。Top10不能抵扣新一轮5候选。

**改哪里**：FIRE现有历史恢复、候选清单、原生目标准入和对照报告脚本；本轮结果放`reports/round7-fire/`，候选各自分目录，复用的Round6原件继续按引用读取，不覆盖旧目录；大账户和原始材料放artifacts/NAS。

**具体怎么改**：先将“原规则和输入均能恢复”“只有收益序列”“重复定义”“上市/时点不合法”分清。可恢复策略按已冻结的历史共同筛选窗口、费用、资金及排序规则，依Calmar、Sharpe等选10个；在查看百万正式矩阵收益前固定名单与输入不可恢复时的替补顺序，正式负收益不能成为替换理由。原收益失败照常保留。若只能覆盖一个已证实的候选池，标题写明池的范围，不能声称全历史最佳。只补确定缺失的输入和原规则，不搭建全历史排行榜平台。沿用现有矩阵清单核对每个策略/cohort/必要情景的实际账户与复盘，缺格就保持对照集未完成；已完成格按相同身份复用，不重新跑整批。

具体在既有历史筛选脚本中，将来源/时间覆盖和收益筛选分列；保留旧原件，追加更正映射。BFI33/34复用已找到的源定义和订单裁决，补原价、分红、交易日与前序20日成交额后，接现有现金账户引擎按真实容量执行；不复用原全额成交NAV，也不拿百分比单位猜测直接修成成功。136个恢复定义先按96条不同目标路径核对经济身份，路径不同仍须防止同策略别名，不能直接计96个候选。

下一步已定位的最小原件为BFI33、BFI34各一份`artifact_paths/target_weight_ledger`，共38,285,345字节，SHA分别`7c929557055cd96e6110eacded2d41aaf407c7ea1b912d5f83f04bb5636ead4f`、`b2989f762b84bec543679f4f9177f30837a9acdc9e8df93b4583d48d648f0c88`。这些是已登记但此次四表核查未读取的原件，不应写成外部数据失踪。恢复后结合原合同确认日期是形成日还是执行日，目标表存在本身不证明当时可知；只做必要的合法同条件排序重放，不重新下载失真的旧净值或重跑全部334个run。

**验收**：清单能追到每个策略的代码/目标/原件SHA；10个均为不同、真实可执行的策略身份，全部旧周期和新增周期完成原生百万账户重放及经济复盘；不使用缩放旧NAV或替换亏损项凑结果。Round6最终已完成的部分复用，不重复回测。

### R7-3 防止“做够5个候选”被误当成整个任务完成

**问题**：独立代码核查发现，本次FIRE任务已在mandate登记`round6_reference_matrix_ref`，round_scope也写明参考集缺口未补齐不得结案，但公共`close_session`只强制检查5候选/100%复盘。该矩阵字段尚无公共消费者；因此当前`ready=true`只证明新研究子项通过，不能证明包含历史Top10和国债的整个目标完成。本轮已由执行者保留active，未实际误结案。

**目标**：结束检查覆盖用户明确要求的全部交付；普通仅要求一轮研究的任务仍沿用现有5/100%规则。

**改哪里**：`continuity/delivery.py::progress`、`continuity/session.py::close_session`共用`continuity/reference_delivery.py`只读检查；FIRE由`tools/research/round7-fire/publish.py`整合既有Base、国债及新Top10的计划/结果引用。

**具体怎么改**：复用已冻结的参考矩阵引用，列明12个身份×26个cohort×必要情景的应交格子，以及实际账户、审计、复盘和NAS引用；Top10未冻结就明确待完成。增加一个只读完整性检查，核对每格的策略/资金/日历/情景和原件SHA。task-progress分别展示研究子项、参考集和整体是否完成，close_session调用同一检查。仅有完成数字或报告路径不足以通过；Base/控制仍不能进入5候选计数。没有额外矩阵的任务无需新增字段或流程。

**验收**：5/5/5而矩阵缺一格时拒绝整体结案；补齐同身份最后一格及复盘后允许结案，已有成功账户不重跑。清理原目录后仍能从NAS复核。只补这两类有实际依据的反例，不建设通用目标解析器或第二套任务状态机。

### R7-4 保留并定点补齐13条历史证据缺口

**问题**：Round6已按原SHA恢复AER两份原件，其中一份现存LF文本按可逆规则恢复为CRLF后逐字节匹配旧SHA，原LF文件SHA不同。AER仍有8份带旧SHA的原件缺口；趋势仍有3个当前索引未登记、没有原件SHA的逻辑合同名。现有其他摘要不能冒充这些合同。股票新增核对发现EMN10/11各一份机制卡原件有旧SHA但当前无法读回，因此合计13条：AER 8、趋势3、股票2。

**目标**：后续研究能清楚知道历史检索的覆盖范围，避免把“未搜索到”误判成全新方向。

**改哪里**：现有历史索引/CAS原件映射和对应恢复报告；只有发现实际映射错误时才改`src/quant_research/adapters/central.py`，不新增模糊匹配回退。

**具体怎么改**：复用Round6逐项缺口清单，对AER 8项和股票2项核对已知文件路径、旧归档及确切SHA；对趋势3项按原run/逻辑名称核查是否真实登记，不编造原件SHA；恢复成功即真实读回。原件确实不存在时继续明确缺失，相关新假设由已有精确历史进行人工核对，不能凭空制造旧合同。无新证据不反复全库扫描。

股票两项的具体旧run分别是`20260618_equity_market_neutral_iter10_research_retrospective`和`20260618_equity_market_neutral_iter11_research_retrospective`，逻辑名均为`artifact_paths/mechanism_cards`；旧SHA分别为`e9d2149ea89874908353871192a9efae5fdb8765732e22819d2d7d8b64156796`、`ab23c5d8ff463d812db44634b03adf0bc06941fdfc3360ab423b23a4e5769644`。本轮股票setup bundle `2515972b13c29ff717924b3a1dd24f31b7bde579948a90dc9b1ee97d9d6c26d2`内`artifacts/research-sessions/round6-emn/search-base.json`保留原错误。

**验收**：每个条目都有已恢复SHA或明确缺失/未登记原因，检索报告的selected/searched/missing数量一致。历史不可恢复不强制阻止所有研究，但不得作为创新证明。

## 3. 不扩大的范围与交付

不增加调度器、第二套数据库、通用基准框架或新的研究状态机。公共5候选/100%复盘结束门、真实Base四步检查、最终回执CAS归档沿用Round6，只给已明确要求额外矩阵的任务补齐结束检查；已通过验收的lane不机械重跑。

实施时先复用Round6已归档账户和失败，再解决精确未达项。报告区分工程验收、研究交付和策略替代资格；所有结果都必须能在移除临时worktree后从中央存储恢复。Round6最终收尾若发现其他实际缺口，只追加有原始证据和具体改动位置的项目。

## 4. Round7执行进展与逐项结论

实施基线`8d3e04a`。父任务负责公共结束检查、最终验证和文档整合；FIRE由一位子agent独占执行，另一位定点核对历史。沿用现有环境、现金账户、中央任务和NAS归档，不新建研究状态机。原FIRE任务继续，其Round6五候选仍属原轮；历史策略重放及基准建设不冒充新五候选研究。

| 项目 | 当前进展 | 实际结论 |
| --- | --- | --- |
| R7-1 国债基准 | 已请求确定理论期初买持或可执行分批口径 | 回复前保持原规则及60缺格，独立工作继续 |
| R7-2 历史Top10 | 68个冻结策略中49个完成合法筛选及复盘、19个缺原价；固定Top10的1560/1560格回测全部完成，零失败 | 排名仅限已完成的49个策略；名单未变，1560格全部复盘、NAS回读及独立总验收通过 |
| R7-3 整体结束检查 | 两个漏洞及原市场日历绑定已修复；最终86项受影响测试通过，真实NAS/MySQL任务验证缺项拒绝、补齐结案和目录撤走后恢复 | 真实FIRE实际核验1812/1872、已完成1812全部复盘、errors为空，正确保持整体未完成；5/5/5不能绕过60缺格 |
| R7-4 13条历史缺口 | 8/10条旧SHA原件恢复；趋势3个请求名称从未登记；AER104/105两份机制卡及原输入仍缺失 | 13项调查完成；130文件归档与父任务异目录回读通过，worktree已保全撤销；不能称13份全恢复 |

工程计时在本次入口阅读之后实际开始，前段未记录时间保持未知。FIRE中央当前active/waiting_data、无lease或待执行trial；不init、重置旧时钟或提前closeout。生产调度保持Round6冻结身份。

### 4.1 公共结束检查首轮开发

新增`continuity/reference_delivery.py`只读检查矩阵，`delivery.progress`和`session.close_session`共用；结果仍走已有task-delivery，不增加状态机。每格验证冻结账户地址、同资本/情景/完整日历、通过的原审计、全部规定账表哈希/结构、实际重算指标、人读经济解释和归档。旧Round6仅有cohort而没有完整矩阵时明确不通过，不能静默忽略。

两个新增测试场景使用真实fixture账户，涵盖5候选齐全但矩阵缺格/缺复盘的拒绝、补齐后结案且不重跑、伪造指标、账户重用凑格、日期/本金不符及缺NAS对象。连同既有候选结束门和输出测试共13项通过（40.54秒）。首次两项因试图使用计时器不支持的新事件失败，原XML保留；已改为沿用research_delivery并标记参考集，效率汇总排除该标记，避免参考账户凑机制数。尚不将此工程结果当成FIRE完整参考集已交付。

### 4.2 接续执行与独立审查

2026-09-20用户要求未完成就继续，沿用三个已有Round7 worktree接续责任范围，未创建新的研究轮次或重开计时。接续时实际核查没有遗留研究进程；FIRE仍只有一位lane写入者。上一个文档版本已按SHA `24be5cc562c159bff08e02232238e2c7901993ef0f5af889c4363add3d7af6ee`保全到NAS。

独立审查发现，首版检查虽然会检查新计划内部格子齐全，却还需要防止新计划缩小旧合同的26个cohort、6种情景和12个角色范围；此外，不同定义文件SHA不等于不同策略，必须与实际账户的冻结目标绑定。修复限于既有只读矩阵检查和对应反例，不增加第二套状态、通用目标解析器或新依赖。

FIRE筛选使用已冻结68个不同目标策略。截至本次接续，已有56项筛选结果，其中包含511270报价缺口和1次并发内存错误，不能将这些结果全部称为成功回测。保留失败，降低并发，仅补缺失和受影响路径；全部已回测账户均须完成经济复盘。最终排名、逐策略收益风险与26×6矩阵结果已补入4.4—4.7节。

### 4.3 历史恢复subagent的实际结论

历史子任务已完成13项定点调查，详见[逐项恢复报告](../reports/round7-history/README.md)及[归档回执](../reports/round7-history/receipt.json)。没有运行新策略回测或重算经济复盘，新增候选、回测和复盘均为0，不抵扣研究数量。

| 条目 | 最终结果 | 对后续研究的影响 |
| --- | --- | --- |
| AER102机制卡、AER102合同 | 2份原文件直接取回，旧SHA完全一致 | 可按原逻辑名称读取 |
| AER104合同 | 1份按已存JSON原值及原键序还原，旧SHA完全一致 | 恢复原合同证据，未改定义 |
| AER52、53及iter42_smoke机制卡 | 3份按可逆换行还原，旧SHA完全一致 | 保留原LF来源及转换证据 |
| 股票多空EMN10、11机制卡 | 2份按已存JSON原值及原CSV列序还原，旧SHA完全一致 | 恢复原复盘卡，未改历史收益或资格 |
| 趋势三条research_item_contracts.json请求 | MySQL及留存Git目录均无该名称；实际合同/假设在各自summary.json | 修正查询入口，不能把误请求解释成新颖性或制造同名合同 |
| AER104、105机制卡 | 2份原字节及所依赖的旧outcome输入均不可读 | 继续保留旧SHA和缺证边界；只有原备份可关闭缺口，新回测不能冒充旧原件 |

NAS归档包`34a7d616c9cb92dd254a7420763bbf3ce3ad02e5ebadf92a8737b7937911fca4`包含130文件。父任务在main从另一目录逐SHA复核全部文件，并通过旧逻辑名实读8份原件；将临时目录保全到`D:/quant-research-cleanup/20260920/round7/quant-research-r7-history`、撤销worktree登记后，再次同样回读通过。见[撤销前](../reports/research-efficiency-round7/receipts/history-before-retirement.json)、[目录映射](../reports/research-efficiency-round7/receipts/history-retirement.json)、[撤销后](../reports/research-efficiency-round7/receipts/history-after-retirement.json)。原分支保留，AER、趋势、股票正式头和事件未改变。

### 4.4 FIRE筛选口径与当前发现

共同筛选cohort为**2019-01-02—2025-12-31，1699个交易日，100万元独立空仓起账**；统一原价、100股整手、10bps基础费用/最低5元、T+1开盘、1%前序ADV20，不提款。按事先冻结的Calmar（年化收益除以最大回撤幅度）、Sharpe、实际费用依次排序。只有收益风险可重放的49个策略参与排名；19个策略的511270持仓原价在三处现有来源均有实际缺口，保留未完成状态，不猜价、不纳入排名。

此窗口每日Base年化收益10.52%、年化波动6.50%、最大回撤-5.99%；原国债买持基准为2.95%、2.03%、-4.89%。本窗口的国债入场已通过原容量门，沿用原账户；不代表另外60个国债缺格已解决。固定Top10的年化收益10.23%—10.73%，前两项回撤均-5.69%，其收益略低于Base，说明按收益与回撤共同排序并不等于选最高收益。

正式矩阵继续覆盖[Round6已冻结的26个cohort](research-efficiency-round6-requirements.md#7-round6实施与验收进展持续更新)：21个旧范围全部保留，另5个是延长全段到2026-09-18、2026年至今、近1/3/5年。每个cohort分别运行正常、费用加倍、T+2、提款、提款加费、提款延迟；提款口径为8万元初始储备、首年4万元、每年增长2%。旧年度切片在此为各自独立起账，不能和同一账户的年度收益切片混计。

筛选已完成，10策略各26×6的1560格正式回测也已全部完成；完整复盘、归档和独立总验收也已通过。下面登记筛选与复盘结果，完整矩阵见4.7节。

#### 全部49个已回测筛选策略的结果

下表全部使用上述2019—2025共同cohort；波动为年化，回撤为最大回撤，收益差单位为百分点；差值按未四舍五入的原始指标计算，因此可能与显示值相减略有差别。排名1—10是事先固定的Top10，其余39项保留已完成账户和经济复盘。每个名字链接到该策略的具体规则、收益来源、费用、坏阶段及资格结论。Base为10.52% / 6.50% / -5.99%，国债为2.95% / 2.03% / -4.89%。已执行筛选49/49复盘；19个来源失败未产生完整账户，不把它们记为完整回测。

| 排名/策略 | 年化收益 | 年化波动 | 最大回撤 | 相对Base年化差 | 本阶段结论 |
| --- | ---: | ---: | ---: | ---: | --- |
| 1. [已公告分红保护卖单](../reports/round7-fire/candidates/I12A5_c5_visible_dividend_order_protection/screen.md) | 10.38% | 6.68% | -5.69% | -0.14个百分点 | 入选固定Top10 |
| 2. [防守到期后双信号续期](../reports/round7-fire/candidates/I11C5_one_month_defense_expiry_dual_signal_renewal/screen.md) | 10.37% | 6.65% | -5.69% | -0.14个百分点 | 入选固定Top10 |
| 3. [小额交易合并与净额调仓](../reports/round7-fire/candidates/I12A2_c5_min_trade_band_netting/screen.md) | 10.38% | 6.65% | -5.70% | -0.14个百分点 | 入选固定Top10 |
| 4. [银行仓位按剩余趋势分配](../reports/round7-fire/candidates/I13C4_bank_sleeve_residual_trend_budget/screen.md) | 10.23% | 6.46% | -5.70% | -0.29个百分点 | 入选固定Top10 |
| 5. [银行目标分阶段调整](../reports/round7-fire/candidates/I12A3_c5_adv_participation_staged_execution/screen.md) | 10.56% | 6.61% | -5.89% | +0.05个百分点 | 入选固定Top10 |
| 6. [债券久期与回撤预算切换](../reports/round7-fire/candidates/I12B4_duration_drawdown_budget_router/screen.md) | 10.36% | 6.65% | -5.80% | -0.16个百分点 | 入选固定Top10 |
| 7. [融资与北向双压力续期](../reports/round7-fire/candidates/I12C2_margin_northbound_dual_pressure_renewal/screen.md) | 10.63% | 6.55% | -6.10% | +0.11个百分点 | 入选固定Top10 |
| 8. [提款顺序风险代理与再加仓](../reports/round7-fire/candidates/I13D5_sequence_risk_guardrail_re_risk_condition/screen.md) | 10.73% | 6.68% | -6.16% | +0.21个百分点 | 入选固定Top10 |
| 9. [融资与北向压力到期预算](../reports/round7-fire/candidates/I13C2_margin_northbound_dual_pressure_expiry_budget/screen.md) | 10.62% | 6.55% | -6.14% | +0.11个百分点 | 入选固定Top10 |
| 10. [按现金闲置代价部署缓冲金](../reports/round7-fire/candidates/I13D2_cash_buffer_opportunity_cost_deployment/screen.md) | 10.62% | 6.55% | -6.20% | +0.10个百分点 | 入选固定Top10 |
| 11. [银行与债券共跌时的黄金防守](../reports/round7-fire/candidates/I10P4_gold_joint_stress_short_guard/screen.md) | 10.59% | 6.57% | -6.19% | +0.08个百分点 | 已复盘，未入选Top10 |
| 12. [北向负面状态及时到期](../reports/round7-fire/candidates/I11C3_northbound_negative_state_expiry/screen.md) | 10.47% | 6.55% | -6.14% | -0.05个百分点 | 已复盘，未入选Top10 |
| 13. [宏观融资压力下限制银行仓位](../reports/round7-fire/candidates/I13C1_macro_funding_stress_drawdown_cap/screen.md) | 10.51% | 6.47% | -6.19% | -0.01个百分点 | 已复盘，未入选Top10 |
| 14. [有收益余量才降低波动](../reports/round7-fire/candidates/I10P5_return_floor_vol_target/screen.md) | 10.48% | 6.47% | -6.17% | -0.04个百分点 | 已复盘，未入选Top10 |
| 15. [银行中度回撤后确认恢复再加仓](../reports/round7-fire/candidates/I10P2_bank_drawdown_recovery_budget/screen.md) | 10.47% | 6.61% | -6.18% | -0.04个百分点 | 已复盘，未入选Top10 |
| 16. [曲线与久期回撤控制债券风险](../reports/round7-fire/candidates/I13B3_yield_curve_duration_drawdown_state/screen.md) | 10.53% | 6.55% | -6.26% | +0.01个百分点 | 已复盘，未入选Top10 |
| 17. [融资压力消退后分步恢复仓位](../reports/round7-fire/candidates/I11C2_margin_pressure_decay_release_ladder/screen.md) | 10.38% | 6.57% | -6.20% | -0.14个百分点 | 已复盘，未入选Top10 |
| 18. [银行收益不足以补偿风险时转票息](../reports/round7-fire/candidates/I11A5_cash_bond_carry_vol_budget_exchange/screen.md) | 10.47% | 6.43% | -6.28% | -0.05个百分点 | 已复盘，未入选Top10 |
| 19. [低估值高股息时增加新资金预算](../reports/round7-fire/candidates/I13D3_monthly_contribution_valuation_accelerator/screen.md) | 11.37% | 7.16% | -6.86% | +0.85个百分点 | 已复盘，未入选Top10 |
| 20. [四资产边际收益风险调仓](../reports/round7-fire/candidates/I10P1_four_asset_marginal_sharpe_band/screen.md) | 9.55% | 6.08% | -5.81% | -0.97个百分点 | 已复盘，未入选Top10 |
| 21. [用已公告待到账分红桥接现金](../reports/round7-fire/candidates/I11A3_bank_dividend_pending_cash_bridge/screen.md) | 10.76% | 6.68% | -6.61% | +0.24个百分点 | 已复盘，未入选Top10 |
| 22. [公开银行信息冲击后小幅防守](../reports/round7-fire/candidates/I13C5_post_published_bank_fact_shock_state/screen.md) | 10.37% | 6.48% | -6.40% | -0.15个百分点 | 已复盘，未入选Top10 |
| 23. [除息后价格恢复即解除禁入](../reports/round7-fire/candidates/I11C1_exdiv_veto_rebound_release/screen.md) | 10.02% | 6.61% | -6.24% | -0.49个百分点 | 已复盘，未入选Top10 |
| 24. [正动量低相关恒生ETF仓位](../reports/round7-fire/candidates/I15E4_hangseng_low_corr_growth_sleeve/screen.md) | 10.40% | 6.53% | -6.48% | -0.12个百分点 | 已复盘，未入选Top10 |
| 25. [上涨广度确认后允许银行加仓](../reports/round7-fire/candidates/I10C1_bank_breadth_add_permission/screen.md) | 10.81% | 6.89% | -6.74% | +0.29个百分点 | 已复盘，未入选Top10 |
| 26. [大跌后用上涨广度确认重新入场](../reports/round7-fire/candidates/I14D2_drawdown_reentry_breadth_confirmation/screen.md) | 10.78% | 6.85% | -6.73% | +0.26个百分点 | 已复盘，未入选Top10 |
| 27. [分散失效时降低银行预算](../reports/round7-fire/candidates/I13C3_cross_asset_vol_corr_state/screen.md) | 10.50% | 6.53% | -6.56% | -0.02个百分点 | 已复盘，未入选Top10 |
| 28. [按税后收入与风险比配置](../reports/round7-fire/candidates/I13D4_income_risk_contribution_allocator/screen.md) | 10.83% | 6.69% | -6.77% | +0.32个百分点 | 已复盘，未入选Top10 |
| 29. [削减股息风险后的股息估值评分](../reports/round7-fire/candidates/I9C3_dividend_stability_posterior_shrinkage/screen.md) | 10.40% | 6.80% | -6.57% | -0.11个百分点 | 已复盘，未入选Top10 |
| 30. [PMI订单与库存恢复时增配银行](../reports/round7-fire/candidates/BFI33A5_pmi_inventory_cycle_wf_attack/screen.md) | 10.27% | 6.72% | -6.56% | -0.25个百分点 | 已复盘，未入选Top10 |
| 31. [股息与持续支付能力双重筛选](../reports/round7-fire/candidates/I14B3_dividend_yield_sustainability_double_gate/screen.md) | 10.29% | 6.53% | -6.68% | -0.23个百分点 | 已复盘，未入选Top10 |
| 32. [财报前谨慎买入与公布后放行](../reports/round7-fire/candidates/I11C4_report_calendar_post_release/screen.md) | 9.90% | 6.49% | -6.43% | -0.62个百分点 | 已复盘，未入选Top10 |
| 33. [按FIRE收入缺口分配风险](../reports/round7-fire/candidates/I13D1_required_return_gap_risk_budget_router/screen.md) | 9.72% | 5.95% | -6.32% | -0.80个百分点 | 已复盘，未入选Top10 |
| 34. [用证券ETF分担个股压力](../reports/round7-fire/candidates/I15E2_bank_etf_capacity_valve/screen.md) | 10.46% | 6.52% | -6.83% | -0.06个百分点 | 已复盘，未入选Top10 |
| 35. [只缩放主动仓位的波动控制](../reports/round7-fire/candidates/I14D4_active_overlay_vol_target/screen.md) | 10.30% | 6.47% | -6.76% | -0.21个百分点 | 已复盘，未入选Top10 |
| 36. [财报信息确认质量配置](../reports/round7-fire/candidates/I14B5_report_revision_quality_confirmation/screen.md) | 9.99% | 6.50% | -6.67% | -0.53个百分点 | 已复盘，未入选Top10 |
| 37. [质量估值组合挑选银行](../reports/round7-fire/candidates/I14B1_pit_quality_valuation_bank_allocator/screen.md) | 10.20% | 6.56% | -6.83% | -0.32个百分点 | 已复盘，未入选Top10 |
| 38. [边际夏普与融资压力决定银行比例](../reports/round7-fire/candidates/I9A2_a1_a5_margin_marginal_sharpe_budget/screen.md) | 10.28% | 6.47% | -6.97% | -0.24个百分点 | 已复盘，未入选Top10 |
| 39. [股息估值质量动量联合评分](../reports/round7-fire/candidates/I9C1_quality_value_dividend_barbell/screen.md) | 10.04% | 6.76% | -6.90% | -0.48个百分点 | 已复盘，未入选Top10 |
| 40. [盈利修正只用于剔除弱银行](../reports/round7-fire/candidates/I9C4_report_revision_as_veto_not_alpha/screen.md) | 9.97% | 6.57% | -7.08% | -0.54个百分点 | 已复盘，未入选Top10 |
| 41. [信用扩张与PMI确认后增配银行](../reports/round7-fire/candidates/BFI33A4_credit_impulse_wf_attack/screen.md) | 9.80% | 7.05% | -7.65% | -0.71个百分点 | 已复盘，未入选Top10 |
| 42. [中证500期指压力释放后增配银行](../reports/round7-fire/candidates/BFI34A2_ic_equity_risk_appetite_attack/screen.md) | 8.97% | 6.73% | -9.17% | -1.55个百分点 | 已复盘，未入选Top10 |
| 43. [沪深300及上证50期指压力释放](../reports/round7-fire/candidates/BFI34A1_if_ih_hedge_pressure_release_attack/screen.md) | 8.17% | 6.93% | -10.98% | -2.35个百分点 | 已复盘，未入选Top10 |
| 44. [国债曲线陡峭化与短端宽松](../reports/round7-fire/candidates/BFI33A1_curve_steepening_wf_attack/screen.md) | 7.39% | 6.68% | -9.99% | -3.13个百分点 | 已复盘，未入选Top10 |
| 45. [回购融资与成交压力恢复](../reports/round7-fire/candidates/BFI33A3_repo_stress_release_wf_attack/screen.md) | 6.78% | 6.63% | -12.74% | -3.74个百分点 | 已复盘，未入选Top10 |
| 46. [ETF期权恐慌缓和后重新入场](../reports/round7-fire/candidates/BFI34A3_etf_option_put_call_reentry_attack/screen.md) | 6.59% | 6.65% | -12.74% | -3.92个百分点 | 已复盘，未入选Top10 |
| 47. [Shibor期限利差显示流动性缓和](../reports/round7-fire/candidates/BFI33A2_shibor_liquidity_wf_attack/screen.md) | 5.48% | 6.64% | -13.91% | -5.03个百分点 | 已复盘，未入选Top10 |
| 48. [市场跌停压力缓和后增配银行](../reports/round7-fire/candidates/BFI34A4_limit_down_pressure_release_attack/screen.md) | 5.95% | 6.75% | -16.48% | -4.57个百分点 | 已复盘，未入选Top10 |
| 49. [龙虎榜净买吸收后增配银行](../reports/round7-fire/candidates/BFI34A5_top_list_net_buy_absorption_attack/screen.md) | 4.61% | 6.75% | -15.39% | -5.91个百分点 | 已复盘，未入选Top10 |

筛选复盘整改已完成：49项均补具体中文规则，弱结果同样分析。例如“龙虎榜净买吸收后增配银行”账户总成本38.84万元，较Base多35.53万元、成交多4370笔，年化落后5.91个百分点、回撤幅度多9.40个百分点；实际高换手和费用拖累明确保留，不声称已单独识别因果。“银行目标分阶段调整”按原代码解释为银行内部个股配置先截在旧值±5个百分点再归一化、资产类别目标每次调整目标差的一半；这不保证最终账户每只股票的权重变化都不超过5个百分点，避免旧名称中的ADV字样误导。首版笼统报告已先归档，修订没有重跑账户。

#### 19个未完成筛选的策略

筛选完整回测率为49/68（72.1%），已有完整回测的经济复盘率为49/49（100%）。以下19项在共同筛选cohort发生511270持仓估值缺口，未形成完整可比账户，收益、波动、回撤及相对Base差均未计算，不填零，也不计入Top10。它们是来源受阻的筛选项；正式10个策略的26×6交付仍须全部完成。

| 策略身份 | 首次阻塞日期 | 结果 |
| --- | --- | --- |
| [I10P3_cash_bond_coupon_rate_router](../reports/round7-fire/candidates/I10P3_cash_bond_coupon_rate_router/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I11A1_bond_sleeve_coupon_duration_rotation](../reports/round7-fire/candidates/I11A1_bond_sleeve_coupon_duration_rotation/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I11A2_cash_floor_opportunity_cost_router](../reports/round7-fire/candidates/I11A2_cash_floor_opportunity_cost_router/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I11A4_bond_etf_distribution_quality_filter](../reports/round7-fire/candidates/I11A4_bond_etf_distribution_quality_filter/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I12B1_c5_plus_a4_bond_distribution_quality_combo](../reports/round7-fire/candidates/I12B1_c5_plus_a4_bond_distribution_quality_combo/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I12B2_c5_plus_i10p3_cash_bond_coupon_rate_router](../reports/round7-fire/candidates/I12B2_c5_plus_i10p3_cash_bond_coupon_rate_router/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I12B3_coupon_pay_date_after_tax_total_return](../reports/round7-fire/candidates/I12B3_coupon_pay_date_after_tax_total_return/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I13A2_b2_adv_cap_staged_execution](../reports/round7-fire/candidates/I13A2_b2_adv_cap_staged_execution/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I13A5_b2_bank_nonbank_cross_netting](../reports/round7-fire/candidates/I13A5_b2_bank_nonbank_cross_netting/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I13B1_pure_cash_bond_coupon_rate_router](../reports/round7-fire/candidates/I13B1_pure_cash_bond_coupon_rate_router/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I13B2_bond_distribution_quality_allocator](../reports/round7-fire/candidates/I13B2_bond_distribution_quality_allocator/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I13B5_nonbank_carry_risk_parity](../reports/round7-fire/candidates/I13B5_nonbank_carry_risk_parity/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I14A1_adv_spillover_true_order_net_return](../reports/round7-fire/candidates/I14A1_adv_spillover_true_order_net_return/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I14A2_order_half_life_residual_decay](../reports/round7-fire/candidates/I14A2_order_half_life_residual_decay/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I14A3_edge_per_cost_fill_priority](../reports/round7-fire/candidates/I14A3_edge_per_cost_fill_priority/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I14C4_pay_date_after_tax_reserve](../reports/round7-fire/candidates/I14C4_pay_date_after_tax_reserve/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I9A1_b1_b3_cashflow_router_combo](../reports/round7-fire/candidates/I9A1_b1_b3_cashflow_router_combo/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I9A4_coupon_sleeve_bad_state_allocator](../reports/round7-fire/candidates/I9A4_coupon_sleeve_bad_state_allocator/screen.md) | 2020-01-07 | 511270缺原价，完整回测/经济复盘均0 |
| [I9A5_low_turnover_composite_band](../reports/round7-fire/candidates/I9A5_low_turnover_composite_band/screen.md) | 2019-11-07 | 511270缺原价，完整回测/经济复盘均0 |

### 4.5 公共流程独立实机验收与最终工程测试

公共结束检查和skill对所有注册lane生效；明确要求额外参考集时才增加该交付检查，普通研究继续执行5个不同候选及全部经济复盘要求。FIRE的100万元、Top10和国债是本轮特定任务范围，不被套给其他lane。

最终集成的10个相关测试文件共**86项通过，130.39秒**，覆盖公共session、候选/重试/AER交付、campaign、整体参考门和效率统计。代码与XML指纹存于`artifacts/research-efficiency-round7/engineering/final-test-context.json`，首次失败与修复后的XML都保留。subagent先前15项与后续4项复验包含在相关范围内，不累加成不同测试数量；未改变的领域引擎复用Round6验证，FIRE包装器另由真实代表账户及完整原生回测验证。

[独立QA报告](../reports/round7-qa/README.md)记录真实NAS/MySQL隔离fixture：5/5/5时缺参考格或缺复盘，实际closeout均被拒；补齐2格后成功，数量仍为5。30份账户目录实际对应18个不同身份，两个参考格复用已有账户。整个fixture原目录撤走后在全新目录恢复，整体检查仍通过、重复closeout幂等、原账户manifest未变。父任务又从main读取577个归档文件及MySQL原session，复核5/5/5和参考2/2成功，见[main回读回执](../reports/research-efficiency-round7/receipts/qa-main-readback.json)。

下面是该QA subagent的**合成行情工程账户**，用于验证流程，不能计入真实lane研究。cohort为2024-01-02—2024-02-12的30个合成工作日，5万元空仓起账，5bps基础费用；每候选有正常、4倍费用和延迟到第2日的完整同Base比较，全部经济复盘。Base年化收益5.1342%、波动7.5373%、最大回撤-1.3832%；短窗年化只作算术核对。

| 工程候选 | 年化收益 | 相对Base年化差 | 年化波动 | 最大回撤 | 复盘结论 |
| --- | ---: | ---: | ---: | ---: | --- |
| T0 / ASSET0 | 17.7172% | +12.5830个百分点 | 1.5465% | -0.1034% | 人为价格斜率；账户/报告绑定通过，无市场机制结论 |
| T1 / ASSET1 | 19.6403% | +14.5061个百分点 | 1.5540% | -0.0897% | 同上，完整三情景比较和复盘 |
| T2 / ASSET2 | 21.5910% | +16.4568个百分点 | 1.5619% | -0.0761% | 同上，完整三情景比较和复盘 |
| T3 / ASSET3 | 23.5697% | +18.4355个百分点 | 1.5702% | -0.0626% | 同上，完整三情景比较和复盘 |
| T4 / ASSET4 | 25.5767% | +20.4425个百分点 | 1.5790% | -0.0491% | 同上，完整三情景比较和复盘 |

独立QA还在真实FIRE只读验证了5/5/5不能绕过1872格参考集，并用删去一个真实交易日的错误日历实证拒绝。正式矩阵现已按同一规则完成真实账户核查，见4.8节；上述合成账户仍仅代表工程验证。

### 4.6 经济解释验收发现及本轮整改

独立逐项结论见[筛选经济验收报告](../reports/round7-qa/fire-screen-audit.md)及[小型补充归档](../reports/round7-qa/fire-screen-audit-archive.json)：补充包仅12文件，复用并核实928个现有CAS对象，没有复制全量账户或新增回测。旧QA归档保留原字节。

独立QA从49个实际保存账户重算收益、风险、Calmar和成本，排序与冻结榜单一致；19个原价缺口未混入排序，10个目标身份不同且排除每日Base。持仓贡献总额与账户净收益一致，已成交订单均满足1% ADV20，形成日期早于成交日期。另逐项核对252个旧Base/国债账户的ID、manifest SHA、交易日历和指标，均与Round6原件一致。数值核查通过后继续检查原代码，发现下面的解释问题，并在本轮修正。

| 对象 | 原解释的问题 | 按实际代码/账表修正 |
| --- | --- | --- |
| I12A5 分红保护卖单 | 擅自加了“尚未除息”条件，容易理解为实际股票不卖 | 条件是正分红已公告、尚未付款等；恢复银行内部相对目标再归一化，资产组仍会变化，没有未除息门槛 |
| I12A2 小额交易合并 | 将门槛解释成每资产2个百分点 | 状态不变时检查全资产目标变化绝对值合计小于4个百分点；银行内部另有3个百分点门槛，再归一化 |
| I12A3 分阶段调整 | 从ADV名称推断公式，或将内部截断当成最终账户权重上限 | 银行内部变化先截断±5个百分点再归一化；资产类别目标走一半，实际成交另受1%容量限制 |
| I13C4 剩余趋势 | 把残差参照对象称为每日Base | 实际用15%现金/25%债券/20%黄金/40%银行的固定代理组合估计，不是每日部署Base |
| I13D5 顺序风险代理 | 把市场压力代理解释成家庭真实现金不足 | 使用银行63日收益和融资压力；符合恢复条件加3个百分点，未读取家庭现金缓冲 |
| I13D2 缓冲金部署 | 混同目标现金底线与提款储备 | 配方目标现金底线15%，实际提款账户准备8%，用途不同 |
| I12A2 节费假设 | 仅看名字和成交笔数就断言节约费用 | 与直接父策略C5比，总成本实际多14.25元：交易费多28.99元、追税少14.74元；不把节费预期写成已证实效果 |
| 成本构成 | 将daily.cost_cny全称为交易费 | 按账表拆交易费和股息追税。例如Base总成本33,143.61元=交易费24,885.28元+追税8,258.33元；I12A2总成本53,704.50元=38,878.20元+14,826.30元 |

修订保留旧报告和旧六项JSON，追加更正映射；原公式、目标、排名及账户不变，不为文案修订重复回测。人读正式报告收敛为每策略一次机制/经济结论、26个cohort说明和156格完整指标表；逐格六项解释仍存在机器复盘，不删除明细。

为了让整改对所有lane有效，公共`.agents/skills/continuous-lane-research/SKILL.md`在已有经济复盘步骤增加一句内容核对要求：负责研究的agent按冻结代码与实际目标核对机制，区分成本组成，增量改动核对直接父策略，不把字段齐全或收益差当因果证明。原skill版本已按SHA `8c8ac31a5e782e571ae61ad455f1525c36feda93b17d576e17fa61fcfa68e785`保全。只补已有流程中的自查，不新增表单、自动语义评分器或强制第二agent。

### 4.7 Top10完整矩阵与经济复盘结果

固定的10个历史策略各完成26个cohort×6情景，共**1560/1560完整比较、1560/1560经济复盘**，名单全程未换；回放实际耗时3628.39秒。10个共同筛选账户按相同身份复用，新增矩阵计算1550个。49个筛选账户加1560个矩阵格共1609条引用，去重为1599个账户身份；这些历史参考不增加原任务5个新候选的计数。

全部cohort采用100万元独立空仓起账，正常费用10bps、压力费用20bps，延迟情景T+2，其余T+1，真实整手与1%此前ADV20容量不变。原21种范围全部保留，新增5种范围；共同筛选窗的10项结果已在4.4节列出。下面补上延长全窗和2026年至今，并列出跨26个正常情景的现象。具体日期、逐格费用/延迟/提款结果及六项复盘见[完整汇总](../reports/round7-fire/matrix-summary.md)和每个策略的matrix.md。全部复盘、NAS异目录回读及独立总验收已通过；父任务main接回和撤销后完整回读也已通过。

差值单位为百分点；极小的负差保留三位小数，避免四舍五入显示为负零。

#### 2019年至最新数据：2019-01-02—2026-09-18 / 1873交易日

| 策略 | 年化收益 | 年化波动 | 最大回撤 | Sharpe | Δ每日Base | Δ国债 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 每日Base | 10.06% | 6.82% | -5.99% | 1.439 | +0.00 | +7.14 |
| 国债买持 | 2.92% | 1.94% | -4.89% | 1.493 | -7.14 | +0.00 |
| [已公告分红保护卖单](../reports/round7-fire/candidates/I12A5_c5_visible_dividend_order_protection/matrix.md) | 10.06% | 6.97% | -5.69% | 1.410 | -0.003 | +7.14 |
| [防守到期后双信号续期](../reports/round7-fire/candidates/I11C5_one_month_defense_expiry_dual_signal_renewal/matrix.md) | 10.05% | 6.95% | -5.69% | 1.414 | -0.01 | +7.13 |
| [小额交易合并与净额调仓](../reports/round7-fire/candidates/I12A2_c5_min_trade_band_netting/matrix.md) | 10.05% | 6.95% | -5.70% | 1.414 | -0.01 | +7.13 |
| [银行仓位按剩余趋势分配](../reports/round7-fire/candidates/I13C4_bank_sleeve_residual_trend_budget/matrix.md) | 9.71% | 6.83% | -6.06% | 1.391 | -0.35 | +6.79 |
| [银行目标分阶段调整](../reports/round7-fire/candidates/I12A3_c5_adv_participation_staged_execution/matrix.md) | 10.06% | 6.91% | -5.89% | 1.422 | -0.001 | +7.14 |
| [债券久期与回撤预算切换](../reports/round7-fire/candidates/I12B4_duration_drawdown_budget_router/matrix.md) | 10.04% | 6.94% | -5.80% | 1.412 | -0.03 | +7.11 |
| [融资与北向双压力续期](../reports/round7-fire/candidates/I12C2_margin_northbound_dual_pressure_renewal/matrix.md) | 10.15% | 6.88% | -6.10% | 1.440 | +0.09 | +7.23 |
| [提款顺序风险代理与再加仓](../reports/round7-fire/candidates/I13D5_sequence_risk_guardrail_re_risk_condition/matrix.md) | 10.20% | 7.02% | -6.16% | 1.419 | +0.13 | +7.27 |
| [融资与北向压力到期预算](../reports/round7-fire/candidates/I13C2_margin_northbound_dual_pressure_expiry_budget/matrix.md) | 10.14% | 6.88% | -6.14% | 1.439 | +0.08 | +7.22 |
| [按现金闲置代价部署缓冲金](../reports/round7-fire/candidates/I13D2_cash_buffer_opportunity_cost_deployment/matrix.md) | 10.14% | 6.88% | -6.20% | 1.438 | +0.08 | +7.22 |

#### 2026年至最新数据：2026-01-05—2026-09-18 / 174交易日

| 策略 | 年化收益 | 年化波动 | 最大回撤 | Sharpe | Δ每日Base | Δ国债 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 每日Base | 5.24% | 9.44% | -5.86% | 0.588 | +0.00 | +2.72 |
| 国债买持 | 2.53% | 0.72% | -0.32% | 3.446 | -2.72 | +0.00 |
| [已公告分红保护卖单](../reports/round7-fire/candidates/I12A5_c5_visible_dividend_order_protection/matrix.md) | 6.57% | 9.37% | -5.30% | 0.726 | +1.33 | +4.04 |
| [防守到期后双信号续期](../reports/round7-fire/candidates/I11C5_one_month_defense_expiry_dual_signal_renewal/matrix.md) | 6.57% | 9.37% | -5.30% | 0.726 | +1.33 | +4.04 |
| [小额交易合并与净额调仓](../reports/round7-fire/candidates/I12A2_c5_min_trade_band_netting/matrix.md) | 6.56% | 9.37% | -5.30% | 0.725 | +1.31 | +4.03 |
| [银行仓位按剩余趋势分配](../reports/round7-fire/candidates/I13C4_bank_sleeve_residual_trend_budget/matrix.md) | 4.26% | 9.73% | -6.07% | 0.477 | -0.98 | +1.73 |
| [银行目标分阶段调整](../reports/round7-fire/candidates/I12A3_c5_adv_participation_staged_execution/matrix.md) | 4.88% | 9.38% | -5.57% | 0.555 | -0.37 | +2.35 |
| [债券久期与回撤预算切换](../reports/round7-fire/candidates/I12B4_duration_drawdown_budget_router/matrix.md) | 6.56% | 9.37% | -5.30% | 0.725 | +1.32 | +4.04 |
| [融资与北向双压力续期](../reports/round7-fire/candidates/I12C2_margin_northbound_dual_pressure_renewal/matrix.md) | 5.03% | 9.51% | -5.78% | 0.564 | -0.21 | +2.51 |
| [提款顺序风险代理与再加仓](../reports/round7-fire/candidates/I13D5_sequence_risk_guardrail_re_risk_condition/matrix.md) | 4.70% | 9.73% | -5.94% | 0.521 | -0.54 | +2.17 |
| [融资与北向压力到期预算](../reports/round7-fire/candidates/I13C2_margin_northbound_dual_pressure_expiry_budget/matrix.md) | 5.03% | 9.51% | -5.78% | 0.564 | -0.21 | +2.51 |
| [按现金闲置代价部署缓冲金](../reports/round7-fire/candidates/I13D2_cash_buffer_opportunity_cost_deployment/matrix.md) | 5.03% | 9.51% | -5.78% | 0.564 | -0.21 | +2.51 |

#### 各策略跨范围现象

以下计数只是26个已重叠cohort的描述；没有计算独立命中率或新的统计功效。

| 策略 | 正常收益高于Base的cohort | 正常回撤不大于Base的cohort | 最多未满足提款 |
| --- | ---: | ---: | ---: |
| 已公告分红保护卖单 | 14/26 | 17/26 | 0.00元 |
| 防守到期后双信号续期 | 12/26 | 17/26 | 0.00元 |
| 小额交易合并与净额调仓 | 14/26 | 17/26 | 0.00元 |
| 银行仓位按剩余趋势分配 | 5/26 | 17/26 | 0.00元 |
| 银行目标分阶段调整 | 16/26 | 18/26 | 0.00元 |
| 债券久期与回撤预算切换 | 10/26 | 17/26 | 0.00元 |
| 融资与北向双压力续期 | 18/26 | 6/26 | 0.00元 |
| 提款顺序风险代理与再加仓 | 17/26 | 2/26 | 0.00元 |
| 融资与北向压力到期预算 | 19/26 | 6/26 | 0.00元 |
| 按现金闲置代价部署缓冲金 | 17/26 | 6/26 | 0.00元 |


经济结论：分红保护、短期防守及小额净额调整在部分窗口降低回撤，但长期收益并未明显超过每日Base；净额调仓相对直接父策略也没有实现节费。顺序风险代理的延长窗收益最高，但回撤更大、仅2/26个正常窗口的回撤不大于Base，不能只凭最高收益推荐替代。银行剩余趋势延长窗年化落后0.35个百分点，在2026短窗也落后；正式矩阵未因这些结果换人。全部提款格的未满足提款为0，这只支持所测提款路径，不代表任意退休支出保证。

这些重叠历史窗口使用当前保留版本的输入，只形成描述性对照；没有新增独立样本外、统计功效或未来确认资格，正式替代数仍为0。旧Base156格、国债96格与本次1560格合计1812/1872，剩余60格国债口径待用户选定，原FIRE任务仍active。

### 4.8 最终独立验收、归档与接回

[最终独立验收报告](../reports/round7-qa/fire-matrix-audit.md)逐一核对1560个账户的收益风险、同cohort Base差、交易费与股息追税、持仓损益归因、年度切片及现金提款字段，全部一致；公共完整门实际完成1812、已复盘1812、校验错误0，原60个国债缺格完整保留。报告及脚本由[独立补充归档](../reports/round7-qa/fire-matrix-audit-archive.json)保存，仅新增4文件，另复核13199个现有CAS对象；此前两个QA归档保持原字节。

[FIRE最终归档](../reports/round7-fire/receipts/final-archive.json)在NAS保存18291个原件文件和97个报告文件，实际从异目录载入49筛选及1560矩阵账户引用、去重1599身份，全表哈希和结构通过。全部产物按`reports/round7-fire/candidates/<strategy_id>/`组织；大账户、逐格机器复盘和原始材料保存在artifacts/NAS。MySQL保留原任务和可检索条目，没有创建第二套权威账本。

父任务已从main按真实中央记录核对1812/1872及全部已完成复盘，并只读准备原研究Base：100万元、969交易日、12855目标行；见[撤销前回读](../reports/research-efficiency-round7/receipts/fire-before-retirement.json)。原研究Base与长期参考矩阵分别保留各自已冻结的输入，未为了统一目录而改账户。原任务ID、开始时间和主时钟未变。

归档、异目录回读及main准备通过后，本轮三个worktree均已撤销登记；目录保全到`D:/quant-research-cleanup/20260920/round7/`，分支保留。历史目录的撤销后核查见4.3；[FIRE/QA目录映射](../reports/research-efficiency-round7/receipts/fire-qa-retirement.json)记录另外两个目录。QA撤销后再次核对593个归档文件及原工程fixture，5/5/5和参考2/2仍通过，见[QA撤销后回读](../reports/research-efficiency-round7/receipts/qa-after-retirement.json)。[FIRE撤销后完整回读](../reports/research-efficiency-round7/receipts/fire-after-retirement.json)也通过：1812个参考账户及1812份复盘可读，只有原国债60缺格，无校验错误；原Base仍可准备，主时钟和经济状态未变。第三轮既有依赖worktree保留。

迁移时发现原路径和新路径同时加入计时索引会重复累计耗时；已在保全原链接文件的基础上，仅对main可写投影映射与去重。12份worker日志迁移后合计15个有效链接，无缺失，主时钟SHA不变，见[计时映射回执](../reports/research-efficiency-round7/receipts/fire-log-mapping.json)。原并发中断遗留阶段的实际结束时刻未知，继续保留未知，不补造时长；未改变公共计时器。

### 4.9 剩余条件与本轮结论

R7-2历史Top10、R7-3整体结束检查、R7-4历史缺口调查已完成。历史两份AER机制卡原件仍不可恢复，这是R7-4已明确记录的证据边界，不声称13份都找回。

**Round7整体仍未完成：R7-1需要用户选择国债基准口径。**若选择理论期初买持，只对该机会成本基准取消成交容量限制，保留原价、整手、费用和分红；若选择可执行买持，则保留1%容量、按预登记规则分批建仓。选定后明确修订基准合同及身份，完成全部26×6计算和复盘，旧96个结果与60个失败仍保存，不能将旧96个直接改称新口径结果。只实现选定的一套，实际策略容量不放宽；原任务继续，已经有效的Base和Top10不重跑。

其余验收未发现必须追加开发的未达项。生产策略、调度和真实账户均未改变，正式替代为0；本轮没有新增Round8文档。

父任务合并材料、工程测试、最终状态和收尾计时统一归档，回执入口为[最终归档回执](../reports/research-efficiency-round7/receipts/final-archive.json)。

## 5. 用户选定理论期初全买后的完成尾部

本节为第4节“等待选择”检查点的后续。用户已明确选择，旧检查点、96个旧国债成功账户和60个失败记录原样保留。

### 5.1 范围、代码与进展

- 沿用原任务和计时，未新开FIRE研究或重算五候选。新身份 `511010_theoretical_initial_buy_hold_v1`，全部26周期×6场景先冻结，再计算。每日Base156和Top10的1560格从旧计划逐字继承身份，不以改动后的代码重新推算旧ID。
- `markets/cash_account.py`、`core/source_audit.py`增加显式理论国债口径，默认仍1% ADV20；理论口径拒绝其他证券，保留真实价格、成交额字段、整手、费用、分红、可售时点和现金账。`lanes/treasury_reference.py`仅实现选定的国债政策，包括缓存回读时的同口径审计。
- `continuity/reference_delivery.py`对声明容量口径的参考，要求实际账户策略、定义SHA、容量口径和审计明确匹配，阻止把旧账户改名冒充新口径。
- 一次性续办脚本在 `tools/research/round7-treasury/`；报告在 `reports/round7-treasury/`，大账户和计划在 `artifacts/round7-treasury/`及NAS，继续使用既有task-delivery/closeout，不增加账本。
- 第一批相关测试19项通过，覆盖隔离的理论容量、默认行为、旧账户改名拒绝和公共参考结束检查。独立subagent正在自己的worktree验收，结束前补正式测试、回测、经济复盘及归档回执。

普通场景以100万元首日买入扣费后可买的最大整手，余款及现金分红保留；提款场景保留8万元储备、其余首日买入，首年提4万元并每年增长2%。这两个情景明确区分，后者不声称全部本金入市。T+2保留原信息时点规则，静态买持仍在首日执行，不是延后一天入市。

### 5.2 新国债156格的回测与经济复盘

全部156账户已经完成，156/156经济复盘。普通场景只有首日一次买入，分红留现金；提款场景后续只因支出和补储备卖出。各场景均无未满足提款。国债价格有涨跌，理论参考不等于保本或保证利率。

下面列出全部26个独立起账cohort的普通情景。包括原5万元研究的所有21个时间范围（12个原独立范围、9个原年度/开发/验证切片改为独立百万账户），以及5个新增窗口。窗口重叠，不能把26个当作独立统计样本。6情景完整表、费用、提款和同条件差值见[国债逐账户复盘](../reports/round7-treasury/candidates/511010_theoretical_initial_buy_hold_v1/theoretical-comparison.md)。

| Cohort起止 | 交易日 | 国债年化收益 | 波动 | 最大回撤 | 相对每日Base年化差 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2019-01-02—2019-12-31 | 244 | 2.77% | 1.66% | -1.09% | -6.79pp |
| 2019-01-02—2022-12-30 | 972 | 2.63% | 2.35% | -4.89% | -0.75pp |
| 2019-01-02—2023-12-29 | 1214 | 2.79% | 2.18% | -4.89% | -2.64pp |
| 2019-01-02—2025-12-31 | 1699 | 2.95% | 2.03% | -4.89% | -7.56pp |
| 2019-04-01—2024-03-29 | 1214 | 2.99% | 2.17% | -4.90% | -3.49pp |
| 2019-07-01—2024-06-28 | 1213 | 3.28% | 2.16% | -4.90% | -3.42pp |
| 2019-10-08—2024-09-30 | 1212 | 3.18% | 2.18% | -4.90% | -4.66pp |
| 2020-01-02—2020-12-31 | 243 | 1.37% | 3.62% | -4.89% | +2.37pp |
| 2020-01-02—2024-12-31 | 1212 | 3.47% | 2.19% | -4.89% | -5.41pp |
| 2020-03-02—2025-12-31 | 1419 | 2.72% | 1.91% | -4.87% | -8.47pp |
| 2020-04-01—2025-03-31 | 1211 | 2.68% | 1.96% | -4.92% | -7.74pp |
| 2020-07-01—2025-06-30 | 1212 | 3.07% | 1.75% | -1.84% | -7.90pp |
| 2020-10-09—2025-09-30 | 1212 | 3.31% | 1.64% | -1.54% | -7.90pp |
| 2021-01-04—2021-12-31 | 243 | 4.45% | 1.69% | -0.77% | +4.53pp |
| 2021-01-04—2025-12-31 | 1212 | 3.35% | 1.61% | -1.55% | -9.73pp |
| 2022-01-04—2022-12-30 | 242 | 2.10% | 1.83% | -1.21% | -2.79pp |
| 2022-01-04—2025-12-31 | 969 | 3.08% | 1.60% | -1.56% | -13.57pp |
| 2023-01-03—2023-12-29 | 242 | 3.27% | 1.31% | -0.96% | -10.57pp |
| 2023-01-03—2025-12-31 | 727 | 3.34% | 1.51% | -1.55% | -17.41pp |
| 2024-01-02—2024-12-31 | 242 | 5.95% | 1.73% | -0.86% | -23.02pp |
| 2025-01-02—2025-12-31 | 243 | 0.51% | 1.43% | -1.54% | -18.91pp |
| 2019-01-02—2026-09-18 | 1873 | 2.92% | 1.94% | -4.89% | -7.14pp |
| 2026-01-05—2026-09-18 | 174 | 2.53% | 0.72% | -0.32% | -2.72pp |
| 2025-09-18—2026-09-18 | 243 | 2.20% | 0.78% | -0.38% | -9.87pp |
| 2023-09-18—2026-09-18 | 728 | 3.20% | 1.42% | -1.54% | -14.59pp |
| 2021-09-22—2026-09-18 | 1211 | 3.12% | 1.49% | -1.56% | -10.91pp |

经济结论：延长全周期普通场景（2019-01-02—2026-09-18、1873日），国债期末账户1,238,670.78元，年化2.92%，波动1.94%，最大回撤-4.89%。对应提款场景累计提款331,831.91元，期末账户849,545.45元，含提款总财富1,181,377.36元，未满足提款0.00元。提款支出不是投资亏损，两个财富口径分列。

旧容量允许买满的96格在新口径下经济指标恰好相同，但全部是新身份真实计算；旧容量失败的60格首单确实超过旧1%上限，不能反过来声称原真实容量问题已解决。

### 5.3 每日Base和固定Top10相对新国债的结果

11个既有策略共1716账户与原账户SHA完全一致。本次逐格补充与新理论国债的比较，原六项复盘及原报告保留。下表统一使用延长全周期普通场景；全26×6明细从策略名进入。理论国债无容量上限，真实策略仍有上限，因此收益差只是机会成本对照。

| 策略 | 年化收益 | 波动 | 最大回撤 | 相对每日Base年化差 | 相对理论国债年化差 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [511010国债ETF理论期初买持](../reports/round7-treasury/candidates/511010_theoretical_initial_buy_hold_v1/theoretical-comparison.md) | 2.92% | 1.94% | -4.89% | -7.14pp | +0.00pp |
| [当前每日部署Base](../reports/round7-treasury/candidates/bank_fire_i9a3_exdiv_reentry_margin_veto/theoretical-comparison.md) | 10.06% | 6.82% | -5.99% | +0.00pp | +7.14pp |
| [防守到期后双信号续期](../reports/round7-treasury/candidates/I11C5_one_month_defense_expiry_dual_signal_renewal/theoretical-comparison.md) | 10.05% | 6.95% | -5.69% | -0.01pp | +7.13pp |
| [小额交易合并与净额调仓](../reports/round7-treasury/candidates/I12A2_c5_min_trade_band_netting/theoretical-comparison.md) | 10.05% | 6.95% | -5.70% | -0.01pp | +7.13pp |
| [银行目标分阶段调整](../reports/round7-treasury/candidates/I12A3_c5_adv_participation_staged_execution/theoretical-comparison.md) | 10.06% | 6.91% | -5.89% | -0.00pp | +7.14pp |
| [已公告分红保护卖单](../reports/round7-treasury/candidates/I12A5_c5_visible_dividend_order_protection/theoretical-comparison.md) | 10.06% | 6.97% | -5.69% | -0.00pp | +7.14pp |
| [债券久期与回撤预算切换](../reports/round7-treasury/candidates/I12B4_duration_drawdown_budget_router/theoretical-comparison.md) | 10.04% | 6.94% | -5.80% | -0.03pp | +7.11pp |
| [融资与北向双压力续期](../reports/round7-treasury/candidates/I12C2_margin_northbound_dual_pressure_renewal/theoretical-comparison.md) | 10.15% | 6.88% | -6.10% | +0.09pp | +7.23pp |
| [融资与北向压力到期预算](../reports/round7-treasury/candidates/I13C2_margin_northbound_dual_pressure_expiry_budget/theoretical-comparison.md) | 10.14% | 6.88% | -6.14% | +0.08pp | +7.22pp |
| [银行仓位按剩余趋势分配](../reports/round7-treasury/candidates/I13C4_bank_sleeve_residual_trend_budget/theoretical-comparison.md) | 9.71% | 6.83% | -6.06% | -0.35pp | +6.79pp |
| [按现金闲置代价部署缓冲金](../reports/round7-treasury/candidates/I13D2_cash_buffer_opportunity_cost_deployment/theoretical-comparison.md) | 10.14% | 6.88% | -6.20% | +0.08pp | +7.22pp |
| [提款顺序风险代理与再加仓](../reports/round7-treasury/candidates/I13D5_sequence_risk_guardrail_re_risk_condition/theoretical-comparison.md) | 10.20% | 7.02% | -6.16% | +0.13pp | +7.27pp |

经济结论：相对国债的较高收益同时带来更高波动和回撤，不能只看收益就宣布替代。Top10仍是原68策略池中49个完整账户按冻结Calmar/Sharpe/成本筛选的历史参考，19个来源受阻策略继续保留失败；新国债结果没有改变名单。原研究五候选已经5/5且100%经济复盘，本次156/1716参考账户均不凑五候选。正式替代仍为0。

### 5.4 独立验收、修复与完成检查

独立subagent `round7_treasury_qa`在独立worktree完成13项fixture，逐一检查新156真实账户，以及全部1872经济复盘的身份和同cohort比较。新156的开盘价、整手最大可买、实际ADV留存、费用/分红、现金、持仓损益、年度切片、提款和原96不混用全部通过；旧1716计划cell、策略定义及账户SHA不变，原60失败也有真实新算证据。

主工作区最终36项相关测试通过，包含上述13项独立fixture，不能与19项初测相加。此前公共86项是上一阶段不同快照的基线，保留原回执。此次错误与处理：批量脚本缓存校验漏传identity，导致代表账户的复用入口报错；155个并行新账户已完整落盘，修复后逐文件校验156成功账户并复用，没有重算或删掉失败证据。一次测试命令引用不存在的测试文件，实际执行0项；随后按真实文件清单完成36项，原错误记录保留。

[测试与代码SHA](../reports/round7-treasury/receipts/tests.json)、[新参考复盘索引](../reports/round7-treasury/receipts/reviews.json)、[独立验收结论](../reports/round7-treasury-qa/README.md)及[独立归档回执](../reports/round7-treasury-qa/receipt.json)。

### 5.5 正式完成、归档与接手

原FIRE任务 `research-45483c7bfbbf429a84db1d2fe63ee8b1` 已在中心正式 `completed`。实际公共结束门返回 N=M=R=5、经济复盘率1.0，研究子项、参考集和整体ready均为true；参考planned=completed=reviewed=1872，缺格和errors均为空。这里使用真实closeout结束检查及归档发布，不是手填完成计数。见[正式结案回执](../reports/round7-treasury/receipts/closeout.json)。

结案结果SHA为 `f723845ba5bdc7a7cc098abebb4dc376b18301c824c389d0fe03fcfd49116842`，MySQL正式发布revision为 `33e77c8452273409ffe997ff0e18467342467d7f7abd3c2536b76ae2cc0dbb01`。原开始时间 `2026-09-19T14:49:15.135819+00:00` 与原时钟均保留；旧中断留下的未关闭计时段和子agent计时开始前的阅读耗时仍标未知，交付完成不代表这些历史计时缺口已补齐。正式结束门及逐文件NAS归档尾部合计约31分钟，未因此跳过核验或重复回测。

新国债原件及复盘包 `7ab66c77fd3253c238aa0fa8cc72da52a9bcd61825bf846fce27eabbb5037f2c` 共1856文件，156个完整账户均从另一目录回读通过；旧Base和Top10继续由原归档及同SHA位置映射取回。见[账户归档回执](../reports/round7-treasury/receipts/artifact-archive.json)。独立QA的25个artifact文件和1个报告也从NAS异目录逐SHA回读，撤销原工作区后再次验证成功。

本次唯一新增验收worktree `D:/git/quant-research-r7-treasury-qa` 已移至 `D:/quant-research-cleanup/20260920/round7/quant-research-r7-treasury-qa` 保全，Git登记已撤销；QA日志以相同SHA接回main，未重复计入旧路径。此前三处Round7工作区的清理回执继续有效；原Round3合同依赖工作区保留。见[清理及撤销后回读](../reports/round7-treasury/receipts/qa-retirement.json)。

中心lane现为 `broad_search`，无lease、无pending。后续用户另开研究轮时新建task，使用原每日Base及本轮长期对照，不能continue这个已结案任务或把已暴露历史当新样本外。每日调度文件SHA仍为 `61022459c1695938e18a2d6305d6602eedab167a60f074f94b052c7552d2cf71`，生产不变、正式替代为0。R7-4的2份AER历史原件缺失仍是明确边界，调查已经完成，不伪造原件。

本轮最终文档、代码、回执及清理映射另作一次[最终归档](../reports/round7-treasury/receipts/final-archive.json)，入口为[完成说明](../reports/round7-treasury/completion.md)。不增加Round8文档。
