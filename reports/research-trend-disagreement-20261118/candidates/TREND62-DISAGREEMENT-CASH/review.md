# TREND62-DISAGREEMENT-CASH：八周期真实账户经济复盘

状态：完整历史比较，年度主判定historical_fail，无部署资格。2026截止2026-11-17。五种角色×普通/成本/T+2，各cohort15个唯一账户，共120个；原协议另有真实Base别名角色，不能重复计账户。七年度普通收益超过Base 2/7，年化差按会话加权−0.243个百分点；对S +0.276个百分点，区间含零。降低回撤伴随更高现金，不能证明独立择时；真实Base的buffer/退出不同于新S。当前共享源代码冻结不变，所有原失败及准备成本保留。以下年化、回撤、佣金和滑点单位按原账列示；完整会话与新规则期摘要由公共economic-review一并保存。

## TREND62-DISAGREEMENT-CASH continuous

### controls_and_qualification

公共严格L1>.05年度合计1022次、门为12，连续1026另列；它们不是实际成交次数或功效。原评价器年度effective_interventions、execution、negative_controls、risk_exposure通过；capacity、cash_hurdle、future_confirmation、point_in_time、power、switching、switching_economics失败。年度收益/Sharpe及压力门也未通过。当前cohort原失败字段：deployed:cost:return, deployed:delay:return, deployed:normal:return, deployed:normal:sharpe, qualification:capacity, qualification:cash_hurdle, qualification:future_confirmation, qualification:point_in_time, qualification:power, qualification:switching, qualification:switching_economics。相对S的年度普通收益增量仅+0.276个百分点，95%超额均值区间−1.036%至+1.593%；固定半仓是事前强控制，但实际暴露不相等，不能宣称同风险超额。现金账零收益不是无风险国债收益的替代。

### cost_and_exposure

实际平均现金候选84.327%、Base 76.174%、S 77.795%、半仓88.956%。候选佣金9,410.00元、内含滑点3,936.25元；Base分别4,937.46元/3,796.60元，S分别9,655.00元/5,652.11元。fills.cost为显式佣金，slippage_cost已进成交价，两者不再次从NAV扣除。相对Base成本压力情景年化差-0.326个百分点、T+2差-2.878个百分点；现金较多不等于佣金更低，声明目标的再平衡及原Base持仓规则差异必须保留。

### decision

当前实现完成该cohort比较，年度主结论historical_fail，deployment_allowed=false，保留每日Base。证据削弱了“按分歧支持强度减仓就能改善真实Base收益风险”的主张，同时支持其对S具有部分防守作用；未排除现金/成本/资产选择的解释。最小后续判断来自本轮已经冻结的INERTIA（分歧时保持上次声明目标）及其他不同政策，不根据本结果改其公式。若未来重开，须先保留实际Base的持仓/成本规则或事前给出更能隔离暴露的可执行比较；不能靠换窗口、去掉2026或反复扫参数翻案。历史曝光、未来确认和实盘授权限制继续。

### hypothesis

固定检验分歧时把新声明父策略S乘以持续组件多头支持p（MACD .56、Supertrend .24、Aroon .20），一致状态保留S，释放预算留现金；不事后改阈值。2020-01-02至2026-11-17共1665会话，10万元空仓独立起账；真实Base、S、固定半仓和现金均同周期/资金/费用。S使用当前分数及风控目标，未复制真实Base持仓buffer、成本/时间退出及整手预筛；因此对Base差异不能全算作分歧机制。

### pnl_drivers

普通情景候选年化-0.191%，Base 0.074%，差-0.264个百分点；相对S +0.337个百分点，相对半仓+0.641个百分点。实际净资产贡献：较大负贡献 159993.SZ -2,854.18元；较大负贡献 159870.SZ -2,391.75元；较大正贡献 159994.SZ 4,433.41元；较大正贡献 159851.SZ 4,620.37元。贡献来自真实持仓账，不把未持有资产的零值列为改善；不由总收益差反推因果。独立连续账户小幅亏损，而Base小幅盈利；回撤改善伴随现金比例升高。相对S的增量主要与少暴露和较低滑点相伴，不能证明组件分歧有独立预测能力。连续风险单列，不拼接年度净值。

