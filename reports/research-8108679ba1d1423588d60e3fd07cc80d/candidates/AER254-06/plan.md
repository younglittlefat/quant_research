# 隔夜报价变差的方向不对称与债券期限选择：收益前冻结

TEN511260与FIVE511010，T23:59已知最近64个不同SHIBOR底层日rate_on finite，latest underlying/available均age<=7calendar日，来源为国内日报价当日20:00，无新增一会话滞后。q_s=Decimal(str(rate_on_s))原1至4位小数报价，d_s=q_s-q_(s-1)，63个差分，U=sum(max(d_s,0)^2)，D=sum(max(-d_s,0)^2)，单位pp²；information U>D选FIVE100%，否则TEN100%，真实U=D（含全零）选TEN，不容忍带/滤波或归一化阈值。matched同63线性净变化q_last-q_first>0选FIVE否则TEN，用同Decimal零口径。parent重实现精确AER253-03近期21差分sample std(ddof1)>前42 std选FIVE，否则TEN，保其浮点std原定义；它是不同unsigned波动竞争统计量，不称删方向纯控制。fixed FIVE50/TEN50，five全FIVE，ten全TEN。source64+完整44risk63、两ETF最近63真实observed/currenteligible为所有角色sharedready；初始/中途失格全部精确当日Base回退。首次sharedready为t0，每t0+20k采用，失格reset置pending，下次ready采用当时统计且不改原相位；每日完整44Cov63向下cap<=Base/gross1、cap后不补债。information/matched/parent动态两国债都new_trade，必须首正目标资本及原账两腿实际新买/实持/主导切换；fixed两腿holding，five/ten各holding。50000原空仓、100份整手/最低5佣金与三原情景保持。

AER253-03 unsigned报价变化波动三景胜净变化但输TEN，更多TEN和现金仍解释结果；波动增大未区分资金报价上行收紧与下降释放。平方变差方向构成区分较大上行/下行报价移动，即使线性净变化相同也可能不同，检验其是否对长/中期限选择有净增量。上行变差占优选择FIVE来自较短久期承受长期限不利冲击较小的事前解释，下降或相等选择TEN；SHIBOR隔夜报价不是真实ETF融资成本、政策冲击或下一期利率已知，5/10年真实久期差和风险cap/费用可能主导，不能声称融资机制因果。

完整原25303 plan/review及periodv2已按NAS原SHA读；原64源产生近期21/前42不重叠std，matched仅最近21净变化，本项matched是同63净变化而非原matched完整身份。parent按本项shared64/采用相位与原25303代码重放，同坐标exact/allclose、原完整ready/targets/provider身份分别核，不重算有效旧账。中央SHIBOR有界检索及旧原文用于判family；这是known funding/term-allocation variance family variant，不以关键词未命中证明新颖，也不是旧unsigned控制换名。

若三景不胜同63净方向、原unsigned父、固定50/50或TEN/FIVE机会成本，或真实两国债轮选/实持未实现，不支持方向平方变差配置；只关闭本定义，保留原25303有限相对matched线索。最小重开需未曝光同定义合法报价与净执行、原事件功效/PIT首发/开盘容量/未来252日门，不调窗口、符号、比例或资金。

# AER254-06 替换方向草案（目标与收益前待父审读）

TEN511260与FIVE511010，T23:59已知最近64个不同SHIBOR底层日rate_on finite，latest underlying/available均age<=7calendar日，来源为国内日报价当日20:00，无新增一会话滞后。q_s=Decimal(str(rate_on_s))原1至4位小数报价，d_s=q_s-q_(s-1)，63个差分，U=sum(max(d_s,0)^2)，D=sum(max(-d_s,0)^2)，单位pp²；information U>D选FIVE100%，否则TEN100%，真实U=D（含全零）选TEN，不容忍带/滤波或归一化阈值。matched同63线性净变化q_last-q_first>0选FIVE否则TEN，用同Decimal零口径。parent重实现精确AER253-03近期21差分sample std(ddof1)>前42 std选FIVE，否则TEN，保其浮点std原定义；它是不同unsigned波动竞争统计量，不称删方向纯控制。fixed FIVE50/TEN50，five全FIVE，ten全TEN。source64+完整44risk63、两ETF最近63真实observed/currenteligible为所有角色sharedready；初始/中途失格全部精确当日Base回退。首次sharedready为t0，每t0+20k采用，失格reset置pending，下次ready采用当时统计且不改原相位；每日完整44Cov63向下cap<=Base/gross1、cap后不补债。information/matched/parent动态两国债都new_trade，必须首正目标资本及原账两腿实际新买/实持/主导切换；fixed两腿holding，five/ten各holding。50000原空仓、100份整手/最低5佣金与三原情景保持。

