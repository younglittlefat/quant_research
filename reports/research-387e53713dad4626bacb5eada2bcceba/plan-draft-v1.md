# AER250 第6/10轮收益前方向草案v1

尚未生成候选目标、资本探针或账户收益。此稿待父精确历史/来源/公式审读后才冻结。

中央AER250/run research-387e53713dad4626bacb5eada2bcceba。2021-07-01至2023-12-29共609曝光会话，50000元空仓，每项真实44ETF每日Base完整三情景并列；正常5bps/T+1、20bps/T+1、5bps/T+2，100份整手、最低5元与原政策，20bps含3bps比例佣金（或最低5元）加17bps不利滑点。完整44Cov63有限且当日Base正载体/本式源载体63日observed、当日形成可交易和原权限通过，否则所有机制控制同Base回退；各自向下封顶不超过当前Base方差/maxgross1，绝不向上放大。初始零选择是已初始化合法状态。01/02每日重算；03/04/05共同首次ready相位t0+20k，失败pending保持相位及选择但当日共同Base回退。候选和动态控制必须有新规则真实组新买/实持/选择与主导变化核验，静态对照事前holding；无预定必选单腿的轮选required最小集为空是备选载体性质，另强制该组实际新买>0且实持>0以及至少一次真实选择变动，不将未实施计N。02gold为必要new_trade，01需当前Base广泛/参照组实际新买及预算差。固定全部holding。原12目标/有效事件、42活动、1pp/80%功效、净收益+1pp/Sharpe+0.1/风险不增、PIT/容量/未来252新日均保持；T+2原有效/功效未独立执行则不作通过宣称。全部已曝光，未知首发vintage及开盘深度不冒称修复。五项不同问题按2已有改进+2探索+1灵活安排，均家族variant，来源与机制未证的新颖性保持未知。所有已回测attempt100%六项复盘，首项交父实际审读校准后再第二项，五项N>=5/R=M/ready及NAS异目录原SHA回读后结案。不重开旧摩擦阈值，不安装环境、不改公共经济合同或生产。

## 1. 每日Base外部守卫的连续证据预算

逐T读取原prefix的实际target_weights、model_score和对应metadata。优先latest_rebalance_event、否则latest_trace，只接受其broad/reference二元集合覆盖实际Base正权重；两者同名时保持Base，无可匹配身份则全部同Base回退。用截至T最后63个finite原model_score的样本标准差sigma_s（>0），z=(score-(-0.0025))/sigma_s。candidate broad份额q=0.5+0.25*tanh(z)，reference=1-q；当broad==reference保持Base。每T独立风险封顶。matched是同身份但无score的各半，threshold是同身份且score>-0.0025时q=.75否则.25，fixed_cn是全510300，ten全511260。原Base另独立并列，不把threshold重建称精确Base。0.25/0.75沿原守卫预算两端，中点和原63历史score噪声尺度固定；tanh是连续有界响应，不校准成概率/期望收益，也不拟合系数。

经济假设与失效：原二值external guard丢弃信号强弱，连续风险相对证据预算可能减少阈值附近预算反跳并改善保留每日本身候选身份后的部署价值；预测尺度不稳定或弱信号无信息会使之失败。

历史分类与差异：I77阈值/缓冲和A197/AER220目标平均保持关闭；本式不保留旧仓、不延迟、不扣估费、不改目标平均窗，测试原signal强弱预算且保留各半/二值和静态机会成本。精确旧I77概率相关定义缺原合同，分类保守variant/旧覆盖未知。

可推翻：原生机制没有真实发生、不能在普通/20bps/T+2相对Base与全部事前强固定/去机制对照解释净风险收益、费用及现金，则关闭本精确实现；事件或功效不足禁止推进正式确认，不扩成全家族无效。

## 2. 当前Base组合与黄金的边际风险分散

