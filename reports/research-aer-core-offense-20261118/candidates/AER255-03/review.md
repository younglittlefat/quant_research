# AER255-03 LEADER：八周期描述性比较完成，未取得替代资格

七个独立年度及连续账户均已完成普通、成本、延迟比较，24项原风格组检查全部通过，全部八格原判仍为insufficient_effective_sample。普通年化相对真实Base领先的年度为2021/2022/2024/2026，相对同池constant_attack领先为2020/2021/2022/2023/2026，相对独立core领先仅2020/2025/2026；这些胜负不能替代功效或晋级门。连续普通2.9192%对constant2.3637%但成本差仅+0.0127pp，三情景都落后独立core。2024对constant/core全面落后、2021成本与延迟翻转、2026高现金且相对core风险更差构成实质反例。保留真实Base，不开放部署；group实现、低风险配置价值和风格选择净增量分别判断。费用、100份整手、最小成交额、反向交易冷却、缺历史现金及每日风险缩放共同影响实际持仓，不能将高现金归于单一原因。

## AER255-03 continuous

### controls_and_qualification

真实Base、主要constant_attack及独立core均保留，group24个跨窗场景检查通过与经济净增量分列。该格normal对constant目标事件59、实际有效干预38；对Base为72/37。normal对constant开发功效15.7554%、80%功效MDE 2.4927%；对Base功效2.3633%。四项normal/cost原开发门均未过，准确失败子项见原facts；return_gap只检查最大绝对日主动收益差，不是+1pp年化净收益达标。事件、组切换、成交单、活动日及独立功效不互相替代。附加旧fixed/TEN普通年化分别8.7690%/8.4700%；它们保持原Base预热与44列风险定义，不是独立core，新机制不能借其预热收益声称成功。 原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认与switch等原限制没有因描述性完整或多数子项通过而取得认证。 本格原评价器具体失败项：{"control:constant_attack:cost": ["development_mde", "development_power"], "control:constant_attack:normal": ["development_mde", "development_power"], "deployed:cost": ["development_mde", "development_power"], "deployed:normal": ["development_mde", "development_power"]}。

### cost_and_exposure

候选年化普通/成本/延迟为2.9192%/1.6147%/2.9013%；对constant相应年化差+0.5555pp/+0.0127pp/+0.3412pp，对core为-0.4559pp/-1.4013pp/-0.4304pp。原生commission普通/成本/延迟2499.29/6538.61/2448.82元，非零成交333/317/325笔；该费用含最低佣金及不利滑点。全cohort平均现金45.0612%，constant 45.7469%、core 29.9294%；并非同已实现风险或同仓位。普通订单原生原因计数为{"policy_adjacent_reversal_cooldown": 714, "policy_below_min_notional": 412, "filled": 333}；20日raw低频与日cap后的真实交易分开，整手、最小成交额、冷却和风险缩放均需保留，不能按费用差单独作因果解释。末日黄金200份买入仍被cooldown拒绝，原始配置有金不等于日日实际持有；统一new_rule切片也不改变core实际04-09起效。

### decision

连续普通相对constant仅+0.5555pp，成本后仅+0.0127pp，且三情景均落后独立core；这削弱了“风格轮动给独立核心增加稳健净收益”的判断。保留低风险配置价值与真实切换事实，不把它升级为时点优势或Base替代。 本格完成描述性交付并保留variant分类；加强的是“实现确有风格切换”的判断，关于稳定净增量仍弱或未知。保留真实Base，不修改原公式/资格，不现在启动新轮。只有另获授权且事前冻结能区分选择效应与现金/风险/成本解释的最小检验，并补齐原独立确认、PIT和容量证据，才构成重开条件；重看同窗不产生新样本。

### hypothesis

本候选为收益前冻结variant：在300/500/880中取完整126会话总收益动量最高者，最高值正时raw权益20%，否则0；其余按90/10债金核心，每20会话更新raw，逐日以自身63会话实际活跃载体与Base并集计算风险上限，未知则现金且无Base fallback。同池constant为始终20%三风格等权、同步候选就绪；独立core保留自身63日时钟。连续账户从2020-07-14信号、07-15执行，之前因126日历史不足现金；独立core账户自身声明为04-09，而summary对所有角色使用07-14/15统一归因窗。这是同一5万元账户切片，不是重新起账。 原group要求跨期至少2个实际资产及真实raw/dominant切换；本格实际3个资产、raw切换29次、dominant切换16次，三情景均passed；这只证明机制发生。

### pnl_drivers