### risk_and_regimes

候选/真实Base年化波动5.702%/7.124%，最大回撤-13.058%/-21.786%。本cohort是原独立账户，不能与其他年度串成财富曲线。年度主判定为七年度按1665个有效会话加权：普通收益差−0.243个百分点、波动差−1.473个百分点、Sharpe差−0.084；只有2023、2026两年普通收益高于Base。最差独立年度回撤−8.068%对Base−19.350%，连续另查−13.058%对−21.786%。年度比较的超额均值bootstrap区间−3.572%至+3.374%（年化均值量，区别于CAGR差），包含零；不是新样本外。

账户结果 SHA ee78509925199217622501c3acc6c429ed67d408c16645219816d1017ac95555

## TREND62-DISAGREEMENT-CASH cash_start_2020

### controls_and_qualification

公共严格L1>.05年度合计1022次、门为12，连续1026另列；它们不是实际成交次数或功效。原评价器年度effective_interventions、execution、negative_controls、risk_exposure通过；capacity、cash_hurdle、future_confirmation、point_in_time、power、switching、switching_economics失败。年度收益/Sharpe及压力门也未通过。当前cohort原失败字段：deployed:cost:return, deployed:normal:return, deployed:normal:sharpe, qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching, qualification:switching_economics。相对S的年度普通收益增量仅+0.276个百分点，95%超额均值区间−1.036%至+1.593%；固定半仓是事前强控制，但实际暴露不相等，不能宣称同风险超额。现金账零收益不是无风险国债收益的替代。

### cost_and_exposure

实际平均现金候选92.729%、Base 85.229%、S 88.337%、半仓94.322%。候选佣金555.00元、内含滑点157.14元；Base分别370.00元/255.52元，S分别580.00元/252.67元。fills.cost为显式佣金，slippage_cost已进成交价，两者不再次从NAV扣除。相对Base成本压力情景年化差-1.906个百分点、T+2差+1.184个百分点；现金较多不等于佣金更低，声明目标的再平衡及原Base持仓规则差异必须保留。

### decision

当前实现完成该cohort比较，年度主结论historical_fail，deployment_allowed=false，保留每日Base。证据削弱了“按分歧支持强度减仓就能改善真实Base收益风险”的主张，同时支持其对S具有部分防守作用；未排除现金/成本/资产选择的解释。最小后续判断来自本轮已经冻结的INERTIA（分歧时保持上次声明目标）及其他不同政策，不根据本结果改其公式。若未来重开，须先保留实际Base的持仓/成本规则或事前给出更能隔离暴露的可执行比较；不能靠换窗口、去掉2026或反复扫参数翻案。历史曝光、未来确认和实盘授权限制继续。

### hypothesis

固定检验分歧时把新声明父策略S乘以持续组件多头支持p（MACD .56、Supertrend .24、Aroon .20），一致状态保留S，释放预算留现金；不事后改阈值。2020-01-02至2020-12-31共243会话，10万元空仓独立起账；真实Base、S、固定半仓和现金均同周期/资金/费用。S使用当前分数及风控目标，未复制真实Base持仓buffer、成本/时间退出及整手预筛；因此对Base差异不能全算作分歧机制。

### pnl_drivers

普通情景候选年化1.842%，Base 3.870%，差-2.028个百分点；相对S -0.815个百分点，相对半仓+0.746个百分点。实际净资产贡献：较大负贡献 159993.SZ -1,144.91元；较大负贡献 159819.SZ -410.84元；较大正贡献 159994.SZ 839.58元；较大正贡献 159901.SZ 2,123.25元。贡献来自真实持仓账，不把未持有资产的零值列为改善；不由总收益差反推因果。本年度Base及S均盈利，减仓后收益低于两者；低暴露的保护伴随上涨收益损失。只有高于固定半仓不足以证明择时，因为实际仓位并不相等。

### risk_and_regimes

