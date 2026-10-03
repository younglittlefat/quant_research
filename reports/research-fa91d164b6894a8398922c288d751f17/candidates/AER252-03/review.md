# 融资融券金额构成变化的宽基与红利选择：经济复盘

新增精确机制对matched三景均正，各景最强事前静态参照（事后只读排序）normal/ten收益3.119%、候选差-1.645pp；cost/ten收益2.181%、候选差-4.021pp；delay/ten收益3.941%、候选差-3.968pp。私有动态组按收益前声明实际实现。四组活动/差异/功效全部通过=False；必要经济收益/Sharpe/风险门全部通过=False。历史PIT/开盘容量/未来确认未齐，每日部署替代资格=False。 旧净融资流负毛且多费，本次金额构成对netfin与short_only的三景差分别+0.591pp/+0.409pp/+0.642pp和-2.685pp/-2.584pp/-2.865pp；不能把构成增量全部解释为融券分子或政策。 最小重开：dq选择不能胜净融资流/分子only/固定强配置，或缺少真实CN与RED新买/实持/切换，关闭本实现；不把分母推动称外生融券约束。最小重开须独立未曝光余额组成与可验证载体风险机制，原净账户失败不以理论故事豁免。 不收益后换符号/窗口；完整负结果关闭本精确实现，不关闭全家族。 全部24角色路径，ready537/fallback72形成日、采用更新28，均不冒充独立干预。

正式同cohort：2021-07-01—2023-12-29，609个交易日，5万元空仓起账，历史窗口已暴露。真实每日部署Base与候选、事前必要控制均按原生账户同起点、100股整手、最低5元佣金执行。普通5bps/T+1，成本20bps/T+1，延迟5bps/T+2；收益与波动是年化百分数，回撤是负百分数，Sharpe无单位。

|情景/角色|年化收益|累计收益|年化波动|最大回撤|Sharpe|原生总费用CNY|平均现金|成交笔数|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|normal/cn|-1.717%|-4.099%|6.685%|-10.432%|-0.226|1273.40|60.489%|87|
|normal/deployed|0.624%|1.514%|6.698%|-12.301%|0.126|2287.77|9.299%|157|
|normal/fixed|-0.347%|-0.836%|5.885%|-10.399%|-0.030|1266.86|59.117%|116|
|normal/information|1.474%|3.600%|6.467%|-10.405%|0.259|1530.92|59.727%|105|
|normal/matched|0.883%|2.148%|6.113%|-7.780%|0.174|1485.22|60.512%|110|
|normal/red|1.035%|2.518%|5.787%|-10.510%|0.207|1168.35|61.047%|82|
|normal/short_only|4.159%|10.349%|6.330%|-10.405%|0.675|1507.46|59.385%|106|
|normal/ten|3.119%|7.705%|2.317%|-3.908%|1.337|408.24|7.377%|25|
|cost/cn|-4.595%|-10.746%|6.723%|-14.788%|-0.666|4604.03|60.588%|86|
|cost/deployed|-5.155%|-12.006%|6.813%|-20.038%|-0.743|8407.26|11.187%|157|
|cost/fixed|-3.229%|-7.627%|5.943%|-14.796%|-0.523|4536.41|59.231%|115|
|cost/information|-1.840%|-4.390%|6.477%|-13.534%|-0.254|5342.96|60.060%|102|
|cost/matched|-2.249%|-5.349%|6.159%|-9.361%|-0.339|5168.57|60.721%|109|
|cost/red|-1.549%|-3.702%|5.841%|-14.223%|-0.238|4176.60|61.188%|82|
|cost/short_only|0.744%|1.808%|6.348%|-13.534%|0.148|5289.61|59.556%|104|
|cost/ten|2.181%|5.352%|2.447%|-5.210%|0.894|1592.53|5.715%|25|
|delay/cn|-3.069%|-7.256%|6.866%|-11.580%|-0.420|1269.63|60.597%|87|
|delay/deployed|1.518%|3.709%|7.025%|-9.072%|0.250|2415.19|3.146%|157|
|delay/fixed|-2.002%|-4.771%|6.090%|-12.721%|-0.302|1220.43|59.324%|114|
|delay/information|-0.027%|-0.065%|6.806%|-10.549%|0.030|1507.17|59.835%|105|
|delay/matched|-0.669%|-1.610%|6.276%|-8.910%|-0.076|1481.73|60.555%|110|
|delay/red|-0.587%|-1.414%|5.947%|-12.897%|-0.069|1145.82|61.110%|82|
|delay/short_only|2.838%|6.998%|6.619%|-10.549%|0.456|1497.40|59.438%|108|
|delay/ten|3.941%|9.790%|2.282%|-2.140%|1.705|410.21|9.414%|25|

