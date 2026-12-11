"""Five-item predeclared Holm family and final real-book economic overview."""
from common import *
from study_v2 import TITLES,CLASS,policy
from paths import result_path
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from quant_research.core.evaluation import holm
from datetime import datetime,timezone
def main():
    rows=[];ps=[]
    for i,k in enumerate(policy.KEYS,1):
        item=f'FIRE74-{i:02}';m=read_json(OUT/'analysis'/item/'metrics.json');r=read_json(result_path(item));by={v['role']:v for v in m['roles']};cash={v['role']:v for v in m['cash_bridges']}
        suffix='-classification-v3' if i in (2,3,4) else '-v2' if i==1 else ''
        j=read_json(REPORT/'candidates'/item/('judgment'+suffix+'.json'));review=REPORT/'candidates'/item/('review'+suffix+'.md')
        ps.append(r['inference']['one_sided_p'])
        rows.append({'item_id':item,'mechanism':TITLES[k],'classification':CLASS[k],'ordinary_annual_return':by['candidate']['annual_return'],'ordinary_volatility':by['candidate']['annual_volatility'],'ordinary_max_drawdown':by['candidate']['max_drawdown'],'control_annual_returns':{role:by[role]['annual_return'] for role in [*policy.CONTROLS[k],'reverse']},'base_annual_return':by['base:candidate']['annual_return'],'withdrawal_terminal_nav_cny':by['candidate_withdrawal']['terminal_nav_cny'],'withdrawal_total_wealth_cny':by['candidate_withdrawal']['total_wealth_cny'],'doublefee_withdrawal_nav_cny':by['candidate_withdrawal_cost']['terminal_nav_cny'],'doublefee_withdrawal_total_wealth_cny':by['candidate_withdrawal_cost']['total_wealth_cny'],'net_paid_coverage':cash['candidate_withdrawal']['net_paid_coverage'],'doublefee_net_paid_coverage':cash['candidate_withdrawal_cost']['net_paid_coverage'],'qualification':m['qualification'],'target_formation_interventions':r['interventions'],'original_12_target_gate_passed':r['qualification']['target_interventions_passed'],'decision':j['decision'],'economic_conclusion':j['controls'],'all_scenario_comparisons':m['comparisons'],'cashflow_checks':{role:by[role] for role in ('candidate_withdrawal','candidate_withdrawal_cost')},'reserve_literal_and_native_ref':reference(OUT/'analysis'/item/'reserve-semantics.json'),'result_ref':reference(result_path(item)),'review_ref':reference(review)})
    adj=holm(ps)
    fam={'predeclared_items':[r['item_id'] for r in rows],'raw_p':ps,'public_holm_adjusted_p':adj.tolist(),'evaluation_ref':reference(ROOT/'src/quant_research/core/evaluation.py'),'plan_ref':reference(REPORT/'plan-v2.md'),'method':'Original native control comparison one-sided moving-block p, public Holm on all five predeclared items. Singleton native family=1 remains immutable; this is descriptive within-round aggregation and does not erase cumulative FIRE exposure or restore independent confirmation/power/PIT.','observed_at_utc':datetime.now(timezone.utc).isoformat()}
    fp=REPORT/'receipts/five-item-holm.json'
    if fp.exists():
        prior=read_json(fp);assert prior['raw_p']==ps and prior['public_holm_adjusted_p']==adj.tolist();fam=prior
    else:write_json(fp,fam)
    for z,p,q in zip(rows,ps,adj):z.update(raw_p=p,round5_holm_adjusted_p=float(q))
    best=max(rows,key=lambda r:r['ordinary_annual_return']);assert not any(r['qualification']['eligible'] for r in rows)
    conclusion=f"FIRE74本批第6/10轮五个不同候选、五次完整同cohort比较和五项全部经济复盘完成，正式替代及新认证Base为0。最高普通净年化{100*best['ordinary_annual_return']:.3f}%（{best['item_id']}）仍低于真实每日Base16.643%。必要分量、风险、净财富与实付未支持当前五方案升级；100万元、1872参考继承与旧参考重算0、生产及原科学门保持。"
    write_json(REPORT/'comparison-overview.json',{'run_id':RUN,'round':74,'batch_round':6,'N':5,'M':5,'R':5,'candidate_rows':rows,'formal_replacements':0,'new_certified_base':0,'five_item_holm_ref':reference(REPORT/'receipts/five-item-holm.json'),'reference_inherited':1872,'reference_replays':0})
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    inv=read_json(REPORT/'receipts/account-inventory.json')
    lines=['# FIRE74：本批第6/10轮','',conclusion,'','2022-01-04—2025-12-31，969会话、100万元空仓、60会话形成。本轮十股各5%，511010/511260固定35%/15%持有及再平衡。01/05前两形成共用已实付率暖机，新规则实际普通首次2022-07-07；02—04首次2022-01-05，T+2分别延后一会话。全期与新规则原账户切片分开，均为已暴露历史窗。', '', '| 候选 | 净年化 | 波动 | 回撤幅度 | 必要控制与反向年化 | 提款NAV | 含已付财富 | 净实付覆盖 |','|---|---:|---:|---:|---|---:|---:|---:|']
    for r in rows:
        rel=Path(r['review_ref']['path']).relative_to(REPORT).as_posix()
        lines.append(f"| [{r['item_id']}]({rel}) {r['mechanism']} | {100*r['ordinary_annual_return']:.3f}% | {100*r['ordinary_volatility']:.3f}% | {-100*r['ordinary_max_drawdown']:.3f}% | "+'; '.join(f'{k} {100*v:.3f}%' for k,v in r['control_annual_returns'].items())+f" | {r['withdrawal_terminal_nav_cny']:,.2f} | {r['withdrawal_total_wealth_cny']:,.2f} | {100*r['net_paid_coverage']:.3f}% |")
    lines+=['','真实Base普通年化/波动/回撤16.643%/6.953%/4.632%；普通提款NAV1,502,709.93元、含已付财富1,667,574.25元、净实付覆盖71.264%。Base资产配置与每日频率不同，整体经济价值和原资格均保留，不能将差异归为单一因果机制。','']
    for r in rows:lines.append(r['item_id']+'：'+r['economic_conclusion']+' '+r['decision'])
    lines+=['',f"N=M=R=5、125角色情景路径、{inv['unique_account_identities']}唯一账户、{inv['physical_manifests']} campaign物理manifest、{inv['shared_cache_manifests']}共享缓存manifest；100非Base按实际identity/目标/延迟/持仓回读参与，25Base使用合同角色例外。account_result真实{inv['actual_account_result_events']}事件，新{inv['actual_new_events']}、复用/核验{inv['actual_reused_events']}，参考1872格全部继承、重算0。实体缓存复制与复用不凑新机制或新比较。",'', '01/05各31角色，02—04各21角色，必要控制数量依问题而定。12正目标不保证全期仅12正持仓；正数量含零估值按原生14槽检查。原生max(0,80000-monthly_due)储备flag、固定8万元收盘现金不足、强卖和未满足提款分别报告；已付股息减已发生税为净实付，卖出本金/应收不作股息，费用已入NAV不重复扣。','', '五项共同统计家族的原p及公共Holm见[回执](receipts/five-item-holm.json)，均只作描述。02对原CFO实际仅5次形成目标差，原12门失败，合法完整描述性比较不豁免资格。首发PIT、2019全窗、独立功效及确认仍缺，不能把当前窗口升级为新样本外。','', '03收益后发现继承非金融flag和正则不排除“非银金融”总类，实际02—04影响范围已全查[分类回执](receipts/classification-gap.json)。中央资产合同无全局非金融排除，未修改池/公式/同分/账户；标签不是完整行业核验，金融企业合并CFO/CE可比性限制机制解释。01/05不使用该financial过滤。01 parent五情景各829零估值代码会话/679不同会话保留；公司行动持有/有效反对/主动申报及换股映射不能当自动实付现金。','', '[原计划](plan.md)、[账户前关联修正版](plan-v2.md)、[目标预检](target-check-summary.json)、[过程失败与更正](process-deviations.md)、[原账计数](receipts/account-inventory.json)、[进度](receipts/task-progress-final.json)。大来源/账户/stdout与时钟放artifacts和NAS，closeout及独立异目录回读、最后稳定封存和结束stdout见receipts；未覆盖时间、早期未单独持久化只读输出及CPU归因保持未知。']
    lines+=['', '上述首版classification-gap的角色首标签归类已被[关联v2](receipts/classification-gap-v2.json)更正：逐形成池覆盖不变，最终列任一形成曾标非银代码的全期贡献及标签变化，不称当期行业损益。04parent增加000935全期贡献25,853.13元，普通总投影41,633.78元；02/03实际持有数字不受首标签缺口影响。各旧review保留，最新版为02/03 classification-v3与04 classification-v2；账户/资格未改。']
    lines+=['', '04投票日双费提款3300股人读勘误已关联v3，当前02—04最新均为classification-v3；旧v2原文保留，原账issuer-holder-eligibility数量未变。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(conclusion,flush=True)
if __name__=='__main__':main()
