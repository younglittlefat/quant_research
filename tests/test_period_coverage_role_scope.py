"""Frozen optional AER controls must not erase funded annual coverage.

Only offline records are constructed; no financial replay or central writes.
"""
from copy import deepcopy

import pytest

from quant_research.adapters.storage import write_json
from quant_research.continuity import period_coverage as coverage
from quant_research.continuity.delivery import candidate_identity
from quant_research.continuity.session import reference
from quant_research.core.experiment import Experiment, canonical_hash
from quant_research_signal_runtime.role_batch import SCHEMA
from test_period_coverage import fixture_plan


LANE = 'adaptive_etf_rotation'
SCENARIOS = [('normal', 1., 1), ('cost', 4., 1), ('delay', 1., 2)]


@pytest.fixture
def case(tmp_path):
    raw, _, _ = fixture_plan(tmp_path)
    raw['lane'] = LANE
    write_json(tmp_path/'period.json', raw)
    period_ref = reference(tmp_path/'period.json')
    period, _ = coverage.load_plan(period_ref, tmp_path, lane=LANE,
                                   started_at='2024-12-31T00:00:00Z')
    windows = {name: {'start': days[0], 'end': days[-1]}
               for name, days in coverage.cohorts(period).items()}
    definition = Experiment('frozen-candidate', LANE, 1, 'fixture mechanism',
        'fixture hypothesis', 'fixture falsifier', 'original formula', 'fixture_formula',
        ('fixture',), 'causal', 'fixture universe', 'matched control', 'fixture delta',
        20, .01, 0., 0.).to_dict()
    mandatory = ['candidate', 'control:matched', 'control:core']
    evidence = tmp_path/'absence.json'
    write_json(evidence, {'status': 'no_source_ready_signal'})
    scope = {'mandatory': mandatory, 'supplemental': ['control:old'], 'absent': {
        'cash_start_2020': {'control:old': {'reason': 'Original source history not ready.',
                                          'evidence_ref': reference(evidence)}}}}
    providers = {name: {role: {'function': 'fixture', 'cohort': name, 'role': role}
                       for role in [*mandatory, 'deployed',
                                    *([] if name == 'cash_start_2020' else ['control:old'])]}
                 for name in windows}
    evaluation = {'schema': 'campaign_evaluation_spec_v1', 'evaluator': 'aer_descriptive_v1',
                  'gate': {'rule': 'aer_event_activity_v1', 'base': 'deployed',
                           'control': 'control:matched', 'criteria': {
                               'activity_definition': 'event_blocks_v2',
                               'minimum_interventions': 12, 'minimum_weight_gap': .125},
                           'group_contract': None}}
    manifest = {'schema': SCHEMA, 'lane': LANE, 'task_scope': 'research',
        'target': 'deployed', 'base_strategy_id': 'real-base-fixture', 'windows': windows,
        'items': {'frozen-candidate': {'definition': definition, 'providers': providers,
                                     'evaluation_spec': evaluation, 'role_scope': scope}}}
    plans, specs, rows = {}, [], []
    for name, days in coverage.cohorts(period).items():
        jobs = [[role+':'+s, role, cost, delay, False]
                for role in providers[name] for s, cost, delay in SCENARIOS]
        accounts = {}
        for role, _, cost, delay, _ in jobs:
            identity = {'initial_cash': 50000., 'cost': cost, 'delay': delay,
                        'withdrawal': False, 'engine': 'ActualDailyETF',
                        'execution_units': None, 'slot_limit': None,
                        'account_window': windows[name]}
            accounts[role] = {'identity': identity, 'account_id': canonical_hash(identity)}
        for s, _, _ in SCENARIOS:
            accounts['base:candidate:'+s] = deepcopy(accounts['deployed:'+s])
        pairs = {role: ['candidate:'+role.rsplit(':', 1)[1], role]
                 for role in accounts if not role.startswith('candidate:')}
        plans[name] = {'lane': LANE, 'experiments': [definition], 'initial_cash': 50000.,
            'roles': [job[0] for job in jobs], 'account_jobs': jobs,
            'evaluation_spec': evaluation,
            'evaluation_inputs': {'providers': {r: canonical_hash(v) for r, v in providers[name].items()}},
            'delivery_contract': {'base_role': 'deployed', 'base_provider': {}},
            'feasibility': {'frozen-candidate': {'role_scope': deepcopy(scope)}}}
        spec = {'kind': 'campaign', 'item_id': 'frozen-candidate',
                'candidate_id': candidate_identity(definition), 'initial_cash': 50000.,
                'candidate_role': 'candidate:normal', 'base_role': 'deployed',
                'candidate_accounts': ['candidate:'+s for s, _, _ in SCENARIOS],
                'window': windows[name], 'sessions': list(days), 'pairs': pairs,
                'accounts': accounts}
        row = {'candidate_id': spec['candidate_id'], 'comparable': True, 'economic_review': True,
               'cohorts': {k: {**windows[name], 'sessions': len(days)} for k in pairs},
               'period_accounts': {r: {'opening_cash_start': True,
                                      'calendar_sha256': canonical_hash(days)} for r in accounts}}
        specs.append(spec)
        rows.append(row)
    body = {'scope': 'research', 'lane': LANE, 'started_at': '2024-12-31T00:00:00Z',
            'period_coverage_policy': coverage.POLICY, 'period_plan_ref': period_ref,
            'deliveries': []}

    def publish():
        write_json(tmp_path/'roles.json', manifest)
        for name, spec, row in zip(windows, specs, rows):
            plan = plans[name]
            plan['delivery_contract']['base_provider'] = {
                'function': 'prepare_base', 'strategy_id': 'real-base-fixture',
                'config': {'manifest_ref': reference(tmp_path/'roles.json')}}
            write_json(tmp_path/(name+'-campaign.json'), plan)
            campaign_id = canonical_hash(plan)
            spec.update(plan_ref=reference(tmp_path/(name+'-campaign.json')),
                        campaign_id=campaign_id,
                        comparison_id='campaign:'+campaign_id+':frozen-candidate')
            row['comparison_id'] = spec['comparison_id']

    publish()
    return body, manifest, plans, specs, rows, publish, tmp_path


