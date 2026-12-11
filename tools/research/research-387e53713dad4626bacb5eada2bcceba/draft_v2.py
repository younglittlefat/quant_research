from common import *
import json
old=read_json(ART/'draft-definitions-v1.json');D=old['definitions']
D[0]['formula']='逐T读取原prefix实际target_weights、model_score和同身份元数据。优先latest_rebalance_event（原weights逐资产与实际目标误差<5e-9），否则latest_trace的external_guarded/used预算重建同样必须匹配；u取同记录relative_guarded_broad_weight，有限且0<=u<=1。broad/reference相同则保持Base；元数据不能可靠匹配则全部机制同Base回退。已核609/609匹配，u为0.5至0.75。截至T最后63个有限原model_score的样本std sigma>0；z=(score+0.0025)/sigma，L=min(u,.25)，E=max(u-.25,0)。candidate q=L+E*(.5+.5*tanh(z))；主matched为同u同当日score硬门：score>-.0025取u，否则L；midpoint去信息q=L+.5E。broad/ref权重q/1-q。fixed_cn全510300，ten全511260。真实Base另列。候选、matched、midpoint每日刷新，原Base可能event-held，因此matched与Base的差异揭示刷新节奏影响，matched不是精确Base。仅替换外部cap，保留u中原relative/vol/drawdown全部前置风险控制。原阈值、63日尺度与tanh固定，不拟合为概率或期望收益。'
D[0]['hypothesis']='外部score硬门忽略阈值附近证据强度，保留同身份同u的连续衰减可能改善风险预算；若score强弱无信息、尺度不稳定或每日刷新损伤原event持仓则失败。matched隔离连续映射，midpoint隔离score，Base检验实际部署增益。'
D[1]['formula']='每T完整44Cov63为S，真实当前Base b，黄金单位g；vb=b\'Sb、vg=g\'Sg、c=b\'Sg。candidate a=clip((vb-c)/(vb+vg-2c),0,1)，分母<=1e-28保持Base；raw=(1-a)b+a*g。主matched只将cross c设0，保留完整vb（Base内部协方差不变），a0=vb/(vb+vg)，分母<=1e-28保持Base；固定fixed=(b+g)/2、gold全gold、ten全ten。各自最终以真实S独立向下封顶至Base风险，不使用共同mincap、不加相关符号门。'
D[1]['history']+=' 已读AER245-01持续gold原plan：保TEN、非TEN袖的30%换gold；本项把每日整个Base作为一个投资组合，与gold解析投影，TEN-only也允许分散，与其风险袖替换问题实质不同，但仍已知GMV/configuration variant。'
D[2]['name']='国内资金期限报价与银行地产相对选择'
D[2]['formula']='SHIBOR每T23:59仅取底层trade_date及available_at均<=T cutoff的最新不同底层日，3m与ON有限，底层/发布年龄均<=7日；spread=3m-ON（pp）。首次共同ready t0及t0+20k：spread>0选512200地产，spread<=0选512800银行；reverse反向，matched固定各半，bank/property各单腿，ten全TEN。正常正差作为地产风险机会代理，ON相对昂贵作为短端压力代理，银行作为相对缓冲是待证伪假设。共同ready/风控/回退相同；无未来信息、无扫符号。'
D[2]['hypothesis']='正常正差与短端相对紧张对两个行业的估值压力可能不同；这是相对行业假设，非已观测存款稳定或银行防御性。报价不是银行净息差、地产实际融资到账；反向与固定单腿若胜出则推翻该符号映射。BIS WP514仅支持一般利率结构可能关联银行盈利，不支持本精确中国行业映射。'
D[3]['allocation']='已有机制改进'
D[3]['name']='有色金属相对修复中去掉残差估计'
D[3]['formula']='只改AER245-03估计项。159980有色期货F、512400有色股票P；截至T最后83日全部finite/observed，前63训练且OLS中心x平方和>1e-28、后20信号，不重叠；原父每天重算。candidate Eraw=sum20(rP-rF)，matched精确父Eols=sum20(rP-alpha-beta*rF)，alpha/beta仅前63估计。两者各自当E<0且F的后20复合收益>0时P70/F30，否则P30/F70。fixed两腿各半、future全F、producer全P、ten全TEN；83共用ready且每日更新、70/30、F正收益条件全保留，最终完整44Cov63各自原Base风险cap。'
D[3]['hypothesis']='复杂残差估计可能将有用简单相对价差吸收或增加噪声；候选只删除alpha/beta以检验该因素。旧三情景对fixed为-1.934/-2.297/-1.576pp，未证明估计项是因果，若简单差继续输fixed/父则此精确简化关闭。非同底层，不是套利或已观测投入成本/利润传导。'
D[3]['history']='已完整读AER245-03 plan/review/provider原SHA并NAS回读，原每日83=63训练+20信号、70/30和F20>0保留。AER220/C13相对反转与I181/I193投入成本缺口仍已知；此为已关闭机制的单项消融variant，非全轮换新问题。'
D[4]['formula']='CN159919、GOLD518880，每T最近63官方会话，raw g=log(open/pre_close)、h=log(close/open)。cash真实字段ex_date/known_date及split effective_date/known_date：仅known<=T且发生日期<=T的已发生行动日期从该腿共同有效集剔除；不得将后来行动倒填过去。当前两腿split无记录。每腿有效集要求open/close/pre_close正有限且observed；所有角色严格共用该腿有效集。每腿>=45有效日且>=8负g日，candidate按负g日mean(h)高选择；matched按同有效集无条件mean(h)高；trend按同有效集mean(g+h)高。fixed各半、cn/gold单腿、ten。高分同分代码升序。首次共同ready t0，此后t0+20k重选；初始空选择已初始化合法状态，中途少样本/风险不ready所有角色Base回退，保留内部选择且pending于下一个合法日执行计划更新，不重置相位。账户全天持有；历史h条件修复只是择载体代理，不声称可捕捉日内利润。'
D[4]['history']+=' 另已精确读AER243-03无条件20日h-g风格与AER244-03负g/h平方损失TEN预算，两者不是本条件均值；原open/pre_close仍受行动及异步交易口径限制，不认证纯隔夜信息。'
shared=old['shared'].replace('01/02每日重算；03/04/05共同首次ready相位t0+20k','01/02/04每日重算；03/05共同首次ready相位t0+20k').replace('2已有改进+2探索+1灵活','3已有机制改进+1独立探索+1灵活').replace('01需当前Base广泛/参照组实际新买及预算差','01需当前Base广泛/参照组实际新买及预算差；04同两腿70/30新trade组及比例变化，05条件样本可用不算目标事件/功效')
refs=[ref(ART/n) for n in ['base-pre-external-budget-source.json','precise-additional-history.json','gap-field-capability.json','draft-source-capability.json','history-readback-v2.json','base-window-structure.json','source-audit.json']]
with session.session_scope(MySQLResearchLedger(LANE,workspace=ROOT)) as timer,timer.stage('five_problem_draft_v2_before_targets'):
 lines=['# AER250 第6/10轮收益前草案v2','','父已读v1并要求实质修订；v1及原SHA保留。本稿仍未生成候选目标、资本探针或经济账户，待父审定。','',shared]
 for i,d in enumerate(D,1):
  lines+=['','## '+str(i)+'. '+d['name'],'',d['formula'],'','假设与可推翻结论：'+d['hypothesis'],'','精确历史分类：'+d['history'],'','失效与重开：未真实实施、三景输相关父/固定强控制、原事件或功效不足均关闭本精确实现且不扩至整个家族；重开须新的因果来源或机制证据与未来252新日，不能改阈值扫出历史胜者。']
 lines+=['','## 来源与范围','', '609日精确结构（非1262日统计）gross均1，因此未选择名义现金sweep。实际现金由账户政策/整手/价格造成，不作为pure target未来输入。报价来自ActualDailyETF实际Base+ETF合并，42只是snapshot表代码数。source条件ready547不等目标/账户ready，Cov63首return非finite预期共同ready546；均不算独立事件。当前留存修订来源非首发PIT认证，开盘深度未知。','', 'BIS理论边界：https://www.bis.org/publications/working-paper-514-influence-monetary-policy-bank-profitability （只作边界参考，不新准入，不证明行业映射）']
 for r in refs:lines+=['- '+r['path']+' SHA '+r['sha256']]
 lines+=['','## 准备及失败留存','', '代表七步成功为原A196-02诊断，非部署Base/候选，不计正式角色。真实Base prepare609x44成功，gross每日1。history.py本地session层级KeyError、capability.py字段AttributeError原源码及日志保留，分别另命名v2修正，无候选有账attempt。动作源的全库存包含未来记录，仅能力清点；实际公式只用当时已发生且已知日期。']
 (REPORT/'plan-draft-v2.md').write_text('\n'.join(lines)+'\n',encoding='utf8',newline='\n')
 write_json(ART/'draft-definitions-v2.json',{'definitions':D,'shared':shared,'source_refs':refs})
 print(json.dumps({'draft':ref(REPORT/'plan-draft-v2.md'),'definitions':ref(ART/'draft-definitions-v2.json')},ensure_ascii=False))