|候选相对参照|年化收益差pp|波动差pp|最大回撤幅度差pp|
|---|---:|---:|---:|
|cn:cost|+2.755|-0.246|-1.254|
|cn:delay|+3.042|-0.060|-1.031|
|cn:normal|+3.191|-0.218|-0.027|
|deployed:cost|+3.314|-0.336|-6.504|
|deployed:delay|-1.545|-0.219|+1.476|
|deployed:normal|+0.851|-0.232|-1.897|
|fixed:cost|+1.389|+0.534|-1.262|
|fixed:delay|+1.975|+0.716|-2.172|
|fixed:normal|+1.821|+0.582|+0.005|
|matched:cost|+0.409|+0.319|+4.173|
|matched:delay|+0.642|+0.530|+1.638|
|matched:normal|+0.591|+0.353|+2.625|
|red:cost|-0.292|+0.636|-0.689|
|red:delay|+0.560|+0.859|-2.348|
|red:normal|+0.440|+0.679|-0.106|
|short_only:cost|-2.584|+0.129|+0.000|
|short_only:delay|-2.865|+0.187|+0.000|
|short_only:normal|-2.685|+0.137|+0.000|
|ten:cost|-4.021|+4.030|+8.324|
|ten:delay|-3.968|+4.525|+8.409|
|ten:normal|-1.645|+4.149|+6.497|

两段原生摘要（普通情景；新规则段只是同一账户的执行后描述切片，未重新起账，也非样本外）：

|角色/切片|起止与会话分母|现金均重|载体平均权重|费用CNY|绝对净贡献最大占比|
|---|---|---:|---|---:|---:|
|cn/full_cohort|2021-07-01—2023-12-29，609日|60.489%|159919.SZ 28.718%；511260.SH 9.161%；510300.SH 0.811%；513100.SH 0.450%；512100.SH 0.247%|1273.40|32.265%|
|cn/new_rule|2021-10-08—2023-12-29，545日|66.438%|159919.SZ 32.090%；511260.SH 0.925%；512100.SH 0.276%；510300.SH 0.271%|1061.40|57.081%|
|deployed/full_cohort|2021-07-01—2023-12-29，609日|9.299%|511260.SH 66.893%；510300.SH 16.982%；512100.SH 3.026%；510880.SH 1.342%；513100.SH 1.186%|2287.77|36.447%|
|deployed/new_rule|2021-10-08—2023-12-29，545日|9.236%|511260.SH 65.436%；510300.SH 18.341%；512100.SH 3.381%；510880.SH 1.499%；513100.SH 0.822%|2075.77|34.785%|
|fixed/full_cohort|2021-07-01—2023-12-29，609日|59.117%|510880.SH 15.078%；159919.SZ 14.933%；511260.SH 9.228%；510300.SH 0.811%；513100.SH 0.450%|1266.86|30.933%|
|fixed/new_rule|2021-10-08—2023-12-29，545日|64.904%|510880.SH 16.848%；159919.SZ 16.687%；511260.SH 1.000%；512100.SH 0.276%；510300.SH 0.271%|1054.86|27.408%|
|information/full_cohort|2021-07-01—2023-12-29，609日|59.727%|159919.SZ 21.958%；511260.SH 9.293%；510880.SH 7.389%；510300.SH 0.811%；513100.SH 0.450%|1530.92|30.112%|
|information/new_rule|2021-10-08—2023-12-29，545日|65.586%|159919.SZ 24.537%；510880.SH 8.257%；511260.SH 1.072%；512100.SH 0.277%；510300.SH 0.271%|1318.92|50.997%|
|matched/full_cohort|2021-07-01—2023-12-29，609日|60.512%|159919.SZ 16.068%；510880.SH 12.489%；511260.SH 9.274%；510300.SH 0.810%；513100.SH 0.450%|1485.22|37.867%|
|matched/new_rule|2021-10-08—2023-12-29，545日|66.463%|159919.SZ 17.955%；510880.SH 13.956%；511260.SH 1.051%；512100.SH 0.276%；510300.SH 0.271%|1273.23|48.973%|
|red/full_cohort|2021-07-01—2023-12-29，609日|61.047%|510880.SH 28.004%；511260.SH 9.291%；510300.SH 0.812%；513100.SH 0.450%；512100.SH 0.247%|1168.35|30.115%|
|red/new_rule|2021-10-08—2023-12-29，545日|67.061%|510880.SH 31.293%；511260.SH 1.069%；512100.SH 0.276%；510300.SH 0.273%|956.36|51.886%|
|short_only/full_cohort|2021-07-01—2023-12-29，609日|59.385%|159919.SZ 18.803%；510880.SH 10.905%；511260.SH 9.275%；510300.SH 0.811%；513100.SH 0.450%|1507.46|37.128%|
|short_only/new_rule|2021-10-08—2023-12-29，545日|65.203%|159919.SZ 21.011%；510880.SH 12.186%；511260.SH 1.052%；512100.SH 0.277%；510300.SH 0.271%|1295.46|50.222%|
|ten/full_cohort|2021-07-01—2023-12-29，609日|7.377%|511260.SH 90.991%；510300.SH 0.812%；513100.SH 0.450%；512100.SH 0.247%；513500.SH 0.124%|408.24|60.593%|
|ten/new_rule|2021-10-08—2023-12-29，545日|7.088%|511260.SH 92.364%；512100.SH 0.276%；510300.SH 0.272%|196.24|75.440%|

