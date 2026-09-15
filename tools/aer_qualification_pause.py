"""Record a qualification impasse without running or relabeling a strategy."""
from pathlib import Path
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.workflow import counts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-qualification-pause-v1'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    snapshot = ledger.status(); state = snapshot['state']; mandate = ledger.mandate(state)
    before = ledger.handoff(compact=True); work = counts(state)
    assert state['lease'] is None and not before['pending_trials'] and not OUT.exists()
    assert before['new_trials'] == 41 and work['full_evaluations'] == 0
    assert state['confirmations'] == 0 and not work['reflection_missing']
    assert mandate['statistics']['min_sessions'] == 252
    assert mandate['criteria']['target_power'] == .8
    assert mandate['criteria']['minimum_meaningful_effect'] == .01
    assert not any(t.get('outcome', {}).get('status') in ['promising', 'review_ready']
                   for t in state['trials'].values())
    source = Path('D:/git/quant-research/artifacts/aer-execution-source-gate-v1')
    manifest = read_json(source/'artifact_bundle.json')
    digest = manifest['files']['result.json']['sha256']
    store = CentralStore()
    assert file_hash(source/'result.json') == digest
    archived = store.resolve(digest); assert file_hash(archived) == digest
    permission = read_json(archived)
    assert permission['permission_probe']['requests'][0]['status'] == 'permission_denied'
    development = []
    for trial_id, trial in state['trials'].items():
        stage = trial.get('stage', state.get('work_annotations', {}).get(trial_id, {}).get('stage'))
        if stage == 'development':
            finding = trial.get('outcome', {}).get('finding', {})
            development.append({'trial_id': trial_id, 'status': trial['status'],
                'outcome_status': trial.get('outcome', {}).get('status'),
                'finding_status': finding.get('status'),
                'plan_hash': trial['plan_hash'], 'evidence_refs': trial.get('outcome', {}).get('evidence_refs', []),
                'recorded_full_replay_permission': finding.get('full_candidate_replay_allowed')})
    reason = ('No currently admitted candidate can proceed to full evaluation or confirmation. '
        'The required >=252 preregistered future sessions have not been observed, and the available '
        '8000-point daily source lacks certified opening capacity; the actual minute probe was denied. '
        'Existing studied definitions and recovered source branches do not resolve these requirements.')
    resume = ('Resume when an independently distinct hypothesis has an actually complete, source-qualified '
        'input bundle under the user permission limit, or a specific missing source/state certificate is supplied '
        'with a verifiable consumption difference. Read exact historical definitions first. Replacement qualification '
        'still requires unchanged development/full/stress gates, future confirmation and actual execution evidence. '
        'A new sample must be observed after its eligible candidate is frozen; historical replay is not a substitute.')
    result = {'status': 'blocked_qualification', 'goal_achieved': False,
        'scope': 'Current admitted definitions and available source evidence; not proof that no better strategy can exist.',
        'reason': reason, 'resume_condition': resume, 'live_handoff_before': before,
        'statistics': mandate['statistics'], 'criteria': mandate['criteria'],
        'development_trials': development, 'opening_source_result_ref': {'path': str(archived), 'sha256': digest},
        'permission_result': permission, 'new_strategy': False, 'new_account': False,
        'new_data_calls': 0, 'candidate_return_computed': False, 'budget_reset': False,
        'remaining_research_plans': 7,
        'remaining_budget_note': 'Unused research plans are retained; no requirement to spend them on repeated or unsupported variants.',
        'waiting_process': None, 'counted_parent_note': 'Six recorded development parents are not six independently novel economic mechanisms.'}
    OUT.mkdir(); write_json(OUT/'audit.json', result); shutil.copy2(__file__, OUT/Path(__file__).name)
    bundle = store.freeze_tree(OUT)
    ledger.decide({'mode': 'paused', 'reason': reason, 'next_action': resume,
        'resume_condition': resume, 'evidence_refs': [bundle]})
    after = ledger.status()['state']; handoff = ledger.handoff(compact=True)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds', 'versions', 'active_version']:
        assert state[key] == after[key], 'Pause must not change '+key
    assert handoff['mode'] == 'paused' and handoff['lease'] is None and not handoff['pending_trials']
    write_json(ROOT/'reports/aer-qualification-pause.json', {'result': result,
        'evidence_ref': bundle, 'handoff': handoff, 'state_preservation_checked': True})
    print(json.dumps({'evidence_ref': bundle, 'handoff': handoff}, ensure_ascii=True))


if __name__ == '__main__':
    main()
