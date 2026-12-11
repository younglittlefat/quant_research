"""Link first candidate's frozen target probe to the revised probe code before trial registration."""
from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
ROOT = Path.cwd().resolve()
RUN = 'research-d7b0812e5f544f8b8b2f8082bfcf3264'
ART = ROOT / 'artifacts/research-sessions' / RUN
CODE = ROOT / 'tools/research' / RUN
folder = ART / 'candidates' / 'AER239-01'
assert not (folder / 'evaluation').exists()
original = read_json(folder / 'plan-input-before-probe-revision.json')
current = read_json(folder / 'plan-input.json')
assert original == current
old = [x for x in current['data_refs'] if Path(x['path']) == CODE / 'probe.py']
assert len(old) == 1
new = session.reference(CODE / 'probe.py')
assert old[0]['sha256'] != new['sha256']
current['data_refs'] = [new if x is old[0] else x for x in current['data_refs']]
current['data_refs'].append(session.reference(folder / 'plan-input-before-probe-revision.json'))
write_json(folder / 'plan-input.json', current)
write_json(folder / 'probe-code-link-correction.json', {
    'reason': 'Probe code changed only to continue other candidates after target-only AER239-02 rejection; AER239-01 target, source and economic formula unchanged.',
    'old_probe_ref': old[0], 'new_probe_ref': new,
    'old_plan_ref': session.reference(folder / 'plan-input-before-probe-revision.json'),
    'new_plan_ref': session.reference(folder / 'plan-input.json'),
    'candidate_accounts': 0, 'candidate_returns_seen': False,
})
print('AER239-01 pretrial probe-code reference corrected; original retained')