候选/真实Base年化波动3.216%/4.881%，最大回撤-3.776%/-5.190%。本cohort是原独立账户，不能与其他年度串成财富曲线。年度主判定为七年度按1665个有效会话加权：普通收益差−0.243个百分点、波动差−1.473个百分点、Sharpe差−0.084；只有2023、2026两年普通收益高于Base。最差独立年度回撤−8.068%对Base−19.350%，连续另查−13.058%对−21.786%。年度比较的超额均值bootstrap区间−3.572%至+3.374%（年化均值量，区别于CAGR差），包含零；不是新样本外。

账户结果 SHA 2f1602185a849eb0788fe8926cfbad5e0778e10687c7f552d206b0bcf19d8c15

## TREND62-DISAGREEMENT-CASH cash_start_2021

### controls_and_qualification

公共严格L1>.05年度合计1022次、门为12，连续1026另列；它们不是实际成交次数或功效。原评价器年度effective_interventions、execution、negative_controls、risk_exposure通过；capacity、cash_hurdle、future_confirmation、point_in_time、power、switching、switching_economics失败。年度收益/Sharpe及压力门也未通过。当前cohort原失败字段：deployed:cost:drawdown, deployed:cost:return, deployed:delay:drawdown, deployed:delay:return, deployed:normal:drawdown, deployed:normal:return, deployed:normal:sharpe, qualification:capacity, qualification:cash_hurdle, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching, qualification:switching_economics。相对S的年度普通收益增量仅+0.276个百分点，95%超额均值区间−1.036%至+1.593%；固定半仓是事前强控制，但实际暴露不相等，不能宣称同风险超额。现金账零收益不是无风险国债收益的替代。

### cost_and_exposure

实际平均现金候选84.784%、Base 73.540%、S 77.092%、半仓88.655%。候选佣金1,655.00元、内含滑点655.86元；Base分别730.00元/586.73元，S分别1,680.00元/1,009.63元。fills.cost为显式佣金，slippage_cost已进成交价，两者不再次从NAV扣除。相对Base成本压力情景年化差-4.833个百分点、T+2差-4.707个百分点；现金较多不等于佣金更低，声明目标的再平衡及原Base持仓规则差异必须保留。

### decision

当前实现完成该cohort比较，年度主结论historical_fail，deployment_allowed=false，保留每日Base。证据削弱了“按分歧支持强度减仓就能改善真实Base收益风险”的主张，同时支持其对S具有部分防守作用；未排除现金/成本/资产选择的解释。最小后续判断来自本轮已经冻结的INERTIA（分歧时保持上次声明目标）及其他不同政策，不根据本结果改其公式。若未来重开，须先保留实际Base的持仓/成本规则或事前给出更能隔离暴露的可执行比较；不能靠换窗口、去掉2026或反复扫参数翻案。历史曝光、未来确认和实盘授权限制继续。

### hypothesis

固定检验分歧时把新声明父策略S乘以持续组件多头支持p（MACD .56、Supertrend .24、Aroon .20），一致状态保留S，释放预算留现金；不事后改阈值。2021-01-04至2021-12-31共243会话，10万元空仓独立起账；真实Base、S、固定半仓和现金均同周期/资金/费用。S使用当前分数及风控目标，未复制真实Base持仓buffer、成本/时间退出及整手预筛；因此对Base差异不能全算作分歧机制。

### pnl_drivers

普通情景候选年化-2.509%，Base 2.252%，差-4.761个百分点；相对S -0.285个百分点，相对半仓-0.713个百分点。实际净资产贡献：较大负贡献 159993.SZ -1,072.23元；较大负贡献 159841.SZ -831.86元；较大正贡献 159842.SZ 935.32元；较大正贡献 159869.SZ 973.30元。贡献来自真实持仓账，不把未持有资产的零值列为改善；不由总收益差反推因果。候选和S均亏损、真实Base盈利；候选连固定半仓也未超过。候选波动较低但最大回撤反而比Base更差，不能写成全面风险改善。

### risk_and_regimes

