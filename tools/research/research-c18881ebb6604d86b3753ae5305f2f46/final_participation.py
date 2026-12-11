"""Summarize every saved role's actual participation without replaying accounts."""
import argparse
from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.continuity.session import reference
from workflow_v2 import context, MODELS


def main(workspace):
    root, out, report, _ = context(workspace)
    target = report / 'actual-participation.json'
    require(not target.exists(), 'preserve final participation evidence')
    rows = []
    evidence = []
    for model in MODELS:
        folder = out / 'candidates' / model
        source = folder / 'native-summaries.json'
        saved = read_json(source)
        analysis = read_json(folder / 'economic-analysis.json')
        metrics = {row['role']: row for row in analysis['metrics']}
        require(set(saved['roles']) == set(metrics) == set(saved['participation']), 'missing saved roles')
        require(len(metrics) == (24 if model == 'liquidity_recovery' else 21), 'wrong role/path count')
        correction = None
        if model == 'coloss_budget':
            correction = read_json(folder / 'rotation-correction.json')
            verify_ref(correction['corrects'], root)
            evidence.append(reference(folder / 'rotation-correction.json'))
        for role, summary in saved['roles'].items():
            part = saved['participation'][role]
            require(part['status'] in ('passed', 'legacy_reference_no_declaration'), 'participation gap')
            require(set(summary['periods']) == {'full_cohort', 'new_rule'}, 'both native periods required')
            assets = part['actual_assets']
            rotations = (correction['corrected_holding_set_changes'][role] if correction else part['holding_set_changes'])
            row = {'model': model, 'role': role, 'declaration_status': part['status'],
                   'actual_assets': assets, 'holding_set_changes': rotations,
                   'holding_assets': len([value for value in assets.values() if value['holding_days']]),
                   'buys': sum(value['new_buys'] for value in assets.values()),
                   'sells': sum(value['sales'] for value in assets.values()),
                   'periods': summary['periods'], 'metrics': metrics[role]}
            if 'control:cash:' in role:
                require(row['holding_assets'] == row['buys'] == row['sells'] == rotations == 0, 'cash participation differs')
            else:
                require(row['holding_assets'] > 0 and row['buys'] > 0, 'no actual strategy participation')
            rows.append(row)
        evidence.extend([reference(source), reference(folder / 'target-precheck.json')])
    write_json(target, {'all_role_paths': len(rows), 'all_three_paths_checked': True,
                        'evidence_refs': evidence, 'rows': rows})
    lines = ['# 所有候选与控制的实际参与', '',
             '下表为普通路径，全部三路径及逐资产新买/卖出/持有天数详见 actual-participation.json。每个角色使用原生账户，未重算收益。', '',
             '原旧 parent7/parent_corr 没有补造 implementation 声明，仍核查实际持仓与成交；其余角色按各自收益前 prepare_check 核对。现金控制应无持仓。首项集合切换使用保留原件后的附注更正。', '',
             '| 机制 | 角色 | 实持资产数 | 买入/卖出 | 持有集合变化 | 平均实仓 | 严格现金 | 佣金/滑点元 |',
             '|---|---|---:|---:|---:|---:|---:|---:|']
    for row in rows:
        if not row['role'].endswith(':normal'):
            continue
        m = row['metrics']
        lines.append(f"| {row['model']} | {row['role']} | {row['holding_assets']} | {row['buys']}/{row['sells']} | {row['holding_set_changes']} | {100*m['average_gross']:.3f}% | {100*m['average_cash_fraction']:.3f}% | {m['fees_cny']:.2f}/{m['slippage_cny']:.2f} |")
    lines += ['', '目标坐标差、形成次数、持有集合变化、买卖笔数、有效干预区块及功效衡量不同事实，不能互充样本数。所有公共 v2 摘要均保留全期与同账户新规则期。', '',
              '勘误入口：[输出层错误与修复](implementation-error.md)、[首项辅助轮动计数](candidates/coloss_budget/rotation-correction.md)。']
    (report / 'actual-participation.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print({'all_role_paths': len(rows), 'status': 'passed'})

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', required=True)
    main(parser.parse_args().workspace)