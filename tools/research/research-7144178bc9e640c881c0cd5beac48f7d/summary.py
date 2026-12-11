"""Generate the human FIRE51 closeout from audited native books and reviews."""
from quant_research.adapters.storage import read_json, write_json
from study import RUN, OUT, REPORT, MODELS

ITEMS=[f'FIRE51-{i:02}' for i in range(1,6)]

def summary():
    p=read_json(REPORT/'receipts/task-progress-final.json')
    inv=read_json(REPORT/'receipts/account-inventory.json')
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    assert p['reference_matrix']['completed']==p['reference_matrix']['reviewed']==1872
    vals=[read_json(OUT/'analysis'/i/'metrics.json') for i in ITEMS]
    rows=[]
    for m in vals:
        item=m['item_id'];by={r['role']:r for r in m['roles']};c=by['candidate'];q=m['comparisons'];w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];cash=m['cash_bridges'][0]
        rows.append({'item_id':item,'name':m['name'],'candidate_normal_annual_return':c['annual_return'],
           'candidate_normal_annual_volatility':c['annual_volatility'],'candidate_normal_max_drawdown':c['max_drawdown'],
           'normal_gap_vs_same_budget_control':q['control']['normal']['annual_return_gap'],
           'normal_gap_vs_matched_peer':q['parent']['normal']['annual_return_gap'],
           'normal_gap_vs_deployed_base':q['base:candidate']['normal']['annual_return_gap'],
           'withdrawal_terminal_nav_cny':w['terminal_nav_cny'],'withdrawal_total_wealth_cny':w['total_wealth_cny'],
           'double_cost_withdrawal_total_wealth_cny':wc['total_wealth_cny'],
           'actual_paid_cash_cny':cash['cash_paid_cny'],'dividend_tax_paid_cny':cash['tax_paid_cny'],
           'net_paid_coverage':cash['net_paid_coverage'],'reserve_breach_days':w['reserve_breaches'],
           'forced_sales':w['forced_sales'],'double_cost_forced_sales':wc['forced_sales'],
           'qualification_eligible':m['qualification']['eligible'],
           'metrics_summary_ref':str(REPORT/'candidates'/item/'metrics-summary.json'),
           'economic_review_ref':str(OUT/'reviews'/item/'economic-review.json')})
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':51,'N':5,'M':5,'R':5,
       'comparison_attempts':5,'reference_cells_inherited':1872,'reference_recomputed':0,
       'matched_parent_role':'same-pool same-industry size/ADV/beta peer; not historical parent',
       'items':rows})
    lines=['# FIRE51：到账间隔与可支配现金来源','',
      f'中央任务 `{RUN}`，研究第51轮，前驱FIRE50 completed。五项不同候选、五次完整同cohort比较、五项已回测候选全部经济复盘，N/M/R=5/5/5。各21个原生角色，长期参考1872格继承、旧参考重算0。正式替代和新认证Base均0；生产保持。','',
      '100万元空仓，2022-01-04—2025-12-31、969会话、17个60会话形成点。候选/控制均为50%股票、35% 511010、15% 511260的同预算，真实每日Base继续原银行/黄金/现金路径。原T+1、10bps最低5元、整手、1% ADV、双费/T+2/8万元储备和逐年增长提款不变。该历史窗口已暴露，非新样本外。','',
      '`control` 为逐项写明的同池同预算简单机制对照；`parent` 为正向篮子逐只替换的同业规模/ADV/beta匹配近邻，均不冒充历史同名父；`reverse` 为反向。比旧75%股票账户风险低可能来自公共预算变化，不能计作任何单项信号增量。Base资产池/配置不同，对Base净差不是纯选股效应。','',
      '| 候选 | 净年化 | 波动 | 回撤幅度 | 对同预算控制/pp | 对匹配近邻/pp | 对真实Base/pp |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for m in vals:
        item=m['item_id'];c=next(r for r in m['roles'] if r['role']=='candidate');q=m['comparisons']
        lines.append(f"| [{item} {m['name']}](candidates/{item}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*q['control']['normal']['annual_return_gap']:+.3f} | {100*q['parent']['normal']['annual_return_gap']:+.3f} | {100*q['base:candidate']['normal']['annual_return_gap']:+.3f} |")
    base=next(r for r in vals[0]['roles'] if r['role']=='base:candidate')
    lines+=['',f"真实每日Base普通净年化{base['annual_return']:.3%}、波动{base['annual_volatility']:.3%}、回撤幅度{-base['max_drawdown']:.3%}。五候选无一通过原科学和提款感知替代门；详细真值见各项经济复盘。FIRE51-04首次复盘的静态控制漏写负号，当前有效解释见[关联方向澄清](candidates/FIRE51-04/review-direction-corrected.md)；公式和账户没有变化。",'',
      '| 候选 | 同预算控制：普通/pp | 双费/pp | T+2/pp | 提款/pp | 提款双费/pp |','|---|---:|---:|---:|---:|---:|']
    for m in vals:
        q=m['comparisons']['control']
        lines.append('| '+m['item_id']+' | '+' | '.join(f"{100*q[k]['annual_return_gap']:+.3f}" for k in ('normal','_cost','_delay','_withdrawal','_withdrawal_cost'))+' |')
    lines+=['','| 候选 | 提款末NAV/元 | 含已付提款财富/元 | 双费提款财富/元 | 实付现金/元 | 已发生税/元 | 净实付覆盖 | 储备不足日 | 强卖/双费强卖 |',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m in vals:
        by={r['role']:r for r in m['roles']};w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];cash=m['cash_bridges'][0]
        lines.append(f"| {m['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {wc['total_wealth_cny']:,.2f} | {cash['cash_paid_cny']:,.2f} | {cash['tax_paid_cny']:,.2f} | {cash['net_paid_coverage']:.2%} | {w['reserve_breaches']} | {w['forced_sales']}/{wc['forced_sales']} |")
    lines+=['','各项实际提款164,864.32元；含提款财富为末NAV+已付提款，净实付覆盖为(到账现金−已发生股息税)/已付提款。交易费和税已在NAV内，不重复扣；应收与卖出本金不算分红。四年足额提款不能证明终身可持续。','']
    for m in vals:
        note=read_json(REPORT/'candidates'/m['item_id']/'judgment.json')
        lines.append(f"- **{m['item_id']}**：{note['decision']}")
    lines+=['','五项的独立功效评价器未运行；当前修订财报首发PIT、2019完整同窗口、未来确认与原风险/切换/提款压力门仍有缺口。目标形成17次不等于17次实际成交、独立发布或功效，资格以原评价器及各账户真值为准。','',
      f"105角色路径、{inv['unique_account_identities']}唯一账户身份、{inv['physical_manifests']}物理manifest；声明new/reused={inv['role_declared_new']}/{inv['role_declared_reused']}，实际account_result事件new/reused={inv['actual_new_events']}/{inv['actual_reused_events']}。80个非Base角色的冻结目标与实际必要载体参与、股票成交和轮动均核验通过。",'',
      '[收益前计划](plan.md)、[原字节补充澄清](plan-clarification.md)、[角色参与](receipts/all-role-participation-summary.json)、[账户清单](receipts/account-inventory.json)、[候选摘要](candidate-summary.json)、[中央进度](receipts/task-progress-final.json)、[流程复盘](process-review.md)可核。下一授权轮需新建task52并读取FIRE51原件；不可把本窗参数变化或等待当独立确认。','',
      '完整NAS归档、异目录SHA和原账回读、最终时钟以及无lease/pending见[归档回执](receipts/archive.json)。']
    path=REPORT/'README.md';assert not path.exists();path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    process=['# FIRE51 执行与机制复盘','',
       '先取中央第51轮和原合同/1872参考，精确检索并按NAS SHA核对FIRE50更正原文；从实际来源探针确认财报与支付日，再冻结五项公式、同预算控制、时间/缺值/单位/角色及停止规则。来源探针生成旧49-02股票篮子只为价格来源覆盖，不读取本轮候选收益。','',
       '冻结之后按实际代码完成全部目标、170股票目标逐角色的财报年龄与旧报可见检查、必要国债参与声明、代表七步和原生账户。首项完成时先做六项经济复盘和中央交付，task-progress为1/1/1，才开始剩余四项。其余各自写基于真实账的判断，不复制上一候选原因。','',
       '01计划关于三个完整年度的文字另附收益前澄清：实际是连续三年窗口含两端点的最大无款间隔，允许跨周年，并非三个独立逐年稳定性分数。原冻结字节和补充文件均保留；后续账户按原公式，不因收益更改。04首次复盘的静态营运占用控制遗漏负号；原文/原登记保留，随后追加方向澄清及关联六项经济解释，只更正文字，不重算账户。','',
       f"最终五次比较、105角色路径、{inv['unique_account_identities']}唯一账户身份、{inv['physical_manifests']}物理manifest；checkpoint是身份核验，不把验证复读冒充计算节省。1872参考继承、未重算。相关失败/限制及修复证据保留；生产无变更。"]
    (REPORT/'process-review.md').write_text('\n'.join(process)+'\n',encoding='utf-8')
    write_json(REPORT/'conclusion.json',{'conclusion':'FIRE51 completed five different native same-cohort comparisons, all five economic reviews and inherited 1872 reference. The cash-payment gap, liability-amount decomposition, cash-accrual divergence, working-capital change and two-year reinvestment headroom are descriptive exposed-window results under a common 50/50 allocation. None passes original scientific and withdrawal-aware deployed Base replacement gates. Retain deployed daily Base; no production change. Next authorized FIRE research starts new task52 and reads these originals.'})
    print('FIRE51 readable summary, process review and conclusion written',flush=True)

if __name__=='__main__': summary()
