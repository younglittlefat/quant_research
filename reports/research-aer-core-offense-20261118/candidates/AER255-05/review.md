# AER255-05 RISKSHARE：八周期比较完成，两腿预算价值有条件，替代资格未过

七个独立年度与连续账户的普通、成本、延迟比较均完成，必要300新买及债金holding检查通过；八格原判均为insufficient_effective_sample，部署与full_candidate_replay_allowed仍false。普通相对constant仅2020落后，相对独立core领先的年度为2020/2024/2025；连续普通及成本仍输core。2024是三情景均胜两个简单控制的强正例，2025对constant优势在延迟下翻转，2026高cash与债仅50个对齐持有日揭示实际实现限制。风险预算须精确解释：未绑定20%上限、同采用日协方差和连续目标权重时，两聚合腿Euler风险贡献相等；不保证三个底层ETF、后续协方差或实际整手/现金路径等风险。2026对constant的开发功效/MDE已通过，失败在活动/有效干预，对Base仍有功效失败；不能把八格标签都解释为功效不足。保留真实Base，正面配置价值、机制增量与完整替代资格分列；不启动新轮。

## AER255-05 continuous

### hypothesis

收益前冻结variant：C=.9TEN+.1GOLD，以63会话sC、sE构造u=min(.2,sC/(sC+sE))，任一<=1e-14则u=0，raw=(1-u)C+uE，每20会话更新，另以自身daily active-union/Base Cov63 cap缩放。未绑定20%上限且同采用日Cov、连续权重时，两聚合腿Euler方差贡献相等，交叉项在贡献差中相消；同日共同比例lambda也同比例缩放。上限绑定、后续Cov变化、三个底层ETF或实际整手/现金/成交路径不保证等贡献，不能称逐日实际持仓风险平价。constant原始20%单300同步候选就绪，core有自身63日门，各自lambda不同。连续账户在2020-04-09信号、04-10首次执行，缺少最初63日历史时现金；core保持自身63日门，constant同步本候选。每日风险cap使真实决策/交易远多于raw20日更新，不能称每日风险贡献相等。

### pnl_drivers

原账户普通净instrument PnL：510300.SH +3950.21元；511260.SH +4857.27元；518880.SH +3297.68元。这是全cohort原生净贡献，已包含执行费用，不能再扣commission；Root54个普通角色PnL/NAV核对通过，角色观察数不是独立样本数。债券为最大正贡献，其次300与黄金；相对constant债券平均持仓49.6749%对39.6935%，股票10.2850%对13.1392%，改善包含更多债金与不同cash/gross的配置效应。 配置贡献、实际持仓时点与预算公式的因果增量分列，不把单个资产利润排名或较低平均权益直接当作机制证据。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度：候选3.3358%/2.6792%/2.8654%，Base 7.1649%/9.7788%/15.2590%，constant 2.7737%/2.9512%/4.4319%，core 3.3752%/2.1851%/3.1430%。相对constant最坏20会话窗2022-05-31至2022-06-28日主动收益之和-1.3547%；相对core为2022-02-16至2022-03-15、-1.6095%，都不是复合区间回报。相对constant坏窗2022-05-31至06-28，06-02 raw u=8.6662%、lambda=.68249，而constant为20%/.38745；实际股票端点约5.46%/6.01%。相对core坏窗02-16至03-15仍持有约11.38%/9.93%股票，展示参与的阶段代价；两条路径不能隔离出因果收益。

### cost_and_exposure

候选普通/成本/延迟年化3.3358%/2.6669%/3.3428%；对constant年化差+0.5621pp/+1.0435pp/+0.8941pp，对core差-0.0393pp/-0.3491pp/+0.0112pp。原生commission普通/成本/延迟1857.94/5023.72/1917.02元，非零成交273/264/279笔；费用含最低佣金及不利滑点，压力会改变资金/交易路径，收益差不是单独再扣费用。全cohort平均cash候选33.8984%、constant 42.2687%、core 29.9294%，并非同已实现风险或总仓位。普通订单原因计数{"policy_below_min_notional": 580, "policy_adjacent_reversal_cooldown": 488, "filled": 273}；最小成交额、100份整手、反向交易冷却、风险cap及预热现金共同约束实际配置，raw低频不能代表实际少换手。末段股票买单多次被冷却拦截，11/17才成交600份；因此现金/目标偏差不能只怪整手。

### controls_and_qualification

300的new_trade新买普通/成本/延迟为43/45/41笔，对齐持有1595/1595/1594日，债金holding三情景均passed；没有风格组合同，也不适用02/04零触发授权。normal对constant目标/有效干预69/32，对Base 77/39，不可拿总成交单或raw变化替代。normal对constant开发功效49.1390%、MDE1.3889%；对Base功效2.3752%。这些开发规划不等于晋级功效认证。 原失败子项原样分列：control:constant_attack:cost=[development_mde,development_power]；control:constant_attack:normal=[development_mde,development_power]；deployed:cost=[development_mde,development_power]；deployed:normal=[development_mde,development_power]。附加旧fixed/TEN普通年化8.7690%/8.4700%，仍沿原Base预热与44列风险定义，不能当新的独立core或把其预热成绩归给本策略。 return_gap仅最大日绝对主动收益差，不是年化净收益+1pp认证。原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认及switch限制未因描述性完整而通过。

