"""Read FIRE75 frozen selections and implementation declarations; no accounts run."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-07')
RUN = 'research-4f336a16ee924bf885421c11ba8b3b7d'
OUT = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
DEST = REPORT / 'receipts/round-07/target-implementation-check.json'
KEYS = ['sign_transition_entropy', 'accounting_consumption_cash',
        'partial_industry_loading', 'zero_price_change', 'noncash_reconciliation_residual']
assert not DEST.exists()
design = read_json(OUT / 'designs.json')
assert not design['targets_generated'] and not design['returns_observed']
family = design['research_policy']['common_statistical_family']
assert family['size'] == 5 and family['items'] == [f'FIRE75-{i:02}' for i in range(1, 6)]
for name, ref in design['research_policy'].items():
    if name.endswith('_ref'):
        assert file_hash(Path(ref['path'])) == ref['sha256'], name
proof = read_json(OUT / 'target-preflight.json')
source_ref = read_json(OUT / 'source-audit-v2.json')['detail_ref']
detail_ref = read_json(OUT / 'source-components.json')['detail_ref']
source = pd.read_parquet(source_ref['path'])
detail = pd.read_parquet(detail_ref['path'])
detail = detail.merge(source[['key', 'formation', 'ts_code', 'industry']],
                      on=['key', 'formation', 'ts_code'], validate='one_to_one')
rows, ties, interventions = [], [], {}
selections = 0
for i, key in enumerate(KEYS, 1):
    item = f'FIRE75-{i:02}'
    target = proof[item]
    start = '2022-07-06' if i in (1, 3, 4) else '2022-01-04'
    role_count = 6 if i in (1, 5) else 5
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
assert len(rows) == 27 and selections == 427
paths = [OUT / p for p in ('designs.json', 'target-preflight.json', 'feasibility.json',
                          'source-compact.json', 'source-compact-v2.json')]
paths += [CHILD / 'reports' / RUN / p for p in ('plan.md', 'plan-clarification.md', 'freeze-approval.json')]
paths += [CHILD / 'tools/research' / RUN / p for p in ('study.py', 'policy.py', 'sources.py')]
paths += [Path(__file__), ROOT / 'artifacts/fire-ten-rounds-20261002/round07-direction.stdout.txt']
refs = [reference(p) for p in paths] + [source_ref, detail_ref]
s = CentralStore()
archive = s.archive_evidence(refs, ROOT)
s.resolve_many(r['sha256'] for r in refs)
body, revision = s.get('research_session', 'bank_fire_cashflow/' + RUN)
write_json(DEST, {
    'run_id': RUN, 'checked_at': datetime.now(timezone.utc).isoformat(), 'session_revision': revision,
    'comparisons_registered_at_parent_read': len(body['comparisons']), 'status': 'passed',
    'declarations_checked': rows, 'target_interventions': interventions, 'boundary_ties': ties,
    'nonwarmup_selections_checked_from_frozen_components': selections,
    'common_statistical_family': family, 'expected_role_references': [31, 26, 26, 26, 31],
    'parent_backtests': 0, 'archive': archive, 'refs': refs, 'NAS_readback': True,
    'limits': 'Only source component values, declared stable code tie order and industry caps are re-read; no targets or accounts are regenerated. Target differences are not fills, releases or independent power. Actual participation remains an account check.'
})
s.archive_evidence([reference(DEST)], ROOT)
s.resolve(reference(DEST)['sha256'])
print('FIRE75: 27 frozen declarations, 427 nonwarmup selections and boundary ties checked; NAS passed.', flush=True)
