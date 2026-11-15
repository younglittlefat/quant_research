# 趋势 I24-A03 因果重建：八周期真实账户经济复盘

Root 已审阅八周期六项经济解释、公共汇总与独立重算的一致性、192份已保存审计及归因对账摘要，并抽查2020、2026和连续候选的原账表及NAV；不声称人工逐行审完192账户。七个独立年度按有效会话数加权为主，真实连续账户另作风险检查。普通年度加权年化收益/波动为8.9369%/14.1904%，直接父策略9.7876%/24.4101%，部署Base0.0451%/6.9989%。该加权值不是连续CAGR，不拼接年度净值。年度合并原判定historical_fail；普通/成本/T+2相对lag20的年化差为-0.2477/-0.2873/-0.8101个百分点。现金暴露和较弱负控制证据使旧盈利信息增量判断减弱，历史结果不赋予替代资格。数据按冻结留存版本及滞后规则使用，历史首次发布版本仍未获证。所有账户截至2026-11-13，费用、控制及失败条件未改。

## I24-A03 continuous

### controls_and_qualification

control:direct_parent的普通/成本/T+2年化差为+1.503/+1.955/+5.631个百分点。control:sign的普通/成本/T+2年化差为+5.860/+5.849/+7.095个百分点。control:identity的普通/成本/T+2年化差为+3.180/+3.198/+3.474个百分点。control:type的普通/成本/T+2年化差为+0.897/+0.875/+0.098个百分点。control:lag20的普通/成本/T+2年化差为-0.619/-0.662/-2.094个百分点。control:cash的普通/成本/T+2年化差为+7.795/+6.843/+9.263个百分点。本格原评价为blocked_qualification，实际失败项为deployed:cost:volatility、deployed:delay:drawdown、deployed:delay:volatility、deployed:normal:volatility、qualification:capacity、qualification:future_confirmation、qualification:negative_controls、qualification:point_in_time、qualification:power、qualification:risk_exposure、qualification:switching。相对部署Base实际持仓差的20会话有效干预块82，规划功效7.866%、MDE +10.776个百分点。原目标计数、实际成交记录和收益区块统计分别保留。当前历史首次公布、容量、未来确认、切换审阅限制见冻结资格原件。

### cost_and_exposure

普通候选平均现金55.829%、平均投资仓位44.171%，Base/父策略平均现金76.165%/4.867%。候选实际有成交记录1708笔，显式佣金9307.23元，嵌入成交价格的滑点8231.39元。Base/父策略佣金为4932.46/17666.38元，滑点为3795.18/10727.47元。净PnL按已扣费用账表核算，滑点另列作摩擦描述。佣金3bp最低5元，滑点普通5bp、成本压力10bp，延迟按T+2实账。normal候选年化7.795%、波动14.631%、最大回撤-21.442%。cost候选年化6.843%、波动14.635%、最大回撤-22.330%。delay候选年化9.263%、波动14.373%、最大回撤-19.666%。现金、配权和交易摩擦同时变化，机制单独信息价值的归因受此限制。

### decision

本格账户与审计已完成，原结果为blocked_qualification。七个独立年度合并主判定为historical_fail。本格的单年活动/功效属于描述性证据，整体验证以七年合并和连续风险账户为准。部署替代资格为False。本结论范围为此次冻结因果重建，配置收益与盈利加速度的单独信息增量分别判断。结果、全部压力/控制和原件refs见financial-review-facts.json的cohorts.continuous。 旧机制增量主张被lag20控制与仓位差削弱；未排除解释为现金暴露、配权与来源修订。仅此冻结实现的判断成立，不能否定整个盈利信息家族。重开需事前固定、可区分仓位解释的最小控制及新的合法未暴露证据；不通过反复重测本窗口获得晋级。

### hypothesis

冻结问题是在2020-01-02至2026-11-13的1663个会话、10万元独立空账中，检验按披露日期和冻结滞后规则处理的盈利增长加速度（首次发布版本未获证）配合原carrier和因果premium父策略，能否在真实费用/延迟后保留收益并降低风险。原NaN阈值暖机分支与固定2020-08-14五会话相位均按冻结定义执行。本次为已曝光历史的因果可执行重建。

### pnl_drivers

普通候选期末NAV 164105.81元，净PnL +64105.81元，与逐资产归因对账通过。部署Base和父策略净PnL分别-64.54/+49578.79元，候选相对净PnL差+64170.35/+14527.02元。主要绝对贡献为159851.SZ +25833.06元、159819.SZ +8721.30元、159998.SZ +8110.04元。最大单载体占绝对净贡献26.327%。逐载体归因完整，细分资产类别在身份中缺失。