本原账户普通净instrument PnL为510300.SH +1898.62元；510500.SH -269.25元；510880.SH +1780.53元；511260.SH +4691.30元；518880.SH +2368.31元。这些贡献已包含原生执行费用，不能再扣一次commission；Root对54个普通角色的PnL/NAV核对通过。各资产贡献与其实际持仓/现金路径一起解释，不将配置差或绝对利润排名冒充时点因果贡献。债金仍是主要收益来源，500在普通为负、成本下更差而延迟下略正，真实轮动不等于每个leader有效。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度为2.9192%/2.7673%/2.9651%，真实Base为7.1649%/9.7788%/15.2590%；constant为2.3637%/2.4438%/2.7950%，core为3.3752%/2.1851%/3.1430%。对constant最坏20会话窗2024-09-02至2024-10-08保存的日主动收益之和-3.9862%，对core2025-03-19至2025-04-16为-2.6208%；两者均不是复合区间回报。最坏constant窗口2024-09-02至10-08与空权益路径吻合：09-24三个M126均负（300 -4.0594%、500 -12.9230%、880 -0.6213%），raw仍为纯债金；已查9/2、9/23、9/24、9/30、10/8持仓均无权益。core最坏窗内实际持有510500，3/27继续以M126=32.4702%选中它，暴露了追随旧强势的损失路径。

账户结果 SHA 372c2d8c038dd894ae9dd7c3c3d9017012d75a2b570bc963d4f69ea31e588f8d

## AER255-03 cash_start_2020

### controls_and_qualification

真实Base、主要constant_attack及独立core均保留，group24个跨窗场景检查通过与经济净增量分列。该格normal对constant目标事件4、实际有效干预3；对Base为9/6。normal对constant开发功效11.2592%、80%功效MDE 2.9975%；对Base功效1.4385%。四项normal/cost原开发门均未过，准确失败子项见原facts；return_gap只检查最大绝对日主动收益差，不是+1pp年化净收益达标。事件、组切换、成交单、活动日及独立功效不互相替代。旧fixed/TEN本2020独立cohort无source-ready，按冻结role_scope显式缺席；这不伪造旧控制收益，也不使本候选或主要constant/core/Base比较失格。 原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认与switch等原限制没有因描述性完整或多数子项通过而取得认证。 本格原评价器具体失败项：{"control:constant_attack:cost": ["development_mde", "development_power", "effective_interventions", "interventions"], "control:constant_attack:normal": ["development_mde", "development_power", "effective_interventions", "interventions"], "deployed:cost": ["development_mde", "development_power", "effective_interventions", "interventions"], "deployed:normal": ["development_mde", "development_power", "effective_interventions", "interventions"]}。

### cost_and_exposure

候选年化普通/成本/延迟为1.1960%/0.6783%/1.2292%；对constant相应年化差+1.1609pp/+1.0841pp/+1.1404pp，对core为+2.7237pp/+2.7428pp/+2.8340pp。原生commission普通/成本/延迟154.17/412.08/154.17元，非零成交23/23/23笔；该费用含最低佣金及不利滑点。全cohort平均现金60.1450%，constant 60.3045%、core 36.5160%；并非同已实现风险或同仓位。普通订单原生原因计数为{"policy_below_min_notional": 34, "policy_adjacent_reversal_cooldown": 30, "filled": 23}；20日raw低频与日cap后的真实交易分开，整手、最小成交额、冷却和风险缩放均需保留，不能按费用差单独作因果解释。所有年账户独立5万元空仓，未缩放连续净值或借用其资金；new_rule切片仅解释本账户起效，不能重置NAV冒充另一cohort。

### decision

本年对constant三个情景均有正差，对core亦领先，但更晚起效和Base的大幅机会成本限制归因；只增强“此半年实现可运行”的证据，不证明稳定替代。旧fixed/TEN没有source-ready而未执行，保留其来源缺席原事实。 本格完成描述性交付并保留variant分类；加强的是“实现确有风格切换”的判断，关于稳定净增量仍弱或未知。保留真实Base，不修改原公式/资格，不现在启动新轮。只有另获授权且事前冻结能区分选择效应与现金/风险/成本解释的最小检验，并补齐原独立确认、PIT和容量证据，才构成重开条件；重看同窗不产生新样本。

### hypothesis

本候选为收益前冻结variant：在300/500/880中取完整126会话总收益动量最高者，最高值正时raw权益20%，否则0；其余按90/10债金核心，每20会话更新raw，逐日以自身63会话实际活跃载体与Base并集计算风险上限，未知则现金且无Base fallback。同池constant为始终20%三风格等权、同步候选就绪；独立core保留自身63日时钟。2020独立5万元空仓，126日就绪直到07-14/15才采用；core按自身63日时钟提前交易。普通只在300与500间发生一次真实dominant切换，符合跨期至少两资产要求，不需要同时持两风格。 原group要求跨期至少2个实际资产及真实raw/dominant切换；本格实际2个资产、raw切换1次、dominant切换1次，三情景均passed；这只证明机制发生。

### pnl_drivers

