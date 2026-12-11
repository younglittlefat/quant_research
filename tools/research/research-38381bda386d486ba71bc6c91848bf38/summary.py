"""FIRE65 reviewer-facing results and closeout conclusion."""
from quant_research.adapters.storage import read_json, write_json
from study_v3 import RUN, OUT, REPORT

ITEMS=[f'FIRE65-{i:02}' for i in range(1,6)]
def pct(x): return f'{100*x:.3f}%'
def pp(x): return f'{100*x:+.3f}'

def main():
    progress=read_json(REPORT/'receipts/task-progress-final.json')
    inventory=read_json(REPORT/'receipts/account-inventory.json')
    assert progress['ready'] and (progress['N'],progress['M'],progress['R'])==(5,5,5)
    assert inventory['role_paths']==130 and inventory['reference_cells_inherited']==1872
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
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':65,'N':5,'M':5,'R':5,
        'reference_cells_inherited':1872,'reference_recomputed':0,'items':rows})
    lines=['# FIRE65：季节与价格资本、年度支付下限、近端净余额、水下年龄、季度互补五项原生研究','',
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
      '收益前精确检索邻近历史并核读NAS原件；初始脚本语法/价格历史检查失败、v1目标04与深度control零差异、v2目标04年龄同分全由代码主导均保留。最终v3在任何候选账户收益前只调整04共同水下池及年龄同分规则；父任务收益前审定改法并条件放行，子先生成v3目标与七步代表验证，父最终哈希复核和首个campaign启动有时间重叠。01首比较后的[原账补注](candidates/FIRE65-01/review-addendum.md)为收益后归因，保留原审计和补充证据；05季度[支付日原账](../../artifacts/research-sessions/'+RUN+'/analysis/FIRE65-05/paid-quarter-diagnostic.json)显示候选相对全年金额control仅少一个零到账季度，与季度种类parent同为4/16，较无款间隔extra的2/16仍弱。05提款末净NAV已扣除已付提款，低于初始本金；含已付提款总财富另列，不能混同现金余额。当前供应商财报为修订版，不能认证首发PIT；旧窗已暴露，目标差与成交不等于独立确认或功效。不抹除失败原件或宣称零错误。','',
      '[最终冻结计划](plan-v3.md)、[逐项复盘](candidates/)、[指标总表](candidate-summary.json)、[过程时钟与源审计](process-check-source-20261001.md)、[中央进度](receipts/task-progress-final.json)、[账户清单](receipts/account-inventory.json)与[最终NAS异目录回读](receipts/archive.json)保留可核。下一次FIRE研究从中央新建task66；本金、生产和原科学门不变。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    conclusion=('FIRE65 completed five distinct native CNY1m same-cohort comparisons and five economic reviews, N/M/R=5/5/5, with 1872 inherited reference cells and no reference recomputation. '
      +' '.join(f"{r['item_id']}: {read_json(REPORT/'candidates'/r['item_id']/'judgment.json')['decision']}" for r in rows)
      +' All five fail original formal qualification; current vendor vintage lacks certified first PIT and cohort is historically viewed. '
      +' Pretarget source corrections and target-informed but pre-return v1/v2 redesigns, original failed audits, native accounts, raw stdout/stderr, and post-first-review active-account addendum remain available. '
      +' No formal replacement/new certified Base or production change; next FIRE round requires a new task66.')
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    print('FIRE65 summary and closeout conclusion written',flush=True)

if __name__=='__main__': main()
