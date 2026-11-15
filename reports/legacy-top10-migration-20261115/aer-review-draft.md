# AER I77-D01 可执行重建财务复盘草稿

2026-11-15。Root审核与中央登记前草稿。八个独立周期、四角色、5bps正常/20bps成本/T+2共96个逻辑账户格已完成，保存审计、逐表SHA回读及独立PnL/NAV对账通过。公共collection已绑定。

## 周期结果

| 周期 | 情景 | 候选年化 | Base年化 | parent年化 | 固定控制年化 | 候选回撤 | 候选费用元 | 候选平均现金 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cash_start_2020 | normal | 25.505% | 35.715% | 24.552% | 30.642% | 8.512% | 1741.41 | 14.968% |
| cash_start_2020 | cost | 16.293% | 29.053% | 16.036% | 25.619% | 10.338% | 5350.39 | 15.426% |
| cash_start_2020 | delay | 39.286% | 47.167% | 37.808% | 38.113% | 8.181% | 1839.65 | 14.226% |
| cash_start_2021 | normal | -9.204% | -9.072% | -9.313% | -7.182% | 14.535% | 2245.51 | 9.614% |
| cash_start_2021 | cost | -19.893% | -18.006% | -19.659% | -14.167% | 23.343% | 7721.33 | 9.388% |
| cash_start_2021 | delay | -16.640% | -13.004% | -16.687% | -10.523% | 18.353% | 2115.21 | 9.160% |
| cash_start_2022 | normal | -1.268% | -0.209% | -1.808% | -2.698% | 8.924% | 1263.60 | 10.193% |
| cash_start_2022 | cost | -7.889% | -3.747% | -7.814% | -5.338% | 12.598% | 4490.71 | 8.200% |
| cash_start_2022 | delay | -1.378% | -0.499% | -2.713% | -2.716% | 9.298% | 1266.54 | 10.990% |
| cash_start_2023 | normal | 9.864% | 12.089% | 9.098% | 7.719% | 3.475% | 1469.12 | 12.382% |
| cash_start_2023 | cost | 2.014% | 7.153% | 1.863% | 4.150% | 6.985% | 5221.97 | 9.550% |
| cash_start_2023 | delay | 6.008% | 9.335% | 6.164% | 5.659% | 6.579% | 1401.36 | 10.965% |
| cash_start_2024 | normal | 4.877% | 1.308% | 4.877% | 2.694% | 5.304% | 1373.52 | 15.648% |
| cash_start_2024 | cost | -2.759% | -2.198% | -2.759% | -0.319% | 9.406% | 4948.80 | 16.897% |
| cash_start_2024 | delay | 11.495% | 4.452% | 11.495% | 5.314% | 4.383% | 1356.74 | 15.339% |
| cash_start_2025 | normal | 7.990% | 8.198% | 7.990% | 8.840% | 5.636% | 2060.84 | 9.592% |
| cash_start_2025 | cost | -3.622% | -1.555% | -3.622% | 1.700% | 9.424% | 7369.29 | 11.691% |
| cash_start_2025 | delay | 13.331% | 11.320% | 13.331% | 11.563% | 7.056% | 2075.59 | 9.829% |
| cash_start_2026 | normal | -3.743% | -1.040% | -2.905% | -2.802% | 5.716% | 1607.23 | 15.804% |
| cash_start_2026 | cost | -14.522% | -4.746% | -10.981% | -5.522% | 13.941% | 6170.80 | 13.089% |
| cash_start_2026 | delay | 0.595% | 1.385% | 0.832% | -1.147% | 4.232% | 1584.87 | 16.333% |
| continuous | normal | 4.280% | 7.186% | 3.882% | 5.521% | 18.341% | 14987.14 | 12.263% |
| continuous | cost | -5.626% | 0.970% | -5.358% | 1.202% | 45.003% | 39348.90 | 14.793% |
| continuous | delay | 5.925% | 8.544% | 5.536% | 6.503% | 22.867% | 16023.22 | 10.302% |

