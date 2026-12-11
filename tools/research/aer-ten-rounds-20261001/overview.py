"""Render accepted economic reviews as an export table; no new financial calculation."""
import csv
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / 'reports/aer-ten-rounds-20261001'


def supplementary_rows(store, sequence, folder, current):
    receipt_path = folder / 'supplement-native-check.json'
    if not receipt_path.exists():
        return []
    receipt = read_json(receipt_path)
    assert receipt['status'] == 'passed' and receipt['NAS_readback']
    assert receipt['run_id'] == current['run_id']
    assert receipt['session_revision'] == current['session_revision']
    assert receipt['N_M_R_credit'] is False
    rows = []
    for item in receipt['appendices']:
        result = read_json(store.resolve(item['result_ref']['sha256']))
        assert result['accounts_computed'] == item['new_reference_accounts']
        assert result['original_accounts_reused'] == item['old_account_references']
        relative = Path('..') / current['run_id'] / 'strong-controls' / item['item'] / 'review.md'
        assert (REPORT / relative).is_file()
        row = {'sequence': sequence, 'round': current['round_number'], 'candidate': item['item'],
               'static_code': item['static_code'], 'new_reference_accounts': item['new_reference_accounts'],
               'old_account_references': item['old_account_references'], 'N_M_R_credit': False,
               'review': relative.as_posix(), 'result_sha256': item['result_ref']['sha256']}
        for scenario in ('normal', 'cost', 'delay'):
            for metric in ('annual_return', 'annual_volatility', 'max_drawdown'):
                row[scenario + '_reference_' + metric + '_pct'] = (
                    100 * result['metrics']['matched:' + scenario][metric])
            row[scenario + '_candidate_gap_pp'] = item['candidate_gap_pp'][scenario]
        rows.append(row)
    assert sum(r['new_reference_accounts'] for r in rows) == receipt['new_reference_accounts']
    assert sum(r['old_account_references'] for r in rows) == receipt['old_account_references']
    return rows


def main():
    rows, supplement = [], []
    store = CentralStore()
    for sequence in range(1, 11):
        folder = REPORT / 'receipts' / ('round-%02d' % sequence)
        current = read_json(folder / 'current-check.json')
        accepted = read_json(folder / 'adaptive_etf_rotation-acceptance.json')
        assert current['session_revision'] == accepted['session_revision'] and accepted['ready']
        supplement.extend(supplementary_rows(store, sequence, folder, current))
        attempts = {r['comparison_id']: r for r in accepted['normal_account_comparisons']}
        for item in current['checks']:
            review = read_json(store.resolve(item['review_ref']['sha256']))
            assert review['summary_version'] == 2
            assert review['complete'] == item['complete']
            assert review['missing_roles'] == item['missing_roles'] and review['errors'] == item['errors']
            source = attempts[item['comparison_id']]
            report_path = Path(review['report_ref']['path'])
            report_roots = [p for p in report_path.parents
                            if p.name == current['run_id'] and p.parent.name == 'reports']
            assert len(report_roots) == 1
            report_suffix = report_path.relative_to(report_roots[0])
            relative = Path('..') / current['run_id'] / report_suffix
            assert (REPORT / relative).is_file()
            row = {'sequence': sequence, 'round': current['round_number'],
                    'candidate': (report_path.parent.name if report_suffix.parts[0] == 'candidates'
                                  else report_suffix.parent.as_posix()),
                    'comparison_id': item['comparison_id'], 'name': source['name'],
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
             '不是一个新增完整候选；失败、关联修复及补充对照均单列。最终完整候选数以各轮中央N/M/R为准。'
             '收益与波动为年化百分数，回撤为负百分数；全部是已暴露历史窗口。完整CSV保留三情景风险、对照、差值和原复盘SHA。', '',
             '|轮次/尝试|机制|普通收益/波动/回撤|高成本收益|延迟收益|配对对照普通/成本/延迟|账户完整|复盘|',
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
    if supplement:
        with (REPORT / 'supplementary-reference-overview.csv').open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(supplement[0]))
            writer.writeheader()
            writer.writerows(supplement)
        lines += ['', '## 收益后追加的固定参照', '',
                  '下表为已通过父原账核验的补充参照，单列新增参考账户及旧账户引用，不计入正式比较尝试或N/M/R。'
                  '原候选结论及科学门保持；对应阶段未计时的消耗仍属于计时缺口。', '',
                  '|轮次/候选|固定载体|普通/成本/延迟年化收益|候选减固定参照（百分点）|新增/旧引用|复盘|',
                  '|---|---|---:|---:|---:|---|']
        for row in supplement:
            returns = '/'.join(number(row[s + '_reference_annual_return_pct'])
                               for s in ('normal', 'cost', 'delay'))
            gaps = '/'.join(number(row[s + '_candidate_gap_pp']) for s in ('normal', 'cost', 'delay'))
            lines.append('|%s/%s|%s|%s|%s|%s/%s|[原文](%s)|' % (
                row['sequence'], row['candidate'], row['static_code'], returns, gaps,
                row['new_reference_accounts'], row['old_account_references'], row['review']))
    (REPORT / 'comparison-overview.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('Exported', len(rows), 'reviewed attempts; distinct-candidate counts remain central N/M/R.')


if __name__ == '__main__':
    main()
