"""Work classification and reflection checks; no economic verdict inference."""
from collections import Counter
from copy import deepcopy
import math
from numbers import Real
import numpy as np

from .contracts import require, required, verify_ref, window
from ..adapters.storage import json_value
from ..core.experiment import canonical_hash


STAGES = {'source_check': 'engineering', 'base_reconciliation': 'engineering',
          'recovery_acceptance': 'engineering', 'development': 'research',
          'candidate_evaluation': 'research', 'historical_validation': 'research', 'confirmation': 'research'}


def persistent_value(value):
    """Reject ambiguous/nonfinite input before json_value can hide it as null."""
    def check(v):
        require(not isinstance(v, (set, frozenset)), 'unordered collection cannot be frozen')
        if isinstance(v, Real): require(math.isfinite(v), 'nonfinite persistent value')
        if isinstance(v, dict):
            require(all(isinstance(k, str) for k in v), 'persistent keys must be strings')
            for child in v.values(): check(child)
        elif isinstance(v, (list, tuple, np.ndarray)):
            for child in v: check(child)
    check(value)
    result = json_value(value)
    canonical_hash(result)
    return result


def reflection_pending(trial):
    if trial['status'] not in ['completed', 'blocked', 'abandoned']: return False
    ref = trial.get('reflection')
    return not ref or ref.get('pending', False) or not all(
        ref.get(k) for k in ['observed', 'explanation', 'next_action', 'memory_application'])


def counts(state):
    def stage(t): return t.get('stage', state.get('work_annotations', {}).get(t['trial_id'], {}).get('stage', 'legacy_unclassified'))
    stages = Counter(stage(t) for t in state['trials'].values())
    classes = Counter(STAGES.get(stage(t), 'legacy_unclassified') for t in state['trials'].values())
    # Imported attempts and unknown historical classifications never disappear
    # from the total or gain a free allocation.
    classes['legacy_unclassified'] += max(0, state['used']['trials'] - len(state['trials']))
    resolved = [t for t in state['trials'].values() if t['status'] == 'completed']
    return {'stages': dict(stages), 'plan_classes': dict(classes),
        'execution_completed': len(resolved),
        'development_parents': len({state.get('work_annotations', {}).get(t['trial_id'], {}).get('parent_mechanism', t['direction_id']) for t in resolved if stage(t) == 'development' and not reflection_pending(t)}),
        'full_evaluations': sum(t['kind'] != 'diagnostic' and bool(t.get('evaluation_ref')) for t in resolved),
        'fully_reviewed_candidates': sum(t['kind'] != 'diagnostic' and bool(t.get('evaluation_ref')) and not reflection_pending(t) for t in resolved),
        'unclassified_completed': sum(stage(t) == 'legacy_unclassified' for t in resolved),
        'reflection_missing': [k for k,t in state['trials'].items() if reflection_pending(t)]}


def validate_allocation(mandate):
    allocation = mandate.get('plan_allocation')
    if allocation is None: return
    require(set(allocation) == {'engineering', 'research'}, 'invalid plan allocation')
    require(all(type(v) is int and v >= 0 for v in allocation.values()), 'invalid allocation count')
    require(sum(allocation.values()) <= mandate['budget']['trials'], 'allocations exceed total plans')


def classify(payload, mandate):
    p = deepcopy(payload)
    if mandate['purpose'] == 'research': required(p, ['stage'])
    p.setdefault('stage', {'diagnostic': 'source_check', 'replay': 'candidate_evaluation',
                           'confirmation': 'confirmation'}[p['kind']])
    require(p['stage'] in STAGES, 'unknown work stage')
    if p['kind'] == 'replay': require(p['stage'] == 'candidate_evaluation', 'replay stage differs')
    elif p['kind'] == 'confirmation': require(p['stage'] == 'confirmation', 'confirmation stage differs')
    else: require(p['stage'] not in ['candidate_evaluation', 'confirmation'], 'diagnostic cannot certify a candidate')
    if STAGES[p['stage']] == 'engineering':
        require(not any(p.get(k) for k in ['candidate', 'controls', 'experiment']),
                'candidate comparisons cannot use engineering allocation')
    return p