2026截至11月13日，年化与实际期间收益分列于JSON。独立年度不拼接连续净值。完整96格角色指标、载体参与、现金、费用、归因、滚动12/36月和冻结regime切片位于financial-review-facts.json。

## 实现与来源边界

收益前资本几何48项首次载体目标中22项不足100股一手。固定75/12.5/12.5只作配置意图诊断，实际持仓和511010参与逐格列明。主机制对照为unfiltered_parent。required列表为空的机器可行/implemented布尔不证明每路袖套实现。

各cohort真实Base影子独立空仓起账，lifecycle固定2017-08-24预热。三个执行情景共用冻结信号，费用按真实成交一次入账。当前真实Base替换旧state proxy、T+1替换旧同日收益代理等已获用户授权，旧headline和3/5/10bps曲线未继承。

511880有109个close由官方观察补齐，150个已有重叠值exact保持。511260的2018-08-17官方0行与原缺值保留。宏观最近观察按原ffill延续，首发/修订PIT、真实开盘深度、容量与未来确认限制保留。v3在首账户前耗尽原started_at起计6h预算，0账户；v4沿原时钟改有限24h后运行，原失败和时钟保留。

## cash_start_2020

### 假设

检验当前真实Base上生命周期股债替代与固定5bps准入能否以可接受净收益代价改善风险。主机制对照为同底仓同状态unfiltered_parent，独立正常成本Base影子、5万元整数手及T+1冻结规则保持。

### 收益来源

普通候选净PnL+12245.49元，Base/parent净PnL+17121.40/+11789.62元。主要绝对贡献为512690.SH+5809.22元、510300.SH+4166.27元、159915.SZ+2731.88元。510300.SH正目标135日、买单36笔、持仓134日；511010.SH正目标85日、买单14笔、持仓58日。全部逐载体净PnL与实际NAV逐日对账，载体合计包含Base成分，整只ETF贡献不可全部归于overlay。

### 风险与状态

normal候选年化25.505%、实际收益24.491%、波动13.895%、最大回撤8.512%。cost候选年化16.293%、实际收益15.668%、波动13.925%、最大回撤10.338%。delay候选年化39.286%、实际收益37.647%、波动14.733%、最大回撤8.181%。普通账户回撤峰/谷为2020-01-13/2020-05-22。冻结regime累计PnL最差为above_mean_stress、-680.99元。regime沿事前CSI300前一会话规则，连续回撤取真实连续账户，年度切片保留原峰值。

### 费用与暴露

普通候选/Base/parent平均现金14.968%/6.527%/15.766%，已扣费用1741.41/1090.10/1671.08元。候选经纪最低费部分1197.87元，已计费用的逆向滑点543.54元，净PnL不重复扣费。成本20bps/T+2候选费用5350.39/1839.65元。三情景目标逐值相同，实际持仓、现金与成交随执行变化。

### 控制与资格

候选对Base普通/成本/T+2年化差-10.210个百分点/-12.760个百分点/-7.881个百分点，对parent为+0.953个百分点/+0.257个百分点/+1.478个百分点，对fixed_sleeve为-5.137个百分点/-9.326个百分点/+1.173个百分点。固定控制511010正目标243日、买入0笔、持仓0日，平均实际权重0.000%，平均现金21.677%。冻结前22/48首次目标一手不足，required列表为空，机器implemented不证明完整75/12.5/12.5实现或风险匹配。control:unfiltered_parent:cost目标/有效干预3/3、规划功效16.735%、MDE+2.415个百分点，失败项development_mde,development_power,effective_interventions,interventions；control:unfiltered_parent:normal目标/有效干预3/3、规划功效12.055%、MDE+2.884个百分点，失败项development_mde,development_power,effective_interventions,interventions；deployed:cost目标/有效干预11/9、规划功效2.666%、MDE+9.977个百分点，失败项development_mde,development_power,effective_interventions,interventions；deployed:normal目标/有效干预11/10、规划功效2.894%、MDE+8.942个百分点，失败项development_mde,development_power,effective_interventions,interventions。留存修订版本、宏观旧值延续、首发PIT、开盘容量及未来确认限制保留。

