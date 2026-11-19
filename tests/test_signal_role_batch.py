"""Public role-batch lifecycle on SQLite fixtures and real native ETF books."""
from copy import deepcopy

import pytest

from quant_research import runner
from quant_research.adapters.storage import RunStore, read_json
from quant_research.continuity import session
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from quant_research.core.experiment import EvidenceError
from quant_research_signal_runtime import observation, release, reporting, role_batch, trend_provider, workflow
from quant_research_signal_runtime.provider import reference
from test_campaign_delivery import NativeCampaignETF, campaign_case, prepare_campaign_fixture
from test_provider_campaign import spec as evaluation_spec


def prepare_role_fixture(request):
    """The existing real native fixture with its input carried by provider config."""
    prepared = prepare_campaign_fixture({**request, 'data_refs': [request['config']['price_ref']]})
    prepared['adapter'].account_window = dict(request['window'])
    prepared['details']['implementation'] = {'version': 2,
        'signal_start': str(prepared['sessions'][0].date()), 'required_instruments': [], 'participation': {}}
    return prepared


def role_case(tmp_path, monkeypatch, *, memory_budget=4 << 30, concurrency=1):
    ledger, native, _ = campaign_case(tmp_path, monkeypatch)
    mandate = deepcopy(ledger.mandate(ledger.status()['state']))
    mandate['constraints']['assets'] = list(native.quotes['close'].columns)
    base = mandate['benchmarks'][mandate['target']]
    base.update(entrypoint=reference(__file__), function='prepare_role_fixture')
    base['config']['price_ref'] = base['reference_refs'][0]
    base['strategy_id'] = 'native-role-batch-fixture'
    ledger.revise({'mandate': mandate, 'reason': 'Explicit fixture Base strategy identity',
                   'authorization_ref': reference(tmp_path/'prices.csv')})
    window = {'start': str(native.evaluation_sessions[0].date()),
              'end': str(native.evaluation_sessions[-1].date())}
    store = RunStore(tmp_path/'role-input')
    store.freeze('period.json', {'windows': {'continuous': window}})
    period_ref = reference(store.root/'period.json')

    def current_task(*args):
        body, _, _ = session.load_session(ledger)
        return {**body, 'period_plan_ref': period_ref}

    monkeypatch.setattr(workflow, 'task', current_task)
    monkeypatch.setattr(workflow, 'period_windows', lambda *args: ({'strategy_ids': ['C0']}, {'continuous': window}))
    monkeypatch.setattr(release, 'runtime_paths', lambda *args: set())
    monkeypatch.setattr(release, 'freeze_release', lambda *args: {'fixture': 'Actual Git provenance tested separately'})
    monkeypatch.setattr(release, 'verify_release', lambda *args, **kwargs: {'fixture': 'Actual Git provenance tested separately'})
    monkeypatch.setattr(observation.Guard, 'install', lambda self: None)
    providers = {'candidate': {**deepcopy(base), 'config': {**base['config'], 'instrument': 'A0'}},
                 'base': deepcopy(base),
                 'control:parent': {**deepcopy(base), 'config': {**base['config'], 'instrument': 'RISK'}}}
    freeze_calls = []

    def fixture_freeze(config, *, workspace, destination):
        freeze_calls.append((config, workspace, destination))
        return {'providers': {'continuous': deepcopy(providers)},
                'scope': {'concurrency': concurrency, 'process_tree_rss_bytes': memory_budget, 'task_seconds': 300}}

    monkeypatch.setattr(trend_provider, 'freeze_declaration', fixture_freeze)
    monkeypatch.setattr(trend_provider, 'LANE', mandate['lane'])
    store.freeze('feasibility.json', {
        'classification': 'variant', 'parent_mechanism': 'Synthetic native account fixture',
        'history_refs': [reference(tmp_path/'prices.csv')], 'source_status': 'available',
        'coverage': 'Complete deterministic fixture calendar', 'publication_frequency': 'Every twenty fixture sessions',
        'effective_events': 4, 'vintage_status': 'verified', 'question': 'Keep explicit role identity across continuation',
        'decision': 'proceed_historical', 'reason': 'Engineering-only deterministic account data',
        'next_step': 'Exercise the common batch lifecycle'})
    definition = native.specs[0].to_dict()
    # Historical declarations omit these defaults; runner registration expands
    # them. Base lookup and continuation must preserve the same economic study.
    for name in ('timezone', 'decision_time', 'execution_time'):
        definition.pop(name)
    store.freeze('declaration.json', {'schema': role_batch.SCHEMA,
        'output_root': str(tmp_path/'role-output'), 'account_cache': str(tmp_path/'role-cache'),
        'items': {'C0': {'definition': definition, 'provider_module': trend_provider.__name__,
            'provider_input': {'cohorts': {'continuous': {'specifications': {'candidate': {'definition': definition}}}},
                               'fixture': 'Only provider freeze is substituted'},
            'evaluation_spec': evaluation_spec(), 'feasibility_ref': reference(store.root/'feasibility.json')}}})
    frozen = workflow.freeze_batch(ledger, run_id='campaign-round',
        input_ref=reference(store.root/'declaration.json'), destination=tmp_path/'frozen-role-batch')
    assert len(freeze_calls) == 1
    assert freeze_calls[0][0]['source_release'] == {'fixture': 'Actual Git provenance tested separately'}
    manifest = read_json(tmp_path/'frozen-role-batch'/'roles.json')
    roles = manifest['items']['C0']['providers']['continuous']
    assert next(iter(roles)) == 'candidate' and set(roles) == {
        'candidate', 'research_champion', 'control:parent'}
    admitted = deepcopy(ledger.mandate(ledger.status()['state']))
    admitted['benchmarks'][admitted['target']] = read_json(tmp_path/'frozen-role-batch'/'provider.json')
    ledger.revise({'mandate': admitted, 'reason': 'Admit the fixture public role-batch Base',
                   'authorization_ref': reference(tmp_path/'prices.csv')})
    return ledger, frozen['plan_ref'], current_task, store


