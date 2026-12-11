"""Summarize five frozen comparisons and public five-item Holm; no replay."""
from common import *
from paths import result_path
from study import policy,TITLES,CLASS
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from quant_research.core.evaluation import holm
rows=[];ps=[]
for i,key in enumerate(policy.KEYS,1):
 item=f'FIRE78-{i:02}';m=read_json(OUT/'analysis'/item/'metrics.json');r=read_json(result_path(item));by={x['role']:x for x in m['roles']};cash={x['role']:x for x in m['cash_bridges']};jud=read_json(REPORT/'candidates'/item/('judgment-v2-preserved.json' if (REPORT/'candidates'/item/'judgment-v2-preserved.json').exists() else 'judgment.json'));review=REPORT/'candidates'/item/('review-v2.md' if (REPORT/'candidates'/item/'review-v2.md').exists() else 'review.md')
 small=lambda z:{k:z[k] for k in ('annual_return','annual_volatility','max_drawdown','terminal_nav_cny','total_wealth_cny','cost_cny')}
 rows.append({'item_id':item,'name':TITLES[key],'classification':CLASS[key],'candidate':small(by['candidate']),'controls':{x:small(by[x])for x in [*policy.CONTROLS[key],'reverse']},'base':small(by['base:candidate']),'withdrawal':small(by['candidate_withdrawal']),'doublefee_withdrawal':small(by['candidate_withdrawal_cost']),'net_paid_coverage':cash['candidate_withdrawal']['net_paid_coverage'],'doublefee_net_paid_coverage':cash['candidate_withdrawal_cost']['net_paid_coverage'],'qualification':m['qualification'],'target_interventions':r['interventions'],'target_gate_passed':r['qualification']['target_interventions_passed'],'scenario_return_gaps':{ctrl:{suffix:z['annual_return_gap']for suffix,z in cases.items()}for ctrl,cases in m['comparisons'].items()},'decision':jud['decision'],'control_interpretation':jud['controls'],'result_ref':reference(result_path(item)),'metrics_detail_ref':reference(OUT/'analysis'/item/'metrics.json'),'review_ref':reference(review)})
 ps.append(r['inference']['one_sided_p'])
adj=holm(ps)
write_json(REPORT/'receipts/five-item-holm.json',{'items':[x['item_id']for x in rows],'raw_p':ps,'public_holm_adjusted_p':adj.tolist(),'method':'Native matched candidate-control original moving-block p, predeclared five mechanisms; descriptive only. Singleton family1 does not certify; prior cumulative exposure and independent power/PIT/future confirmation remain.','evaluator_ref':reference(ROOT/'src/quant_research/core/evaluation.py'),'plan_ref':reference(REPORT/'plan.md')})
for x,p,q in zip(rows,ps,adj):x.update(raw_p=p,public_holm_adjusted_p=float(q))
best=max(rows,key=lambda x:x['candidate']['annual_return']);base=rows[0]['base'];formal=sum(x['qualification']['eligible']for x in rows)
conclusion=f"FIRE78本批第10/10轮完成五个不同候选的同cohort比较与全部经济复盘。最高普通净年化{100*best['candidate']['annual_return']:.3f}%（{best['item_id']}），真实每日Base{100*base['annual_return']:.3f}%；正式替代和新认证Base为{formal}。100万元、1872长期参考继承、旧参考重算0与原科学/执行合同保持。"
write_json(REPORT/'comparison-overview.json',{'run_id':RUN,'round':78,'batch_round':10,'N':5,'M':5,'R':5,'rows':rows,'formal_replacements':formal,'new_certified_base':formal,'reference_inherited':1872,'reference_replays':0,'holm_ref':reference(REPORT/'receipts/five-item-holm.json')})
write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
lines=['# FIRE78：本批第10/10轮','',conclusion,'','100万元、2022-01-04—2025-12-31、969会话独立空仓。每60会话形成，8股共50%、两债25%/15%作用于原生可投资基数；普通基数前一NAV，提款基数max(0,前一NAV−80000)。足够NAV时提款名义现金10%前一NAV+72000，实际整手、价格、费税、漂移及当天提款按账户。现金解释更正见[allocation note](allocation-note.md)，冻结原稿和首项旧复盘保留。','','| 候选 | 普通年化 | 波动 | 回撤幅度 | 必要控制年化 | 提款末NAV/元 | 含已付财富/元 | 净实付覆盖 |','|---|---:|---:|---:|---|---:|---:|---:|']
for x in rows:
 c=x['candidate'];w=x['withdrawal'];controls='；'.join(f"{k} {100*v['annual_return']:.3f}%"for k,v in x['controls'].items());name=Path(x['review_ref']['path']).name
 lines.append(f"| [{x['item_id']}](candidates/{x['item_id']}/{name}) {x['name']} | {100*c['annual_return']:.3f}% | {100*c['annual_volatility']:.3f}% | {-100*c['max_drawdown']:.3f}% | {controls} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {100*x['net_paid_coverage']:.3f}% |")
lines+=['',f"真实每日Base普通年化/波动/回撤{100*base['annual_return']:.3f}%/{100*base['annual_volatility']:.3f}%/{-100*base['max_drawdown']:.3f}%。Base的日频、黄金与银行资产组成不同，仍是总体财富和正式资格强制比较，候选不能因此扩权。01新规则2022-09-30执行，02/03/05为2022-07-07，04为2022-01-05；T+2各自实际延迟日期，公共双期摘要和Base原语义保持。"]
for x in rows:lines+=['',x['item_id']+'：'+x['control_interpretation']+' '+x['decision']]
lines+=['','控制/情景/预热/辅助更正不计候选。来源发布、选中席位、目标差、成交日、持仓活动日与未执行独立功效分列；五项公共Holm仅描述，全部窗口已暴露，财报修订非首发PIT，2019覆盖及未来确认保持。','正数量零估值继续占14槽，按本轮实际订单和官方权利条件解释，无删股、加回或反事实账户。固定8万观察、原生max(0,80000-monthly_due)不足旗标与真实强卖分开。','[冻结计划](plan.md)、[父方向](parent-feedback.md)、[过程偏差](process-deviations.md)、[账户计数](receipts/account-inventory.json)、[最终进度](receipts/task-progress-final.json)。大矩阵/完整双期/源页/真实日志/时钟留artifacts与NAS；reports只保留摘要与SHA。']
(REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(conclusion,flush=True)
