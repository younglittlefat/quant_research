"""Join independent findings to the frozen website comparisons and current result readbacks."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from quant_research_observatory.lookahead import comparison_digest, REMAINING_LANES

ROOT = Path(__file__).resolve().parent
REPORT = 'docs/research-framework/remaining-bias-audit-20261210.md'
SELECTION_NOTES = {
    'trend_targeted_patch_chain': '复核查到本谱系有读前轮账后加入具名标的规则的记录。',
    'trend_counterexample': '同风险对照去掉美股动量条件后，年化收益高 0.1391 个百分点。',
    'dividend_selected_winner': '15 个已披露候选中只有 DSZ04 命中，同批候选在其账户结果前已冻结。',
    'dividend_transparent_rank_selection': '历史排名采用预登记规则，原报告披露了参选者。',
    'dividend_inherited_known_rule': 'DSK02 承接已观察的 H04 季节规则，K 批定义先于本批结果冻结。',
    'emn_control_sensitivity_counterexample': '换用持久匹配对照后，历史优势从 8.31 个百分点降至 0.36 个百分点。',
    'emn_surviving_signal_counterexample': '换用持久匹配对照后，仍有 5.25 个百分点的历史优势。',
    'fsta_adaptive_followup': 'FSTA09-01 的计划引用先前轮次的表现，随后冻结本轮候选。',
}


def read(path):
    return json.loads(path.read_bytes())


def index(rows, field):
    result = {r[field]: r for r in rows}
    if len(result) != len(rows):
        raise ValueError(f'Duplicate {field}')
    return result


def legacy_openings(folder, scope_sha, timing, comparisons):
    report = read(ROOT/'legacy_open_review.json')
    assert report['source']['scope_ref']['sha256'] == scope_sha
    assert report['source']['timing_ref']['sha256'] == sha256((folder/'timing.json').read_bytes()).hexdigest()
    verified = index(report['comparisons'], 'comparison_id')
    failures = index(report['failures'], 'comparison_id')
    bound = {e['comparison_id'] for t in timing.values() for e in t['evidence'] if e.get('hard_opening')}
    assert not failures and bound <= verified.keys()
    for cid in verified.keys() - bound:
        proof = verified[cid]['frozen_source']
        assert proof['trial'] and any('volume <= 0' in line['code'] for line in proof['execution']['lines'])
    for cid, row in {**verified, **failures}.items():
        assert row['strategy_id'] == comparisons[cid]['candidate_id']
        assert row['result_sha256'] == comparisons[cid]['result_ref']['sha256']
    return verified


def former_green_findings(g, scope_cells, readbacks, etf_orders):
    account = g['own_ordinary_account']
    cid = account['comparison_id']
    assert account['result_sha256'] == scope_cells[cid]['result_ref']['sha256']
    assert account['account_id'] == readbacks[cid]['account_id'] and account['candidate_role'] == 'candidate:normal'
    assert account['service_receipt']['orders_equal'] and account['manifest_audit_status'] == 'passed'
    u3, u4 = g['U3_known_at_and_vintage'], g['U4_survivor_universe']
    assert u3['status'].startswith('limited_') and u4['status'].startswith('limited_')
    reason = '历史行情首发版本和同期完整资产名册仍缺证，无法认证全窗无前视。'
    if g['strategy_id'] in etf_orders:
        item = etf_orders[g['strategy_id']]
        assert item['comparison_id'] == cid and item['result_sha256'] == account['result_sha256']
        probe = item['order']
        clock = f"连续普通账首单按形成日收盘价复算为 {probe['close_sized_shares']:,} 份，与实际委托一致。"
        tests = '原轮次报告记有改名与日历平移检查。本次未验得该候选完整的三组原生账表摘要。'
    else:
        assert g['U5_opening_execution_clock']['frozen_contract_status'] == 'pass_candidate_frozen_preopen_contract'
        clock = '该策略连续普通账的盘前定量合同、核账记录和服务委托已逐项核对。'
        worlds = g['U6_identifier_blind_test']['normal_u6_u7_ledger_refs']
        assert worlds['normal'] == worlds['u6'] == worlds['u7'] and g['U7_calendar_shift_blind_test']['window']['sessions'] == 42
        tests = f"2024-01-02 至 2024-03-07 共 42 个会话，普通、代码改名及日历平移三套账表逐户摘要相等，原窗有 {worlds['normal']['orders']} 笔委托。"
    return reason, [dict(label='普通账户委托时点',status='pass',reason=clock),
                    dict(label='代码与日历盲测',status='pass' if g['strategy_id'] not in etf_orders else 'limited',reason=tests)]


def publish(lane):
    folder = ROOT / lane
    scope = read(folder/'scope.json')
    scope_sha = sha256((folder/'scope.json').read_bytes()).hexdigest()
    items = index(scope['strategies'], 'id')
    current = index(read(folder/'readback.json'), 'comparison_id')
    second_review = read(ROOT/'selection_review.json')['lanes'][lane]
    assert second_review['scope_sha256'] == scope_sha
    independent = index(second_review['strategy_id_map'],'strategy_id')
    assert independent.keys() == items.keys()
    comparisons = index(scope['comparisons'], 'comparison_id')
    assert current.keys() == comparisons.keys()
    by_strategy = defaultdict(dict)
    for cid, c in comparisons.items():
        book = current[cid]
        assert book['strategy_id'] == c['candidate_id'] and book['result_sha256'] == c['result_ref']['sha256']
        assert book.get('result_read') and not book.get('read_error'), (cid,book.get('read_error'))
        by_strategy[c['candidate_id']][cid] = c
    reviews = {}
    for name in ('timing','selection'):
        branch = read(folder/(name+'.json'))
        assert branch['source_revision'] == scope['source_revision'] and branch.get('scope_sha256',scope_sha) == scope_sha
        reviews[name] = index(branch['rows'],'strategy_id')
        assert reviews[name].keys() == items.keys()
    openings = legacy_openings(folder, scope_sha, reviews['timing'], comparisons) if lane == 'trend_following' else {}
    green, etf_orders = {}, {}
    if lane == 'trend_following':
        adjudication = read(folder/'trend_green_review.json')
        assert adjudication['scope']['scope_sha256'] == scope_sha
        green = index(adjudication['candidates'], 'strategy_id')
        assert green.keys() == {sid for sid, row in reviews['timing'].items() if row['status'] == 'verified_debiased'}
        etf_orders = read(folder/'etf-order-readback.json')
    result, errata = {}, []
    for sid, item in items.items():
        cells = by_strategy[sid]
        expected = {cid: c['result_ref']['sha256'] for cid,c in cells.items()}
        timing, selection = reviews['timing'][sid], reviews['selection'][sid]
        for review in (timing,selection):
            evidence = index(review['evidence'],'comparison_id')
            assert {cid:e['result_sha256'] for cid,e in evidence.items()} == expected,(sid,review['status'])
        status = timing['status']
        bad = status in ('unusable_hard_lookahead','unusable_hindsight_patching','unusable_survivor_exposed')
        assert bad or status in ('audit_limited','verified_debiased')
        affected = sorted(set(timing['affected_comparisons']) | (cells.keys() & openings.keys()))
        assert set(affected) <= cells.keys() and bad == bool(affected), (sid,status,affected)
        hard = status == 'unusable_hard_lookahead'
        findings = [dict(label='前视偏差',status='fail' if hard else 'pass' if status=='verified_debiased' else 'limited',
                         reason=timing['reason']),
                    dict(label='选择偏差',status=selection['status'],reason=selection['reason'])]
        paired = [openings[cid] for cid in affected if cid in openings]
        extra = len(set(affected) - set(timing['affected_comparisons']))
        if extra:
            findings[0]['reason'] += f' 再沿冻结试验和账户清单补核 {extra} 格，同样读取全日量价判定开盘资格。'
        same_open = sum(c['classification'] == 'same_open_sized_and_filled' for c in paired)
        if same_open:
            findings[0]['reason'] += f' 独立复核在 {same_open} 格从形成日权重和实际开盘价复算出原委托量。'
        if len(paired) > same_open:
            findings[0]['reason'] += f' 独立复核在 {len(paired)-same_open} 格验到委托量已在前一形成日固定，前视来自成交资格读取全天量价。'
        if paired:
            rejected = sum(c['legacy_opening_guard']['guard_reason_rejections'] for c in paired)
            flips = sum(c['legacy_opening_guard']['daily_fields_decisive_for_guard'] for c in paired)
            if rejected:
                findings[0]['reason'] += f' 去掉全日量价条件后，{rejected} 笔原守卫拒单中有 {flips} 笔改变。'
        checks = independent[sid]['finding_ids']
        for key in checks:
            if key in SELECTION_NOTES:
                findings[1]['reason'] += ' '+SELECTION_NOTES[key]
        badge = timing['badge']
        note = f'{len(affected)}/{len(cells)} 个比较已确认前视偏差。' if hard else timing['reason']
        if sid in green:
            note, bounded = former_green_findings(green[sid], cells, current, etf_orders)
            status, badge = 'audit_limited', '普通账已核 · 整体认证受限'
            findings[0].update(status='limited', reason=note)
            findings.extend(bounded)
        if status in ('unusable_hindsight_patching', 'unusable_survivor_exposed'):
            badge = '历史比较不可用 · 规则或谱系限制' if status == 'unusable_hindsight_patching' else '历史比较不可用 · 选池覆盖未证'
            note = f'{len(affected)}/{len(cells)} 个比较使用已曝光窗口与历史固定名册，同期退市和合并标的覆盖未核全。'
            findings[0]['reason'] = note
            if status == 'unusable_hindsight_patching':
                prior = next(e['historical_reaudit'] for e in timing['evidence'] if e.get('historical_reaudit'))
                rules = []
                codes = prior['U6'].get('literal_codes_in_frozen_formula') or []
                if codes:
                    rules.append('冻结公式具名使用 '+ '、'.join(codes)+'。')
                if prior['U7'].get('calendar_divergence'):
                    rules.append('原日历平移测试观察到目标变化。')
                if 'trend_targeted_patch_chain' in checks:
                    rules.append('原报告记下了本谱系读账后调整规则的经过。')
                rules.append('该历史谱系的原点名复核未通过。')
                findings.append(dict(label='历史规则复核', status='documented', reason=''.join(rules)))
        verdict = dict(usable=False if bad else True if status=='verified_debiased' else None,
                       status=status, severity='critical' if bad else 'success' if status=='verified_debiased' else 'warning',
                       badge=badge, short_reason=note, detail=note, findings=findings,
                       selection_finding=selection['selection_finding'],
                       independent_review_findings=checks,
                       affected_comparisons=affected, evidence_report=REPORT, codes=[])
        sample = min((e for e in timing['evidence'] if not affected or e['comparison_id'] in affected),
                     key=lambda e: (e.get('cohort') != 'continuous', e['comparison_id']))
        verdict['example'] = {k: sample[k] for k in ('comparison_id', 'result_sha256', 'account_id') if k in sample}
        withdrawn = sorted(cid for cid in cells if current[cid].get('record_status') == 'blocked'
                           and cells[cid]['status'] == 'completed')
        result[sid] = dict(item_id=item['item_id'], comparison_digest=comparison_digest(cells.values(),withdrawn=withdrawn),
                           withdrawn_comparisons=withdrawn, verdict=verdict)
        for cid in affected:
            c = cells[cid]
            if c['cohort'] == 'continuous' and status == 'unusable_hard_lookahead':
                errata.append(dict(lane=lane,item=item['item_id'],role=sid,comparison_id=cid,run_id=c['run_id'],
                                   result_ref={'sha256':expected[cid]},binding='exact_comparison',
                                   hard_lookahead_contaminated=True,hard_lookahead_status=timing['badge']))
    (folder/'certificates.json').write_text(json.dumps(
        dict(source_revision=scope['source_revision'], strategies=result, nomination_errata=errata),
        ensure_ascii=False,indent=1)+'\n',encoding='utf-8')


if __name__ == '__main__':
    for lane in REMAINING_LANES:
        publish(lane)
