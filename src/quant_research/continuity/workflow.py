"""Work classification and reflection checks; no economic verdict inference."""
from collections import Counter
from copy import deepcopy
import math
from numbers import Real
import numpy as np

from .contracts import require, required, verify_ref, window
from ..adapters.storage import json_value, read_json
from ..core.experiment import canonical_hash


STAGES = {'source_check': 'engineering', 'base_reconciliation': 'engineering',
          'recovery_acceptance': 'engineering', 'development': 'research',
          'candidate_evaluation': 'research', 'historical_validation': 'research',
          'capital_validation': 'research', 'legacy_capital_validation': 'research', 'confirmation': 'research'}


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
    capital_change=payload.get('stage')=='capital_validation'
    if payload.get('stage') not in ['historical_validation','capital_validation']:
        require(not payload.get('validation_of'), 'validation parent requires historical_validation stage')
        return None
    require(payload['kind'] == 'diagnostic', 'historical validation is diagnostic only')
    required(payload, ['validation_of', 'parent_plan_hash', 'validation_windows',
                       'validation_contract_ref', 'diagnostic_code_ref', 'diagnostic_question'])
    parent = state['trials'].get(payload['validation_of'])
    require(parent is not None and parent['status'] == 'completed' and parent['kind'] == 'replay'
            and parent.get('evaluation_ref'), 'validation needs a completed fixed parent evaluation')
    require(payload['parent_plan_hash'] == parent['plan_hash'], 'validation parent plan changed')
    previous = state['versions'][parent['version']]['mandate']
    if capital_change:
        validate_capital_change(payload,parent,mandate,previous,workspace)
    else:
        for field in ['candidate', 'controls', 'experiment']:
            require(payload.get(field) == parent.get(field), 'historical validation changed parent '+field)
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
        same_capital=(not capital_change and old.get('stage')=='historical_validation') or (capital_change and
            state['versions'][old['version']]['mandate']['execution']['initial_cash']==mandate['execution']['initial_cash'])
        if old.get('validation_of') == payload['validation_of'] and old.get('validation_windows') == windows and same_capital:
            require(old.get('outcome', {}).get('status') == 'infrastructure_failure' and payload.get('repair_of') == old['trial_id'],
                    'historical validation windows already registered')
    return parent


def validate_legacy_capital_validation(payload,state,mandate,workspace):
    """Charge bounded archived-definition replays to research without new rounds."""
    if payload.get('stage')!='legacy_capital_validation':return
    require(payload['kind']=='diagnostic' and not any(payload.get(k) for k in ['experiment','candidate','validation_of']),
            'legacy capital retest cannot create or certify a new candidate')
    required(payload,['legacy_retest_ref','diagnostic_code_ref','data_refs'])
    contract=read_json(verify_ref(payload['legacy_retest_ref'],workspace))
    required(contract,['selection_ref','definition_ids','cohorts','execution_admission_ref','implementation_refs',
                       'initial_cash','formula_changes','sample_status','independent_mechanisms_added','deployment_allowed'])
    require(contract['initial_cash']==mandate['execution']['initial_cash'] and contract['initial_cash']>0,
            'legacy retest cash differs from mandate')
    require(contract['formula_changes'] is False and contract['independent_mechanisms_added']==0
            and contract['deployment_allowed'] is False and contract['sample_status']=='post_selection_historical',
            'legacy retest changed formula or evidence status')
    selection=read_json(verify_ref(contract['selection_ref'],workspace))
    require(selection['initial_cash']==contract['initial_cash'],'legacy selection cash differs')
    selected={d['definition_id']:d for d in selection['definitions'] if d['selected']}
    ids=contract['definition_ids']
    require(isinstance(ids,list) and ids and len(ids)==len(set(ids)) and set(ids)<=set(selected),
            'legacy retest needs unique previously selected definitions')
    expected={w['window_id']:w for w in selection['cohorts']}
    cohorts=contract['cohorts']
    require(cohorts and len(cohorts)==len({w['window_id'] for w in cohorts}) and
            all(expected.get(w['window_id'])==w for w in cohorts),'legacy retest changed cohort definitions')
    gate=read_json(verify_ref(contract['execution_admission_ref'],workspace))
    require(gate['status']=='passed' and gate['initial_cash']==contract['initial_cash'] and
            (gate['parent_execution_admission_ref']==mandate['data_admission_ref'] or
             contract['execution_admission_ref']==mandate['data_admission_ref']), 'legacy retest execution/source admission differs')
    require(set(ids)<=set(gate['ready_definition_ids']),'legacy definition was not execution-admitted')
    for definition in ids:
        require(selected[definition]['original_refs'],'legacy definition needs original evidence')
        for reference in selected[definition]['original_refs']:verify_ref(reference,workspace)
    for reference in [payload['diagnostic_code_ref'],*payload['data_refs'],*contract['implementation_refs']]:verify_ref(reference,workspace)
    for previous in state['trials'].values():
        if previous.get('stage')!='legacy_capital_validation':continue
        old=read_json(verify_ref(previous['legacy_retest_ref'],workspace))
        overlap=set(ids)&set(old['definition_ids']) and {w['window_id'] for w in cohorts}&{w['window_id'] for w in old['cohorts']}
        if overlap and old['initial_cash']==contract['initial_cash']:
            require(previous.get('outcome',{}).get('status')=='infrastructure_failure' and payload.get('repair_of')==previous['trial_id'],
                    'legacy definition/cohort/capital already registered')