### risk_and_regimes

普通候选年化/波动/回撤为7.795%/14.631%/-21.442%，部署Base为-0.010%/7.127%/-21.786%，直接父策略为6.292%/24.904%/-35.081%。日度ES95候选/Base/父策略为2.052%/1.057%/3.368%。较弱冻结阶段为regime_075_above_mean_stress 2026-07-13至2026-07-17区间收益-4.714%、区间回撤-4.714%。regime_008_above_mean_stress 2020-07-17至2020-10-26区间收益-4.671%、区间回撤-7.727%。阶段数据是原账户切片，年中持仓和现金延续。

账户结果 SHA 2b236a81ba7a01acfc79da20fbf4073feb96eac0e82fa44df1c1fd5fa012735c

## I24-A03 cash_start_2020

### controls_and_qualification

control:direct_parent的普通/成本/T+2年化差为-15.019/-14.449/-6.721个百分点。control:sign的普通/成本/T+2年化差为-28.317/-28.383/-26.548个百分点。control:identity的普通/成本/T+2年化差为+0.467/+0.360/+0.887个百分点。control:type的普通/成本/T+2年化差为-8.490/-8.499/-9.630个百分点。control:lag20的普通/成本/T+2年化差为-11.560/-11.603/-16.723个百分点。control:cash的普通/成本/T+2年化差为-0.947/-1.371/+0.055个百分点。本格原评价为blocked_qualification，实际失败项为deployed:cost:drawdown、deployed:cost:return、deployed:cost:volatility、deployed:delay:drawdown、deployed:delay:return、deployed:delay:volatility、deployed:normal:drawdown、deployed:normal:return、deployed:normal:sharpe、deployed:normal:volatility、qualification:capacity、qualification:cash_hurdle、qualification:effective_interventions、qualification:future_confirmation、qualification:negative_controls、qualification:point_in_time、qualification:power、qualification:risk_exposure、qualification:switching、qualification:switching_economics。相对部署Base实际持仓差的20会话有效干预块11，规划功效6.485%、MDE +19.194个百分点。原目标计数、实际成交记录和收益区块统计分别保留。当前历史首次公布、容量、未来确认、切换审阅限制见冻结资格原件。

### cost_and_exposure

普通候选平均现金60.171%、平均投资仓位39.829%，Base/父策略平均现金85.229%/14.792%。候选实际有成交记录133笔，显式佣金678.66元，嵌入成交价格的滑点387.28元。Base/父策略佣金为370.00/980.96元，滑点为255.52/851.69元。净PnL按已扣费用账表核算，滑点另列作摩擦描述。佣金3bp最低5元，滑点普通5bp、成本压力10bp，延迟按T+2实账。normal候选年化-0.947%、波动11.307%、最大回撤-7.727%。cost候选年化-1.371%、波动11.316%、最大回撤-7.777%。delay候选年化0.055%、波动11.252%、最大回撤-7.575%。现金、配权和交易摩擦同时变化，机制单独信息价值的归因受此限制。

### decision

本格账户与审计已完成，原结果为blocked_qualification。七个独立年度合并主判定为historical_fail。本格的单年活动/功效属于描述性证据，整体验证以七年合并和连续风险账户为准。部署替代资格为False。本结论范围为此次冻结因果重建，配置收益与盈利加速度的单独信息增量分别判断。结果、全部压力/控制和原件refs见financial-review-facts.json的cohorts.cash_start_2020。 旧机制增量主张被lag20控制与仓位差削弱；未排除解释为现金暴露、配权与来源修订。仅此冻结实现的判断成立，不能否定整个盈利信息家族。重开需事前固定、可区分仓位解释的最小控制及新的合法未暴露证据；不通过反复重测本窗口获得晋级。

### hypothesis

冻结问题是在2020-01-02至2020-12-31的243个会话、10万元独立空账中，检验按披露日期和冻结滞后规则处理的盈利增长加速度（首次发布版本未获证）配合原carrier和因果premium父策略，能否在真实费用/延迟后保留收益并降低风险。原NaN阈值暖机分支与固定2020-08-14五会话相位均按冻结定义执行。本次为已曝光历史的因果可执行重建。

### pnl_drivers

普通候选期末NAV 99087.06元，净PnL -912.94元，与逐资产归因对账通过。部署Base和父策略净PnL分别+3728.88/+13537.65元，候选相对净PnL差-4641.82/-14450.60元。主要绝对贡献为159996.SZ +2894.83元、159993.SZ -2709.21元、159994.SZ -2260.31元。最大单载体占绝对净贡献27.148%。逐载体归因完整，细分资产类别在身份中缺失。

