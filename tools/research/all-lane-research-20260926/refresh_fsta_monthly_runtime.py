"""Bind the exact native FSTA month-end schedule without changing economic contracts."""
from copy import deepcopy
from pathlib import Path

from quant_research.adapters.storage import write_json, read_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import REGISTRY

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'reports/all-lane-research-20260926/receipts/fsta-monthly-runtime.json'
assert not OUT.exists()
current = runtime_identity()
previous = read_json(ROOT/'reports/all-lane-research-20260926/receipts/implementation-calendar-runtime.json')['runtime_identity']
rows = []
for lane in REGISTRY:
    ledger = MySQLResearchLedger(lane, workspace=ROOT)
    before = ledger.status()['state']
    old = before['versions'][before['active_version']]
    assert old['runtime'] == previous
    assert not before['lease'] and not any(t['status'] in ('planned', 'retryable', 'running')
                                          for t in before['trials'].values())
    changed = sorted(k for k in set(current) | set(old['runtime']) if current.get(k) != old['runtime'].get(k))
    assert changed == ['continuity/implementation.py'], changed
    authorization = reference(ROOT / 'reports/all-lane-research-20260926/fsta-monthly-fix.md')
    ledger.store.archive_evidence([authorization], ROOT)
    ledger.revise({'mandate': deepcopy(old['mandate']),
                   'reason': 'Validate FSTA original exact month-end dates instead of treating nominal 21 sessions as a fixed interval; source, economics and scientific gates unchanged.',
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
    print(lane, 'same economic contract; boundary-check runtime refreshed', flush=True)
write_json(OUT, {'lanes': rows, 'previous_runtime_identity': previous, 'runtime_identity': current,
                 'scope': 'FSTA9 continues its existing zero-account task. AER224, FIRE48, Trend61 and Equity56 closed records stay unchanged. No account replay or production change.'})
ledger.store.archive_evidence([reference(OUT), reference(Path(__file__).resolve())], ROOT)
ledger.store.resolve_many(r['sha256'] for r in (reference(OUT), reference(Path(__file__).resolve())))