### 决定

本格12个逻辑角色×情景已完成，公共原判insufficient_effective_sample，部署资格False。原活动/功效/资格门和实际整手约束保持。结论限于本冻结重建、5万元和当前来源。完整固定袖套及其他资金规模的效果仍未检验，旧I77收益代理保持独立历史身份。

## cash_start_2021

### 假设

检验当前真实Base上生命周期股债替代与固定5bps准入能否以可接受净收益代价改善风险。主机制对照为同底仓同状态unfiltered_parent，独立正常成本Base影子、5万元整数手及T+1冻结规则保持。

### 收益来源

普通候选净PnL-4445.11元，Base/parent净PnL-4381.12/-4497.96元。主要绝对贡献为510300.SH-2417.39元、512690.SH-901.11元、512100.SH-865.35元。510300.SH正目标106日、买单43笔、持仓105日；511010.SH正目标44日、买单9笔、持仓39日。全部逐载体净PnL与实际NAV逐日对账，载体合计包含Base成分，整只ETF贡献不可全部归于overlay。

### 风险与状态

normal候选年化-9.204%、实际收益-8.890%、波动11.747%、最大回撤14.535%。cost候选年化-19.893%、实际收益-19.256%、波动11.782%、最大回撤23.343%。delay候选年化-16.640%、实际收益-16.097%、波动11.324%、最大回撤18.353%。普通账户回撤峰/谷为2021-02-19/2021-12-22。冻结regime累计PnL最差为below_mean_calm、-3388.96元。regime沿事前CSI300前一会话规则，连续回撤取真实连续账户，年度切片保留原峰值。

### 费用与暴露

普通候选/Base/parent平均现金9.614%/6.818%/9.946%，已扣费用2245.51/1743.32/2166.86元。候选经纪最低费部分1429.82元，已计费用的逆向滑点815.69元，净PnL不重复扣费。成本20bps/T+2候选费用7721.33/2115.21元。三情景目标逐值相同，实际持仓、现金与成交随执行变化。

### 控制与资格

候选对Base普通/成本/T+2年化差-0.132个百分点/-1.887个百分点/-3.637个百分点，对parent为+0.109个百分点/-0.234个百分点/+0.046个百分点，对fixed_sleeve为-2.022个百分点/-5.726个百分点/-6.118个百分点。固定控制511010正目标243日、买入0笔、持仓0日，平均实际权重0.000%，平均现金17.954%。冻结前22/48首次目标一手不足，required列表为空，机器implemented不证明完整75/12.5/12.5实现或风险匹配。control:unfiltered_parent:cost目标/有效干预2/2、规划功效73.472%、MDE+1.075个百分点，失败项development_mde,development_power,effective_interventions,interventions；control:unfiltered_parent:normal目标/有效干预2/2、规划功效100.000%、MDE+0.256个百分点，失败项effective_interventions,interventions；deployed:cost目标/有效干预11/6、规划功效2.686%、MDE+9.869个百分点，失败项development_mde,development_power,effective_interventions,interventions；deployed:normal目标/有效干预11/6、规划功效3.271%、MDE+7.727个百分点，失败项development_mde,development_power,effective_interventions,interventions。留存修订版本、宏观旧值延续、首发PIT、开盘容量及未来确认限制保留。

### 决定

本格12个逻辑角色×情景已完成，公共原判insufficient_effective_sample，部署资格False。原活动/功效/资格门和实际整手约束保持。结论限于本冻结重建、5万元和当前来源。完整固定袖套及其他资金规模的效果仍未检验，旧I77收益代理保持独立历史身份。

## cash_start_2022

### 假设

检验当前真实Base上生命周期股债替代与固定5bps准入能否以可接受净收益代价改善风险。主机制对照为同底仓同状态unfiltered_parent，独立正常成本Base影子、5万元整数手及T+1冻结规则保持。

### 收益来源

