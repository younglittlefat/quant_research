"""A reference correction must never masquerade as a provider binding repair."""
from copy import deepcopy

import pytest

from quant_research.continuity import campaign_zero_account_repair as zero, session
from quant_research.core.experiment import EvidenceError


def registration_case(monkeypatch):
    original = dict(run_id='original', comparisons=[dict(comparison_id='selected')],
                    deliveries=[dict(status='completed')],
                    provider_execution_repairs=[dict(schema='native_provider_execution_repair_v2',
                        previous_binding_ref={'old': 'original'}, next_binding_ref={'new': 'original'},
                        resume_refs={})])
    stored = dict(body=deepcopy(original), writes=0)
    technical = dict(current_runtime={'unchanged_financial': 'runtime189'})
    correction = dict(original_successor_row_ref='row')
    row = dict(new_comparison_id='selected')
    refs = dict(technical=technical, correction=correction, row=row)
    monkeypatch.setattr(zero, '_read', lambda ref, workspace: refs[ref])
    monkeypatch.setattr(session, 'load_session', lambda *a, **kw:
                        (deepcopy(stored['body']), 'existing-projection', 'old-revision'))
    def save(ledger, body, path, *, expected):
        assert expected == 'old-revision' and path == 'existing-projection'
        assert body['provider_execution_repairs'] == original['provider_execution_repairs']
        assert {key for key in set(body) | set(original) if body.get(key) != original.get(key)} == {
            'logical_reference_corrections'}
        stored.update(body=deepcopy(body), writes=stored['writes']+1)
    monkeypatch.setattr(session, '_save', save)
    def validate(actual_row, body, workspace, *, new_spec):
        assert actual_row == row and new_spec == original['comparisons'][0]
        assert len(body['logical_reference_corrections']) == 1
        assert body['provider_execution_repairs'] == original['provider_execution_repairs']
    monkeypatch.setattr(zero, 'validate_zero_account_successor', validate)
    class Ledger:
        workspace = 'isolated-fixture'
        version = 189
        def status(self):
            versions = [{} for _ in range(190)]
            versions[189] = dict(runtime=technical['current_runtime'])
            return dict(state=dict(active_version=self.version, versions=versions,
                                   pending=None, lease=None))
    return Ledger(), stored, technical


def test_correction_uses_its_own_append_only_field_and_is_idempotent(monkeypatch):
    ledger, stored, _ = registration_case(monkeypatch)
    first = zero.record_authorized_plan_correction(ledger, 'correction', 'technical')
    second = zero.record_authorized_plan_correction(ledger, 'correction', 'technical')
    assert first == second and stored['writes'] == 1
    assert stored['body']['logical_reference_corrections'] == [first]


@pytest.mark.parametrize('failure', ['engineering_chain', 'wrong_Source'])
def test_production_registration_rejects_fixture_or_unadopted_Source(monkeypatch, failure):
    ledger, stored, technical = registration_case(monkeypatch)
    if failure == 'engineering_chain':
        technical['engineering_fixture'] = True
    else:
        ledger.version = 188
    with pytest.raises(EvidenceError):
        zero.record_authorized_plan_correction(ledger, 'correction', 'technical')
    assert stored['writes'] == 0 and 'logical_reference_corrections' not in stored['body']