### decision

连续相对constant三情景收益差为正，且风险较低，是有限配置价值；但普通与成本收益低于独立core，延迟仅略高core，普通Sharpe也低于core。该证据削弱稳定进攻净增量主张，不否认两腿Euler数学等价。 本格完成描述性交付、保留variant分类和原失败，不修改金融定义/必要资产或原门。当前保留Base；数学两腿等价、实际可执行性和经济净增量分别判断。若未来另获授权，只有事前固定且能区分预算效应与cash/风险/成本解释的最小检验及原独立确认/PIT/容量补证才可重开；现在不启动新轮，重看同窗不产生新样本。

账户结果 SHA 2f947dc654ea99572505cd5a3a7dd07f420955bc282de65ea8275e726d3654e9

## AER255-05 cash_start_2020

### hypothesis

收益前冻结variant：C=.9TEN+.1GOLD，以63会话sC、sE构造u=min(.2,sC/(sC+sE))，任一<=1e-14则u=0，raw=(1-u)C+uE，每20会话更新，另以自身daily active-union/Base Cov63 cap缩放。未绑定20%上限且同采用日Cov、连续权重时，两聚合腿Euler方差贡献相等，交叉项在贡献差中相消；同日共同比例lambda也同比例缩放。上限绑定、后续Cov变化、三个底层ETF或实际整手/现金/成交路径不保证等贡献，不能称逐日实际持仓风险平价。constant原始20%单300同步候选就绪，core有自身63日门，各自lambda不同。2020独立5万元空仓，从04-09/10采用；不借用Base预热。候选与两个主要控制均有自身合法历史门，较Base更晚参与的机会成本必须保留。

### pnl_drivers

原账户普通净instrument PnL：510300.SH +3021.25元；511260.SH -1160.34元；518880.SH +171.26元。这是全cohort原生净贡献，已包含执行费用，不能再扣commission；Root54个普通角色PnL/NAV核对通过，角色观察数不是独立样本数。300收益抵消债券损失，股票是本年正收益主因；候选比恒定20%股票平均权重更低，未取得更高净收益，不能将风险分工视为收益增强保证。 配置贡献、实际持仓时点与预算公式的因果增量分列，不把单个资产利润排名或较低平均权益直接当作机制证据。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度：候选4.2180%/3.5278%/1.5655%，Base 35.7150%/14.6673%/8.3600%，constant 5.4454%/3.6368%/1.3933%，core -1.5277%/2.8254%/3.1430%。相对constant最坏20会话窗2020-06-17至2020-07-16日主动收益之和-0.5789%；相对core为2020-08-31至2020-09-25、-0.9553%，都不是复合区间回报。本年三情景均赢core而输constant；普通回撤幅度1.5655%还略高于constant1.3933%，并非降低原始权益就必然改善全部风险指标。Base普通年化35.7150%远高于候选，低风险伴随明显机会成本。

### cost_and_exposure

候选普通/成本/延迟年化4.2180%/3.8890%/4.1161%；对constant年化差-1.2274pp/-1.0462pp/-1.2536pp，对core差+5.7457pp/+5.9534pp/+5.7209pp。原生commission普通/成本/延迟107.93/266.35/111.19元，非零成交17/17/17笔；费用含最低佣金及不利滑点，压力会改变资金/交易路径，收益差不是单独再扣费用。全cohort平均cash候选37.3726%、constant 38.3036%、core 36.5160%，并非同已实现风险或总仓位。普通订单原因计数{"policy_below_min_notional": 42, "policy_adjacent_reversal_cooldown": 32, "filled": 17}；最小成交额、100份整手、反向交易冷却、风险cap及预热现金共同约束实际配置，raw低频不能代表实际少换手。新规则期是本原5万元账户的解释切片，不重置NAV；独立年度没有缩放连续净值或借用另一账户资金。

### controls_and_qualification

300的new_trade新买普通/成本/延迟为5/5/4笔，对齐持有179/179/178日，债金holding三情景均passed；没有风格组合同，也不适用02/04零触发授权。normal对constant目标/有效干预7/4，对Base 10/8，不可拿总成交单或raw变化替代。normal对constant开发功效39.9208%、MDE1.5524%；对Base功效1.4545%。这些开发规划不等于晋级功效认证。 原失败子项原样分列：control:constant_attack:cost=[development_mde,development_power,effective_interventions,interventions]；control:constant_attack:normal=[development_mde,development_power,effective_interventions,interventions]；deployed:cost=[development_mde,development_power,effective_interventions,interventions]；deployed:normal=[development_mde,development_power,effective_interventions,interventions]。2020附加旧fixed/TEN无source-ready，按原role_scope显式缺席；不伪造旧控制账户，也不把该缺席当新候选失败。 return_gap仅最大日绝对主动收益差，不是年化净收益+1pp认证。原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认及switch限制未因描述性完整而通过。

