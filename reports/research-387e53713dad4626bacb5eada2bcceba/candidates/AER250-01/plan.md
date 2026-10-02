# 每日Base外部守卫的连续证据预算：收益前冻结

逐T读取原prefix实际target_weights、model_score和同身份元数据。优先latest_rebalance_event（原weights逐资产与实际目标误差<5e-9），否则latest_trace的external_guarded/used预算重建同样必须匹配；u取同记录relative_guarded_broad_weight，有限且0<=u<=1。broad/reference相同则保持Base；元数据不能可靠匹配则全部机制同Base回退。已核609/609匹配，u为0.5至0.75。截至T最后63个有限原model_score的样本std sigma>0；z=(score+0.0025)/sigma，L=min(u,.25)，E=max(u-.25,0)。candidate q=L+E*(.5+.5*tanh(z))；主matched为同u同当日score硬门：score>-.0025取u，否则L；midpoint去信息q=L+.5E。broad/ref权重q/1-q。fixed_cn全510300，ten全511260。真实Base另列。候选、matched、midpoint每日刷新，原Base可能event-held，因此matched与Base的差异揭示刷新节奏影响，matched不是精确Base。仅替换外部cap，保留u中原relative/vol/drawdown全部前置风险控制。原阈值、63日尺度与tanh固定，不拟合为概率或期望收益。

外部score硬门忽略阈值附近证据强度，保留同身份同u的连续衰减可能改善风险预算；若score强弱无信息、尺度不稳定或每日刷新损伤原event持仓则失败。matched隔离连续映射，midpoint隔离score，Base检验实际部署增益。

I77阈值/缓冲和A197/AER220目标平均保持关闭；本式不保留旧仓、不延迟、不扣估费、不改目标平均窗，测试原signal强弱预算且保留各半/二值和静态机会成本。精确旧I77概率相关定义缺原合同，分类保守variant/旧覆盖未知。

# AER250 第6/10轮收益前草案v2

父已读v1并要求实质修订；v1及原SHA保留。本稿仍未生成候选目标、资本探针或经济账户，待父审定。

中央AER250/run research-387e53713dad4626bacb5eada2bcceba。2021-07-01至2023-12-29共609曝光会话，50000元空仓，每项真实44ETF每日Base完整三情景并列；正常5bps/T+1、20bps/T+1、5bps/T+2，100份整手、最低5元与原政策，20bps含3bps比例佣金（或最低5元）加17bps不利滑点。完整44Cov63有限且当日Base正载体/本式源载体63日observed、当日形成可交易和原权限通过，否则所有机制控制同Base回退；各自向下封顶不超过当前Base方差/maxgross1，绝不向上放大。初始零选择是已初始化合法状态。01/02/04每日重算；03/05共同首次ready相位t0+20k，失败pending保持相位及选择但当日共同Base回退。候选和动态控制必须有新规则真实组新买/实持/选择与主导变化核验，静态对照事前holding；无预定必选单腿的轮选required最小集为空是备选载体性质，另强制该组实际新买>0且实持>0以及至少一次真实选择变动，不将未实施计N。02gold为必要new_trade，01需当前Base广泛/参照组实际新买及预算差；04同两腿70/30新trade组及比例变化，05条件样本可用不算目标事件/功效。固定全部holding。原12目标/有效事件、42活动、1pp/80%功效、净收益+1pp/Sharpe+0.1/风险不增、PIT/容量/未来252新日均保持；T+2原有效/功效未独立执行则不作通过宣称。全部已曝光，未知首发vintage及开盘深度不冒称修复。五项不同问题按3已有机制改进+1独立探索+1灵活安排，均家族variant，来源与机制未证的新颖性保持未知。所有已回测attempt100%六项复盘，首项交父实际审读校准后再第二项，五项N>=5/R=M/ready及NAS异目录原SHA回读后结案。不重开旧摩擦阈值，不安装环境、不改公共经济合同或生产。

## 1. 每日Base外部守卫的连续证据预算

逐T读取原prefix实际target_weights、model_score和同身份元数据。优先latest_rebalance_event（原weights逐资产与实际目标误差<5e-9），否则latest_trace的external_guarded/used预算重建同样必须匹配；u取同记录relative_guarded_broad_weight，有限且0<=u<=1。broad/reference相同则保持Base；元数据不能可靠匹配则全部机制同Base回退。已核609/609匹配，u为0.5至0.75。截至T最后63个有限原model_score的样本std sigma>0；z=(score+0.0025)/sigma，L=min(u,.25)，E=max(u-.25,0)。candidate q=L+E*(.5+.5*tanh(z))；主matched为同u同当日score硬门：score>-.0025取u，否则L；midpoint去信息q=L+.5E。broad/ref权重q/1-q。fixed_cn全510300，ten全511260。真实Base另列。候选、matched、midpoint每日刷新，原Base可能event-held，因此matched与Base的差异揭示刷新节奏影响，matched不是精确Base。仅替换外部cap，保留u中原relative/vol/drawdown全部前置风险控制。原阈值、63日尺度与tanh固定，不拟合为概率或期望收益。