@pytest.mark.parametrize('memory_budget', [4 << 30, 8 << 30])
def test_freeze_retains_explicit_memory_budget(tmp_path, monkeypatch, memory_budget):
    from quant_research.continuity import provider_binding
    ledger, plan_ref, current_task, _ = role_case(tmp_path, monkeypatch, memory_budget=memory_budget)
    manifest = read_json(read_json(plan_ref['path'])['manifest_ref']['path'])
    assert manifest['scope']['process_tree_rss_bytes'] == memory_budget
    mandate = {**ledger.mandate(ledger.status()['state']), 'purpose': 'research',
               'efficiency_policy': {'execution_mode': role_batch.SCHEMA, 'require_provider_pool': False}}
    assert provider_binding._role_signal_serial(current_task(), mandate, tmp_path, dispatch=False)


def test_freeze_rejects_memory_above_authorized_ceiling(tmp_path, monkeypatch):
    with pytest.raises(EvidenceError, match='batch exceeds adopted process or memory scope'):
        role_case(tmp_path, monkeypatch, memory_budget=(8 << 30) + 1)


@pytest.mark.parametrize('changes, message', [
    ({'classification': 'historical_reconstruction'}, 'mechanism classification required'),
    ({'classification': 'duplicate'}, 'classification differs from its research task scope'),
    ({'source_status': 'reviewed_source_no_account'}, 'unknown source readiness'),
])
def test_all_research_cards_checked_before_freezing_any_provider(tmp_path, monkeypatch, changes, message):
    ledger, _, original_task, store = role_case(tmp_path, monkeypatch)
    mandate = {**ledger.mandate(ledger.status()['state']), 'purpose': 'research'}
    monkeypatch.setattr(ledger, 'mandate', lambda state: mandate)
    monkeypatch.setattr(workflow, 'task', lambda *args: {**original_task(), 'scope': 'research'})
    _, windows = workflow.period_windows({}, tmp_path)
    years = ['cash_start_'+str(year) for year in range(2020, 2027)]
    windows = {**windows, **{name: {'start': name[-4:]+'-01-02', 'end': name[-4:]+'-12-31'}
                            for name in years}}
    monkeypatch.setattr(workflow, 'period_windows',
                        lambda *args: ({'strategy_ids': ['C0', 'C1']}, windows))
    declaration = read_json(store.root/'declaration.json')
    declaration['items']['C0']['pooled_evaluation'] = {
        'evaluator': 'annual_benchmark_v1', 'annual_cohorts': years, 'continuous_cohort': 'continuous'}
    declaration['items']['C0']['evaluation_spec']['gate'] = {
        'rule': 'target_difference_gate_v1', 'pair': ['candidate', 'control:parent7'],
        'minimum': 12, 'above': .05, 'level': 'pooled', 'cohorts': years, 'on_shortfall': 'stop'}
    second = deepcopy(declaration['items']['C0'])
    second['definition']['item_id'] = 'C1'
    second['provider_input']['cohorts']['continuous']['specifications']['candidate']['definition'] = second['definition']
    card = {**read_json(store.root/'feasibility.json'), **changes}
    store.freeze('bad-second-card.json', card)
    second['feasibility_ref'] = reference(store.root/'bad-second-card.json')
    declaration['items']['C1'] = second
    store.freeze('two-item-declaration.json', declaration)

    def no_source_copy(*args, **kwargs):
        pytest.fail('Invalid later card reached source/provider freezing')

    monkeypatch.setattr(release, 'freeze_release', no_source_copy)
    destination = tmp_path/'must-not-freeze'
    with pytest.raises(EvidenceError, match=message):
        role_batch.freeze(ledger, run_id='campaign-round',
            input_ref=reference(store.root/'two-item-declaration.json'), destination=destination)
    assert not destination.exists()