### decision

2020增强了保留进攻腿可以改善纯核心的线索，却直接削弱本风险分工优于固定20%的主张。较低费用不能消除三情景均落后constant的反例；本实现只作描述性结果，不升级替代。 本格完成描述性交付、保留variant分类和原失败，不修改金融定义/必要资产或原门。当前保留Base；数学两腿等价、实际可执行性和经济净增量分别判断。若未来另获授权，只有事前固定且能区分预算效应与cash/风险/成本解释的最小检验及原独立确认/PIT/容量补证才可重开；现在不启动新轮，重看同窗不产生新样本。

账户结果 SHA 6eafc90a77078e0deae8310ba3836e9f82e9d6d7c2bcc6351bab26ffe8596691

## AER255-05 cash_start_2021

### hypothesis

收益前冻结variant：C=.9TEN+.1GOLD，以63会话sC、sE构造u=min(.2,sC/(sC+sE))，任一<=1e-14则u=0，raw=(1-u)C+uE，每20会话更新，另以自身daily active-union/Base Cov63 cap缩放。未绑定20%上限且同采用日Cov、连续权重时，两聚合腿Euler方差贡献相等，交叉项在贡献差中相消；同日共同比例lambda也同比例缩放。上限绑定、后续Cov变化、三个底层ETF或实际整手/现金/成交路径不保证等贡献，不能称逐日实际持仓风险平价。constant原始20%单300同步候选就绪，core有自身63日门，各自lambda不同。2021从01-04/05在新空账户生效，读取起账前既有历史。09-07至09-14六会话active Base风险历史未齐，按原安全规则现金，恢复不移动20日相位；不得把该过程记作预测成功或Base fallback。

### pnl_drivers

原账户普通净instrument PnL：510300.SH -96.86元；511260.SH +1462.34元；518880.SH -430.13元。这是全cohort原生净贡献，已包含执行费用，不能再扣commission；Root54个普通角色PnL/NAV核对通过，角色观察数不是独立样本数。主要由债券正贡献抵消股票及黄金负贡献；相对constant更少股票、更多债券及更低cash共同改变收益，不能把全部差额归为等风险预算本身。 配置贡献、实际持仓时点与预算公式的因果增量分列，不把单个资产利润排名或较低平均权益直接当作机制证据。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度：候选1.9407%/2.2223%/1.6610%，Base -9.0716%/12.0161%/13.8242%，constant 0.5408%/2.7646%/1.9495%，core 3.5960%/1.9711%/1.2348%。相对constant最坏20会话窗2021-01-18至2021-02-19日主动收益之和-0.6564%；相对core为2021-07-01至2021-07-28、-1.1913%，都不是复合区间回报。普通、成本、延迟均胜constant且其普通波动/回撤较低，但三情景均落后core，普通风险也高于core。候选抵御了更高权益控制的弱势，却没有胜过不加权益的简单配置。

### cost_and_exposure

候选普通/成本/延迟年化1.9407%/0.4294%/1.3812%；对constant年化差+1.3999pp/+2.7192pp/+2.3124pp，对core差-1.6554pp/-2.3148pp/-1.7521pp。原生commission普通/成本/延迟439.35/1161.38/410.32元，非零成交66/62/61笔；费用含最低佣金及不利滑点，压力会改变资金/交易路径，收益差不是单独再扣费用。全cohort平均cash候选32.3077%、constant 44.5922%、core 19.2870%，并非同已实现风险或总仓位。普通订单原因计数{"policy_adjacent_reversal_cooldown": 91, "policy_below_min_notional": 73, "filled": 66}；最小成交额、100份整手、反向交易冷却、风险cap及预热现金共同约束实际配置，raw低频不能代表实际少换手。新规则期是本原5万元账户的解释切片，不重置NAV；独立年度没有缩放连续净值或借用另一账户资金。

### controls_and_qualification

300的new_trade新买普通/成本/延迟为9/9/9笔，对齐持有236/236/235日，债金holding三情景均passed；没有风格组合同，也不适用02/04零触发授权。normal对constant目标/有效干预12/5，对Base 12/7，不可拿总成交单或raw变化替代。normal对constant开发功效12.8196%、MDE2.7864%；对Base功效2.0145%。这些开发规划不等于晋级功效认证。 原失败子项原样分列：control:constant_attack:cost=[development_mde,development_power,effective_interventions]；control:constant_attack:normal=[development_mde,development_power,effective_interventions]；deployed:cost=[development_mde,development_power,effective_interventions]；deployed:normal=[development_mde,development_power,effective_interventions]。附加旧fixed/TEN普通年化1.9801%/2.2522%，仍沿原Base预热与44列风险定义，不能当新的独立core或把其预热成绩归给本策略。 return_gap仅最大日绝对主动收益差，不是年化净收益+1pp认证。原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认及switch限制未因描述性完整而通过。

### decision

