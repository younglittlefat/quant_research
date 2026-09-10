"""Project a frozen numeric prediction into the existing learning journal.

This is a recoverable projection. The research ledger remains authoritative;
rerunning sync does not append duplicate registrations or observations.
"""
from datetime import datetime, timezone

from .contracts import require
from ..adapters.learning import LearningJournal
from ..adapters.storage import write_json, file_hash
from ..core.experiment import canonical_hash


def sync_learning(ledger, trial_id):
    state = ledger.status()['state']; trial = state['trials'][trial_id]
    require(trial.get('prediction_criteria'), 'trial has no numeric preregistered prediction')
    folder = ledger.path.parent/'learning'; folder.mkdir(parents=True, exist_ok=True)
    plan_path = folder/(trial_id+'-plan.json')
    payload = {'plan_hash':trial['plan_hash'], 'expected':trial['expected'], 'falsifier':trial['falsifier'],
               'criteria':trial['prediction_criteria'], 'registered_at':trial['planned_at']}
    if plan_path.exists():
        from ..adapters.storage import read_json
        require(read_json(plan_path) == payload, 'learning projection changed')
    else: write_json(plan_path, payload)
    if getattr(ledger,'central_lane',None):
        from ..adapters.central_learning import CentralLearningJournal
        journal = CentralLearningJournal(ledger.stream_key,evidence_root=ledger.workspace,store=ledger.store)
    else:
        journal = LearningJournal(folder, evidence_root=ledger.workspace)
    def ref(path):
        return {'path':path.relative_to(ledger.workspace).as_posix() if path.is_relative_to(ledger.workspace) else str(path), 'sha256':file_hash(path)}
    claim_id = 'trial-'+trial_id+'-'+trial['plan_hash'][:12]
    rows = journal.events()
    if not any(e['operation'] == 'register' and e['payload']['claim_id'] == claim_id for e in rows):
        # Registration must happen before execution; a post-hoc projection must
        # not launder an already observed result into a prior prediction.
        require(trial['status'] == 'planned' and not trial['attempts'], 'sync prediction before first execution')
        journal.append('register', {'claim_id':claim_id, 'prediction':trial['expected'], 'falsifier':trial['falsifier'],
            'scope':state['lane']+' / '+trial['trial_id'], 'dependencies':[trial['plan_hash']],
            'criteria':trial['prediction_criteria'], 'evidence_refs':[ref(plan_path)]})
    if trial.get('evaluation_ref') and not any(e['operation'] == 'evaluate' and e['payload']['claim_id'] == claim_id for e in rows):
        from ..adapters.storage import read_json
        report_path = ledger.workspace/trial['evaluation_ref']['path']
        report = read_json(report_path)
        require(file_hash(report_path) == trial['evaluation_ref']['sha256'], 'evaluation changed')
        target = state['versions'][trial['version']]['mandate']['target']
        pair = report['comparisons'][target]['normal']
        observed = {'observed_at':datetime.now(timezone.utc).isoformat(),
            'annual_return_gap':pair['annual_return_gap'], 'volatility_increment':pair['volatility_increment'],
            'drawdown_increment':pair['drawdown_increment'], 'report_sha256':trial['evaluation_ref']['sha256']}
        path = folder/(trial_id+'-observation.json')
        write_json(path, observed)
        journal.append('evaluate', {'claim_id':claim_id, 'evidence_refs':[ref(path)],
            'bindings':{c['metric']:{'evidence':0,'path':c['metric']} for c in trial['prediction_criteria']}})
    return {'claim_id':claim_id, 'journal':str(folder), 'claims':journal.status(),
            'projection_of_plan':canonical_hash(payload)}