@pytest.mark.parametrize('memory_budget', [4 << 30, 8 << 30])
def test_execution_uses_frozen_budget_not_new_ceiling(tmp_path, monkeypatch, memory_budget):
    from contextlib import contextmanager

    @contextmanager
    def measured_five_gib(**kwargs):
        # Exercise budget enforcement without allocating artificial gigabytes.
        yield {'peak_process_tree_rss_bytes': 5 << 30, 'observation_errors': []}

    monkeypatch.setattr(observation, 'observe_process', measured_five_gib)
    ledger, plan_ref, _, _ = role_case(tmp_path, monkeypatch, memory_budget=memory_budget)
    if memory_budget == 4 << 30:
        with pytest.raises(EvidenceError, match='batch process tree exceeded frozen resource budget'):
            workflow.run_batch(ledger, plan_ref=plan_ref)
    else:
        assert workflow.run_batch(ledger, plan_ref=plan_ref)['status'] == 'completed'


@pytest.mark.parametrize('memory_budget', [4 << 30, 8 << 30])
def test_worker_budget_matches_batch_in_preflight_and_dispatch(tmp_path, monkeypatch, memory_budget):
    budgets = []

    class Workers:
        def __init__(self, count, spec, *, budget):
            assert count == 2
            budgets.append(budget)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def start_probe(self, spec):
            return None

        def close(self):
            pass

    monkeypatch.setattr(runner, 'AccountWorkers', Workers)
    # Actual native books are tested above; this test inspects worker creation only.
    monkeypatch.setattr(runner, 'run_campaign', lambda *args, **kwargs: None)
    ledger, plan_ref, _, _ = role_case(tmp_path, monkeypatch, memory_budget=memory_budget, concurrency=2)
    assert workflow.run_batch(ledger, plan_ref=plan_ref, dry_run=True)['status'] == 'dry_run_ready'
    assert workflow.run_batch(ledger, plan_ref=plan_ref)['status'] == 'completed'
    assert budgets == [memory_budget, memory_budget]