贡献占比的分母为各资产原生净损益绝对值之和，绝不是组合净利润；候选与控制贡献差占比的分母是各资产净贡献差绝对值之和。公共asset class缺失时维持unknown；下文仅按冻结计划已声明的载体经济角色解释。原生commission_cny已包含最低费和不利滑点，未重复扣除。

|原四比较|目标事件|有效成交事件|活动收益日|1pp设计功效|80%功效所需年化MDE|活动/差异/功效门|
|---|---:|---:|---:|---:|---:|---|
|deployed:cost|19|16|545|2.498%|10.968%|False|
|deployed:normal|19|16|545|2.722%|9.692%|False|
|matched:cost|12|9|522|2.924%|8.825%|False|
|matched:normal|12|9|522|2.967%|8.666%|False|

目标事件按中央event_blocks_v2；实际成交以signal_date对应，功效仍用原函数。目标数、有效成交数、活动日及独立统计功效不可互换。上表passed仅活动/实际差异/功效；return_gap为最大单日绝对差门，不是年化+1pp收益门，经济收益/Sharpe/风险门另见资格分析。

假设与历史判断：沪深合计冻结margin（不含北交所）最近21个不同已知底层日，rzye>0、rqye>=0，rzmre/rzche finite，最新基础/发布年龄各<=10天。q_s=rqye_s/(rzye_s+rqye_s)，dq=q_latest-q_20obsago；dq>0选RED510880，否则CN159919。matched用sum最近20(rzmre-rzche)/latest_rzye>0选CN否则RED；short_only仅rqye_latest-rqye_20obsago>0选RED否则CN。fixed两腿各半、cn/red/ten单腿。20日共同ready相位、缺值共同Basefallback，符号零按否则处理。构成可因融资分母缩减或融券分子增加，short_only把分母解释与融券余额方向区分，未作外生冲击判断。 沪深合计rqye/(rzye+rqye)构成变化，分子及融资分母均可推动；short_only及netfin直接控制，不称外生融券限制或目标ETF流量。红利保险性只是待检验假设。 精确历史与收益前父校准见plan/SHA；有界检索不证明全历史覆盖。

