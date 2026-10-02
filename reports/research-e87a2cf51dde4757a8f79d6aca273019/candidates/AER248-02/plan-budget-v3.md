# 债核行业残差持续选择：90/10收益前修订

2. 保留债核的行业残差持续（sector_residual_momentum）。经济假设：行业相对走势可能来自区别于宽基市场的持续行业信息；剔除过去beta的共同涨跌后选领导者，可能避免把市场风险当行业能力，行业转折/回归估计噪声会失败。六行业固定512480/512880/512800/512660/159928/512170。每20固定会话用63日日简单总收益对159919含截距OLS，beta=cov/var，residual=r_i-alpha-beta*r_CN；按最近20 residual合计/63 residual样本std排名，取前2各5%，TEN90%。matched同源同日历按最近20总收益合计/63总收益std选前2，同预算；fixed六行业各5%+TEN90%；ten全TEN。不是AER247日内均值63/std策略的“修复”，其总收益领导者去机制控制被明确保留，新经济问题是残差领导力。six同分按代码升序，std/market variance异常共同fallback；TEN holding，动态行业组在收益前三情景声明并额外核新买、实持、篮子及主导变化，不能以目标排名次数代替真实切换。 v2收益前执行定义校正（替换v1不明确或冲突处；v1原字节保留）：01/02/03共同ready由完整44列finite的63窗、当日活跃Base及机制源observed的63窗、机制载体当日eligible与各自统计数值有效共同决定，各必要控制用同一谓词和共同t0。t0首次初始化/重算；之后固定官方会话位置t0+20k。中间fallback保留上次内部raw配权/行业名单并执行Base；若原定重算日不可用，置pending，在下一common-ready重新估计/选择，未来相位仍按原t0+20k，绝不以恢复日重开20日时钟。01各控制同日历更新（固定nominal与TEN/GOLD无需估计仍共同ready）；ERC solver10000迭代或残差不合格显式失败，不静默改经济公式。仅同一重算S的相对RC应各1/3，期间新S与实际整手RC另算。

02/03即使所有分数为负也按代码升序平手规则固定取前二；不设正门、不把相对排名称绝对正预测。排序键(-score,code)，仅完全float同分按代码；不另添收益后容忍带。02市场样本方差必须>1e-28；行业全收益std和残差std须>1e-14且finite，异常时所有角色共同fallback。03金额63窗须finite非负且每行业总额>0，否则所有角色共同fallback，sign零收益=0。04v20/v43是互不重叠的样本方差ddof1，两者须finite且>1e-28，否则全部必要角色共同fallback；它把权益预算转给长债，获利需同时对固定30/70及TEN解释。

02精确历史补充：AER245-05真实公式是63训练窗结束在信号20日前，带截距估CN市场beta，用随后20日MID/RED误差排序70/30；matched同20日raw动量，另收益前冻结fixed各半。原账三情景胜raw控制但普通/成本输fixed、普通/T+2输Base，原事件与功效门保持。I193-R02是252共同窗market/size/value-growth多因子残差，取[-147:-21]的126残差正分top3月末配置；I193-R09及旧检索覆盖也按SQL实际原文保留。本项用63窗内最后20 residual及residualstd，数学上不是OLS全窗残差和，也不是样本外误差。近期/行业/因子数的变化不证明新机制；本项只检验固定债核下行业残差标准化选择的整体增量。分子和波动分母同时变，不能把差异全部归于beta移除。AER24505、I193原文SHA/来源见新增history-supplement-v3和SQL响应，旧结论不被本项翻案。

