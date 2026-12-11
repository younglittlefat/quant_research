"""Record the real FIRE snapshot fix without restarting any research task."""
from copy import deepcopy
from pathlib import Path

from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import REGISTRY

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'reports/research-efficiency-round10/receipts/fire-snapshot-runtime.json'
assert not OUT.exists()
rows = []
for lane in REGISTRY:
    ledger = MySQLResearchLedger(lane, workspace=ROOT)
    before = ledger.status()['state']
    old = before['versions'][before['active_version']]
    assert not before['lease'] and not any(t['status'] in ('planned','retryable','running') for t in before['trials'].values())
    authorization = reference(ROOT/'docs/research-efficiency-round10-requirements.md')
    ledger.store.archive_evidence([authorization], ROOT)
    ledger.revise({'mandate':deepcopy(old['mandate']),
        'reason':'Round10 actual FIRE acceptance found membership in stocks snapshot, not FIRE price snapshot; fix read location only.',
        'authorization_ref':authorization})
    after = ledger.status()['state']
    assert ledger.mandate(after) == old['mandate']
    for key in ('last_round','used','exposures','confirmations','legacy_decisions','trials','external_trials','rounds'):
        assert after[key] == before[key], key
    preflight = ledger.preflight(); assert preflight['status'] == 'passed'
    rows.append({'lane':lane,'previous_version':before['active_version'],'version':after['active_version'],
        'same_economic_mandate_sha256':old['sha256'],'preflight':preflight,'preserved_economic_state':True})
    print(lane, 'runtime fixed; economic state preserved', flush=True)
tests = Path('D:/git/quant-research-r10-dev/artifacts/research-efficiency-round10/fire-snapshot-fix-passed.xml')
refs = [reference(tests), reference(ROOT/'src/quant_research/continuity/implementation.py'),
        reference(ROOT/'tests/test_research_evolution.py')]
ledger.store.archive_evidence(refs,ROOT)
ledger.store.resolve_many(r['sha256'] for r in refs)
write_json(OUT, {'lanes':rows,'runtime_identity':runtime_identity(),'test_refs':refs,'tests_passed':25,
    'initial_test_command_error':'First invocation used nonexistent tests/test_fire_references.py; no tests ran. Correct files yielded 25 passed.',
    'scope':'Snapshot read location only; completed Trend58 keeps its original runtime and accounts; active FIRE45 must continue the same task under this runtime.'})
ledger.store.archive_evidence([reference(OUT)],ROOT)
