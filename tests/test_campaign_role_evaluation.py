"""Public role names adapt to the original campaign evaluator without replaying accounts."""
import copy
import json

import numpy as np
import pandas as pd
import pytest

from quant_research.adapters.storage import json_value
from quant_research.core import evaluation
from quant_research.core.experiment import EvidenceError


def cases():
    dates = pd.bdate_range('2020-11-02', periods=120)
    rng = np.random.default_rng(31)
    modern, legacy, base_daily = {}, {}, {}
    names = (('candidate', 'candidate'), ('control:control', 'control'), ('control:reverse', 'reverse'),
             ('actual_deployed', None))
    for role, old_role in names:
        for variant in ('normal', 'cost', 'delay'):
            table = {'daily_equity': pd.DataFrame({'trade_date': dates,
                                                  'daily_return': rng.normal(.0002, .004, len(dates))})}
            modern[role+':'+variant] = table
            suffix = '' if variant == 'normal' else '_'+variant
            if old_role is None:
                base_daily['base:candidate'+suffix] = table
            else:
                legacy[old_role+suffix] = table
    item = {'accounts': legacy, 'base_daily': base_daily, 'interventions': 17,
            'comparison_protocol': 'descriptive_comparison_v1', 'implementation_check': {},
            'stateful': False, 'fire': False, 'context': None}
    context = {'roles': [role for role, _ in names],
               'variants': {'normal': (1., 1), 'cost': (2., 1), 'delay': (1., 2)},
               'mandate': {'target': 'actual_deployed'}}
    return item, {**item, 'accounts': modern, 'base_daily': None, 'context': context}


def canonical(value):
    return json.dumps(json_value(value), sort_keys=True, allow_nan=False)


@pytest.mark.parametrize('interventions,stateful,implementation', [
    (17, False, {}), (4, False, {}),
    (17, False, {'historical_absence': {'required_instruments': ['absent_original_leg']}}),
    (0, True, {}),
])
def test_public_role_and_legacy_campaign_results_are_exact(interventions, stateful, implementation):
    legacy, modern = cases()
    for item in (legacy, modern):
        item.update(interventions=interventions, stateful=stateful, implementation_check=implementation)
    before = copy.deepcopy(modern)
    expected = evaluation.campaign_v1(legacy['accounts'], interventions=interventions,
        comparison_protocol=legacy['comparison_protocol'], implementation_check=implementation,
        stateful=stateful, base_daily=legacy['base_daily'])
    assert canonical(evaluation._campaign_evaluation(legacy)) == canonical(expected)
    actual = evaluation._campaign_evaluation(modern)
    assert canonical(actual) == canonical(expected)
    assert set(actual['base_comparisons']) == {'base:candidate', 'base:candidate_cost', 'base:candidate_delay'}
    assert modern['context'] == before['context']
    for name in modern['accounts']:
        pd.testing.assert_frame_equal(modern['accounts'][name]['daily_equity'],
                                      before['accounts'][name]['daily_equity'], check_exact=True)


@pytest.mark.parametrize('role', ['candidate', 'control:control', 'control:reverse', 'actual_deployed'])
def test_public_campaign_rejects_a_missing_required_role(role):
    _, item = cases()
    item['context']['roles'].remove(role)
    with pytest.raises(EvidenceError, match='needs candidate, mechanism control, reverse and true Base'):
        evaluation._campaign_evaluation(item)


@pytest.mark.parametrize('account', ['candidate:normal', 'control:control:cost', 'control:reverse:delay',
                                    'actual_deployed:normal', 'actual_deployed:cost', 'actual_deployed:delay'])
def test_public_campaign_rejects_a_missing_account_scenario(account):
    _, item = cases()
    del item['accounts'][account]
    with pytest.raises(EvidenceError, match='lacks declared account scenarios'):
        evaluation._campaign_evaluation(item)


def test_public_campaign_rejects_a_missing_declared_variant():
    _, item = cases()
    del item['context']['variants']['delay']
    with pytest.raises(EvidenceError, match='normal, cost and delay variants'):
        evaluation._campaign_evaluation(item)
