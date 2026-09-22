# 趋势研究57：五候选与全部经济复盘

任务`research-10e362904ef7407bb915ae3ddf508944`；N=5/5，M=5，R=5，经济复盘100%，正式替代0。用户新一轮研究，由全新subagent完成，所有回测进程串行、BLAS单线程，无嵌套agent。全部候选沿task领取的57及同一round_key。

[收益前固定方案](plan.md)：2已有改进＋2独立探索＋1交集候选。ERC明确沿用I27已有机制到当前父策略，不声称新家族。历史缺原件不等于证明未重复；五项均variant，两个独立方向指脱离252日趋势结构。

每角色100000元空仓，2020-08-13至2026-09-08共1473实际会话；候选及机制控制使用七只宏观ETF；部署Base保留自己的20只ETF与原生每日决策，不能把资产池差异误称同池纯信号收益。两强父与候选同七资产范围，帮助判断增量改进。同原执行费用、100股整手及500元最低单。普通T+1、滑点加倍、T+2。年度和滚动片段只是同账户描述，不是新cohort；全部已暴露、当前保留数据版本。

| 策略 | 名额 | 净年化% | 波动% | 最大回撤幅度% | 对Base年化差pp | 对强父年化差pp |
|---|---|---:|---:|---:|---:|---:|
| [上限余量再分配趋势](candidates/redistribute/review.md) | existing_improvement | 5.413 | 5.076 | 4.889 | 4.875 | -0.710 |
| [完整协方差风险预算趋势](candidates/risk_parity/review.md) | existing_improvement | 6.036 | 5.171 | 4.921 | 5.498 | -0.087 |
| [风险标准化相对落后者](candidates/relative_reversal/review.md) | independent_exploration | 2.699 | 4.942 | 6.647 | 2.161 | -3.424 |
| [成交方向持续配置](candidates/volume_direction/review.md) | independent_exploration | 5.530 | 5.249 | 6.719 | 4.992 | -0.593 |
| [落后资产成交修复](candidates/recovery_intersection/review.md) | flexible | 1.030 | 3.372 | 6.404 | 0.492 | -5.093 |

部署Base：年化0.538%、波动7.281%、回撤15.217%。强历史相关冗余父策略：6.123% / 5.197% / 4.930%；原parent7：5.949% / 5.092% / 5.031%。历史参考不替代部署身份。

## 上限余量再分配趋势

保留正252门、逆波动/非负相关冗余得分；将单资产18.75%上限截断后余量按其余原得分重新分配，总目标最多75%，再4.5%协方差风险上限。目标是使用机械闲置资本，不声称多投的钱就是alpha。

不采用上限余量再分配：普通年化5.413%，对强父6.123%低0.710pp；滑点加倍和T+2分别低0.707/0.664pp。普通波动只低0.121pp、回撤幅度只低0.041pp，收益损失没有换来相称风险改善。实际平均投资39.508%，低于父策略41.354%；再分配在组合风险重新限额后会改变最终资产比例并进一步缩仓，不能望文生义称为多投现金。黄金、豆粕相对父策略净贡献分别少2326/2109元，能源化工多447元不足补偿。297笔成交对父307笔、显式佣金1486对1539元，省52元不能解释5444元净损益落后。去趋势同算法年化5.921%也更高，但其gross47.960%并非同风险，不能据此单独断言趋势因子无效。本固定实现关闭；保留部署Base与已有强父研究参照，不调配比重测。

原评价失败项：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 完整协方差风险预算趋势

保留正252门，以完整63日协方差求截断前等风险贡献，无预期收益拟合；之后原18.75%截断及4.5%风险上限会改变精确等风险。旧I27已有ERC，本轮属于它在当前七资产强父下的配置variant，不是新优化机制。

不把完整协方差ERC升级为更优研究Base：普通年化6.036%、波动5.171%、回撤4.921%；比强父年化低0.087pp，滑点加倍/T+2也分别低0.091/0.104pp。波动只低0.026pp、回撤只低0.009pp，没有形成足以支持额外求解复杂度的明显收益风险改善。真实平均投资41.256%与强父41.354%接近，305笔成交/佣金1528元，对父307笔/1539元；省11元并不能解释区间净收益少675元。黄金、香港、日本贡献分别少331/205/178元，其他正差部分抵消。对原较弱parent7收益多0.087pp不代表胜过当前强父；不扫协方差方法追求事后排名。I27已含ERC，因此这只是已知机制在当前父策略下的失败增量检验；保留部署Base，科学资格不变。