本原账户普通净instrument PnL为510300.SH +1042.16元；510500.SH -404.95元；511260.SH +20.58元；518880.SH -81.27元。这些贡献已包含原生执行费用，不能再扣一次commission；Root对54个普通角色的PnL/NAV核对通过。各资产贡献与其实际持仓/现金路径一起解释，不将配置差或绝对利润排名冒充时点因果贡献。300贡献为正、500为负，债金贡献很小；较晚起效避开了core前段损失，也错过Base上涨，不能将时钟差全算给择强。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度为1.1960%/3.1112%/1.8594%，真实Base为35.7150%/14.6673%/8.3600%；constant为0.0351%/2.6656%/1.8431%，core为-1.5277%/2.8254%/3.1430%。对constant最坏20会话窗2020-08-07至2020-09-03保存的日主动收益之和-0.4816%，对core2020-06-30至2020-07-27为-1.1851%；两者均不是复合区间回报。Base普通年化35.7150%，LEADER仅1.1960%，主要机会成本包含采用前长现金期，不能用低回撤消去。相对core最坏窗06-30至07-27跨越本候选起效日；相对core的全年度领先部分含不同起效时钟影响，不能全部归功风格选择。

账户结果 SHA 73d67f62f06945ba1bf2c0317a6e77f2c4c989ef6174eea5db2b434f868b238e

## AER255-03 cash_start_2021

### controls_and_qualification

真实Base、主要constant_attack及独立core均保留，group24个跨窗场景检查通过与经济净增量分列。该格normal对constant目标事件10、实际有效干预9；对Base为11/5。normal对constant开发功效3.6387%、80%功效MDE 6.8948%；对Base功效2.0502%。四项normal/cost原开发门均未过，准确失败子项见原facts；return_gap只检查最大绝对日主动收益差，不是+1pp年化净收益达标。事件、组切换、成交单、活动日及独立功效不互相替代。附加旧fixed/TEN普通年化分别1.9801%/2.2522%；它们保持原Base预热与44列风险定义，不是独立core，新机制不能借其预热收益声称成功。 原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认与switch等原限制没有因描述性完整或多数子项通过而取得认证。 本格原评价器具体失败项：{"control:constant_attack:cost": ["development_mde", "development_power", "effective_interventions", "interventions"], "control:constant_attack:normal": ["development_mde", "development_power", "effective_interventions", "interventions"], "deployed:cost": ["development_mde", "development_power", "effective_interventions", "interventions"], "deployed:normal": ["development_mde", "development_power", "effective_interventions", "interventions"]}。

### cost_and_exposure

候选年化普通/成本/延迟为3.3139%/0.2720%/1.5903%；对constant相应年化差+0.7835pp/-0.3565pp/-0.6901pp，对core为-0.2821pp/-2.4723pp/-1.5430pp。原生commission普通/成本/延迟715.17/2121.86/701.65元，非零成交95/94/94笔；该费用含最低佣金及不利滑点。全cohort平均现金38.1846%，constant 36.1191%、core 19.2870%；并非同已实现风险或同仓位。普通订单原生原因计数为{"policy_adjacent_reversal_cooldown": 111, "filled": 95, "policy_below_min_notional": 41}；20日raw低频与日cap后的真实交易分开，整手、最小成交额、冷却和风险缩放均需保留，不能按费用差单独作因果解释。所有年账户独立5万元空仓，未缩放连续净值或借用其资金；new_rule切片仅解释本账户起效，不能重置NAV冒充另一cohort。

### decision

2021 ordinary收益改善在成本和延迟下翻转，且风险不占优；它削弱可交易净增量假设。真实三风格切换与六日安全现金行为均保留，不把这类真实实现称为机制未触发，也不因实现通过忽略成本失败。 本格完成描述性交付并保留variant分类；加强的是“实现确有风格切换”的判断，关于稳定净增量仍弱或未知。保留真实Base，不修改原公式/资格，不现在启动新轮。只有另获授权且事前冻结能区分选择效应与现金/风险/成本解释的最小检验，并补齐原独立确认、PIT和容量证据，才构成重开条件；重看同窗不产生新样本。

### hypothesis

本候选为收益前冻结variant：在300/500/880中取完整126会话总收益动量最高者，最高值正时raw权益20%，否则0；其余按90/10债金核心，每20会话更新raw，逐日以自身63会话实际活跃载体与Base并集计算风险上限，未知则现金且无Base fallback。同池constant为始终20%三风格等权、同步候选就绪；独立core保留自身63日时钟。读取起账前既有合法历史，01-04信号、01-05开始独立新账户；三个风格均有实际买入/持有，5次真实dominant切换。9/07至9/14六个交易日因active Base风险历史不完整转现金，保持原20日相位后恢复，不是借用Base预热。 原group要求跨期至少2个实际资产及真实raw/dominant切换；本格实际3个资产、raw切换5次、dominant切换5次，三情景均passed；这只证明机制发生。

### pnl_drivers

