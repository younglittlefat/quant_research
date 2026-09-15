"""Seal completed work before publication; resume only the anchored receipt."""
from pathlib import Path
import time

from .contracts import require, verify_ref
from .workflow import persistent_value
from ..adapters.storage import RunStore, file_hash, read_json, write_json
from ..core.experiment import canonical_hash


def seal(ledger, token, root, *, kind, result, usage, reflection, artifact_ref=None):
    state = ledger.status()['state']; trial = ledger._owned(state, token)
    payload = persistent_value({'schema': 1, 'kind': kind, 'trial_id': trial['trial_id'],
        'plan_hash': trial['plan_hash'], 'version': trial['version'], 'result': result,
        'usage': usage, 'reflection': reflection, 'artifact_ref': artifact_ref})
    path = Path(root)/'publication-receipt.json'
    RunStore(root).freeze(path.name, payload)
    ref = {'path': str(path.resolve()), 'sha256': file_hash(path)}
    def change(s):
        t = ledger._owned(s, token)
        require(t['plan_hash'] == payload['plan_hash'], 'publication plan changed')
        require(not t.get('publication_ref') or t['publication_ref'] == ref, 'publication already sealed differently')
        verify_ref(ref, ledger.workspace)
        t['publication_ref'] = ref
        ledger._settle(s, t, usage)
    ledger._change('seal_publication', {'trial_id': trial['trial_id'], 'receipt': ref}, change)
    return payload


def diagnostic_finish(ledger, token, root, *, outcome, usage, reflection):
    outcome, usage, reflection = map(persistent_value, (outcome, usage, reflection))
    for ref in outcome['evidence_refs']: verify_ref(ref, ledger.workspace)
    operations = RunStore(Path(root).parent/'_operations'/Path(root).name)
    with operations.timed('archive_publish'):
        seal(ledger, token, root, kind='diagnostic', result=outcome, usage=usage, reflection=reflection)
        return ledger.finish(token, outcome=outcome, usage=usage, reflection=reflection)


def anchored(ledger, state, trial_id):
    t = state['trials'][trial_id]
    require(t.get('publication_ref'), 'trial has no sealed publication receipt')
    payload = read_json(verify_ref(t['publication_ref'], ledger.workspace))
    require(payload['trial_id'] == trial_id and payload['plan_hash'] == t['plan_hash'] and
            payload['version'] == t['version'], 'publication receipt belongs to another plan')
    return payload


def resume_publication(ledger, trial_id, *, owner='agent', destination=None):
    state = ledger.status()['state']; t = state['trials'][trial_id]
    payload = anchored(ledger, state, trial_id)
    if t['status'] == 'completed': return {'already_published': True, 'handoff': ledger.handoff(compact=True)}
    ledger.preflight()
    start = time.monotonic()
    token = ledger.claim(trial_id, owner=owner, publication=True)['token']
    restored_bytes = 0
    # Verify the archived account bundle before claiming. Restoration never
    # implies a new candidate/sample or a free execution attempt.
    root = Path(destination).resolve() if destination else Path(t['publication_ref']['path']).parent
    try:
        if payload['kind'] != 'diagnostic':
            if not (root/'accounts.json').exists():
                require(payload.get('artifact_ref') and getattr(ledger, 'store', None), 'restore needs a verified archive bundle')
                manifest = read_json(ledger.store.resolve(payload['artifact_ref']['sha256']))
                restored_bytes = sum(row['byte_size'] for row in manifest['files'].values())
                require(restored_bytes <= t['resources']['storage_bytes'], 'restoration exceeds storage reservation')
                ledger.store.restore_tree(payload['artifact_ref']['sha256'], root)
            bundle = read_json(root/'accounts.json')
            require(file_hash(root/'accounts.json') == payload['result']['accounts_sha256'], 'sealed account bundle changed')
            for ref in bundle['accounts'].values():
                require(file_hash(root/'accounts'/ref['account_id']/'manifest.json') == ref['manifest_sha256'], 'sealed manifest changed')
                RunStore(root).load_account(ref['account_id'], ref['identity'], required=True)
        usage = {'seconds': max(.001, time.monotonic()-start), 'data_calls': 0, 'storage_bytes': restored_bytes}
        require(usage['seconds'] <= t['resources']['seconds'], 'publication exceeds time reservation')
        if payload['kind'] == 'diagnostic':
            result = ledger.finish(token, outcome=payload['result'], usage=usage, reflection=payload['reflection'])
        else:
            from .execution import _commit_evaluation
            result = _commit_evaluation(ledger, token, root, payload['result'], usage=usage,
                                        reflection=payload['reflection'], sealed=True)
        return {'published': result['sha256'], 'handoff': ledger.handoff(compact=True)}
    except Exception:
        current = ledger.status()['state']
        if current['lease'] and current['lease']['token'] == token:
            ledger.fail(token, kind='transient', reason='publication failed; inspect sealed receipt')
        raise
