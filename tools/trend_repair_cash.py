"""Resolve the first research infrastructure failure without changing its hypothesis."""
from copy import deepcopy
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import run_trial

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'
OLD = 'TREND-CROSSASSET-17'
TRIAL = 'TREND-CROSSASSET-18'
DIRECTION = 'trend-crossasset-absolute-risk-repair'


def ref(path):
    return {'path': str(Path(path).resolve()), 'sha256': file_hash(path)}


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    assert TRIAL not in state['trials'], 'Inspect existing repair; never duplicate it'
    assert state['trials'][OLD]['outcome']['status'] == 'infrastructure_failure'
    runs = list((ledger.path.parent/'runs'/OLD).iterdir())
    assert len(runs) == 1
    bundle = CentralStore().freeze_tree(runs[0])
    receipt = {'failure': state['trials'][OLD]['outcome'], 'partial_account_bundle': bundle,
        'repair': 'The declared policy now records every numerical target including zeros; target audit checks the complete grid and explicit float arrays. Zero targets with no holdings do not request prelisting prices.',
        'strategy_changed': False, 'new_economic_mechanisms': 0,
        'test': '8 targeted tests passed, including full cash T+2 replay, prelisting zeros and tampered-target rejection.',
        'test_ref': ref(ROOT/'tests/test_trend_provider.py'),
        'bridge_ref': ref(ROOT/'tools/trend_provider.py')}
    write_json(OUT/'cash-target-repair.json', receipt)
    ledger.reflect({'trial_id': OLD,
        'observed': 'Candidate, Base and no-trend accounts were persisted; the cash account audit failed on an untyped empty target column. The complete fixed evaluation did not finish.',
        'explanation': receipt['repair'], 'next_action': 'Rerun identical economic hypothesis and controls with the repaired, frozen target recording contract.',
        'memory_application': 'Keep all partial accounts, the entire failed2400-second reservation and exposed sample. Infrastructure failure is not negative alpha.',
        'failure_boundary': 'No complete economic qualification exists for the failed attempt.',
        'asset_attribution': 'Pending complete evaluation; no asset ranking used to repair code.',
        'regime_attribution': 'Pending complete evaluation; no period selection.',
        'bad_windows': 'Not adjudicated after incomplete cash-control audit.',
        'concentration': 'Frozen risk and target caps unchanged.',
        'information_clock': '252/63 session T-close inputs and next-open queue unchanged.',
        'control_findings': 'Cash control must remain an actual audited account; missing target type is implementation-only.',
        'learning_refs': [ref(OUT/'cash-target-repair.json')]})
    old_mandate = ledger.mandate(state)
    mandate = deepcopy(old_mandate)
    new_bridge = ref(ROOT/'tools/trend_provider.py')
    mandate['benchmarks']['deployed']['entrypoint'] = new_bridge
    mandate['benchmarks']['deployed']['reference_refs'].append(ref(OUT/'cash-target-repair.json'))
    assert mandate['statistics'] == old_mandate['statistics'] and mandate['criteria'] == old_mandate['criteria']
    write_json(OUT/'mandate-v3.json', mandate)
    ledger.revise({'mandate': mandate, 'authorization_ref': mandate['requirements_ref'],
        'reason': 'Typed zero-target recording repair only. Source gate, cash/share engine, criteria, statistical budget, Base decisions and cumulative failures unchanged.'})
    old_direction = state['directions'][state['trials'][OLD]['direction_id']]
    direction = {k: deepcopy(old_direction[k]) for k in ['mechanism','difference','scope','data_status','first_falsifier','priority_reason','memory_query','memory_application']}
    direction.update(direction_id=DIRECTION, parent_mechanism=state['trials'][OLD]['direction_id'],
        reopening={'reason': 'Same economic hypothesis after a typed-target infrastructure repair.', 'evidence_refs': [ref(OUT/'cash-target-repair.json')]})
    ledger.direction(direction)
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Eight account/target tests pass; repair preserves economic rules and all failures.',
        'next_action': 'Complete the unchanged economic comparison and inspect its attribution.'})
    plan = read_json(OUT/'first-economic-plan.json')
    plan['trial_id'] = TRIAL; plan['direction_id'] = DIRECTION
    for provider in [plan['candidate'], *plan['controls'].values()]:
        provider['config']['bridge_ref'] = new_bridge
        provider['dependencies'] = [new_bridge if Path(r['path']).name == 'trend_provider.py' else r for r in provider['dependencies']]
    plan.update(repair_of=OLD, repair_reason=receipt['repair'], repair_refs=[ref(OUT/'cash-target-repair.json')])
    plan['data_refs'].append(ref(OUT/'cash-target-repair.json'))
    plan['selection_card']['observations']['outcomes_seen_at_registration'] = 'Same initial preregistration; partial execution accounts retained from failed17, no formula or threshold selection.'
    write_json(OUT/'repaired-economic-plan.json', plan)
    ledger.plan(plan)
    print('Infrastructure repair registered; same economic mechanism and fixed thresholds.', flush=True)
    result = run_trial(ledger, TRIAL, owner='trend-continuous')
    write_json(OUT/'repaired-economic-run-result.json', result)
    print('Repaired candidate trial resolved.', flush=True)


if __name__ == '__main__':
    main()