### risk_and_regimes

普通候选年化/波动/回撤为-0.947%/11.307%/-7.727%，部署Base为3.870%/4.881%/-5.190%，直接父策略为14.073%/26.632%/-19.465%。日度ES95候选/Base/父策略为1.888%/0.711%/4.139%。较弱冻结阶段为regime_008_above_mean_stress 2020-07-17至2020-10-26区间收益-4.671%、区间回撤-7.727%。regime_004_above_mean_stress 2020-05-06至2020-05-22区间收益-1.543%、区间回撤-2.604%。阶段数据是原账户切片，年中持仓和现金延续。

账户结果 SHA d0bf90705c0656d5268a993567c53ccf70c1f72515eaa20a3ef2c28e2190b742

## I24-A03 cash_start_2021

### controls_and_qualification

control:direct_parent的普通/成本/T+2年化差为+14.206/+14.502/+15.935个百分点。control:sign的普通/成本/T+2年化差为+20.377/+20.258/+22.484个百分点。control:identity的普通/成本/T+2年化差为+6.679/+6.728/+4.587个百分点。control:type的普通/成本/T+2年化差为+7.286/+7.412/+7.385个百分点。control:lag20的普通/成本/T+2年化差为+8.649/+8.511/+7.622个百分点。control:cash的普通/成本/T+2年化差为+10.863/+10.065/+12.784个百分点。本格原评价为blocked_qualification，实际失败项为deployed:cost:drawdown、deployed:cost:volatility、deployed:delay:drawdown、deployed:delay:volatility、deployed:normal:drawdown、deployed:normal:volatility、qualification:capacity、qualification:future_confirmation、qualification:point_in_time、qualification:power、qualification:risk_exposure、qualification:switching。相对部署Base实际持仓差的20会话有效干预块12，规划功效6.581%、MDE +18.134个百分点。原目标计数、实际成交记录和收益区块统计分别保留。当前历史首次公布、容量、未来确认、切换审阅限制见冻结资格原件。

### cost_and_exposure

普通候选平均现金60.180%、平均投资仓位39.820%，Base/父策略平均现金73.540%/6.293%。候选实际有成交记录215笔，显式佣金1105.50元，嵌入成交价格的滑点753.74元。Base/父策略佣金为730.00/2080.09元，滑点为586.73/1032.40元。净PnL按已扣费用账表核算，滑点另列作摩擦描述。佣金3bp最低5元，滑点普通5bp、成本压力10bp，延迟按T+2实账。normal候选年化10.863%、波动10.838%、最大回撤-5.899%。cost候选年化10.065%、波动10.849%、最大回撤-5.927%。delay候选年化12.784%、波动10.913%、最大回撤-5.940%。现金、配权和交易摩擦同时变化，机制单独信息价值的归因受此限制。

### decision

本格账户与审计已完成，原结果为blocked_qualification。七个独立年度合并主判定为historical_fail。本格的单年活动/功效属于描述性证据，整体验证以七年合并和连续风险账户为准。部署替代资格为False。本结论范围为此次冻结因果重建，配置收益与盈利加速度的单独信息增量分别判断。结果、全部压力/控制和原件refs见financial-review-facts.json的cohorts.cash_start_2021。 旧机制增量主张被lag20控制与仓位差削弱；未排除解释为现金暴露、配权与来源修订。仅此冻结实现的判断成立，不能否定整个盈利信息家族。重开需事前固定、可区分仓位解释的最小控制及新的合法未暴露证据；不通过反复重测本窗口获得晋级。

### hypothesis

冻结问题是在2021-01-04至2021-12-31的243个会话、10万元独立空账中，检验按披露日期和冻结滞后规则处理的盈利增长加速度（首次发布版本未获证）配合原carrier和因果premium父策略，能否在真实费用/延迟后保留收益并降低风险。原NaN阈值暖机分支与固定2020-08-14五会话相位均按冻结定义执行。本次为已曝光历史的因果可执行重建。

### pnl_drivers

普通候选期末NAV 110455.56元，净PnL +10455.56元，与逐资产归因对账通过。部署Base和父策略净PnL分别+2170.37/-3225.49元，候选相对净PnL差+8285.19/+13681.05元。主要绝对贡献为159851.SZ +3030.82元、159870.SZ +2465.80元、159994.SZ +2068.79元。最大单载体占绝对净贡献18.507%。逐载体归因完整，细分资产类别在身份中缺失。

### risk_and_regimes

