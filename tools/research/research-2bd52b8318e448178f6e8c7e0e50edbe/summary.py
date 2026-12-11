"""FIRE64 reviewer-facing results and closeout conclusion."""
from quant_research.adapters.storage import read_json, write_json
from study import RUN, OUT, REPORT

ITEMS=[f'FIRE64-{i:02}' for i in range(1,6)]
def pct(x): return f'{100*x:.3f}%'
def pp(x): return f'{100*x:+.3f}'

def main():
    progress=read_json(REPORT/'receipts/task-progress-final.json')
    inventory=read_json(REPORT/'receipts/account-inventory.json')
    assert progress['ready'] and (progress['N'],progress['M'],progress['R'])==(5,5,5)
    assert inventory['role_paths']==105 and inventory['reference_cells_inherited']==1872
    rows=[]
    for item in ITEMS:
        m=read_json(OUT/'analysis'/item/'metrics.json')
        by={r['role']:r for r in m['roles']}
        cash={r['role']:r for r in m['cash_bridges']}
        rows.append({'item_id':item,'mechanism':m['name'],
          'candidate_annual_return':by['candidate']['annual_return'],
          'candidate_volatility':by['candidate']['annual_volatility'],
          'candidate_drawdown':-by['candidate']['max_drawdown'],
          'control_annual_return':by['control']['annual_return'],
          'parent_annual_return':by['parent']['annual_return'],
          'reverse_annual_return':by['reverse']['annual_return'],
          'deployed_base_annual_return':by['base:candidate']['annual_return'],
          'control_gap':m['comparisons']['control']['normal']['annual_return_gap'],
          'parent_gap':m['comparisons']['parent']['normal']['annual_return_gap'],
          'base_gap':m['comparisons']['base:candidate']['normal']['annual_return_gap'],
          'withdrawal_terminal_nav_cny':by['candidate_withdrawal']['terminal_nav_cny'],
          'withdrawal_total_wealth_cny':by['candidate_withdrawal']['total_wealth_cny'],
          'double_cost_withdrawal_total_wealth_cny':by['candidate_withdrawal_cost']['total_wealth_cny'],
          'withdrawal_net_paid_coverage':cash['candidate_withdrawal']['net_paid_coverage'],
          'double_cost_net_paid_coverage':cash['candidate_withdrawal_cost']['net_paid_coverage'],
          'reserve_breach_days':by['candidate_withdrawal']['reserve_breaches'],
          'double_cost_reserve_breach_days':by['candidate_withdrawal_cost']['reserve_breaches'],
          'forced_sales':by['candidate_withdrawal']['forced_sales'],
          'double_cost_forced_sales':by['candidate_withdrawal_cost']['forced_sales'],
          'qualification_eligible':m['qualification']['eligible'],
          'review':str(REPORT/'candidates'/item/'review.md')})
    assert all(not r['qualification_eligible'] for r in rows)
    assert all(abs(r['deployed_base_annual_return']-rows[0]['deployed_base_annual_return'])<1e-12 for r in rows)
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':64,'N':5,'M':5,'R':5,
        'reference_cells_inherited':1872,'reference_recomputed':0,'items':rows})
    lines=['# FIRE64：条件损失定权、收款占款、投资/筹资现金及登记股价值五项原生研究','',
      f'中央任务 `{RUN}` 完成五个不同候选、五次100万元原生同cohort完整比较及全部经济复盘，N/M/R=5/5/5。长期参考1872/1872继承、旧参考重算0；正式替代和新认证Base均0，生产未变。','',
      '2022-01-04—2025-12-31，969交易会话、17个60会话形成日，各角色空仓起账。真实部署Base普通净年化16.643%，资产池/日频与本轮候选不同，用于总体机会成本；同池control和parent用于机制判断。原生普通、双费、T+2、提款、双费提款及反向账户含订单、持仓、现金、费税和NAV。','',
      '| 候选 | 普通净年化 | 波动 | 回撤幅度 | 对control/pp | 对parent/pp | 对真实Base/pp |','|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| [{r['item_id']} {r['mechanism']}](candidates/{r['item_id']}/review.md) | {pct(r['candidate_annual_return'])} | {pct(r['candidate_volatility'])} | {pct(r['candidate_drawdown'])} | {pp(r['control_gap'])} | {pp(r['parent_gap'])} | {pp(r['base_gap'])} |")
    lines+=['','五项经济判断：','']
    for r in rows:
        j=read_json(REPORT/'candidates'/r['item_id']/'judgment.json')
        lines.append(f"- [{r['item_id']}](candidates/{r['item_id']}/review.md)：{j['decision']}")
    lines+=['','| 候选 | 提款末期NAV/元 | 提款总财富/元 | 双费提款总财富/元 | 净实付提款覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |','|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['item_id']} | {r['withdrawal_terminal_nav_cny']:,.2f} | {r['withdrawal_total_wealth_cny']:,.2f} | {r['double_cost_withdrawal_total_wealth_cny']:,.2f} | {pct(r['withdrawal_net_paid_coverage'])} / {pct(r['double_cost_net_paid_coverage'])} | {r['reserve_breach_days']}/{r['double_cost_reserve_breach_days']} | {r['forced_sales']}/{r['double_cost_forced_sales']} |")
    lines+=['',
      '净实付覆盖=(真实到账股息现金−已发生股息税)/已付提款；卖出本金和应收股息不计。所有费税已入原生NAV，不重复扣。'+str(inventory['role_paths'])+'个角色路径、'+str(inventory['unique_account_identities'])+'个唯一账户身份与'+str(inventory['physical_manifests'])+'个物理manifest已核。各候选的强卖和储备数字按普通/双费提款分列，不从普通账户推断双费行为。','',
      '收益前精确检索邻近历史并核读NAS原件；来源初筛遗漏融资字段、后续源审脚本变量遮蔽及修正输出均保留。父审在冻结前纠正首稿风险预算、净现金语义与事件股数单位；最终代码在目标前核形成日除权0—21股剔除、最小债负段5、行业容量与财报时点。01首比较后的同分/实际成交归因在[补注](candidates/FIRE64-01/review-addendum.md)：诊断不消费收益并非发生在收益前。当前供应商财报为修订版，不能认证首发PIT；旧窗已暴露，目标差与成交不等于独立确认或功效。不抹除失败原件或宣称零错误。','',
      '[冻结计划](plan.md)、[逐项复盘](candidates/)、[指标总表](candidate-summary.json)、[过程时钟与源审计](process-check-source-20261001.md)、[中央进度](receipts/task-progress-final.json)、[账户清单](receipts/account-inventory.json)与[最终NAS异目录回读](receipts/archive.json)保留可核。下一次FIRE研究从中央新建task65；本金、生产和原科学门不变。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    conclusion=('FIRE64 completed five distinct native CNY1m same-cohort comparisons and five economic reviews, N/M/R=5/5/5, with 1872 inherited reference cells and no reference recomputation. '
      +' '.join(f"{r['item_id']}: {read_json(REPORT/'candidates'/r['item_id']/'judgment.json')['decision']}" for r in rows)
      +' All five fail original formal qualification; current vendor vintage lacks certified first PIT and cohort is historically viewed. '
      +' Pretarget source/design corrections, original failed audits, native accounts, raw stdout/stderr, and post-first-review tie/execution addendum remain available. '
      +' No formal replacement/new certified Base or production change; next FIRE round requires a new task65.')
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    print('FIRE64 summary and closeout conclusion written',flush=True)

if __name__=='__main__': main()
