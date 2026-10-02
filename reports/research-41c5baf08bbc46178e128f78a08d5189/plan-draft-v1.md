# AER249 第5/10轮收益前方向草案v1

采用1已有实施改进+4探索，理由是AER247/248复杂动态规则多数未形成对强静态控制的持续优势；无依据继续调旧阈值。五式有不同经济驱动/来源或配置架构，均按已知家族variant，检索有界不称全历史新颖。此时零候选目标/零候选账户/未查看候选收益。

硬约束：真实部署Base同609日/5万元空仓；44收益列Cov63风险封顶、maxgross1、100整手/最低5元；普通5bps/T+1、压力20bps/T+1、延迟5bps/T+2。12目标/有效事件、42活动日、1pp80%功效、收益风险/Sharpe/PIT/开盘容量/未来新252日确认均保持。旧609日已曝光。静态holding与动态new_trade/真实篮子及主导变化分开；不修改原相邻反向成交政策。90/10不是资产或资本许可，意在避免此前30%股票+70%债风险封顶后万元债一手失踪，但首正与完整原生路径仍需实际核验。

共同数据：当前正式snapshot entries实际含valuation/shares/treasury/fx，基于保留准入原件使用；每来源按available_at<=23:59 Asia/Shanghai、最新发布与基础日<=10日防陈旧。252估值和21宏观均是实际不同基础日发布，复制到会话不增加信息事件。原生准备还核来源/报价/日历，缺证不自动修订合同。各式所有角色按相同ready：full44 finite63风险、活跃Base及式需ETF observed63、当日全部式ETF eligible及式需源数据完整；若失败共同Base。t0首ready；其后每t0+20k重选，scheduled日缺口pending，next ready补选且保留原相位，fallback保留状态。1的初始权重永不再次估计。所有角色独立风险下缩放，未用全期实现风险收益配权。

1. 首信号协方差结构风险配置保持（已有方向实施改进）。股/长债/黄金的结构风险权重只在首个共同ready日用63Cov估计一次，此后保持初始raw权重；每天完整44Cov63向下风险封顶。matched精确AER248-01 information（每t0+20k重新估ERC），fixed原20CN/60TEN/20GOLD，ten全TEN，gold全GOLD。所有角色同原父共同ready，缺口共同Base、内部初始权重保持，恢复不再估计。初始解仍同原ERC正x_i(Sx)_i=1/3，求解原数值边界保持。必要CN/TEN/GOLD按holding声明；本式问停止估计更新能否降低费用而保留结构分散，非实际固定份额买持、非原控制改名。旧ERC对逆波三情景不稳，且全TEN多数指标更好；本式若不能对精确滚动父及低换手TEN持续改善则不支持部署。

2. 同指数历史基准校准的大小盘估值配置（独立经济探索，known-family variant）。CN=159919跟踪000300，MID=159922跟踪000905；只在23:59前已available的每指数最后252个distinct trade_date、positive finite pe_ttm观测计算score=-log(最新PE/该252观测PE中位数)，每t0+20k选择score较大者给10%，TEN90%。同分代码升序；不将中位PE当未来盈利预测、不按收益估风险权重。matched固定CN10/TEN90，fixed CN5/MID5/TEN90，mid MID10/TEN90，ten全TEN。A19603跨族raw倒数PE比较性弱且失败；本式只比较各自相对已知历史倍数偏离，仍为估值家族variant，不把新映射当首创。若只靠事后较好的单资产或本金闲置解释、输固定各半/单腿/TEN则否定本式增量。

3. 同沪深300双载体的已公布净值相对基差选择（独立经济探索，known-family variant）。载体159919与510300。同形成cutoff<=23:59的两只NAV取最新共同underlying trade_date，要求两只available_at均<=cutoff且发布年龄/基础日期年龄各<=10日；将每只该同underlying日raw_close除该日nav再减1，选择premium最小者10%、TEN90%，t0+20k重选。同分代码升序；不把迟报NAV与当前价混比、不称同步套利或可执行折价。matched固定15991910/TEN90，fixed双载体各5/TEN90，ten全TEN。A19610国内NAV偏离加广泛趋势评分失败；本式是同指数经济敞口内以相同基础日比较载体基差，排除跨资产价值因素，问迟报价格偏离是否有可交易持续纠正。两只在本窗无份额拆分行动，现金分红仍原生处理。若换载体净值差不足摩擦或真实轮换未发生则本式不获支持。

4. 美国实际利率机会成本的黄金风险袖（独立经济探索，known-family variant）。treasury.y10_real为美国十年实际年利率百分数，cutoff前最近21个distinct trade_date可用发布观测，delta=最后-倒数21；每t0+20k仅delta<0时配置GOLD10/TEN90，否则TEN100。matched固定GOLD10/TEN90，gold全GOLD，ten全TEN；统一完整44风险封顶。A19604美国breakeven变化映射中国多实物族失败，Trend42 realyield映射成长股也属既有家族；本式把无息黄金的利率机会成本作为特定可证伪通道，不声称中国通胀或真实黄金因果。若输固定黄金预算/纯TEN或仅仓位变化，关闭此实际利率条件投资实现。GOLD动态new_trade、TEN核心holding；静态角色holding。