盈亏来源：共同起始Base回退63日，中途回退9日；形成回退与实际carry/退出不同。普通净年化1.474%、新段资产净损益 510880.SH +1779.87元、512100.SH +761.68元、510300.SH -498.01元、511260.SH -228.57元；cn新段净贡献差159919.SZ +2095.72元、510880.SH +1779.87元、511260.SH -51.99元、512100.SH +26.63元；deployed新段净贡献差511260.SH -1889.48元、510880.SH +1516.75元、512100.SH +1330.91元、515000.SH -768.95元；fixed新段净贡献差510880.SH +1183.93元、159919.SZ +989.45元、512100.SH +47.94元、511260.SH -6.83元；matched新段净贡献差159919.SZ +2967.52元、510880.SH -2262.25元、512100.SH +21.31元、510300.SH -0.77元；red新段净贡献差510880.SH +246.22元、159919.SZ +222.01元、512100.SH +69.24元、510300.SH +3.16元；short_only新段净贡献差159919.SZ -1706.83元、510880.SH -1667.63元、511260.SH +0.00元、510300.SH +0.00元；ten新段净贡献差511260.SH -4065.12元、510880.SH +1779.87元、159919.SZ +222.01元、512100.SH +10.65元。净贡献已含费用，不能再加费用冒充零费反事实，风格/现金/cap/整手同时影响。

风险与阶段：三景波动6.467%/6.477%/6.806%，回撤-10.405%/-13.534%/-10.549%；对matched最差20日2021-12-31—2022-01-28主动日收益和-3.166%。已曝光阶段，非独立确认。各景最强事前静态参照（事后只读排序）normal/ten收益3.119%、候选差-1.645pp；cost/ten收益2.181%、候选差-4.021pp；delay/ten收益3.941%、候选差-3.968pp

费用与两段暴露：normal费用1530.92元、相对matched+45.70元；现金59.727%、成交105笔；cost费用5342.96元、相对matched+174.39元；现金60.060%、成交102笔；delay费用1507.17元、相对matched+25.43元；现金59.835%、成交105笔；information/full_cohort 609日现金59.727%；information/new_rule 545日现金65.586%；matched/full_cohort 609日现金60.512%；matched/new_rule 545日现金66.463%；ten/full_cohort 609日现金7.377%；ten/new_rule 545日现金7.088%；候选源载体无正目标零仓日。原生费用含最低费和不利滑点，3真实成交日期冷却/500小额/2000反转门保持；actual_openNAV/rawopen/整手零仓理由见原账。

