"""FIRE62 reviewer-facing results and closeout conclusion."""
from quant_research.adapters.storage import read_json, write_json
from study import RUN, OUT, REPORT

ITEMS=[f'FIRE62-{i:02}' for i in range(1,6)]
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
          'withdrawal_total_wealth_cny':by['candidate_withdrawal']['total_wealth_cny'],
          'double_cost_withdrawal_total_wealth_cny':by['candidate_withdrawal_cost']['total_wealth_cny'],
          'withdrawal_net_paid_coverage':m['cash_bridges'][0]['net_paid_coverage'],
          'double_cost_net_paid_coverage':m['cash_bridges'][1]['net_paid_coverage'],
          'reserve_breach_days':by['candidate_withdrawal']['reserve_breaches'],
          'double_cost_reserve_breach_days':by['candidate_withdrawal_cost']['reserve_breaches'],
          'forced_sales':by['candidate_withdrawal']['forced_sales'],
          'double_cost_forced_sales':by['candidate_withdrawal_cost']['forced_sales'],
          'qualification_eligible':m['qualification']['eligible'],
          'review':str(REPORT/'candidates'/item/'review.md')})
    assert all(not r['qualification_eligible'] for r in rows)
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':62,'N':5,'M':5,'R':5,
        'reference_cells_inherited':1872,'reference_recomputed':0,'items':rows})
    lines=['# FIRE62：利润桥、增长资金占用与股债协动五项原生研究','',
      f'中央任务 `{RUN}` 完成五个不同候选、五次100万元原生同cohort完整比较及全部经济复盘，N/M/R=5/5/5。长期参考1872/1872继承、旧参考重算0；正式替代和新认证Base均0，生产未变。','',
      '2022-01-04—2025-12-31，969交易会话、17个60会话形成日，各角色空仓起账。真实部署Base普通净年化16.643%，资产池/日频与本轮候选不同，用于总体机会成本；同池control和parent用于机制判断。原生普通、双费、T+2、提款、双费提款及反向账户含订单、持仓、现金、费税和NAV。','',
      '| 候选 | 普通净年化 | 波动 | 回撤幅度 | 对control/pp | 对parent/pp | 对真实Base/pp |','|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| [{r['item_id']} {r['mechanism']}](candidates/{r['item_id']}/review.md) | {pct(r['candidate_annual_return'])} | {pct(r['candidate_volatility'])} | {pct(r['candidate_drawdown'])} | {pp(r['control_gap'])} | {pp(r['parent_gap'])} | {pp(r['base_gap'])} |")
    lines+=['',
      '01非成本正利润桥虽胜同池营业利润率控制1.265个百分点，却只胜旧49-02重建parent 0.049个百分点，净实付提款覆盖还略输parent。02非营业成本增量普通净年化为负，输新增毛利、营业利润及反向排序。03销售减应收仅胜纯销售增长0.177个百分点，提款现金覆盖反而较低。04低股债相关虽胜高相关reverse，却输必要低波control 2.895个百分点，波动、回撤和实付覆盖也更差；低波只是已测试控制，不算下一候选。05同财年已付/利润桥胜已付收益率控制1.980个百分点，但更高风险且提款净实付覆盖仅16.068%，没有转化为家庭现金优势。五项均未通过原资格。','',
      '| 候选 | 提款总财富/元 | 双费提款总财富/元 | 净实付提款覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |','|---|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['item_id']} | {r['withdrawal_total_wealth_cny']:,.2f} | {r['double_cost_withdrawal_total_wealth_cny']:,.2f} | {pct(r['withdrawal_net_paid_coverage'])} / {pct(r['double_cost_net_paid_coverage'])} | {r['reserve_breach_days']}/{r['double_cost_reserve_breach_days']} | {r['forced_sales']}/{r['double_cost_forced_sales']} |")
    lines+=['',
      '净实付覆盖=(真实到账股息现金−已发生股息税)/已付提款；卖出本金和应收股息不计。03和05的“无强卖”仅指普通费用提款；双费各1次，见各自[03补注](candidates/FIRE62-03/review-addendum.md)和[05补注](candidates/FIRE62-05/review-addendum.md)。所有费税已入原生NAV，不重复扣。'+str(inventory['role_paths'])+'个角色路径、'+str(inventory['unique_account_identities'])+'个唯一账户身份与'+str(inventory['physical_manifests'])+'个物理manifest已核。','',
      '收益前先精确读取历史原件；最初04用原生ex到付款滞后检验发现全0日，放弃旧定义并保留原稿。来源审计第一次v4 JSON序列化失败，修正落盘后重新核源。父一致性检查又发现上一财年公告当日可用性错误；已在目标/账户之前改为公告日期严格早于形成日，重跑17期来源计数不变。复制的旧summary helper第一次因过期import报错，原日志保留，已在汇总前修正。这些错误不写成零错误；供应商修订vintage仍非首发PIT，全窗口已暴露，目标干预及bootstrap不代替独立确认或功效。','',
      '[冻结计划](plan.md)、[逐项复盘](candidates/)、[指标总表](candidate-summary.json)、[过程检查](process-check-20261001.md)、[过程更正与原件](process-review-final.md)、[中央进度](receipts/task-progress-final.json)、[账户清单](receipts/account-inventory.json)、[原始运行证据映射](receipts/bootstrap-evidence.json)与[最终NAS异目录回读](receipts/archive.json)保留可核。下一次FIRE研究从中央新建task63；本金、生产和原科学门不变。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    conclusion=('FIRE62 completed five distinct native CNY1m same-cohort comparisons and five economic reviews, '
      'N/M/R=5/5/5, with 1872 inherited reference cells and no reference recomputation. '
      'The operating bridge improves its operating-margin control but barely its 49-02 reconstructed parent and has lower net-paid withdrawal coverage. '
      'The other-cost increase loses essential controls and reverse; customer-credit-adjusted sales barely beats pure sales growth. '
      'Low stock-bond comovement selection loses the simpler low-volatility necessary control on wealth, volatility, drawdown and paid-cash coverage despite beating high-correlation reverse. '
      'Fiscal paid-to-profit bridge wins ordinary wealth over paid-yield control but loses risk and paid withdrawal coverage. '
      'All five fail original formal qualification; current vendor vintage lacks certified first PIT and cohort is historically viewed. '
      'Pretarget source/timing corrections, old versions, account books, raw stdout/stderr, and 03/05 withdrawal-scenario wording addenda remain available. '
      'No formal replacement/new certified Base or production change; next FIRE round requires a new task63.')
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    print('FIRE62 summary and closeout conclusion written',flush=True)

if __name__=='__main__': main()
