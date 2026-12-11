"""FIRE61 reviewer-facing account summary and central closeout conclusion."""
from quant_research.adapters.storage import read_json, write_json
from study_v3 import RUN, OUT, REPORT

ITEMS=['FIRE61-02','FIRE61-03','FIRE61-04','FIRE61-06','FIRE61-07']


def pct(x):return f'{100*x:.3f}%'
def pp(x):return f'{100*x:+.3f}'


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
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':61,'N':5,'M':5,'R':5,
        'reference_cells_inherited':1872,'reference_recomputed':0,'items':rows})
    lines=['# FIRE61：预案信息与股债现金风险五项原生研究','',
      f'中央任务 `{RUN}` 完成五个不同候选、五次100万元原生同cohort完整比较及全部经济复盘，N/M/R=5/5/5。长期参考1872/1872继承、旧参考重算0；正式替代和新认证Base均0，生产未变。',
      '',
      '2022-01-04—2025-12-31，969交易会话、17个60会话形成日，各角色空仓起账。真实部署Base约16.643%普通净年化，资产池/日频与本轮候选不同，用于总体机会成本而非同名单因果对照。原生普通、双费、T+2、提款、双费提款及反向账户含真实订单、持仓、现金、费税和NAV。',
      '', '| 候选 | 普通净年化 | 波动 | 回撤幅度 | 对control/pp | 对parent/pp | 对真实Base/pp |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| [{r['item_id']} {r['mechanism']}](candidates/{r['item_id']}/review.md) | {pct(r['candidate_annual_return'])} | {pct(r['candidate_volatility'])} | {pct(r['candidate_drawdown'])} | {pp(r['control_gap'])} | {pp(r['parent_gap'])} | {pp(r['base_gap'])} |")
    lines+=['',
      '02新预案事件门相对无门control有13/17形成目标差、普通财富多约2.06万元，现金覆盖也较高；但输真实已付事件parent的普通财富约2.10万元，且远输真实Base。03年度明确零预案只影响3/17晚期形成日，低于原12干预门，输无否决control；[03数量勘误](candidates/FIRE61-03/review-addendum.md)保留原已登记复盘。04同输入下行半波动对对称波动仅约+1.08基点年化，提款财富略输；[04重开条件补注](candidates/FIRE61-04/review-addendum.md)明确风险形状而非新增债息是核心。06相邻年度名义预案增长输同池当前预案现金率约5.745个百分点；07实付下降逐股转债虽胜同名单价格退出，但输固定股票parent财富、净实付现金及reverse。五项均未通过原资格。',
      '', '| 候选 | 提款总财富/元 | 双费提款总财富/元 | 净实付提款覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |',
      '|---|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['item_id']} | {r['withdrawal_total_wealth_cny']:,.2f} | {r['double_cost_withdrawal_total_wealth_cny']:,.2f} | {pct(r['withdrawal_net_paid_coverage'])} / {pct(r['double_cost_net_paid_coverage'])} | {r['reserve_breach_days']}/{r['double_cost_reserve_breach_days']} | {r['forced_sales']}/{r['double_cost_forced_sales']} |")
    lines+=['',
      '净实付覆盖=(真实到账股息现金−已发生股息税)/已付提款；卖出本金和应收股息不计。所有费税已入原生NAV，不重复扣。'+str(inventory['role_paths'])+'个角色路径、'+str(inventory['unique_account_identities'])+'个唯一账户身份与'+str(inventory['physical_manifests'])+'个物理manifest已核。预案与财报是供应商当前版本，首发PIT未证；全窗口历史已暴露，原独立确认和功效不能由bootstrap/目标数替代。',
      '',
      '首次冻结FIRE61-01在首形成日近180日首正预案只有4个合法名字，FIRE61-05在首形成日固定股603068.SH缺完整61价，均为0账户来源失败，不计N/M；原代码/计划及错误原件保留。第一次native campaign的机制分类卡不符中心枚举，在guard阶段0账户拒绝；[分类关联更正](feasibility-card-correction-v4.md)只映射登记语义，不变经济目标。早期预检启动后停止且无可观察输出，不声称内部完全未算。另一[股本单位实施更正](implementation-correction-v2.md)在账户前纳入同次送转及61价核查。',
      '',
      '[原冻结计划](plan.md)、[替代冻结计划](replacement-plan.md)、[逐项复盘](candidates/)、[指标总表](candidate-summary.json)、[过程复盘](process-review-final.md)、[超时推进检查](process-review-20261001.md)、[中央进度](receipts/task-progress-final.json)和[最终NAS异目录回读](receipts/archive.json)保留可核。下一次FIRE研究从中央新建task62，须读本轮失败和补注；本金、生产和原科学门不变。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    conclusion=('FIRE61 completed five distinct native CNY1m same-cohort comparisons and five economic reviews, '
      'N/M/R=5/5/5, with 1872 inherited reference cells and no reference recomputation. '
      'First proposal fresh-selection FIRE61-01 failed legal source coverage (4/10 opening stocks); '
      'cash-versus-price loss FIRE61-05 failed opening 61-stock-price coverage, both zero accounts. '
      'Replacement 06/07 were frozen before their targets or returns. The classification guard failed before accounts and was linked-corrected. '
      '02 beats no-event control in exposed ordinary wealth but loses actual-paid challenger parent and deployed Base; '
      '03 annual zero veto has only 3 differing formations below the original 12-event gate and loses no-veto control; '
      '04 downside bond risk gives about 1.08bp annual improvement over same-input symmetric risk but no material withdrawal benefit; '
      '06 annual proposal cash growth loses current proposal level; 07 paid-cash-decline exit beats price exit but loses fixed stock parent and reverse. '
      'All five fail original formal qualification; current vendor vintage lacks certified first PIT and cohort is historically viewed. '
      '03/04 linked review addenda correct wording without changing accounts. No formal replacement/new certified Base or production change; next FIRE round requires a new task62.')
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    print('FIRE61 summary and closeout conclusion written',flush=True)


if __name__=='__main__':main()