普通候选年化/波动/回撤为10.863%/10.838%/-5.899%，部署Base为2.252%/5.683%/-2.716%，直接父策略为-3.343%/18.714%/-15.172%。日度ES95候选/Base/父策略为1.577%/0.775%/2.419%。较弱冻结阶段为regime_010_above_mean_stress 2021-02-25至2021-05-10区间收益-2.673%、区间回撤-3.259%。regime_019_above_mean_calm 2021-07-13至2021-07-14区间收益-1.311%、区间回撤-1.311%。阶段数据是原账户切片，年中持仓和现金延续。

账户结果 SHA eb32f2e7647bff16eee02131a655e2695867421f38649cedf3ac8b41bcb61a9d

## I24-A03 cash_start_2022

### controls_and_qualification

control:direct_parent的普通/成本/T+2年化差为+33.076/+33.492/+32.104个百分点。control:sign的普通/成本/T+2年化差为+36.739/+36.661/+35.972个百分点。control:identity的普通/成本/T+2年化差为+24.441/+24.368/+23.751个百分点。control:type的普通/成本/T+2年化差为+3.745/+3.737/-0.334个百分点。control:lag20的普通/成本/T+2年化差为+8.135/+8.000/+7.845个百分点。control:cash的普通/成本/T+2年化差为+13.816/+12.917/+11.912个百分点。本格原评价为blocked_qualification，实际失败项为deployed:cost:drawdown、deployed:cost:volatility、deployed:delay:volatility、deployed:normal:drawdown、deployed:normal:volatility、qualification:capacity、qualification:future_confirmation、qualification:negative_controls、qualification:point_in_time、qualification:power、qualification:risk_exposure、qualification:switching。相对部署Base实际持仓差的20会话有效干预块12，规划功效6.451%、MDE +19.596个百分点。原目标计数、实际成交记录和收益区块统计分别保留。当前历史首次公布、容量、未来确认、切换审阅限制见冻结资格原件。

### cost_and_exposure

普通候选平均现金59.213%、平均投资仓位40.787%，Base/父策略平均现金77.416%/8.092%。候选实际有成交记录244笔，显式佣金1223.41元，嵌入成交价格的滑点814.54元。Base/父策略佣金为605.00/2573.77元，滑点为407.61/1214.91元。净PnL按已扣费用账表核算，滑点另列作摩擦描述。佣金3bp最低5元，滑点普通5bp、成本压力10bp，延迟按T+2实账。normal候选年化13.816%、波动13.307%、最大回撤-11.763%。cost候选年化12.917%、波动13.317%、最大回撤-12.027%。delay候选年化11.912%、波动12.934%、最大回撤-10.075%。现金、配权和交易摩擦同时变化，机制单独信息价值的归因受此限制。

### decision

本格账户与审计已完成，原结果为blocked_qualification。七个独立年度合并主判定为historical_fail。本格的单年活动/功效属于描述性证据，整体验证以七年合并和连续风险账户为准。部署替代资格为False。本结论范围为此次冻结因果重建，配置收益与盈利加速度的单独信息增量分别判断。结果、全部压力/控制和原件refs见financial-review-facts.json的cohorts.cash_start_2022。 旧机制增量主张被lag20控制与仓位差削弱；未排除解释为现金暴露、配权与来源修订。仅此冻结实现的判断成立，不能否定整个盈利信息家族。重开需事前固定、可区分仓位解释的最小控制及新的合法未暴露证据；不通过反复重测本窗口获得晋级。

### hypothesis

冻结问题是在2022-01-04至2022-12-30的242个会话、10万元独立空账中，检验按披露日期和冻结滞后规则处理的盈利增长加速度（首次发布版本未获证）配合原carrier和因果premium父策略，能否在真实费用/延迟后保留收益并降低风险。原NaN阈值暖机分支与固定2020-08-14五会话相位均按冻结定义执行。本次为已曝光历史的因果可执行重建。

### pnl_drivers

普通候选期末NAV 113232.69元，净PnL +13232.69元，与逐资产归因对账通过。部署Base和父策略净PnL分别-2292.31/-18572.02元，候选相对净PnL差+15525.00/+31804.71元。主要绝对贡献为159747.SZ +5853.50元、159742.SZ +5632.55元、159998.SZ +2985.91元。最大单载体占绝对净贡献22.392%。逐载体归因完整，细分资产类别在身份中缺失。

### risk_and_regimes

普通候选年化/波动/回撤为13.816%/13.307%/-11.763%，部署Base为-2.386%/7.704%/-8.050%，直接父策略为-19.260%/23.803%/-29.995%。日度ES95候选/Base/父策略为1.471%/1.045%/3.227%。较弱冻结阶段为regime_033_below_mean_stress 2022-11-16至2022-11-24区间收益-3.213%、区间回撤-3.315%。regime_030_below_mean_calm 2022-01-04至2022-03-16区间收益-1.434%、区间回撤-1.531%。阶段数据是原账户切片，年中持仓和现金延续。