本原账户普通净instrument PnL为510300.SH -451.80元；510500.SH -233.21元；510880.SH +1522.00元；511260.SH +1158.52元；518880.SH -398.68元。这些贡献已包含原生执行费用，不能再扣一次commission；Root对54个普通角色的PnL/NAV核对通过。各资产贡献与其实际持仓/现金路径一起解释，不将配置差或绝对利润排名冒充时点因果贡献。880与债券抵消300、500及黄金的损失；利润并非由每个股票风格共同贡献。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度为3.3139%/2.9120%/2.3111%，真实Base为-9.0716%/12.0161%/13.8242%；constant为2.5304%/2.2613%/1.5991%，core为3.5960%/1.9711%/1.2348%。对constant最坏20会话窗2021-02-09至2021-03-15保存的日主动收益之和-1.0516%，对core2021-02-22至2021-03-19为-1.6143%；两者均不是复合区间回报。普通胜constant但成本、延迟相对constant变负；候选三情景均落后core。普通最大回撤2.3111%已高于constant1.5991%及core1.2348%，说明规避Base弱市不等于轮动改善简单核心。

账户结果 SHA 786443f61ca6a6a67cdb59f910e216fde5469778b12161cd138a4507cc04f22f

## AER255-03 cash_start_2022

### controls_and_qualification

真实Base、主要constant_attack及独立core均保留，group24个跨窗场景检查通过与经济净增量分列。该格normal对constant目标事件11、实际有效干预7；对Base为11/9。normal对constant开发功效4.6270%、80%功效MDE 5.5127%；对Base功效1.6347%。四项normal/cost原开发门均未过，准确失败子项见原facts；return_gap只检查最大绝对日主动收益差，不是+1pp年化净收益达标。事件、组切换、成交单、活动日及独立功效不互相替代。附加旧fixed/TEN普通年化分别2.7718%/2.4335%；它们保持原Base预热与44列风险定义，不是独立core，新机制不能借其预热收益声称成功。 原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认与switch等原限制没有因描述性完整或多数子项通过而取得认证。 本格原评价器具体失败项：{"control:constant_attack:cost": ["development_mde", "development_power", "effective_interventions", "interventions"], "control:constant_attack:normal": ["development_mde", "development_power", "effective_interventions", "interventions"], "deployed:cost": ["development_mde", "development_power", "effective_interventions", "interventions"], "deployed:normal": ["development_mde", "development_power", "effective_interventions", "interventions"]}。

### cost_and_exposure

候选年化普通/成本/延迟为-0.0233%/-1.5977%/0.0432%；对constant相应年化差+1.8619pp/+1.0808pp/+1.6731pp，对core为-2.7951pp/-4.2457pp/-2.7642pp。原生commission普通/成本/延迟381.17/1133.11/360.18元，非零成交50/50/47笔；该费用含最低佣金及不利滑点。全cohort平均现金32.4306%，constant 43.0583%、core 20.7161%；并非同已实现风险或同仓位。普通订单原生原因计数为{"policy_adjacent_reversal_cooldown": 112, "policy_below_min_notional": 56, "filled": 50}；20日raw低频与日cap后的真实交易分开，整手、最小成交额、冷却和风险缩放均需保留，不能按费用差单独作因果解释。所有年账户独立5万元空仓，未缩放连续净值或借用其资金；new_rule切片仅解释本账户起效，不能重置NAV冒充另一cohort。

### decision

2022支持择强/关闭权益比始终等权进攻少受损，但不支持进攻腿相对core有净增益。500损失被债金收益抵消、成本下转为明显负收益；本年完整负面机制证据保留，不改门或把组切换次数当成功。 本格完成描述性交付并保留variant分类；加强的是“实现确有风格切换”的判断，关于稳定净增量仍弱或未知。保留真实Base，不修改原公式/资格，不现在启动新轮。只有另获授权且事前冻结能区分选择效应与现金/风险/成本解释的最小检验，并补齐原独立确认、PIT和容量证据，才构成重开条件；重看同窗不产生新样本。

### hypothesis

本候选为收益前冻结variant：在300/500/880中取完整126会话总收益动量最高者，最高值正时raw权益20%，否则0；其余按90/10债金核心，每20会话更新raw，逐日以自身63会话实际活跃载体与Base并集计算风险上限，未知则现金且无Base fallback。同池constant为始终20%三风格等权、同步候选就绪；独立core保留自身63日时钟。2022独立新账按既有126日历史立即就绪，实际买入/持有500与880并发生2次dominant切换；这是LEADER相对强度规则，不是本年零触发的单300趋势政策，不适用零触发观察例外。 原group要求跨期至少2个实际资产及真实raw/dominant切换；本格实际2个资产、raw切换8次、dominant切换2次，三情景均passed；这只证明机制发生。

### pnl_drivers

本原账户普通净instrument PnL为510500.SH -1020.27元；510880.SH -31.77元；511260.SH +947.53元；518880.SH +93.34元。这些贡献已包含原生执行费用，不能再扣一次commission；Root对54个普通角色的PnL/NAV核对通过。各资产贡献与其实际持仓/现金路径一起解释，不将配置差或绝对利润排名冒充时点因果贡献。500损失约1020元，债券约948元和少量黄金收益几乎将其抵消，近零组合结果不是股票机制独立成功。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度为-0.0233%/2.1948%/1.6065%，真实Base为-0.2093%/6.4845%/8.5104%；constant为-1.8852%/2.6085%/2.2373%，core为2.7718%/2.0482%/0.9872%。对constant最坏20会话窗2022-05-27至2022-06-24保存的日主动收益之和-0.8066%，对core2022-01-04至2022-02-07为-1.6964%；两者均不是复合区间回报。普通接近平盘(-0.0233%)且胜恒定进攻(-1.8852%)，但core有+2.7718%；成本后LEADER跌至-1.5977%，相对core差-4.2457pp。减少弱市股票损失有配置意义，却没有胜过不加权益的核心。