05始终peak>=V>0，因此raw CN必处于[0,0.30]，TEN处于[0.70,1]；3倍cushion不是杠杆。t0 V=peak=1、CN=.30/TEN=.70，当日不消费收益。t0之后每个T以当日真实r_T及上一日未risk-cap的raw预算推进V，更新peak/F，然后形成T-close新raw预算；实际执行仍T+1/T+2。亏损降低cushion；随后虚拟组合恢复到前peak时CN恢复.30，创新高继续.30，中间依比值连续恢复。来源错误显式失败、共同fallback不重置虚拟状态，不跳过已发生亏损、不消费填值、不把虚拟状态当实际账户。AER230-04旧定义是CN近63窗口价格相对峰值dd和15%线性垫clip(1+dd/.15,0,1)，三情景输固定各半；本项由双资产递归虚拟组合财富和永久峰值参考线驱动且上限30%，经济定义不同，仍属于已知组合保险家族variant，不冒称已解决旧失败或保证保护。

九个直接机制输入与44公共风险列分列。selected-source-audit-v2单载体63日首前缀为2021-09-29，完整common-ready/实际首信号以冻结后盲探针记录，不能把这两个日期混同。原selected-source-audit的9/30错误字节保留。01动态CN/TEN/GOLD new_trade；02/03 TEN holding与动态行业组额外新买/持有/篮子/主导切换核查；04/05两腿new_trade；全部固定控制holding按经济角色收益前冻结。两份NAS旧SHA不可恢复与SQL内容响应匹配分别记实，SQL响应不是NAS原文件字节恢复。 收益前资本经济修订v3：仅本项原70TEN/30行业改为90TEN/10行业，top2各5%，fixed六行业各1/60；原零账户失败保留不增候选数，其他公式、准入/费用/风险/事件/功效不变。

# AER248 02/03：零账户资本诊断后的经济预算修订 v3

在v2 provider和五项定义已冻结、01目标已全部通过、02初次盲目标因TEN首正不足一手失败后，仅对原02/03经济预算做收益前修订。02/03迄今0正式trial/0账户/0收益，原70/30目标、provider、日志、资本诊断逐SHA保留。01已按通过的原公式进入完整比较；其已暴露收益不会用于选择本修订比例。本修订依据仅是万元级国债整手与原风险封顶的目标资本，不是本轮实现收益。

原02 information/matched首日TEN名义70%经完整44Cov63/Base风险cap后为0.161416，8070.80元，低于11504.493元一手；原03 information/matched为0.202643，10132.13元，也不足一手。原04/05及其必要控制全部首正整手通过，不改其30CN/70TEN、方差定义、虚拟floor=.9peak/乘数3/初始raw=.3/永久peak及[0,.30]理论上界。

修订仅02/03：原始TEN预算由70%改为90%，行业风险袖由30%改为10%。information/matched仍每固定t0+20k选前2，各5%，fixed六行业各1/60（约1.667%）+TEN90%，ten仍全TEN。所有原统计输入、公式、63/20观察、负分仍top2、同分代码、共同ready/pending相位、完整44Cov63预测方差cap、100份整手/最低5元、50000元本金与三情景/原科学门不变。TEN holding和三情景行业组真实新买/持有/篮子/主导切换仍强制核验，不以预算变小豁免参与或事件功效。新比例是偏债配置的可执行修订，意味着选择增量发生在更小行业预算，不能称原70/30已实施，也不增候选数。

v3仍须冻结新provider独立字节及关联原目标/资本诊断，然后盲目标核全部必要载体首正整手和目标差/事件；不保证新参数必通过，不在失败后偷偷改参与或重设相位。若仍不可执行就保留原失败并找其他有经济依据方向，不放松资本/风险门。h字段标题抽取错误的文书修正另有metadata-correction/hypothesis-addendum，和此次经济预算修订的原件、时点分开。

原证据：artifacts/research-sessions/research-e87a2cf51dde4757a8f79d6aca273019/original-capital-diagnostic.json SHA bd1c959d114062861c18bc6e3526ede008cdc6a9d85d1ef680d4380917515c4f；各原角色目标/receipt在candidates/AER248-02至05/original-capital-diagnostic/；02首次失败在probe.command.json及lot-check-information.json。provider.py SHA87e66f1dfa3a60ac783573342cb5a4ac8bfc8b0a1eb1bb10d11625b7c60bb27f，frozen-designs.json SHAae0bbd4a594fdc964948c20348437da4e15e72e836a6de2caacae7c31aba243c。