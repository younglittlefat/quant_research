"""Readable FIRE50 closeout from verified native account summaries."""
from quant_research.adapters.storage import read_json, write_json
from study_v2 import RUN, REPORT

ITEMS=[f'FIRE50-{i:02}' for i in range(1,6)]

def summary():
    p=read_json(REPORT/'receipts/task-progress-final.json')
    inv=read_json(REPORT/'receipts/account-inventory.json')
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    assert p['reference_matrix']['completed']==p['reference_matrix']['reviewed']==1872
    vals=[read_json(REPORT/'candidates'/i/'metrics.json') for i in ITEMS]
    labels={'FIRE50-01':'49-02原名单父','FIRE50-02':'49-04原名单父',
            'FIRE50-03':'同池匹配近邻','FIRE50-04':'同池匹配近邻','FIRE50-05':'同池匹配近邻'}
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'N':5,'M':5,'R':5,'comparison_attempts':5,
      'reference_cells_inherited':1872,'reference_recomputed':0,
      'items':[{'item_id':m['item_id'],'name':m['name'],'role_parent_meaning':labels[m['item_id']],
                'metrics_ref':str(REPORT/'candidates'/m['item_id']/'metrics.json'),
                'current_review':str(REPORT/'candidates'/m['item_id']/('review-role-corrected.md' if m['item_id'] in ITEMS[2:] else 'review.md'))} for m in vals]})
    lines=['# FIRE50：风险权重、实付季度与财务跨年变化','',
      f'中央任务 `{RUN}`，第50轮，前驱FIRE49已结案。5个不同候选、5次完整同cohort比较、5次已登记经济复盘，N/M/R=5/5/5；每项21个原生角色，长期参考1872格继承、旧参考重算0。正式替代0、新认证Base 0，生产不变。','',
      '100万元空仓，2022-01-04—2025-12-31、969会话、17个60会话形成点。T+1、10bps最低5元、整手、1% ADV、双费/T+2/8万元储备/首年4万元逐年增2%提款沿原合同。旧窗口已暴露，不是新样本外。','',
      '01、02的 `parent` 是历史同名原名单父；03—05的 `parent` 是由正向候选逐只替换得到的同池同业、规模/ADV/beta匹配近邻，不是历史策略。源码 `direction=0` 执行匹配，`direction=-1` 才是反向角色。03—05首次复盘曾误释角色；原文和原登记保留，当前有效解释及新登记见各“更正复盘”。所有账户与数值未改。','',
      '| 候选 | 净年化 | 波动 | 回撤幅度 | 对控制/pp | 对参照/pp | 对真实Base/pp |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for m in vals:
        i=m['item_id'];by={r['role']:r for r in m['roles']};c=by['candidate'];cp=m['comparisons']
        page='review-role-corrected.md' if i in ITEMS[2:] else 'review.md'
        lines.append(f"| [{i} {m['name']}](candidates/{i}/{page}) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*cp['control']['normal']['annual_return_gap']:+.3f} | {100*cp['parent']['normal']['annual_return_gap']:+.3f} | {100*cp['base:candidate']['normal']['annual_return_gap']:+.3f} |")
    lines+=['','真实每日Base普通年化16.643%、波动6.953%、回撤幅度4.632%。五候选均落后且风险更高；Base持有较低股票权重及黄金/现金，差额不能归作纯选股效应。','','| 候选 | 控制：普通/pp | 双费/pp | T+2/pp | 提款/pp | 提款双费/pp | 参照：普通/pp |','|---|---:|---:|---:|---:|---:|---:|']
    for m in vals:
        q=m['comparisons']['control'];a=m['comparisons']['parent']
        lines.append('| '+m['item_id']+' | '+' | '.join(f"{100*q[k]['annual_return_gap']:+.3f}" for k in ('normal','_cost','_delay','_withdrawal','_withdrawal_cost'))+f" | {100*a['normal']['annual_return_gap']:+.3f} |")
    lines+=['','| 候选 | 提款末NAV/元 | 含提款财富/元 | 实付现金/元 | 已发生税/元 | 净实付覆盖 | 储备不足日 | 强卖/次 | 双费强卖/次 |','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m in vals:
        by={r['role']:r for r in m['roles']};w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];cash=m['cash_bridges'][0]
        lines.append(f"| {m['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {cash['cash_paid_cny']:,.2f} | {cash['tax_paid_cny']:,.2f} | {cash['net_paid_coverage']:.2%} | {w['reserve_breaches']} | {w['forced_sales']} | {wc['forced_sales']} |")
    lines+=['','各候选实付提款164,864.32元。含提款财富=NAV+实付提款；净实付覆盖=(真实到账分配−已发生股息税)/实付提款，不含出售本金或未到账应收。交易费和税已进入NAV。四年提款足额不证明可永续。','',
      '01对49-02同名父的正差为+2.635pp，但对对角权重控制-0.797pp；普通提款强卖0次，双费1次，净实付覆盖38.27%。02行业HHI下降而单股集中度上升；对同名父-4.041pp，不能只凭对弱近邻+5.022pp晋级。03历史实付季度覆盖对同池年度参与+14.912pp、匹配近邻+6.919pp；实付未覆盖每个季度，净提款覆盖36.91%，只作描述性线索。04检验相邻两财政年CFO/资产的较低值：对单年控制+1.851pp、对匹配近邻-2.776pp，双费提款财富低于本金；仅关闭这一精确定义。05低负债方向普通对控制+0.244pp，双费/提款转负，反向控制资格失败，提款财富低于本金。','',
      '03—05没有本轮历史“直接父”比较。必要控制、匹配近邻、反向角色和真实Base各自回答不同问题；不得把目标变化次数或账户片段当独立首发、成交干预或功效。五项均失败独立样本、PIT、风险暴露、切换和提款压力门，05另失败负控制。没有运行独立功效评价器；历史领先与正式替代资格分列。','',
      f"105角色路径、{inv['unique_account_identities']}唯一账户身份、{inv['physical_manifests']}物理manifest；声明new/reused={inv['role_declared_new']}/{inv['role_declared_reused']}，真实account_result事件new/reused={inv['actual_new_events']}/{inv['actual_reused_events']}。80个非Base原生角色参与和冻结实施日历均通过。checkpoint、代表七步与真实账户结果分开计，不将复核当成计算节省。",'',
      '[收益前计划](plan.md)、[实施共用fallback更正](implementation-correction.md)、[角色参与](receipts/all-role-participation-summary.json)、[账户清单](receipts/account-inventory.json)、[候选索引](candidate-summary.json)、[中央进度](receipts/task-progress-final.json)、[执行流程复盘](process-review.md)可核。03—05当前有效复盘内链原错误原件。新一轮须新task51并先读本轮结果；不在同一旧窗调参或把等待称确认。','',
      'NAS原件归档、异目录原生回读、最终时钟及无lease/pending见[归档回执](receipts/archive.json)。']
    path=REPORT/'README.md';assert not path.exists();path.write_text('\n'.join(lines)+'\n',encoding='utf8')
    process=['# FIRE50执行流程复盘','','本轮复用1872格长期参考且未重算；先精确检索FIRE49及相关旧原件、冻结五机制/同cohort/控制和停止规则，再运行源探针、目标实施检查、代表七步及五项完整原生比较。首项结束立即登记经济复盘，其余四项全部计算后逐项登记。中央最终N/M/R=5/5/5。','',
       '冻结后发现候选与近邻在不可优化日分别回退，会改变隔离问题。原脚本/设计保持，关联更正为共享回退，在收益观察前再次冻结；原PSD风险检查通过，实际优化未触发PSD投影或回退。所有五项形成日目标/实施核对通过，80个非Base角色实际账簿参与通过。','',
       '复盘撰写阶段将03—05 `parent` 模板误写作历史策略。源码核对表明它是direction=0的同池同业规模/ADV/beta匹配近邻；旧复盘及其登记保留，新增有效六字段复盘并关联原comparison，账户、净值、数值与资格不变。下一轮应在模板生成时显式带每个候选的角色语义，避免以统一 `parent` 名称推断经济含义。','',
       f"原生105角色路径、{inv['unique_account_identities']}唯一身份、{inv['physical_manifests']}实际manifest；新/复用统计参见账户清单。参考继承节省的是旧格重算；每项成本不能仅从声明reused推断，真实event和时钟保留。没有生产变更。"]
    (REPORT/'process-review.md').write_text('\n'.join(process)+'\n',encoding='utf8')
    write_json(REPORT/'conclusion.json',{'conclusion':'FIRE50 completed five distinct native same-cohort comparisons, all five economic reviews and linked role corrections for FIRE50-03/04/05. The corrected current analyses replace only prose semantics: their parent role is a matched peer, not a historical strategy. None passes scientific and withdrawal-aware deployed Base replacement gates. Retain deployed daily Base; no production change. Next authorized FIRE research starts new task51 and reads these originals.'})
    print('FIRE50 readable summary, process review and conclusion written',flush=True)