2021支持该配置比恒定进攻防守更好，但债券驱动与core机会成本限制机制增量归因。12个目标事件并不等于足够有效干预；不因正收益或Euler关系正确而通过原科学门。 本格完成描述性交付、保留variant分类和原失败，不修改金融定义/必要资产或原门。当前保留Base；数学两腿等价、实际可执行性和经济净增量分别判断。若未来另获授权，只有事前固定且能区分预算效应与cash/风险/成本解释的最小检验及原独立确认/PIT/容量补证才可重开；现在不启动新轮，重看同窗不产生新样本。

账户结果 SHA 05768428451946b76933bea4d4df13971093c63953aecbc8beda3d8b0c2e5193

## AER255-05 cash_start_2022

### hypothesis

收益前冻结variant：C=.9TEN+.1GOLD，以63会话sC、sE构造u=min(.2,sC/(sC+sE))，任一<=1e-14则u=0，raw=(1-u)C+uE，每20会话更新，另以自身daily active-union/Base Cov63 cap缩放。未绑定20%上限且同采用日Cov、连续权重时，两聚合腿Euler方差贡献相等，交叉项在贡献差中相消；同日共同比例lambda也同比例缩放。上限绑定、后续Cov变化、三个底层ETF或实际整手/现金/成交路径不保证等贡献，不能称逐日实际持仓风险平价。constant原始20%单300同步候选就绪，core有自身63日门，各自lambda不同。2022从01-04/05起效，63日自身波动分工没有负动量退出条件；股票在弱阶段继续实际持有是原经济定义，不能在看结果后加入趋势开关或改为零触发。

### pnl_drivers

原账户普通净instrument PnL：510300.SH -1327.66元；511260.SH +452.40元；518880.SH +228.39元。这是全cohort原生净贡献，已包含执行费用，不能再扣commission；Root54个普通角色PnL/NAV核对通过，角色观察数不是独立样本数。股票损失约1328元，债券与黄金正贡献不足以抵消；降低权益平均权重较constant只带来很小普通收益改善。数学风险预算不等同于避免负收益资产。 配置贡献、实际持仓时点与预算公式的因果增量分列，不把单个资产利润排名或较低平均权益直接当作机制证据。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度：候选-1.3468%/2.3018%/2.3477%，Base -0.2093%/6.4845%/8.5104%，constant -1.4496%/2.6589%/2.8400%，core 2.7718%/2.0482%/0.9872%。相对constant最坏20会话窗2022-05-31至2022-06-28日主动收益之和-1.2908%；相对core为2022-02-16至2022-03-15、-1.4761%，都不是复合区间回报。三情景均落后core；普通候选-1.3468%略胜constant-1.4496%，但输Base-0.2093%和core+2.7718%，成本-1.6675%仍为负。坏窗保留股票参与的下行代价及较低权益在随后阶段落后constant的双面取舍。

### cost_and_exposure

候选普通/成本/延迟年化-1.3468%/-1.6675%/-0.9050%；对constant年化差+0.1028pp/+1.3396pp/+0.4039pp，对core差-4.1187pp/-4.3154pp/-3.7123pp。原生commission普通/成本/延迟196.17/406.33/185.91元，非零成交30/21/28笔；费用含最低佣金及不利滑点，压力会改变资金/交易路径，收益差不是单独再扣费用。全cohort平均cash候选26.1765%、constant 43.1938%、core 20.7161%，并非同已实现风险或总仓位。普通订单原因计数{"policy_below_min_notional": 147, "policy_adjacent_reversal_cooldown": 77, "filled": 30}；最小成交额、100份整手、反向交易冷却、风险cap及预热现金共同约束实际配置，raw低频不能代表实际少换手。新规则期是本原5万元账户的解释切片，不重置NAV；独立年度没有缩放连续净值或借用另一账户资金。

### controls_and_qualification

300的new_trade新买普通/成本/延迟为5/5/4笔，对齐持有241/241/240日，债金holding三情景均passed；没有风格组合同，也不适用02/04零触发授权。normal对constant目标/有效干预11/9，对Base 12/7，不可拿总成交单或raw变化替代。normal对constant开发功效4.0745%、MDE6.1747%；对Base功效1.6027%。这些开发规划不等于晋级功效认证。 原失败子项原样分列：control:constant_attack:cost=[development_mde,development_power,effective_interventions,interventions]；control:constant_attack:normal=[development_mde,development_power,effective_interventions,interventions]；deployed:cost=[development_mde,development_power,effective_interventions]；deployed:normal=[development_mde,development_power,effective_interventions]。附加旧fixed/TEN普通年化2.7718%/2.4335%，仍沿原Base预热与44列风险定义，不能当新的独立core或把其预热成绩归给本策略。 return_gap仅最大日绝对主动收益差，不是年化净收益+1pp认证。原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认及switch限制未因描述性完整而通过。

### decision