假设与可推翻结论：外部score硬门忽略阈值附近证据强度，保留同身份同u的连续衰减可能改善风险预算；若score强弱无信息、尺度不稳定或每日刷新损伤原event持仓则失败。matched隔离连续映射，midpoint隔离score，Base检验实际部署增益。

精确历史分类：I77阈值/缓冲和A197/AER220目标平均保持关闭；本式不保留旧仓、不延迟、不扣估费、不改目标平均窗，测试原signal强弱预算且保留各半/二值和静态机会成本。精确旧I77概率相关定义缺原合同，分类保守variant/旧覆盖未知。

失效与重开：未真实实施、三景输相关父/固定强控制、原事件或功效不足均关闭本精确实现且不扩至整个家族；重开须新的因果来源或机制证据与未来252新日，不能改阈值扫出历史胜者。

## 2. 当前Base组合与黄金的边际风险分散

每T完整44Cov63为S，真实当前Base b，黄金单位g；vb=b'Sb、vg=g'Sg、c=b'Sg。candidate a=clip((vb-c)/(vb+vg-2c),0,1)，分母<=1e-28保持Base；raw=(1-a)b+a*g。主matched只将cross c设0，保留完整vb（Base内部协方差不变），a0=vb/(vb+vg)，分母<=1e-28保持Base；固定fixed=(b+g)/2、gold全gold、ten全ten。各自最终以真实S独立向下封顶至Base风险，不使用共同mincap、不加相关符号门。

假设与可推翻结论：真实Base在权益时期集中于共同风险、在国债时期久期占优，黄金的边际协动而非单体低波可能给当前组合提供资本分散；相关不稳定或削掉有效Base风险溢价会反证。

精确历史分类：AER226-01已有二元GMV仅负相关分支、非负相关低波并以固定159919/gold为对象；AER220-06已有独立四腿GMV。这里是每日动态Base组合+gold的无符号门投影，保留GMV为已知家族variant，不把公式算法叫新颖。父原SHA及两种简单固定机会成本保留。 已读AER245-01持续gold原plan：保TEN、非TEN袖的30%换gold；本项把每日整个Base作为一个投资组合，与gold解析投影，TEN-only也允许分散，与其风险袖替换问题实质不同，但仍已知GMV/configuration variant。

失效与重开：未真实实施、三景输相关父/固定强控制、原事件或功效不足均关闭本精确实现且不扩至整个家族；重开须新的因果来源或机制证据与未来252新日，不能改阈值扫出历史胜者。

## 3. 国内资金期限报价与银行地产相对选择

SHIBOR每T23:59仅取底层trade_date及available_at均<=T cutoff的最新不同底层日，3m与ON有限，底层/发布年龄均<=7日；spread=3m-ON（pp）。首次共同ready t0及t0+20k：spread>0选512200地产，spread<=0选512800银行；reverse反向，matched固定各半，bank/property各单腿，ten全TEN。正常正差作为地产风险机会代理，ON相对昂贵作为短端压力代理，银行作为相对缓冲是待证伪假设。共同ready/风控/回退相同；无未来信息、无扫符号。

假设与可推翻结论：正常正差与短端相对紧张对两个行业的估值压力可能不同；这是相对行业假设，非已观测存款稳定或银行防御性。报价不是银行净息差、地产实际融资到账；反向与固定单腿若胜出则推翻该符号映射。BIS WP514仅支持一般利率结构可能关联银行盈利，不支持本精确中国行业映射。

精确历史分类：A196-01使用同3m-ON对国债久期族加分，A196-02是1w变化乘流动性，A196-06为融资流量；旧资金交互Baseoverlay已存在不重做。此处两个不同经济行业的相对资本传导问题， known funding-family variant；无需把改变期限或新增邻阈值叫新信息。

失效与重开：未真实实施、三景输相关父/固定强控制、原事件或功效不足均关闭本精确实现且不扩至整个家族；重开须新的因果来源或机制证据与未来252新日，不能改阈值扫出历史胜者。

## 4. 有色金属相对修复中去掉残差估计

只改AER245-03估计项。159980有色期货F、512400有色股票P；截至T最后83日全部finite/observed，前63训练且OLS中心x平方和>1e-28、后20信号，不重叠；原父每天重算。candidate Eraw=sum20(rP-rF)，matched精确父Eols=sum20(rP-alpha-beta*rF)，alpha/beta仅前63估计。两者各自当E<0且F的后20复合收益>0时P70/F30，否则P30/F70。fixed两腿各半、future全F、producer全P、ten全TEN；83共用ready且每日更新、70/30、F正收益条件全保留，最终完整44Cov63各自原Base风险cap。

假设与可推翻结论：复杂残差估计可能将有用简单相对价差吸收或增加噪声；候选只删除alpha/beta以检验该因素。旧三情景对fixed为-1.934/-2.297/-1.576pp，未证明估计项是因果，若简单差继续输fixed/父则此精确简化关闭。非同底层，不是套利或已观测投入成本/利润传导。

