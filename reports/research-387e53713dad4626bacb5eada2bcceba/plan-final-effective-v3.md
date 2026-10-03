# AER250 最终有效冻结计划索引

原plan/v1/v2与原型SHA保留，02零账户资本失败的修订由父收益前实际审读批准；本索引指最终有效公式，不修改原冻结文件。

## AER250-01 每日Base外部守卫的连续证据预算

逐T读取原prefix实际target_weights、model_score和同身份元数据。优先latest_rebalance_event（原weights逐资产与实际目标误差<5e-9），否则latest_trace的external_guarded/used预算重建同样必须匹配；u取同记录relative_guarded_broad_weight，有限且0<=u<=1。broad/reference相同则保持Base；元数据不能可靠匹配则全部机制同Base回退。已核609/609匹配，u为0.5至0.75。截至T最后63个有限原model_score的样本std sigma>0；z=(score+0.0025)/sigma，L=min(u,.25)，E=max(u-.25,0)。candidate q=L+E*(.5+.5*tanh(z))；主matched为同u同当日score硬门：score>-.0025取u，否则L；midpoint去信息q=L+.5E。broad/ref权重q/1-q。fixed_cn全510300，ten全511260。真实Base另列。候选、matched、midpoint每日刷新，原Base可能event-held，因此matched与Base的差异揭示刷新节奏影响，matched不是精确Base。仅替换外部cap，保留u中原relative/vol/drawdown全部前置风险控制。原阈值、63日尺度与tanh固定，不拟合为概率或期望收益。

假设：外部score硬门忽略阈值附近证据强度，保留同身份同u的连续衰减可能改善风险预算；若score强弱无信息、尺度不稳定或每日刷新损伤原event持仓则失败。matched隔离连续映射，midpoint隔离score，Base检验实际部署增益。

历史边界：I77阈值/缓冲和A197/AER220目标平均保持关闭；本式不保留旧仓、不延迟、不扣估费、不改目标平均窗，测试原signal强弱预算且保留各半/二值和静态机会成本。精确旧I77概率相关定义缺原合同，分类保守variant/旧覆盖未知。

角色配置原件：D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\candidates\AER250-01\providers-final.json

## AER250-02 Base与黄金的资本可行边际分散

每T完整44Cov63为S，真实当前Base b，黄金单位g；vb=b'Sb、vg=g'Sg、c=b'Sg。candidate a=clip((vb-c)/(vb+vg-2c),0,1)，分母<=1e-28保持Base；raw=(1-a)b+a*g。主matched只将cross c设0，保留完整vb（Base内部协方差不变），a0=vb/(vb+vg)，分母<=1e-28保持Base；固定fixed=(b+g)/2、gold全gold、ten全ten。各自最终以真实S独立向下封顶至Base风险，不使用共同mincap、不加相关符号门。 资本修订（同一候选、原零账失败保留）：当前609 Base GOLD原份额全0，已核actual-base-targets。k=(100*当日已知raw_closeGOLD+5)/50000，v(a)=(1-a)^2vb+a^2vg+2a(1-a)c；f为原真实S risk_cap。可行F={0}∪{a∈[k,1]:v(a)>1e-28且a*f(a)>=k}；vb>1e-28时非零等价Q(a)=[vb-k²(vb+vg-2c)]a²−2k²(c-vb)a−k²vb>=0。解析实根划区间，candidate在各闭可行区间clamp真实GMV最优a*、与0按真实v严格比较；matched在同最终真实S可行集clamp cross=0的a0、与0按h=(1-a)^2vb+a²vg比较。同分保持0；vb<=阈值、空可行集、非有限根保持0。选解再原risk_cap核非零黄金>=k，只允许1e-14机器数值容差，退化则Base且审计明示。真实candidate最小含0所以非零方差<=vb、理论f=1；matched真实cap后仍须同可行集。fixed Base/gold各半及gold/TEN原controls不变。k只T-close固定初始资本，非未来NAV/开盘保证，首正与原三景真实new_trade独立。

假设：真实Base在权益时期集中于共同风险、在国债时期久期占优，黄金的边际协动而非单体低波可能给当前组合提供资本分散；相关不稳定或削掉有效Base风险溢价会反证。

历史边界：AER226-01已有二元GMV仅负相关分支、非负相关低波并以固定159919/gold为对象；AER220-06已有独立四腿GMV。这里是每日动态Base组合+gold的无符号门投影，保留GMV为已知家族variant，不把公式算法叫新颖。父原SHA及两种简单固定机会成本保留。 已读AER245-01持续gold原plan：保TEN、非TEN袖的30%换gold；本项把每日整个Base作为一个投资组合，与gold解析投影，TEN-only也允许分散，与其风险袖替换问题实质不同，但仍已知GMV/configuration variant。 已精确读AER247-05 CN20/TEN80一手启发式（零目标差），本项Base/gold连续GMV原首正极小，按含0的最终cap可行集求解而非强行提高TEN预算。修复不另计N。

角色配置原件：D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\candidates\AER250-02\providers-final.json

## AER250-03 国内资金期限报价与银行地产相对选择