2022是有实际参与而组合净收益失败的证据，不是未实现或未触发。保留比constant少亏的配置价值，拒绝把它称为相对core稳健增益；原公式、资产和门不改。 本格完成描述性交付、保留variant分类和原失败，不修改金融定义/必要资产或原门。当前保留Base；数学两腿等价、实际可执行性和经济净增量分别判断。若未来另获授权，只有事前固定且能区分预算效应与cash/风险/成本解释的最小检验及原独立确认/PIT/容量补证才可重开；现在不启动新轮，重看同窗不产生新样本。

账户结果 SHA e797dc39e5208092efe597cefbe96100fff59868a94ec9bde88f5d389c98e545

## AER255-05 cash_start_2023

### hypothesis

收益前冻结variant：C=.9TEN+.1GOLD，以63会话sC、sE构造u=min(.2,sC/(sC+sE))，任一<=1e-14则u=0，raw=(1-u)C+uE，每20会话更新，另以自身daily active-union/Base Cov63 cap缩放。未绑定20%上限且同采用日Cov、连续权重时，两聚合腿Euler方差贡献相等，交叉项在贡献差中相消；同日共同比例lambda也同比例缩放。上限绑定、后续Cov变化、三个底层ETF或实际整手/现金/成交路径不保证等贡献，不能称逐日实际持仓风险平价。constant原始20%单300同步候选就绪，core有自身63日门，各自lambda不同。2023从01-03/04独立起账，raw按20会话更新预算，daily cap另算。年初u=12.0772%、lambda=1，末u=9.8730%、lambda=.75193，说明它是动态预算及风险上限的组合，不是固定低权益控制。

### pnl_drivers

原账户普通净instrument PnL：510300.SH -714.26元；511260.SH +991.30元；518880.SH +552.73元。这是全cohort原生净贡献，已包含执行费用，不能再扣commission；Root54个普通角色PnL/NAV核对通过，角色观察数不是独立样本数。债金贡献支撑收益，300为负；相对constant候选股票净损失反而更大，而债金贡献更高。平均权益更低不证明股票损失总会更小，实际持仓路径和执行约束不可忽略。 配置贡献、实际持仓时点与预算公式的因果增量分列，不把单个资产利润排名或较低平均权益直接当作机制证据。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度：候选1.7287%/1.5992%/1.4887%，Base 12.0888%/6.7346%/3.5146%，constant 0.5320%/1.9148%/2.1340%，core 4.2148%/1.3052%/0.9295%。相对constant最坏20会话窗2023-01-04至2023-02-07日主动收益之和-0.4095%；相对core为2023-07-31至2023-08-25、-0.9500%，都不是复合区间回报。三情景均胜constant且普通风险更低，但三情景均落后core；普通1.7287%对core4.2148%、Base12.0888%。正的constant差额不足以证明进攻优于简单核心。

### cost_and_exposure

候选普通/成本/延迟年化1.7287%/1.2483%/1.6586%；对constant年化差+1.1967pp/+1.6915pp/+1.5022pp，对core差-2.4861pp/-2.6546pp/-2.4681pp。原生commission普通/成本/延迟200.14/480.08/195.05元，非零成交29/25/28笔；费用含最低佣金及不利滑点，压力会改变资金/交易路径，收益差不是单独再扣费用。全cohort平均cash候选23.8628%、constant 38.4053%、core 25.1571%，并非同已实现风险或总仓位。普通订单原因计数{"policy_below_min_notional": 128, "policy_adjacent_reversal_cooldown": 67, "filled": 29}；最小成交额、100份整手、反向交易冷却、风险cap及预热现金共同约束实际配置，raw低频不能代表实际少换手。新规则期是本原5万元账户的解释切片，不重置NAV；独立年度没有缩放连续净值或借用另一账户资金。

### controls_and_qualification

300的new_trade新买普通/成本/延迟为6/5/6笔，对齐持有241/241/240日，债金holding三情景均passed；没有风格组合同，也不适用02/04零触发授权。normal对constant目标/有效干预11/5，对Base 11/5，不可拿总成交单或raw变化替代。normal对constant开发功效14.8864%、MDE2.5690%；对Base功效1.6850%。这些开发规划不等于晋级功效认证。 原失败子项原样分列：control:constant_attack:cost=[development_mde,development_power,effective_interventions,interventions]；control:constant_attack:normal=[development_mde,development_power,effective_interventions,interventions]；deployed:cost=[development_mde,development_power,effective_interventions,interventions]；deployed:normal=[development_mde,development_power,effective_interventions,interventions]。附加旧fixed/TEN普通年化4.2148%/4.2516%，仍沿原Base预热与44列风险定义，不能当新的独立core或把其预热成绩归给本策略。 return_gap仅最大日绝对主动收益差，不是年化净收益+1pp认证。原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认及switch限制未因描述性完整而通过。

### decision

2023增强了该配置优于更高权益控制的证据，削弱进攻腿带来净增量的主张。收益主要来自债金，更简单core仍强；本年目标和实际有效干预均不足，不另造通过口径。 本格完成描述性交付、保留variant分类和原失败，不修改金融定义/必要资产或原门。当前保留Base；数学两腿等价、实际可执行性和经济净增量分别判断。若未来另获授权，只有事前固定且能区分预算效应与cash/风险/成本解释的最小检验及原独立确认/PIT/容量补证才可重开；现在不启动新轮，重看同窗不产生新样本。

