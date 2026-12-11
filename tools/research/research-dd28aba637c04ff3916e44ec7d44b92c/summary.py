"""FIRE63 reviewer-facing results and closeout conclusion."""
from quant_research.adapters.storage import read_json, write_json
from study import RUN, OUT, REPORT

ITEMS=[f'FIRE63-{i:02}' for i in range(1,6)]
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
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':63,'N':5,'M':5,'R':5,
        'reference_cells_inherited':1872,'reference_recomputed':0,'items':rows})
    lines=['# FIRE63：债券下跌区段、真实收款、付款季节及资产现金用途五项原生研究','',
      f'中央任务 `{RUN}` 完成五个不同候选、五次100万元原生同cohort完整比较及全部经济复盘，N/M/R=5/5/5。长期参考1872/1872继承、旧参考重算0；正式替代和新认证Base均0，生产未变。','',
      '2022-01-04—2025-12-31，969交易会话、17个60会话形成日，各角色空仓起账。真实部署Base普通净年化16.643%，资产池/日频与本轮候选不同，用于总体机会成本；同池control和parent用于机制判断。原生普通、双费、T+2、提款、双费提款及反向账户含订单、持仓、现金、费税和NAV。','',
      '| 候选 | 普通净年化 | 波动 | 回撤幅度 | 对control/pp | 对parent/pp | 对真实Base/pp |','|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| [{r['item_id']} {r['mechanism']}](candidates/{r['item_id']}/review.md) | {pct(r['candidate_annual_return'])} | {pct(r['candidate_volatility'])} | {pct(r['candidate_drawdown'])} | {pp(r['control_gap'])} | {pp(r['parent_gap'])} | {pp(r['base_gap'])} |")
    lines+=['',
      '01债券下跌区段选股在普通净财富上胜低波与无条件下跌两控制，但候选波动、回撤和税后提款覆盖均输低波，且远弱于真实Base。02客户实收减收入胜两单分量财富控制，但提款净实付覆盖输实收控制、风险远高于真实Base。03历史90日季节胜三年平均付现金额，却输最近365日实付率parent；[现金与本金补注](candidates/FIRE63-03/review-addendum.md)核明普通提款NAV已低于本金，毛到账高于Base但税后实到略低。04固定资产增/在建下降共同方向略输固定资产单分量，反向排序更强；不能把余额变化当真实转固或可分配现金。05扣已列偿借正缺口的普通净年化5.957%，低于直接FCF控制6.614%，风险和税后提款覆盖亦较差；双费提款强卖2次。五项均未通过原生资格。','',
      '| 候选 | 提款末期NAV/元 | 提款总财富/元 | 双费提款总财富/元 | 净实付提款覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |','|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['item_id']} | {r['withdrawal_terminal_nav_cny']:,.2f} | {r['withdrawal_total_wealth_cny']:,.2f} | {r['double_cost_withdrawal_total_wealth_cny']:,.2f} | {pct(r['withdrawal_net_paid_coverage'])} / {pct(r['double_cost_net_paid_coverage'])} | {r['reserve_breach_days']}/{r['double_cost_reserve_breach_days']} | {r['forced_sales']}/{r['double_cost_forced_sales']} |")
    lines+=['',
      '净实付覆盖=(真实到账股息现金−已发生股息税)/已付提款；卖出本金和应收股息不计。所有费税已入原生NAV，不重复扣。'+str(inventory['role_paths'])+'个角色路径、'+str(inventory['unique_account_identities'])+'个唯一账户身份与'+str(inventory['physical_manifests'])+'个物理manifest已核。各候选的强卖和储备数字按普通/双费提款分列，不从普通账户推断双费行为。','',
      '收益前精确检索邻近历史并读取NAS原件；源审计最初跨非形成日断言、在建字段前缀、前期资产字段及滚动付款草案均保留旧原件。父审在冻结前纠正03完整自然年与90日季节、04全共同池的零分、05仅已列借还现金差额等表述；原输入审计复核及实施源审计均在目标前完成。一次误用累计`--limit 1`只验证既有检查点，没有新账户；更正为累计`--limit 2`后继续，后续逐项执行保留检查点核验。不抹除日志或声称零错误。当前供应商财报为修订版，不能认证首发PIT；旧窗已暴露，目标差与成交不等于独立确认或功效。','',
      '[冻结计划](plan.md)、[逐项复盘](candidates/)、[指标总表](candidate-summary.json)、[过程时钟与源审计](process-check-source-20261001.md)、[中央进度](receipts/task-progress-final.json)、[账户清单](receipts/account-inventory.json)、[原始运行证据映射](receipts/bootstrap-evidence.json)与[最终NAS异目录回读](receipts/archive.json)保留可核。下一次FIRE研究从中央新建task64；本金、生产和原科学门不变。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    conclusion=('FIRE63 completed five distinct native CNY1m same-cohort comparisons and five economic reviews, N/M/R=5/5/5, with 1872 inherited reference cells and no reference recomputation. '
      'Stock downside conditional on bond-loss segments wins ordinary wealth over two same-pool defensive controls but loses low-volatility risk and paid withdrawal coverage. '
      'Actual customer collections less same-year accrued revenue wins ordinary wealth over single-component controls but does not improve paid cash coverage versus the receipts control or match deployed Base risk. '
      'Three-complete-calendar-year 90-day paid season improves old-window cash against three-year amount control but loses recent-365-day paid-yield wealth, leaves withdrawal NAV below CNY1m, and pays slightly less after tax than deployed Base. '
      'Positive fixed-asset movement with construction balance decline fails fixed-asset and reverse controls, without identifying actual asset conversion. '
      'Deducting the listed repayment-over-borrowing positive gap from FCF loses the direct FCF control on ordinary wealth, risk and net-paid withdrawal coverage; double-cost withdrawal incurs two forced sales. '
      'All five fail original formal qualification; current vendor vintage lacks certified first PIT and cohort is historically viewed. '
      'Pretarget source/design corrections, original failed scripts, actual accounts, raw stdout/stderr, and 03 cash/principal addendum remain available. '
      'No formal replacement/new certified Base or production change; next FIRE round requires a new task64.')
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    print('FIRE63 summary and closeout conclusion written',flush=True)

if __name__=='__main__': main()
