"""Render accepted economic reviews as an export table; no new financial calculation."""
import csv
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / 'reports/aer-ten-rounds-20260930'


def main():
    rows = []
    store = CentralStore()
    for sequence in range(1, 11):
        folder = REPORT / 'receipts' / ('round-%02d' % sequence)
        current = read_json(folder / 'current-check.json')
        accepted = read_json(folder / 'adaptive_etf_rotation-acceptance.json')
        assert current['session_revision'] == accepted['session_revision'] and accepted['ready']
        attempts = {r['comparison_id']: r for r in accepted['normal_account_comparisons']}
        for item in current['checks']:
            review = read_json(store.resolve(item['review_ref']['sha256']))
            assert review['summary_version'] == 2
            assert review['complete'] == item['complete']
            assert review['missing_roles'] == item['missing_roles'] and review['errors'] == item['errors']
            source = attempts[item['comparison_id']]
            report_path = Path(review['report_ref']['path'])
            relative = Path('..') / current['run_id'] / 'candidates' / report_path.parent.name / report_path.name
            assert (REPORT / relative).is_file()
            row = {'sequence': sequence, 'round': current['round_number'],
                   'candidate': report_path.parent.name, 'name': source['name'],
                   'comparison_complete': item['complete'],
                   'missing_roles': '|'.join(item['missing_roles']),
                   'account_errors': len(item['errors']), 'review': relative.as_posix(),
                   'review_sha256': item['review_ref']['sha256']}
            for scenario in ('normal', 'cost', 'delay'):
                deployed = review['comparisons'].get('deployed:' + scenario)
                matched = review['comparisons'].get('matched:' + scenario)
                candidate = deployed['candidate'] if deployed is not None else None
                for metric in ('annual_return', 'annual_volatility', 'max_drawdown'):
                    row[scenario + '_candidate_' + metric + '_pct'] = (
                        '' if candidate is None else 100 * candidate[metric])
                row[scenario + '_base_return_pct'] = ''
                if deployed is not None:
                    assert candidate['sessions'] == deployed['control']['sessions']
                    row[scenario + '_base_return_pct'] = 100 * deployed['control']['annual_return']
                row[scenario + '_matched_return_pct'] = ''
                row[scenario + '_delta_vs_matched_pp'] = ''
                if matched is not None:
                    assert candidate == matched['candidate']
                    row[scenario + '_matched_return_pct'] = 100 * matched['control']['annual_return']
                    row[scenario + '_delta_vs_matched_pp'] = 100 * matched['annual_return_gap']
            rows.append(row)
    assert rows
    with (REPORT / 'comparison-overview.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines = ['# 十轮已验收比较尝试总表', '',
             '本表直接摘录父任务已核验的v2经济复盘，不重算收益，不另作评分或晋级判断。每行是一次比较尝试，'
             '不是一个新增完整候选；失败和关联修复均单列。最终完整候选数以各轮中央N/M/R为准。'
             '收益与波动为年化百分数，回撤为负百分数；全部是已暴露历史窗口。完整CSV保留三情景风险、对照、差值和原复盘SHA。', '',
             '|轮次/尝试|机制|普通收益/波动/回撤|高成本收益|延迟收益|必要控制普通/成本/延迟|账户完整|复盘|',
             '|---|---|---:|---:|---:|---:|---|---|']
    def number(value):
        return '缺失' if value == '' else ('%.3f' % value)
    for row in rows:
        risk = '/'.join(number(row['normal_candidate_' + metric + '_pct'])
                        for metric in ('annual_return', 'annual_volatility', 'max_drawdown'))
        controls = '/'.join(number(row[s + '_matched_return_pct']) for s in ('normal', 'cost', 'delay'))
        lines.append('|%s/%s|%s|%s|%s|%s|%s|%s|[原文](%s)|' % (
            row['sequence'], row['candidate'], row['name'].replace('|', '/'), risk,
            number(row['cost_candidate_annual_return_pct']), number(row['delay_candidate_annual_return_pct']),
            controls, '是' if row['comparison_complete'] else '否，保留失败', row['review']))
    (REPORT / 'comparison-overview.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('Exported', len(rows), 'reviewed attempts; distinct-candidate counts remain central N/M/R.')


if __name__ == '__main__':
    main()