精确历史分类：已完整读AER245-03 plan/review/provider原SHA并NAS回读，原每日83=63训练+20信号、70/30和F20>0保留。AER220/C13相对反转与I181/I193投入成本缺口仍已知；此为已关闭机制的单项消融variant，非全轮换新问题。

失效与重开：未真实实施、三景输相关父/固定强控制、原事件或功效不足均关闭本精确实现且不扩至整个家族；重开须新的因果来源或机制证据与未来252新日，不能改阈值扫出历史胜者。

## 5. 负跳空后的日内修复选择

CN159919、GOLD518880，每T最近63官方会话，raw g=log(open/pre_close)、h=log(close/open)。cash真实字段ex_date/known_date及split effective_date/known_date：仅known<=T且发生日期<=T的已发生行动日期从该腿共同有效集剔除；不得将后来行动倒填过去。当前两腿split无记录。每腿有效集要求open/close/pre_close正有限且observed；所有角色严格共用该腿有效集。每腿>=45有效日且>=8负g日，candidate按负g日mean(h)高选择；matched按同有效集无条件mean(h)高；trend按同有效集mean(g+h)高。fixed各半、cn/gold单腿、ten。高分同分代码升序。首次共同ready t0，此后t0+20k重选；初始空选择已初始化合法状态，中途少样本/风险不ready所有角色Base回退，保留内部选择且pending于下一个合法日执行计划更新，不重置相位。账户全天持有；历史h条件修复只是择载体代理，不声称可捕捉日内利润。

假设与可推翻结论：同一载体在隔夜负价差后日内承接更强，可能反映短时冲击消化而不是无条件上涨能力；长夜冲击永久重估、全球异步市场和条件样本过少会使假设失效。

精确历史分类：AER218-03是无条件sum63(g-h)最大，AER233-05是单日高开0.5%后下跌减半；五轮A03/A04/A05和I105跳空风险已知。FIRE67-01股票有相邻条件修复问题，不能充ETF来源认证。此处负跳空条件均值与无条件同日h去信息控制实质不同，仍variant且旧覆盖未知。 另已精确读AER243-03无条件20日h-g风格与AER244-03负g/h平方损失TEN预算，两者不是本条件均值；原open/pre_close仍受行动及异步交易口径限制，不认证纯隔夜信息。

失效与重开：未真实实施、三景输相关父/固定强控制、原事件或功效不足均关闭本精确实现且不扩至整个家族；重开须新的因果来源或机制证据与未来252新日，不能改阈值扫出历史胜者。

## 来源与范围

609日精确结构（非1262日统计）gross均1，因此未选择名义现金sweep。实际现金由账户政策/整手/价格造成，不作为pure target未来输入。报价来自ActualDailyETF实际Base+ETF合并，42只是snapshot表代码数。source条件ready547不等目标/账户ready，Cov63首return非finite预期共同ready546；均不算独立事件。当前留存修订来源非首发PIT认证，开盘深度未知。

BIS理论边界：https://www.bis.org/publications/working-paper-514-influence-monetary-policy-bank-profitability （只作边界参考，不新准入，不证明行业映射）
- D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\base-pre-external-budget-source.json SHA 28391b0b69fbebb0a9ce7488d4d515a1e912312820d415ece94064ea99dd9ed4
- D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\precise-additional-history.json SHA 3f8d8ab64cc16c8912b99505f4e77e4bdb8bd8a9399c9200036cda9ea3594cbb
- D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\gap-field-capability.json SHA 56f7249f00d35d61a0367dc3bc0d2782779a38d6156eb90e17a8192d606e0002
- D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\draft-source-capability.json SHA 5be6825f0d7f8d027f68a481f83f63381200ba918d94a5a767c2d425e930e525
- D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\history-readback-v2.json SHA eb7d30ffc87ea9ee1a9b3ce65f480cdb81434516db5fb132be4be8ee124b6626
- D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\base-window-structure.json SHA 616399b266b84023bc3379673f28ee6f31ce4ff8dea6bcf981defc2211d2d03e
- D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\source-audit.json SHA 9c4e5954742a5c21805c2f5f48b2f67ad6fd9933cccdd7791527b500b5368886

## 准备及失败留存

代表七步成功为原A196-02诊断，非部署Base/候选，不计正式角色。真实Base prepare609x44成功，gross每日1。history.py本地session层级KeyError、capability.py字段AttributeError原源码及日志保留，分别另命名v2修正，无候选有账attempt。动作源的全库存包含未来记录，仅能力清点；实际公式只用当时已发生且已知日期。


父审定后的原plan实施澄清：03/05仅错过原t0+20k更新日才置pending，下个ready补更新；非更新日fallback不重选，相位不漂移。gap_source预核547/min62/19/22用了全库存两腿行动并集而非逐T已知集，仅预核能力；最终provider按每腿known与发生日期因果过滤并留实际窗口分母。01主matched为threshold，midpoint动态u去score。04matched需同源原provider-bound目标重放验证。私有实施version2尊重participation。