def observe(case):
    body, _, _, specs, rows, _, root = case
    return coverage.progress(body, specs, rows, root)


def test_explicit_absence_keeps_all_funded_years_without_changing_any_record(case):
    before = deepcopy(case[:5])
    result, refs = observe(case)
    assert result['ready'] and result['completed'] == result['planned'] == 6, result
    assert result['missing_cohorts'] == result['errors'] == []
    assert case[:5] == before
    assert reference(case[-1]/'absence.json') in refs


def test_unscoped_cohorts_still_require_identical_role_sets(case):
    _, manifest, _, _, _, publish, _ = case
    del manifest['items']['frozen-candidate']['role_scope']
    publish()
    result, _ = observe(case)
    assert not result['ready'] and result['completed'] == 5
    assert 'roles, funding or execution differ' in str(result['errors'])


@pytest.mark.parametrize('field,value', [('initial_cash', 60000.), ('cost', 2.),
    ('delay', 3), ('engine', 'DifferentEngine'), ('withdrawal', True),
    ('execution_units', {'lot': 1}), ('slot_limit', 3)])
def test_present_supplemental_execution_changes_cannot_be_hidden(case, field, value):
    spec = case[3][-1]
    spec['accounts']['control:old:normal']['identity'][field] = value
    assert not observe(case)[0]['ready']


@pytest.mark.parametrize('role', ['candidate:normal', 'deployed:normal',
    'base:candidate:normal', 'control:matched:normal', 'control:core:normal',
    'control:old:cost'])
def test_required_or_partial_supplemental_scenario_cannot_disappear(case, role):
    spec, row = case[3][-1], case[4][-1]
    del spec['accounts'][role]
    row['period_accounts'].pop(role)
    spec['pairs'].pop(role, None)
    row['cohorts'].pop(role, None)
    assert not observe(case)[0]['ready']


@pytest.mark.parametrize('change', ['missing_absence', 'false_absence', 'primary_optional',
    'missing_mandatory_provider', 'unknown_provider', 'provider_binding',
    'definition', 'window', 'pair', 'unknown_account', 'scope_changes_between_cohorts'])
def test_role_scope_is_bound_to_original_manifest_and_actual_comparison(case, change):
    _, manifest, plans, specs, rows, publish, root = case
    item = manifest['items']['frozen-candidate']
    scope = item['role_scope']
    if change == 'missing_absence': scope['absent'] = {}
    elif change == 'false_absence': scope['absent']['cash_start_2021'] = deepcopy(scope['absent']['cash_start_2020'])
    elif change == 'primary_optional':
        scope['mandatory'].remove('control:matched'); scope['supplemental'].append('control:matched')
    elif change == 'missing_mandatory_provider': del item['providers']['cash_start_2020']['control:core']
    elif change == 'unknown_provider': item['providers']['cash_start_2021']['unknown'] = {'fixture': True}
    elif change == 'provider_binding': plans['cash_start_2021']['evaluation_inputs']['providers']['candidate'] = 'unbound'
    elif change == 'definition': item['definition'] = {**item['definition'], 'formula': 'different formula'}
    elif change == 'window': manifest['windows']['cash_start_2020'] = {'start': '2020-01-03', 'end': '2020-12-31'}
    elif change == 'pair': specs[-1]['pairs']['control:old:normal'] = ['candidate:cost', 'control:old:normal']
    elif change == 'unknown_account':
        specs[-1]['accounts']['unknown:normal'] = deepcopy(specs[-1]['accounts']['candidate:normal'])
        rows[-1]['period_accounts']['unknown:normal'] = deepcopy(rows[-1]['period_accounts']['candidate:normal'])
    publish()
    if change == 'scope_changes_between_cohorts':
        altered = deepcopy(manifest)
        altered['items']['frozen-candidate']['role_scope']['absent']['cash_start_2020']['control:old']['reason'] = 'different frozen scope'
        write_json(root/'other-manifest.json', altered)
        plan = deepcopy(plans['cash_start_2024'])
        plan['delivery_contract']['base_provider']['config']['manifest_ref'] = reference(root/'other-manifest.json')
        write_json(root/'other-campaign.json', plan)
        specs[-1].update(plan_ref=reference(root/'other-campaign.json'), campaign_id=canonical_hash(plan),
                        comparison_id='campaign:'+canonical_hash(plan)+':frozen-candidate')
        rows[-1]['comparison_id'] = specs[-1]['comparison_id']
    assert not observe(case)[0]['ready']


@pytest.mark.parametrize('filename', ['roles.json', 'absence.json', 'cash_start_2020-campaign.json'])
def test_changed_frozen_bytes_are_rejected(case, filename):
    write_json(case[-1]/filename, {'changed_after_freeze': True})
    assert not observe(case)[0]['ready']