5. 人民币汇率代理剥离后的内地与港股相对趋势（独立经济探索，known-family variant）。CN159919与HK159920；每t0+20k比较CN最后20真实经济收益log1p和，与HK该20收益log1p和减cutoff前USDCNH最近21个distinct trade_date发布价的log(last/first)。选高者10%、TEN90%；matched未减FX的同20日相对趋势，fixed CN5/HK5/TEN90，hk HK10/TEN90，ten全TEN。USDCNH为CNH每美元，升值方向是人民币贬值；这是非同步币值代理，不能称精确HKD/CNY转换、外盘同步指数或本币纯股权收益。A19607为EURUSD/USDJPY跨地域映射；AER23805港股价格分歧失败；本式问已知汇率重估是否误导股权相对趋势，属于已知汇率/趋势家族交叉variant，非换窗。若相对raw未有三情景收益风险增量或输固定/单HK/TEN，不归因汇率信息有效。

来源审计：{"path": "D:\\git\\quant-research-aer-ten-20261002-05\\artifacts\\research-sessions\\research-41c5baf08bbc46178e128f78a08d5189\\selected-source-capability.json", "sha256": "b6a491984f5fdcefbd96331e7922bfaf600fcd17caade35c00cbb1806ee39e34"}
当前准入快照与来源metadata：{"path": "D:\\git\\quant-research-aer-ten-20261002-05\\artifacts\\research-sessions\\research-41c5baf08bbc46178e128f78a08d5189\\current-nonprice-sources.json", "sha256": "dc4377de7ed62610d8b66fe803cd82bccf14efef6680302a1c0c29e147878f15"}
44/42/36/28层级清点：{"path": "D:\\git\\quant-research-aer-ten-20261002-05\\artifacts\\research-sessions\\research-41c5baf08bbc46178e128f78a08d5189\\source-audit.json", "sha256": "9c4e5954742a5c21805c2f5f48b2f67ad6fd9933cccdd7791527b500b5368886"}
历史原件回读：{"path": "D:\\git\\quant-research-aer-ten-20261002-05\\artifacts\\research-sessions\\research-41c5baf08bbc46178e128f78a08d5189\\history-readback.json", "sha256": "b24120bf94d2f6c8851a6bc656f2f3c6e3bcd4725fd54e57ca2853cdb2804d58"}
精确旧机制NAS回读：{"path": "D:\\git\\quant-research-aer-ten-20261002-05\\artifacts\\research-sessions\\research-41c5baf08bbc46178e128f78a08d5189\\legacy-history-readback.json", "sha256": "1936ce957c29ee90f1e30a02c9a0afcb9a32341105a2230eaa8d9740331ba1a3"}

PIT能力：供应商留存版+保守available_at可排除显式未来发布，不能恢复首发修订；宏观重复填充、非同步FX与当前NAV估值不可伪称确认，保持资格缺口。第一项完整六项复盘交父后才推进其余。至少5不同完整候选与有账尝试R=M/ready、全部源/账/代码/失败NAS异目录回读后结案，不部署或放宽原门。