每T完整44维Cov63为S，真实当前Base权重b，黄金单位向量g，vb=bSb、vg=gSg、c=bSg；a=clip((vb-c)/(vb+vg-2c),0,1)，分母<=1e-28时a=0。candidate raw=(1-a)b+a*g；不加相关性符号门、不择未来收益。matched移除S非对角项按同式得到a_diag，并再用真实S封顶；fixed是Base和gold各半；gold全gold；ten全ten。所有角色按各自raw完整S仅向下封顶至当前Base风险。每日当前Base由既有策略可改变其资产组成，本式不改该内部选择，只调整组合整体与黄金之间的防御预算。

经济假设与失效：真实Base在权益时期集中于共同风险、在国债时期久期占优，黄金的边际协动而非单体低波可能给当前组合提供资本分散；相关不稳定或削掉有效Base风险溢价会反证。

历史分类与差异：AER226-01已有二元GMV仅负相关分支、非负相关低波并以固定159919/gold为对象；AER220-06已有独立四腿GMV。这里是每日动态Base组合+gold的无符号门投影，保留GMV为已知家族variant，不把公式算法叫新颖。父原SHA及两种简单固定机会成本保留。

可推翻：原生机制没有真实发生、不能在普通/20bps/T+2相对Base与全部事前强固定/去机制对照解释净风险收益、费用及现金，则关闭本精确实现；事件或功效不足禁止推进正式确认，不扩成全家族无效。

## 3. 国内资金期限结构的银行与地产资本传导

已准入SHIBOR每T23:59取最后已available且底层日<=T的distinct trade_date，rate_3m和rate_on均finite、最新底层和发布各<=7日；spread=rate_3m-rate_on（pp，可正负）。首次共同ready t0及t0+20k选择：spread>0持512800银行，否则512200地产，raw100%；同分0选地产。matched两行业固定各半；reverse对调两行业；bank全银行；property全地产；ten全十年债。每日完整44Cov63风险封顶。SHIBOR只是期限资金成本代理，不是银行净息差、按揭利润或地产融资到账。

经济假设与失效：短端资金压力相对中期资金曲线可能对借短贷长中介与高杠杆地产产生不同相对估值风险；曲线不代表真实业务资产负债成本或宏观冲击共同损伤两者时失效。

历史分类与差异：A196-01使用同3m-ON对国债久期族加分，A196-02是1w变化乘流动性，A196-06为融资流量；旧资金交互Baseoverlay已存在不重做。此处两个不同经济行业的相对资本传导问题， known funding-family variant；无需把改变期限或新增邻阈值叫新信息。

可推翻：原生机制没有真实发生、不能在普通/20bps/T+2相对Base与全部事前强固定/去机制对照解释净风险收益、费用及现金，则关闭本精确实现；事件或功效不足禁止推进正式确认，不扩成全家族无效。

## 4. 有色金属期货与生产企业股票的相对价格修复

159980是上期有色金属期货指数ETF，512400是中证有色金属股票ETF。t0及每20官方会话计算各自最后20真实总收益log和，选择更低的腿raw100%，同分代码升序；matched选择更高腿，fixed两腿各半，future全159980，producer全512400，ten全511260。风险用完整44Cov63独立封顶。两载体非同底层、不可套利，不从ETF差推投入成本、库存、企业毛利或期货carry。

经济假设与失效：共享有色经济冲击的期货暴露与生产企业估值存在不同调整速度，阶段性落后者可能随后修复；期货滚动与股权风险溢价、成分差异或永久利润变化会令价差持续扩大。

历史分类与差异：AER220/旧C13已覆盖广泛相对反转，不宣称新排序指标。I181/I193有向价格利润传导的原PPI/投入边缺口不由本价格代理补齐；本式只检验这两个可投资资本暴露的相对修复，分类known-family variant，强单腿机会成本不能遗漏。

可推翻：原生机制没有真实发生、不能在普通/20bps/T+2相对Base与全部事前强固定/去机制对照解释净风险收益、费用及现金，则关闭本精确实现；事件或功效不足禁止推进正式确认，不扩成全家族无效。

## 5. 负跳空后的日内修复选择

