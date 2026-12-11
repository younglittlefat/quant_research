"""Reuse the existing account audit and add Round9 task/candidate numbering."""
import argparse
import importlib.util
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT/'reports/research-efficiency-round9/receipts'


def audit(lane, run_id):
    # The prior parent audit reads actual normal candidate/Base tables, compares
    # metrics and checks every table's NAS hash; it never replays strategies.
    path = ROOT/'tools/research/research-efficiency-round8/audit.py'
    spec = importlib.util.spec_from_file_location('round8_parent_audit', path)
    prior = importlib.util.module_from_spec(spec); spec.loader.exec_module(prior)
    prior.REPORT = REPORT
    prior.audit(lane, run_id)
    store = CentralStore()
    body, revision = store.get('research_session', lane+'/'+run_id)
    ledger = MySQLResearchLedger(lane, workspace=ROOT)
    state = ledger.status()['state']
    assert body['round_key'] == 'task:'+run_id
    assert state['rounds'][body['round_key']] == body['round_number']
    assert not state['lease'] and not any(t['status'] in ('planned', 'retryable', 'running') for t in state['trials'].values())
    identities = []
    for comparison in body['comparisons']:
        if comparison.get('trial_id'):
            trial = state['trials'][comparison['trial_id']]
            assert trial['round_key'] == body['round_key']
            assert trial['experiment']['round_number'] == body['round_number']
            identities.append({'candidate': comparison['candidate_id'], 'round_number': trial['experiment']['round_number']})
    for row in body['campaigns']:
        plan = read_json(store.resolve(row['plan_ref']['sha256']))
        assert plan['round_number'] == body['round_number']
        for experiment in plan['experiments']:
            assert experiment['round_number'] == body['round_number']
            identities.append({'candidate': experiment['item_id'], 'round_number': experiment['round_number']})
    assert len({r['candidate'] for r in identities}) >= 5
    closeout = read_json(store.resolve(body['closeout_ref']['sha256']))
    result = read_json(store.resolve(closeout['result_ref']['sha256']))
    assert result['round_number'] == body['round_number'] and result['round_key'] == body['round_key']
    output = REPORT/(lane+'-round-numbering.json')
    assert not output.exists()
    write_json(output, {'lane': lane, 'run_id': run_id, 'session_revision': revision,
                        'round_key': body['round_key'], 'round_number': body['round_number'],
                        'candidates': identities, 'next_new_task_round': ledger.handoff(compact=True)['next_round'],
                        'status': 'passed', 'scope': 'Numbering and account evidence; semantic selection quality reviewed separately.'})
    store.archive_evidence([reference(output)], ROOT)
    print(lane, 'all new candidates use research round', body['round_number'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('lane'); parser.add_argument('run_id')
    args = parser.parse_args(); audit(args.lane, args.run_id)
