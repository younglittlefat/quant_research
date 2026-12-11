"""Cross-check the three archived reviews and build the read-only website projection."""
from collections import Counter, defaultdict
import json
import math
from pathlib import Path

from quant_research_observatory.lookahead import aer_comparison_digest

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / (name + '.json')).read_bytes())


def unique(rows, key):
    result = {row[key]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError(f'Duplicate {key}')
    return result


def result_hash(ref):
    return (ref.get('result_ref') or ref)['sha256']


def verified_clock_examples(timing, comparisons, readback):
    affected = {}
    for cell in timing['evidence']:
        cid = cell['comparison_id']
        comparison = comparisons[cid]
        if cell['result_sha256'] != comparison['result_ref']['sha256']:
            raise ValueError(f'Wrong timing result: {cid}')
        if cell['status'] != 'completed':
            continue
        for account in cell['accounts']:
            if account['role'].removesuffix(':normal') != comparison['candidate_role'].removesuffix(':normal'):
                continue
            checked = readback[cid]
            if not account.get('manifest_verified') or not account.get('clock_finding'):
                continue
            if (account['account_id'] != checked['candidate_account']
                    or account['execution_sha256'] != checked['account_files'].get('markets/etf_account.py')):
                raise ValueError(f'Normal account binding differs: {cid}')
            sample = account.get('open_sizing_sample') or {}
            if sample.get('observed_exact'):
                order = sample['order']
                quantity = math.floor(sample['open_nav'] * sample['weight'] / order['execution_price'] / 100) * 100
                if quantity != order['requested_shares']:
                    raise ValueError(f'Opening order quantity differs: {cid}')
                affected[cid] = (f"{str(order['trade_date'])[:10]}，{order['ts_code']}，"
                                 f"按当日开盘价计算的 {quantity:,} 份与委托一致。")
            elif (account.get('orders') or {}).get('full_session_volume_rejections'):
                affected[cid] = '原始订单表记录了按全日成交量或缺失开盘价阻断的委托。'
    return affected


def build():
    scope = read('scope')
    strategies = unique(scope['strategies'], 'id')
    comparisons = unique(scope['comparisons'], 'comparison_id')
    readback = unique(read('result-readback'), 'comparison_id')
    if readback.keys() != comparisons.keys():
        raise ValueError('Independent readback does not cover every registered comparison')
    branches = {key: read(key) for key in ('timing', 'universe', 'selection')}
    reports = {k: unique(v['rows'], 'strategy_id') for k, v in branches.items()}
    for k, index in reports.items():
        revision = branches[k].get('source_revision') or branches[k].get('scope_source_revision')
        if index.keys() != strategies.keys() or revision != scope['source_revision']:
            raise ValueError(f'{k} has a different strategy scope')
    by_strategy = defaultdict(list)
    for row in comparisons.values():
        by_strategy[row['candidate_id']].append(row)
    groups = unique(branches['selection']['groups'], 'group_id')
    rows, errata = {}, []
    for sid, strategy in strategies.items():
        cells = by_strategy[sid]
        expected = {c['result_ref']['sha256'] for c in cells}
        for k, index in reports.items():
            if {result_hash(ref) for ref in index[sid]['result_refs']} != expected:
                raise ValueError(f'{k} has stale result references for {sid}')
        timing, universe, selection = (reports[k][sid] for k in ('timing', 'universe', 'selection'))
        affected = verified_clock_examples(timing, comparisons, readback)
        if bool(affected) != (timing['status'] == 'fail'):
            raise ValueError(f'Opening clock decision differs for {sid}')
        if universe['status'] != 'limited':
            raise ValueError(f'Review the historical universe decision for {sid} before publication')
        timing_note = timing['reason']
        if not timing.get('signal_probes'):
            timing_note += ' 本项保留冻结目标，尚缺绑定原入口的信号截断和扰动测试。'
        example = None
        if affected:
            first_cid = next(iter(affected))
            timing_note += ' 订单例证：' + affected[first_cid]
            example = dict(comparison_id=first_cid, result_sha256=readback[first_cid]['result_sha256'],
                           account_id=readback[first_cid]['candidate_account'])
        primary = selection['evidence']['primary_diagnostic']
        selection_note = selection['reason']
        if primary:
            group = groups[primary['group_id']]
            start, end = group['window']
            pbo = group['c5'].get('pbo')
            selection_note += f" 同组窗口 {start} 至 {end}，可核行为数下界 {group['effective_n_lower_bound']}。"
            if pbo is not None:
                selection_note += f"该组 PBO {pbo:.1%}。"
        findings = [dict(label='信号与执行时点', status=timing['status'], reason=timing_note),
                    dict(label='历史选池与规则盲测', status=universe['status'], reason=universe['reason']),
                    dict(label='选择偏差', status=selection['status'], reason=selection_note)]
        selection_summary = ('按旧收益第一名选入，复测窗重叠' if selection.get('risk') == 'known_historical_winner_selection'
                             else '同窗多次选型，缺独立前瞻')
        verdict = dict(usable=False if affected else None,
                       status='unusable_hard_lookahead' if affected else 'audit_limited',
                       severity='critical' if affected else 'warning',
                       badge='认证未通过 · 开盘时钟' if affected else '认证受限 · 证据不足',
                       short_reason=(f'{len(affected)}/{len(cells)} 个比较有开盘时钟反例' if affected
                                     else '时点或历史池证据不足') + '；' + selection_summary + '。',
                       detail=f"审计覆盖 {len(cells)} 个比较。账户收益仍按各自原合同记录。"
                              + ('尚缺修正执行时钟后的同合同账，收益偏差幅度未知。' if affected else ''),
                       findings=findings, codes=[], example=example, affected_comparisons=sorted(affected),
                       evidence_report='docs/research-framework/aer-bias-audit-20261209.md')
        rows[sid] = dict(item_id=strategy['item_id'], comparison_digest=aer_comparison_digest(cells), verdict=verdict)
        for cid in affected:
            cell = comparisons[cid]
            if cell['cohort'] == 'continuous':
                errata.append(dict(lane=scope['lane'], role=sid, item=strategy['item_id'], comparison_id=cid,
                                   run_id=cell['run_id'], result_ref={'sha256': cell['result_ref']['sha256']},
                                   binding='exact_result', hard_lookahead_contaminated=True,
                                   hard_lookahead_status='opening_price_sizing_and_full_session_volume'))
    return dict(source_revision=scope['source_revision'], strategies=rows, nomination_errata=errata)


if __name__ == '__main__':
    doc = build()
    (HERE / 'certificates.json').write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(Counter(row['verdict']['status'] for row in doc['strategies'].values()))
