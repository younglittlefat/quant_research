"""Read FIRE76 frozen selections and implementation declarations; no accounts run."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-08')
RUN = 'research-31231ff314a84afaa4bb40fb610b9a4b'
OUT = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
DEST = REPORT / 'receipts/round-08/target-implementation-check.json'
KEYS = ['common_tail_coskeW', 'nonminor_mixed_payment', 'reported_working_cash',
        'deferred_tax_net_stability', 'inorganic_cash_budget']
assert not DEST.exists()
design = read_json(OUT / 'designs.json')
assert not design['targets_generated'] and not design['returns_observed']
family = design['research_policy']['common_statistical_family']
assert family['size'] == 5 and family['items'] == [f'FIRE76-{i:02}' for i in range(1, 6)]
for name, ref in design['research_policy'].items():
    if name.endswith('_ref'):
        assert file_hash(Path(ref['path'])) == ref['sha256'], name
proof = read_json(OUT / 'target-preflight.json')
source_ref = read_json(OUT / 'source-detail-audit.json')['source_pool_ref']
financial = pd.read_parquet(source_ref['path']).rename(columns={'formation_date':'formation'})
parts = []
for key in KEYS[1:]:
    p = financial[financial.key.eq(key)].copy()
    A = p.prior64_balance_total_assets
    if key == KEYS[1]:
        P = p.cash76_c_pay_dist_dpcp_int_exp; M = p.cash76_incl_dvd_profit_paid_sc_ms
        scores = {'candidate':(P-M)/A, 'control':P/A, 'parent':-M/A}
    elif key == KEYS[2]:
        W = p.cash76_decr_inventories + p.cash76_decr_oper_payable + p.cash76_incr_oper_payable
        scores = {'candidate':(p.cash76_im_net_cashflow_oper_act-W)/A,
                  'control':p.cash76_im_net_cashflow_oper_act/A, 'parent':-W/A, 'extra':p.cash76_net_profit/A}
    elif key == KEYS[3]:
        D = p.cash76_decr_def_inc_tax_assets; L = p.cash76_incr_def_inc_tax_liab
        scores = {'candidate':-(D+L).abs()/A,'control':-D.abs()/A,'parent':-L.abs()/A,'extra':p.cash76_n_cashflow_act/A}
    else:
        F = p.cash76_n_cashflow_act; M = p.cash76_n_disp_subs_oth_biz
        scores = {'candidate':(F-M)/A,'control':F/A,'parent':-M/A,'extra':(F-p.cash76_c_pay_acq_const_fiolta)/A}
    for role, values in scores.items():
        p[role+'_raw'] = values
    parts.append(p[['key','formation','ts_code','industry',*[role+'_raw' for role in scores]]])
# Only source components are recalculated for the price definition; no target
# compiler or account runner is called. Selection is independently read below.
import sys
sys.path.insert(0, str(CHILD / 'tools/research' / RUN))
import policy
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a = FIRERound6(Context(policy.SNAPSHOTS,initial_cash=1e6))
f, ev, A, same, C = policy.load(a)
for day in a.evaluation_sessions[::60]:
    if day < pd.Timestamp('2022-07-06'):
        continue
    p, state = policy.pool(KEYS[0], f, day, ev, a, A, same, C)
    p = p[['ts_code','industry','candidate_raw','control_raw','parent_raw','extra_raw']].copy()
    p['key'] = KEYS[0]; p['formation'] = day
    parts.append(p)
detail = pd.concat(parts, ignore_index=True)
component_path = ROOT / 'artifacts/fire-ten-rounds-20261002/round08-frozen-source-components.parquet'
assert detail.equals(pd.read_parquet(component_path)), 'Source scores changed since original check'
detail_ref = reference(component_path)
rows, ties, interventions = [], [], {}
selections = 0
for i, key in enumerate(KEYS, 1):
    item = f'FIRE76-{i:02}'
    target = proof[item]
    start = '2022-07-06' if i == 1 else '2022-01-04'
    role_count = 4 if i == 2 else 5
    assert len(target['implementation']) == role_count and target['native_slot_limit'] == 14
    assert {n for slots in target['positive_target_slot_counts'].values() for n in slots.values()} == {12}
    assert not target['returns_observed']
    states = target['formation_states']
    assert all(len(records) == 17 for records in states.values())
    interventions[item] = {}
    for role, declaration in target['implementation'].items():
        assert declaration['status'] == 'passed'
        d = declaration['declaration']
        assert d['version'] == 2 and d['signal_start'] == start
        assert d['participation'] == {'511010.SH': 'holding', '511260.SH': 'holding'}
        for code, weight in (('511010.SH', .35), ('511260.SH', .15)):
            assert all(v == weight for _, v in declaration['required_target_schedule'][code])
        rows.append({'item': item, 'role': role, 'signal_start': start,
                     'targets_sha256': declaration['targets_sha256'], 'receipt_sha256': declaration['receipt_sha256']})
        if role != 'candidate':
            differences = sum(set(a['selected']) != set(b['selected']) for a, b in zip(states['candidate'], states[role]))
            assert differences == target['target_interventions'][role]
            interventions[item][role] = differences
        role_ties = []
        for state in states[role]:
            assert len(state['selected']) == len(set(state['selected'])) == 10
            if state['warmup']:
                same = next(s for s in states['candidate'] if s['formation'] == state['formation'])
                assert state['selected'] == same['selected']
                continue
            formation = pd.Timestamp(state['formation'])
            p = detail[detail.key.eq(key) & detail.formation.eq(formation)]
            assert len(p) == state['source_pool']
            field = ('candidate' if role == 'reverse' else role) + '_raw'
            selected, counts = [], Counter()
            for row in p.sort_values([field, 'ts_code'], ascending=[role == 'reverse', True]).itertuples():
                if counts[row.industry] >= 2:
                    continue
                selected.append(row.ts_code)
                counts[row.industry] += 1
                if len(selected) == 10:
                    break
            assert selected == state['selected'], (item, role, state['formation'])
            scores = p.set_index('ts_code').loc[selected, field]
            assert scores.to_dict() == state['selected_main_scores']
            boundary = float(scores.max() if role == 'reverse' else scores.min())
            at = set(p.loc[p[field].eq(boundary), 'ts_code'])
            chosen = list(scores.index[scores.eq(boundary)])
            original = next(t for t in target['boundary_ties'] if t['role'] == role and t['formation'] == state['formation'])
            assert original['boundary'] == boundary
            assert original['fullpool_at_score'] == len(at)
            assert original['selected_at_score'] == chosen
            assert original['unselected_at_score'] == len(at - set(chosen))
            role_ties.append(original)
            selections += 1
        ties.append({'item': item, 'role': role, 'active_formations': len(role_ties),
                     'boundary_with_unselected_equal_score': sum(t['unselected_at_score'] > 0 for t in role_ties),
                     'maximum_full_pool_boundary_tie': max(t['fullpool_at_score'] for t in role_ties)})
assert len(rows) == 24 and selections == 398
paths = [OUT / p for p in ('designs.json', 'target-preflight.json', 'feasibility.json',
                          'history-supplement-originals.json', 'history-supplement-originals-v2.json', 'history-projection-read.json', 'base-cache-seed.json')]
supplement = read_json(OUT / 'history-supplement-originals-v2.json')
assert not supplement['unrecovered_v1_current_projections']
assert len(supplement['rows']) == 14
assert len({r['readback'] for r in supplement['rows']}) == 14
for r in supplement['preserved_v1']:
    assert file_hash(Path(r['preserved'])) == r['actual_sha256']
    paths.append(Path(r['preserved']))
for r in supplement['rows']:
    assert file_hash(Path(r['readback'])) == r['readback_sha256']
    paths.append(Path(r['readback']))
paths += [CHILD / 'reports' / RUN / p for p in ('plan.md', 'plan-clarification-v2.md', 'freeze-approval.json', 'process-deviations.md', 'history-projection-correction.md')]
paths += [CHILD / 'tools/research' / RUN / p for p in ('study.py', 'policy.py', 'sources.py')]
paths += [Path(__file__), Path(__file__).with_name('round08_target.py'), REPORT / 'receipts/round-08/target-implementation-stdout.txt', REPORT / 'receipts/round-08/final-direction-stdout.txt']
refs = [reference(p) for p in paths] + [source_ref, detail_ref]
s = CentralStore()
archive = s.archive_evidence(refs, ROOT)
s.resolve_many(r['sha256'] for r in refs)
body, revision = s.get('research_session', 'bank_fire_cashflow/' + RUN)
write_json(DEST, {
    'linked_correction':'Original 24/398 target checks passed but ancillary legacy current-projection path collisions failed SHA validation; original script/stdout/index preserved. This version reads distinct v2 projections, each matching original current-projection SHA, and retains unavailable historical bytes as unknown.',
    'run_id': RUN, 'checked_at': datetime.now(timezone.utc).isoformat(), 'session_revision': revision,
    'comparisons_registered_at_parent_read': len(body['comparisons']), 'status': 'passed',
    'declarations_checked': rows, 'target_interventions': interventions, 'boundary_ties': ties,
    'nonwarmup_selections_checked_from_frozen_components': selections,
    'common_statistical_family': family, 'expected_role_references': [26, 21, 26, 26, 26],
    'parent_backtests': 0, 'archive': archive, 'refs': refs, 'NAS_readback': True,
    'limits': 'Financial source components independently calculated from original-mapped pool; price source components re-evaluated from frozen code. Declared stable code tie order and industry caps re-read; no target compiler or account runner called. Target differences are not fills, releases or independent power. Actual participation remains an account check.'
})
s.archive_evidence([reference(DEST)], ROOT)
s.resolve(reference(DEST)['sha256'])
print('FIRE76: 24 frozen declarations, 398 nonwarmup selections and boundary ties checked; NAS passed.', flush=True)
