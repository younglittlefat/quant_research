"""Round8 runtime-only registration; never alters a completed research task."""
import argparse
from copy import deepcopy
from pathlib import Path

from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]


def refresh(lane):
    ledger = MySQLResearchLedger(lane, workspace=ROOT)
    state = ledger.status()['state']
    assert not state['lease'] and not any(t['status'] in ('planned', 'retryable', 'running')
                                        for t in state['trials'].values())
    old_number = state['active_version']
    old = deepcopy(state['versions'][old_number])
    current = runtime_identity()
    changed = sorted(k for k in set(current) | set(old['runtime'])
                     if current.get(k) != old['runtime'].get(k))
    output = ROOT/'reports/research-efficiency-round8/receipts'/f'{lane}-runtime-{old_number}.json'
    assert not output.exists()
    before = {'lane': lane, 'previous_version': old_number, 'previous_version_record': old,
              'changed_runtime_files': changed,
              'reason': 'Round8 coordination fixes; identical economic mandate; no research task reopened.'}
    write_json(output, before)
    ledger.store.archive_evidence([reference(output)], ROOT)
    if changed:
        ledger.revise({'mandate': deepcopy(old['mandate']), 'reason': before['reason'],
                       'authorization_ref': reference(ROOT/'reports/research-efficiency-round8/receipts/start.json')})
    updated = ledger.status()['state']
    new = updated['versions'][updated['active_version']]
    assert new['sha256'] == old['sha256'] and new['mandate'] == old['mandate']
    assert new['runtime'] == current
    preflight = ledger.preflight()
    write_json(output, {**before, 'current_version': updated['active_version'],
                        'same_economic_mandate_sha256': new['sha256'], 'preflight': preflight})
    ledger.store.archive_evidence([reference(output)], ROOT)
    print(lane, old_number, '->', updated['active_version'], preflight['status'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('lane')
    refresh(parser.parse_args().lane)
