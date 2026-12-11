"""Read frozen FIRE74 target declarations and the zero-account preflight repair."""
from pathlib import Path
from datetime import datetime, timezone
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-06')
RUN = 'research-7afc15b58d80462b8ad047f3257504db'
OUT = CHILD / 'artifacts/research-sessions' / RUN
DEST = ROOT / 'reports/fire-ten-rounds-20261002/receipts/round-06/target-implementation-check.json'
assert not DEST.exists()
old, new = (read_json(OUT / p) for p in ('designs.json', 'designs-v2.json'))
assert old['experiments'] == new['experiments']
changed = [k for k in old['research_policy'] if old['research_policy'][k] != new['research_policy'][k]]
assert set(changed) == {'study_ref', 'plan_ref'}
assert new['targets_generated'] and not new['returns_observed']
family = new['research_policy']['common_statistical_family']
assert family['size'] == 5 and family['items'] == [f'FIRE74-{i:02}' for i in range(1, 6)]
proof = read_json(OUT / 'target-preflight.json')
rows = []
for item, target in proof.items():
    expected_start = '2022-07-06' if item in ('FIRE74-01', 'FIRE74-05') else '2022-01-04'
    expected_roles = 6 if item in ('FIRE74-01', 'FIRE74-05') else 4
    assert len(target['implementation']) == expected_roles and target['native_slot_limit'] == 14
    assert {n for slots in target['positive_target_slot_counts'].values() for n in slots.values()} == {12}
    assert not target['returns_observed']
    for role, declaration in target['implementation'].items():
        assert declaration['status'] == 'passed'
        d = declaration['declaration']
        assert d['version'] == 2 and d['signal_start'] == expected_start
        assert d['participation'] == {'511010.SH': 'holding', '511260.SH': 'holding'}
        for code, weight in (('511010.SH', .35), ('511260.SH', .15)):
            assert all(v == weight for _, v in declaration['required_target_schedule'][code])
        rows.append({'item': item, 'role': role, 'signal_start': expected_start,
                     'targets_sha256': declaration['targets_sha256'], 'receipt_sha256': declaration['receipt_sha256']})
assert len(rows) == 24
assert [proof[f'FIRE74-{i:02}']['target_interventions']['control'] for i in range(1, 6)] == [15, 5, 17, 17, 15]
paths = [OUT / p for p in ('designs.json', 'designs-v2.json', 'target-preflight.json')]
paths += [CHILD / 'reports' / RUN / p for p in ('plan.md', 'plan-v2.md', 'target-check-summary.json', 'receipts/preflight-correction.json')]
paths += [CHILD / 'tools/research' / RUN / p for p in ('study.py', 'study_v2.py', 'policy.py', 'sources.py')]
paths.append(Path(__file__))
refs = [reference(p) for p in paths]
s = CentralStore()
archive = s.archive_evidence(refs, ROOT)
s.resolve_many(r['sha256'] for r in refs)
body, revision = s.get('research_session', 'bank_fire_cashflow/' + RUN)
write_json(DEST, {
    'run_id': RUN, 'checked_at': datetime.now(timezone.utc).isoformat(), 'session_revision': revision,
    'comparisons_registered_at_parent_read': len(body['comparisons']), 'status': 'passed',
    'experiment_definitions_unchanged': True, 'changed_policy_keys': changed,
    'declarations_checked': rows, 'control_target_interventions': [15, 5, 17, 17, 15],
    'common_statistical_family': family, 'expected_role_references': [31, 21, 21, 21, 31],
    'parent_backtests': 0, 'archive': archive, 'refs': refs, 'NAS_readback': True,
    'limits': 'The child froze target evidence before accounts. Parent read occurred after first-item execution had started. Actual held quantities and participation remain account checks. FIRE74-02 fails the unchanged 12-target-intervention gate. Old failed private assertion and inaccurate inherited v2 stdout beforetargets wording remain; v2 metadata accurately records prior target exposure, zero account-return exposure.'
})
s.archive_evidence([reference(DEST)], ROOT)
s.resolve(reference(DEST)['sha256'])
print('FIRE74 24 frozen declarations and unchanged five definitions verified; target counts 15/5/17/17/15 retained.', flush=True)
