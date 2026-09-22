# 趋势研究56：五候选完整比较，含两项独立探索

任务 `research-6c320a7c9b2b4f03bdc3d98910b94809`，工程Round9。N=5/5，M=5，R=5，经济复盘100%，正式替代0。研究轮号全56，五个候选、首项修复及continue均沿同round_key；下一新task应57。

[收益前方案](plan.md)冻结2已有改进＋2独立探索＋1灵活；独立指不依附原252日趋势结构，仍是已知价格信息家族variant，不是学术首创或历史全覆盖。每角色10万元、空仓，2020-08-13至2026-09-08共1473会话，原整手/佣金/滑点，普通T+1、双倍滑点、T+2。所有旧窗口已暴露，年度切片不是新cohort。

| 候选 | 名额 | 净年化% | 波动% | 最大回撤幅度% | 对Base年化差pp | 对parent7年化差pp |
|---|---|---:|---:|---:|---:|---:|
| [下跌共振折扣趋势](candidates/downside_overlap/review.md) | existing_improvement | 6.040 | 5.150 | 4.985 | 5.502 | 0.090 |
| [形成日之间只降风险](candidates/between_risk/review.md) | existing_improvement | 5.556 | 4.886 | 4.752 | 5.018 | -0.393 |
| [隔夜信息延续配置](candidates/overnight_drift/review.md) | independent_exploration | 5.749 | 5.279 | 7.894 | 5.211 | -0.201 |
| [周度日内抛压反转](candidates/intraday_reversal/review.md) | independent_exploration | 2.530 | 4.648 | 7.351 | 1.992 | -3.420 |
| [慢趋势与隔夜信息各半](candidates/signal_blend/review.md) | flexible | 5.927 | 5.062 | 5.350 | 5.389 | -0.023 |

真实部署Base年化0.538%、波动7.281%、最大回撤15.217%；七资产历史参考分别5.949%、5.092%、5.031%。直接相关冗余父策略及各必要控制的三路径逐项见结果，不把弱Base比较当增量机制证明。

## 下跌共振折扣趋势

保留正252日趋势，把逆波动得分按63日下跌幅度向量的余弦共振行和折扣。与直接相关冗余父策略相比只替换冗余尺度，仍受原完整协方差风险上限；没有估计窗口搜索。

不替换直接相关冗余父策略：普通年化6.040%比父策略6.123%低0.083pp，成本/延迟也低0.108/0.092pp。波动虽低0.047pp，最大回撤反增0.055pp。相对父策略黄金少620元、日本少470元的净贡献被能源化工多539元等部分抵消，合计少649元；佣金只多4.44元，不能把收益差都解释为交易费。原七资产参考被小幅超过，不等于这次改进成立。只关闭这个63日下跌共振折扣实现，不推断整个联合下跌风险研究无效。

资格失败：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 形成日之间只降风险

20日形成时采用原相关冗余父策略；形成日之间按当前63日协方差只削减昨日目标，不因风险回落补仓，下一形成日才恢复。这检验及时防险与多次最低佣金/错失恢复的权衡。

不采用形成日间只降风险规则：普通年化5.556%，比直接父策略低0.567pp，代价换来波动降低0.311pp、回撤幅度降低0.179pp，未形成收益风险全面改进。实际成交591笔对父策略307笔，佣金2958元对1539元，现金比例也升高；黄金少2175元、日本少934元等贡献说明减仓错过收益与费用共同作用，不把全部差额归因于佣金。T+2年化降至3.695%，比同路径父策略少2.300pp、回撤反而多1.281pp，且佣金升至5887元。仅否定本固定只减仓/20日恢复定义，不能认为所有盘间风险管理均无效。

资格失败：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 隔夜信息延续配置

不使用252日趋势门；以63日复权隔夜对数收益之和为正选择ETF。信号在T收盘可知，实际账户从下一开盘连续持有日内及隔夜，不能称为纯隔夜收益。独立探索是脱离原父策略结构，classification仍为已知价格信息家族variant。

独立探索产生一条可解释但尚不优的线索：普通年化5.749%，相对去方向控制5.284%多0.464pp，成本/延迟也多0.388/0.579pp；但波动多0.738pp、最大回撤多2.978pp。实际平均投资40.693%对控制40.190%，并非严格同实际暴露。相对该控制黄金多3371元、有色多1567元，主要抵消中国/香港/日本股票的负差；不能直接证明隔夜信息持续性。它仍低于原七资产参考5.949%，且回撤7.894%高于参考5.031%。保留这个已检验实现的风险收益证据，不替代Base，不将整个隔夜信息路线判死；本结果是下一开盘起的完整持有收益，不是纯隔夜交易盈利。

资格失败：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 周度日内抛压反转

不使用252日趋势门；过去5日原始收盘/开盘对数收益之和为负才持有，每5会话形成。这是暂时日内抛压随后修复的待检假设，负收益不是资金流出证据；T+1前修复、趋势下跌及佣金均可能使其失效。classification为已知价格分解家族variant。

不采用这个周度日内抛压反转实现：普通年化2.530%，低于去方向控制2.924%，年化差-0.394pp，同时波动多0.698pp、回撤多1.872pp；成本/延迟的收益差进一步变为-1.173/-1.660pp。对正日内信号的普通/成本优势在T+2反转，延迟年化仅0.929%，还低于同路径Base1.638%。能源化工相对去方向控制多7160元、有色多3201元，但日本少5208元、黄金少4390元等抵消；本账户1531笔成交、佣金7724元说明短周期交易的摩擦负担，不过去方向控制佣金也约7711元，不能把相对它的劣势简单归咎于费用。实际平均gross34.608%对控制33.978%，并非完全同暴露；保留失败证据，不反转符号/改窗口追逐结果，也不否定所有短期流动性修复机制。