账户结果 SHA a8cb7225348d3ca68ab90151d2205530b4bb06bcd665aac8c864ce4899c18b66

## AER255-05 cash_start_2024

### hypothesis

收益前冻结variant：C=.9TEN+.1GOLD，以63会话sC、sE构造u=min(.2,sC/(sC+sE))，任一<=1e-14则u=0，raw=(1-u)C+uE，每20会话更新，另以自身daily active-union/Base Cov63 cap缩放。未绑定20%上限且同采用日Cov、连续权重时，两聚合腿Euler方差贡献相等，交叉项在贡献差中相消；同日共同比例lambda也同比例缩放。上限绑定、后续Cov变化、三个底层ETF或实际整手/现金/成交路径不保证等贡献，不能称逐日实际持仓风险平价。constant原始20%单300同步候选就绪，core有自身63日门，各自lambda不同。2024从01-02/03独立起账。08-29 receipt出现raw u=.2且对应sC=.00171736、sE=.00651008，上限已约束原波动比；不能把本年每次采用都称为两腿等贡献。

### pnl_drivers

原账户普通净instrument PnL：510300.SH +2244.92元；511260.SH +2836.43元；518880.SH +998.35元。这是全cohort原生净贡献，已包含执行费用，不能再扣commission；Root54个普通角色PnL/NAV核对通过，角色观察数不是独立样本数。债券、股票、黄金均正贡献，债券最大，股票也实质参与；相对constant债券平均持仓58.2242%对38.0829%、cash22.8108%对43.4129%，较高债金参与是重要竞争解释。 配置贡献、实际持仓时点与预算公式的因果增量分列，不把单个资产利润排名或较低平均权益直接当作机制证据。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度：候选12.6925%/3.3985%/1.0273%，Base 1.3081%/5.2010%/5.5287%，constant 8.8778%/3.4200%/1.2595%，core 9.0911%/2.3982%/1.1528%。相对constant最坏20会话窗2024-07-19至2024-08-15日主动收益之和-0.3380%；相对core为2024-08-19至2024-09-13、-1.1993%，都不是复合区间回报。这是强正例：三情景均胜constant与core，普通年化12.6925%/回撤幅度1.0273%；但普通波动3.3985%仍高于core2.3982%，Sharpe3.5338略低于core3.6409。收益领先不等于同风险效率认证。

### cost_and_exposure

候选普通/成本/延迟年化12.6925%/12.2175%/11.3637%；对constant年化差+3.8147pp/+3.7828pp/+3.7819pp，对core差+3.6014pp/+3.2403pp/+2.0648pp。原生commission普通/成本/延迟217.31/591.83/257.86元，非零成交34/33/40笔；费用含最低佣金及不利滑点，压力会改变资金/交易路径，收益差不是单独再扣费用。全cohort平均cash候选22.8108%、constant 43.4129%、core 16.8673%，并非同已实现风险或总仓位。普通订单原因计数{"policy_adjacent_reversal_cooldown": 124, "policy_below_min_notional": 105, "filled": 34}；最小成交额、100份整手、反向交易冷却、风险cap及预热现金共同约束实际配置，raw低频不能代表实际少换手。新规则期是本原5万元账户的解释切片，不重置NAV；独立年度没有缩放连续净值或借用另一账户资金。

### controls_and_qualification

300的new_trade新买普通/成本/延迟为8/7/8笔，对齐持有241/241/240日，债金holding三情景均passed；没有风格组合同，也不适用02/04零触发授权。normal对constant目标/有效干预11/7，对Base 13/8，不可拿总成交单或raw变化替代。normal对constant开发功效7.0670%、MDE4.0009%；对Base功效1.9916%。这些开发规划不等于晋级功效认证。 原失败子项原样分列：control:constant_attack:cost=[development_mde,development_power,effective_interventions,interventions]；control:constant_attack:normal=[development_mde,development_power,effective_interventions,interventions]；deployed:cost=[development_mde,development_power,effective_interventions]；deployed:normal=[development_mde,development_power,effective_interventions]。附加旧fixed/TEN普通年化9.2926%/8.9931%，仍沿原Base预热与44列风险定义，不能当新的独立core或把其预热成绩归给本策略。 return_gap仅最大日绝对主动收益差，不是年化净收益+1pp认证。原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认及switch限制未因描述性完整而通过。

### decision

2024增强了该风险分工实现的组合价值线索，必须保留，不能因其他年失败而抹去；它尚不足支持跨年稳健净增量。更高债金持仓、较少cash及股票共同贡献未被隔离，原有效干预与功效仍未通过。 本格完成描述性交付、保留variant分类和原失败，不修改金融定义/必要资产或原门。当前保留Base；数学两腿等价、实际可执行性和经济净增量分别判断。若未来另获授权，只有事前固定且能区分预算效应与cash/风险/成本解释的最小检验及原独立确认/PIT/容量补证才可重开；现在不启动新轮，重看同窗不产生新样本。

