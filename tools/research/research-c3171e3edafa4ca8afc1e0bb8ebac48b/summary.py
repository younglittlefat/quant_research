"""Write the source-backed FIRE56 research report and conclusion."""
from quant_research.adapters.storage import read_json, write_json
from study import RUN, OUT, REPORT

ITEMS = [f'FIRE56-{i:02}' for i in range(1, 6)]
PARENTS = {
    'FIRE56-01': '同池纯价格动量残差十股',
    'FIRE56-02': '同池纯价格动量残差十股',
    'FIRE56-03': '同池CFO减全部购建/资产残差十股',
    'FIRE56-04': '同池应付调整CFO残差十股',
    'FIRE56-05': '同池负PB残差十股',
}


def summary():
    progress = read_json(REPORT/'receipts/task-progress-final.json')
    inventory = read_json(REPORT/'receipts/account-inventory.json')
    assert progress['ready'] and (progress['N'], progress['M'], progress['R']) == (5, 5, 5)
    assert progress['reference_matrix']['completed'] == progress['reference_matrix']['reviewed'] == 1872
    metrics = [read_json(OUT/'analysis'/item/'metrics.json') for item in ITEMS]
    rows = []
    for m in metrics:
        item = m['item_id']
        by = {r['role']: r for r in m['roles']}
        c, w, wc = (by[k] for k in ('candidate', 'candidate_withdrawal', 'candidate_withdrawal_cost'))
        cash, cash_cost = m['cash_bridges'][:2]
        q = m['comparisons']
        rows.append({
            'item_id': item, 'mechanism': m['name'],
            'classification': 'variant' if item in ITEMS[:3] else 'new',
            'candidate_annual_return': c['annual_return'],
            'candidate_volatility': c['annual_volatility'],
            'candidate_max_drawdown': c['max_drawdown'],
            'primary_control_gap': q['control']['normal']['annual_return_gap'],
            'parent_role': PARENTS[item],
            'parent_gap': q['parent']['normal']['annual_return_gap'],
            'deployed_base_gap': q['base:candidate']['normal']['annual_return_gap'],
            'withdrawal_terminal_nav_cny': w['terminal_nav_cny'],
            'withdrawal_total_wealth_cny': w['total_wealth_cny'],
            'double_cost_withdrawal_nav_cny': wc['terminal_nav_cny'],
            'double_cost_withdrawal_total_wealth_cny': wc['total_wealth_cny'],
            'actual_cash_paid_cny': cash['cash_paid_cny'],
            'dividend_tax_cny': cash['tax_paid_cny'],
            'net_paid_coverage': cash['net_paid_coverage'],
            'double_cost_net_paid_coverage': cash_cost['net_paid_coverage'],
            'reserve_breach_days': w['reserve_breaches'],
            'double_cost_reserve_breach_days': wc['reserve_breaches'],
            'forced_sales': w['forced_sales'],
            'double_cost_forced_sales': wc['forced_sales'],
            'qualification_eligible': m['qualification']['eligible'],
            'human_review': str(REPORT/'candidates'/item/'review.md'),
            'economic_review': str(OUT/'reviews'/item/'economic-review.json'),
        })
    assert not any(r['qualification_eligible'] for r in rows)
    write_json(REPORT/'candidate-summary.json', {
        'run_id': RUN, 'round_number': 56, 'N': 5, 'M': 5, 'R': 5,
        'comparison_attempts': 5, 'reference_cells_inherited': 1872,
        'reference_recomputed': 0, 'items': rows})

    lines = [
        '# FIRE56：现金信号更新、发行人现金代理与同行估值准入', '',
        f'中央任务 `{RUN}` 完成第56轮：5个不同候选、5次完整同cohort比较、5项经济复盘，N/M/R=5/5/5。长期参考1872/1872格继承并复核，旧参考重算0。正式替代和新增认证Base均0；真实每日部署Base及生产未改。', '',
        '同cohort为100万元空仓，2022-01-04—2025-12-31共969会话、17个每60会话形成日。候选均用原生订单、持仓、现金和NAV；提款及双费提款账户保留原生8%储备，普通/双费/T+2账户不启用该储备。真实Base每日carry、资产池和风险暴露不同。财报首发vintage缺证，窗口已暴露。', '',
        '本轮初始双债05方向在零账户目标检查时被发现与FIRE43-04同题：加入已付现金相对纯价格选择器未改变17期任何赢家（0/17），故弃用不计候选；该草案相对静态债券控制的目标仍17/17不同、相对固定45%/5% parent为15/17不同，不能称目标无干预。新05绝对PB≤1源池不足40，改为同行已实付PB中位数相对准入。目标探针先于正式机器冻结，最早探针和PB≤1首稿字节未保全，均如实列于[设计修订](design-revision.md)及[流程复盘](process-review.md)。正式五项在任何账户与收益前冻结，不能称目标观察前冻结。', '',
        '| 候选 | 净年化 | 波动 | 回撤幅度 | 对主控制/pp | parent及差/pp | 对真实Base/pp |',
        '|---|---:|---:|---:|---:|---|---:|',
    ]
    for m in metrics:
        item = m['item_id']
        c = next(r for r in m['roles'] if r['role'] == 'candidate')
        q = m['comparisons']
        lines.append(f"| [{item} {m['name']}](candidates/{item}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*q['control']['normal']['annual_return_gap']:+.3f} | {PARENTS[item]} {100*q['parent']['normal']['annual_return_gap']:+.3f} | {100*q['base:candidate']['normal']['annual_return_gap']:+.3f} |")
    b = next(r for r in metrics[0]['roles'] if r['role'] == 'base:candidate')
    lines += ['', f"真实每日Base普通净年化{b['annual_return']:.3%}、波动{b['annual_volatility']:.3%}、回撤幅度{-b['max_drawdown']:.3%}。主控制检验本轮机制；parent为同cohort诊断，不代替部署Base。01相对控制只改1/17形成日，02改11/17，03—05各17/17；目标差不等于实际成交或功效。02相对控制年度年化差集中在2023的+5.0561pp，2022/2024/2025分别-1.1026/-0.0266/-0.4195pp，不能用全段均值证明稳定性。05筛池同时改变残差重估和行业可选池，描述性收益不能全归同行低PB。", '',
        '| 候选 | 对主控制：普通/pp | 双费/pp | T+2/pp | 提款/pp | 提款双费/pp |',
        '|---|---:|---:|---:|---:|---:|']
    for m in metrics:
        q = m['comparisons']['control']
        lines.append('| ' + m['item_id'] + ' | ' + ' | '.join(f"{100*q[k]['annual_return_gap']:+.3f}" for k in ('normal', '_cost', '_delay', '_withdrawal', '_withdrawal_cost')) + ' |')
    lines += ['', '| 候选 | 提款末NAV/元 | NAV+已付提款财富/元 | 双费提款末NAV/财富/元 | 实付现金/元 | 净实付覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |',
              '|---|---:|---:|---:|---:|---:|---:|---:|']
    for m in metrics:
        by = {r['role']: r for r in m['roles']}
        w, wc = by['candidate_withdrawal'], by['candidate_withdrawal_cost']
        cash, cash_cost = m['cash_bridges'][:2]
        lines.append(f"| {m['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {wc['terminal_nav_cny']:,.2f} / {wc['total_wealth_cny']:,.2f} | {cash['cash_paid_cny']:,.2f} | {cash['net_paid_coverage']:.2%} / {cash_cost['net_paid_coverage']:.2%} | {w['reserve_breaches']}/{wc['reserve_breaches']} | {w['forced_sales']}/{wc['forced_sales']} |")
    lines += ['',
        '财富为末NAV加已付提款。净实付覆盖=(已实际到账现金−已发生股息税)/已付提款，不包括应收或卖出本金；费税已入NAV。各项现金桥、风险集中、坏年度与原资格函数见逐项复盘。独立功效评价器未运行；17个形成目标差不等于17次独立发布、真实成交或统计功效。', '',
        f"{inventory['role_paths']}角色路径、{inventory['unique_account_identities']}唯一账户身份和{inventory['physical_manifests']}物理manifest已原账回读；80个非Base角色的债券载体及原生股票参与检查通过。账户缓存checkpoint只证明身份回读，不声称计算节省。", '',
        '02原复盘中的“付款事件9580个”术语已用[关联计量补注](candidates/FIRE56-02/measurement-note.md)澄清：它是形成间隔内正付款证券去重数的区间求和，不是付款事件笔数、可执行挑战者数或独立发布。双费提款强卖不可用普通提款概括，02为0/2、03为0/3、04为1/1、05为0/1。', '',
        '[冻结计划](plan.md)、[逐项复盘](candidates/)、[机器摘要](candidate-summary.json)、[中央进度](receipts/task-progress-final.json)、[流程复盘](process-review.md)及[归档回执](receipts/archive.json)可核。下一获授权FIRE研究须新建task57。']
    (REPORT/'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')

    process = [
        '# FIRE56 执行与机制复盘', '',
        '前驱FIRE55已完成。中央新task56读取前驱五项逐项经济复盘、04公式勘误及必要NAS机制卡，按主题精确检索并核来源。财报为历史当前修订数据，无首发PIT认证。来源探针覆盖17形成日30,931行；现金实付、120—20会话价格、双年财报及PB形成日估值均核实际回看/缺值/时点。未来动作表无公告日，因此只用pay_date严格早于形成日的已发生付款；原探针把未来付款误名为“known”的旧字节保留并有勘误。', '',
        '五项机制分别是独立现金/动量袖共同资本、真实新付款挑战门、年度CFO扣全部购建与历史付款代理后正余量准入、双年营运资本账面释放代理，以及同行相对低PB与历史实付联合准入。主控制与parent在相同cohort、50%股票/35%+15%两债预算、五种原生情景比较；真实部署Base每日carry另列。01目标对控制仅1/17，02为11/17，03—05为17/17；这不是实际成交、发布事件或独立功效。20个非Base角色目标预检和实施v2均通过，财报最长年龄549天，代表账户七步归档回读通过。先完成01完整比较并立即中央经济复盘，再依次02—05。', '',
        '旧05双债含已付相对carry草案与FIRE43-04高度重合；加入已付现金相对纯价格选择器未改变17期任何赢家（0/17），但该草案相对静态控制目标17/17不同、相对固定45%/5% parent为15/17不同，零账户弃用。第一次未冻目标探针被第二次覆盖，原字节及SHA未知；最后旧探针与其计划/代码保全的manifest SHA见设计修订。PB≤1的新05首稿只有19个首日合法已实付源行，不达原生40行，零账户失败；这份首稿代码/计划也未另存原字节。随后改为同日同业已实付股票PB中位数准入，17形成日最少124源行，候选对控制17次目标有差。旧目标观察均早于正式designs.json冻结，违反先冻设计后看目标顺序；正式五项仍在任何账户/收益前冻结。不能称严格目标前冻结或零错误。', '',
        '01只一次共同目标资本且行业上限分袖，差异不能当稳定alpha。02付款门在旺季很宽，形成间隔去重证券数之和9580不是付款事件/合法候选/独立发布；其年度相对收益主要由2023驱动，[原复盘计量补注](candidates/FIRE56-02/measurement-note.md)保留原件并澄清。03全购建不等于维护资本，形成股数折算的历史付款代理与年度CFO期间不一致。04营运资本账面下降不能推作真实回款。05筛池重估残差及行业组成，parent用负PB残差而非原始PB最低；同行相对便宜不等于低于账面权益。03冻结可行性卡及原campaign交付分类为variant；经济复盘交付因脚本条件误写成new，旧中央行保留，本轮按原比较分类和历史性质记为灵活variant，不重复计候选或篡改原件。', '',
        f"五次完整比较、{inventory['role_paths']}角色路径、80个非Base角色原生载体/订单参与检查通过。每项均有普通、双费、T+2和两提款情景，实际提款覆盖、现金桥、储备不足及强卖逐项可核。原资格函数均失败，独立功效未执行；旧窗与首发PIT缺证不能产生新认证。1872参考继承并逐格复核，旧参考重算0。真实生产、本金、部署Base和长期科学门未改。"]
    (REPORT/'process-review.md').write_text('\n'.join(process) + '\n', encoding='utf-8')
    conclusion = ('FIRE56 completed five distinct same-cohort native comparisons and five economic reviews: independent paid-income/price-sleeve capital overlap, actual new-payment challenger gate, CFO less all long-term-asset purchases and past-payment proxy eligibility, two-year balance-sheet working-capital-release proxy, and same-industry relative low-PB plus actually-paid-cash eligibility. The old dual-government paid-carry draft and absolute PB<=1 first draft were abandoned before accounts. Target probes preceded formal design freeze, with earliest probe and absolute-PB draft bytes unavailable; formal five designs were frozen before any account returns. The linked original/process record retains these limits. All five fail original qualification including first-publication PIT and independent future confirmation; the fifth is only an exposed-window descriptive lead over two single-signal controls. No replacement or new certified Base; deployed Base and production unchanged. Next authorized FIRE round requires new task57.')
    write_json(REPORT/'conclusion.json', {'conclusion': conclusion})
    print('FIRE56 summary and conclusion written', flush=True)


if __name__ == '__main__':
    summary()
