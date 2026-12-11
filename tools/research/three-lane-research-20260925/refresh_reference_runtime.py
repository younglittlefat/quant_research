"""Bind the reference-roundoff verification fix without changing economic contracts."""
from copy import deepcopy
from pathlib import Path

from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import REGISTRY

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'reports/three-lane-research-20260925/receipts/reference-roundoff-runtime.json'
assert not OUT.exists()
current = runtime_identity()
rows = []
for lane in REGISTRY:
    ledger = MySQLResearchLedger(lane, workspace=ROOT)
    before = ledger.status()['state']
    old = before['versions'][before['active_version']]
    assert not before['lease'] and not any(t['status'] in ('planned', 'retryable', 'running')
                                          for t in before['trials'].values())
    changed = sorted(k for k in set(current) | set(old['runtime']) if current.get(k) != old['runtime'].get(k))
    assert changed == ['continuity/reference_delivery.py'], changed
    authorization = reference(ROOT / 'reports/three-lane-research-20260925/reference-roundoff-fix.md')
    ledger.store.archive_evidence([authorization], ROOT)
    ledger.revise({'mandate': deepcopy(old['mandate']),
                   'reason': 'Identical reference account hashes exposed annualization roundoff; allow only machine epsilon when rebuilding archived review metrics.',
                   'authorization_ref': authorization})
    after = ledger.status()['state']
    new = after['versions'][after['active_version']]
    assert ledger.mandate(after) == old['mandate'] and new['sha256'] == old['sha256']
    assert new['runtime'] == current
    for key in ('last_round', 'used', 'exposures', 'confirmations', 'legacy_decisions',
                'trials', 'external_trials', 'rounds'):
        assert after[key] == before[key], key
    preflight = ledger.preflight()
    assert preflight['status'] == 'passed'
    rows.append({'lane': lane, 'previous_version': before['active_version'],
                 'version': after['active_version'], 'same_economic_mandate_sha256': old['sha256'],
                 'changed_runtime_files': changed, 'preflight': preflight, 'economic_state_preserved': True})
    print(lane, 'same economic contract; reference-only runtime refreshed', flush=True)
write_json(OUT, {'lanes': rows, 'runtime_identity': current,
                 'scope': 'FIRE47 continues its existing task. AER223 completed record is unchanged. Trend60 starts under this runtime. No account replay or production change.'})
ledger.store.archive_evidence([reference(OUT), reference(Path(__file__).resolve())], ROOT)
ledger.store.resolve_many(r['sha256'] for r in (reference(OUT), reference(Path(__file__).resolve())))
