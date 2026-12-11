"""Write FIRE53 human and compact machine summaries from audited native books."""
from quant_research.adapters.storage import read_json, write_json
from study import RUN, OUT, REPORT

ITEMS=[f'FIRE53-{i:02}' for i in range(1,6)]
PARENTS={
 'FIRE53-01':'未限历史现金收益率池的现金差名单',
 'FIRE53-02':'同池FIRE52-05总负债惩罚直接父',
 'FIRE53-03':'同池经营利润增量单项',
 'FIRE53-04':'同池历史已付现金/价名单',
 'FIRE53-05':'同池固定资产增量单项',
}

def summary():
    p=read_json(REPORT/'receipts/task-progress-final.json')
    inv=read_json(REPORT/'receipts/account-inventory.json')
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    assert p['reference_matrix']['completed']==p['reference_matrix']['reviewed']==1872
    vals=[read_json(OUT/'analysis'/item/'metrics.json') for item in ITEMS]
    rows=[]
    for m in vals:
        item=m['item_id'];by={r['role']:r for r in m['roles']};c=by['candidate'];w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];cash=m['cash_bridges'][0];cc=m['cash_bridges'][1];q=m['comparisons']
        rows.append({'item_id':item,'mechanism':m['name'],'classification':'variant' if item<'FIRE53-03' else 'new',
          'candidate_annual_return':c['annual_return'],'candidate_volatility':c['annual_volatility'],
          'candidate_max_drawdown':c['max_drawdown'],'primary_control_gap':q['control']['normal']['annual_return_gap'],
          'parent_role':PARENTS[item],'parent_gap':q['parent']['normal']['annual_return_gap'],
          'deployed_base_gap':q['base:candidate']['normal']['annual_return_gap'],
          'withdrawal_terminal_nav_cny':w['terminal_nav_cny'],'withdrawal_total_wealth_cny':w['total_wealth_cny'],
          'double_cost_withdrawal_nav_cny':wc['terminal_nav_cny'],'double_cost_withdrawal_total_wealth_cny':wc['total_wealth_cny'],
          'actual_cash_paid_cny':cash['cash_paid_cny'],'dividend_tax_cny':cash['tax_paid_cny'],
          'net_paid_coverage':cash['net_paid_coverage'],'double_cost_net_paid_coverage':cc['net_paid_coverage'],
          'reserve_breach_days':w['reserve_breaches'],'double_cost_reserve_breach_days':wc['reserve_breaches'],
          'forced_sales':w['forced_sales'],'double_cost_forced_sales':wc['forced_sales'],
          'qualification_eligible':m['qualification']['eligible'],
          'human_review':str(REPORT/'candidates'/item/'review.md'),
          'economic_review':str(OUT/'reviews'/item/'economic-review-corrected.json' if item in ('FIRE53-02','FIRE53-03','FIRE53-05') else OUT/'reviews'/item/'economic-review.json')})
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':53,'N':5,'M':5,'R':5,
       'comparison_attempts':5,'reference_cells_inherited':1872,'reference_recomputed':0,'items':rows})
    lines=['# FIRE53：现金来源、负债结构及经营兑现','',
      f'中央任务 `{RUN}` 完成第53轮：5个不同候选、5次完整同cohort比较、5项经济复盘，N/M/R=5/5/5。长期参考1872/1872格继承并复核，旧参考重算0。正式替代和新增认证Base均0；真实每日部署Base及生产未改。','',
      '同cohort为100万元空仓，2022-01-04—2025-12-31共969会话、17个60会话形成日。候选50%股票、35% 511010、15% 511260；真实Base每日carry且资产池、现金及风险暴露不同。每项原生普通、双费、T+2、提款、双费提款及必要控制完整。财报首发vintage缺证，窗口历史已暴露。','',
      '| 候选 | 净年化 | 波动 | 回撤幅度 | 对主控制/pp | parent实际含义及差/pp | 对真实Base/pp |',
      '|---|---:|---:|---:|---:|---|---:|']
    for m in vals:
        item=m['item_id'];c=next(r for r in m['roles'] if r['role']=='candidate');q=m['comparisons']
        lines.append(f"| [{item} {m['name']}](candidates/{item}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*q['control']['normal']['annual_return_gap']:+.3f} | {PARENTS[item]} {100*q['parent']['normal']['annual_return_gap']:+.3f} | {100*q['base:candidate']['normal']['annual_return_gap']:+.3f} |")
    b=next(r for r in vals[0]['roles'] if r['role']=='base:candidate')
    lines+=['',f"真实每日Base普通净年化{b['annual_return']:.3%}、波动{b['annual_volatility']:.3%}、回撤幅度{-b['max_drawdown']:.3%}。01同名单历史现金权重分散降低实际现金来源HHI，但现金到账、覆盖及财富不及等权控制。02非应付负债扩张代理比直接父只多0.417pp，提款现金覆盖稍低于parent。03共同增长池内联合排序优于营收增长，仍不及利润单项且现金覆盖下降。04最近一次付款月份互补代理对现金差控制多0.804pp，但实际付款正月份仅22对21，储备不足均0，主要差异伴随股票盈亏。05投入后兑现排序旧窗价格收益较强，但普通/双费提款各有6个储备不足日。所有候选明显弱于真实Base且原资格未过。",'',
      '| 候选 | 对主控制：普通/pp | 双费/pp | T+2/pp | 提款/pp | 提款双费/pp |',
      '|---|---:|---:|---:|---:|---:|']
    for m in vals:
        q=m['comparisons']['control'];lines.append('| '+m['item_id']+' | '+' | '.join(f"{100*q[k]['annual_return_gap']:+.3f}" for k in ('normal','_cost','_delay','_withdrawal','_withdrawal_cost'))+' |')
    lines+=['','| 候选 | 提款末NAV/元 | NAV+已付提款财富/元 | 双费末NAV/财富/元 | 实付现金/元 | 净实付覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |',
      '|---|---:|---:|---:|---:|---:|---:|---:|']
    for m in vals:
        by={r['role']:r for r in m['roles']};w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];cash=m['cash_bridges'][0];cc=m['cash_bridges'][1]
        lines.append(f"| {m['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {wc['terminal_nav_cny']:,.2f} / {wc['total_wealth_cny']:,.2f} | {cash['cash_paid_cny']:,.2f} | {cash['net_paid_coverage']:.2%} / {cc['net_paid_coverage']:.2%} | {w['reserve_breaches']}/{wc['reserve_breaches']} | {w['forced_sales']}/{wc['forced_sales']} |")
    lines+=['','各项已付提款164,864.32元；财富是末NAV加已付提款。净实付覆盖=(实际到账现金−已发生股息税)/已付提款，不包括应收及变卖本金；费税已入NAV不重复扣。真实Base同窗提款财富1,667,574.25元，净实付覆盖71.264%。','',
      '现金来源、资本和绝对盈亏集中分别按不同分母与时间聚合，参见[方法补注](method-clarification.md)。02、03、05的成本符号文字有[02](candidates/FIRE53-02/review-errata.md)、[03](candidates/FIRE53-03/review-errata.md)、[05](candidates/FIRE53-05/review-errata.md)关联勘误；原review/经济复盘保留，账户、资格未重跑。','',
      f"{inv['role_paths']}角色路径、{inv['unique_account_identities']}唯一账户身份及{inv['physical_manifests']}物理manifest已原账回读；80个非Base角色参与核验通过。checkpoint是身份回读，不冒称计算节省。原资格函数逐项结果在各候选复盘；独立功效评价器未运行，形成目标差不等于成交干预或统计功效。旧窗不提供PIT/独立确认。",'',
      '[收益前计划](plan.md)、[逐项复盘](candidates/)、[机器摘要](candidate-summary.json)、[中央进度](receipts/task-progress-final.json)、[流程复盘](process-review.md)及[归档回执](receipts/archive.json)可核。下一获授权FIRE研究应新建task54。']
    assert not (REPORT/'README.md').exists()
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    process=['# FIRE53 执行与机制复盘','',
      '从已完成FIRE52中央任务接续；先精确检索历史并按SHA取NAS原文，核17个形成日、相邻财政年各自披露、现金付款和股份可用两时钟，收益前冻结五项经济规则及控制。01为同名单权重干预、02为总负债/应付结构、03为经营增长兑现、04为跨公司最近付款月份互补、05为上年投资后会计兑现；控制与parent实际角色逐项写明。','',
      '收益前代码探针曾有一处pandas轴对齐导致内存异常，未冻结、未触碰本轮账户收益；修正后17日期形成共同池和20个角色目标均核权重和100%。03/05在看目标/收益前明确利润/CFO和固定资产/CFO严格正增量，控制继承同池；零负缺值不当零。未改公共src或其他lane。','',
      '七步代表交付通过、五项target/source/implementation预检通过后先跑01完整比较，立即完成人读/机器经济复盘与delivery，首task-progress为1/1/1，然后才执行剩余四项。五比较、105角色路径及全部复盘完成，80个非Base真实持仓/订单参与核验通过。','',
      '02/03/05原经济复盘的费税方向已正确写作“较parent多”，后接“两个数相加”的话不符有符号成本定义；旧原文保全，每项关联文字更正并新登记经济复盘，未重跑账户。HHI三种分母与时间聚合在方法补注中说明。','',
      '五候选均未通过原PIT、风险、提款压力及独立样本门；独立功效未执行。1872参考继承且最终逐格复核，未重算旧参考。真实生产、本金、部署Base和长期科学门未改。']
    (REPORT/'process-review.md').write_text('\n'.join(process)+'\n',encoding='utf-8')
    conclusion=('FIRE53 completed five distinct same-cohort native comparisons and five economic reviews, plus linked text-only cost-sign corrections and 1872 inherited reference cells. Cash-source equalization reduced actual cash concentration but lowered cash receipts and wealth against the same-name control. Payable-adjusted liability pressure slightly beat its direct FIRE52 parent; growth-conversion ranking did not beat profit-only; last-payment-month complement had a small price-wealth gain but no reserve-pressure improvement; capex realization had six reserve-breach days. All five lag deployed daily Base and fail original PIT, risk/spending-aware or independent confirmation gates. Keep Base and production unchanged; next authorized FIRE round requires a new task54.')
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    print('FIRE53 readable summary and conclusion written')

if __name__=='__main__':summary()
