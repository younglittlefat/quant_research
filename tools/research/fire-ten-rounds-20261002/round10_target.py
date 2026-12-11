"""Verify FIRE78 frozen source formulas and actual selections, without account replay."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-10')
RUN = 'research-9e612f98ed274f5db0bd9bc6ecc9b501'
OUT = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
DEST = REPORT / 'receipts/round-10/target-implementation-check.json'
DETAIL = ROOT / 'artifacts/fire-ten-rounds-20261002/round10-target-selection-check.json'
assert not DEST.exists() and not DETAIL.exists()
store = CentralStore()
body, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
assert body['status'] == 'active' and not body['comparisons']
design = read_json(OUT / 'designs.json')
assert not design['targets_generated'] and not design['returns_observed']
family = design['research_policy']['common_statistical_family']
assert family['size'] == 5 and family['items'] == [f'FIRE78-{i:02}' for i in range(1, 6)]
for name, ref in design['research_policy'].items():
    if name.endswith('_ref'):
        assert file_hash(Path(ref['path'])) == ref['sha256'], name
proof = read_json(OUT / 'target-preflight.json')
assert set(proof) == set(family['items'])
sys.path.insert(0, str(CHILD / 'tools/research' / RUN))
import sources
a = FIRERound6(Context(sources.SNAPSHOTS, initial_cash=1e6))
f, ev, C, O, U, same = sources.load(a)
records, declarations, interventions, greedy_records, tie_records = [], [], {}, [], []

def moments(values, mask):
    n = mask.sum(0)
    mean = np.sum(np.where(mask, values, 0), axis=0) / n
    centered = np.where(mask, values - mean, 0)
    return np.sum(centered**2, axis=0) / n, centered

for i, key in enumerate(sources.KEYS, 1):
    item = f'FIRE78-{i:02}'
    t = proof[item]
    roles = ['candidate', 'control', 'parent', 'extra'] + (['risk'] if i == 5 else []) + ['reverse']
    assert set(t['implementation']) == set(roles)
    assert t['native_slot_limit'] == 14 and not t['returns_observed']
    assert {n for z in t['positive_target_slot_counts'].values() for n in z.values()} == {10}
    expected_start = '2022-09-29' if i == 1 else ('2022-01-04' if i == 4 else '2022-07-06')
    states = t['formation_states']
    assert all(len(states[r]) == 17 for r in roles)
    interventions[item] = {}
    for role in roles:
        check = t['implementation'][role]
        d = check['declaration']
        assert check['status'] == 'passed' and d['version'] == 2 and d['signal_start'] == expected_start
        assert d['participation'] == {'511010.SH': 'holding', '511260.SH': 'holding'}
        for code, weight in [('511010.SH', .25), ('511260.SH', .15)]:
            assert all(v == weight for _, v in check['required_target_schedule'][code])
        declarations.append({'item': item, 'role': role, 'signal_start': expected_start,
                             'targets_sha256': check['targets_sha256'], 'receipt_sha256': check['receipt_sha256']})
        if role != 'candidate':
            diff = sum(set(x['selected']) != set(y['selected']) for x, y in zip(states['candidate'], states[role]))
            assert diff == t['target_interventions'][role]
            interventions[item][role] = diff

    for j, day in enumerate(a.evaluation_sessions[::60]):
        p, z, info = sources.eligible(f, day, ev, a, C, O, U, same, key)
        p = p.copy()
        if info['warmup']:
            scores = {r: p.paid_yield_1y.to_numpy() for r in roles if r != 'reverse'}
        elif i == 1:
            var, centered = moments(z['return'], z['valid'])
            b = z['bondreturns'] @ np.array([.25, .15])
            bc = b - b.mean()
            scores = {'candidate': -var, 'control': -var, 'parent': -var,
                      'extra': -np.mean(centered * bc[:, None], axis=0)}
        elif i == 2:
            values = z['gap'][1:]
            mask, events = z['pairs'], z['events']
            gv, _ = moments(values, mask)
            scores = {'candidate': np.sum(np.where(events, values, 0), axis=0) / events.sum(0),
                      'control': np.sum(np.where(mask, values, 0), axis=0) / mask.sum(0),
                      'parent': events.sum(0) / mask.sum(0), 'extra': -gv}
        elif i == 3:
            values = z['return'][1:]
            vn, _ = moments(values, z['negative']); vp, _ = moments(values, z['positive'])
            vu, _ = moments(values, z['negative'] | z['positive'])
            scores = {'candidate': -vn + vp, 'control': -vn, 'parent': vp, 'extra': -vu}
        elif i == 4:
            scores = {'candidate': -p.balance78_goodwill / p.balance78_total_assets,
                      'control': -p.balance78_intan_assets / p.balance78_total_assets,
                      'parent': p.cash76_n_cashflow_act / p.prior64_balance_total_assets,
                      'extra': p.paid_yield_1y}
        else:
            var, centered = moments(z['return'], z['valid'])
            m4 = np.sum(centered**4, axis=0) / z['valid'].sum(0)
            scores = {'candidate': -m4 / var**2, 'control': -var, 'parent': -m4,
                      'extra': var, 'risk': -np.max(np.abs(centered), axis=0) / np.sqrt(var)}
        for role, values in scores.items():
            p[role + '_raw'] = np.asarray(values)
        for role in roles:
            state = states[role][j]
            assert pd.Timestamp(state['formation']) == day and state['source_pool'] == len(p)
            assert state['warmup'] == info['warmup']
            assert len(state['selected']) == len(set(state['selected'])) == 8
            selected, counts = [], Counter()
            if i == 1 and not info['warmup'] and role in ('candidate', 'parent', 'reverse'):
                aggregate = bc.copy() if role != 'parent' else np.zeros(len(bc))
                trace = state['greedy_trace']
                assert len(trace) == 8
                for step, original in enumerate(trace, 1):
                    eligible_indices = np.array([n for n, row in enumerate(p.itertuples()) if row.ts_code not in selected and counts[row.industry] < 2])
                    objective = np.mean((aggregate[:, None] + .0625 * centered[:, eligible_indices])**2, axis=0)
                    q = pd.DataFrame({'position': eligible_indices, 'ts_code': p.iloc[eligible_indices].ts_code.to_numpy(), 'objective': objective})
                    best = q.sort_values(['objective', 'ts_code'], ascending=[role != 'reverse', True]).iloc[0]
                    idx = int(best.position); row = p.iloc[idx]
                    assert original['slot'] == step and original['ts_code'] == row.ts_code
                    assert abs(original['primary'] - best.objective) < 1e-14
                    assert original['equal_primary'] == int(q.objective.eq(best.objective).sum())
                    assert abs(original['variance_before'] - np.mean(aggregate**2)) < 1e-14
                    aggregate += .0625 * centered[:, idx]
                    assert abs(original['variance_after'] - np.mean(aggregate**2)) < 1e-14
                    selected.append(row.ts_code); counts[row.industry] += 1
                assert selected == state['selected']
                greedy_records.append({'item': item, 'role': role, 'formation': str(day.date()), 'slots': 8,
                                       'last_objective': float(np.mean(aggregate**2)), 'ties': sum(r['equal_primary'] > 1 for r in trace)})
            else:
                field = ('candidate' if role == 'reverse' or info['warmup'] else role) + '_raw'
                for row in p.sort_values([field, 'ts_code'], ascending=[role == 'reverse' and not info['warmup'], True]).itertuples():
                    if counts[row.industry] >= 2:
                        continue
                    selected.append(row.ts_code); counts[row.industry] += 1
                    if len(selected) == 8:
                        break
                assert selected == state['selected'], (item, role, str(day.date()))
                vals = p.set_index('ts_code').loc[selected, field]
                np.testing.assert_allclose(vals.to_numpy(), [state['selected_main_scores'][code] for code in selected], rtol=1e-12, atol=1e-14)
                assert not state['greedy_trace']
                if not info['warmup']:
                    boundary = float(vals.max() if role == 'reverse' else vals.min())
                    at = set(p.loc[p[field].eq(boundary), 'ts_code'])
                    chosen = list(vals.index[vals.eq(boundary)])
                    original = next(r for r in t['boundary_ties'] if r['role'] == role and r['formation'] == str(day.date()))
                    assert original['boundary'] == boundary and original['fullpool_at_score'] == len(at)
                    assert original['selected_at_score'] == chosen and original['unselected_at_score'] == len(at - set(chosen))
                    tie_records.append({'item': item, 'role': role, 'formation': str(day.date()), 'boundary_tie_size': len(at), 'unselected_equal_score': len(at - set(chosen))})
            records.append({'item': item, 'role': role, 'formation': str(day.date()), 'warmup': info['warmup'],
                            'selected': selected, 'industry_max': max(counts.values()), 'source_pool': len(p)})
    print(item, len(roles), 'declarations; selections and ties checked;', interventions[item], flush=True)

assert len(declarations) == 26 and len(records) == 442
assert sum(not r['warmup'] for r in records) == 395
assert len(greedy_records) == 42 and sum(r['slots'] for r in greedy_records) == 336
paths = [OUT / n for n in ('designs.json', 'target-preflight.json', 'feasibility.json')]
paths += [CHILD / 'reports' / RUN / n for n in ('plan.md', 'freeze-approval.json', 'parent-feedback.md')]
paths += [CHILD / 'tools/research' / RUN / n for n in ('study.py', 'policy.py', 'sources.py')]
refs = [reference(p) for p in paths] + [reference(Path(__file__))]
write_json(DETAIL, {'run_id': RUN, 'records': records, 'greedy_records': greedy_records, 'tie_records': tie_records, 'refs': refs,
                   'scope': 'Original source masks reused; formulas, rank order, raw-code ties, industry limits and each greedy objective reconstructed without compiling targets or executing accounts.'})
refs.append(reference(DETAIL))
archive = store.archive_evidence(refs, ROOT)
store.resolve_many(r['sha256'] for r in refs)
current, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
assert not current['comparisons']
write_json(DEST, {'run_id': RUN, 'session_revision': revision, 'checked_at': datetime.now(timezone.utc).isoformat(),
                 'status': 'passed', 'declarations_checked': declarations, 'target_interventions': interventions,
                 'all_selections_checked': len(records), 'nonwarmup_selections_checked': 395,
                 'greedy_slots_checked': 336, 'expected_role_references': [26, 26, 26, 26, 31],
                 'common_statistical_family': family, 'archive': archive, 'refs': refs,
                 'parent_backtests': 0, 'NAS_readback': True,
                 'limits': 'Targets are not fills, source publications or independent power; actual participation, quantity slots, weights and cash remain account checks.'})
store.archive_evidence([reference(DEST)], ROOT)
store.resolve(reference(DEST)['sha256'])
print('FIRE78 target review passed: 26 declarations, 442 selections, 336 greedy slots; NAS verified.', flush=True)
