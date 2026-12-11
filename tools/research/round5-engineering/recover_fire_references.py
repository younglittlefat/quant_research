"""Project the failed FIRE mandate's exact refs into main without name collisions."""
from copy import deepcopy
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_provider
from quant_research.continuity import session


root = Path(__file__).resolve().parents[3]
store = CentralStore()
ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=root, store=store)
before = ledger.status()
original = deepcopy(ledger.mandate(before['state']))
updated = deepcopy(original)
run = 'research-45483c7bfbbf429a84db1d2fe63ee8b1'
target = root / 'artifacts/research-sessions' / run / 'frozen-mandate-references'
target.mkdir(parents=True, exist_ok=True)
mapping = []


def project(value):
    if isinstance(value, dict):
        if isinstance(value.get('path'), str) and isinstance(value.get('sha256'), str):
            old = value['path']
            source = store.resolve(value['sha256'])
            destination = target / (value['sha256'] + '-' + Path(old).name)
            if not destination.exists():
                shutil.copyfile(source, destination)
            assert file_hash(destination) == value['sha256']
            value['path'] = str(destination)
            mapping.append({'old_path': old, 'new_path': str(destination), 'sha256': value['sha256']})
        for child in value.values():
            project(child)
    elif isinstance(value, list):
        for child in value:
            project(child)


def semantic(value):
    if isinstance(value, dict):
        return {k: semantic(v) for k, v in value.items()
                if not (k == 'path' and isinstance(value.get('sha256'), str))}
    if isinstance(value, list):
        return [semantic(v) for v in value]
    return value


project(updated)
assert semantic(updated) == semantic(original)
assert updated['statistics'] == original['statistics']
assert before['state']['mode'] == 'waiting_data' and not before['state']['lease'] and not before['state']['trials']
authorization = root / 'docs/research-efficiency-round5-requirements.md'
revision = ledger.revise({'mandate': updated,
    'reason': 'Exact frozen-reference projection after authorized worktree retirement: relative names collide with current main files. SHA bytes and all economic fields unchanged; no failed Base admission is relaxed. Bind retained failed mandate to main runtime; undeclared draft candidate features were never admitted or executed.',
    'authorization_ref': {'path': str(authorization), 'sha256': file_hash(authorization)}})
ledger.decide({'mode': 'waiting_data', 'reason': before['state']['next_reason'],
               'next_action': before['state']['next_action'], 'resume_condition': before['state']['resume_condition']})
session.prepare_session(ledger, resume=True, run_id=run)
state = ledger.status()['state']
for provider in [*ledger.mandate(state)['benchmarks'].values(), ledger.mandate(state)['qualification']]:
    verify_provider(provider, root)
body, path, body_revision = session.load_session(ledger)
progress = session.task_progress(ledger)
assert Path(body['timing_path']).is_file() and not progress['ready']
assert (progress['N'], progress['M'], progress['R']) == (0, 0, 0)
assert all(state[k] == before['state'][k] for k in ('used', 'confirmations', 'legacy_decisions', 'exposures', 'trials'))
result = {'run_id': run, 'status': 'recovered_on_main_but_research_incomplete',
          'first_after_retirement_check': 'verify_provider correctly rejected the relative shared provider path because main had different bytes; no fallback masked that conflict.',
          'mapping': mapping, 'semantic_contract_unchanged': True, 'runtime': 'main 8d32021 implementation',
          'used_confirmations_history_exposure_trials_unchanged': True,
          'active_version': state['active_version'], 'session_revision': body_revision,
          'revision': {k:v for k,v in revision.items() if k != 'state'},
          'providers_verified': True, 'clock_available_on_main': True,
          'N': 0, 'M': 0, 'R': 0, 'ready': False, 'mode': state['mode'],
          'lease': None, 'trials': 0, 'economic_execution_not_resumed': True,
          'base_preflight_and_original_contract_blockers_unchanged': True}
receipt = root / 'reports/research-efficiency-round5/receipts/fire-main-after-retirement.json'
write_json(receipt, result)
obj = store.stage_object(receipt)
store.register_objects([obj])
store.resolve(obj['sha256'])
key = 'bank_fire_cashflow/' + run + '/round5-main-frozen-reference-recovery'
revision = store.put('operational_review', key, result)
assert store.get('operational_review', key, revision) == (result, revision)
print({'refs': len(mapping), 'active_version': state['active_version'], 'mode': state['mode'],
       'providers_verified': True, 'ready': False})
