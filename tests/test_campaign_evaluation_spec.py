"""Campaign evaluation spec (execution skeleton 3b-1): the default changes nothing; a declared spec is frozen."""
import json

import pytest

from quant_research.adapters.storage import json_value, read_json
from quant_research.core import evaluation
from quant_research.core.experiment import EvidenceError
from test_campaign_delivery import campaign_case, run

FIELDS = ('interventions', 'comparison', 'cost_comparison', 'delay_comparison', 'reverse_comparison', 'inference',
          'year_windows', 'qualification', 'base_comparisons')
SCHEMA = evaluation.CAMPAIGN_SPEC_SCHEMA


def canon(value):
    return json.dumps(json_value(value), sort_keys=True, allow_nan=False)


def test_default_campaign_plan_records_no_spec(tmp_path, monkeypatch):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch)
    run(ledger, adapter, root)
    assert 'evaluation_spec' not in read_json(root/adapter.lane/'plan.json')


def test_declared_default_spec_is_frozen_and_changes_no_result_field(tmp_path, monkeypatch):
    results = {}
    for name, declared in (('undeclared', None), ('declared', evaluation.DEFAULT_CAMPAIGN_SPEC)):
        ledger, adapter, root = campaign_case(tmp_path/name, monkeypatch)
        if declared is not None:
            adapter.evaluation_spec = declared
        results[name] = run(ledger, adapter, root)[0]
        plan = read_json(root/adapter.lane/'plan.json')
        assert plan.get('evaluation_spec') == (evaluation.DEFAULT_CAMPAIGN_SPEC if declared is not None else None)
    for field in FIELDS:
        assert canon(results['declared'][field]) == canon(results['undeclared'][field]), field


@pytest.mark.parametrize('declared, message', [
    ({'schema': SCHEMA, 'evaluator': 'unknown', 'gate': {'rule': 'campaign_gate_v1'}}, 'unknown campaign evaluator'),
    ({'schema': SCHEMA, 'evaluator': 'campaign_v1', 'gate': {'rule': 'unknown'}}, 'unknown campaign evidence gate'),
    ({'schema': SCHEMA, 'evaluator': 'campaign_v1', 'gate': {'rule': 'campaign_gate_v1', 'minimum': 6}}, 'not accepted'),
    ({'schema': SCHEMA, 'evaluator': 'campaign_v1'}, 'exactly'),
    ({'schema': 'other', 'evaluator': 'campaign_v1', 'gate': {'rule': 'campaign_gate_v1'}}, 'exactly'),
    ({'schema': SCHEMA, 'evaluator': 'campaign_v1', 'gate': {'rule': 'campaign_gate_v1'}, 'note': 'x'}, 'exactly'),
    ({'schema': SCHEMA, 'evaluator': 'campaign_v1', 'gate': {'rule': 'campaign_gate_v1', 'level': float('nan')}}, 'plain JSON'),
])
def test_malformed_spec_is_refused_before_any_target(tmp_path, monkeypatch, declared, message):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch)
    adapter.evaluation_spec = declared
    called = []
    monkeypatch.setattr(adapter, 'targets', lambda *a, **k: called.append(a))
    with pytest.raises(EvidenceError, match=message):
        run(ledger, adapter, root)
    assert called == [] and not (root/adapter.lane/'plan.json').exists()


def test_a_declared_spec_cannot_resume_a_campaign_frozen_without_it(tmp_path, monkeypatch):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, count=2)
    run(ledger, adapter, root, limit=1)
    adapter.evaluation_spec = evaluation.DEFAULT_CAMPAIGN_SPEC
    with pytest.raises(EvidenceError, match='resume differs from frozen campaign'):
        run(ledger, adapter, root)


def test_a_declared_evaluator_runs_and_cannot_write_runner_fields(tmp_path, monkeypatch):
    seen = []

    def owned(item):
        seen.append(sorted(item))
        return {'qualification': {}, 'status': 'promising'}
    monkeypatch.setitem(evaluation.CAMPAIGN_EVALUATORS, 'fixture_owned', owned)
    monkeypatch.setitem(evaluation.CAMPAIGN_EVALUATOR_GATES, 'fixture_owned', {'campaign_gate_v1'})
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch)
    adapter.evaluation_spec = {'schema': SCHEMA, 'evaluator': 'fixture_owned', 'gate': {'rule': 'campaign_gate_v1'}}
    with pytest.raises(EvidenceError, match='runner-owned result field'):
        run(ledger, adapter, root)
    assert seen == [['accounts', 'base_daily', 'comparison_protocol', 'context', 'fire', 'implementation_check',
                     'interventions', 'stateful']]
    assert read_json(root/adapter.lane/'plan.json')['evaluation_spec']['evaluator'] == 'fixture_owned'