候选/真实Base年化波动3.686%/5.683%，最大回撤-3.670%/-2.716%。本cohort是原独立账户，不能与其他年度串成财富曲线。年度主判定为七年度按1665个有效会话加权：普通收益差−0.243个百分点、波动差−1.473个百分点、Sharpe差−0.084；只有2023、2026两年普通收益高于Base。最差独立年度回撤−8.068%对Base−19.350%，连续另查−13.058%对−21.786%。年度比较的超额均值bootstrap区间−3.572%至+3.374%（年化均值量，区别于CAGR差），包含零；不是新样本外。

账户结果 SHA 7d1882a3b97576d38467209c7248b2e2287accb55bfdb63a1c4399f6f843a398

## TREND62-DISAGREEMENT-CASH cash_start_2022

### controls_and_qualification

公共严格L1>.05年度合计1022次、门为12，连续1026另列；它们不是实际成交次数或功效。原评价器年度effective_interventions、execution、negative_controls、risk_exposure通过；capacity、cash_hurdle、future_confirmation、point_in_time、power、switching、switching_economics失败。年度收益/Sharpe及压力门也未通过。当前cohort原失败字段：deployed:cost:drawdown, deployed:cost:return, deployed:delay:drawdown, deployed:delay:return, deployed:normal:return, deployed:normal:sharpe, qualification:capacity, qualification:cash_hurdle, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching, qualification:switching_economics。相对S的年度普通收益增量仅+0.276个百分点，95%超额均值区间−1.036%至+1.593%；固定半仓是事前强控制，但实际暴露不相等，不能宣称同风险超额。现金账零收益不是无风险国债收益的替代。

### cost_and_exposure

实际平均现金候选83.153%、Base 77.416%、S 78.051%、半仓89.052%。候选佣金1,470.00元、内含滑点674.93元；Base分别605.00元/407.61元，S分别1,495.00元/883.27元。fills.cost为显式佣金，slippage_cost已进成交价，两者不再次从NAV扣除。相对Base成本压力情景年化差-2.839个百分点、T+2差-2.959个百分点；现金较多不等于佣金更低，声明目标的再平衡及原Base持仓规则差异必须保留。

### decision

当前实现完成该cohort比较，年度主结论historical_fail，deployment_allowed=false，保留每日Base。证据削弱了“按分歧支持强度减仓就能改善真实Base收益风险”的主张，同时支持其对S具有部分防守作用；未排除现金/成本/资产选择的解释。最小后续判断来自本轮已经冻结的INERTIA（分歧时保持上次声明目标）及其他不同政策，不根据本结果改其公式。若未来重开，须先保留实际Base的持仓/成本规则或事前给出更能隔离暴露的可执行比较；不能靠换窗口、去掉2026或反复扫参数翻案。历史曝光、未来确认和实盘授权限制继续。

### hypothesis

固定检验分歧时把新声明父策略S乘以持续组件多头支持p（MACD .56、Supertrend .24、Aroon .20），一致状态保留S，释放预算留现金；不事后改阈值。2022-01-04至2022-12-30共242会话，10万元空仓独立起账；真实Base、S、固定半仓和现金均同周期/资金/费用。S使用当前分数及风控目标，未复制真实Base持仓buffer、成本/时间退出及整手预筛；因此对Base差异不能全算作分歧机制。

### pnl_drivers

普通情景候选年化-4.894%，Base -2.386%，差-2.508个百分点；相对S +2.045个百分点，相对半仓-0.717个百分点。实际净资产贡献：较大负贡献 159869.SZ -1,623.61元；较大负贡献 159996.SZ -1,288.07元；较大正贡献 159845.SZ 223.46元；较大正贡献 159852.SZ 1,059.33元。贡献来自真实持仓账，不把未持有资产的零值列为改善；不由总收益差反推因果。分歧减仓减少了S的亏损，但仍落后真实Base和固定半仓；它对这个父策略有防守价值，尚无超出简单降低暴露的证据。

### risk_and_regimes

