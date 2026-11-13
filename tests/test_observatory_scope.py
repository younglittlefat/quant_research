from copy import deepcopy

from fastapi.testclient import TestClient
import pytest

from quant_research_observatory.app import create_app
from quant_research_observatory.data import project_index, summarize
from quant_research_observatory.scope import assign_ownership, select_scope
from test_observatory_data import fixture_index, LANE
from test_observatory_app import service


def mixed_index():
    base = fixture_index()
    task = base['tasks'][0]
    original = base['comparisons'][0]
    rows = [original, {**original, 'candidate_id': 'imported', 'comparison_id': 'imported',
                      'provider_id': None, 'binding_ref': {'sha256': 'f' * 64}},
            {**original, 'candidate_id': 'unknown', 'comparison_id': 'unknown', 'plan_hash': None}]
    members = [{'lane': LANE, 'candidate_id': 'historical-only', 'aliases': ['Old definition']}]
    index = project_index([task], rows, [], members)
    index.update(source_revision='one', generated_at='today', source={})
    return index


def test_membership_uses_registration_not_origin_name_directory_or_success():
    snapshot = mixed_index()
    main, history, unknown = (select_scope(snapshot, scope) for scope in
                              ('quant_research', 'historical_reference', 'unverified'))
    assert [s['id'] for s in main['strategies']] == ['cid']
    assert main['strategies'][0]['status'] == 'registered'  # No result required.
    assert {s['id'] for s in history['strategies']} == {'historical-only', 'imported'}
    assert [s['id'] for s in unknown['strategies']] == ['unknown']
    snapshot['tasks'][0]['origin_workspace'] = 'D:/git/quant-research-lookalike'
    snapshot['tasks'][0]['flow_identity'] = {}
    snapshot['strategies'][1]['origin'] = 'framework_research'
    assign_ownership(snapshot)
    assert select_scope(snapshot, 'quant_research')['stats']['strategy_count'] == 0


def test_migrated_old_identity_survives_but_imported_results_do_not_fill_coverage():
    snapshot = fixture_index()
    snapshot['comparisons'][0]['binding_ref'] = {'sha256': 'f' * 64}
    imported = snapshot['comparisons'][1]
    imported.update(provider_id=None, binding_ref={'sha256': 'f' * 64},
                    status='completed', economic_review=True)
    assign_ownership(snapshot)
    before = deepcopy(snapshot)
    selected = select_scope(snapshot, 'quant_research')
    assert snapshot == before  # View selection never rewrites source evidence.
    assert selected['strategies'][0]['ownership_label'] == '旧策略迁入'
    assert len(selected['comparisons']) == 1
    assert 'cash_start_2021' in selected['strategies'][0]['coverage']['missing']
    assert selected['stats']['strategy_count'] == 1


def test_scope_changes_counts_rankings_details_together_and_preserves_live():
    svc = service(); svc._snapshot = mixed_index()
    svc._live = {'status': 'available', 'strategies': [{'strategy_id': 'legacy-live', 'lane_id': LANE, 'status': 'configured'}]}
    with TestClient(create_app(svc, start=False)) as client:
        default = client.get('/api/overview').json()
        assert default['stats']['strategy_count'] == 1
        assert default['scope_counts'] == {'quant_research': 1, 'historical_reference': 2, 'unverified': 1}
        for scope, count in [('quant_research', 1), ('historical_reference', 2), ('unverified', 1)]:
            overview = client.get('/api/overview', params={'scope': scope}).json()
            lane = client.get('/api/lanes/' + LANE, params={'scope': scope}).json()
            assert overview['stats']['strategy_count'] == len(lane['strategies']) == count
            assert overview['live'] == default['live']
            assert lane['lane']['stats']['strategies'] == count
            assert all(row['research_scope'] == scope for row in lane['strategies'])
        assert client.get('/api/overview?scope=anything').status_code == 422
        with pytest.raises(KeyError):
            # Real detail reader must use the selected snapshot, not all history.
            from quant_research_observatory.data import ObservatoryData
            ObservatoryData.strategy_detail(object(), svc.snapshot('quant_research'), LANE, 'imported')


def test_legacy_binding_alone_cannot_enter_main_but_real_campaign_can():
    snapshot = fixture_index(); row = snapshot['comparisons'][0]
    row.update(kind='campaign', trial_id=None, binding_ref={'sha256': 'f' * 64})
    assign_ownership(snapshot)
    assert row['research_scope'] == 'historical_reference'
    ref = {'path': 'original.json', 'sha256': 'e' * 64}
    row.update(plan_ref=ref, workload_ref=ref, accounts_digest='d' * 64)
    assign_ownership(snapshot)
    assert row['research_scope'] == 'quant_research'


def test_old_and_split_workflow_records_remain_project_research():
    snapshot = fixture_index()
    task = snapshot['tasks'][0]
    task['flow_identity'] = {'runner.py': 'a' * 64, 'checks:continuity/session.py': 'b' * 64,
                             'checks:adapters/storage.py': 'c' * 64}
    for row in snapshot['comparisons']:
        row.pop('mandate_sha256')
        row.pop('candidate_normal_id')
    assign_ownership(snapshot)
    assert select_scope(snapshot, 'quant_research')['stats']['comparison_count'] == 2