## 精确历史SHA
- reports\research-cb04ee0ae48d4e2ea13f89a3bfd4b04a\candidates\AER247-01\review.md SHA 8ce631d35d4abe4a19479d06bce0c7be1ef82fbc8b7af53f625b0e29f74e619f
- reports\research-cb04ee0ae48d4e2ea13f89a3bfd4b04a\candidates\AER247-02\review.md SHA d71acee3c98e9b60446cd8f86f1c9fa1d6d468b0ce12a93e862f1aff38a6b6fe
- reports\research-cb04ee0ae48d4e2ea13f89a3bfd4b04a\candidates\AER247-03\review.md SHA 49db9992eef2ae1e2652b89154c5b4cfa8be9c03efdcea8709dcc34873d9ac52
- reports\research-cb04ee0ae48d4e2ea13f89a3bfd4b04a\candidates\AER247-06\review.md SHA a790a6664b4f60169ae00c3267445844a934fd0feb1fc765bb778194a13b0859
- reports\research-cb04ee0ae48d4e2ea13f89a3bfd4b04a\candidates\AER247-07\review.md SHA 66c9150182ef33268fc0a4495ca663c1add1a379c76fdf67d0df1ecb7788b118
- reports\research-cb04ee0ae48d4e2ea13f89a3bfd4b04a\README.md SHA b847b23ab8beb91faaa2a0e3e32015d877a2740b90336f5cd9db159ad8364d8b
- reports\research-cb04ee0ae48d4e2ea13f89a3bfd4b04a\plan.md SHA 795314f5d96c327c0442f941697887a0a1c5964b609e15ae2448906365f8f907
- tools\research\research-cb04ee0ae48d4e2ea13f89a3bfd4b04a\provider.py SHA 8e5832497ade53e975dbaa991944d8340fe6f1e393f10f457c2bd02525fa0aac
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-01\review.md SHA 21771d25be3eaa280849c055e9eb7b6546feaccd56cdc9671ce8b60b4440f3d4
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-02\review.md SHA 04cc2399c4d671d4f3e7671410e800bc1aa84dfdac277d4f0982b223177552d7
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-03\review.md SHA 9b6aaf2af1b922d4aa87408e84b28d49a422231271a9b36f37b024aa60ff27fd
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-04\review.md SHA 7517654553f6578817b5f66b9d54c537f7997150375b975efe3fc0f8deb97d71
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-05\review.md SHA b7b44fe2b0ea8b2440cc2ddf2c7bba2a65a32c8e727f32a6776507111fa1c6d2
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-01\erc-implementation-addendum.md SHA 9013e6783a5c6f587e3789aa7685cc9ec81b882d49b07721e7b0291e0ec51f24
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-01\hypothesis-addendum.md SHA b534017976bdedffa154ea4a1961d6a8028965cf49faa24c64f8667b049cb2a4
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-02\hypothesis-addendum.md SHA 245b138f1cf02150108a8744292a499fc18ae1d94924ad08c70978565d19cbe0
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-02\industry-implementation-addendum.md SHA 62e7426e7647f1144ff2a3dd93ba2da6c6b8c89862dac32799c5b570c0223f6d
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-02\selection-count-addendum-v2.md SHA 10f94dc5c327854dfb3dfd938731dc4a98690a2da9e34bfbd9817746492b54fb
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-03\hypothesis-addendum.md SHA e03e652631128116f9e60316b0b319aa8813e6dc9ec3904a9d1a0f1030e56bdd
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-03\industry-implementation-addendum.md SHA 7454336f179f3850486dacf452a45e1766af9f999b08ecc0c7c2ae632c556200
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-03\selection-count-addendum-v2.md SHA 98e36b52202b2997d7ef05763bc9f79688116551ff5317e5644e8a4ccb8f50f7
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-04\hypothesis-addendum.md SHA 6a33850371f0389fc47a10a6568af372b7abc1db9002ff3e5160d4551b6f1707
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-04\required-leg-zero-holding-addendum.md SHA a87f466747e4d0589e2f0fcaed501083a0e3aa5ebc6013fb47b0ffadc62939b5
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-05\hypothesis-addendum.md SHA 39dba3c4da1e48125acbde4e69be3ea1c0ee0ac45be1c73f6e98c750fdc3cfb9
- reports\research-e87a2cf51dde4757a8f79d6aca273019\candidates\AER248-05\required-leg-zero-holding-addendum.md SHA 3d32c8b5c4d295ce2fbdfdebf5aad7323f969ef7361112df5d84dfd66888d81d
- reports\research-e87a2cf51dde4757a8f79d6aca273019\README.md SHA f9412c80492fb2ccfab83cefb76179306de45a12b40485f815f8a406e018fc8c
- reports\research-e87a2cf51dde4757a8f79d6aca273019\plan.md SHA 033a918ae3cbe41cd7a2377bedb53a2d46656641fc769af87349728ca2689e47
- tools\research\research-e87a2cf51dde4757a8f79d6aca273019\provider.py SHA 87e66f1dfa3a60ac783573342cb5a4ac8bfc8b0a1eb1bb10d11625b7c60bb27f
- tools\research\research-cb04ee0ae48d4e2ea13f89a3bfd4b04a\provider-extra.py SHA 1d4ae6665ebc9aaeaba8c54ec75b852f5a43f6688f86c59c51a9b04580a5d35d
- tools\research\research-e87a2cf51dde4757a8f79d6aca273019\provider-v3.py SHA e93d3c1f0f6557d29ff5d15964b72c5ba54ceed145ddd951f6f266cef46d6ff5
- reports\aer-ten-rounds-20261002\README.md SHA f5c37712842a55cef838eedfcaf04fb401e80407781f036db49132c764fea722
- docs\adaptive-etf-funding-development.md SHA dc9c7c22e13711b9d4f4fd9b856d1a6adef52259a18355abcf6c9ee4533e8c74
- docs\adaptive-etf-efficiency-new-round.md SHA 95e451bae453e2368802246cbb69ba7f929431b722eace2d48b47f896dc77d13
- reports/second-pass-v1/items/A196-03.md SHA ca770636fc69dc596d66e5d61cff2062adf08964e96620ee6fab68df6e3640e1
- reports/second-pass-v1/items/A196-04.md SHA 34d309a7ae48a004482b7947a65e7cb9e5aab3e730c3319130997afe819507af
- reports/second-pass-v1/items/A196-07.md SHA f5b87d2153c319c538eeeb53068217a76dd39cb202b3639b835c0d19b9c38829
- reports/second-pass-v1/items/A196-10.md SHA 388ce7f15fff8b243eaeecc4f84ce3d24b7092e967e08b8bdd50c3abd3cc49d6
- src/quant_research/lanes/etf.py SHA 7e7f361ab9a7a22ed1fcda47032367749348fecd6be7b467bd7763d61afd19cf
- src/quant_research/lanes/definitions.py SHA 894eb97bb73b844ec52648afbd4c2b06c26e6c18529fc6b98c9db47e716e4a55
