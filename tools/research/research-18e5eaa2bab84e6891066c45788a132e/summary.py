"""Build FIRE52 human closeout from the five native-account reviews."""
from quant_research.adapters.storage import read_json, write_json
from study_v3 import RUN, OUT, REPORT, MODELS

ITEMS=[f'FIRE52-{i:02}' for i in range(1,6)]
PARENTS={
 'FIRE52-01':'同池匹配近邻','FIRE52-02':'同股固定75%股票',
 'FIRE52-03':'同池365日实付/价','FIRE52-04':'同股固定45%/5%两债',
 'FIRE52-05':'同池匹配近邻',
}

def summary():
    progress=read_json(REPORT/'receipts/task-progress-final.json')
    inv=read_json(REPORT/'receipts/account-inventory.json')
    assert progress['ready'] and (progress['N'],progress['M'],progress['R'])==(5,5,5)
    assert progress['reference_matrix']['completed']==progress['reference_matrix']['reviewed']==1872
    vals=[read_json(OUT/'analysis'/item/'metrics.json') for item in ITEMS]
    rows=[]
    for m in vals:
        item=m['item_id'];by={r['role']:r for r in m['roles']};c=by['candidate'];w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];cash=m['cash_bridges'][0];q=m['comparisons']
        rows.append({'item_id':item,'mechanism':m['name'],'classification':'variant' if item<'FIRE52-04' else 'new',
          'candidate_annual_return':c['annual_return'],'candidate_volatility':c['annual_volatility'],
          'candidate_max_drawdown':c['max_drawdown'],'primary_control_gap':q['control']['normal']['annual_return_gap'],
          'parent_role':PARENTS[item],'parent_gap':q['parent']['normal']['annual_return_gap'],
          'deployed_base_gap':q['base:candidate']['normal']['annual_return_gap'],
          'withdrawal_terminal_nav_cny':w['terminal_nav_cny'],'withdrawal_total_wealth_cny':w['total_wealth_cny'],
          'double_cost_withdrawal_total_wealth_cny':wc['total_wealth_cny'],
          'actual_cash_paid_cny':cash['cash_paid_cny'],'dividend_tax_cny':cash['tax_paid_cny'],
          'net_paid_coverage':cash['net_paid_coverage'],'reserve_breach_days':w['reserve_breaches'],
          'forced_sales':w['forced_sales'],'double_cost_forced_sales':wc['forced_sales'],
          'qualification_eligible':m['qualification']['eligible'],
          'human_review':str(REPORT/'candidates'/item/'review.md'),
          'economic_review':str(OUT/'reviews'/item/'economic-review.json')})
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':52,'N':5,'M':5,'R':5,
       'comparison_attempts':5,'reference_cells_inherited':1872,'reference_recomputed':0,'items':rows})

    lines=['# FIRE52：到账、价格与股债资金来源','',
      f'中央任务 `{RUN}` 已完成第52轮：5个不同候选、5次完整同cohort比较及5项经济复盘，N/M/R=5/5/5。长期参考1872/1872格从前轮继承，旧参考重算0。正式替代和新认证Base均0；真实每日部署Base与生产配置未改。','',
      '同cohort为100万元空仓，2022-01-04—2025-12-31共969会话、17个60会话形成日。候选使用原真实订单/持仓/现金/NAV引擎及T+1、整手、1% ADV、原费税、8%提款储备；双费、T+2和提款账户完整比较。Base维持银行、黄金、国债、现金的每日carry，因此相对Base的收益差混有资产池与配置。全部窗口历史已暴露，财报首发版本PIT尚缺。','',
      '五项的 `control` 是各机制收益前登记的必要控制；`parent` 角色随机制分别为匹配近邻、固定75%股票、365日实付/价、固定45%/5%债券、匹配近邻。它不是自动表示历史同名父策略。各项的 `reverse` 是反向规则；对照、历史直接父、资格与复盘见逐项报告。','',
      '| 候选 | 净年化 | 波动 | 回撤幅度 | 对必要控制/pp | parent角色及差/pp | 对真实Base/pp |',
      '|---|---:|---:|---:|---:|---|---:|']
    for m in vals:
        item=m['item_id'];c=next(r for r in m['roles'] if r['role']=='candidate');q=m['comparisons']
        lines.append(f"| [{item} {m['name']}](candidates/{item}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*q['control']['normal']['annual_return_gap']:+.3f} | {PARENTS[item]} {100*q['parent']['normal']['annual_return_gap']:+.3f} | {100*q['base:candidate']['normal']['annual_return_gap']:+.3f} |")
    base=next(r for r in vals[0]['roles'] if r['role']=='base:candidate')
    lines+=['',f"真实每日Base普通净年化{base['annual_return']:.3%}、波动{base['annual_volatility']:.3%}、回撤幅度{-base['max_drawdown']:.3%}。01联合已付增长相对现金差必要控制收益为负；02相同股票动态总预算虽+0.551pp，12期有效输入中仅9次不同于固定50%，且弱于固定75%及Base；03三年实付/价低于同池三年金额控制；04主要是16期固定45%/5%债配，仅一次反转，较固定35%/15%略弱；05负债扩张扣减优于同池CFO/资产，但2022贡献集中且远弱于Base。任何一项均未通过原科学和提款感知替代门。",'',
      '| 候选 | 对必要控制：普通/pp | 双费/pp | T+2/pp | 提款/pp | 提款双费/pp |',
      '|---|---:|---:|---:|---:|---:|']
    for m in vals:
        q=m['comparisons']['control'];lines.append('| '+m['item_id']+' | '+' | '.join(f"{100*q[k]['annual_return_gap']:+.3f}" for k in ('normal','_cost','_delay','_withdrawal','_withdrawal_cost'))+' |')
    lines+=['','| 候选 | 提款末NAV/元 | 含已付提款财富/元 | 双费提款财富/元 | 实付现金/元 | 已发生税/元 | 净实付覆盖 | 储备不足日 | 强卖/双费强卖 |',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m in vals:
        by={r['role']:r for r in m['roles']};w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];cash=m['cash_bridges'][0]
        lines.append(f"| {m['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {wc['total_wealth_cny']:,.2f} | {cash['cash_paid_cny']:,.2f} | {cash['tax_paid_cny']:,.2f} | {cash['net_paid_coverage']:.2%} | {w['reserve_breaches']} | {w['forced_sales']}/{wc['forced_sales']} |")
    lines+=['','各项提款总额164,864.32元；含提款财富为末NAV加已付提款。净实付覆盖=(已到账现金−已发生股息税)/已付提款，卖出本金及应收未算分红，费税已入NAV不重复扣。足额提款不证明长期可持续。','',
      '02的[预热原账核对](candidates/FIRE52-02/path-audit.md)确认首240会话候选/固定50控制NAV和目标完全相同；首规则执行2022-12-29，首NAV差翌日。03和05人读数值/单位笔误以[03关联勘误](candidates/FIRE52-03/review-errata.md)、[05关联勘误](candidates/FIRE52-05/review-errata.md)及中央新复盘为准；旧原件保留，账户不重跑。收益前两次[来源更正](pretarget-correction.md)、[起点与强参照更正](pretarget-signal-correction.md)也保留原设计和预检。','',
      f"105角色路径、{inv['unique_account_identities']}唯一账户身份、{inv['physical_manifests']}物理manifest，80个非Base角色原生持仓/订单参与核验通过。新建/复用身份及checkpoint在[账户清单](receipts/account-inventory.json)；checkpoint是身份回读，不冒称计算节省。",'',
      '独立功效评价器未运行；目标形成差、实际成交、支付时点、独立来源发布和统计功效不能互换。来源为现存修订版，不能宣布首发PIT或新样本外确认。原资格各项以逐项评价函数、账户与原始回执为准。','',
      '[收益前计划](plan.md)、[逐项经济复盘](candidates/)、[候选机器摘要](candidate-summary.json)、[中央进度](receipts/task-progress-final.json)、[执行复盘](process-review.md)可核；完整NAS归档与异目录回读见[归档回执](receipts/archive.json)。下一次获授权FIRE研究须新建task53并读取这些原件。']
    path=REPORT/'README.md';assert not path.exists();path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    process=['# FIRE52 执行与机制复盘','',
      '从已完成FIRE51与中央1872长期参考接续，按历史原文和源探针冻结五问题、同池/同股必要控制、形成日/缺值/份额单位/成本/提款规则后才触及本轮目标及账户。两个历史改进、两个独立经济行动、一个旧未合法执行机制的扩展，既有已暴露窗口不作新样本外。','',
      '第一版来源-only target预检发现02误把稀疏财报形成网格当24个五会话历史，候选17期全退固定50；原study与design保留。v2改用原生每日原价和已发生除息/送转，并纠正付款与股份两时钟、01共同池百分位。v2目标预检发现02前四期因价格缺值按原规则退50；v3将候选与反向的真实signal_start改为首非回退日2022-12-29，并在收益前用04的16/17目标状态把parent加强为同股固定45%/5%债配。所有旧冻结字节、预检和关联说明保留，五候选经济公式、cohort和门槛未随收益改变。','',
      '七步代表交付通过后先运行01完整21角色，立即写六项人读/机器经济复盘及中央task-delivery；当时task-progress为1/1/1，随后才继续另四项。所有五项有原生账户、现金桥、贡献、年度坏期、提款财富及原评价函数结论，注册为5/5/5。80个非Base实际原生角色参与核验通过。','',
      '02的前规则原账240会话完全同路径，2022-04-26两者回撤相同；控制更深最大回撤谷在2024而候选在2022。03/05登记后发现数字和每股单位表述笔误，旧报告/机器复盘保留，新关联复盘仅修解释，未重跑账户。02/03/04/05机制的诊断parent均按真实角色区别，04一次反向状态不冒称17次独立择时。','',
      f"最终五次完整比较、105角色路径、{inv['unique_account_identities']}唯一账户身份与{inv['physical_manifests']}物理manifest；旧1872参考继承、重算0。生产和长期Base未改，历史PIT/独立功效/未来确认缺口保留。"]
    (REPORT/'process-review.md').write_text('\n'.join(process)+'\n',encoding='utf-8')
    write_json(REPORT/'conclusion.json',{'conclusion':'FIRE52 completed five distinct same-cohort native comparisons and five economic reviews, with linked text corrections and 1872 inherited reference cells. The payout-growth joint floor lost to its same-pool cash-gap control; joint-loss allocation had a small exposed-window gain over fixed50 but less return than fixed75 and Base; three-year paid cash/price lost to its unpriced same-pool control; bond drawdown switched state once and did not beat the primary static control; the funding-margin proxy improved on CFO/assets but lagged deployed Base and concentrated in 2022. None passes original PIT, risk, spending-aware or independent confirmation gates. Keep deployed daily Base and production unchanged; the next authorized FIRE round starts a new task53.'})
    print('FIRE52 readable summary and conclusion written')

if __name__=='__main__':summary()
