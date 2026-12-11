"""Source-backed FIRE54 closeout overview."""
from quant_research.adapters.storage import read_json, write_json
from study_v2 import RUN, OUT, REPORT

ITEMS=[f'FIRE54-{i:02}' for i in range(1,6)]
PARENTS={
 'FIRE54-01':'同池FIRE53-04最近实付月份互补',
 'FIRE54-02':'FIRE53-05同名单、无额外现金预算',
 'FIRE54-03':'同池过去两年实付现金均值',
 'FIRE54-04':'同池年度FCF/资产',
 'FIRE54-05':'同池形成日价格动量',
}

def summary():
    p=read_json(REPORT/'receipts/task-progress-after-corrections.json')
    inv=read_json(REPORT/'receipts/account-inventory.json')
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    assert p['reference_matrix']['completed']==p['reference_matrix']['reviewed']==1872
    vals=[read_json(OUT/'analysis'/item/'metrics.json') for item in ITEMS]
    rows=[]
    for m in vals:
        item=m['item_id'];by={r['role']:r for r in m['roles']};c=by['candidate'];w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];cash=m['cash_bridges'][0];cc=m['cash_bridges'][1];q=m['comparisons']
        rows.append({'item_id':item,'mechanism':m['name'],'classification':'variant' if item in ('FIRE54-01','FIRE54-02','FIRE54-05') else 'new',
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
          'economic_review':str(OUT/'reviews'/item/('economic-review-corrected-v2.json' if item=='FIRE54-04' else 'economic-review-corrected.json' if item=='FIRE54-03' else 'economic-review.json'))})
    assert not any(r['qualification_eligible'] for r in rows)
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':54,'N':5,'M':5,'R':5,
       'comparison_attempts':5,'reference_cells_inherited':1872,'reference_recomputed':0,'items':rows})
    lines=['# FIRE54：历史现金到账时点、提款预算与分配质量','',
      f'中央任务 `{RUN}` 完成第54轮：5个不同候选、5次完整同cohort比较、5项经济复盘，N/M/R=5/5/5。长期参考1872/1872格继承并复核，旧参考重算0。正式替代和新增认证Base均0；真实每日部署Base及生产未改。','',
      '同cohort为100万元空仓，2022-01-04—2025-12-31共969会话、17个每60会话形成日。候选常规目标50%股票、35% 511010、15% 511260；02按已知提款/历史到账代理从511260留额外现金。原生提款账户先扣8万元储备后按可投NAV应用目标权重；普通账户不启用提款储备。真实Base每日carry且资产池、现金及风险暴露不同。财报首发vintage缺证，窗口已暴露。','',
      '原01“最弱滚动季度”版本在收益前目标探针中17期皆零、对主控制目标差0/17，因此零账户且不计候选；冻结代码/计划和失败原件保留。关联v2改为历史现金到账月份的凹效用，对主控制目标差6/17；170个正数值边际不是170个独立干预，六次换股时历史年度现金金额也升高，不能把账簿差额单独归因于月份分散。04原覆盖比上界使166/170个入选股票分数为+5，其连续强弱解释已有[关联补注](candidates/FIRE54-04/review-errata.md)及新登记复盘，原件保留。03波动率与04隐含总股数公式的纯文字错误另有[03勘误](candidates/FIRE54-03/review-errata.md)、[04勘误](candidates/FIRE54-04/review-errata-2.md)，账户不重跑。05原始调整价120—20会话动量在443个所选源行与快照完全一致，仍不提供首发PIT认证。','',
      '| 候选 | 净年化 | 波动 | 回撤幅度 | 对主控制/pp | parent实际含义及差/pp | 对真实Base/pp |',
      '|---|---:|---:|---:|---:|---|---:|']
    for m in vals:
        item=m['item_id'];c=next(r for r in m['roles'] if r['role']=='candidate');q=m['comparisons']
        lines.append(f"| [{item} {m['name']}](candidates/{item}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*q['control']['normal']['annual_return_gap']:+.3f} | {PARENTS[item]} {100*q['parent']['normal']['annual_return_gap']:+.3f} | {100*q['base:candidate']['normal']['annual_return_gap']:+.3f} |")
    b=next(r for r in vals[0]['roles'] if r['role']=='base:candidate')
    lines+=['',f"真实每日Base普通净年化{b['annual_return']:.3%}、波动{b['annual_volatility']:.3%}、回撤幅度{-b['max_drawdown']:.3%}。主控制是机制归因，parent是本轮同cohort诊断；与部署Base差异包含股票池、债券及现金配置。",'',
      '| 候选 | 对主控制：普通/pp | 双费/pp | T+2/pp | 提款/pp | 提款双费/pp |','|---|---:|---:|---:|---:|---:|']
    for m in vals:
        q=m['comparisons']['control'];lines.append('| '+m['item_id']+' | '+' | '.join(f"{100*q[k]['annual_return_gap']:+.3f}" for k in ('normal','_cost','_delay','_withdrawal','_withdrawal_cost'))+' |')
    lines+=['','| 候选 | 提款末NAV/元 | NAV+已付提款财富/元 | 双费末NAV/财富/元 | 实付现金/元 | 净实付覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for m in vals:
        by={r['role']:r for r in m['roles']};w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];cash=m['cash_bridges'][0];cc=m['cash_bridges'][1]
        lines.append(f"| {m['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {wc['terminal_nav_cny']:,.2f} / {wc['total_wealth_cny']:,.2f} | {cash['cash_paid_cny']:,.2f} | {cash['net_paid_coverage']:.2%} / {cc['net_paid_coverage']:.2%} | {w['reserve_breaches']}/{wc['reserve_breaches']} | {w['forced_sales']}/{wc['forced_sales']} |")
    lines+=['','财富为末NAV加已付提款。净实付覆盖=(实际到账现金−已发生股息税)/已付提款，不包括应收及变卖本金；费税已入NAV不重复扣。各项实际现金桥、发行人到账HHI、每日股票市值HHI、绝对盈亏集中、逐年坏阶段及原资格函数结果见逐项复盘。独立功效评价器未运行；17个形成目标差不是17次独立发布、实际成交或统计功效。','',
      f"{inv['role_paths']}角色路径、{inv['unique_account_identities']}唯一账户身份及{inv['physical_manifests']}物理manifest已原账回读；80个非Base角色的债券载体及原生订单参与核验通过。checkpoint为身份回读，不冒称计算节省。",'',
      '[原冻结计划](plan.md)、[关联修正计划](plan-v2.md)、[原01失败](receipts/preflight-v1-failure.json)、[逐项复盘](candidates/)、[机器摘要](candidate-summary.json)、[中央进度](receipts/task-progress-after-corrections.json)、[流程复盘](process-review.md)及[归档回执](receipts/archive.json)可核。下一获授权FIRE研究应新建task55。']
    assert not (REPORT/'README.md').exists()
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    process=['# FIRE54 执行与机制复盘','',
      '前驱FIRE53已完成。先从中央领取新任务、精确检索并按SHA取原文；核财报、付款及股份两时钟，收益前冻结五题及对照。原01最弱滚动季度项在17期全零，尚未跑任何账户即停止；保留失败原件、另冻v2月度凹效用金额分散度，未把两版01算两题。其他四题公式不变。','',
      'v2所有候选/控制/parent/reverse目标和实施预检通过，01对主控制6/17期不同，其余四题17/17；05原始价格窗口443所选源行吻合。七步代表交付通过后先跑01完整比较，立即逐账复盘与中央登记，再跑余四项。04源分布回读发现166/170个入选目标分数截在+5；原经济复盘和账户保留，关联补注及更正复盘另行登记。','',
      '五比较、105角色路径及80个非Base载体/订单参与核验通过；每项保留普通、双费、延迟及提款场景。03/04纯文字误述保留原文并关联新复盘回执，不改原账户、资格或试验定义。原资格函数逐项结果如实登记，独立功效未执行；旧窗无首发PIT与未来独立确认。1872参考继承且最终逐格复核，未重算。真实生产、本金、部署Base和长期科学门未改。']
    (REPORT/'process-review.md').write_text('\n'.join(process)+'\n',encoding='utf-8')
    conclusion=('FIRE54 completed five distinct same-cohort native comparisons and five economic reviews after preserving a zero-account frozen first design whose weakest-quarter term never affected any of 17 formation targets. The linked v2 historical paid-cash concave monthly score affected six formation baskets; actual receipts and concentration were assessed from books, with historical annual cash amount confounding the timing mechanism. The other candidates tested dynamic spending runway, lower of two annual paid-cash amounts, capped FCF-to-estimated-payout funding, and combined paid cash yield with formation momentum. The funding score hit its +5 cap in 166 of 170 selected stock targets, so its continuous-rank interpretation was linked-corrected without replay. All five fail original qualification, including missing first-publication PIT and independent future confirmation. No replacement or new certified Base; deployed Base and production unchanged. Next authorized FIRE round requires new task55.')
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    print('FIRE54 readable summary and conclusion written',flush=True)

if __name__=='__main__':summary()
