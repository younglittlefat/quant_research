from copy import deepcopy

import pytest

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.workflow import validate_historical_validation, validate_legacy_capital_validation
from quant_research.core.experiment import EvidenceError


def correction_case(tmp_path):
    def save(name, body):
        path = tmp_path / name
        write_json(path, body)
        return dict(path=str(path), sha256=file_hash(path))
    source_old = save('source-old.json', {'open': 1})
    source_new = save('source-new.json', {'open': None, 'opening_halt': True})
    proof = save('correction-proof.json', {'finding': 'known forbidden opening fills'})
    old_runtime = dict(sources={'quotes': source_old}, engine_sha256='engine', configuration_sha256='configuration',
                       pool_sha256='pool', support_identity={}, initial_cash=100000., dates=['2020-01-01', '2025-12-31'])
    old_runtime_ref = save('runtime-old.json', old_runtime)
    new_runtime = dict(old_runtime, sources={'quotes': source_new}, corrected_source_parent_runtime_ref=old_runtime_ref)
    new_runtime_ref = save('runtime-new.json', new_runtime)
    gate_old = save('gate-old.json', dict(status='passed', initial_cash=100000., runtime_ref=old_runtime_ref))
    gate_new = save('gate-new.json', dict(status='passed', initial_cash=100000., runtime_ref=new_runtime_ref,
        source_correction_ref=proof, ready_symbols=['A', 'B']))
    provider = dict(entrypoint=proof, function='prepare', config=dict(symbols=['A'], arm='trend', admission_ref=gate_old), dependencies=[])
    old = dict(criteria={'gap': .01}, statistics={'alpha': .05}, execution={'initial_cash': 100000., 'delay': 1},
               constraints={'assets': ['A'], 'max_gross': 1.}, benchmarks={'deployed': deepcopy(provider)},
               qualification=deepcopy(provider), data_admission_ref=gate_old)
    current = deepcopy(old)
    current['data_admission_ref'] = gate_new
    current['benchmarks']['deployed']['config']['admission_ref'] = gate_new
    current['constraints']['assets'].append('B')
    parent = dict(trial_id='P', kind='replay', status='completed', version=0, plan_hash='fixed-parent', evaluation_ref=proof,
        candidate=deepcopy(provider), controls={'no_trend': deepcopy(provider)}, experiment={'formula': 'unchanged'},
        data_refs=[proof], window={'start': '2020-01-01', 'end': '2025-12-31'})
    windows = [{'start': '2021-01-01', 'end': '2022-12-31'}]
    previous = dict(parent, trial_id='OLD', kind='diagnostic', stage='capital_validation', validation_of='P',
        validation_windows=windows, reflection={'learning_refs': [proof]}, outcome={'status': 'diagnostic'})
    state = {'trials': {'P': parent, 'OLD': previous}, 'versions': [{'mandate': old}]}
    payload = dict(kind='diagnostic', stage='historical_validation', validation_of='P', parent_plan_hash='fixed-parent',
        validation_windows=windows, validation_contract_ref=proof, diagnostic_code_ref=proof, diagnostic_question='source correction',
        candidate=deepcopy(provider), controls={'no_trend': deepcopy(provider)}, experiment=parent['experiment'], data_refs=[proof],
        source_correction_of=['OLD'], source_correction_ref=proof)
    for p in [payload['candidate'], *payload['controls'].values()]:
        p['config']['admission_ref'] = gate_new
    return payload, state, current, save, new_runtime, gate_new, proof


def test_explicit_source_correction_preserves_original_completed_result(tmp_path):
    p, s, m, _, _, _, _ = correction_case(tmp_path)
    original = deepcopy(s)
    assert validate_historical_validation(p, s, m, tmp_path) == s['trials']['P']
    assert s == original
    m['execution']['recovery_boundary'] = 'Corrected descriptive label; actual cash unchanged.'
    assert validate_historical_validation(p, s, m, tmp_path) == s['trials']['P']