账户结果 SHA c059773543a1558937d45cbb3bda52d1553affcadfc7c1ff77d102c9d80ac123

## AER255-03 cash_start_2023

### controls_and_qualification

真实Base、主要constant_attack及独立core均保留，group24个跨窗场景检查通过与经济净增量分列。该格normal对constant目标事件12、实际有效干预4；对Base为12/6。normal对constant开发功效4.7135%、80%功效MDE 5.4268%；对Base功效1.6467%。四项normal/cost原开发门均未过，准确失败子项见原facts；return_gap只检查最大绝对日主动收益差，不是+1pp年化净收益达标。事件、组切换、成交单、活动日及独立功效不互相替代。附加旧fixed/TEN普通年化分别4.2148%/4.2516%；它们保持原Base预热与44列风险定义，不是独立core，新机制不能借其预热收益声称成功。 原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认与switch等原限制没有因描述性完整或多数子项通过而取得认证。 本格原评价器具体失败项：{"control:constant_attack:cost": ["development_mde", "development_power", "effective_interventions"], "control:constant_attack:normal": ["development_mde", "development_power", "effective_interventions"], "deployed:cost": ["development_mde", "development_power", "effective_interventions"], "deployed:normal": ["development_mde", "development_power", "effective_interventions"]}。

### cost_and_exposure

候选年化普通/成本/延迟为2.2971%/1.1301%/2.1704%；对constant相应年化差+0.6578pp/-0.1984pp/+0.6158pp，对core为-1.9177pp/-2.7728pp/-1.9563pp。原生commission普通/成本/延迟261.84/786.01/243.00元，非零成交37/40/35笔；该费用含最低佣金及不利滑点。全cohort平均现金34.7242%，constant 33.4541%、core 25.1571%；并非同已实现风险或同仓位。普通订单原生原因计数为{"policy_adjacent_reversal_cooldown": 134, "policy_below_min_notional": 73, "filled": 36, "partial_cash_or_lot_constraint": 1}；20日raw低频与日cap后的真实交易分开，整手、最小成交额、冷却和风险缩放均需保留，不能按费用差单独作因果解释。所有年账户独立5万元空仓，未缩放连续净值或借用其资金；new_rule切片仅解释本账户起效，不能重置NAV冒充另一cohort。

### decision

2023收益主要来自债金，500负贡献；正的ordinary相对constant差没有跨成本保持。保留其有限防守价值，不支持取代更简单core；目标事件刚到12而有效干预不足，不能用机械目标更新宣称证据充足。 本格完成描述性交付并保留variant分类；加强的是“实现确有风格切换”的判断，关于稳定净增量仍弱或未知。保留真实Base，不修改原公式/资格，不现在启动新轮。只有另获授权且事前冻结能区分选择效应与现金/风险/成本解释的最小检验，并补齐原独立确认、PIT和容量证据，才构成重开条件；重看同窗不产生新样本。

### hypothesis

本候选为收益前冻结variant：在300/500/880中取完整126会话总收益动量最高者，最高值正时raw权益20%，否则0；其余按90/10债金核心，每20会话更新raw，逐日以自身63会话实际活跃载体与Base并集计算风险上限，未知则现金且无Base fallback。同池constant为始终20%三风格等权、同步候选就绪；独立core保留自身63日时钟。2023空仓新账从01-03/04起效，500与880实际参与、2次dominant切换。126日择强加正动量过滤与恒定三风格进攻比较，独立core仍按自身时钟运行；原始raw20日更新和每日63日cap分列。 原group要求跨期至少2个实际资产及真实raw/dominant切换；本格实际2个资产、raw切换5次、dominant切换2次，三情景均passed；这只证明机制发生。

### pnl_drivers

本原账户普通净instrument PnL为510500.SH -235.80元；510880.SH +139.12元；511260.SH +861.65元；518880.SH +337.50元。这些贡献已包含原生执行费用，不能再扣一次commission；Root对54个普通角色的PnL/NAV核对通过。各资产贡献与其实际持仓/现金路径一起解释，不将配置差或绝对利润排名冒充时点因果贡献。债券与黄金支撑正收益，500为负，880小幅正贡献；相对恒定进攻的领先不等于进攻优于core。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度为2.2971%/1.5356%/1.2269%，真实Base为12.0888%/6.7346%/3.5146%；constant为1.6392%/1.6522%/1.6413%，core为4.2148%/1.3052%/0.9295%。对constant最坏20会话窗2023-01-04至2023-02-07保存的日主动收益之和-0.7704%，对core2023-04-21至2023-05-23为-1.2808%；两者均不是复合区间回报。普通胜constant，但成本情景相对constant转为-0.1984pp；三情景均落后core，普通core为4.2148%，候选仅2.2971%。候选普通波动/回撤均高于core，说明平稳净值不能证明股票选择提高核心效率。