def test_public_role_batch_runs_collects_reviews_and_reuses_success(tmp_path, monkeypatch):
    ledger, plan_ref, current_task, store = role_case(tmp_path, monkeypatch)
    replay = NativeCampaignETF.replay
    replayed = []

    def tracked(self, *args, **kwargs):
        replayed.append(kwargs['account_id'])
        return replay(self, *args, **kwargs)

    monkeypatch.setattr(NativeCampaignETF, 'replay', tracked)
    preview = workflow.run_batch(ledger, plan_ref=plan_ref, dry_run=True)
    assert preview['status'] == 'dry_run_ready' and preview['accounts_computed'] == 0 and replayed == []
    result = workflow.run_batch(ledger, plan_ref=plan_ref)
    assert result['status'] == 'completed'
    body = current_task()
    assert len(body['comparisons']) == 1
    registered = body['comparisons'][0]
    saved = read_json(registered['result_path'])
    assert len(saved['accounts']) == 9 and len(saved['base_accounts']) == 3
    assert set(name.rsplit(':', 1)[0] for name in saved['accounts']) == {
        'candidate', 'research_champion', 'control:parent'}
    assert replayed and len(replayed) == len(set(replayed))
    check = result['candidate_performance']
    assert check['first_two'] == ['C0'] and not check['warnings']
    measured = check['candidates']['C0']
    assert measured['computed'] == len(replayed)
    assert measured['account_days'] > 0 and measured['largest_stage'] in measured['phase_seconds']
    calls = list(replayed)
    collected = workflow.collect_batch(ledger, run_id='campaign-round', output=tmp_path/'metrics.json')
    metrics = read_json(tmp_path/'metrics.json')['items']['C0']['continuous']
    assert metrics['evaluator'] == 'benchmark_trial_v1'
    assert metrics['result_ref'] == reference(registered['result_path'])
    assert metrics['annual_return_gap']['control:parent']['normal'] == saved['comparisons'][
        'control:parent']['normal']['annual_return_gap']
    assert reporting.review_facts(metrics)['sessions'] == len(registered['sessions'])
    report = tmp_path/'review.md'
    report.write_text('Synthetic native role comparison and saved account evidence.', encoding='utf8')
    review = {'comparison_id': registered['comparison_id'], 'classification': 'variant', 'status': 'completed',
        'result_ref': reference(registered['result_path']), 'report_ref': reference(report),
        'analysis': {field: 'Fixture native-account interpretation for '+field for field in ANALYSIS_FIELDS},
        'evidence_refs': [collected['result_ref']], 'output': str(tmp_path/'economic-review.json')}
    store.freeze('review-input.json', {'run_id': 'campaign-round', 'reviews': [review]})
    assert workflow.register_reviews(ledger, run_id='campaign-round', input_ref=reference(
        store.root/'review-input.json'))['registered'] == 1
    before = session.load_session(ledger)[0]
    repeated = workflow.run_batch(ledger, plan_ref=plan_ref)
    assert repeated['dispatched_cohorts'] == 0 and replayed == calls
    assert repeated['candidate_performance'] == check
    assert session.load_session(ledger)[0] == before
    assert workflow.collect_batch(ledger, run_id='campaign-round', output=tmp_path/'metrics.json')['reused']
    assert workflow.register_reviews(ledger, run_id='campaign-round', input_ref=reference(
        store.root/'review-input.json'))['reused'] == 1


def test_frozen_base_retains_evidence_required_by_research_mandate(tmp_path, monkeypatch):
    from quant_research.continuity.contracts import validate_mandate
    ledger, plan_ref, _, _ = role_case(tmp_path, monkeypatch)
    mandate = deepcopy(ledger.mandate(ledger.status()['state']))
    mandate['purpose'] = 'research'
    provider = mandate['benchmarks'][mandate['target']]
    previous = ledger.status()['state']['versions'][-2]['mandate']
    assert provider['reference_refs'] == previous['benchmarks'][previous['target']]['reference_refs']
    validate_mandate(mandate, tmp_path)
    provider.pop('reference_refs')
    with pytest.raises(EvidenceError, match='missing field'):
        validate_mandate(mandate, tmp_path)


def test_public_role_batch_refuses_changed_provider_identity_on_resume(tmp_path, monkeypatch):
    ledger, plan_ref, _, _ = role_case(tmp_path, monkeypatch)
    workflow.run_batch(ledger, plan_ref=plan_ref)
    plan = read_json(plan_ref['path'])
    manifest = read_json(plan['manifest_ref']['path'])
    changed = deepcopy(manifest)
    changed['items']['C0']['providers']['continuous']['control:parent']['config']['instrument'] = 'BASE'
    store = RunStore(tmp_path/'changed-identity')
    store.freeze('roles.json', changed)
    store.freeze('batch.json', {**plan, 'manifest_ref': reference(store.root/'roles.json')})
    monkeypatch.setattr(NativeCampaignETF, 'replay', lambda *args, **kwargs: pytest.fail('changed identity replayed'))
    with pytest.raises(EvidenceError, match='registered provider or evaluator differs'):
        workflow.run_batch(ledger, plan_ref=reference(store.root/'batch.json'))


