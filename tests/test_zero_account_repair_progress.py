"""An exact successor satisfies its failed zero-account requirement once."""
from copy import deepcopy

import pytest

from quant_research.continuity import campaign_delivery, campaign_zero_account_repair as zero
from quant_research.continuity.delivery import _progress
import quant_research.continuity.delivery as delivery
from quant_research.core.experiment import EvidenceError
from test_campaign_zero_account_repair import fixture, saved


def progress_case(tmp_path, monkeypatch):
    row, body, new_spec, _, _, _ = fixture(tmp_path)
    old = body['comparisons'][0]
    old['name'] = new_spec['name'] = 'original native candidate'
    row['zero_account_proof_ref'] = zero.capture_zero_account_proof(old, body['deliveries'][0],
        row['old_binding_ref'], row['old_failure_ref'], tmp_path, tmp_path/'proof-with-name', require_nas=False)
    body['comparisons'].append(new_spec)
    review = saved(tmp_path, 'saved-economic-review.json', {'fixture': 'successor only'})
    body['deliveries'].append({'comparison_id': new_spec['comparison_id'], 'economic_review_ref': review})
    body.update(lane='adaptive_etf_rotation', campaigns=[], completion_contract={'minimum_candidates': 1})
    row_ref = saved(tmp_path, 'successor-row.json', row)
    packet = {'schema': 'native_provider_execution_repair_v2',
              'previous_binding_ref': row['old_binding_ref'], 'next_binding_ref': row['new_binding_ref'],
              'zero_account_repair_refs': {new_spec['comparison_id']: row_ref}}
    def frozen(state, plan_ref, workload_ref, account_root, workspace):
        return next(s for s in body['comparisons'] if s['plan_ref'] == plan_ref)
    def inspect(spec, body, state, workspace, **kw):
        good = spec['comparison_id'] == new_spec['comparison_id']
        return {'backtested': good, 'missing_roles': [] if good else list(spec['accounts']),
                'errors': [] if good else ['original pre-worker failure: no accounts'],
                'cohorts': {}, 'comparisons': {}}, good, []
    monkeypatch.setattr(campaign_delivery, 'comparison_spec', frozen)
    monkeypatch.setattr(delivery, 'inspect_comparison', inspect)
    monkeypatch.setattr(delivery, 'verify_review', lambda *a, **kw: [review])
    state = {'trials': {}, 'versions': [{'sha256': 'unchanged', 'mandate': {}}], 'active_version': 0}
    return row, body, state, packet, new_spec


def test_exact_zero_account_successor_completes_once_without_hiding_old_failure(tmp_path, monkeypatch):
    row, body, state, packet, _ = progress_case(tmp_path, monkeypatch)
    before = _progress(body, state, tmp_path)
    assert (before['N'], before['M'], before['R']) == (0, 1, 1)
    body['provider_execution_repairs'] = [packet]
    after = _progress(body, state, tmp_path)
    assert (after['N'], after['M'], after['R']) == (1, 1, 1) and after['ready']
    old = next(r for r in after['candidates'] if r['comparison_id'] == row['old_comparison_id'])
    assert not old['backtested'] and not old['comparable'] and not old['economic_review']
    assert old['errors'] == ['original pre-worker failure: no accounts']
    assert old['requirement_id'] == row['new_comparison_id']
    assert len(after['candidates']) == 2 and body['deliveries'][0]['status'] == 'blocked'


def test_registered_successor_changed_NI_cannot_fill_the_old_requirement(tmp_path, monkeypatch):
    _, body, state, packet, new_spec = progress_case(tmp_path, monkeypatch)
    body['provider_execution_repairs'] = [packet]
    new_spec['accounts'] = deepcopy(new_spec['accounts'])
    new_spec['accounts']['candidate']['identity']['different'] = True
    with pytest.raises(EvidenceError, match='full account NI|12 full NIs'):
        _progress(body, state, tmp_path)


def test_successor_without_actual_comparable_result_does_not_complete(tmp_path, monkeypatch):
    _, body, state, packet, new_spec = progress_case(tmp_path, monkeypatch)
    body['provider_execution_repairs'] = [packet]
    def not_started(spec, body, state, workspace, **kw):
        return {'backtested': False, 'missing_roles': list(spec['accounts']),
                'errors': ['unstarted'], 'cohorts': {}, 'comparisons': {}}, False, []
    monkeypatch.setattr(delivery, 'inspect_comparison', not_started)
    result = _progress(body, state, tmp_path)
    assert (result['N'], result['M'], result['R']) == (0, 0, 0) and not result['ready']