账户结果 SHA 479b647e33a338e61ed3828f01b30b35fd61205ae39872354bccca279d208e8c

## AER255-03 cash_start_2024

### controls_and_qualification

真实Base、主要constant_attack及独立core均保留，group24个跨窗场景检查通过与经济净增量分列。该格normal对constant目标事件11、实际有效干预7；对Base为12/2。normal对constant开发功效2.6615%、80%功效MDE 9.9984%；对Base功效1.9529%。四项normal/cost原开发门均未过，准确失败子项见原facts；return_gap只检查最大绝对日主动收益差，不是+1pp年化净收益达标。事件、组切换、成交单、活动日及独立功效不互相替代。附加旧fixed/TEN普通年化分别9.2926%/8.9931%；它们保持原Base预热与44列风险定义，不是独立core，新机制不能借其预热收益声称成功。 原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认与switch等原限制没有因描述性完整或多数子项通过而取得认证。 本格原评价器具体失败项：{"control:constant_attack:cost": ["development_mde", "development_power", "effective_interventions", "interventions"], "control:constant_attack:normal": ["development_mde", "development_power", "effective_interventions", "interventions"], "deployed:cost": ["development_mde", "development_power", "effective_interventions"], "deployed:normal": ["development_mde", "development_power", "effective_interventions"]}。

### cost_and_exposure

候选年化普通/成本/延迟为3.0344%/2.3304%/3.5860%；对constant相应年化差-3.1399pp/-3.4135pp/-2.7081pp，对core为-6.0567pp/-6.6467pp/-5.7129pp。原生commission普通/成本/延迟224.49/570.26/204.06元，非零成交35/34/31笔；该费用含最低佣金及不利滑点。全cohort平均现金48.7468%，constant 42.9496%、core 16.8673%；并非同已实现风险或同仓位。普通订单原生原因计数为{"policy_adjacent_reversal_cooldown": 193, "policy_below_min_notional": 41, "filled": 35, "limit_up_proxy_block": 1}；20日raw低频与日cap后的真实交易分开，整手、最小成交额、冷却和风险缩放均需保留，不能按费用差单独作因果解释。所有年账户独立5万元空仓，未缩放连续净值或借用其资金；new_rule切片仅解释本账户起效，不能重置NAV冒充另一cohort。

### decision

2024否定了“本已检验实现能在该年保留core收益并通过轮动增益”的具体主张；它不否定所有动量家族。必须保留错过转折与执行约束的联合解释，不用相对低收益Base的领先掩盖对两个简单控制的失败。 本格完成描述性交付并保留variant分类；加强的是“实现确有风格切换”的判断，关于稳定净增量仍弱或未知。保留真实Base，不修改原公式/资格，不现在启动新轮。只有另获授权且事前冻结能区分选择效应与现金/风险/成本解释的最小检验，并补齐原独立确认、PIT和容量证据，才构成重开条件；重看同窗不产生新样本。

### hypothesis

本候选为收益前冻结variant：在300/500/880中取完整126会话总收益动量最高者，最高值正时raw权益20%，否则0；其余按90/10债金核心，每20会话更新raw，逐日以自身63会话实际活跃载体与Base并集计算风险上限，未知则现金且无Base fallback。同池constant为始终20%三风格等权、同步候选就绪；独立core保留自身63日时钟。2024从01-02/03独立起账，三个风格实际参与、2次dominant切换。该年强调识别126日回看与20日固定政策时钟在快速方向变化时的代价，而不事后改变窗口或强制更早进场。 原group要求跨期至少2个实际资产及真实raw/dominant切换；本格实际3个资产、raw切换3次、dominant切换2次，三情景均passed；这只证明机制发生。

### pnl_drivers

本原账户普通净instrument PnL为510300.SH -403.99元；510500.SH -345.24元；510880.SH +482.44元；511260.SH +935.03元；518880.SH +787.87元。这些贡献已包含原生执行费用，不能再扣一次commission；Root对54个普通角色的PnL/NAV核对通过。各资产贡献与其实际持仓/现金路径一起解释，不将配置差或绝对利润排名冒充时点因果贡献。债金及880为正，300/500为负；虽然没有总亏损，仍严重落后两个简单控制。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度为3.0344%/2.7480%/2.4657%，真实Base为1.3081%/5.2010%/5.5287%；constant为6.1743%/2.6403%/1.1566%，core为9.0911%/2.3982%/1.1528%。对constant最坏20会话窗2024-09-24至2024-10-28保存的日主动收益之和-4.0773%，对core2024-09-11至2024-10-17为-2.3968%；两者均不是复合区间回报。本年是关键反例：普通3.0344%低于constant6.1743%及core9.0911%，三情景相对二者均负。相对constant最坏20日窗为09-24至10-28，相对core为09-11至10-17，不能误用连续账户的09-02至10-08窗替代。

