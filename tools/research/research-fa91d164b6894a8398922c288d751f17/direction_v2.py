from common import *
import json,pandas as pd,numpy as np
P=provider();l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('source_reaudit_after_parent_direction_v2'):
 idx=pd.read_parquet(ART/'actual-base-targets.parquet').index;panels={k:P.source_frame(pd.read_parquet(ART/'restored-originals'/(k+'.parquet'))) for k in ('valuation','margin','pmi_initial','shares')};rows={}
 for k in (P.KINDS[1],P.KINDS[3]):
  rr=[]
  for d in idx:
   good,_,meta=P.source_signal(k,d,panels);rr.append({'date':str(d.date()),'valid':bool(good),'source_metadata':meta})
  write_json(ART/(k+'-source-clock-v4.json'),rr);rows[k]={'valid_days':sum(x['valid'] for x in rr),'first':next((x['date'] for x in rr if x['valid']),None),'ref':ref(ART/(k+'-source-clock-v4.json'))}
 D=read_json(ART/'draft-definitions-v1.json');ds=D['definitions'];ds[0]['formula']=ds[0]['formula'].replace('最近截至T的20个官方Base形成日分别在d_s>0时p_s=b_DOM,s/d_s；必须20日均d_s>0，否则所有角色共同回退真实Base。','最近截至T的20个官方Base形成日，仅d_s>0日归一p_s=b_DOM,s/d_s并等权平均；阳性构成样本数1..20逐日保存，不要求20个阳性日。d_t=0时information/compress/equal自然保持b，不属于缺源或fallback；fixed_cn/ten仍保持原静态控制，只按真实共同riskready回退。')
 ds[0]['history']=ds[0]['history'].replace('三景输Base','普通−0.625pp/成本+0.736pp/T+2−0.251pp，成本存在反例而非三景全败');ds[1]['formula']=ds[1]['formula'].replace('各最近21个不同已知底层日','共同最近21个不同已知底层日期，再对各指数全部21行验证正finite，不能各取不同起止的21行')
 ds[1]['history']='A196-03基准倒数PE的大中盘分数：毛主动−1912.06元，摩擦省947.13元，净主动−964.93元，不能称PB行业或正毛。AER249-02精确定义为−log(当前PE/252已知观测中位数)，选择CN/MID给10%、TEN90%，非20斜率。本式以PB/PE同腿变化和共同21底层日研究估值组成比，在PE倒数变化及PB单组成控制和固定跨规模配置下证伪；仍known valuation family variant，跨指数聚合口径不可比限制保留。'
 ds[2]['formula']=ds[2]['formula'].replace('全国冻结margin','沪深合计冻结margin（不含北交所）');ds[2]['history']='A196-06净融资流被映射为券商/银行/国内权益，实际毛主动−1753.46元且摩擦多290.64元，净主动−2044.10元；上涨后融资活跃与金融敞口解释尚未排除，不能说旧正毛。AER250-03银行地产SHIBOR反向只是旧控制。本式研究沪深金额构成选宽基/红利，netfin与short_only作为来源组成控制，非净融资流换符号或外生融券制度冲击；known funding family variant。'
 ds[3]['formula']=ds[3]['formula'].replace('<=100calendar天','<=45calendar天').replace('MED512170','MED512170中证医疗ETF');ds[3]['name']=ds[3]['name'].replace('医药','医疗');ds[3]['hypothesis']=ds[3]['hypothesis'].replace('方向加速','改善恶化方向').replace('医药','医疗');ds[3]['history']=ds[3]['history'].replace('全行业','多行业')+' 本轮只选515210钢铁与512170中证医疗，医疗防御性只是待检验假设。'
 ds[4]['history']='AER240-02过去20日成交额均值/此前43日均值的自身扩张率正比连续分仓159919/510300，对AER239-02二选一父三景改善但不持续胜强固定159919；AER245-04R六行业价格活动/金额代理与原04现金零账户预筛分开。此式同指数共同20底层日成交手数/万份总份额的level周转二选一，以成交量/份额规模剥离控制，known activity family variant；不是旧金额扩张公式或全新流动性信号。AER251-03价格份额83区间残差大小盘问题身份保持。'
 ds[0]['formula']+=' 本项共同SOURCE_CODES=全部DOM加TEN，历史构成可能投到当日Base零权重腿，故逐腿observed63及形成eligible必需；相比25101原mask额外条件收益前预定。完整父target/ready另重放，只有逐元素全相等才称完整精确父，否则称同原压缩公式在本项共同ready下控制。'
 D.update(status='parent_direction_approved_before_targets',parent_feedback='父完整审读v1、27历史原件索引、源v2和unitv3，正式允许五方向，在目标收益前纠正DOM零预算、共同21估值日期、沪深合计、PMI原45天/医疗身份及旧历史负毛/成本反例。v1原字节保留；本v2仅收益前修订，01完整复盘父实读再02，其余已授权自主串行。',source_reaudit=rows);D['source_refs']+=[ref(ART/'history-turnover-v3.json')];write_json(ART/'source-v4-and-direction-corrections.json',{'source_rows':rows,'old_100day_coverage_not_reused':True,'old_source_ref':ref(ART/'precise-source-audit-v2.json'),'valuation_common21':True,'pmi_age_calendar_days':45,'candidate_targets_or_returns_computed':False});D['source_refs']+=[ref(ART/'source-v4-and-direction-corrections.json')];write_json(ART/'draft-definitions-v2.json',D)
 lines=['# AER252 五问题收益前修订v2','',D['shared'],'',D['parent_feedback']]
 for j,d in enumerate(ds,1):lines+=['','## '+str(j)+'. '+d['name'],'',d['formula'],'','假设：'+d['hypothesis'],'','历史：'+d['history'],'','证伪：'+d['falsifier']]
 lines+=['','原v1保留：'+json.dumps(ref(REPORT/'plan-draft-v1.md'),ensure_ascii=False),'来源原件及精确重审：'+json.dumps(D['source_refs'],ensure_ascii=False),'NAS历史：'+json.dumps(D['history_ref'],ensure_ascii=False)]
 (REPORT/'plan-draft-v2.md').write_text('\n'.join(lines)+'\n',encoding='utf8',newline='\n')
 notes={}
 for k in P.KINDS:
  notes[k]={}
  for r in P.ROLES[k]:
   if P.REQUIRED[k][r]:notes[k][r]='静态必要正权重载体按holding声明；真实新规则目标映射持仓必查，预热或退出后残留不替代。'
   elif k==P.KINDS[0] and r=='matched':notes[k][r]='精确真实Base路径，遵守部署角色来源例外；该对照不预设任意单腿持续为正。'
   elif k==P.KINDS[0]:notes[k][r]='DOM预算条件分配，零DOM自然不持该组；不得逐腿强制全年持有。私有只在raw实际偏离b的DOM阳性形成日核真实DOM新买/实持；information至少两DOM实际持有、真实构成变化。'
   else:notes[k][r]='候选轮选每次仅可选一腿，任一named单腿并非逻辑必持，故public required空；information私有必须两腿真实source-ready新买/实持且主导切换。其他动态控制记录真实实现但不强造切换。'
 write_json(ART/'private-role-map.json',{'version':2,'roles':P.ROLES,'source_codes':P.SOURCE_CODES,'focus':P.FOCUS,'required':P.REQUIRED,'static':P.STATIC,'dynamic':P.DYNAMIC,'per_role_empty_or_holding_reasons':notes,'candidate_private_requirements':{P.KINDS[0]:'changedDOM active formation >0; actual newbuy/positivehold, >=2 distinctDOMactualheld and >=1 multiDOMholdingday; domestic raw composition changes (not just totalbudget/cap)',**{k:'bothfocus genuine source-ready new_signal_buys >0 and positivehold >0 in eachscenario; >=1 source-ready executiondominant switch; raw nonfallback selection bothlegs' for k in P.KINDS[1:]}},'analysis_kind_mapping':{k:{'focus':P.FOCUS[k],'static':P.STATIC[k],'dynamic':P.DYNAMIC[k]} for k in P.KINDS},'must_validate_before_first_account':True})
 print(json.dumps({'source_v4':rows,'v2':ref(REPORT/'plan-draft-v2.md'),'roles':ref(ART/'private-role-map.json')},ensure_ascii=False))
