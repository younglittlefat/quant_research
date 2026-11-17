# 趋势三组件分歧研究准备

本文件记录2026-11-18的只读研究准备。五项机制均为输入验收前的待验证假设，尚未冻结经济定义、参数或控制，尚未生成候选目标及收益。正式输入和查询原件位于NAS `research/three-lane-new-research-20261118/trend/`。本阶段没有修改src、运行金融账户或写中央状态。

## 当前任务和已核事实

Root创建的任务为 `research-trend-disagreement-20261118`，中央分配第62轮，开始时间为2026-11-17T16:24:36.809862+00:00。已读NAS `trend_following/task-output.json`、`reading-stage.json`及实际history原件。history SHA为 `a3269cd31cf87ebbe9f9b2626d96f39d51c58150ebdbe3dd729e055acb606cf3`，明确保留未完整恢复的旧历史。reading span为 `494dd5a3d05f467faa256e0a1bf6c44a`，由Root统一结束。

最新只读handoff的真实Base为 `Source85_complete_fallback_plus_original_T42_12_2021`，mandate SHA为 `c6a12740aa31566f4bb3bb82140032a85105212e61361811cf1f38186967dd20`，无pending trial及lease。已读Root保存的v103 mandate原件。资金为每cohort人民币100000元、空仓独立起账。

原门保留年度合并净收益差至少1个百分点、Sharpe差至少0.1、波动及回撤增量上限0、压力收益差至少0、ES95不超过Base的1.05倍、最低有效干预12及功效0.8。账户前另有候选相对最近直接父策略的目标L1差严格大于0.05、七独立年度合计至少12次的门。两个12的统计对象分别为目标形成干预和实际暴露有效块。

v103的 `constraints.assets` 包含本次Base20，旧 `constraints.universe_policy` 文本仍写七资产候选。本次同ETF组件研究拟采用原Base20。正式冻结前应在本task合同修订中解释这项范围变化，保留原七资产版本。2026截止拟核2026-11-17，当前准备核验只覆盖11月16日。

## 可复用来源和最新截止缺口

已验哈希并实读以下11月16日输入。

| 输入 | 原件及身份 |
| --- | --- |
| 当前20池manifest | NAS `research/base-replacement-followup-20261117/trend/approved-reconstruction/base20-manifest-1116-current.json` |
| 冻结组件配置 | NAS object SHA `e0650d0e7c5f2524e9b556571db76899442b2f41dc8e4ce1646d33e0ac43dbe1`，9266 bytes |
| continuous runtime | 同目录 `base20-market-1116/continuous/runtime.json`，SHA `051a21974f88eb304e2c4a521e0522f593a412239400fdb9da160ff716ed8ca9` |
| 报价 | 同目录 `base20-market-1116/quotes.parquet`，SHA `d65429c0b8185a809fb2983c1422b75d52b74fb9b539255e53337575c8a3eebe` |
| 尾部声明样式 | 同目录 `base20-source-extension-declaration.json` 及 `base20-event-review-1116.json` |

报价实读29352行、20只、33列，日期2018-01-02至2026-11-16。`source_admitted/source_checks_passed` 全真，12行为valuation_only，29351行有observed_close。观测行的observed OHLC、量、金额及因子没有空值。11月16日20只各一行，顺序等于manifest的symbols。本次没有用这些检查宣称11月17日已完整。

三组件冻结权重为MACD 0.56、Supertrend 0.24、Aroon 0.20。MACD参数12/26/9，启用5日斜率和20日量比1.2买入过滤。Supertrend为10日/3.5倍，Aroon为25日及现行hybrid状态机。MACD配置中的loss_protection在冻结扫描器中未应用，不能根据配置字段另行激活。

`quant_research_signal_runtime.trend_sources.extend_event_free_market` 已能以声明追加尾部，核daily/adj/etf_limit完整网格、因子未变、fund_div与官方事件审读，并逐值保持旧前缀。Root可从上述continuous runtime延至11月17日，无需延长94只或旧27只池。若存在事件、因子变化或缺bar，应按该函数实际拒绝原因处理具体来源。source admission与执行准入分别完成。

来源语义须保留以下边界。

- `runtime.trend_deployed.prepare_market` 使用observed列生成信号bar，量由手乘100、金额由千元乘1000，调整OHLC使用因子。账户估值续值不能成为新信号bar。
- 现行Base每天使用当日前500个日历日窗口。Supertrend初始方向及Aroon初始状态依赖窗口起点，新增状态输出须把这个种子约定写进定义。
- 上市前、预热未足和当日无观测属于有类型状态。不得把缺数据映射成看空，也不得给晚上市资产补发行参考价或把全部20只强行等待到同一历史起点。
- 历史报价保留current-vintage、静态当前池、首发PIT和开盘深度限制。最新一日追加不改变这些资格。