候选/真实Base年化波动5.640%/7.704%，最大回撤-7.733%/-8.050%。本cohort是原独立账户，不能与其他年度串成财富曲线。年度主判定为七年度按1665个有效会话加权：普通收益差−0.243个百分点、波动差−1.473个百分点、Sharpe差−0.084；只有2023、2026两年普通收益高于Base。最差独立年度回撤−8.068%对Base−19.350%，连续另查−13.058%对−21.786%。年度比较的超额均值bootstrap区间−3.572%至+3.374%（年化均值量，区别于CAGR差），包含零；不是新样本外。

账户结果 SHA 6fc20acbefdd06f8aeaa1b7006e697515d508a776f69290d04996a0c977e3ca3

## TREND62-DISAGREEMENT-CASH cash_start_2023

### controls_and_qualification

公共严格L1>.05年度合计1022次、门为12，连续1026另列；它们不是实际成交次数或功效。原评价器年度effective_interventions、execution、negative_controls、risk_exposure通过；capacity、cash_hurdle、future_confirmation、point_in_time、power、switching、switching_economics失败。年度收益/Sharpe及压力门也未通过。当前cohort原失败字段：deployed:delay:drawdown, deployed:delay:return, deployed:delay:volatility, qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。相对S的年度普通收益增量仅+0.276个百分点，95%超额均值区间−1.036%至+1.593%；固定半仓是事前强控制，但实际暴露不相等，不能宣称同风险超额。现金账零收益不是无风险国债收益的替代。

### cost_and_exposure

实际平均现金候选76.625%、Base 71.914%、S 67.501%、半仓83.780%。候选佣金1,605.00元、内含滑点771.01元；Base分别765.00元/577.46元，S分别1,710.00元/1,050.23元。fills.cost为显式佣金，slippage_cost已进成交价，两者不再次从NAV扣除。相对Base成本压力情景年化差+0.980个百分点、T+2差-6.525个百分点；现金较多不等于佣金更低，声明目标的再平衡及原Base持仓规则差异必须保留。

### decision

当前实现完成该cohort比较，年度主结论historical_fail，deployment_allowed=false，保留每日Base。证据削弱了“按分歧支持强度减仓就能改善真实Base收益风险”的主张，同时支持其对S具有部分防守作用；未排除现金/成本/资产选择的解释。最小后续判断来自本轮已经冻结的INERTIA（分歧时保持上次声明目标）及其他不同政策，不根据本结果改其公式。若未来重开，须先保留实际Base的持仓/成本规则或事前给出更能隔离暴露的可执行比较；不能靠换窗口、去掉2026或反复扫参数翻案。历史曝光、未来确认和实盘授权限制继续。

### hypothesis

固定检验分歧时把新声明父策略S乘以持续组件多头支持p（MACD .56、Supertrend .24、Aroon .20），一致状态保留S，释放预算留现金；不事后改阈值。2023-01-03至2023-12-29共242会话，10万元空仓独立起账；真实Base、S、固定半仓和现金均同周期/资金/费用。S使用当前分数及风控目标，未复制真实Base持仓buffer、成本/时间退出及整手预筛；因此对Base差异不能全算作分歧机制。

### pnl_drivers

普通情景候选年化2.427%，Base 1.165%，差+1.263个百分点；相对S -0.697个百分点，相对半仓+1.348个百分点。实际净资产贡献：较大负贡献 159996.SZ -856.07元；较大负贡献 159741.SZ -720.21元；较大正贡献 159842.SZ 901.77元；较大正贡献 159869.SZ 5,152.81元。贡献来自真实持仓账，不把未持有资产的零值列为改善；不由总收益差反推因果。普通情景超过Base却落后S，主要不能归功于分歧减仓。159869.SZ为主要正贡献来源，Base选择与本轮S不同；T+2相对Base明显转差，执行时点敏感。

### risk_and_regimes

候选/真实Base年化波动7.428%/8.254%，最大回撤-6.340%/-9.063%。本cohort是原独立账户，不能与其他年度串成财富曲线。年度主判定为七年度按1665个有效会话加权：普通收益差−0.243个百分点、波动差−1.473个百分点、Sharpe差−0.084；只有2023、2026两年普通收益高于Base。最差独立年度回撤−8.068%对Base−19.350%，连续另查−13.058%对−21.786%。年度比较的超额均值bootstrap区间−3.572%至+3.374%（年化均值量，区别于CAGR差），包含零；不是新样本外。