原评价失败项：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 风险标准化相对落后者

无252门，以63日累计收益/年化波动排序取最落后三个，逆波动配置，每20会话形成；检验跨资产相对过度调整修复，不是已失败的5日日内抛压反转，不假设异质资产价差平稳。历史早期原件有缺口，不能断言全历史无重复。

不支持本固定季度相对落后者反转：普通年化2.699%、波动4.942%、回撤6.647%，去排序同目标gross控制为4.241%/4.027%/4.951%；候选少1.542pp收益却多0.915pp波动和1.696pp回撤，滑点加倍/T+2收益差仍为−1.641/−1.531pp。真实平均投资35.709%对控制35.165%，不是严格同实际暴露，但这点差异不能支持更佳风险收益。相对控制黄金净贡献少6611元，有色和能源化工少2970/2462元，豆粕和日本约+1021/+942元未抵消；选落后者错过持续较强资产，是与假设一致的明确反例，不称为因果识别。候选249笔成交/佣金1256元，控制363笔/1815元，省交易费仍落后，不能归因于费用更高。反向领先三只年化6.310%，也高于候选，但风险5.716%/6.032%仍高于强父，且是预登记控制，不事后改标签凑第六个成功候选。只关闭本定义，不扫描63附近窗口；保留部署Base。

原评价失败项：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 成交方向持续配置

无252门，选63日sum(sign(复权日收益)*全日成交金额)/sum(成交金额)>0；逆波动、每20会话形成。是成交金额加权方向代理，不是资金净流入/主动买单，零收益日贡献0，输入T收盘已知。

成交金额加权方向有有限正线索，但不构成更佳Base。普通年化5.530%、波动5.249%、回撤6.719%；对去金额权重的涨跌天数控制年化多0.265pp，滑点加倍/T+2多0.233/0.693pp。然而投资比例40.531%高于该控制37.502%，波动多0.148pp、回撤多0.012pp，不能把增量都归因于预测信息。对同目标gross的去选择控制，三路径收益多0.612/0.510/0.441pp，但普通波动多0.721pp、回撤多1.534pp；实际gross40.531%对39.996%也并非严格相等。与不按金额加权相比，香港及有色净贡献多2209/1448元，中国宽基少1144元、黄金少420元等抵消；360笔成交/佣金1803元，对控制340笔/1710元。强父年化6.123%、波动5.197%、回撤4.930%仍三项优于本候选，三路径收益均更高。因此只保留成交方向代理这一具体线索，不能称资金流入被验证，不升级Base、不扫权重窗口。

原评价失败项：qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。

## 落后资产成交修复

收益前固定取风险标准化落后三只和成交方向为正的交集；检验成交方向修复能否过滤相对落后资产的持续恶化。不是Base混合，也不因两单项本轮收益更换阈值或交集逻辑。

拒绝本固定交集过滤：普通年化1.030%、波动3.372%、回撤6.404%；同目标gross的去选择控制1.922%/2.532%/3.302%，候选少0.892pp年化却多0.840pp波动和3.102pp回撤，滑点加倍/T+2收益差仍为−0.982/−0.659pp。实际投资19.896%对控制19.402%，说明失败不只因为多留现金；相对控制黄金、豆粕、能源化工净贡献少3766/2843/1310元，日本、香港多1653/1444元未抵消。145笔成交/佣金761元，控制356笔/1780元，省1019元仍损失5598元净收益。相比落后者单项2.699%和成交方向单项5.530%，交集大量多留现金（约80.1%）使波动降低，但回撤只略降，收益明显更低；不能把这个风险降低叫信号互补成功。T+2年化0.989%还低于同路径Base1.638%，普通对Base仅+0.492pp也不足原1pp门槛。完整交集已按收益前定义验证并复盘，不补调阈值；五候选交齐，保留现行Base和原强父研究参照，正式替代0。

原评价失败项：deployed:delay:return, deployed:normal:return, qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching, qualification:switching_economics。