## 已读历史原件与本次分类依据

本次已运行13组中央storage search，查询词为I13、fusion、disagreement、组件、consensus、MACD、supertrend、family_mix、whipsaw、hysteresis、reentry、component_state及分歧。完整JSON在NAS `trend/prestudy-history/search-*.json`。I13与fusion结果发生截断，其余相关查询仍有词法及外置正文范围限制。每次旧库外置扫描有42份入选、40份已读，iter19及iter03各一份mechanism_cards原字节缺失或大小不符。未命中保留未知。

| 原件 | 核验结果与本轮应用 |
| --- | --- |
| I13原合同，SHA `82118ac5f58ee54d9d2980bc43fb9ddeca0e3bc30b1b2b9b840c77d8218b9bd5` | 已经storage object验字节并读取。该I13为期权平价、双市场和期指远期分歧，含15个研究定义。本轮三技术组件状态问题与其信息来源及经济操作有明确差异，不能只凭共同disagreement名称判断重复。 |
| I02原合同，SHA `47ea83fa1c8eaecd9a66ba2a669f9adc879781aa937bc8b3a4ccde575f2f5fc8` | 已验字节并读取。I02-C02已有 `.56*h_macd+.24*h_supertrend+.20*h_aroon` 及图拉普拉斯去噪，C03已有图残差。其Base parity当时受阻，合同项为diagnostic。简单加权状态融合属于继承内容，不能独立充当本轮新机制。 |
| 20260511技术家族原summary，SHA `17c20ba87bd5963cc1a6e0a312feb5fd9fc5461c7d386789c48d5e842f742890` | 已验字节并读取。四技术家族包括多周期一致和trend_state_machine，旧廉价筛查均未通过。其来源为旧10个persisted窗口及等权比较。本轮应说明具体三组件事件状态、目标政策及独立真实账户的改变，保留旧负证据，不能用状态机名称声称新颖。 |
| 20260603退出后再入场微观回放，SHA `b51bcd3c641ff68dd3fb231558ea99a1079bd47442c1680516fc6b620234b9c8` | 已验字节并读取。四个Supertrend诊断回放、21笔交易、12笔亏损交易，旧结论只支持一项待做固定廉价筛查。退出后再入场家族已有研究线索，价格恢复候选须说明分歧episode锚与旧loss-exit状态机的实质差别。 |
| 20260508执行卫生原summary，SHA `9831d0e09a34a1115c26ebc81aa3a320b3a322b44fe07f50c261eefbd4fe3945` | 已验字节并读取。既有最小订单及相邻微反转执行防护已有正诊断。本轮不把再加通用冷却期或费用缓冲作为独立候选。 |
| TREND56-SIGNAL-BLEND中央完整Experiment和reflection | 本次fusion查询包含原件。旧规则为慢趋势与隔夜目标各半及协方差再压仓，明确承认组合规则继承。相对parent_corr三路径普通/成本/延迟净年化差约为−0.197/−0.202/−0.001个百分点，保留负证据。 |
| 前轮LOW真实复盘 | 已读Git报告及NAS `research/research-base-replacement-trend-20261117/review-filled-low-v4.json` 和 `finite-outcome-v1.json`。新CID八周期完成、复盘8/8，连续年化6.241%对Base0.031%、回撤6.143%对21.786%，仍缺PIT/容量/功效/未来/切换。年度合并对Base +6.021个百分点，对同池parent_corr仅+0.633。七资产和20资产差、实际暴露差须保留，LOW属于强历史参照，不能直接充当本轮同20池机制父策略。 |
| 前轮RELIEF账户前停止 | 已读NAS `relief-gate-stop.json`，SHA `7549f86357ff2cfd7817f8038eeae54d43de54332e1deada9b04171b4b7780c4`。七年度仅4次L1>0.05目标干预、最低12，候选账户0。新轮也先做原门计数，连续账户不能补入年度分母。 |

上述原件支持“继承状态融合及持仓状态机家族、检验具体持仓管理改变”的定位。当前检索不支持全历史新颖性证明。

## 实际调用及两种最小实现

`scan_component` 返回当日pending买卖事件。Supertrend/Aroon内部已经回放position，函数末尾仅返回pending。MACD只返回过滤后的交叉事件。0事件期间组件可以继续持有，也可以继续空仓。

