"""Publish the three FIRE reviews only for their independently read current comparisons."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from quant_research_observatory.lookahead import comparison_digest


HERE = Path(__file__).resolve().parent
REPORT = 'docs/research-framework/fire-bias-audit-20261210.md'


def read(name):
    return json.loads((HERE / (name + '.json')).read_bytes())


def index(rows, key):
    result = {r[key]: r for r in rows}
    if len(result) != len(rows):
        raise ValueError(f'Duplicate {key}')
    return result


def build():
    scope = read('scope')
    source = sha256((HERE / 'scope.json').read_bytes()).hexdigest()
    strategies = index(scope['strategies'], 'id')
    cells = index(scope['comparisons'], 'comparison_id')
    books = index(read('result-readback'), 'comparison_id')
    if cells.keys() != books.keys():
        raise ValueError('Incomplete independent readback')
    by_strategy = defaultdict(dict)
    for cid, row in cells.items():
        book = books[cid]
        if row['result_ref']['sha256'] != book['result_sha256'] or book.get('error'):
            raise ValueError(f'Unverified result {cid}')
        if book.get('withdrawn'):
            corrected = cells[book['corrected_comparison']]
            if (corrected['candidate_id'] != row['candidate_id'] or
                    corrected['result_ref']['sha256'] != book['corrected_result_ref']['sha256']):
                raise ValueError(f'Wrong corrected result for {cid}')
        by_strategy[row['candidate_id']][cid] = row
    branches = {}
    for name in ('timing', 'formation', 'selection'):
        branch = read(name)
        rows = index(branch['rows'], 'strategy_id')
        if (rows.keys() != strategies.keys() or branch['source_revision'] != scope['source_revision']
                or branch.get('scope_sha256', source) != source):
            raise ValueError(f'{name} was built for another scope')
        branches[name] = rows
    published, errata = {}, []
    for sid, strategy in strategies.items():
        owned = by_strategy[sid]
        expected = {cid: r['result_ref']['sha256'] for cid, r in owned.items()}
        timing, formation, selection = [branches[k][sid] for k in branches]
        evidence = index(timing['evidence'], 'comparison_id')
        bindings = [
            {cid: e['result_sha256'] for cid, e in evidence.items()},
            {e['comparison_id']: e['sha256']['result'] for e in formation['evidence']['comparisons']},
            {e['comparison_id']: e['result_ref']['sha256'] for e in selection['evidence']['result_refs']},
        ]
        if any(binding != expected for binding in bindings):
            raise ValueError(f'Current evidence differs for {sid}')
        timing_bad = set(timing['affected_comparisons'])
        signal_bad = set(formation['affected_comparisons'])
        if timing_bad != {cid for cid, e in evidence.items() if e['status'] == 'fail'}:
            raise ValueError(f'Unaudited timing conclusion for {sid}')
        for cid in timing_bad:
            e, book = evidence[cid], books[cid]
            if (not e.get('manifest_verified') or e['account_id'] != book['account_id']
                    or e['role'] != book['role'] or e['refs']['manifest']['sha256'] != book['manifest_sha256']):
                raise ValueError(f'Candidate account does not match {cid}')
        affected = timing_bad | signal_bad
        if not affected <= owned.keys() or bool(signal_bad) != (formation['status'] == 'fail'):
            raise ValueError(f'Unaudited formation conclusion for {sid}')
        signal_proofs = formation['evidence'].get('financial_revision_counterexamples', {})
        if set(signal_proofs) != signal_bad:
            raise ValueError(f'Missing financial revision evidence for {sid}')
        for cid, proofs in signal_proofs.items():
            if not any(p['result_sha256'] == expected[cid] and p['full_matches_frozen_weights']
                       and (p['prefix_only'] or p['full_only']) for p in proofs):
                raise ValueError(f'Frozen target change does not match {cid}')
        findings = [dict(label=label, status=r['status'], reason=r['reason']) for label, r in (
            ('委托与成交时点', timing), ('信号、历史选池与提款', formation), ('选择偏差', selection))]
        if affected:
            label = '开盘时钟及信号形成' if timing_bad and signal_bad else '开盘时钟' if timing_bad else '信号形成'
            badge, severity, status = '认证未通过 · ' + label, 'critical', 'unusable_hard_lookahead'
            reason = f'{len(affected)}/{len(owned)} 个比较确认存在前视。'
            detail = '历史收益受到的影响方向和幅度仍缺同合同配对账验证。'
        else:
            badge, severity, status = '认证受限 · 证据不足', 'warning', 'audit_limited'
            reason = '当前比较受阻，缺少可核验的完整候选账户。'
            detail = reason
        example = None
        if timing_bad:
            cid = next(cid for cid in evidence if cid in timing_bad)
            example = dict(comparison_id=cid, result_sha256=books[cid]['result_sha256'], account_id=books[cid]['account_id'])
        verdict = dict(usable=False if affected else None, status=status, severity=severity, badge=badge,
                       short_reason=reason, detail=detail, findings=findings, codes=[], example=example,
                       affected_comparisons=sorted(affected), evidence_report=REPORT)
        withdrawn = sorted(cid for cid in owned if books[cid].get('withdrawn'))
        published[sid] = dict(item_id=strategy['item_id'], withdrawn_comparisons=withdrawn,
                              comparison_digest=comparison_digest(owned.values(), withdrawn=withdrawn), verdict=verdict)
        for cid in sorted(affected):
            c = owned[cid]
            if c['cohort'] == 'continuous':
                errata.append(dict(lane=scope['lane'], item=strategy['item_id'], role=sid, comparison_id=cid,
                                   run_id=c['run_id'], result_ref={'sha256': expected[cid]}, binding='exact_result',
                                   hard_lookahead_contaminated=True, hard_lookahead_status=badge))
    return dict(source_revision=scope['source_revision'], strategies=published, nomination_errata=errata)


if __name__ == '__main__':
    (HERE / 'certificates.json').write_text(json.dumps(build(), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
