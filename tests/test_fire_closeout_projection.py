from copy import deepcopy

import pytest

from project_native_fire_closeout import classified_zero_stops, save


def evidence(root):
    state=dict(closure_index_ref={'path':'old-index','sha256':'old'},
        lane_workloads={'FIRE':{'requires_new_M':2,'evidence_blocked':1}},
        remaining_workload={'requires_new_M':2,'evidence_blocked':1})
    events=dict(count=0,threshold=1e-8,scientific_qualification_granted=False)
    failure=save(root/'failure.json',dict(item='cell',stage='FIRE_pool_prepare',
        financial_calls=0,error='Original zero target-difference STOP retained'))
    source=save(root/'contract.json',dict(rows=[dict(item='cell',source_only_target_events=events)]))
    classified=dict(item='cell',cell_key='cid/cohort',failure_ref=failure,contract_ref=source,
        status='original_zero_target_gate_retained_no_retry',financial_calls=0,formal_closed=False,
        remaining_denominator_retained=True,classification='evidence_blocked',
        repairability='repairable_only_if_user_chooses_rule_change_no_self_approval',source_only_target_events=events)
    proof=dict(schema='Root_FIRE_new_zero_target_blockers_v1',author='/root',transferred_counts=False,
        classifications=[save(root/'classification.json',classified)],
        prior_state_ref=save(root/'prior.json',state),
        prior_intake_ref=save(root/'intake.json',dict(production_writes=0,financial_calls=0,
            rows=[dict(item='cell',cell_key='cid/cohort',classification='requires_new_M')])),
        closed_input_preflight_ref=save(root/'preflight.json',dict(status='passed',selected_items=['cell'])))
    return state,[dict(item='cell',failure_ref=failure)],proof,classified


def test_zero_stop_only_transfers_previously_new_unclosed_cell(tmp_path):
    state,failures,proof,classified=evidence(tmp_path)
    original=deepcopy(state)
    path=tmp_path/'proof.json';save(path,proof)
    assert classified_zero_stops(path,failures,state,{'other'}) == [classified]
    assert state == original
    with pytest.raises(AssertionError):
        classified_zero_stops(path,failures,state,{'cid/cohort'})


@pytest.mark.parametrize('change',['stale','tampered','unproven','duplicate'])
def test_bad_classification_cannot_change_counts(tmp_path,change):
    state,failures,proof,classified=evidence(tmp_path)
    if change == 'stale':state['remaining_workload']['requires_new_M']+=1
    elif change == 'tampered':
        (tmp_path/'failure.json').write_text('{}',encoding='utf8')
    elif change == 'unproven':
        classified['source_only_target_events']={'count':1}
        proof['classifications']=[save(tmp_path/'wrong-classification.json',classified)]
    else:proof['classifications']*=2
    path=tmp_path/'proof.json';save(path,proof)
    with pytest.raises(AssertionError):classified_zero_stops(path,failures,state,set())
def test_workload_rates_include_cached_read_work_and_keep_new_rate_unknown():
    from project_native_fire_closeout import workload_columns
    row = workload_columns([{'cohort': 'cash_start_2026'}],
        dict(logical_requested_NI_days=100, newly_computed_NI_days=0,
             newly_computed_NI=0, cells=[{'sessions': 20}]), {'M': 50., 'N': 10.})
    assert row['M_seconds_per_NI_day'] == .5
    assert row['N_seconds_per_NI_day'] == .1
    assert row['M_seconds_per_new_NI_day'] is None
    assert row['trading_days'] == '20'