账户结果 SHA 347496fa6a145e620ce2183fad8b99be711253105dcfae8ebca46b97372a8d19

## I24-A03 cash_start_2023

### controls_and_qualification

control:direct_parent的普通/成本/T+2年化差为-4.610/-4.387/+0.545个百分点。control:sign的普通/成本/T+2年化差为-16.328/-16.315/-17.123个百分点。control:identity的普通/成本/T+2年化差为-1.930/-2.035/-1.782个百分点。control:type的普通/成本/T+2年化差为+0.521/+0.450/-2.783个百分点。control:lag20的普通/成本/T+2年化差为-7.649/-7.630/-8.508个百分点。control:cash的普通/成本/T+2年化差为-5.224/-6.293/-3.294个百分点。本格原评价为blocked_qualification，实际失败项为deployed:cost:drawdown、deployed:cost:return、deployed:cost:volatility、deployed:delay:drawdown、deployed:delay:return、deployed:delay:volatility、deployed:normal:drawdown、deployed:normal:return、deployed:normal:sharpe、deployed:normal:volatility、qualification:capacity、qualification:cash_hurdle、qualification:future_confirmation、qualification:negative_controls、qualification:point_in_time、qualification:power、qualification:risk_exposure、qualification:switching、qualification:switching_economics。相对部署Base实际持仓差的20会话有效干预块12，规划功效6.913%、MDE +15.299个百分点。原目标计数、实际成交记录和收益区块统计分别保留。当前历史首次公布、容量、未来确认、切换审阅限制见冻结资格原件。

### cost_and_exposure

普通候选平均现金48.177%、平均投资仓位51.823%，Base/父策略平均现金71.914%/3.111%。候选实际有成交记录272笔，显式佣金1360.00元，嵌入成交价格的滑点1101.42元。Base/父策略佣金为765.00/2808.34元，滑点为577.46/1395.06元。净PnL按已扣费用账表核算，滑点另列作摩擦描述。佣金3bp最低5元，滑点普通5bp、成本压力10bp，延迟按T+2实账。normal候选年化-5.224%、波动13.001%、最大回撤-14.789%。cost候选年化-6.293%、波动13.007%、最大回撤-15.269%。delay候选年化-3.294%、波动12.872%、最大回撤-12.053%。现金、配权和交易摩擦同时变化，机制单独信息价值的归因受此限制。

### decision

本格账户与审计已完成，原结果为blocked_qualification。七个独立年度合并主判定为historical_fail。本格的单年活动/功效属于描述性证据，整体验证以七年合并和连续风险账户为准。部署替代资格为False。本结论范围为此次冻结因果重建，配置收益与盈利加速度的单独信息增量分别判断。结果、全部压力/控制和原件refs见financial-review-facts.json的cohorts.cash_start_2023。 旧机制增量主张被lag20控制与仓位差削弱；未排除解释为现金暴露、配权与来源修订。仅此冻结实现的判断成立，不能否定整个盈利信息家族。重开需事前固定、可区分仓位解释的最小控制及新的合法未暴露证据；不通过反复重测本窗口获得晋级。

### hypothesis

冻结问题是在2023-01-03至2023-12-29的242个会话、10万元独立空账中，检验按披露日期和冻结滞后规则处理的盈利增长加速度（首次发布版本未获证）配合原carrier和因果premium父策略，能否在真实费用/延迟后保留收益并降低风险。原NaN阈值暖机分支与固定2020-08-14五会话相位均按冻结定义执行。本次为已曝光历史的因果可执行重建。

### pnl_drivers

普通候选期末NAV 94978.28元，净PnL -5021.72元，与逐资产归因对账通过。部署Base和父策略净PnL分别+1118.24/-589.54元，候选相对净PnL差-6139.97/-4432.18元。主要绝对贡献为159869.SZ +4775.42元、159994.SZ -1748.54元、159870.SZ -1572.72元。最大单载体占绝对净贡献23.533%。逐载体归因完整，细分资产类别在身份中缺失。

### risk_and_regimes

普通候选年化/波动/回撤为-5.224%/13.001%/-14.789%，部署Base为1.165%/8.254%/-9.063%，直接父策略为-0.614%/21.264%/-21.242%。日度ES95候选/Base/父策略为1.794%/1.174%/2.730%。较弱冻结阶段为regime_050_below_mean_calm 2023-08-14至2023-12-29区间收益-12.158%、区间回撤-12.575%。regime_043_above_mean_calm 2023-05-04至2023-05-11区间收益-2.264%、区间回撤-2.264%。阶段数据是原账户切片，年中持仓和现金延续。