## 关键对照

以下均为候选减控制，单位百分点；风险差负值才代表改善。所有绝对值和费用/持仓信息在各候选metrics.csv及results.json；normal=普通，cost=滑点加倍，delay=T+2。

| 候选 | 控制 | 情景 | 年化收益差pp | 波动差pp | 回撤幅度差pp |
|---|---|---|---:|---:|---:|
| 上限余量再分配趋势 | control:parent_corr | normal | -0.710 | -0.121 | -0.041 |
| 上限余量再分配趋势 | control:parent_corr | cost | -0.707 | -0.124 | -0.024 |
| 上限余量再分配趋势 | control:parent_corr | delay | -0.664 | -0.130 | 0.052 |
| 完整协方差风险预算趋势 | control:parent_corr | normal | -0.087 | -0.026 | -0.009 |
| 完整协方差风险预算趋势 | control:parent_corr | cost | -0.091 | -0.030 | 0.009 |
| 完整协方差风险预算趋势 | control:parent_corr | delay | -0.104 | -0.035 | 0.003 |
| 风险标准化相对落后者 | control:no_trend | normal | -1.542 | 0.915 | 1.696 |
| 风险标准化相对落后者 | control:no_trend | cost | -1.641 | 0.916 | 1.862 |
| 风险标准化相对落后者 | control:no_trend | delay | -1.531 | 0.923 | 1.710 |
| 风险标准化相对落后者 | control:reverse | normal | -3.611 | -0.774 | 0.615 |
| 风险标准化相对落后者 | control:reverse | cost | -3.589 | -0.780 | 0.813 |
| 风险标准化相对落后者 | control:reverse | delay | -3.292 | -0.691 | 0.672 |
| 成交方向持续配置 | control:no_trend | normal | 0.612 | 0.721 | 1.534 |
| 成交方向持续配置 | control:no_trend | cost | 0.510 | 0.718 | 1.580 |
| 成交方向持续配置 | control:no_trend | delay | 0.441 | 0.692 | 1.621 |
| 成交方向持续配置 | control:equal_direction | normal | 0.265 | 0.148 | 0.012 |
| 成交方向持续配置 | control:equal_direction | cost | 0.233 | 0.145 | 0.090 |
| 成交方向持续配置 | control:equal_direction | delay | 0.693 | 0.118 | 0.099 |
| 落后资产成交修复 | control:no_trend | normal | -0.892 | 0.840 | 3.102 |
| 落后资产成交修复 | control:no_trend | cost | -0.982 | 0.839 | 3.234 |
| 落后资产成交修复 | control:no_trend | delay | -0.659 | 0.868 | 3.444 |
| 落后资产成交修复 | control:relative_reversal | normal | -1.669 | -1.570 | -0.243 |
| 落后资产成交修复 | control:relative_reversal | cost | -1.685 | -1.566 | -0.236 |
| 落后资产成交修复 | control:relative_reversal | delay | -1.902 | -1.590 | 1.071 |
| 落后资产成交修复 | control:volume_direction | normal | -4.500 | -1.877 | -0.315 |
| 落后资产成交修复 | control:volume_direction | cost | -4.481 | -1.870 | -0.193 |
| 落后资产成交修复 | control:volume_direction | delay | -4.479 | -1.833 | 0.895 |

## 交付与限制

公共预检、真实部署Base的七步代表验证、正式trial与独立worker、全角色全路径审计均执行。首候选完成后先登记经济复盘，其后逐项闭环。全部原始trial包已NAS异目录恢复、逐成员SHA验证，回执见receipts；结案最终状态及对象回读见receipts/final-verification.json。源报告含实际回看、金额单位、缺值边界，不凭字段存在准入。只读过早查询及ERC预检控制台序列化两项小错误保留在[更正说明](precheck-output-correction.md)；均未更改策略或重算账户。

所有比较保留真实的首发PIT、开盘容量、切换、功效和未来确认缺口；收益比部署Base好不等于具备替代资格。功效仍按原1pp效应及20日有效区块计算，不把1473会话或目标坐标当独立样本。生产、原科学门槛及资金合同未改。任务前首次技能/合同阅读没有补造计时；提交与父整合在研究closeout之后单列。