def validate_capital_change(payload,parent,mandate,previous,workspace):
    """An authorized cash scenario retains the formula, source and economic gates.

    Infrastructure references may change only through an admitted account bridge;
    they are pinned trusted code, not a sandbox for arbitrary providers.
    """
    required(payload,['capital_change_ref'])
    change=read_json(verify_ref(payload['capital_change_ref'],workspace))
    required(change,['parent_trial','previous_initial_cash','initial_cash','authorization_ref','account_admission_ref'])
    require(change['parent_trial']==parent['trial_id'],'capital change parent differs')
    verify_ref(change['authorization_ref'],workspace)
    admission=read_json(verify_ref(change['account_admission_ref'],workspace))
    require(admission['status']=='passed' and admission['initial_cash']==change['initial_cash'], 'capital execution admission differs')
    require(admission.get('capital_only_change') is True and
            admission.get('parent_execution_admission_ref')==previous['data_admission_ref'], 'capital validation changed source lineage')
    require(change['previous_initial_cash']==previous['execution']['initial_cash'] and
            change['initial_cash']==mandate['execution']['initial_cash'] and
            change['initial_cash']!=change['previous_initial_cash'], 'declared capital change differs')
    require(payload['experiment']==parent['experiment'],'capital validation changed formula')
    for field in ['criteria','statistics']:
        require(mandate[field]==previous[field],'capital validation changed '+field)
    require({k:v for k,v in mandate['execution'].items() if k!='initial_cash'}==
            {k:v for k,v in previous['execution'].items() if k!='initial_cash'},'capital validation changed execution rules')
    descriptive={'capital_excluded_assets','universe_policy'}
    require({k:v for k,v in mandate['constraints'].items() if k not in descriptive}==
            {k:v for k,v in previous['constraints'].items() if k not in descriptive}, 'capital validation changed risk or universe')
    require(mandate['data_admission_ref']==change['account_admission_ref'],'capital admission is not the active source gate')
    def economic_provider(provider):
        result=deepcopy(provider)
        for key in ['entrypoint','dependencies','reference_refs']:result.pop(key,None)
        config=result.get('config',{})
        for key in ['admission_ref','account_code_ref','base_accounts','bridge_ref']:config.pop(key,None)
        return result
    pairs=[(payload['candidate'],parent['candidate']), (mandate['qualification'],previous['qualification'])]
    require(payload['candidate']['entrypoint']==parent['candidate']['entrypoint'],'capital validation changed signal code')
    require(set(payload['controls'])==set(parent['controls']),'capital validation changed controls')
    require(set(mandate['benchmarks'])==set(previous['benchmarks']),'capital validation changed benchmarks')
    pairs += [(v,parent['controls'][k]) for k,v in payload['controls'].items()]
    for key,value in payload['controls'].items():
        require(value['entrypoint']==parent['controls'][key]['entrypoint'],'capital validation changed control code')
    pairs += [(v,previous['benchmarks'][k]) for k,v in mandate['benchmarks'].items()]
    for current,old in pairs:
        require(economic_provider(current)==economic_provider(old),'capital validation changed economic provider')
        if 'symbols' in old.get('config',{}):
            require(current['entrypoint']==old['entrypoint'],'capital validation changed signal code')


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
