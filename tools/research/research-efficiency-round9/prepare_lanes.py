"""Sourced numbering correction and runtime refresh; no economic replay."""
from copy import deepcopy
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import REGISTRY

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT/'reports/research-efficiency-round9/receipts'


def main():
    dest = REPORT/'lane-preparation.json'
    assert not dest.exists(), 'Preserve original preparation receipt'
    store = CentralStore()
    history = read_json(REPORT/'numbering-before.json')
    store.archive_evidence([reference(REPORT/'numbering-before.json'), reference(REPORT/'start.json')], ROOT)
    rows = []
    for lane in REGISTRY:
        snapshot = next(r for r in history if r['lane'] == lane)
        ledger = MySQLResearchLedger(lane, workspace=ROOT)
        before = ledger.status()['state']
        assert not before['lease'] and not any(t['status'] in ('planned', 'retryable', 'running') for t in before['trials'].values())
        assert before['last_round'] == snapshot['last_round']
        numbers = [before['last_round']]
        refs = [reference(REPORT/'numbering-before.json')]
        for campaign in snapshot['campaigns']:
            plan = read_json(store.resolve(campaign['ref']['sha256']))
            assert plan['lane'] == lane and plan['round_number'] == campaign['round_number']
            assert all(e['round_number'] == plan['round_number'] for e in plan['experiments'])
            numbers.append(plan['round_number']); refs.append(campaign['ref'])
        high = max(numbers)
        if high > before['last_round']:
            ledger.import_history({'last_round': high, 'attempts': [], 'evidence_refs': refs,
                'reason': 'Round9: preserve native campaign historical round labels and raise central numbering high-water mark only; original tasks, attempts, exposures and qualifications unchanged.'})
        old = before['versions'][before['active_version']]
        if old['runtime'] != runtime_identity():
            ledger.revise({'mandate': deepcopy(old['mandate']),
                          'reason': 'Round9 shared task numbering and research guidance; identical economic mandate.',
                          'authorization_ref': reference(REPORT/'start.json')})
        after = ledger.status()['state']
        for name in ('used', 'exposures', 'confirmations', 'legacy_decisions', 'trials', 'external_trials', 'rounds'):
            assert after[name] == before[name], name
        assert ledger.mandate(after) == old['mandate']
        preflight = ledger.preflight()
        row = {'lane': lane, 'previous_last_round': before['last_round'], 'last_round': high,
               'next_new_task_round': ledger.handoff(compact=True)['next_round'],
               'original_task': snapshot['latest_task'], 'historical_campaigns': snapshot['campaigns'],
               'previous_version': before['active_version'], 'current_version': after['active_version'],
               'same_economic_mandate_sha256': old['sha256'], 'preflight': preflight,
               'original_economic_state_preserved': True}
        rows.append(row)
        print(lane, 'last', before['last_round'], '->', high, 'next', row['next_new_task_round'], flush=True)
    write_json(dest, {'lanes': rows, 'scope': 'Five real lane contracts and numbering inspected; no new research task or account created.'})
    store.archive_evidence([reference(dest)], ROOT)


if __name__ == '__main__':
    main()
