"""Write a compact source-backed FIRE55 research report and conclusion."""
from quant_research.adapters.storage import read_json, write_json
from study import RUN, OUT, REPORT

ITEMS = [f'FIRE55-{i:02}' for i in range(1, 6)]
PARENTS = {
    'FIRE55-01': '同池纯价格动量十股',
    'FIRE55-02': 'FIRE54-02额外现金预算',
    'FIRE55-03': '同池FCF/资产',
    'FIRE55-04': '同名单固定25%股票',
    'FIRE55-05': '同名单固定45%/5%国债',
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
            'economic_review': str(OUT/'reviews'/item/(
                'economic-review-corrected.json' if item == 'FIRE55-04' else 'economic-review.json')),
        })
    assert not any(r['qualification_eligible'] for r in rows)
    write_json(REPORT/'candidate-summary.json', {
        'run_id': RUN, 'round_number': 55, 'N': 5, 'M': 5, 'R': 5,
        'comparison_attempts': 5, 'reference_cells_inherited': 1872,
        'reference_recomputed': 0, 'items': rows})

    lines = [
        '# FIRE55：收入与价格分工、提款风险预算及国债分担', '',
        f'中央任务 `{RUN}` 完成第55轮：5个不同候选、5次完整同cohort比较、5项经济复盘，N/M/R=5/5/5。长期参考1872/1872格继承并复核，旧参考重算0。正式替代和新增认证Base均0；真实每日部署Base及生产未改。', '',
        '同cohort为100万元空仓，2022-01-04—2025-12-31共969会话、17个每60会话形成日。候选均用原生订单、持仓、现金和NAV；提款及双费提款账户保留原生8%储备，普通/双费/T+2账户不启用该储备。真实Base每日carry、资产池和风险暴露不同。财报首发vintage缺证，窗口已暴露。', '',
        '04原机器设计英文公式误写`25%+50%*b`，收益前中文冻结计划和实际执行代码均是`25%+35%*b`。旧机器设计及首份复盘保留，已登记[关联更正](candidates/FIRE55-04/review-errata.md)；目标及账户不重算，不能称冻结文字全一致或零错误。', '',
        '| 候选 | 净年化 | 波动 | 回撤幅度 | 对主控制/pp | parent及差/pp | 对真实Base/pp |',
        '|---|---:|---:|---:|---:|---|---:|',
    ]
    for m in metrics:
        item = m['item_id']
        c = next(r for r in m['roles'] if r['role'] == 'candidate')
        q = m['comparisons']
        lines.append(f"| [{item} {m['name']}](candidates/{item}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*q['control']['normal']['annual_return_gap']:+.3f} | {PARENTS[item]} {100*q['parent']['normal']['annual_return_gap']:+.3f} | {100*q['base:candidate']['normal']['annual_return_gap']:+.3f} |")
    b = next(r for r in metrics[0]['roles'] if r['role'] == 'base:candidate')
    lines += ['', f"真实每日Base普通净年化{b['annual_return']:.3%}、波动{b['annual_volatility']:.3%}、回撤幅度{-b['max_drawdown']:.3%}。主控制检验本轮机制；parent为同cohort强比较，不代替部署Base。02/04降低平均实际股票风险暴露，05平均511010份额低于固定控制；现有收益和储备变化不能单独归因于状态预测。", '',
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
        '[冻结计划](plan.md)、[逐项复盘](candidates/)、[机器摘要](candidate-summary.json)、[中央进度](receipts/task-progress-final.json)、[流程复盘](process-review.md)及[归档回执](receipts/archive.json)可核。下一获授权FIRE研究须新建task56。']
    (REPORT/'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')

    process = [
        '# FIRE55 执行与机制复盘', '',
        '前驱FIRE54已完成。先从中央领取新任务、精确检索并按SHA核原文；核财报、历史实付现金、价格和国债原生分配时钟，收益前冻结五项行动和控制。财报为历史修订数据，无首发PIT认证。', '',
        '来源探针覆盖17形成日、30,931源行；两只国债各有形成日及此前60会话的真实原价、原生actions各2笔。五题候选与主控制、parent形成目标均17/17有差；实施预检均通过。代表七步验证后先完成01的完整比较及经济复盘，再依次完成其他四项。', '',
        '五项研究分别检验现金收入/价格双袖、负债覆盖股票风险预算、非金融经营现金骤降筛除、限定池动量广度风险预算、双国债原始价格波动反比分担。01的组合构造差含行业/股票替换；03的筛除后重新估残差，不能把收益差纯归筛除阈值；02/04平均股票仓位不同于主控制；05平均511010份额低于固定控制且价格波动不是含分配总回报风险。', '',
        '04原机器设计英文公式误写25%+50%*b，并进入首份逐项复盘；收益前中文计划、执行代码及17个实际目标均是25%+35%*b。保留原件，关联更正及第二次中央经济复盘已登记；真实账户、资格和收益未重跑。此为文字错误，不称零错误或冻结文字全一致。', '',
        f"五次完整比较、{inventory['role_paths']}角色路径、80个非Base角色原生载体/订单参与检查通过。各项均有普通、双费、T+2和两提款情景。原资格函数逐项结果如实登记，独立功效未执行；旧窗与首发PIT缺证不能产生新认证。1872参考继承并逐格复核，旧参考重算0。真实生产、本金、部署Base和长期科学门未改。"]
    (REPORT/'process-review.md').write_text('\n'.join(process) + '\n', encoding='utf-8')
    conclusion = ('FIRE55 completed five distinct same-cohort native comparisons and five economic reviews: separate paid-income and price sleeves, known-liability stock risk budget, nonfinancial CFO-decline screen with reranking, limited-pool price-momentum breadth budget, and price-volatility allocation between two government ETFs. Original frozen machine design text for breadth incorrectly stated 25%+50%*b; the pre-return Chinese plan, target code and all real accounts used 25%+35%*b. Original text was preserved and a linked corrected economic review registered without replay. Exposure and static-weight differences limit state-rule attribution. All five fail original qualification, including missing first-publication PIT and independent future confirmation. No replacement or new certified Base; deployed Base and production unchanged. Next authorized FIRE round requires new task56.')
    write_json(REPORT/'conclusion.json', {'conclusion': conclusion})
    print('FIRE55 summary and conclusion written', flush=True)


if __name__ == '__main__':
    summary()