普通候选净PnL-608.80元，Base/parent净PnL-100.51/-868.46元。主要绝对贡献为510300.SH-504.73元、512100.SH-293.34元、510880.SH+244.89元。510300.SH正目标77日、买单23笔、持仓76日；511010.SH正目标46日、买单6笔、持仓26日。全部逐载体净PnL与实际NAV逐日对账，载体合计包含Base成分，整只ETF贡献不可全部归于overlay。

### 风险与状态

normal候选年化-1.268%、实际收益-1.218%、波动6.448%、最大回撤8.924%。cost候选年化-7.889%、实际收益-7.588%、波动6.520%、最大回撤12.598%。delay候选年化-1.378%、实际收益-1.324%、波动6.393%、最大回撤9.298%。普通账户回撤峰/谷为2022-07-05/2022-12-23。冻结regime累计PnL最差为below_mean_calm、-1201.99元。regime沿事前CSI300前一会话规则，连续回撤取真实连续账户，年度切片保留原峰值。

### 费用与暴露

普通候选/Base/parent平均现金10.193%/5.680%/13.566%，已扣费用1263.60/596.11/1110.66元。候选经纪最低费部分824.39元，已计费用的逆向滑点439.21元，净PnL不重复扣费。成本20bps/T+2候选费用4490.71/1266.54元。三情景目标逐值相同，实际持仓、现金与成交随执行变化。

### 控制与资格

候选对Base普通/成本/T+2年化差-1.058个百分点/-4.142个百分点/-0.879个百分点，对parent为+0.540个百分点/-0.076个百分点/+1.335个百分点，对fixed_sleeve为+1.431个百分点/-2.551个百分点/+1.338个百分点。固定控制511010正目标242日、买入0笔、持仓0日，平均实际权重0.000%，平均现金16.968%。冻结前22/48首次目标一手不足，required列表为空，机器implemented不证明完整75/12.5/12.5实现或风险匹配。control:unfiltered_parent:cost目标/有效干预6/6、规划功效22.465%、MDE+2.076个百分点，失败项development_mde,development_power,effective_interventions,interventions；control:unfiltered_parent:normal目标/有效干预6/6、规划功效50.419%、MDE+1.369个百分点，失败项development_mde,development_power,effective_interventions,interventions；deployed:cost目标/有效干预10/7、规划功效6.088%、MDE+4.442个百分点，失败项development_mde,development_power,effective_interventions,interventions；deployed:normal目标/有效干预10/7、规划功效12.972%、MDE+2.768个百分点，失败项development_mde,development_power,effective_interventions,interventions。留存修订版本、宏观旧值延续、首发PIT、开盘容量及未来确认限制保留。

### 决定

本格12个逻辑角色×情景已完成，公共原判insufficient_effective_sample，部署资格False。原活动/功效/资格门和实际整手约束保持。结论限于本冻结重建、5万元和当前来源。完整固定袖套及其他资金规模的效果仍未检验，旧I77收益代理保持独立历史身份。

## cash_start_2023

### 假设

检验当前真实Base上生命周期股债替代与固定5bps准入能否以可接受净收益代价改善风险。主机制对照为同底仓同状态unfiltered_parent，独立正常成本Base影子、5万元整数手及T+1冻结规则保持。

### 收益来源

普通候选净PnL+4727.08元，Base/parent净PnL+5791.15/+4360.62元。主要绝对贡献为510300.SH+2433.46元、511260.SH+1019.22元、515000.SH+787.13元。510300.SH正目标90日、买单27笔、持仓90日；511010.SH正目标43日、买单8笔、持仓42日。全部逐载体净PnL与实际NAV逐日对账，载体合计包含Base成分，整只ETF贡献不可全部归于overlay。

### 风险与状态

normal候选年化9.864%、实际收益9.454%、波动6.706%、最大回撤3.475%。cost候选年化2.014%、实际收益1.933%、波动6.829%、最大回撤6.985%。delay候选年化6.008%、实际收益5.763%、波动7.230%、最大回撤6.579%。普通账户回撤峰/谷为2023-02-14/2023-03-08。冻结regime累计PnL最差为above_mean_calm、+1174.58元。regime沿事前CSI300前一会话规则，连续回撤取真实连续账户，年度切片保留原峰值。

