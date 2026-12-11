from common import *
import pandas as pd,json
from quant_research.adapters.storage import RunStore
l=MySQLResearchLedger(LANE,workspace=ROOT);f=ART/'candidates/AER250-01';rp=REPORT/'candidates/AER250-01';out=f/'evaluation';d=read_json(ART/'frozen-designs.json')['definitions'][0]
with session.session_scope(l) as timer,timer.stage('first_review_precision_existing_books_only'):
 t=pd.read_parquet(f/'targets-matched.parquet');b=pd.read_parquet(ART/'actual-base-targets.parquet');gap=float((t-b).abs().to_numpy().max());assert gap==0 and t.equals(b);acc=read_json(out/'accounts.json');store=RunStore(out/'run');book=[]
 for s in ('normal','cost','delay'):
  a,z=acc['matched:'+s],acc['deployed:'+s];ta,_=store.load_account(a['account_id'],a['identity'],required=True);tz,_=store.load_account(z['account_id'],z['identity'],required=True);eq={k:ta[k].equals(tz[k]) for k in ta if k in tz};assert all(eq.values()),(s,eq);book.append({'scenario':s,'same_native_tables':eq,'matched_account_id':a['account_id'],'deployed_account_id':z['account_id']})
 v=read_json(out/'development-review.json');audit=read_json(rp/'mechanism-audit.json');precision={'original_review_ref':ref(rp/'review.md'),'target_ref':ref(f/'targets-matched.parquet'),'base_target_ref':ref(ART/'actual-base-targets.parquet'),'target_exact_equal':True,'maximum_target_gap':gap,'native_books':book,'accounts_rerun':0,'budget_mapping':{k:z['budget_mapping'] for k,z in audit['native_scenarios'].items() if k.startswith('information:')}};write_json(rp/'precision-evidence-v2.json',precision)
 a=read_json(rp/'analysis.json');fix='本窗口threshold与真实Base目标609×44逐元素0差，三景全部原生账表逐项相同；未观察到每日刷新差异，候选对Base的亏损不能归因于刷新。'
 for key in ('hypothesis','controls_and_qualification'):
  a[key]=a[key].replace('与真实Base差异还包含每日刷新对原event-held节奏的影响。',fix).replace('原Base可能event-held，因此matched与Base的差异揭示刷新节奏影响，matched不是精确Base。','原Base可能event-held，此为收益前潜在节奏问题；实际本609窗口matched目标与三景账完全等同Base，未观察到节奏差异。')
 g=[]
 for s in ('normal','cost','delay'):
  i,j=v['roles']['information:'+s],v['roles']['midpoint:'+s];g.append(s+f"对midpoint收益差{100*(i['metrics']['annual_return']-j['metrics']['annual_return']):+.3f}pp、费差{i['fees_cny']-j['fees_cny']:+.2f}元")
 a['cost_and_exposure']+=' 普通相对Base仅省55.68元，成交181>157、现金15.351%>9.299%；并非少交易或纯节费机制。'+ '；'.join(g)+'。对midpoint普通/成本收益负、T2正，三景费用均更多，不能宣称稳定score增量。'
 a['decision']+=fix+' 对midpoint变化随情景变号且费全增，不将连续化概括少交易。';write_json(rp/'analysis-precision-v2.json',a);judgment=read_json(rp/'current-judgment.json');judgment['decision']=a['decision'];write_json(rp/'current-judgment-precision-v2.json',judgment)
 labels={'hypothesis':'假设与历史','pnl_drivers':'盈亏','risk_and_regimes':'风险阶段','cost_and_exposure':'费用现金','controls_and_qualification':'控制资格','decision':'决策'};lines=['# AER250-01 精确复盘附注v2','','原review与原SHA保留；以下修正模板中的潜在刷新归因，不重算账户。证据：'+json.dumps(ref(rp/'precision-evidence-v2.json'),ensure_ascii=False)]
 for k,label in labels.items():lines+=['',label+'：'+a[k]]
 lines+=['','预算实际mapping：'+ '；'.join(k+f"实际生效形成{z['active_formation_days']}日/最大threshold目标差{z['information_threshold_max_target_gap']:.12f}，载体"+','.join(z['actual_metadata_carriers']) for k,z in precision['budget_mapping'].items())]
 (rp/'precision-addendum-v2.md').write_text('\n'.join(lines)+'\n',encoding='utf8',newline='\n');r=session.economic_review(l,trial_id=d['trial_id'],report_ref=ref(rp/'precision-addendum-v2.md'),analysis=a,evidence_refs=[ref(rp/'review.md'),ref(rp/'precision-evidence-v2.json'),ref(rp/'mechanism-audit.json'),ref(out/'result.json'),ref(out/'development-review.json')],output=rp/'economic-review-precision-v2.json');session.record_delivery(l,item_id=d['item_id']+'-review-precision-v2',trial_id=d['trial_id'],classification='variant',status='completed',result_ref=ref(out/'result.json'),economic_review_ref=r);print(json.dumps({'addendum':ref(rp/'precision-addendum-v2.md'),'target_exact_equal':True,'all_native_books_equal':True,'accounts_rerun':0}))