def test_public_role_batch_rejects_a_different_signal_definition_before_freeze(tmp_path, monkeypatch):
    from types import SimpleNamespace
    definition = {'item_id': 'candidate', 'lane': 'trend_following', 'formula': 'registered mechanism'}
    store = RunStore(tmp_path/'mismatch')
    store.freeze('declaration.json', {'schema': role_batch.SCHEMA,
        'output_root': str(tmp_path/'output'), 'account_cache': str(tmp_path/'cache'),
        'items': {'candidate': {'definition': definition, 'provider_module': trend_provider.__name__,
            'provider_input': {'cohorts': {'continuous': {'specifications': {
                'candidate': {'definition': {**definition, 'formula': 'different mechanism'}}}}}},
            'evaluation_spec': evaluation_spec(), 'feasibility_ref': {'path': 'unused', 'sha256': '0'*64}}}})
    monkeypatch.setattr(workflow, 'task', lambda *args: pytest.fail('mismatched definition reached task setup'))
    with pytest.raises(EvidenceError, match='signal definition differs'):
        workflow.freeze_batch(SimpleNamespace(workspace=tmp_path), run_id='fixture',
            input_ref=reference(store.root/'declaration.json'), destination=tmp_path/'frozen')
    assert not (tmp_path/'frozen').exists()


@pytest.mark.parametrize('purpose', ['research', 'engineering_fixture'])
@pytest.mark.parametrize('change', [None, 'omit_main_evaluation', 'per_cohort', 'threshold', 'minimum', 'missing_2020'])
def test_formal_trend_evidence_contract_keeps_annual_pool_and_main_evaluation(purpose, change):
    years = ['cash_start_'+str(year) for year in range(2020, 2027)]
    windows = {name: {'start': name.removeprefix('cash_start_')+'-01-02',
                      'end': name.removeprefix('cash_start_')+'-12-31'} for name in years}
    windows['continuous'] = {'start': '2020-01-02', 'end': '2026-11-11'}
    gate = {'rule': 'target_difference_gate_v1', 'pair': ['candidate', 'control:parent7'],
            'minimum': 12, 'above': .05, 'level': 'pooled', 'cohorts': list(years), 'on_shortfall': 'stop'}
    item = {'evaluation_spec': {'schema': 'campaign_evaluation_spec_v1', 'evaluator': 'benchmark_trial_v1',
                                'gate': gate},
            'pooled_evaluation': {'evaluator': 'annual_benchmark_v1', 'annual_cohorts': list(years),
                                  'continuous_cohort': 'continuous'}}
    if change == 'omit_main_evaluation':
        del item['pooled_evaluation']
    elif change == 'per_cohort':
        gate['level'] = 'per_cohort'
    elif change == 'threshold':
        gate['above'] = .049999999
    elif change == 'minimum':
        gate['minimum'] = 11
    elif change == 'missing_2020':
        del windows['cash_start_2020']
    mandate = {'purpose': purpose, 'lane': 'trend_following'}
    if purpose == 'research' and change is not None:
        with pytest.raises(EvidenceError, match='trend research requires|formal trend batch differs'):
            role_batch.research_evidence_contract({'candidate': item}, windows, mandate)
    else:
        assert role_batch.research_evidence_contract({'candidate': item}, windows, mandate) is None


def test_historical_evidence_keeps_original_rule_without_weakening_new_research():
    mandate = {'purpose': 'research', 'lane': 'trend_following'}
    historical = {'old': {'evaluation_spec': evaluation_spec()}}
    windows = {'cash_start_2021': {'start': '2021-01-04', 'end': '2021-12-31'}}
    role_batch.research_evidence_contract(historical, windows, mandate, scope='historical_supplement')
    with pytest.raises(EvidenceError, match='all seven annual cohorts'):
        role_batch.research_evidence_contract(historical, windows, mandate, scope='research')