### 费用与暴露

普通候选/Base/parent平均现金12.382%/8.330%/12.926%，已扣费用1469.12/804.25/1391.68元。候选经纪最低费部分946.03元，已计费用的逆向滑点523.09元，净PnL不重复扣费。成本20bps/T+2候选费用5221.97/1401.36元。三情景目标逐值相同，实际持仓、现金与成交随执行变化。

### 控制与资格

候选对Base普通/成本/T+2年化差-2.225个百分点/-5.139个百分点/-3.328个百分点，对parent为+0.766个百分点/+0.151个百分点/-0.156个百分点，对fixed_sleeve为+2.145个百分点/-2.136个百分点/+0.349个百分点。固定控制511010正目标242日、买入0笔、持仓0日，平均实际权重0.000%，平均现金18.401%。冻结前22/48首次目标一手不足，required列表为空，机器implemented不证明完整75/12.5/12.5实现或风险匹配。control:unfiltered_parent:cost目标/有效干预5/5、规划功效19.776%、MDE+2.215个百分点，失败项development_mde,development_power,effective_interventions,interventions；control:unfiltered_parent:normal目标/有效干预5/5、规划功效28.234%、MDE+1.851个百分点，失败项development_mde,development_power,effective_interventions,interventions；deployed:cost目标/有效干预10/9、规划功效8.608%、MDE+3.519个百分点，失败项development_mde,development_power,effective_interventions,interventions；deployed:normal目标/有效干预10/9、规划功效20.216%、MDE+2.190个百分点，失败项development_mde,development_power,effective_interventions,interventions。留存修订版本、宏观旧值延续、首发PIT、开盘容量及未来确认限制保留。

### 决定

本格12个逻辑角色×情景已完成，公共原判insufficient_effective_sample，部署资格False。原活动/功效/资格门和实际整手约束保持。结论限于本冻结重建、5万元和当前来源。完整固定袖套及其他资金规模的效果仍未检验，旧I77收益代理保持独立历史身份。

## cash_start_2024

### 假设

检验当前真实Base上生命周期股债替代与固定5bps准入能否以可接受净收益代价改善风险。主机制对照为同底仓同状态unfiltered_parent，独立正常成本Base影子、5万元整数手及T+1冻结规则保持。本格候选与parent目标完全相同，普通/成本/T+2比较格均保留。

### 收益来源

普通候选净PnL+2339.68元，Base/parent净PnL+627.93/+2339.68元。主要绝对贡献为511260.SH+2134.51元、510300.SH+994.86元、513500.SH-559.03元。510300.SH正目标133日、买单41笔、持仓133日；511010.SH正目标37日、买单4笔、持仓18日。全部逐载体净PnL与实际NAV逐日对账，载体合计包含Base成分，整只ETF贡献不可全部归于overlay。

### 风险与状态

normal候选年化4.877%、实际收益4.679%、波动9.110%、最大回撤5.304%。cost候选年化-2.759%、实际收益-2.651%、波动9.249%、最大回撤9.406%。delay候选年化11.495%、实际收益11.014%、波动9.781%、最大回撤4.383%。普通账户回撤峰/谷为2024-03-28/2024-09-25。冻结regime累计PnL最差为above_mean_stress、-1348.57元。regime沿事前CSI300前一会话规则，连续回撤取真实连续账户，年度切片保留原峰值。

### 费用与暴露

普通候选/Base/parent平均现金15.648%/14.713%/15.648%，已扣费用1373.52/602.67/1373.52元。候选经纪最低费部分921.05元，已计费用的逆向滑点452.47元，净PnL不重复扣费。成本20bps/T+2候选费用4948.80/1356.74元。三情景目标逐值相同，实际持仓、现金与成交随执行变化。

### 控制与资格

