"""Export accepted FIRE reviews and native cash-flow summaries without rerunning accounts."""
import csv
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / 'reports/fire-ten-rounds-20261006'
LANE = 'bank_fire_cashflow'
SCENARIOS = ('normal', 'cost', 'delay', 'withdrawal', 'withdrawal_cost')


def pct(value):
    return '' if value is None else 100 * value


def comparison(review, spec, candidate, control):
    keys = [key for key, roles in spec['pairs'].items() if roles == [candidate, control]]
    return review['comparisons'].get(keys[0]) if keys else None


def export():
    store, rows = CentralStore(), []
    for sequence in range(1, 11):
        folder = REPORT / 'receipts' / ('round-%02d' % sequence)
        current = read_json(folder / 'current-check.json')
        accepted = read_json(folder / (LANE + '-acceptance.json'))
        assert current['session_revision'] == accepted['session_revision'] and accepted['ready']
        body, revision = store.get('research_session', LANE + '/' + current['run_id'])
        assert revision == current['session_revision'] and body['status'] == 'completed'
        specifications = {item['comparison_id']: item for item in body['comparisons']}
        for check in current['checks']:
            review = read_json(store.resolve(check['review_ref']['sha256']))
            assert review['summary_version'] == 2 and review['complete'] == check['complete']
            assert review['missing_roles'] == check['missing_roles'] and review['errors'] == check['errors']
            spec = specifications[check['comparison_id']]
            source_path = Path(review['report_ref']['path'])
            link = Path('..') / body['run_id'] / 'candidates' / source_path.parent.name / source_path.name
            assert (REPORT / link).is_file()
            original_link = link.with_name('review.md')
            assert (REPORT / original_link).is_file()
            related_notes = [link.with_name(path.name).as_posix()
                             for path in sorted((REPORT / link).parent.glob('*.md'))
                             if path.name not in {link.name, original_link.name}]
            row = {'sequence': sequence, 'round': body['round_number'], 'run_id': body['run_id'],
                   'candidate': source_path.parent.name, 'name': spec['name'],
                   'comparison_id': check['comparison_id'], 'complete': check['complete'],
                   'missing_roles': '|'.join(check['missing_roles']), 'account_errors': len(check['errors']),
                   'initial_cash_cny': spec['initial_cash'], 'window': str(spec['window']),
                   'review': link.as_posix(), 'review_sha256': check['review_ref']['sha256'],
                   'human_review_sha256': review['report_ref']['sha256'],
                   'original_review': original_link.as_posix() if original_link != link else '',
                   'related_review_notes': '|'.join(related_notes)}
            assert spec['kind'] == 'campaign', 'Use the actual non-campaign role mapping before export.'
            for scenario in SCENARIOS:
                suffix = '' if scenario == 'normal' else '_' + scenario
                candidate_role = spec['candidate_role'] + suffix
                base = comparison(review, spec, candidate_role, 'base:' + candidate_role)
                matched = comparison(review, spec, candidate_role, 'control' + suffix)
                parent = comparison(review, spec, candidate_role, 'parent' + suffix)
                extra = comparison(review, spec, candidate_role, 'extra' + suffix)
                risk = comparison(review, spec, candidate_role, 'risk' + suffix)
                gross = comparison(review, spec, candidate_role, 'gross' + suffix)
                candidate = base['candidate'] if base else (matched['candidate'] if matched else None)
                for metric in ('annual_return', 'annual_volatility', 'max_drawdown'):
                    row[scenario + '_' + metric + '_pct'] = pct(candidate[metric]) if candidate else ''
                for label, pair in (('base', base), ('control', matched), ('parent', parent), ('extra', extra), ('risk', risk), ('gross', gross)):
                    if pair and candidate:
                        assert pair['candidate'] == candidate
                        assert pair['control']['sessions'] == candidate['sessions']
                    row[scenario + '_' + label + '_return_pct'] = pct(pair['control']['annual_return']) if pair else ''
                    row[scenario + '_delta_vs_' + label + '_pp'] = pct(pair['annual_return_gap']) if pair else ''
                    for metric in ('annual_volatility', 'max_drawdown'):
                        row[scenario + '_' + label + '_' + metric + '_pct'] = pct(pair['control'][metric]) if pair else ''
                        row[scenario + '_' + metric + '_delta_vs_' + label + '_pp'] = pct(candidate[metric] - pair['control'][metric]) if pair and candidate else ''
            for scenario in ('withdrawal', 'withdrawal_cost'):
                withdrawal = review['account_summary']['roles'].get(spec['candidate_role'] + '_' + scenario, {})
                period = withdrawal.get('periods', {}).get('full_cohort', {})
                balances = period.get('native_end_balances', {})
                flows = period.get('native_flow_totals', {})
                separate = period.get('native_separate_flows', {})
                for key in ('nav_cny', 'total_wealth_cny', 'cash_cny', 'receivable_cny'):
                    row[scenario + '_end_' + key] = balances.get(key, '')
                for key in ('withdrawal_cny', 'unmet_withdrawal_cny', 'reserve_breach', 'forced_sale_count', 'cost_cny'):
                    row[scenario + '_' + key] = flows.get(key, '')
                paid, tax, drawn = separate.get('paid_distribution_cny'), separate.get('tax_ledger.tax_cny'), flows.get('withdrawal_cny')
                row[scenario + '_paid_distribution_cny'] = '' if paid is None else paid
                row[scenario + '_paid_distribution_tax_cny'] = '' if tax is None else tax
                row[scenario + '_net_paid_distribution_coverage_pct'] = 100 * (paid - tax) / drawn if paid is not None and tax is not None and drawn else ''
                row[scenario + '_summary_missing'] = '|'.join(period.get('missing', []))
                base_role = 'base:' + spec['candidate_role'] + '_' + scenario
                base_period = review['account_summary']['roles'].get(base_role, {}).get('periods', {}).get('full_cohort', {})
                base_balances = base_period.get('native_end_balances', {})
                base_flows = base_period.get('native_flow_totals', {})
                base_separate = base_period.get('native_separate_flows', {})
                for key in ('nav_cny', 'total_wealth_cny'):
                    row[scenario + '_base_end_' + key] = base_balances.get(key, '')
                base_paid, base_tax, base_drawn = base_separate.get('paid_distribution_cny'), base_separate.get('tax_ledger.tax_cny'), base_flows.get('withdrawal_cny')
                row[scenario + '_base_net_paid_distribution_coverage_pct'] = 100 * (base_paid - base_tax) / base_drawn if base_paid is not None and base_tax is not None and base_drawn else ''
            row['decision'] = review['analysis']['decision']
            rows.append(row)
    assert rows
    with (REPORT / 'comparison-overview.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines = ['# FIRE十轮已验收比较与提款总表', '',
             '本表摘录父任务从原账重建并核验的v2经济复盘，不重算策略、不另行评分。每行是一个比较尝试；'
             '失败/关联修复单列，完整不同候选数以各轮中央N/M/R为准。普通收益、波动为年化百分数，回撤为负百分数，差值为百分点。'
             'CSV包含普通、双费、T+2、提款、提款双费五情景及Base/必要控制/parent/已执行extra、risk与gross角色的收益与风险、原文SHA；未设置相应角色时为空。'
             'parent是账户角色名，可能对应历史父策略，也可能对应匹配近邻；具体含义以链接的当前有效复盘及更正为准。', '',
             'extra、risk和gross也是账户角色名：可能是必要分量、状态、现金流或低波动控制，不能只凭角色名认定经济含义或证据强度。实际执行的五情景比较保留在CSV及逐候选复盘。', '',
             '已关联更正的行同时链接原复盘和当前复盘/更正，并列出候选目录中的补注与关联说明；原文件不覆写，更正不能与原收益、提款及限制分离阅读。', '',
             '提款财富为原账户末NAV加累计已付提款；净分配覆盖仅用实付分配减已发生股息税除以实付提款，'
             '应收和本金变现不算分红，税费不再次从NAV扣除。数据缺失保持空值；旧窗结果不等于独立确认或永续提款证明。', '',
             '表中储备不足日是原生reserve_breach：提款账户收盘现金低于max(0,80000-当日应付提款)，'
             '不能等同固定8万元观察，也不能由0日推断无强卖。'
             '正数量零估值头寸仍占持仓槽，合并退市后的记零不证明实际结算价值归零；详见逐候选原账与[各轮父复核](README.md)。', '',
             '目标权重作用于原生可投资基数：普通为前一NAV，提款为max(0,前一NAV−80000)。'
             '总权重90%时，提款名义现金余量在整手、开盘价、费用与提款等之前为10%前一NAV+72000；'
             '不能把目标余量直接称为提款账户净值的10%。原账户与冻结原件保持。', '',
             '|轮/候选|机制|普通收益/波动/回撤 %|对Base/必要控制 pp|普通提款末NAV/含提款财富 元|普通净分配覆盖 %|普通储备不足日/强卖；双费储备不足日/强卖|完整|复盘|',
             '|---|---|---:|---:|---:|---:|---:|---|---|']

    def number(value, decimals=3):
        return '缺失' if value == '' else format(value, ',.' + str(decimals) + 'f')

    for row in rows:
        risk = '/'.join(number(row['normal_' + key + '_pct']) for key in ('annual_return', 'annual_volatility', 'max_drawdown'))
        delta = '/'.join(number(row['normal_delta_vs_' + key + '_pp']) for key in ('base', 'control'))
        wealth = '/'.join(number(row['withdrawal_end_' + key], 2) for key in ('nav_cny', 'total_wealth_cny'))
        counts = '；'.join('/'.join(number(row[scenario + '_' + key], 0) for key in ('reserve_breach', 'forced_sale_count'))
                          for scenario in ('withdrawal', 'withdrawal_cost'))
        review_links = '[复盘](%s)' % row['review']
        if row['original_review']:
            review_links = '[原复盘](%s)；[当前复盘/更正](%s)' % (row['original_review'], row['review'])
        if row['related_review_notes']:
            review_links += ''.join('；[关联说明%d](%s)' % (index, path)
                                    for index, path in enumerate(row['related_review_notes'].split('|'), 1))
        lines.append('|%s/%s|%s|%s|%s|%s|%s|%s|%s|%s|' % (
            row['sequence'], row['candidate'], row['name'].replace('|', '/'), risk, delta, wealth,
            number(row['withdrawal_net_paid_distribution_coverage_pct']), counts,
            '是' if row['complete'] else '否，失败保留', review_links))
    (REPORT / 'comparison-overview.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('Exported', len(rows), 'accepted and reviewed comparison attempts.')


if __name__ == '__main__':
    export()