账户结果 SHA 442b61fcae1ac6ebcbdf97d042f2f1badf1289244664778a066a860756341cf7

## AER255-03 cash_start_2025

### controls_and_qualification

真实Base、主要constant_attack及独立core均保留，group24个跨窗场景检查通过与经济净增量分列。该格normal对constant目标事件10、实际有效干预10；对Base为11/9。normal对constant开发功效4.3118%、80%功效MDE 5.8634%；对Base功效1.6470%。四项normal/cost原开发门均未过，准确失败子项见原facts；return_gap只检查最大绝对日主动收益差，不是+1pp年化净收益达标。事件、组切换、成交单、活动日及独立功效不互相替代。附加旧fixed/TEN普通年化分别3.8240%/-0.4121%；它们保持原Base预热与44列风险定义，不是独立core，新机制不能借其预热收益声称成功。 原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认与switch等原限制没有因描述性完整或多数子项通过而取得认证。 本格原评价器具体失败项：{"control:constant_attack:cost": ["development_mde", "development_power", "effective_interventions", "interventions"], "control:constant_attack:normal": ["development_mde", "development_power", "effective_interventions", "interventions"], "deployed:cost": ["development_mde", "development_power", "effective_interventions", "interventions"], "deployed:normal": ["development_mde", "development_power", "effective_interventions", "interventions"]}。

### cost_and_exposure

候选年化普通/成本/延迟为5.2056%/3.7258%/5.9495%；对constant相应年化差-0.4943pp/-1.6704pp/+0.0111pp，对core为+1.3581pp/+0.5505pp/+2.1730pp。原生commission普通/成本/延迟414.37/1133.39/390.46元，非零成交61/60/59笔；该费用含最低佣金及不利滑点。全cohort平均现金35.5214%，constant 29.8380%、core 15.7945%；并非同已实现风险或同仓位。普通订单原生原因计数为{"filled": 61, "policy_adjacent_reversal_cooldown": 53, "policy_below_min_notional": 1}；20日raw低频与日cap后的真实交易分开，整手、最小成交额、冷却和风险缩放均需保留，不能按费用差单独作因果解释。所有年账户独立5万元空仓，未缩放连续净值或借用其资金；new_rule切片仅解释本账户起效，不能重置NAV冒充另一cohort。

### decision

2025给出权益进攻可能增加组合收益的正线索，却未显示择强胜过同池恒定进攻；费用和时点压力使解释脆弱。不能把候选对core的收益领先归为选股时点已验证，也不据此抹去2024及连续反例。 本格完成描述性交付并保留variant分类；加强的是“实现确有风格切换”的判断，关于稳定净增量仍弱或未知。保留真实Base，不修改原公式/资格，不现在启动新轮。只有另获授权且事前冻结能区分选择效应与现金/风险/成本解释的最小检验，并补齐原独立确认、PIT和容量证据，才构成重开条件；重看同窗不产生新样本。

### hypothesis

本候选为收益前冻结variant：在300/500/880中取完整126会话总收益动量最高者，最高值正时raw权益20%，否则0；其余按90/10债金核心，每20会话更新raw，逐日以自身63会话实际活跃载体与Base并集计算风险上限，未知则现金且无Base fallback。同池constant为始终20%三风格等权、同步候选就绪；独立core保留自身63日时钟。2025独立账户从01-02/03起效，500与880实际买入/持有、2次dominant切换。不能套用连续账户净值或订单；相同政策在本5万元初始现金下独立回放，资金路径不同导致实际收益和成本差异。 原group要求跨期至少2个实际资产及真实raw/dominant切换；本格实际2个资产、raw切换3次、dominant切换2次，三情景均passed；这只证明机制发生。

### pnl_drivers

本原账户普通净instrument PnL为510500.SH +1560.24元；510880.SH +213.16元；511260.SH -289.05元；518880.SH +1023.19元。这些贡献已包含原生执行费用，不能再扣一次commission；Root对54个普通角色的PnL/NAV核对通过。各资产贡献与其实际持仓/现金路径一起解释，不将配置差或绝对利润排名冒充时点因果贡献。500是主要正贡献、黄金亦较大，债券为负；说明本年权益配置有用，但同池恒定进攻仍更好。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度为5.2056%/3.3926%/1.5687%，真实Base为8.1981%/11.2645%/5.7103%；constant为5.6999%/2.8568%/1.2728%，core为3.8474%/2.6314%/1.6583%。对constant最坏20会话窗2025-03-19至2025-04-16保存的日主动收益之和-1.2242%，对core2025-03-19至2025-04-16为-2.9834%；两者均不是复合区间回报。候选普通5.2056%高于core3.8474%，但仍低于constant5.6999%且波动更高；成本下仍落后constant，延迟下仅略领先constant(+0.0111pp)。03-19至04-16同时是对constant/core的最坏窗，暴露了500进攻的阶段回撤。

账户结果 SHA 981dd95e820257a662890f7350f2356044c4c388f6cc1570c3f4f52316e24b72