CN159919与GOLD518880，每T前63个官方会话，以raw_open/raw_pre_close的log跳空g和raw_close/raw_open的log日内h。原行动表中现金ex_date或split effective_date发生的日期从两个角色共同有效日剔除；字段finite且positive、原observed为真。每腿至少45个有效日及8个g<0日；candidate按各腿这些负跳空日mean(h)高选raw100%，matched按同腿相同有效日无条件mean(h)高选；trend按同有效日mean(g+h)高；fixed两腿各半；cn全CN；gold全Gold；ten全TEN。仅t0+20k重选，每日完整44Cov63cap；g/h为排除已归档行动后的报价分解，未认证纯隔夜总收益/新闻因果。

经济假设与失效：同一载体在隔夜负价差后日内承接更强，可能反映短时冲击消化而不是无条件上涨能力；长夜冲击永久重估、全球异步市场和条件样本过少会使假设失效。

历史分类与差异：AER218-03是无条件sum63(g-h)最大，AER233-05是单日高开0.5%后下跌减半；五轮A03/A04/A05和I105跳空风险已知。FIRE67-01股票有相邻条件修复问题，不能充ETF来源认证。此处负跳空条件均值与无条件同日h去信息控制实质不同，仍variant且旧覆盖未知。

可推翻：原生机制没有真实发生、不能在普通/20bps/T+2相对Base与全部事前强固定/去机制对照解释净风险收益、费用及现金，则关闭本精确实现；事件或功效不足禁止推进正式确认，不扩成全家族无效。

## 实际来源与精确历史

新source能力：{"path": "D:\\git\\quant-research-aer-ten-20261002-06\\artifacts\\research-sessions\\research-387e53713dad4626bacb5eada2bcceba\\draft-source-capability.json", "sha256": "5be6825f0d7f8d027f68a481f83f63381200ba918d94a5a767c2d425e930e525"}
原Base609日结构：{"path": "D:\\git\\quant-research-aer-ten-20261002-06\\artifacts\\research-sessions\\research-387e53713dad4626bacb5eada2bcceba\\base-window-structure.json", "sha256": "616399b266b84023bc3379673f28ee6f31ce4ff8dea6bcf981defc2211d2d03e"}
已NAS核原来源审计：{"path": "D:\\git\\quant-research-aer-ten-20261002-06\\artifacts\\research-sessions\\research-387e53713dad4626bacb5eada2bcceba\\source-audit.json", "sha256": "9c4e5954742a5c21805c2f5f48b2f67ad6fd9933cccdd7791527b500b5368886"}
历史readback仍运行，完整回执完成后追加v2，不以未命中证明新颖。
- reports/research-3ca2a28961a14363ab020bab0fbc892d/plan.md SHA c6dda44e113154e78a8b0417c4d4ecfe8a04accd7f1bc63e6602de1f092faec6
- reports/research-64b679907d8e4af49b0eaa4af5e28a16/candidates/AER220-02/plan.md SHA 376aad9355bff66f339aa34748ecbec4ef252a44521de4499e7b59548f0223c8
- reports/research-64b679907d8e4af49b0eaa4af5e28a16/candidates/AER220-06/plan.md SHA cc916af033a58b7d58edc834fb0cae1dcd246162a3bfb42a60159f0e857ba1e7
- reports/research-29693e0b47e345f1996b9d23d489f48f/candidates/AER218-03/plan.md SHA 74945a070d3d72f8d0354cad5a23b6c2c3d2b2e9b6b6088d6523653b29b307e2
- docs/adaptive-etf-funding-development.md SHA dc9c7c22e13711b9d4f4fd9b856d1a6adef52259a18355abcf6c9ee4533e8c74
- reports/aer-rebalance-friction-review.md SHA 8eb89ccd6dd6bc965482dfa09a3e1f32354c10ba88c5e002c1b62c317287149f
- reports/aer-price-transmission-review.md SHA e6f1fbab11ff8c4577078861f4e6d5d8fdd11919b71d4db689aca626bd43cbb5