`family_mix_target` 对三组件各自调用 `_component_target` 时，都传入当前金融账户同一份holdings。它没有三套独立金融持仓账。若候选因分歧退出，后续直接套用原Base事件组合，恢复一致时可能缺少新买事件。必须明确新政策的恢复资格，并用同一组件状态父控制隔离这项定义改变。

| 方案 | 实际适用政策 | 接线及核验范围 |
| --- | --- | --- |
| 显式持续状态目标 | 只依赖历史报价、三组件状态、过去声明目标及分歧episode锚 | 推荐首轮使用。经现有 `adapter.prepare_trend_inputs`、纯信号 `Calculation`、`declared_target_policy`、`SignalTrend.replay`。后者已经按每个账户真实现金、份额、NAV、费用与延迟形成和成交订单。完整目标流可继续通过原账户前L1门。无需扩provider。 |
| 当前账户依赖政策 | 分歧时保持当前真实份额、按本账户成本或持仓年龄减仓、依据真实未成交重试等 | 必须新增provider的native候选政策绑定及每回放独立decision。现代码只有base角色为native。当前账户前目标门读取prepare的目标，native空目标无法直接通过，须先解决同一金融政策在账户前如何形成合法证据。首轮五项待验假设可采用第一方案。 |

第一方案中的“保持上一目标权重”应明确为目标惯性。价格变动后，引擎仍可能按当前账户执行再平衡。它不能被描述为原份额原地持有。该方案也没有自动继承Base依赖真实成本和持仓日期的stop/time-stop语义。

建议组件状态接口给出 `position_before_pending`、`pending_order`、`intended_position`、`ready`、`observed`。pending在下一bar模拟成交，T收盘可据其形成次日指令，字段不能提前标成真实已成交。MACD状态须回放经过原量/斜率过滤的买卖路径。Supertrend/Aroon须保留原严格交叉、grace与窗口初始状态。滚动500日窗口内部终态与跨日事件延续可能存在种子差异，应在来源核验后的定义冻结中选择并写清一种语义，同时留状态/事件一致性证据。

## 五个待验经济规则

下面只提供可执行研究结构。正式公式、初始化、权重尺度与必要控制须在Root完成11月17日来源验收后、生成候选目标前冻结。统一使用本次Base20与当时可见报价。原MACD/Supertrend/Aroon参数沿用，不安排参数搜索。

共同直接参照拟另立持续状态父策略S。令三组件持仓意图为0/1，按原0.56/0.24/0.20得到支持权重p。父策略通过同一确定性选池/风险预算映射得到20只声明目标wS。可复用原momentum_scores、EWMA风险及既有聚类/上限算子。S的公式必须完整声明，尤其持续状态入场、预热、排序、现金、上限及缺bar处理。S与原Base的事件组合、实际持仓buffer及实际成本风险退出存在定义差异，两者各自保留为角色。

| 候选 | 待验规则及经济假设 | 直接父及必要控制 | 具体证伪条件 |
| --- | --- | --- | --- |
| 分歧预算留现金 | 在0<p<1时，从wS中扣除与未支持组件对应的预算，释放预算留现金。全部支持时恢复S，全部空仓时零目标。检验分歧是否含有超出简单少持仓的下行信息。 | direct_parent=S；真实Base；事前固定比例的S减仓控制，比例在收益前冻结，不能事后按实现波动匹配。 | 同预算简单减仓已解释风险改善，或恢复episode的净上涨参与损失抵消转空后减损，或成本/延迟下对直接父的净收益增量消失，否定该实现。 |
| 分歧期间目标惯性 | 仅在混合状态保持上次合法声明目标，恢复一致时更新S，全部空仓时退出。上限收紧只向下调整，缺少过去目标的独立起账从零开始。检验持续争议期的重算是否带来无益换手。 | direct_parent=S；真实Base；移除分歧判断的同频目标惯性控制，用事前固定日历安排，观察一般低频更新贡献。 | 实际反向成交及总费用没有下降，或节费小于争议期继续持有的额外损失，或恢复段参与显著滞后，否定换手管理主张。保持目标本身不证明少成交。 |
| 核心许可与捕获组件分工 | 使用MACD持续状态作为风险许可，Supertrend/Aroon在许可内影响持仓，MACD退出后释放该ETF预算。恢复许可后按共同状态目标恢复。检验原核心与捕获角色是否适合非对称决策。 | direct_parent=S；真实Base；同一预算映射的MACD-only控制，去掉捕获组件，检验两捕获组件的增量。 | 对MACD-only没有净增量，或MACD量过滤造成大面积晚入并失去恢复利润，或压力路径丢失减损，否定这一核心许可实现。它与改多数票阈值具有不同角色假设。 |
| 价格确认分歧失效 | 在首次进入混合状态的已观测收盘保存调整价锚。分歧未被价格跌破确认时保留共同目标，收盘跌破锚后撤该ETF预算；后续达到预先冻结的组件恢复条件且价格收复锚才恢复。同一episode的锚不随亏损重置。检验争议伴随价格失效是否比见分歧即退出更有信息。 | direct_parent=S；真实Base；仅组件状态条件控制、仅同锚价格条件控制。保留旧退出后再入场微观研究引用。 | 锚价条件比状态控制增加净损失或反复往返，抑或对price-only无增量，否定三组件分歧确认主张。确认条件不触发时记录条件未触发，不能归成有效保护。 |
| 将冲突预算转给一致资产 | 从第一项同一冲突预算削减出发，把释放额按事前风险权重转给S原已入选且三组件全支持的ETF，在原单资产/聚类/总预算上限内分配，余量现金。检验一致资产能否承接释放风险并保留上涨参与。 | 最近direct_parent=第一项留现金规则；另列S与真实Base；同样释放额但不读取一致状态的简单再分配控制。禁止用全期最佳ETF承接。 | 对留现金父策略没有恢复段参与改善，或改善仅来自更高实际实仓且简单再分配同样成立，或集中贡献/下行/延迟恶化，否定状态定向再分配主张。 |