## AER255-03 cash_start_2026

### controls_and_qualification

真实Base、主要constant_attack及独立core均保留，group24个跨窗场景检查通过与经济净增量分列。该格normal对constant目标事件7、实际有效干预4；对Base为9/3。normal对constant开发功效5.6080%、80%功效MDE 4.7225%；对Base功效2.4412%。四项normal/cost原开发门均未过，准确失败子项见原facts；return_gap只检查最大绝对日主动收益差，不是+1pp年化净收益达标。事件、组切换、成交单、活动日及独立功效不互相替代。附加旧fixed/TEN普通年化分别1.1214%/3.7676%；它们保持原Base预热与44列风险定义，不是独立core，新机制不能借其预热收益声称成功。 原判insufficient_effective_sample，full_candidate_replay_allowed/deployment均false；PIT首发、容量、收益/Sharpe/风险压力、未来确认与switch等原限制没有因描述性完整或多数子项通过而取得认证。 本格原评价器具体失败项：{"control:constant_attack:cost": ["development_mde", "development_power", "effective_interventions", "interventions"], "control:constant_attack:normal": ["development_mde", "development_power", "effective_interventions", "interventions"], "deployed:cost": ["development_mde", "development_power", "effective_interventions", "interventions"], "deployed:normal": ["development_mde", "development_power", "effective_interventions", "interventions"]}。

### cost_and_exposure

候选年化普通/成本/延迟为1.8298%/0.4241%/2.9315%；对constant相应年化差+1.6758pp/+1.3204pp/+2.0472pp，对core为+0.7084pp/+0.5527pp/+1.2471pp。原生commission普通/成本/延迟273.93/858.57/274.11元，非零成交33/33/33笔；该费用含最低佣金及不利滑点。全cohort平均现金83.1407%，constant 83.4721%、core 63.0139%；并非同已实现风险或同仓位。普通订单原生原因计数为{"policy_adjacent_reversal_cooldown": 85, "policy_below_min_notional": 38, "filled": 33}；20日raw低频与日cap后的真实交易分开，整手、最小成交额、冷却和风险缩放均需保留，不能按费用差单独作因果解释。所有年账户独立5万元空仓，未缩放连续净值或借用其资金；new_rule切片仅解释本账户起效，不能重置NAV冒充另一cohort。

### decision

2026截至日相对收益是正线索，风险与高现金反例同时存在。仅一次真实风格切换、目标/有效干预不足且功效未过，不具备独立确认或替代资格；不延长窗口冒充已经获得未来证据。 本格完成描述性交付并保留variant分类；加强的是“实现确有风格切换”的判断，关于稳定净增量仍弱或未知。保留真实Base，不修改原公式/资格，不现在启动新轮。只有另获授权且事前冻结能区分选择效应与现金/风险/成本解释的最小检验，并补齐原独立确认、PIT和容量证据，才构成重开条件；重看同窗不产生新样本。

### hypothesis

本候选为收益前冻结variant：在300/500/880中取完整126会话总收益动量最高者，最高值正时raw权益20%，否则0；其余按90/10债金核心，每20会话更新raw，逐日以自身63会话实际活跃载体与Base并集计算风险上限，未知则现金且无Base fallback。同池constant为始终20%三风格等权、同步候选就绪；独立core保留自身63日时钟。2026独立新账01-05/06起效、截至11-17，只是已冻结部分年度；500与880实际参与并有一次dominant切换。年化数字不是全年实现收益，不能把未来剩余交易日算入证据。 原group要求跨期至少2个实际资产及真实raw/dominant切换；本格实际2个资产、raw切换1次、dominant切换1次，三情景均passed；这只证明机制发生。

### pnl_drivers

本原账户普通净instrument PnL为510500.SH +278.14元；510880.SH +131.21元；511260.SH +169.44元；518880.SH +182.48元。这些贡献已包含原生执行费用，不能再扣一次commission；Root对54个普通角色的PnL/NAV核对通过。各资产贡献与其实际持仓/现金路径一起解释，不将配置差或绝对利润排名冒充时点因果贡献。各实际资产贡献均小幅为正；高现金下有限资金参与，不能按raw20%想象全期权益风险敞口。

### risk_and_regimes

普通年化收益/波动/最大回撤幅度为1.8298%/3.3796%/3.0138%，真实Base为-1.1138%/6.7507%/5.3277%；constant为0.1540%/2.6496%/3.1044%，core为1.1214%/2.1819%/2.2609%。对constant最坏20会话窗2026-07-01至2026-07-28保存的日主动收益之和-0.6750%，对core2026-01-26至2026-03-02为-0.9358%；两者均不是复合区间回报。年化1.8298%虽然高于Base、constant和core，但平均现金83.1407%；普通波动3.3796%、回撤3.0138%仍高于core2.1819%/2.2609%。少量风险资产与大现金下的领先，不能外推为高参与度进攻或同风险优势。

账户结果 SHA d09bd6c3aade1c1599e34885d8b752022e143db4d64eb3729d03ea28cb2cc5bc
