"""Prepared M is bound to this owner and cannot smuggle a money signature."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from run_frozen_cells_owner import check_prepared_owner, check_saved_preparation, check_saved_profile


def setup():
    prepared = dict(status='passed', migrated_scope='spec preparation only',
                    funds_authorized=False, spec_ref='spec')
    spec = dict(cells=[dict(stages=[dict(name='M', request_ref='request', entrypoint_ref='original')])])
    request = dict(schema='Root_AER_original_one_M_read_only_bootstrap_v1',
        actual_owner_PID=17, helper_ref='original', financial_calls_authorized=False,
        N_PUBLIC_authorized=False, automatic_retry=False)
    return prepared, spec, request


def test_src_M_preparation_retains_the_separate_money_barrier():
    p, s, q = setup()
    check_prepared_owner(p, 17, read_spec=lambda ref:s, read_request=lambda ref:q)


@pytest.mark.parametrize('change', ('stale_owner', 'money', 'PUBLIC', 'retry',
                                   'other_entry', 'other_stage', 'prepared_authority'))
def test_rejects_stale_or_overprivileged_preparation(change):
    p, s, q = setup()
    if change == 'stale_owner': q['actual_owner_PID'] = 18
    elif change == 'money': q['financial_calls_authorized'] = True
    elif change == 'PUBLIC': q['N_PUBLIC_authorized'] = True
    elif change == 'retry': q['automatic_retry'] = True
    elif change == 'other_entry': q['helper_ref'] = 'different'
    elif change == 'other_stage': s['cells'][0]['stages'][0]['name'] = 'PUBLIC'
    else: p['funds_authorized'] = True
    with pytest.raises(ValueError):
        check_prepared_owner(p, 17, read_spec=lambda ref:s, read_request=lambda ref:q)


def test_existing_saved_stage_owner_contract_is_unchanged():
    p = dict(status='prepared_original_saved_stage_spec', actual_owner_PID=17)
    check_prepared_owner(p, 17, read_spec=None, read_request=None)
    with pytest.raises(ValueError):
        check_prepared_owner(p, 18, read_spec=None, read_request=None)


@pytest.mark.parametrize('phase', ('N', 'PUBLIC'))
def test_saved_preparation_phase_is_checked_before_dispatch(phase):
    stage = dict(name=phase, function_ref=dict(function='prepare_saved_spec'),
                 request_ref='request', accepted_status='prepared_original_saved_stage_spec')
    spec = dict(cells=[dict(stages=[stage])])
    request = dict(phase=phase, actual_owner_PID=17, funding_authorized=False,
                   automatic_retry=False, performance_profile_ref='profile')
    profile = dict.fromkeys(('schema', 'lane', 'stage', 'comparable_key', 'entry_version',
        'max_inflight', 'parallel_pilot', 'baseline_ref', 'reader_ref', 'Source_version',
        'code_identity', 'runtime_identity', 'environment_identity', 'gate_root', 'acceptance_ref'))
    reader = lambda ref: request if ref == 'request' else profile
    check_saved_preparation(spec, 17, read_request=reader)
    stage['name'] = 'Source'
    with pytest.raises(ValueError, match='phase, owner or authority'):
        check_saved_preparation(spec, 17, read_request=reader)


def test_rejects_annotated_profile_before_saved_PUBLIC_preparation():
    with pytest.raises(ValueError, match='original strict schema'):
        check_saved_profile('PUBLIC', {'prior_profile_ref': 'noncanonical'})
