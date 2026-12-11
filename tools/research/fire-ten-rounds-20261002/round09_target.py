"""Read FIRE77 frozen target declarations and selection traces; no accounts run."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import sys
import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-09')
RUN = 'research-8f71cf0e948e4323b0b41952c98a1ba6'
OUT = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
DEST = REPORT / 'receipts/round-09/target-implementation-check.json'
KEYS = ['ordinal_joint_tail', 'investment_cash_book_gap', 'fairvalue_adjustment_discontinuity',
        'cash_tax_discontinuity', 'portfolio_annual_cash_floor']
assert not DEST.exists()
design = read_json(OUT / 'designs.json')
assert not design['targets_generated'] and not design['returns_observed']
family = design['research_policy']['common_statistical_family']
assert family['size'] == 5 and family['items'] == [f'FIRE77-{i:02}' for i in range(1, 6)]
for name, ref in design['research_policy'].items():
    if name.endswith('_ref'):
        assert file_hash(Path(ref['path'])) == ref['sha256'], name
proof = read_json(OUT / 'target-preflight.json')
source = pd.read_parquet(OUT / 'source-common-pool-v2.parquet').rename(columns={'formation_date': 'formation'})
parts = []
for key in KEYS[1:]:
    p = source[source.source_key.eq(key)].copy()
    if key == KEYS[1]:
        A = p.prior64_balance_total_assets
        C, S = p.cash76_c_recp_return_invest, p.cash76_invest_loss
        scores = {'candidate': -(C+S).abs()/A, 'control': C/A, 'parent': -S/A,
                  'extra': p.cash76_n_cashflow_act/A, 'gross': -(C.abs()+S.abs())/A}
    elif key == KEYS[2]:
        A = p.prior64_balance_total_assets
        scores = {'candidate': -(p.cash76_loss_fv_chg-p.prior77_cash76_loss_fv_chg).abs()/A,
                  'control': -p.cash76_loss_fv_chg.abs()/A, 'parent': -p.cash76_invest_loss.abs()/A,
                  'extra': p.cash76_n_cashflow_act/A}
    elif key == KEYS[3]:
        A = p.prior64_balance_total_assets
        scores = {'candidate': -(p.p_cash_c_paid_for_taxes-p.prior_p_cash_c_paid_for_taxes).abs()/A,
                  'control': -p.p_cash_c_paid_for_taxes/A,
                  'parent': -(p.p_cash_n_cashflow_act-p.prior_p_cash_n_cashflow_act).abs()/A,
                  'extra': p.p_cash_n_cashflow_act/A}
    else:
        x = p[['annual0', 'annual1', 'annual2']].to_numpy(float)
        scores = {'candidate': x.min(1), 'control': x.mean(1), 'parent': p.cash_min,
                  'extra': p.paid_yield_1y}
    for role, values in scores.items():
        p[role+'_raw'] = values
    p['key'] = key
    columns = ['key', 'formation', 'ts_code', 'industry', *[r+'_raw' for r in scores]]
    if key == KEYS[4]:
        columns += ['annual0', 'annual1', 'annual2']
    parts.append(p[columns])
# Price components only. This does not call a target compiler or account runner.
sys.path.insert(0, str(CHILD / 'tools/research' / RUN))
import policy
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a = FIRERound6(Context(policy.SNAPSHOTS, initial_cash=1e6))
f, ev, A, same, C = policy.load(a)
for day in a.evaluation_sessions[::60]:
    if day < pd.Timestamp('2022-07-06'):
        continue
    p, _ = policy.pool(KEYS[0], f, day, ev, a, A, same, C)
    p = p.copy()
    p['key'], p['formation'] = KEYS[0], day
    parts.append(p[['key', 'formation', 'ts_code', 'industry', 'candidate_raw', 'control_raw', 'parent_raw', 'extra_raw']])
detail = pd.concat(parts, ignore_index=True)
component_path = ROOT / 'artifacts/fire-ten-rounds-20261002/round09-frozen-source-components.parquet'
assert not component_path.exists()
detail.to_parquet(component_path, index=False)
rows, ties, interventions, greedy_records = [], [], {}, []
selections = 0
for i, key in enumerate(KEYS, 1):
    item, target = f'FIRE77-{i:02}', proof[f'FIRE77-{i:02}']
    start = '2022-07-06' if i == 1 else '2022-01-04'
    assert len(target['implementation']) == (6 if i == 2 else 5)
    assert target['native_slot_limit'] == 14 and not target['returns_observed']
    assert {n for z in target['positive_target_slot_counts'].values() for n in z.values()} == {12}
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
            differences = sum(set(x['selected']) != set(y['selected']) for x, y in zip(states['candidate'], states[role]))
            assert differences == target['target_interventions'][role]
            interventions[item][role] = differences
        role_ties = []
        for state in states[role]:
            assert len(state['selected']) == len(set(state['selected'])) == 10
            if state['warmup']:
                first = next(s for s in states['candidate'] if s['formation'] == state['formation'])
                assert state['selected'] == first['selected'] and not state['greedy_trace']
                continue
            p = detail[detail.key.eq(key) & detail.formation.eq(pd.Timestamp(state['formation']))]
            assert len(p) == state['source_pool'], (item, role, state['formation'])
            selected, counts = [], Counter()
            if key == KEYS[4] and role in ('candidate', 'reverse'):
                total, changed = np.zeros(3), 0
                for original in state['greedy_trace']:
                    remain = p[~p.ts_code.isin(selected)].copy()
                    remain = remain[remain.industry.map(counts).fillna(0).lt(2)].copy()
                    x = remain[['annual0', 'annual1', 'annual2']].to_numpy(float)
                    remain['primary'], remain['mean'] = (x+total).min(1), x.mean(1)
                    r = remain.sort_values(['primary', 'mean', 'ts_code'], ascending=[role == 'reverse', False, True]).iloc[0]
                    tied = remain[remain.primary.eq(r.primary)]
                    code_first = tied.sort_values('ts_code').iloc[0].ts_code
                    assert original['code'] == r.ts_code and original['primary'] == r.primary
                    assert original['mean_tiebreak'] == r['mean']
                    assert original['equal_primary_remaining'] == len(tied)
                    assert original['equal_primary_and_mean'] == int(tied['mean'].eq(r['mean']).sum())
                    assert original['code_first_without_mean'] == code_first
                    assert original['mean_changed_primary_tie'] == (code_first != r.ts_code)
                    np.testing.assert_array_equal(original['annual_before'], total)
                    total += r[['annual0', 'annual1', 'annual2']].to_numpy(float)
                    np.testing.assert_array_equal(original['annual_after'], total)
                    selected.append(r.ts_code)
                    counts[r.industry] += 1
                    changed += int(code_first != r.ts_code)
                assert selected == state['selected'] and len(selected) == 10
                greedy_records.append({'item': item, 'role': role, 'formation': state['formation'],
                                       'slots_checked': 10, 'mean_changed_primary_tie': changed})
            else:
                field = ('candidate' if role == 'reverse' else role) + '_raw'
                for r in p.sort_values([field, 'ts_code'], ascending=[role == 'reverse', True]).itertuples():
                    if counts[r.industry] >= 2:
                        continue
                    selected.append(r.ts_code)
                    counts[r.industry] += 1
                    if len(selected) == 10:
                        break
                assert selected == state['selected'], (item, role, state['formation'])
                scores = p.set_index('ts_code').loc[selected, field]
                assert scores.to_dict() == state['selected_main_scores']
                boundary = float(scores.max() if role == 'reverse' else scores.min())
                at = set(p.loc[p[field].eq(boundary), 'ts_code'])
                chosen = list(scores.index[scores.eq(boundary)])
                original = next(t for t in target['boundary_ties'] if t['role'] == role and t['formation'] == state['formation'])
                assert original['boundary'] == boundary and original['fullpool_at_score'] == len(at)
                assert original['selected_at_score'] == chosen and original['unselected_at_score'] == len(at-set(chosen))
                role_ties.append(original)
            selections += 1
        ties.append({'item': item, 'role': role, 'ordinary_rank_formations': len(role_ties),
                     'boundary_with_unselected_equal_score': sum(t['unselected_at_score'] > 0 for t in role_ties),
                     'maximum_full_pool_boundary_tie': max((t['fullpool_at_score'] for t in role_ties), default=0)})
assert len(rows) == 26 and selections == 432 and len(greedy_records) == 34
paths = [OUT / p for p in ('designs.json', 'target-preflight.json', 'feasibility.json', 'target-summary.json',
                          'immutable-definition-check.json', 'previous-assets-audit-v1.json')]
paths += [CHILD / 'reports' / RUN / p for p in ('plan.md', 'plan-status-before-targets.md', 'freeze-approval.json', 'parent-feedback.md')]
paths += [CHILD / 'tools/research' / RUN / p for p in ('study.py', 'policy.py', 'sources.py')]
refs = [reference(p) for p in paths] + [reference(component_path), reference(Path(__file__))]
s = CentralStore()
archive = s.archive_evidence(refs, ROOT)
s.resolve_many(r['sha256'] for r in refs)
body, revision = s.get('research_session', 'bank_fire_cashflow/' + RUN)
assert not body['comparisons'], 'First candidate must await this pre-return target check.'
write_json(DEST, {'run_id': RUN, 'checked_at': datetime.now(timezone.utc).isoformat(), 'session_revision': revision,
                 'status': 'passed', 'declarations_checked': rows, 'target_interventions': interventions,
                 'boundary_ties': ties, 'greedy_records': greedy_records,
                 'nonwarmup_selections_checked': selections, 'common_statistical_family': family,
                 'expected_role_references': [26, 31, 26, 26, 26], 'parent_backtests': 0,
                 'archive': archive, 'refs': refs, 'NAS_readback': True,
                 'limits': 'Source formulas and all selection ranks/traces read without executing targets or accounts. Financial/annual components independently calculated; price component uses frozen source implementation. Actual fills, participation, quantity slots and gross weights remain account checks. Greedy secondary mean effects are explicitly counted; no causal attribution from targets.'})
s.archive_evidence([reference(DEST)], ROOT)
s.resolve(reference(DEST)['sha256'])
print('FIRE77: 26 declarations, 432 active selections, 340 greedy slots verified; NAS passed.', flush=True)