账户结果 SHA ca920213ee5251ddab9996f5c10af6fa6167d78c6003850ce35795e04ba61f4a

## AER255-05 cash_start_2025

### hypothesis

收益前冻结variant：C=.9TEN+.1GOLD，以63会话sC、sE构造u=min(.2,sC/(sC+sE))，任一<=1e-14则u=0，raw=(1-u)C+uE，每20会话更新，另以自身daily active-union/Base Cov63 cap缩放。未绑定20%上限且同采用日Cov、连续权重时，两聚合腿Euler方差贡献相等，交叉项在贡献差中相消；同日共同比例lambda也同比例缩放。上限绑定、后续Cov变化、三个底层ETF或实际整手/现金/成交路径不保证等贡献，不能称逐日实际持仓风险平价。constant原始20%单300同步候选就绪，core有自身63日门，各自lambda不同。2025独立账户01-02/03生效，股票新买和债金持有均实际发生。raw从年初u7.8260%到年末16.7841%变化，不是追涨预测信号；同日两腿等贡献条件不能外推到每天实际股票份额。

### pnl_drivers

原账户普通净instrument PnL：510300.SH +1406.86元；511260.SH -222.04元；518880.SH +1666.70元。这是全cohort原生净贡献，已包含执行费用，不能再扣commission；Root54个普通角色PnL/NAV核对通过，角色观察数不是独立样本数。黄金与股票支撑正收益，债券为负；对core的收益增量有实际股票贡献，但对constant股票贡献更低、黄金贡献更高，不能单独认证预算机制的因果优势。 配置贡献、实际持仓时点与预算公式的因果增量分列，不把单个资产利润排名或较低平均权益直接当作机制证据。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度：候选5.9204%/2.8054%/1.1761%，Base 8.1981%/11.2645%/5.7103%，constant 5.8695%/3.0080%/1.3016%，core 3.8474%/2.6314%/1.6583%。相对constant最坏20会话窗2025-06-25至2025-07-22日主动收益之和-0.4874%；相对core为2025-03-10至2025-04-07、-1.9109%，都不是复合区间回报。候选普通5.9204%略胜constant5.8695%，成本相对constant仅+0.0099pp，延迟转为-0.9239pp；对core三情景仍正。普通回撤较core小而波动较高，成本回撤又略差于core，取舍并不单向。

### cost_and_exposure

候选普通/成本/延迟年化5.9204%/4.8236%/5.4879%；对constant年化差+0.0508pp/+0.0099pp/-0.9239pp，对core差+2.0730pp/+1.6483pp/+1.7113pp。原生commission普通/成本/延迟317.89/729.19/304.30元，非零成交43/42/44笔；费用含最低佣金及不利滑点，压力会改变资金/交易路径，收益差不是单独再扣费用。全cohort平均cash候选26.8266%、constant 30.4274%、core 15.7945%，并非同已实现风险或总仓位。普通订单原因计数{"policy_adjacent_reversal_cooldown": 71, "filled": 43, "policy_below_min_notional": 19}；最小成交额、100份整手、反向交易冷却、风险cap及预热现金共同约束实际配置，raw低频不能代表实际少换手。新规则期是本原5万元账户的解释切片，不重置NAV；独立年度没有缩放连续净值或借用另一账户资金。

### controls_and_qualification

300的new_trade新买普通/成本/延迟为9/9/7笔，对齐持有242/242/241日，债金holding三情景均passed；没有风格组合同，也不适用02/04零触发授权。normal对constant目标/有效干预11/8，对Base 12/10，不可拿总成交单或raw变化替代。normal对constant开发功效18.4669%、MDE2.2944%；对Base功效1.6073%。这些开发规划不等于晋级功效认证。 原失败子项原样分列：control:constant_attack:cost=[development_mde,development_power,effective_interventions,interventions]；control:constant_attack:normal=[development_mde,development_power,effective_interventions,interventions]；deployed:cost=[development_mde,development_power,effective_interventions]；deployed:normal=[development_mde,development_power,effective_interventions]。附加旧fixed/TEN普通年化3.8240%/-0.4121%，仍沿原Base预热与44列风险定义，不能当新的独立core或把其预热成绩归给本策略。 return_gap仅最大日绝对主动收益差，不是年化净收益+1pp认证。原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认及switch限制未因描述性完整而通过。

### decision

2025是进攻可能增加核心收益的正线索，也是相对constant优势脆弱的反例；延迟翻转不能省略。保留实现成功、正配置价值和未证实稳健预算净增量三层判断，不因微小ordinary领先升级资格。 本格完成描述性交付、保留variant分类和原失败，不修改金融定义/必要资产或原门。当前保留Base；数学两腿等价、实际可执行性和经济净增量分别判断。若未来另获授权，只有事前固定且能区分预算效应与cash/风险/成本解释的最小检验及原独立确认/PIT/容量补证才可重开；现在不启动新轮，重看同窗不产生新样本。

账户结果 SHA 9ad8b1f8dd5402bdf14ff2123668bab718071c20162e7fbb4be180df907bb37b