五项分别改变预算总量、目标更新时机、组件经济分工、价格确认及释放资金去向。控制、状态父策略、执行情景和cohort均不计候选。来源预检后应逐项记录inherited/variant/reopening等真实分类。原2/2/1选题比例可据上述历史事实在收益前解释调整，不能为填配额把同规则换阈值改称独立探索。

建议描述性episode定义采用首次混合状态至下一次三组件重新一致，恢复段使用恢复一致后的事前固定会话长度。实际长度及重叠处理在目标生成前冻结。逐episode读取本账户成交、费用和资产损益，报告转空后损失、恢复上涨参与、反复买卖、现金及贡献集中。episode和切片保留描述性用途，原年度主评价及连续风险账户继续独立执行。

## 最小实现范围与必要验证

第一方案可控制在以下已有分层。

1. 在 `quant_research_signals.trend_components` 增加组件持续状态输出，复用原扫描核心，保留 `scan_component` 的int事件API及原Base逐字节结果。状态字段含ready/observed与pending，校验三组件语义。
2. 在 `quant_research_signals.trend` 增加共同状态父目标及五项具名经济规则。只接收显式注入报价/配置，不导入runtime、数据库或tools。目标行给出分歧状态、预算变化和必要锚的receipt。
3. 首选配置作为完整SignalSpec参数并绑定配置原件SHA。现有六种view引用及既有prepare接口可以保留。若测量证明状态重复计算显著，可在原 `adapter.prepare_trend_inputs` 增加显式可选组件准备参数，调用纯信号准备函数，复用现有按源码和输入身份的准备缓存。无需先建新provider或新缓存平台。
4. 继续原 `trend_provider` 权重角色、`role_batch`、`trend_account`、年度评价及资格路径。真实Base用原生独立账户，状态父和每项必要控制分别独立起账。实施version2、signal_start和必要载体按真实可行性声明，不能为通过实现检查删必要载体。

建议只补覆盖具体新失效类型的测试。

- 原扫描oracle与新增状态输出对照，覆盖0事件仍持仓/仍空仓、MACD过滤拒买、Supertrend翻转、Aroon grace、严格交叉、500日边界和pending时钟。
- 物理截断前缀与全表截至T结果相同，修改T后的价格不改变T状态/目标，valuation-only无新观测日不产生伪bar。
- 五项规则的可手算序列，混合/全持/全空转换、独立起账零目标、锚不重置、再分配不足时现金及全部上限。
- 原Base六个冻结日decision exact及适用代表账户八表exact。仅在实际改动触及的代码路径按原验收执行。
- 通过既有正常entry测试候选/控制在normal/cost/delay各自读取实际持仓与现金，整手、最低500元、最低佣金、成交受阻、独立cohort及账户身份仍由原引擎审计。纯目标相同允许各情景实际持仓不同。
- 原目标门继续在账户前核候选对最近direct_parent，strict L1>0.05、七年度12次。测试少于12拒绝、连续不补数及不把逐日carry记录算新独立事件。

下一步由Root完成11月17日具体来源及执行可行性审读，再确定状态种子、共同父映射和五项规则的冻结版本。若某项在原活动门下无足够干预，保留账户前失败并提出经济上不同的后备方向。当前未计算任何新目标或收益，无法判断五项能否全部满足活动门，也无法给出收益排名。