资格失败：deployed:delay:return, qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 慢趋势与隔夜信息各半

收益前固定原相关冗余慢趋势与隔夜信息目标各半，合并后重新限制4.5%事前风险；只跑一个真实组合账户，不按已见收益挑配比，也不宣称独立新机制。

不将这个50/50组合升级为更佳Base：普通年化5.927%、波动5.062%、回撤5.350%。相对隔夜单项，它在普通/成本/延迟均提高收益并降低波动和回撤（普通收益+0.178pp、回撤改善2.544pp），说明加入慢趋势可改善这个已检验隔夜实现。但相对较强相关冗余父策略，普通/成本/T+2收益仍少0.197/0.202/0.001pp，普通回撤反增0.420pp；不能只挑接近持平的延迟路径宣布组合胜出。相对去方向控制虽多0.732pp普通收益，波动也多0.494pp；实际gross40.898%对40.619%，保留暴露不完全匹配边界。对相关冗余父策略日本少2755元、中国宽基少1694元，部分被有色和能源化工的正差抵消，佣金多402元。保留这次固定配比的分散效果，不按结果调整配比，也不把它当新独立机制。

资格失败：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 必要控制的三路径差异

以下均为候选减控制，单位百分点；波动和回撤幅度差为负才表示风险较低。normal=普通T+1，cost=滑点加倍，delay=T+2。全角色绝对指标在各候选metrics.csv和results.json。

| 候选 | 控制 | 路径 | 年化收益差pp | 年化波动差pp | 回撤幅度差pp |
|---|---|---|---:|---:|---:|
| 下跌共振折扣趋势 | control:parent_corr | normal | -0.083 | -0.047 | 0.055 |
| 下跌共振折扣趋势 | control:parent_corr | cost | -0.108 | -0.050 | 0.055 |
| 下跌共振折扣趋势 | control:parent_corr | delay | -0.092 | -0.062 | -0.020 |
| 形成日之间只降风险 | control:parent_corr | normal | -0.567 | -0.311 | -0.179 |
| 形成日之间只降风险 | control:parent_corr | cost | -0.632 | -0.315 | -0.210 |
| 形成日之间只降风险 | control:parent_corr | delay | -2.300 | -0.128 | 1.281 |
| 隔夜信息延续配置 | control:no_trend | normal | 0.464 | 0.738 | 2.978 |
| 隔夜信息延续配置 | control:no_trend | cost | 0.388 | 0.729 | 3.133 |
| 隔夜信息延续配置 | control:no_trend | delay | 0.579 | 0.734 | 2.456 |
| 周度日内抛压反转 | control:no_trend | normal | -0.394 | 0.698 | 1.872 |
| 周度日内抛压反转 | control:no_trend | cost | -1.173 | 0.698 | 4.413 |
| 周度日内抛压反转 | control:no_trend | delay | -1.660 | 0.663 | 4.567 |
| 周度日内抛压反转 | control:reverse | normal | 1.494 | -0.325 | 0.454 |
| 周度日内抛压反转 | control:reverse | cost | 1.549 | -0.330 | -0.162 |
| 周度日内抛压反转 | control:reverse | delay | -1.556 | -0.358 | 2.796 |
| 慢趋势与隔夜信息各半 | control:parent_corr | normal | -0.197 | -0.135 | 0.420 |
| 慢趋势与隔夜信息各半 | control:parent_corr | cost | -0.202 | -0.138 | 0.427 |
| 慢趋势与隔夜信息各半 | control:parent_corr | delay | -0.001 | -0.152 | 0.536 |
| 慢趋势与隔夜信息各半 | control:overnight | normal | 0.178 | -0.217 | -2.544 |
| 慢趋势与隔夜信息各半 | control:overnight | cost | 0.204 | -0.213 | -2.704 |
| 慢趋势与隔夜信息各半 | control:overnight | delay | 0.053 | -0.216 | -1.901 |
| 慢趋势与隔夜信息各半 | control:no_trend | normal | 0.732 | 0.494 | 0.460 |
| 慢趋势与隔夜信息各半 | control:no_trend | cost | 0.692 | 0.496 | 0.462 |
| 慢趋势与隔夜信息各半 | control:no_trend | delay | 0.761 | 0.493 | 0.523 |

## Round9验收与限制

R9-1：新task领取56；五个完成trial和首项repair均56，同round_key；编号未使用工程9或每候选递增。R9-2：收益前固定2＋2＋1，历史原文和输入已核验，两个探索没有252日门，保留I05原件缺失及历史覆盖不全；不能宣称全部新机制。R9-3：真实Base及直接父策略/去方向/反向/组成项的必要控制均完整，首候选先复盘再继续；同目标gross控制重新限仓/限风险可能使暴露更低，实际差异已报告，不冒充强因果识别。

所有回测/worker串行，OMP/MKL/OpenBLAS/NumExpr环境上限为1，没有嵌套agent。一次性provider回执类型错误在收益前发现，原失败零候选账户；旧provider/计划保留，现有repair_of仅修元数据赋值，候选数不增加。准备阶段的失败及补录反思原样保留。第五项登记前另修复去方向控制的可用资产并集，候选及其他角色不变，v2/v3和收益前说明均保留。首项目标预检6638与实际账户6632之差来自最后一日不可执行而省略6个坐标，不是干预次数变化。中央runtime重复登记v51经济条款不变，后续未重复变更或重做代表。

每份trial NAS包异目录恢复并逐成员验SHA通过，见receipts。来源首发、开盘容量、切换、功效与未来确认限制不放宽；生产未变、零正式替代。初次task前阅读时间未补造，最终时钟以公共closeout为准。