@pytest.mark.parametrize('change', ['no_evidence', 'unchanged_source', 'wrong_parent', 'engine', 'pool', 'formula', 'threshold', 'capital', 'fees', 'controls', 'signal', 'cohort', 'duplicate'])
def test_source_correction_cannot_bypass_frozen_research_boundaries(tmp_path, change):
    p, s, m, save, runtime, gate, proof = correction_case(tmp_path)
    if change == 'no_evidence': s['trials']['OLD']['reflection']['learning_refs'] = []
    elif change in ['unchanged_source', 'wrong_parent', 'engine', 'pool']:
        from quant_research.adapters.storage import read_json
        if change == 'unchanged_source': runtime['sources'] = read_json(runtime['corrected_source_parent_runtime_ref']['path'])['sources']
        elif change == 'wrong_parent': runtime['corrected_source_parent_runtime_ref'] = proof
        elif change == 'engine': runtime['engine_sha256'] = 'different-engine'
        else: runtime['pool_sha256'] = 'different-pool'
        body = read_json(gate['path'])
        body['runtime_ref'] = save('changed-runtime.json', runtime)
        m['data_admission_ref'] = save('changed-gate.json', body)
    elif change == 'formula': p['experiment'] = {'formula': 'new'}
    elif change == 'threshold': m['criteria']['gap'] = 0
    elif change == 'capital': m['execution']['initial_cash'] = 10000.
    elif change == 'fees': m['execution']['delay'] = 0
    elif change == 'controls': p['controls']['no_trend']['config']['arm'] = 'reverse'
    elif change == 'signal': p['candidate']['entrypoint'] = save('different-signal.json', {})
    elif change == 'cohort': p['validation_windows'] = [{'start': '2022-01-01', 'end': '2023-12-31'}]
    else:
        s['versions'].append({'mandate': deepcopy(m)})
        s['trials']['DONE'] = dict(deepcopy(p), trial_id='DONE', status='completed', version=1, outcome={'status': 'diagnostic'})
    with pytest.raises(EvidenceError):
        validate_historical_validation(p, s, m, tmp_path)


def test_legacy_source_repair_names_every_overlap_and_retains_same_source_dedup(tmp_path):
    from quant_research.adapters.storage import read_json
    p, s, m, save, _, gate, proof = correction_case(tmp_path)
    cohort = dict(window_id='official', formation_start='2021-01-01', end_date='2022-12-31')
    selection = save('selection.json', dict(initial_cash=100000., cohorts=[cohort],
        definitions=[dict(definition_id='I01', selected=True, original_refs=[proof])]))
    old_gate = s['versions'][0]['mandate']['data_admission_ref']
    gate_body = read_json(gate['path'])
    gate_body.update(parent_execution_admission_ref=old_gate, ready_definition_ids=['I01'])
    new_gate = save('legacy-gate.json', gate_body)
    m['data_admission_ref'] = new_gate
    common = dict(selection_ref=selection, definition_ids=['I01'], cohorts=[cohort], implementation_refs=[proof],
        initial_cash=100000., formula_changes=False, independent_mechanisms_added=0,
        deployment_allowed=False, sample_status='post_selection_historical')
    old_contract = save('legacy-old.json', dict(common, execution_admission_ref=old_gate))
    new_contract = save('legacy-new.json', dict(common, execution_admission_ref=new_gate))
    previous = dict(trial_id='OLD', status='completed', stage='legacy_capital_validation',
        legacy_retest_ref=old_contract, outcome={'status': 'diagnostic'}, reflection={'learning_refs': [proof]})
    payload = dict(kind='diagnostic', stage='legacy_capital_validation', legacy_retest_ref=new_contract,
        diagnostic_code_ref=proof, data_refs=[proof], source_correction_of=['OLD'], source_correction_ref=proof)
    state = {'trials': {'OLD': previous}}
    validate_legacy_capital_validation(payload, state, m, tmp_path)
    state['trials']['OLDER_FAILED'] = dict(previous, trial_id='OLDER_FAILED', status='blocked', outcome={'status': 'infrastructure_failure'})
    with pytest.raises(EvidenceError, match='already registered'):
        validate_legacy_capital_validation(payload, state, m, tmp_path)
    payload['source_correction_of'].append('OLDER_FAILED')
    validate_legacy_capital_validation(payload, state, m, tmp_path)
    state['trials']['DONE'] = dict(previous, trial_id='DONE', legacy_retest_ref=new_contract)
    payload['source_correction_of'].append('DONE')
    with pytest.raises(EvidenceError, match='different parent'):
        validate_legacy_capital_validation(payload, state, m, tmp_path)