def validate_selection(card, workspace):
    required(card, ['history_refs', 'history_application', 'mechanism_difference', 'data_availability',
                    'matched_controls', 'observations', 'active_risk_assumptions',
                    'effect_threshold', 'power_method', 'falsifier', 'stop_condition'])
    require(isinstance(card['history_refs'], list) and bool(card['history_refs']), 'selection needs original history refs')
    for ref in card['history_refs']: verify_ref(ref, workspace)
    persistent_value(card)


def validate_historical_validation(payload, state, mandate, workspace):
    """Allow bounded historical cohort checks without inventing a new formula.

    This is a diagnostic of one already evaluated parent. It cannot change
    policy/controls/gates, reset the round, or become prospective confirmation.
    """
    if payload.get('stage') != 'historical_validation':
        require(not payload.get('validation_of'), 'validation parent requires historical_validation stage')
        return None
    require(payload['kind'] == 'diagnostic', 'historical validation is diagnostic only')
    required(payload, ['validation_of', 'parent_plan_hash', 'validation_windows',
                       'validation_contract_ref', 'diagnostic_code_ref', 'diagnostic_question'])
    parent = state['trials'].get(payload['validation_of'])
    require(parent is not None and parent['status'] == 'completed' and parent['kind'] == 'replay'
            and parent.get('evaluation_ref'), 'validation needs a completed fixed parent evaluation')
    require(payload['parent_plan_hash'] == parent['plan_hash'], 'validation parent plan changed')
    for field in ['candidate', 'controls', 'experiment']:
        require(payload.get(field) == parent.get(field), 'historical validation changed parent '+field)
    previous = state['versions'][parent['version']]['mandate']
    for field in ['benchmarks', 'criteria', 'statistics', 'constraints', 'execution', 'qualification']:
        require(mandate.get(field) == previous.get(field), 'historical validation changed comparison '+field)
    for reference in [payload['validation_contract_ref'], payload['diagnostic_code_ref'], parent['evaluation_ref']]:
        verify_ref(reference, workspace)
    require(all(r in payload.get('data_refs', []) for r in parent['data_refs']), 'validation dropped parent source evidence')
    bounds = window(parent['window'])
    windows = payload['validation_windows']
    require(isinstance(windows, list) and windows, 'historical validation needs declared windows')
    seen = set()
    for value in windows:
        start, end = window(value)
        require(bounds[0] <= start < end <= bounds[1] and (start, end) != bounds,
                'validation window must be a proper historical subwindow of the parent')
        require((start, end) not in seen, 'duplicate historical validation window')
        seen.add((start, end))
    for old in state['trials'].values():
        if old.get('validation_of') == payload['validation_of'] and old.get('validation_windows') == windows:
            require(old.get('outcome', {}).get('status') == 'infrastructure_failure' and payload.get('repair_of') == old['trial_id'],
                    'historical validation windows already registered')
    return parent


def validate_reflection(trial, mandate, reflection):
    if reflection.get('pending') or mandate['purpose'] != 'research': return
    if STAGES.get(trial.get('stage')) == 'research':
        required(reflection, ['asset_attribution', 'regime_attribution', 'bad_windows', 'concentration',
                             'information_clock', 'control_findings', 'failure_boundary'])


def evidence_status(outcome, *, diagnostic=False):
    status = outcome.get('finding', {}).get('status') if diagnostic else outcome.get('status')
    if status in ['insufficient_effective_sample', 'inconclusive']: return 'insufficient_evidence'
    if status in ['blocked_qualification', 'infrastructure_failure']: return 'blocked'
    if not diagnostic and status in ['promising', 'review_ready']: return status
    if not diagnostic and status == 'not_better': return 'negative'
    return 'diagnostic_only' if diagnostic else 'unknown'
