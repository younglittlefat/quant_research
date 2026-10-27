import json
from copy import deepcopy
from pathlib import Path
import sys

import pytest
from quant_research.core.experiment import EvidenceError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from run_native_fire_batch import exclude_closed_inputs, reference


def _save(path, value):
    path.write_text(json.dumps(value), encoding='utf8')
    return reference(path)


@pytest.fixture
def projection(tmp_path):
    rows = [
        dict(item='closed', cohort='2024', cell_key='a/2024', comparison_id='a'),
        dict(item='other_year', cohort='2025', cell_key='b/2025', comparison_id='b'),
    ]
    lane = dict(schema='native_FIRE_cumulative_closure_index_v1', closed=2,
                historical_native_closures=rows)
    lane_ref = _save(tmp_path/'lane.json', lane)
    closure = dict(schema='native_history_closure_index',
                   machine_verified_closure=dict(global_closed=2),
                   latest_lane_closure_indexes=dict(FIRE=lane_ref))
    closure_ref = _save(tmp_path/'closure.json', closure)
    status = dict(schema='native_period_status_projection_v2', confirmed=2,
                  lanes=dict(FIRE=dict(closed=2)),
                  machine_verified_closure=dict(global_closed=2, FIRE=dict(closed=2)),
                  closure_index_ref=closure_ref)
    path = tmp_path/'status.json'
    _save(path, status)
    return path


def test_skips_only_already_closed_same_cohort_without_mutating_input(projection):
    request = dict(cohort='2024', contract_request=dict(
        cohort='2024', items=['closed', 'fresh', 'other_year']))
    original = deepcopy(request)
    selected, proof = exclude_closed_inputs(request, projection)
    assert request == original
    assert selected['contract_request']['items'] == ['fresh', 'other_year']
    assert [row['item'] for row in proof['already_closed']] == ['closed']
    assert proof['production_writes'] == proof['financial_calls'] == 0


def test_closed_retained_stage_does_not_rewrite_original_scope(projection):
    request = dict(cohort='2024', contract_request=dict(cohort='2024', items=['closed']),
                   retained_preparation_ref={'path': 'retained'})
    with pytest.raises(ValueError, match='original retained-stage recovery'):
        exclude_closed_inputs(request, projection)


def test_changed_index_or_inconsistent_progress_is_rejected(projection):
    status = json.loads(projection.read_bytes())
    lane = json.loads(Path(json.loads(Path(status['closure_index_ref']['path']).read_bytes())
                           ['latest_lane_closure_indexes']['FIRE']['path']).read_bytes())
    lane['closed'] = 1
    lane_path = Path(json.loads(Path(status['closure_index_ref']['path']).read_bytes())
                     ['latest_lane_closure_indexes']['FIRE']['path'])
    lane_path.write_text(json.dumps(lane), encoding='utf8')
    request = dict(cohort='2024', contract_request=dict(cohort='2024', items=['fresh']))
    with pytest.raises(EvidenceError, match='frozen input changed'):
        exclude_closed_inputs(request, projection)