控制、参与和资格：cn三景年化差+3.191pp/+2.755pp/+3.042pp；deployed三景年化差+0.851pp/+3.314pp/-1.545pp；fixed三景年化差+1.821pp/+1.389pp/+1.975pp；matched三景年化差+0.591pp/+0.409pp/+0.642pp；red三景年化差+0.440pp/-0.292pp/+0.560pp；short_only三景年化差-2.685pp/-2.584pp/-2.865pp；ten三景年化差-1.645pp/-4.021pp/-3.968pp。沪深合计rqye/(rzye+rqye)构成变化，分子及融资分母均可推动；short_only及netfin直接控制，不称外生融券限制或目标ETF流量。红利保险性只是待检验假设。。原四活动/差异/功效：deployed:cost目标19/有效16/活动545日、1pp功效2.498%、活动/差异/功效passed=False；deployed:normal目标19/有效16/活动545日、1pp功效2.722%、活动/差异/功效passed=False；matched:cost目标12/有效9/活动522日、1pp功效2.924%、活动/差异/功效passed=False；matched:normal目标12/有效9/活动522日、1pp功效2.967%、活动/差异/功效passed=False。return_gap是最大单日绝对差，不是年化1pp。独立经济门：cn:普通{'annual_return_plus1pp': True, 'sharpe_plus0p1': True, 'volatility_noninferior': True, 'drawdown_noninferior': True}、成本延迟{'cost': {'positive_return_gap': True, 'volatility_noninferior': True, 'drawdown_noninferior': True}, 'delay': {'positive_return_gap': True, 'volatility_noninferior': True, 'drawdown_noninferior': True}}；deployed:普通{'annual_return_plus1pp': False, 'sharpe_plus0p1': True, 'volatility_noninferior': True, 'drawdown_noninferior': True}、成本延迟{'cost': {'positive_return_gap': True, 'volatility_noninferior': True, 'drawdown_noninferior': True}, 'delay': {'positive_return_gap': False, 'volatility_noninferior': True, 'drawdown_noninferior': False}}；fixed:普通{'annual_return_plus1pp': True, 'sharpe_plus0p1': True, 'volatility_noninferior': False, 'drawdown_noninferior': False}、成本延迟{'cost': {'positive_return_gap': True, 'volatility_noninferior': False, 'drawdown_noninferior': True}, 'delay': {'positive_return_gap': True, 'volatility_noninferior': False, 'drawdown_noninferior': True}}；matched:普通{'annual_return_plus1pp': False, 'sharpe_plus0p1': False, 'volatility_noninferior': False, 'drawdown_noninferior': False}、成本延迟{'cost': {'positive_return_gap': True, 'volatility_noninferior': False, 'drawdown_noninferior': False}, 'delay': {'positive_return_gap': True, 'volatility_noninferior': False, 'drawdown_noninferior': False}}；red:普通{'annual_return_plus1pp': False, 'sharpe_plus0p1': False, 'volatility_noninferior': False, 'drawdown_noninferior': True}、成本延迟{'cost': {'positive_return_gap': False, 'volatility_noninferior': False, 'drawdown_noninferior': True}, 'delay': {'positive_return_gap': True, 'volatility_noninferior': False, 'drawdown_noninferior': True}}；short_only:普通{'annual_return_plus1pp': False, 'sharpe_plus0p1': False, 'volatility_noninferior': False, 'drawdown_noninferior': True}、成本延迟{'cost': {'positive_return_gap': False, 'volatility_noninferior': False, 'drawdown_noninferior': True}, 'delay': {'positive_return_gap': False, 'volatility_noninferior': False, 'drawdown_noninferior': True}}；ten:普通{'annual_return_plus1pp': False, 'sharpe_plus0p1': False, 'volatility_noninferior': False, 'drawdown_noninferior': False}、成本延迟{'cost': {'positive_return_gap': False, 'volatility_noninferior': False, 'drawdown_noninferior': False}, 'delay': {'positive_return_gap': False, 'volatility_noninferior': False, 'drawdown_noninferior': False}}。动态候选：information:cost买40笔/映射持有536日/主导切换10次/组通过True；information:delay买43笔/映射持有535日/主导切换10次/组通过True；information:normal买43笔/映射持有536日/主导切换10次/组通过True。T2没有额外算有效事件/功效，源可用日/目标事件/成交/持仓切换分母分开，fixed holding按冻结声明。

研究决策：新增精确机制对matched三景均正，各景最强事前静态参照（事后只读排序）normal/ten收益3.119%、候选差-1.645pp；cost/ten收益2.181%、候选差-4.021pp；delay/ten收益3.941%、候选差-3.968pp。私有动态组按收益前声明实际实现。四组活动/差异/功效全部通过=False；必要经济收益/Sharpe/风险门全部通过=False。历史PIT/开盘容量/未来确认未齐，每日部署替代资格=False。 旧净融资流负毛且多费，本次金额构成对netfin与short_only的三景差分别+0.591pp/+0.409pp/+0.642pp和-2.685pp/-2.584pp/-2.865pp；不能把构成增量全部解释为融券分子或政策。 最小重开：dq选择不能胜净融资流/分子only/固定强配置，或缺少真实CN与RED新买/实持/切换，关闭本实现；不把分母推动称外生融券约束。最小重开须独立未曝光余额组成与可验证载体风险机制，原净账户失败不以理论故事豁免。 不收益后换符号/窗口；完整负结果关闭本精确实现，不关闭全家族。 全部24角色路径，ready537/fallback72形成日、采用更新28，均不冒充独立干预。

历史PIT/首发版本、精确开盘容量及未来确认缺口保留；合法描述性账户不自动获得正式替代资格。原研究卡、中央结果与账户bundle按SHA追溯。