## AER255-05 cash_start_2026

### hypothesis

收益前冻结variant：C=.9TEN+.1GOLD，以63会话sC、sE构造u=min(.2,sC/(sC+sE))，任一<=1e-14则u=0，raw=(1-u)C+uE，每20会话更新，另以自身daily active-union/Base Cov63 cap缩放。未绑定20%上限且同采用日Cov、连续权重时，两聚合腿Euler方差贡献相等，交叉项在贡献差中相消；同日共同比例lambda也同比例缩放。上限绑定、后续Cov变化、三个底层ETF或实际整手/现金/成交路径不保证等贡献，不能称逐日实际持仓风险平价。constant原始20%单300同步候选就绪，core有自身63日门，各自lambda不同。2026为01-05至11-17的210会话独立新账，01-06首次执行，收益/波动年化仅针对这个部分年度。02-02、03-10、04-08、05-11采用u=.2，存在上限约束，实际份额又受daily cap与整手/冷却影响。

### pnl_drivers

原账户普通净instrument PnL：510300.SH -471.16元；511260.SH +202.20元；518880.SH -124.00元。这是全cohort原生净贡献，已包含执行费用，不能再扣commission；Root54个普通角色PnL/NAV核对通过，角色观察数不是独立样本数。普通300与黄金为负、债券仅小额正贡献，成本情景三资产净贡献均负。高cash没有避免净亏损；不能用两腿目标风险关系宣称实际利润来源均衡。 配置贡献、实际持仓时点与预算公式的因果增量分列，不把单个资产利润排名或较低平均权益直接当作机制证据。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度：候选-0.9424%/2.5361%/3.1198%，Base -1.1138%/6.7507%/5.3277%，constant -1.0847%/2.6009%/3.2445%，core 1.1214%/2.1819%/2.2609%。相对constant最坏20会话窗2026-08-26至2026-09-22日主动收益之和-0.1338%；相对core为2026-01-07至2026-02-03、-0.9127%，都不是复合区间回报。普通年化-0.9424%略好于constant和Base，但三情景均输core；平均cash79.9131%。债券实际对齐持有仅50日、黄金179日，而股票209日；必要holding检查通过不代表每日债金核心完整实现，原始配置与实际持仓差显著。

### cost_and_exposure

候选普通/成本/延迟年化-0.9424%/-2.5488%/-0.5939%；对constant年化差+0.1423pp/-0.1278pp/+0.1244pp，对core差-2.0638pp/-2.4202pp/-2.2783pp。原生commission普通/成本/延迟313.36/968.70/305.70元，非零成交39/39/38笔；费用含最低佣金及不利滑点，压力会改变资金/交易路径，收益差不是单独再扣费用。全cohort平均cash候选79.9131%、constant 81.7828%、core 63.0139%，并非同已实现风险或总仓位。普通订单原因计数{"policy_below_min_notional": 88, "policy_adjacent_reversal_cooldown": 40, "filled": 39}；最小成交额、100份整手、反向交易冷却、风险cap及预热现金共同约束实际配置，raw低频不能代表实际少换手。新规则期是本原5万元账户的解释切片，不重置NAV；独立年度没有缩放连续净值或借用另一账户资金。

### controls_and_qualification

300的new_trade新买普通/成本/延迟为6/6/6笔，对齐持有209/209/208日，债金holding三情景均passed；没有风格组合同，也不适用02/04零触发授权。normal对constant目标/有效干预5/2，对Base 9/4，不可拿总成交单或raw变化替代。本格constant normal/cost开发功效分别99.9736%/98.1207%，MDE0.5402/0.7135pp，均通过80%/1pp要求；失败是目标事件各5、有效干预2/1。Base对照仍有功效/MDE及活动失败。 原失败子项原样分列：control:constant_attack:cost=[effective_interventions,interventions]；control:constant_attack:normal=[effective_interventions,interventions]；deployed:cost=[development_mde,development_power,effective_interventions,interventions]；deployed:normal=[development_mde,development_power,effective_interventions,interventions]。附加旧fixed/TEN普通年化1.1214%/3.7676%，仍沿原Base预热与44列风险定义，不能当新的独立core或把其预热成绩归给本策略。 return_gap仅最大日绝对主动收益差，不是年化净收益+1pp认证。原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认及switch限制未因描述性完整而通过。

### decision

2026是关键负例：高现金、稀疏债持有及成本后亏损，不能由略胜constant的ordinary差消除。对constant开发功效/MDE已通过但活动未过；准确保留这个例外，仍不认证Base替代或未来确认。 本格完成描述性交付、保留variant分类和原失败，不修改金融定义/必要资产或原门。当前保留Base；数学两腿等价、实际可执行性和经济净增量分别判断。若未来另获授权，只有事前固定且能区分预算效应与cash/风险/成本解释的最小检验及原独立确认/PIT/容量补证才可重开；现在不启动新轮，重看同窗不产生新样本。

账户结果 SHA 9cc4519c90d65ab7197c0271e628530198249a67022d76d14faee08294c9bc0d