账户结果 SHA 8220d467dcf36ac4189c9d3cbb839b9146f630777f972f3cc173555e97e08c39

## I24-A03 cash_start_2024

### controls_and_qualification

control:direct_parent的普通/成本/T+2年化差为-23.643/-22.582/+1.405个百分点。control:sign的普通/成本/T+2年化差为+35.870/+35.556/+48.926个百分点。control:identity的普通/成本/T+2年化差为+13.524/+13.326/+19.317个百分点。control:type的普通/成本/T+2年化差为+17.411/+17.271/+18.872个百分点。control:lag20的普通/成本/T+2年化差为+7.061/+7.011/+13.277个百分点。control:cash的普通/成本/T+2年化差为+45.861/+44.453/+54.682个百分点。本格原评价为blocked_qualification，实际失败项为deployed:cost:drawdown、deployed:cost:volatility、deployed:delay:volatility、deployed:normal:drawdown、deployed:normal:volatility、qualification:capacity、qualification:future_confirmation、qualification:negative_controls、qualification:point_in_time、qualification:power、qualification:risk_exposure、qualification:switching。相对部署Base实际持仓差的20会话有效干预块12，规划功效5.684%、MDE +39.456个百分点。原目标计数、实际成交记录和收益区块统计分别保留。当前历史首次公布、容量、未来确认、切换审阅限制见冻结资格原件。

### cost_and_exposure

普通候选平均现金54.276%、平均投资仓位45.724%，Base/父策略平均现金76.804%/2.577%。候选实际有成交记录268笔，显式佣金1378.25元，嵌入成交价格的滑点1102.31元。Base/父策略佣金为760.62/2791.36元，滑点为547.93/1671.78元。净PnL按已扣费用账表核算，滑点另列作摩擦描述。佣金3bp最低5元，滑点普通5bp、成本压力10bp，延迟按T+2实账。normal候选年化45.861%、波动21.567%、最大回撤-8.867%。cost候选年化44.453%、波动21.560%、最大回撤-8.913%。delay候选年化54.682%、波动20.721%、最大回撤-9.656%。现金、配权和交易摩擦同时变化，机制单独信息价值的归因受此限制。

### decision

本格账户与审计已完成，原结果为blocked_qualification。七个独立年度合并主判定为historical_fail。本格的单年活动/功效属于描述性证据，整体验证以七年合并和连续风险账户为准。部署替代资格为False。本结论范围为此次冻结因果重建，配置收益与盈利加速度的单独信息增量分别判断。结果、全部压力/控制和原件refs见financial-review-facts.json的cohorts.cash_start_2024。 旧机制增量主张被lag20控制与仓位差削弱；未排除解释为现金暴露、配权与来源修订。仅此冻结实现的判断成立，不能否定整个盈利信息家族。重开需事前固定、可区分仓位解释的最小控制及新的合法未暴露证据；不通过反复重测本窗口获得晋级。

### hypothesis

冻结问题是在2024-01-02至2024-12-31的242个会话、10万元独立空账中，检验按披露日期和冻结滞后规则处理的盈利增长加速度（首次发布版本未获证）配合原carrier和因果premium父策略，能否在真实费用/延迟后保留收益并降低风险。原NaN阈值暖机分支与固定2020-08-14五会话相位均按冻结定义执行。本次为已曝光历史的因果可执行重建。

### pnl_drivers

普通候选期末NAV 143691.94元，净PnL +43691.94元，与逐资产归因对账通过。部署Base和父策略净PnL分别+6037.95/+65991.36元，候选相对净PnL差+37653.99/-22299.42元。主要绝对贡献为159851.SZ +18913.66元、159819.SZ +7872.53元、159852.SZ +6400.09元。最大单载体占绝对净贡献33.610%。逐载体归因完整，细分资产类别在身份中缺失。

### risk_and_regimes

普通候选年化/波动/回撤为45.861%/21.567%/-8.867%，部署Base为6.295%/7.470%/-5.209%，直接父策略为69.504%/31.005%/-12.543%。日度ES95候选/Base/父策略为2.337%/0.945%/3.276%。较弱冻结阶段为regime_051_above_mean_calm 2024-04-30至2024-06-11区间收益-1.426%、区间回撤-4.072%。regime_059_above_mean_calm 2024-07-19至2024-07-23区间收益-0.848%、区间回撤-0.848%。阶段数据是原账户切片，年中持仓和现金延续。