账户结果 SHA 00af81494ca634ee7d1b5b4cf31cf6136421666fc78e6aedfbaed9daac6d7e75

## TREND62-DISAGREEMENT-CASH cash_start_2024

### controls_and_qualification

公共严格L1>.05年度合计1022次、门为12，连续1026另列；它们不是实际成交次数或功效。原评价器年度effective_interventions、execution、negative_controls、risk_exposure通过；capacity、cash_hurdle、future_confirmation、point_in_time、power、switching、switching_economics失败。年度收益/Sharpe及压力门也未通过。当前cohort原失败字段：deployed:cost:drawdown, deployed:cost:return, deployed:delay:return, deployed:normal:drawdown, deployed:normal:return, deployed:normal:sharpe, qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching, qualification:switching_economics。相对S的年度普通收益增量仅+0.276个百分点，95%超额均值区间−1.036%至+1.593%；固定半仓是事前强控制，但实际暴露不相等，不能宣称同风险超额。现金账零收益不是无风险国债收益的替代。

### cost_and_exposure

实际平均现金候选87.053%、Base 76.804%、S 80.329%、半仓90.200%。候选佣金1,255.00元、内含滑点451.68元；Base分别760.62元/547.93元，S分别1,270.00元/693.11元。fills.cost为显式佣金，slippage_cost已进成交价，两者不再次从NAV扣除。相对Base成本压力情景年化差-3.016个百分点、T+2差-11.669个百分点；现金较多不等于佣金更低，声明目标的再平衡及原Base持仓规则差异必须保留。

### decision

当前实现完成该cohort比较，年度主结论historical_fail，deployment_allowed=false，保留每日Base。证据削弱了“按分歧支持强度减仓就能改善真实Base收益风险”的主张，同时支持其对S具有部分防守作用；未排除现金/成本/资产选择的解释。最小后续判断来自本轮已经冻结的INERTIA（分歧时保持上次声明目标）及其他不同政策，不根据本结果改其公式。若未来重开，须先保留实际Base的持仓/成本规则或事前给出更能隔离暴露的可执行比较；不能靠换窗口、去掉2026或反复扫参数翻案。历史曝光、未来确认和实盘授权限制继续。

### hypothesis

固定检验分歧时把新声明父策略S乘以持续组件多头支持p（MACD .56、Supertrend .24、Aroon .20），一致状态保留S，释放预算留现金；不事后改阈值。2024-01-02至2024-12-31共242会话，10万元空仓独立起账；真实Base、S、固定半仓和现金均同周期/资金/费用。S使用当前分数及风控目标，未复制真实Base持仓buffer、成本/时间退出及整手预筛；因此对Base差异不能全算作分歧机制。

### pnl_drivers

普通情景候选年化3.184%，Base 6.295%，差-3.111个百分点；相对S -0.245个百分点，相对半仓+2.129个百分点。实际净资产贡献：较大负贡献 159740.SZ -721.24元；较大负贡献 159852.SZ -711.05元；较大正贡献 159841.SZ 728.93元；较大正贡献 159851.SZ 4,658.51元。贡献来自真实持仓账，不把未持有资产的零值列为改善；不由总收益差反推因果。候选盈利但明显少于Base，仍稍逊S；159851.SZ贡献集中，不能将单资产表现称为普遍机制。T+2相对Base的差距扩大，缺乏稳健性。

### risk_and_regimes

候选/真实Base年化波动6.200%/7.470%，最大回撤-5.793%/-5.209%。本cohort是原独立账户，不能与其他年度串成财富曲线。年度主判定为七年度按1665个有效会话加权：普通收益差−0.243个百分点、波动差−1.473个百分点、Sharpe差−0.084；只有2023、2026两年普通收益高于Base。最差独立年度回撤−8.068%对Base−19.350%，连续另查−13.058%对−21.786%。年度比较的超额均值bootstrap区间−3.572%至+3.374%（年化均值量，区别于CAGR差），包含零；不是新样本外。

