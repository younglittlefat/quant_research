"""Five actual comparisons and predeclared public Holm; no account recomputation."""
from common import *
from study import TITLES,CLASS,policy
from paths import result_path
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from quant_research.core.evaluation import holm
rows=[];ps=[]
def preferred_review(item):
 p=REPORT/'candidates'/item/'review-v2.md'
 return p if p.exists() else REPORT/'candidates'/item/'review.md'
for i,key in enumerate(policy.KEYS,1):
 item=f'FIRE77-{i:02}';m=read_json(OUT/'analysis'/item/'metrics.json');r=read_json(result_path(item));by={z['role']:z for z in m['roles']};cash={z['role']:z for z in m['cash_bridges']};j=read_json(REPORT/'candidates'/item/'judgment.json')
 rows.append({'item_id':item,'mechanism':TITLES[key],'classification':CLASS[key],'ordinary_annual_return':by['candidate']['annual_return'],'ordinary_volatility':by['candidate']['annual_volatility'],'ordinary_max_drawdown':by['candidate']['max_drawdown'],'controls':{z:by[z]for z in[*policy.CONTROLS[key],'reverse']},'base':by['base:candidate'],'withdrawal':by['candidate_withdrawal'],'doublefee_withdrawal':by['candidate_withdrawal_cost'],'net_paid_coverage':cash['candidate_withdrawal']['net_paid_coverage'],'doublefee_net_paid_coverage':cash['candidate_withdrawal_cost']['net_paid_coverage'],'qualification':m['qualification'],'target_interventions':r['interventions'],'target_12_gate':r['qualification']['target_interventions_passed'],'all_scenario_comparisons':m['comparisons'],'decision':j['decision'],'economic_conclusion':j['controls'],'result_ref':reference(result_path(item)),'review_ref':reference(preferred_review(item))});ps.append(r['inference']['one_sided_p'])
adj=holm(ps)
write_json(REPORT/'receipts/five-item-holm.json',{'predeclared_items':[r['item_id']for r in rows],'raw_p':ps,'public_holm_adjusted_p':adj.tolist(),'evaluation_ref':reference(ROOT/'src/quant_research/core/evaluation.py'),'plan_ref':reference(REPORT/'plan.md'),'method':'Native candidate-control moving-block p, predeclared five-item publicHolm descriptive only; singleton family1, cumulative exposure, independent power/PIT/future confirmation not reset.'})
for z,p,q in zip(rows,ps,adj):z.update(raw_p=p,public_holm_adjusted_p=float(q))
assert not any(z['qualification']['eligible']for z in rows)
best=max(rows,key=lambda r:r['ordinary_annual_return']);base=rows[0]['base'];relation='低于'if best['ordinary_annual_return']<base['annual_return']else '高于或等于'
conclusion=f"FIRE77本批第9/10轮五个不同候选、五次完整同cohort比较、五项经济复盘完成，正式替代和新认证Base为0。最高普通净年化{100*best['ordinary_annual_return']:.3f}%（{best['item_id']}）{relation}真实每日Base{100*base['annual_return']:.3f}%。100万元、1872长期参考继承/旧参考重算0、生产及原科学门保持。"
write_json(REPORT/'comparison-overview.json',{'run_id':RUN,'round':77,'batch_round':9,'N':5,'M':5,'R':5,'candidate_rows':rows,'formal_replacements':0,'new_certified_base':0,'reference_inherited':1872,'reference_replays':0,'five_item_holm_ref':reference(REPORT/'receipts/five-item-holm.json')})
write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
inv=read_json(REPORT/'receipts/account-inventory.json');m=read_json(OUT/'analysis/FIRE77-01/metrics.json');bw=next(z for z in m['roles']if z['role']=='base:candidate_withdrawal');bc=next(z for z in m['cash_bridges']if z['role']=='base:candidate_withdrawal')
lines=['# FIRE77：本批第9/10轮','',conclusion,'','2022-01-04—2025-12-31，969会话，100万元独立空仓。各候选与必要控制十股各4%、两国债35%/15%、约10%当时NAV目标现金，60会话形成；现金目标不保证原生动态储备或无强卖。01首两形成共同预热，新规则T+1 2022-07-07起848会话；其他2022-01-05起968会话。T+2分别847/967会话，原账切片非新cohort或样本外。','', '| 候选 | 净年化 | 波动 | 回撤幅度 | 必要控制/反向年化 | 提款NAV/元 | 含已付财富/元 | 净实付覆盖 |','|---|---:|---:|---:|---|---:|---:|---:|']
for z in rows:
 controls='；'.join(f"{role} {100*v['annual_return']:.3f}%"for role,v in z['controls'].items())
 lines.append(f"| [{z['item_id']}](candidates/{z['item_id']}/{preferred_review(z['item_id']).name}) {z['mechanism']} | {100*z['ordinary_annual_return']:.3f}% | {100*z['ordinary_volatility']:.3f}% | {-100*z['ordinary_max_drawdown']:.3f}% | {controls} | {z['withdrawal']['terminal_nav_cny']:,.2f} | {z['withdrawal']['total_wealth_cny']:,.2f} | {100*z['net_paid_coverage']:.3f}% |")
lines+=['',f"真实每日Base年化/波动/回撤{100*base['annual_return']:.3f}%/{100*base['annual_volatility']:.3f}%/{-100*base['max_drawdown']:.3f}%；普通提款NAV{bw['terminal_nav_cny']:,.2f}元、含已付财富{bw['total_wealth_cny']:,.2f}元、净实付覆盖{100*bc['net_paid_coverage']:.3f}%。Base资产/频率/实际暴露不同，仍是总体价值与资格强制对照；事前同配置不等实际同暴露。"]
for z in rows:lines+=['',z['item_id']+'：'+z['economic_conclusion']+' '+z['decision']]
lines+=['',f"N=M=R=5；{inv['role_paths']}角色情景、{inv['unique_account_identities']}唯一账户身份、{inv['physical_manifests']}物理campaign manifest、{inv['shared_cache_manifests']}共享缓存manifest；{inv['frozen_non_base_participation_readbacks']}非Base按冻结check/identity/目标/receipt公共inspect_participation通过，25Base为原角色例外。实际account_result事件{inv['actual_account_result_events']}，新{inv['actual_new_events']}、复用/核验{inv['actual_reused_events']}；五Base先NAS逐表核回缓存，1872参考未重算。",'', '正数量持股包含零估值也占14槽；原生reserve_breach依max(0,80000−当日应付)与固定8万元现金观察、强卖分别报告。实付分配、应收、卖出本金和费税分列，原账全期/新规则期v2摘要与02 gross五情景全部保留。', '', '01序位共尾不等渐近尾依赖或beta中性；02列示差额有代码零平台；03实际FV业务中年度调节变化不等市价风险；04各项税费含VAT、comp_type未捕获；05greedy非全局最优或未来保证，mean二级同分实际影响分列。', '', '目标差/成交/活动/来源发布与未执行独立功效分开；[五项公共Holm](receipts/five-item-holm.json)仅描述，原singleton1、累计曝光和2019/PIT/未来确认门保持。', '', '[冻结计划](plan.md)、[状态说明](plan-status-before-targets.md)、[父方向核验](parent-feedback.md)、[过程错误与边界](process-deviations.md)、[账户计数](receipts/account-inventory.json)、[任务进度](receipts/task-progress-final.json)。完整源审/矩阵/账户/真实stdout/时钟在artifacts及NAS；closeout/异目录回读/稳定封存见receipts。当前投影不代表所有缺旧SHA历史字节恢复，未知日志和时钟不回填。']
(REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(conclusion,flush=True)