候选对Base普通/成本/T+2年化差+3.569个百分点/-0.561个百分点/+7.042个百分点，对parent为+0.000个百分点/+0.000个百分点/+0.000个百分点，对fixed_sleeve为+2.184个百分点/-2.440个百分点/+6.181个百分点。固定控制511010正目标242日、买入0笔、持仓0日，平均实际权重0.000%，平均现金32.366%。冻结前22/48首次目标一手不足，required列表为空，机器implemented不证明完整75/12.5/12.5实现或风险匹配。control:unfiltered_parent:cost目标/有效干预0/0、规划功效不可估、MDE不可估，失败项active_days,development_mde,development_power,effective_interventions,equity_gap,interventions,return_gap,weight_gap；control:unfiltered_parent:normal目标/有效干预0/0、规划功效不可估、MDE不可估，失败项active_days,development_mde,development_power,effective_interventions,equity_gap,interventions,return_gap,weight_gap；deployed:cost目标/有效干预11/10、规划功效1.876%、MDE+19.118个百分点，失败项development_mde,development_power,effective_interventions,interventions；deployed:normal目标/有效干预11/10、规划功效1.861%、MDE+19.504个百分点，失败项development_mde,development_power,effective_interventions,interventions。留存修订版本、宏观旧值延续、首发PIT、开盘容量及未来确认限制保留。

### 决定

本格12个逻辑角色×情景已完成，公共原判insufficient_effective_sample，部署资格False。原活动/功效/资格门和实际整手约束保持。本格候选与parent目标完全相同，普通/成本/T+2比较格均保留。结论限于本冻结重建、5万元和当前来源。完整固定袖套及其他资金规模的效果仍未检验，旧I77收益代理保持独立历史身份。

## cash_start_2025

### 假设

检验当前真实Base上生命周期股债替代与固定5bps准入能否以可接受净收益代价改善风险。主机制对照为同底仓同状态unfiltered_parent，独立正常成本Base影子、5万元整数手及T+1冻结规则保持。

### 收益来源

普通候选净PnL+3846.78元，Base/parent净PnL+3947.02/+3846.78元。主要绝对贡献为510300.SH+4370.84元、159920.SZ+2401.51元、159915.SZ-1823.46元。510300.SH正目标146日、买单37笔、持仓145日；511010.SH正目标76日、买单8笔、持仓41日。全部逐载体净PnL与实际NAV逐日对账，载体合计包含Base成分，整只ETF贡献不可全部归于overlay。

### 风险与状态

normal候选年化7.990%、实际收益7.694%、波动10.804%、最大回撤5.636%。cost候选年化-3.622%、实际收益-3.495%、波动10.995%、最大回撤9.424%。delay候选年化13.331%、实际收益12.826%、波动10.755%、最大回撤7.056%。普通账户回撤峰/谷为2025-10-09/2025-12-15。冻结regime累计PnL最差为below_mean_calm、-87.30元。regime沿事前CSI300前一会话规则，连续回撤取真实连续账户，年度切片保留原峰值。

### 费用与暴露

普通候选/Base/parent平均现金9.592%/6.773%/9.592%，已扣费用2060.84/1724.78/2060.84元。候选经纪最低费部分1324.93元，已计费用的逆向滑点735.91元，净PnL不重复扣费。成本20bps/T+2候选费用7369.29/2075.59元。三情景目标逐值相同，实际持仓、现金与成交随执行变化。

### 控制与资格

候选对Base普通/成本/T+2年化差-0.208个百分点/-2.067个百分点/+2.011个百分点，对parent为+0.000个百分点/+0.000个百分点/+0.000个百分点，对fixed_sleeve为-0.850个百分点/-5.322个百分点/+1.768个百分点。固定控制511010正目标243日、买入0笔、持仓0日，平均实际权重0.000%，平均现金17.820%。冻结前22/48首次目标一手不足，required列表为空，机器implemented不证明完整75/12.5/12.5实现或风险匹配。control:unfiltered_parent:cost目标/有效干预1/0、规划功效不可估、MDE不可估，失败项active_days,development_mde,development_power,effective_interventions,equity_gap,interventions,return_gap；control:unfiltered_parent:normal目标/有效干预1/0、规划功效不可估、MDE不可估，失败项active_days,development_mde,development_power,effective_interventions,equity_gap,interventions,return_gap；deployed:cost目标/有效干预10/7、规划功效5.370%、MDE+4.883个百分点，失败项development_mde,development_power,effective_interventions,interventions；deployed:normal目标/有效干预10/6、规划功效11.147%、MDE+3.015个百分点，失败项development_mde,development_power,effective_interventions,interventions。留存修订版本、宏观旧值延续、首发PIT、开盘容量及未来确认限制保留。