SHIBOR每T23:59仅取底层trade_date及available_at均<=T cutoff的最新不同底层日，3m与ON有限，底层/发布年龄均<=7日；spread=3m-ON（pp）。首次共同ready t0及t0+20k：spread>0选512200地产，spread<=0选512800银行；reverse反向，matched固定各半，bank/property各单腿，ten全TEN。正常正差作为地产风险机会代理，ON相对昂贵作为短端压力代理，银行作为相对缓冲是待证伪假设。共同ready/风控/回退相同；无未来信息、无扫符号。

假设：正常正差与短端相对紧张对两个行业的估值压力可能不同；这是相对行业假设，非已观测存款稳定或银行防御性。报价不是银行净息差、地产实际融资到账；反向与固定单腿若胜出则推翻该符号映射。BIS WP514仅支持一般利率结构可能关联银行盈利，不支持本精确中国行业映射。

历史边界：A196-01使用同3m-ON对国债久期族加分，A196-02是1w变化乘流动性，A196-06为融资流量；旧资金交互Baseoverlay已存在不重做。此处两个不同经济行业的相对资本传导问题， known funding-family variant；无需把改变期限或新增邻阈值叫新信息。

角色配置原件：D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\candidates\AER250-03\providers-final.json

## AER250-04 有色金属相对修复中去掉残差估计

只改AER245-03估计项。159980有色期货F、512400有色股票P；截至T最后83日全部finite/observed，前63训练且OLS中心x平方和>1e-28、后20信号，不重叠；原父每天重算。candidate Eraw=sum20(rP-rF)，matched精确父Eols=sum20(rP-alpha-beta*rF)，alpha/beta仅前63估计。两者各自当E<0且F的后20复合收益>0时P70/F30，否则P30/F70。fixed两腿各半、future全F、producer全P、ten全TEN；83共用ready且每日更新、70/30、F正收益条件全保留，最终完整44Cov63各自原Base风险cap。

假设：复杂残差估计可能将有用简单相对价差吸收或增加噪声；候选只删除alpha/beta以检验该因素。旧三情景对fixed为-1.934/-2.297/-1.576pp，未证明估计项是因果，若简单差继续输fixed/父则此精确简化关闭。非同底层，不是套利或已观测投入成本/利润传导。

历史边界：已完整读AER245-03 plan/review/provider原SHA并NAS回读，原每日83=63训练+20信号、70/30和F20>0保留。AER220/C13相对反转与I181/I193投入成本缺口仍已知；此为已关闭机制的单项消融variant，非全轮换新问题。

角色配置原件：D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\candidates\AER250-04\providers-final.json

## AER250-05 负跳空后的日内修复选择

CN159919、GOLD518880，每T最近63官方会话，raw g=log(open/pre_close)、h=log(close/open)。cash真实字段ex_date/known_date及split effective_date/known_date：仅known<=T且发生日期<=T的已发生行动日期从该腿共同有效集剔除；不得将后来行动倒填过去。当前两腿split无记录。每腿有效集要求open/close/pre_close正有限且observed；所有角色严格共用该腿有效集。每腿>=45有效日且>=8负g日，candidate按负g日mean(h)高选择；matched按同有效集无条件mean(h)高；trend按同有效集mean(g+h)高。fixed各半、cn/gold单腿、ten。高分同分代码升序。首次共同ready t0，此后t0+20k重选；初始空选择已初始化合法状态，中途少样本/风险不ready所有角色Base回退，保留内部选择且pending于下一个合法日执行计划更新，不重置相位。账户全天持有；历史h条件修复只是择载体代理，不声称可捕捉日内利润。

假设：同一载体在隔夜负价差后日内承接更强，可能反映短时冲击消化而不是无条件上涨能力；长夜冲击永久重估、全球异步市场和条件样本过少会使假设失效。

历史边界：AER218-03是无条件sum63(g-h)最大，AER233-05是单日高开0.5%后下跌减半；五轮A03/A04/A05和I105跳空风险已知。FIRE67-01股票有相邻条件修复问题，不能充ETF来源认证。此处负跳空条件均值与无条件同日h去信息控制实质不同，仍variant且旧覆盖未知。 另已精确读AER243-03无条件20日h-g风格与AER244-03负g/h平方损失TEN预算，两者不是本条件均值；原open/pre_close仍受行动及异步交易口径限制，不认证纯隔夜信息。

角色配置原件：D:\git\quant-research-aer-ten-20261002-06\artifacts\research-sessions\research-387e53713dad4626bacb5eada2bcceba\candidates\AER250-05\providers-final.json

12目标/有效事件、42活动、1pp80%功效/收益Sharpe风险门与PIT/容量/未来252均不变；额外controls解释经济机会成本，控制/情景/修复不增N。03/05 pending只补错过计划更新日，非更新日fallback不重选。实际行情/费用/风险/账户模型全沿公共合同。

03/05实际轮换、01真正预算pair、02最终一手、04原父目标重放、05实际条件分母均有独立原件；源状态/形成/目标事件/有效成交/主导切换不混为同一个数量。