账户结果 SHA 491ea94ccde943bfff5b9afa20da500a1080484987a2ececee9790e85c61fd69

## I24-A03 cash_start_2025

### controls_and_qualification

control:direct_parent的普通/成本/T+2年化差为-20.103/-19.681/-19.893个百分点。control:sign的普通/成本/T+2年化差为-12.904/-12.657/-17.240个百分点。control:identity的普通/成本/T+2年化差为-20.756/-20.303/-18.867个百分点。control:type的普通/成本/T+2年化差为-5.997/-5.951/-5.503个百分点。control:lag20的普通/成本/T+2年化差为-4.688/-4.526/-5.629个百分点。control:cash的普通/成本/T+2年化差为+14.220/+13.156/+10.947个百分点。本格原评价为blocked_qualification，实际失败项为deployed:cost:drawdown、deployed:cost:volatility、deployed:delay:drawdown、deployed:delay:volatility、deployed:normal:drawdown、deployed:normal:volatility、qualification:capacity、qualification:future_confirmation、qualification:negative_controls、qualification:point_in_time、qualification:power、qualification:risk_exposure、qualification:switching。相对部署Base实际持仓差的20会话有效干预块12，规划功效6.225%、MDE +22.870个百分点。原目标计数、实际成交记录和收益区块统计分别保留。当前历史首次公布、容量、未来确认、切换审阅限制见冻结资格原件。

### cost_and_exposure

普通候选平均现金51.842%、平均投资仓位48.158%，Base/父策略平均现金76.922%/5.093%。候选实际有成交记录269笔，显式佣金1378.69元，嵌入成交价格的滑点1016.83元。Base/父策略佣金为700.00/3081.14元，滑点为486.63/1304.01元。净PnL按已扣费用账表核算，滑点另列作摩擦描述。佣金3bp最低5元，滑点普通5bp、成本压力10bp，延迟按T+2实账。normal候选年化14.220%、波动13.199%、最大回撤-10.194%。cost候选年化13.156%、波动13.187%、最大回撤-10.343%。delay候选年化10.947%、波动13.289%、最大回撤-9.675%。现金、配权和交易摩擦同时变化，机制单独信息价值的归因受此限制。

### decision

本格账户与审计已完成，原结果为blocked_qualification。七个独立年度合并主判定为historical_fail。本格的单年活动/功效属于描述性证据，整体验证以七年合并和连续风险账户为准。部署替代资格为False。本结论范围为此次冻结因果重建，配置收益与盈利加速度的单独信息增量分别判断。结果、全部压力/控制和原件refs见financial-review-facts.json的cohorts.cash_start_2025。 旧机制增量主张被lag20控制与仓位差削弱；未排除解释为现金暴露、配权与来源修订。仅此冻结实现的判断成立，不能否定整个盈利信息家族。重开需事前固定、可区分仓位解释的最小控制及新的合法未暴露证据；不通过反复重测本窗口获得晋级。

### hypothesis

冻结问题是在2025-01-02至2025-12-31的243个会话、10万元独立空账中，检验按披露日期和冻结滞后规则处理的盈利增长加速度（首次发布版本未获证）配合原carrier和因果premium父策略，能否在真实费用/延迟后保留收益并降低风险。原NaN阈值暖机分支与固定2020-08-14五会话相位均按冻结定义执行。本次为已曝光历史的因果可执行重建。

### pnl_drivers

普通候选期末NAV 113679.27元，净PnL +13679.27元，与逐资产归因对账通过。部署Base和父策略净PnL分别+5396.67/+32915.55元，候选相对净PnL差+8282.60/-19236.28元。主要绝对贡献为159994.SZ +5707.96元、159807.SZ +2366.53元、159901.SZ +2208.12元。最大单载体占绝对净贡献25.844%。逐载体归因完整，细分资产类别在身份中缺失。

### risk_and_regimes

普通候选年化/波动/回撤为14.220%/13.199%/-10.194%，部署Base为5.602%/7.534%/-6.851%，直接父策略为34.324%/23.011%/-18.998%。日度ES95候选/Base/父策略为1.937%/1.134%/3.110%。较弱冻结阶段为regime_063_above_mean_calm 2025-01-09至2025-04-07区间收益-1.723%、区间回撤-8.813%。regime_062_above_mean_stress 2025-01-02至2025-01-08区间收益-0.100%、区间回撤-0.100%。阶段数据是原账户切片，年中持仓和现金延续。

账户结果 SHA e30704b1aceabf5a406d5f3181889d5fa968f7776471216a32fe418a7274cb19