账户结果 SHA 22d972202f970300d3293ccc03fc9b220fdeb84914769af0fbe2ab49bdf1a098

## TREND62-DISAGREEMENT-CASH cash_start_2025

### controls_and_qualification

公共严格L1>.05年度合计1022次、门为12，连续1026另列；它们不是实际成交次数或功效。原评价器年度effective_interventions、execution、negative_controls、risk_exposure通过；capacity、cash_hurdle、future_confirmation、point_in_time、power、switching、switching_economics失败。年度收益/Sharpe及压力门也未通过。当前cohort原失败字段：deployed:cost:return, deployed:delay:return, deployed:normal:return, deployed:normal:sharpe, qualification:capacity, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching, qualification:switching_economics。相对S的年度普通收益增量仅+0.276个百分点，95%超额均值区间−1.036%至+1.593%；固定半仓是事前强控制，但实际暴露不相等，不能宣称同风险超额。现金账零收益不是无风险国债收益的替代。

### cost_and_exposure

实际平均现金候选82.157%、Base 76.922%、S 76.839%、半仓88.452%。候选佣金1,565.00元、内含滑点763.96元；Base分别700.00元/486.63元，S分别1,605.00元/1,024.16元。fills.cost为显式佣金，slippage_cost已进成交价，两者不再次从NAV扣除。相对Base成本压力情景年化差-1.059个百分点、T+2差-2.746个百分点；现金较多不等于佣金更低，声明目标的再平衡及原Base持仓规则差异必须保留。

### decision

当前实现完成该cohort比较，年度主结论historical_fail，deployment_allowed=false，保留每日Base。证据削弱了“按分歧支持强度减仓就能改善真实Base收益风险”的主张，同时支持其对S具有部分防守作用；未排除现金/成本/资产选择的解释。最小后续判断来自本轮已经冻结的INERTIA（分歧时保持上次声明目标）及其他不同政策，不根据本结果改其公式。若未来重开，须先保留实际Base的持仓/成本规则或事前给出更能隔离暴露的可执行比较；不能靠换窗口、去掉2026或反复扫参数翻案。历史曝光、未来确认和实盘授权限制继续。

### hypothesis

固定检验分歧时把新声明父策略S乘以持续组件多头支持p（MACD .56、Supertrend .24、Aroon .20），一致状态保留S，释放预算留现金；不事后改阈值。2025-01-02至2025-12-31共243会话，10万元空仓独立起账；真实Base、S、固定半仓和现金均同周期/资金/费用。S使用当前分数及风控目标，未复制真实Base持仓buffer、成本/时间退出及整手预筛；因此对Base差异不能全算作分歧机制。

### pnl_drivers

普通情景候选年化4.832%，Base 5.602%，差-0.770个百分点；相对S -0.523个百分点，相对半仓+2.869个百分点。实际净资产贡献：较大负贡献 159742.SZ -579.84元；较大负贡献 159819.SZ -413.56元；较大正贡献 159852.SZ 1,289.45元；较大正贡献 159994.SZ 4,691.44元。贡献来自真实持仓账，不把未持有资产的零值列为改善；不由总收益差反推因果。候选收益稍逊Base和S，回撤较低、比半仓收益较高，表现为收益风险取舍。高于半仓的收益仍伴随更高实际暴露，不能解释成纯信号优势。

### risk_and_regimes

候选/真实Base年化波动6.157%/7.534%，最大回撤-4.011%/-6.851%。本cohort是原独立账户，不能与其他年度串成财富曲线。年度主判定为七年度按1665个有效会话加权：普通收益差−0.243个百分点、波动差−1.473个百分点、Sharpe差−0.084；只有2023、2026两年普通收益高于Base。最差独立年度回撤−8.068%对Base−19.350%，连续另查−13.058%对−21.786%。年度比较的超额均值bootstrap区间−3.572%至+3.374%（年化均值量，区别于CAGR差），包含零；不是新样本外。

账户结果 SHA 745aa811e31b9a17782d96120bd368fa1f0d762e46a216dd4434cb9454b89744