### 决定

本格12个逻辑角色×情景已完成，公共原判insufficient_effective_sample，部署资格False。原活动/功效/资格门和实际整手约束保持。结论限于本冻结重建、5万元和当前来源。完整固定袖套及其他资金规模的效果仍未检验，旧I77收益代理保持独立历史身份。

## cash_start_2026

### 假设

检验当前真实Base上生命周期股债替代与固定5bps准入能否以可接受净收益代价改善风险。主机制对照为同底仓同状态unfiltered_parent，独立正常成本Base影子、5万元整数手及T+1冻结规则保持。

### 收益来源

普通候选净PnL-1549.81元，Base/parent净PnL-429.40/-1201.78元。主要绝对贡献为510300.SH-973.75元、510500.SH-744.95元、515000.SH+333.12元。510300.SH正目标60日、买单18笔、持仓60日；511010.SH正目标43日、买单22笔、持仓38日。全部逐载体净PnL与实际NAV逐日对账，载体合计包含Base成分，整只ETF贡献不可全部归于overlay。

### 风险与状态

normal候选年化-3.743%、实际收益-3.100%、波动6.669%、最大回撤5.716%。cost候选年化-14.522%、实际收益-12.148%、波动6.621%、最大回撤13.941%。delay候选年化0.595%、实际收益0.491%、波动7.552%、最大回撤4.232%。普通账户回撤峰/谷为2026-01-12/2026-10-08。冻结regime累计PnL最差为above_mean_calm、-1453.49元。regime沿事前CSI300前一会话规则，连续回撤取真实连续账户，年度切片保留原峰值。

### 费用与暴露

普通候选/Base/parent平均现金15.804%/15.159%/16.809%，已扣费用1607.23/560.72/1204.97元。候选经纪最低费部分1014.77元，已计费用的逆向滑点592.46元，净PnL不重复扣费。成本20bps/T+2候选费用6170.80/1584.87元。三情景目标逐值相同，实际持仓、现金与成交随执行变化。

### 控制与资格

候选对Base普通/成本/T+2年化差-2.703个百分点/-9.777个百分点/-0.791个百分点，对parent为-0.838个百分点/-3.541个百分点/-0.238个百分点，对fixed_sleeve为-0.941个百分点/-9.001个百分点/+1.741个百分点。固定控制511010正目标208日、买入0笔、持仓0日，平均实际权重0.000%，平均现金30.384%。冻结前22/48首次目标一手不足，required列表为空，机器implemented不证明完整75/12.5/12.5实现或风险匹配。control:unfiltered_parent:cost目标/有效干预6/6、规划功效3.884%、MDE+6.463个百分点，失败项development_mde,development_power,effective_interventions,interventions；control:unfiltered_parent:normal目标/有效干预6/5、规划功效34.830%、MDE+1.665个百分点，失败项development_mde,development_power,effective_interventions,interventions；deployed:cost目标/有效干预10/8、规划功效2.318%、MDE+12.364个百分点，失败项development_mde,development_power,effective_interventions,interventions；deployed:normal目标/有效干预10/8、规划功效3.626%、MDE+6.919个百分点，失败项development_mde,development_power,effective_interventions,interventions。留存修订版本、宏观旧值延续、首发PIT、开盘容量及未来确认限制保留。

### 决定

本格12个逻辑角色×情景已完成，公共原判insufficient_effective_sample，部署资格False。原活动/功效/资格门和实际整手约束保持。结论限于本冻结重建、5万元和当前来源。完整固定袖套及其他资金规模的效果仍未检验，旧I77收益代理保持独立历史身份。