## I24-A03 cash_start_2026

### controls_and_qualification

control:direct_parent的普通/成本/T+2年化差为+12.024/+12.192/+13.646个百分点。control:sign的普通/成本/T+2年化差为-1.037/-1.123/+3.005个百分点。control:identity的普通/成本/T+2年化差为-2.223/-2.233/-3.814个百分点。control:type的普通/成本/T+2年化差为-4.452/-4.630/-2.794个百分点。control:lag20的普通/成本/T+2年化差为-1.884/-1.985/-3.945个百分点。control:cash的普通/成本/T+2年化差为-20.100/-21.022/-17.796个百分点。本格原评价为blocked_qualification，实际失败项为deployed:cost:drawdown、deployed:cost:return、deployed:cost:volatility、deployed:delay:drawdown、deployed:delay:return、deployed:delay:volatility、deployed:normal:drawdown、deployed:normal:return、deployed:normal:volatility、qualification:capacity、qualification:cash_hurdle、qualification:effective_interventions、qualification:future_confirmation、qualification:negative_controls、qualification:point_in_time、qualification:power、qualification:risk_exposure、qualification:switching、qualification:switching_economics。相对部署Base实际持仓差的20会话有效干预块10，规划功效5.936%、MDE +29.368个百分点。原目标计数、实际成交记录和收益区块统计分别保留。当前历史首次公布、容量、未来确认、切换审阅限制见冻结资格原件。

### cost_and_exposure

普通候选平均现金58.833%、平均投资仓位41.167%，Base/父策略平均现金72.236%/3.376%。候选实际有成交记录219笔，显式佣金1115.53元，嵌入成交价格的滑点827.58元。Base/父策略佣金为745.00/2304.50元，滑点为551.69/1216.20元。净PnL按已扣费用账表核算，滑点另列作摩擦描述。佣金3bp最低5元，滑点普通5bp、成本压力10bp，延迟按T+2实账。normal候选年化-20.100%、波动16.462%、最大回撤-20.473%。cost候选年化-21.022%、波动16.488%、最大回撤-21.100%。delay候选年化-17.796%、波动16.136%、最大回撤-17.772%。现金、配权和交易摩擦同时变化，机制单独信息价值的归因受此限制。

### decision

本格账户与审计已完成，原结果为blocked_qualification。七个独立年度合并主判定为historical_fail。本格的单年活动/功效属于描述性证据，整体验证以七年合并和连续风险账户为准。部署替代资格为False。本结论范围为此次冻结因果重建，配置收益与盈利加速度的单独信息增量分别判断。结果、全部压力/控制和原件refs见financial-review-facts.json的cohorts.cash_start_2026。 旧机制增量主张被lag20控制与仓位差削弱；未排除解释为现金暴露、配权与来源修订。仅此冻结实现的判断成立，不能否定整个盈利信息家族。重开需事前固定、可区分仓位解释的最小控制及新的合法未暴露证据；不通过反复重测本窗口获得晋级。

### hypothesis

冻结问题是在2026-01-05至2026-11-13的208个会话、10万元独立空账中，检验按披露日期和冻结滞后规则处理的盈利增长加速度（首次发布版本未获证）配合原carrier和因果premium父策略，能否在真实费用/延迟后保留收益并降低风险。原NaN阈值暖机分支与固定2020-08-14五会话相位均按冻结定义执行。本次为已曝光历史的因果可执行重建。

### pnl_drivers

普通候选期末NAV 83092.79元，净PnL -16907.21元，与逐资产归因对账通过。部署Base和父策略净PnL分别-16168.59/-27372.40元，候选相对净PnL差-738.62/+10465.19元。主要绝对贡献为159870.SZ -2776.31元、159998.SZ -2633.25元、159869.SZ -2031.68元。最大单载体占绝对净贡献13.986%。逐载体归因完整，细分资产类别在身份中缺失。

### risk_and_regimes

普通候选年化/波动/回撤为-20.100%/16.462%/-20.473%，部署Base为-19.239%/7.557%/-19.350%，直接父策略为-32.124%/26.797%/-32.432%。日度ES95候选/Base/父策略为2.688%/1.268%/3.840%。较弱冻结阶段为regime_075_above_mean_stress 2026-07-13至2026-07-17区间收益-4.714%、区间回撤-4.714%。regime_087_below_mean_calm 2026-10-12至2026-11-13区间收益-3.960%、区间回撤-5.261%。阶段数据是原账户切片，年中持仓和现金延续。

账户结果 SHA c6b230273ef44b781a7e4e059dace0fe1938b5d4ea61ce9d8ec61d06bb949378