## TREND62-DISAGREEMENT-CASH cash_start_2026

### controls_and_qualification

公共严格L1>.05年度合计1022次、门为12，连续1026另列；它们不是实际成交次数或功效。原评价器年度effective_interventions、execution、negative_controls、risk_exposure通过；capacity、cash_hurdle、future_confirmation、point_in_time、power、switching、switching_economics失败。年度收益/Sharpe及压力门也未通过。当前cohort原失败字段：deployed:delay:volatility, qualification:capacity, qualification:cash_hurdle, qualification:effective_interventions, qualification:future_confirmation, qualification:negative_controls, qualification:point_in_time, qualification:power, qualification:switching。相对S的年度普通收益增量仅+0.276个百分点，95%超额均值区间−1.036%至+1.593%；固定半仓是事前强控制，但实际暴露不相等，不能宣称同风险超额。现金账零收益不是无风险国债收益的替代。

### cost_and_exposure

实际平均现金候选83.772%、Base 72.340%、S 76.622%、半仓88.397%。候选佣金1,335.00元、内含滑点491.85元；Base分别755.00元/553.18元，S分别1,320.00元/749.81元。fills.cost为显式佣金，slippage_cost已进成交价，两者不再次从NAV扣除。相对Base成本压力情景年化差+11.940个百分点、T+2差+5.831个百分点；现金较多不等于佣金更低，声明目标的再平衡及原Base持仓规则差异必须保留。

### decision

当前实现完成该cohort比较，年度主结论historical_fail，deployment_allowed=false，保留每日Base。证据削弱了“按分歧支持强度减仓就能改善真实Base收益风险”的主张，同时支持其对S具有部分防守作用；未排除现金/成本/资产选择的解释。最小后续判断来自本轮已经冻结的INERTIA（分歧时保持上次声明目标）及其他不同政策，不根据本结果改其公式。若未来重开，须先保留实际Base的持仓/成本规则或事前给出更能隔离暴露的可执行比较；不能靠换窗口、去掉2026或反复扫参数翻案。历史曝光、未来确认和实盘授权限制继续。

### hypothesis

固定检验分歧时把新声明父策略S乘以持续组件多头支持p（MACD .56、Supertrend .24、Aroon .20），一致状态保留S，释放预算留现金；不事后改阈值。2026-01-05至2026-11-17共210会话，10万元空仓独立起账；真实Base、S、固定半仓和现金均同周期/资金/费用。S使用当前分数及风控目标，未复制真实Base持仓buffer、成本/时间退出及整手预筛；因此对Base差异不能全算作分歧机制。

### pnl_drivers

普通情景候选年化-6.692%，Base -18.534%，差+11.843个百分点；相对S +2.795个百分点，相对半仓-1.261个百分点。实际净资产贡献：较大负贡献 159870.SZ -1,136.14元；较大负贡献 159998.SZ -1,048.01元；较大正贡献 159994.SZ 267.03元；较大正贡献 159819.SZ 1,154.40元。贡献来自真实持仓账，不把未持有资产的零值列为改善；不由总收益差反推因果。截至11月17日候选仍亏损，只是比Base和S亏得少；半仓控制反而更好。此年强防守贡献不能掩盖此前多数年度落后，2026是未满年度的年化指标，不是全年实现收益。

### risk_and_regimes

候选/真实Base年化波动6.489%/7.542%，最大回撤-8.068%/-19.350%。本cohort是原独立账户，不能与其他年度串成财富曲线。年度主判定为七年度按1665个有效会话加权：普通收益差−0.243个百分点、波动差−1.473个百分点、Sharpe差−0.084；只有2023、2026两年普通收益高于Base。最差独立年度回撤−8.068%对Base−19.350%，连续另查−13.058%对−21.786%。年度比较的超额均值bootstrap区间−3.572%至+3.374%（年化均值量，区别于CAGR差），包含零；不是新样本外。

账户结果 SHA d8cc2c4ba930c4f2d617a2c8fb5ea7f6e703eb8416aa03f471157dab1b18d9d9