经济问题：AER253-03 unsigned报价变化波动三景胜净变化但输TEN，更多TEN和现金仍解释结果；波动增大未区分资金报价上行收紧与下降释放。平方变差方向构成区分较大上行/下行报价移动，即使线性净变化相同也可能不同，检验其是否对长/中期限选择有净增量。上行变差占优选择FIVE来自较短久期承受长期限不利冲击较小的事前解释，下降或相等选择TEN；SHIBOR隔夜报价不是真实ETF融资成本、政策冲击或下一期利率已知，5/10年真实久期差和风险cap/费用可能主导，不能声称融资机制因果。

历史/精确性边界：完整原25303 plan/review及periodv2已按NAS原SHA读；原64源产生近期21/前42不重叠std，matched仅最近21净变化，本项matched是同63净变化而非原matched完整身份。parent按本项shared64/采用相位与原25303代码重放，同坐标exact/allclose、原完整ready/targets/provider身份分别核，不重算有效旧账。中央SHIBOR有界检索及旧原文用于判family；这是known funding/term-allocation variance family variant，不以关键词未命中证明新颖，也不是旧unsigned控制换名。

失败与最小重开证据：若三景不胜同63净方向、原unsigned父、固定50/50或TEN/FIVE机会成本，或真实两国债轮选/实持未实现，不支持方向平方变差配置；只关闭本定义，保留原25303有限相对matched线索。最小重开需未曝光同定义合法报价与净执行、原事件功效/PIT首发/开盘容量/未来252日门，不调窗口、符号、比例或资金。

实际来源：FIVE511010原报价609日/609准入/609真实observed、经济return缺失0，一手最高13336.30元；50000原本金额足够不代表cap后首正目标必过，仍严格原资本门与最终原账。SHIBOR3393原表记录，最近64已知报价源可用日以audit实际609判定中分列，源可用与riskready/目标/成交/功效不互换。原表available当日20:00，v1审计文字误称一会话lag已由v2原clock纠正，计算一直用真实available_at。

[{"path": "D:\\git\\quant-research-aer-ten-20261002-10\\artifacts\\research-sessions\\research-8108679ba1d1423588d60e3fd07cc80d\\replacement-source-audit-v2.json", "sha256": "4d1c352ab17b05e70a11cc314141202f7fa65e59d8a04a78359725d2a2a2a586"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-10\\artifacts\\research-sessions\\research-8108679ba1d1423588d60e3fd07cc80d\\restored-originals\\shibor.parquet", "sha256": "5d5873a4add4fded653658e5d7d8996026f3e8f0f46fa286d08789dbd2cc5a33"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-10\\artifacts\\research-sessions\\research-8108679ba1d1423588d60e3fd07cc80d\\restored-originals\\etf-basic.parquet", "sha256": "f39c63db4600debbe25dd4d8f9b1859efdf32715d34510226bca58e2d21226ff"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-10\\artifacts\\research-sessions\\research-8108679ba1d1423588d60e3fd07cc80d\\history-readback.json", "sha256": "76f90eb68ae3a3b7a130012ce6624f3dcd0e4aab5fd1e626cb490bdf680f9428"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-10\\artifacts\\research-sessions\\research-8108679ba1d1423588d60e3fd07cc80d\\history-originals\\reports\\research-2850aedcad2d402aae2c9a8010c9a75d\\candidates\\AER253-03\\plan.md", "sha256": "817bfcf95c20a9329176f6dcba1578e0e198b4142b7e9389d40a9d8f62823ece"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-10\\artifacts\\research-sessions\\research-8108679ba1d1423588d60e3fd07cc80d\\history-originals\\reports\\research-2850aedcad2d402aae2c9a8010c9a75d\\candidates\\AER253-03\\review.md", "sha256": "4e1aba53b6e85c0f3a813a9c32ea630635254b099343a8ae3093cc61ee36991d"}, {"path": "D:\\git\\quant-research-aer-ten-20261002-10\\artifacts\\research-sessions\\research-8108679ba1d1423588d60e3fd07cc80d\\replacement-central-query.json", "sha256": "361a255f6f21e0d0c1b2311b3a99e523a4e31b913c818166bea2c0a403966285"}]

当前06目标/收益为零。02已获原批准，正在目标预检；06审核可在不运行另一个经济账户的步骤间准备。


父方向统一放行06；原01资本失败为零账户预筛不计N，06是不同经济问题，既有02至05冻结源码SHA保持。
