"""Review new Treasury books and append same-cohort comparisons to old books."""
from copy import deepcopy
from pathlib import Path
import json

import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash, json_value
from quant_research.continuity import session
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from quant_research.core.evaluation import metrics
from complete import ROOT, OUT, REPORT, R6, R7, STRATEGY_ID, BASE, OLD_ID

LABELS = {'normal': '普通', 'cost': '双倍费用', 'delay': 'T+2信息时点', 'withdrawal': '提款',
          'withdrawal_cost': '提款+双倍费用', 'withdrawal_delay': '提款+T+2信息时点'}


def pct(x): return f'{100*x:.2f}%'


def difference(m, other):
    return {'annual_return_gap': m['annual_return']-other['annual_return'],
            'volatility_increment': m['annual_volatility']-other['annual_volatility'],
            'drawdown_magnitude_increment': abs(m['max_drawdown'])-abs(other['max_drawdown'])}


def diff_text(d):
    return f"年化收益差{100*d['annual_return_gap']:+.2f}个百分点，波动差{100*d['volatility_increment']:+.2f}个百分点，回撤幅度差{100*d['drawdown_magnitude_increment']:+.2f}个百分点"


def save_review(sid, name, cells, cohorts, original_report=None):
    folder = REPORT/'candidates'/sid; folder.mkdir(parents=True, exist_ok=True)
    report = folder/'theoretical-comparison.md'
    is_treasury = sid == STRATEGY_ID
    lines = [f'# {name}：理论国债口径完成后的同条件复盘', '',
        f'身份：`{sid}`。156格全部完成经济复盘。本金100万元，各cohort独立空仓起账；重叠窗口不算独立样本。', '',
        ('本策略是新计算的理论期初国债买持：普通场景投入全部可用本金，扣费后买最大100股整手，分红留现金。所有成交不施加ADV容量，不能当作可成交证据。' if is_treasury else
         '本策略复用原156个真实容量账户，未重跑、未改原冻结报告。此页补充与新理论国债的156项对比；机器复盘保留原六项经济分析和原review引用。'), '',
        '提款场景保留8%现金准备，首年支出4万元、每年增长2%；所有账户保留真实费用、分红及现金账。普通费用10bps、双倍费用20bps，最低5元；T+2是原信息时点规则，静态买持不因此推迟买入日期。', '',
        '理论参考没有容量上限，真实策略仍有1%此前ADV20上限；差值用于机会成本比较，不解释为已证明可交易超额收益。历史窗口均已暴露，没有新增统计功效、未来确认或正式替代资格。', '']
    if original_report:
        lines += [f'原策略完整复盘：[原报告]({original_report})。历史机制、费用归因及失败限定继续有效。', '']
    first = next(iter(cells.values()))
    lines += [first['analysis']['hypothesis'], '', '## Cohort', '', '| 编号 | 起止日期 | 交易日 |', '| --- | --- | ---: |']
    for i, c in enumerate(cohorts, 1):
        lines.append(f"| C{i:02d} | {c['actual_start']}—{c['actual_end']} | {c['sessions']} |")
    number = {c['cohort_id']: f'C{i:02d}' for i, c in enumerate(cohorts, 1)}
    lines += ['', '## 全部账户与比较', '',
        '风险差为本策略减对照；回撤幅度差小于0表示本策略回撤更小。收益差单位为百分点。', '',
        '| Cohort/场景 | 年化 | 波动 | 最大回撤 | 相对每日Base收益差 | 相对理论国债收益差 | 相对理论国债波动差 | 相对理论国债回撤幅度差 | 成本元 | 提款元/未满足元 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for key, r in cells.items():
        m = r['metrics']; b = r['comparison']['base']; t = r['comparison']['treasury_theoretical']
        lines.append(f"| {number[r['cohort_id']]}/{LABELS[r['scenario']]} | {pct(m['annual_return'])} | {pct(m['annual_volatility'])} | {pct(m['max_drawdown'])} | {100*b['annual_return_gap']:+.2f} | {100*t['annual_return_gap']:+.2f} | {100*t['volatility_increment']:+.2f} | {100*t['drawdown_magnitude_increment']:+.2f} | {r['cost_cny']:.2f} | {r['withdrawn_cny']:.2f}/{r['unmet_withdrawal_cny']:.2f} |")
    normal = [r for r in cells.values() if r['scenario'] == 'normal']
    lines += ['', '## 经济结论', '',
        f"26个普通场景年化收益范围{pct(min(r['metrics']['annual_return'] for r in normal))}至{pct(max(r['metrics']['annual_return'] for r in normal))}；其中{sum(r['comparison']['base']['annual_return_gap']>0 for r in normal)}/26超过每日Base，{sum(r['comparison']['treasury_theoretical']['annual_return_gap']>0 for r in normal)}/26超过理论国债。窗口重叠，不能把这些次数当作独立统计功效。",
        f"全156格最大未满足提款为{max(r['unmet_withdrawal_cny'] for r in cells.values()):.2f}元。收益、费用、仓位、年度风险、持仓损益与资格六项解释逐账户保存在NAS机器复盘，均绑定实际账户SHA。", '',
        '该项作为长期对照保存。没有新增合格替代，没有改生产策略，也不计入新研究五候选。', '']
    report.write_text('\n'.join(lines), encoding='utf-8')
    for r in cells.values():
        assert set(r['analysis']) == set(ANALYSIS_FIELDS)
        r['report_ref'] = session.reference(report)
    path = OUT/'reviews'/(sid+'.json')
    write_json(path, {'schema': 'reference_economic_review_v1', 'strategy_id': sid,
        'phase': 'theoretical_treasury_completion', 'cells': cells, 'blocked': []})
    return {'strategy_id': sid, 'name': name, 'completed': len(cells), 'reviewed': len(cells),
            'review_ref': session.reference(path), 'report_ref': session.reference(report)}


def main():
    plan = read_json(OUT/'plan.json'); cohorts = plan['cohorts']
    cohort_map = {c['cohort_id']: c for c in cohorts}
    rows = read_json(OUT/'results.json'); assert len(rows) == 156
    treasury = {(r['cohort_id'], r['scenario']): r for r in rows}
    bases = {(r['cohort']['cohort_id'], r['scenario']): r for r in read_json(R6/'base-matrix/results.json')}
    cells = {}; cache = RunStore(OUT)
    for row in rows:
        cid, scenario, aid = row['cohort_id'], row['scenario'], row['account_id']
        tables, manifest = cache.load_account(aid, required=True)
        d, o, p = (tables[k] for k in ('daily_equity', 'orders', 'positions'))
        m = metrics(d.daily_return); assert json_value(m) == row['metrics']
        cost = float(d.cost_cny.sum()); fees = float(o.fee_cny.sum()); tax = float(o.dividend_tax_cny.sum())
        assert abs(cost-fees-tax) < 1e-6 and tax == 0
        attr = p.groupby('ts_code').pnl_contribution_cny.sum().to_dict()
        assert abs(sum(attr.values())-(float(d.total_wealth_cny.iloc[-1])-1_000_000)) < 1e-5
        years = [{'year': int(y), **metrics(g.daily_return)} for y, g in d.groupby(pd.to_datetime(d.trade_date).dt.year)]
        worst = min(years, key=lambda r: r['total_return']); c = cohort_map[cid]
        compare = difference(m, bases[(cid, scenario)]['metrics'])
        first = o.iloc[0]; budget = 920000 if plan['scenarios'][scenario]['withdrawal'] else 1000000
        interpretation = ('保留8万元现金储备，首日投入其余可用资金，之后仅为支出和补储备卖出ETF' if budget == 920000 else
                          '全本金扣费后首日买最大整手，之后只持有、分红不再投资')
        analysis = {
            'hypothesis': f"若把资金置于国债ETF会怎样：{c['actual_start']}至{c['actual_end']}，{len(d)}交易日，独立100万元，{LABELS[scenario]}。{interpretation}。",
            'pnl_drivers': f"累计收益{pct(m['total_return'])}，年化{pct(m['annual_return'])}。511010.SH实际持仓损益{sum(attr.values()):+,.2f}元，含价格变动、持仓分红及扣费；归因不是无风险保证。相对每日Base：{diff_text(compare)}。",
            'risk_and_regimes': f"年化波动{pct(m['annual_volatility'])}、最大回撤{pct(m['max_drawdown'])}、Sharpe {m['sharpe']:.3f}。最差账户年度切片{worst['year']}收益{pct(worst['total_return'])}，该切片未重新起账，不增加独立样本。国债ETF有市场价格和久期风险。",
            'cost_and_exposure': f"首日{int(first.fill_quantity)}股，开盘价{first.execution_price:.3f}元，首笔费用{first.fee_cny:.2f}元；全部成本{cost:.2f}元（交易费{fees:.2f}、股息追税{tax:.2f}），平均仓位{pct(float(d.exposure.mean()))}、现金比例{pct(float((d.cash_cny/d.nav_cny).mean()))}。期末账户{row['terminal_nav_cny']:.2f}元，含提款财富{row['total_wealth_cny']:.2f}元；提款{row['withdrawn_cny']:.2f}元，未满足{row['unmet_withdrawal_cny']:.2f}元，储备不足{row['reserve_breaches']}日，被迫卖出{row['forced_sales']}次。提款场景首年4万元、每年增长2%，初始8%储备。",
            'controls_and_qualification': '本次用户选定的理论机会成本参考不施加任何ADV容量上限，但保留真实开盘价、可售时点、100股整手、10bps或20bps实际扣费及现金分红。每日Base及Top10依旧1%ADV20；差值不构成容量一致的可交易超额证明。T+2仅改变原信息形成时点，静态买持仍cohort首日建仓。历史已暴露，未获得新的统计功效或未来确认，正式替代资格为0。',
            'decision': '完整156格作为新口径长期国债参考归档；旧容量96成功/60失败仍保留。新身份不抵扣五候选，不代表保证无风险收益率，不替换部署Base。'}
        cells[cid+'/'+scenario] = {**row, 'manifest_sha256': row['manifest_ref']['sha256'], 'analysis': analysis,
            'comparison': {'base': compare, 'treasury_theoretical': difference(m, m)},
            'actual_start': c['actual_start'], 'actual_end': c['actual_end'], 'metrics': m,
            'attribution_cny': attr, 'yearly_slices': years, 'transaction_fee_cny': fees, 'dividend_tax_cny': tax,
            'fills': int(o.fill_quantity.ne(0).sum()), 'exposure_mean': float(d.exposure.mean()),
            'cash_fraction_mean': float((d.cash_cny/d.nav_cny).mean()),
            'evidence_refs': [row['manifest_ref'], session.reference(OUT/'accounts'/aid/'orders.parquet'),
                              session.reference(OUT/'accounts'/aid/'positions.parquet'), plan['definition_ref']]}
    summaries = [save_review(STRATEGY_ID, '511010国债ETF理论期初买持', cells, cohorts)]
    named = {r['strategy_id']: r['name'] for r in read_json(ROOT/'reports/round7-fire/receipts/top10-summary.json')['strategies']}
    named[BASE] = '当前每日部署Base'
    old_result = read_json(R7/'reference-matrix/result.json')
    old_rows = {r['cell_id']: r for r in old_result['cells']}
    current_plan = read_json(OUT/'reference-matrix/plan.json'); mapping = []
    for strategy in current_plan['strategies']:
        sid = strategy['strategy_id']
        if sid == STRATEGY_ID: continue
        phase = 'references' if sid == BASE else 'matrix'
        source = R7/'reviews'/phase/(sid+'.json'); old = read_json(source); updated = deepcopy(old['cells'])
        prior_ref = old_rows[sid+'/'+next(iter(updated))]['review_ref']
        assert prior_ref['sha256'] == file_hash(source)
        account_root = R6/'base-matrix' if sid == BASE else R7/'top10-matrix'
        for key, r in updated.items():
            cid, scenario, aid = r['cohort_id'], r['scenario'], r['account_id']
            t = treasury[(cid, scenario)]; delta = difference(r['metrics'], t['metrics'])
            r['prior_review_ref'] = prior_ref
            r['comparison']['treasury_original_capacity'] = r['comparison'].pop('treasury')
            r['comparison']['treasury_theoretical'] = delta
            r['analysis']['pnl_drivers'] = r['analysis']['pnl_drivers'].replace('国债买持', '旧1%容量国债买持')
            r['analysis']['pnl_drivers'] += ' 本次追加相对新理论期初国债：'+diff_text(delta)+'。'
            r['analysis']['controls_and_qualification'] += ' 新理论国债没有ADV容量上限，本策略仍遵守1%上限；此差值仅为机会成本比较，不证明相同成交能力。旧国债不可用的说明仅指保留的旧容量身份。'
            r['analysis']['decision'] += ' 本次仅复用原账户追加新国债比较，不改变原选择或资格。'
            # New delivery references point at already verified readbacks of
            # identical original bytes. No frozen prior reference is rewritten.
            old_ref = r['manifest_ref']; r['manifest_ref'] = session.reference(account_root/'accounts'/aid/'manifest.json')
            assert old_ref['sha256'] == r['manifest_ref']['sha256']
            mapping.append({'original': old_ref, 'same_bytes_readback': r['manifest_ref']})
            evidence = []
            for ref in r['evidence_refs']:
                filename = Path(ref['path']).name
                candidate = account_root/'accounts'/aid/filename
                evidence.append(session.reference(candidate) if candidate.exists() and file_hash(candidate) == ref['sha256'] else ref)
            r['evidence_refs'] = [*evidence, t['manifest_ref']]
        original_report = '../../../round7-fire/candidates/'+sid+'/'+phase+'.md'
        summaries.append(save_review(sid, named[sid], updated, cohorts, original_report))
    result_cells = []; loaded = {s['strategy_id']: read_json(s['review_ref']['path']) for s in summaries}
    by_sid = {s['strategy_id']: s for s in summaries}
    for cell in current_plan['cells']:
        sid = cell['strategy_id']; key = cell['cohort_id']+'/'+cell['scenario']
        item = loaded[sid]['cells'][key]; assert item['account_id'] == cell['account_id']
        result_cells.append({'cell_id': cell['cell_id'], 'status': 'completed', 'manifest_ref': item['manifest_ref'],
            'review_ref': by_sid[sid]['review_ref'], 'review_key': key})
    write_json(OUT/'reference-matrix/result.json', {'schema': 'reference_matrix_result_v1',
        'plan_sha256': file_hash(OUT/'reference-matrix/plan.json'), 'cells': result_cells})
    write_json(OUT/'reused-account-locations.json', {'same_identity_same_manifest_bytes': 1716, 'mappings': mapping})
    summary = {'new_treasury': 156, 'reused_base_top10': 1716, 'planned': 1872, 'completed': 1872,
               'reviewed': 1872, 'strategies': summaries, 'qualified_replacements': 0}
    write_json(REPORT/'receipts/reviews.json', summary)
    lines = ['# Round7：理论期初国债参考完成', '',
        '用户选择后的国债156格全部新算并复盘；每日Base156及固定Top10的1560格复用并追加与新国债比较，共1872格。原五研究候选仍5/5、100%复盘，理论参考不凑数。', '',
        '新国债普通场景100万元首日扣费买最大整手，提款场景保留8%现金储备。国债理论参考不限制容量，真实策略仍1%ADV20。所有情景仍有价格、费用、分红及现金账；这不是保证无风险收益。', '',
        '## 策略索引', '', '| 策略 | 回测/复盘 |', '| --- | ---: |']
    for s in summaries:
        lines.append(f"| [{s['name']} / {s['strategy_id']}](candidates/{s['strategy_id']}/theoretical-comparison.md) | 156/156 |")
    lines += ['', '## 原件与验收', '',
        '[用户选择与完整场景](authorization.md)；[冻结回执](receipts/freeze.json)；[复盘索引](receipts/reviews.json)。', '',
        'NAS与独立验收回执完成后追加。旧96成功/60失败、所有旧报告和旧SHA保留。生产不变，零合格替代。', '']
    (REPORT/'README.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'strategies'}), flush=True)


if __name__ == '__main__': main()
