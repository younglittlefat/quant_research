"""Correct a lane-wide pause whose evidence applies to candidate qualification."""
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-resume-exploration-v1'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status()
    state = before['state']
    handoff = ledger.handoff(compact=True)
    assert not OUT.exists() and state['lease'] is None and not handoff['pending_trials']
    assert handoff['mode'] == 'paused' and handoff['new_trials'] == 41
    reason = ('Correct the previous pause scope: existing candidates lack promotion evidence, '
              'but this does not establish a lane-wide research impasse. The user resumed '
              'the standing continuous-research objective. No currently identified framework '
              'failure prevents source discovery or development of genuinely distinct mechanisms.')
    next_action = ('Read exact legacy mechanism/source contracts and inspect existing source bytes '
                   'before any new design. Continue broad exploration in the same ledger; register '
                   'any required source-check allocation before calls. Keep all candidate-specific '
                   'closures, 1pp/80% development gates, future confirmation and execution qualification.')
    audit = {'status': 'exploration_resumed', 'goal_achieved': False,
             'reason': reason, 'next_action': next_action, 'handoff_before': handoff,
             'prior_goal_turn_classification': 'no_progress: explanation/read-only scope check only',
             'qualification_blockers_are_exploration_blockers': False,
             'new_candidate_certified': False, 'new_market_calls': 0,
             'authority': {'path': str(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
                           'sha256': file_hash(ROOT/'docs/adaptive-etf-data-ready-continuation.md')},
             'correction_of': {'path': str(ROOT/'reports/aer-qualification-pause.json'),
                               'sha256': file_hash(ROOT/'reports/aer-qualification-pause.json')},
             'limitations': ['No evidence that a new qualifying mechanism exists yet.',
                             'Existing sample, source and execution limitations remain unchanged.',
                             'No live trial or confirmation window is currently running.']}
    OUT.mkdir()
    write_json(OUT/'audit.json', audit)
    shutil.copy2(__file__, OUT/Path(__file__).name)
    bundle = CentralStore().freeze_tree(OUT)
    ledger.decide({'mode': 'broad_search', 'reason': reason, 'next_action': next_action,
                   'evidence_refs': [bundle]})
    after = ledger.status()['state']
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds', 'versions', 'active_version']:
        assert state[key] == after[key], key
    result = {'audit': audit, 'evidence_ref': bundle,
              'handoff': ledger.handoff(compact=True), 'state_preservation_checked': True}
    write_json(ROOT/'reports/aer-resume-exploration.json', result)
    print(result['handoff']['mode'], result['handoff']['ledger_sha256'])


if __name__ == '__main__':
    main()