@pytest.mark.parametrize('legacy_binding', [False, True])
def test_historical_batch_executes_selected_cohort_and_keeps_missing_coverage(tmp_path, monkeypatch, legacy_binding):
    from quant_research.continuity import period_coverage
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.core.experiment import Experiment

    ledger, _, original_task, store = role_case(tmp_path, monkeypatch)
    original_period, original_windows = workflow.period_windows({}, tmp_path)
    declaration = read_json(store.root/'declaration.json')
    definition = Experiment(**declaration['items']['C0']['definition']).to_dict()
    cid = candidate_identity(definition)
    inventory_id = 'legacy:original-provenance' if legacy_binding else cid
    store.freeze('inventory.json', {'strategies': [{'candidate_id': inventory_id, 'experiment': definition}]})
    period = {'strategy_ids': [inventory_id], 'historical_inventory_ref': reference(store.root/'inventory.json')}
    windows = {**original_windows, 'cash_start_2020': {'start': '2020-01-02', 'end': '2020-12-31'}}
    current_task = lambda *args: {**original_task(), 'scope': 'historical_supplement'}
    monkeypatch.setattr(workflow, 'task', current_task)
    monkeypatch.setattr(workflow, 'period_windows', lambda *args: (period, windows))
    # Native definition matching itself has the real period-plan tests; this
    # fixture uses a tiny synthetic calendar to exercise dispatch and books.
    links = {'C0': {'inventory_candidate_id': inventory_id}} if legacy_binding else {}
    monkeypatch.setattr(period_coverage, 'supplement_admission',
                        lambda designs, *args: {'definitions': {d['item_id']: candidate_identity(d) for d in designs},
                                               'definition_bindings': links})
    frozen = workflow.freeze_batch(ledger, run_id='campaign-round',
        input_ref=reference(store.root/'declaration.json'), destination=tmp_path/'historical-batch')
    mandate = deepcopy(ledger.mandate(ledger.status()['state']))
    mandate['benchmarks'][mandate['target']] = read_json(tmp_path/'historical-batch'/'provider.json')
    ledger.revise({'mandate': mandate, 'reason': 'Admit the selected historical fixture cohort',
                   'authorization_ref': reference(tmp_path/'prices.csv')})
    from quant_research.continuity import provider_binding
    research_mandate = {**mandate, 'purpose': 'research', 'efficiency_policy': {
        'execution_mode': role_batch.SCHEMA, 'require_provider_pool': False}}
    assert provider_binding._role_signal_serial(current_task(), research_mandate, tmp_path, dispatch=True)
    with pytest.raises(EvidenceError, match='task scope differs'):
        provider_binding._role_signal_serial({**current_task(), 'scope': 'research'},
                                            research_mandate, tmp_path, dispatch=True)
    plan = read_json(frozen['plan_ref']['path'])
    manifest = read_json(plan['manifest_ref']['path'])
    expected_constraints = {**mandate['constraints'], 'assets': [*mandate['constraints']['assets'], 'OLD_ZERO']}
    def original_constraints(actual_mandate, body, actual_cid, workspace, *, experiment):
        assert actual_cid == cid and experiment == declaration['items']['C0']['definition']
        assert body['scope'] == 'historical_supplement' and workspace == ledger.workspace
        return expected_constraints
    with monkeypatch.context() as local:
        local.setattr(period_coverage, 'implementation_constraints', original_constraints)
        binding = role_batch.Binding(ledger, plan, manifest, mandate, current_task())
        _, request = binding.request(('C0', 'continuous'))
        assert request['constraints'] == expected_constraints
        assert request['mandate']['constraints'] == mandate['constraints']
    replay, calls = NativeCampaignETF.replay, []

    def tracked(self, *args, **kwargs):
        calls.append(kwargs['account_id'])
        return replay(self, *args, **kwargs)

    monkeypatch.setattr(NativeCampaignETF, 'replay', tracked)
    assert workflow.run_batch(ledger, plan_ref=frozen['plan_ref'])['status'] == 'completed'
    assert len(current_task()['comparisons']) == 1
    before = list(calls)
    collected = workflow.collect_batch(ledger, run_id='campaign-round', output=tmp_path/'historical-metrics.json')
    content = read_json(collected['result_ref']['path'])
    assert content['unexecuted_cohorts'] == [{'item_id': 'C0', 'cohort': 'cash_start_2020',
                                             'window': windows['cash_start_2020']}]
    assert list(content['items']['C0']) == ['continuous']
    draft = workflow.review_template(ledger, run_id='campaign-round', collection_ref=collected['result_ref'],
        output_root=tmp_path/'historical-reviews', destination=tmp_path/'historical-review-input.json')
    assert draft['reviews'] == 1
    assert workflow.run_batch(ledger, plan_ref=frozen['plan_ref'])['dispatched_cohorts'] == 0
    assert calls == before
    # A public review must never silently omit a missing cohort.
    content['unexecuted_cohorts'] = []
    store.freeze('incomplete-collection.json', content)
    with pytest.raises(EvidenceError, match='omitted its missing cohort'):
        workflow.review_template(ledger, run_id='campaign-round',
            collection_ref=reference(store.root/'incomplete-collection.json'),
            output_root=tmp_path/'bad-reviews', destination=tmp_path/'bad-draft.json')