## continuous

### 假设

检验当前真实Base上生命周期股债替代与固定5bps准入能否以可接受净收益代价改善风险。主机制对照为同底仓同状态unfiltered_parent，独立正常成本Base影子、5万元整数手及T+1冻结规则保持。

### 收益来源

普通候选净PnL+15931.55元，Base/parent净PnL+29041.34/+14287.70元。主要绝对贡献为510300.SH+6797.49元、512690.SH+5544.10元、511260.SH+4558.59元。510300.SH正目标755日、买单254笔、持仓755日；511010.SH正目标388日、买单124笔、持仓361日。全部逐载体净PnL与实际NAV逐日对账，载体合计包含Base成分，整只ETF贡献不可全部归于overlay。

### 风险与状态

normal候选年化4.280%、实际收益31.863%、波动9.666%、最大回撤18.341%。cost候选年化-5.626%、实际收益-31.758%、波动9.730%、最大回撤45.003%。delay候选年化5.925%、实际收益46.207%、波动10.170%、最大回撤22.867%。普通账户回撤峰/谷为2021-02-19/2022-12-23。冻结regime累计PnL最差为below_mean_calm、-3728.46元。regime沿事前CSI300前一会话规则，连续回撤取真实连续账户，年度切片保留原峰值。

### 费用与暴露

普通候选/Base/parent平均现金12.263%/6.370%/12.569%，已扣费用14987.14/9222.76/13981.99元。候选经纪最低费部分9650.73元，已计费用的逆向滑点5336.41元，净PnL不重复扣费。成本20bps/T+2候选费用39348.90/16023.22元。三情景目标逐值相同，实际持仓、现金与成交随执行变化。

### 控制与资格

候选对Base普通/成本/T+2年化差-2.905个百分点/-6.596个百分点/-2.619个百分点，对parent为+0.398个百分点/-0.267个百分点/+0.389个百分点，对fixed_sleeve为-1.241个百分点/-6.828个百分点/-0.578个百分点。固定控制511010正目标1663日、买入0笔、持仓0日，平均实际权重0.000%，平均现金22.376%。冻结前22/48首次目标一手不足，required列表为空，机器implemented不证明完整75/12.5/12.5实现或风险匹配。control:unfiltered_parent:cost目标/有效干预23/23、规划功效53.870%、MDE+1.318个百分点，失败项development_mde,development_power；control:unfiltered_parent:normal目标/有效干预23/23、规划功效93.666%、MDE+0.818个百分点，失败项无；deployed:cost目标/有效干预72/56、规划功效5.224%、MDE+4.990个百分点，失败项development_mde,development_power；deployed:normal目标/有效干预72/64、规划功效5.669%、MDE+4.684个百分点，失败项development_mde,development_power。留存修订版本、宏观旧值延续、首发PIT、开盘容量及未来确认限制保留。

### 决定

本格12个逻辑角色×情景已完成，公共原判insufficient_effective_sample，部署资格False。原活动/功效/资格门和实际整手约束保持。结论限于本冻结重建、5万元和当前来源。完整固定袖套及其他资金规模的效果仍未检验，旧I77收益代理保持独立历史身份。

## 原件与核验

正式批次位于 \\fnos\backtesting_archive\quant_research\research\research-legacy-top10-aer-20261115\formal-batch-v4\batch.json，SHA ec53005394f791a72b7d7880294a091981bd5ac28a45d99528dbbe35b9bab9a3。
公共collection位于 \\fnos\backtesting_archive\quant_research\research\research-legacy-top10-aer-20261115\collection.json，SHA f7a354383885a3070ae66ce38a1d6291293aca3723451e5ee2761a5c790b6a78。
96逻辑格对应93个唯一account_id。最大逐日PnL误差3.08091330226e-11元、NAV误差1.45519152284e-11元、收益身份误差0。公共AER评价逐字段独立重算exact。
本阶段只读保存账表，账户执行、中央写入、src/tests改动与提交均为0。
