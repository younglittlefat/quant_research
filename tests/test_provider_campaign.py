"""Execution skeleton 3b-3/3b-4: independent role providers in one campaign, declared and pooled gates.

All data, providers and ledgers are fixtures. The ordinary trial path (compute, evaluate) is the
oracle: a provider campaign over the same frozen providers must give the same books and the same
benchmark_trial_v1 judgment.
"""
from contextlib import contextmanager
from copy import deepcopy
import json

import pandas as pd
import pytest

from quant_research import runner
from quant_research.adapters.storage import RunStore, json_value, read_json
from quant_research.continuity import cohort_batch
from quant_research.continuity.execution import definitions
from quant_research.continuity.provider_campaign import ProviderCampaign
from quant_research.core import evaluation
from quant_research.core.experiment import EvidenceError
from test_continuity import replay_local, setup_case, trial

SCHEMA = evaluation.CAMPAIGN_SPEC_SCHEMA


def gate(**changes):
    rule = {'rule': evaluation.TARGET_DIFFERENCE_GATE, 'pair': ['candidate', 'control:parent'], 'minimum': 0,
            'above': 1e-8, 'level': 'per_cohort', 'on_shortfall': 'stop'}
    rule.update(changes)
    return {key: value for key, value in rule.items() if value is not None}


def spec(**changes):
    return {'schema': SCHEMA, 'evaluator': 'benchmark_trial_v1', 'gate': gate(**changes)}


def canon(value):
    return json.dumps(json_value(value), sort_keys=True, allow_nan=False)


def case(tmp_path, monkeypatch, *, controls=None):
    """An ordinary fixture trial with a candidate, the mandate Base and controls, computed and evaluated."""
    ledger, m, dates = setup_case(tmp_path/'lane')
    t = trial(ledger, dates)
    t['controls'] = {name: {**deepcopy(m['benchmarks']['research_champion']), 'config': {'instrument': instrument}}
                     for name, instrument in (controls or {'parent': 'RISK'}).items()}
    request, root, outcome = replay_local(ledger, t)
    monkeypatch.setattr(runner, 'admit_research', lambda *a, **k: {'status': 'passed', 'scope': 'offline fixture'})
    return ledger, request, root, outcome


def campaign(request, ledger, declared, **options):
    adapter = ProviderCampaign(definitions(request), request, ledger.workspace, evaluation_spec=declared,
                               trial_kind=request['trial']['kind'])
    return adapter


def books(store, ref):
    """A saved book; the fixture engine writes the account address as ``item_id``, checked and set aside.

    Addresses differ between the paths by design: an ordinary trial's identity binds the whole
    runtime and the provider, a campaign's the account code."""
    tables = store.load_account(ref['account_id'], ref['identity'], required=True)[0]
    for name, table in tables.items():
        if 'item_id' in table:
            assert table.item_id.eq(ref['account_id']).all(), name
            tables[name] = table.drop(columns='item_id')
    return tables


def test_provider_campaign_gives_the_ordinary_trial_books_and_judgment(tmp_path, monkeypatch):
    ledger, request, root, outcome = case(tmp_path, monkeypatch, controls={'parent': 'RISK', 'cash': 'BASE'})
    adapter = campaign(request, ledger, spec())
    result = runner.run_campaign(adapter, tmp_path/'campaign', engineering_fixture=True)[0]
    assert result['judgment'] == outcome['status']
    for field in ('checks', 'comparisons', 'inference', 'qualification'):
        assert canon(result[field]) == canon(outcome[field]), field
    ordinary = read_json(root/'accounts.json')['accounts']
    assert set(result['accounts']) == set(ordinary) and len(ordinary) == 4*3
    old_store, new_store = RunStore(root), RunStore(tmp_path/'campaign'/'_accounts')
    for name, ref in result['accounts'].items():
        old, new = books(old_store, ordinary[name]), books(new_store, ref)
        assert set(old) == set(new), name
        for table in old:
            pd.testing.assert_frame_equal(new[table], old[table], check_exact=True)
    assert result['evidence_gate']['count'] == result['interventions'] > 0 and result['evidence_gate']['passed']
    plan = read_json(tmp_path/'campaign'/adapter.lane/'plan.json')
    assert plan['evaluation_spec'] == spec() and plan['evaluation_inputs'] == json_value(adapter.evaluation_identity)
    assert plan['roles'] == [name for name, *_ in adapter.account_jobs]


def test_each_role_replays_with_the_adapter_its_own_provider_prepared(tmp_path, monkeypatch):
    ledger, request, root, outcome = case(tmp_path, monkeypatch)
    adapter = campaign(request, ledger, spec())
    replayed = []
    for role, role_adapter in adapter.role_adapters.items():
        original = role_adapter.replay

        def tracked(targets, details, *, _role=role, _original=original, **kwargs):
            replayed.append(_role)
            assert targets is adapter.prepared[_role]['targets']
            return _original(targets, details, **kwargs)
        role_adapter.replay = tracked
    adapter.prepare_spec = None  # serial: every replay happens in this process
    runner.run_campaign(adapter, tmp_path/'campaign', engineering_fixture=True)
    assert sorted(set(replayed)) == sorted(adapter.roles) and len(replayed) == len(adapter.account_jobs)


def test_a_per_cohort_shortfall_stops_before_any_account(tmp_path, monkeypatch):
    ledger, request, root, outcome = case(tmp_path, monkeypatch)
    adapter = campaign(request, ledger, spec(minimum=10_000))
    with pytest.raises(EvidenceError, match='declared evidence gate not met'):
        runner.run_campaign(adapter, tmp_path/'campaign', engineering_fixture=True)
    assert not list((tmp_path/'campaign').rglob('manifest.json'))
    assert not (tmp_path/'campaign'/adapter.lane/'items'/adapter.keys[0]/'admission.json').exists()


def test_a_descriptive_shortfall_runs_and_is_recorded(tmp_path, monkeypatch):
    ledger, request, root, outcome = case(tmp_path, monkeypatch)
    adapter = campaign(request, ledger, spec(minimum=10_000, on_shortfall='descriptive'))
    result = runner.run_campaign(adapter, tmp_path/'campaign', engineering_fixture=True)[0]
    assert result['evidence_gate']['passed'] is False and result['evidence_gate']['descriptive_only'] is True
    admission = read_json(tmp_path/'campaign'/adapter.lane/'items'/adapter.keys[0]/'admission.json')
    assert admission['evidence_gate'] == result['evidence_gate'] and admission['source_min'] == 1
    assert result['judgment'] == outcome['status']


def test_the_frozen_evaluation_inputs_cannot_change_on_resume(tmp_path, monkeypatch):
    ledger, request, root, outcome = case(tmp_path, monkeypatch)
    adapter = campaign(request, ledger, spec())
    runner.run_campaign(adapter, tmp_path/'campaign', engineering_fixture=True, limit=0)
    changed = ProviderCampaign(definitions(request), request, ledger.workspace, evaluation_spec=spec(),
                               trial_kind='confirmation')
    with pytest.raises(EvidenceError, match='resume differs from frozen campaign'):
        runner.run_campaign(changed, tmp_path/'campaign', engineering_fixture=True)


def test_campaign_roles_must_be_the_trial_roles(tmp_path, monkeypatch):
    ledger, request, root, outcome = case(tmp_path, monkeypatch)
    providers = definitions(request)
    without_base = {role: provider for role, provider in providers.items() if role != 'research_champion'}
    with pytest.raises(EvidenceError, match='every mandate benchmark'):
        ProviderCampaign(without_base, request, ledger.workspace, evaluation_spec=spec(), trial_kind='replay')
    renamed = {**providers, 'parent': providers['control:parent']}
    with pytest.raises(EvidenceError, match='every mandate benchmark'):
        ProviderCampaign(renamed, request, ledger.workspace, evaluation_spec=spec(), trial_kind='replay')
    reordered = dict(reversed(list(providers.items())))
    with pytest.raises(EvidenceError, match='candidate is the first'):
        ProviderCampaign(reordered, request, ledger.workspace, evaluation_spec=spec(), trial_kind='replay')


def test_with_a_task_the_true_base_comes_through_the_delivery_contract(tmp_path, monkeypatch):
    from quant_research.continuity import session
    from quant_research.continuity.contracts import runtime_identity
    from test_campaign_delivery import campaign_case, run
    ledger, native, root = campaign_case(tmp_path, monkeypatch)
    m = ledger.mandate(ledger.status()['state'])
    base = m['benchmarks']['research_champion']
    sessions = native.evaluation_sessions
    request = {'lane': m['lane'], 'window': {'start': str(sessions[0].date()), 'end': str(sessions[-1].date())},
               'execution': m['execution'], 'constraints': m['constraints'], 'mandate': m,
               'experiment': native.specs[0].to_dict(), 'data_refs': base['reference_refs'], 'runtime': runtime_identity()}
    providers = {'candidate': {**base, 'config': {'kind': 'etf', 'instrument': 'A0'}}, 'research_champion': base,
                 'control:parent': {**base, 'config': {'kind': 'etf', 'instrument': 'RISK'}}}
    adapter = ProviderCampaign(providers, request, ledger.workspace, evaluation_spec=spec(), trial_kind='replay')
    result = run(ledger, adapter, root)[0]
    variants = ('normal', 'cost', 'delay')
    assert set(result['base_accounts']) == {'base:candidate:'+v for v in variants}
    # The mandate's Base is a campaign role already: each base:* account is that role's own book.
    assert {name: row['native_role'] for name, row in result['base_equivalences'].items()} == {
        'base:candidate:'+v: 'research_champion:'+v for v in variants}
    assert all(result['base_accounts'][name] == result['accounts'][row['native_role']]
               for name, row in result['base_equivalences'].items())
    assert set(result['base_comparisons']) == set(result['base_accounts'])
    assert result['base_comparisons']['base:candidate:normal'] == result['comparisons']['research_champion']['normal']
    body, _, _ = session.load_session(ledger)
    spec_row = body['comparisons'][0]
    assert spec_row['candidate_role'] == 'candidate:normal' and spec_row['candidate_accounts'] == [
        'candidate:'+v for v in variants]
    assert spec_row['pairs']['control:parent:cost'] == ['candidate:cost', 'control:parent:cost']
    assert [row['status'] for row in body['deliveries']] == ['completed']
    progress = session.task_progress(ledger)
    assert (progress['N'], progress['M']) == (1, 1)
    # Reporting reads the benchmark result: every comparison recomputed from the saved books.
    from quant_research_signal_runtime import reporting
    facts = reporting.collect_comparison(spec_row, None, ledger.workspace, cohort='continuous')
    assert facts['judgment'] == result['judgment'] and facts['evaluator'] == 'benchmark_trial_v1'
    assert facts['annual_return_gap']['control:parent']['delay'] == result['comparisons']['control:parent']['delay'][
        'annual_return_gap']
    assert facts['base_annual_return_gap']['base:candidate:normal'] == result['base_comparisons'][
        'base:candidate:normal']['annual_return_gap']
    forged = read_json(spec_row['result_path'])
    forged['comparisons']['control:parent']['normal']['annual_return_gap'] += 1e-12
    with pytest.raises(EvidenceError, match='benchmark comparisons differ'):
        reporting.collect_benchmark(spec_row, forged, ledger.workspace)


def test_a_single_adapter_worker_refuses_a_role_job(monkeypatch):
    monkeypatch.setattr(runner, '_ACCOUNT_WORKER', {'adapter': object()})
    with pytest.raises(EvidenceError, match='role prepare specs'):
        runner._worker_adapter({'role': 'research_champion'})
    assert runner._worker_adapter({}) is runner._ACCOUNT_WORKER['adapter']


@pytest.mark.parametrize('changes, message', [
    ({'pair': ['control:parent', 'candidate']}, 'candidate and one declared'),
    ({'pair': ['candidate']}, 'candidate and one declared'),
    ({'minimum': -1}, 'non-negative whole'),
    ({'minimum': 12.0}, 'non-negative whole'),
    ({'minimum': True}, 'non-negative whole'),
    ({'above': 0}, 'must be positive'),
    ({'level': 'everywhere'}, 'unknown gate level'),
    ({'on_shortfall': 'ignore'}, 'unknown gate shortfall'),
    ({'level': 'pooled'}, 'exactly pair'),
    ({'level': 'pooled', 'cohorts': []}, 'distinct cohorts'),
    ({'level': 'pooled', 'cohorts': ['a', 'a']}, 'distinct cohorts'),
    ({'cohorts': ['a']}, 'exactly pair'),
    ({'minimum': None}, 'exactly pair'),
])
def test_a_malformed_difference_gate_is_refused(changes, message):
    with pytest.raises(EvidenceError, match=message):
        evaluation.campaign_spec(spec(**changes))


def test_each_evaluator_takes_only_the_gates_that_define_its_qualification():
    with pytest.raises(EvidenceError, match='does not define this evaluator'):
        evaluation.campaign_spec({'schema': SCHEMA, 'evaluator': 'campaign_v1', 'gate': gate()})
    with pytest.raises(EvidenceError, match='does not define this evaluator'):
        evaluation.campaign_spec({'schema': SCHEMA, 'evaluator': 'benchmark_trial_v1', 'gate': {'rule': 'campaign_gate_v1'}})
    assert evaluation.campaign_spec(spec())['gate'] == gate()


def pooled(minimum, names=('first', 'second')):
    return gate(level='pooled', minimum=minimum, cohorts=list(names))


def test_pooled_receipt_sums_the_declared_cohorts_and_keeps_gaps():
    counts = {'first': {'window': {'start': '2024-01-02', 'end': '2024-06-28'}, 'count': 5},
              'second': {'window': {'start': '2024-07-01', 'end': '2024-12-31'}, 'count': 8},
              'whole': {'window': {'start': '2024-01-02', 'end': '2024-12-31'}, 'count': 13},
              'gap': {'window': {'start': '2025-01-02', 'end': '2025-06-30'}, 'gap': 'source_or_definition_gap'}}
    receipt = evaluation.pooled_gate_receipt('C1', pooled(12, ('first', 'second', 'gap')), counts)
    assert receipt['pooled'] == {'cohorts': ['first', 'second'], 'gaps': ['gap'], 'total': 13, 'minimum': 12, 'passed': True}
    evaluation.verify_gate_receipt(receipt, item='C1', rule=pooled(12, ('first', 'second', 'gap')))
    assert evaluation.pooled_gate_receipt('C1', pooled(14), counts)['pooled']['passed'] is False
    with pytest.raises(EvidenceError, match='overlap'):
        evaluation.pooled_gate_receipt('C1', pooled(12, ('first', 'whole')), counts)
    with pytest.raises(EvidenceError, match='not dispatched'):
        evaluation.pooled_gate_receipt('C1', pooled(12, ('first', 'absent')), counts)
    forged = deepcopy(receipt)
    forged['pooled']['total'] = 20
    with pytest.raises(EvidenceError, match='differs from its own counts'):
        evaluation.verify_gate_receipt(forged, item='C1', rule=pooled(12, ('first', 'second', 'gap')))
    with pytest.raises(EvidenceError, match='another candidate or rule'):
        evaluation.verify_gate_receipt(receipt, item='C2', rule=pooled(12, ('first', 'second', 'gap')))
    for bad in ({'window': counts['first']['window'], 'count': -1}, {'window': counts['first']['window']},
                {'window': {'start': '2024-02-01', 'end': '2024-01-01'}, 'count': 1}):
        with pytest.raises(EvidenceError):
            evaluation.pooled_gate_receipt('C1', pooled(1), {**counts, 'first': bad})


class Binding:
    """A two-cohort fixture binding over the ordinary trial's frozen providers."""

    def __init__(self, tmp_path, ledger, request, declared, *, miscount=0):
        sessions = pd.bdate_range(request['window']['start'], request['window']['end'])
        half = len(sessions)//2
        self.windows = {'first': {'start': str(sessions[0].date()), 'end': str(sessions[half-1].date())},
                        'second': {'start': str(sessions[half].date()), 'end': str(sessions[-1].date())}}
        self.tmp_path, self.ledger, self.request, self.declared, self.miscount = tmp_path, ledger, request, declared, miscount
        self.campaigns = []

    def cohort_request(self, cohort):
        return {**self.request, 'window': self.windows[cohort]}

    def verify(self):
        return None

    def root(self, key, spec):
        return self.tmp_path/'batch'/key[0]/key[1]

    def unit(self, key):
        return {'request': self.cohort_request(key[1])}, None

    def options(self, key, spec):
        return {'engineering_fixture': True}

    def prepare(self, key, store):
        request = self.cohort_request(key[1])
        return ProviderCampaign(definitions(request), request, self.ledger.workspace, evaluation_spec=self.declared,
                                trial_kind='replay'), None

    def gate_count(self, key):
        adapter, _ = self.prepare(key, None)
        rule = self.declared['gate']
        count, _, _ = evaluation.CAMPAIGN_GATES[rule['rule']]
        targets = {role: adapter.targets(adapter.keys[0], role) for role in rule['pair']}
        return {'window': self.windows[key[1]],
                'count': count(targets, targets['candidate'][1]['decisions'], rule)+self.miscount}

    def receipt_root(self, item):
        return self.tmp_path/'batch'/item


@contextmanager
def observed():
    yield {'observation_errors': [], 'peak_process_tree_rss_bytes': 0}


def run_pooled(tmp_path, monkeypatch, minimum, *, miscount=0):
    ledger, request, root, outcome = case(tmp_path, monkeypatch)
    declared = {'schema': SCHEMA, 'evaluator': 'benchmark_trial_v1', 'gate': pooled(minimum)}
    binding = Binding(tmp_path, ledger, request, declared, miscount=miscount)
    item = request['experiment']['item_id']
    keys = [(item, 'first'), (item, 'second')]
    receipts = cohort_batch.pooled_receipts(keys, binding, declared['gate'])
    called = []

    def campaign(adapter, root, **options):
        called.append(options['gate_receipt']['cohort'])
        return runner.run_campaign(adapter, root, **options)
    cohort_batch.dispatch(keys, {}, binding, processes=1, observe=observed, budget_bytes=1, workers=None,
                          campaign=campaign, receipts=receipts)
    return binding, receipts[item], called, item


def test_a_pooled_gate_that_passes_runs_every_cohort_against_its_receipt(tmp_path, monkeypatch):
    binding, receipt, called, item = run_pooled(tmp_path, monkeypatch, 1)
    assert called == ['first', 'second'] and receipt['receipt']['pooled']['passed']
    for cohort in called:
        result = read_json(tmp_path/'batch'/item/cohort/'trend_following'/'items'/item/'result.json')
        gate_record = result['evidence_gate']
        assert gate_record['cohort'] == cohort and gate_record['pooled_total'] == receipt['receipt']['pooled']['total']
        assert gate_record['count'] == receipt['receipt']['cohorts'][cohort]['count'] == result['interventions']
        plan = read_json(tmp_path/'batch'/item/cohort/'trend_following'/'plan.json')
        assert plan['evidence_gate_receipt'] == {'ref': receipt['ref'], 'cohort': cohort}


def test_a_pooled_shortfall_runs_no_account_of_the_candidate(tmp_path, monkeypatch):
    binding, receipt, called, item = run_pooled(tmp_path, monkeypatch, 10_000)
    assert called == [] and receipt['receipt']['pooled']['passed'] is False
    assert read_json(receipt['ref']['path']) == receipt['receipt']
    assert not list((tmp_path/'batch').rglob('manifest.json'))


def test_a_receipt_count_that_differs_from_the_campaign_recount_is_refused(tmp_path, monkeypatch):
    with pytest.raises(EvidenceError, match='receipt count differs'):
        run_pooled(tmp_path, monkeypatch, 1, miscount=1)
    assert not list((tmp_path/'batch').rglob('manifest.json'))


def test_a_pooled_gate_and_its_receipt_go_together(tmp_path, monkeypatch):
    ledger, request, root, outcome = case(tmp_path, monkeypatch)
    adapter = campaign(request, ledger, {'schema': SCHEMA, 'evaluator': 'benchmark_trial_v1', 'gate': pooled(1)})
    with pytest.raises(EvidenceError, match='go together'):
        runner.run_campaign(adapter, tmp_path/'campaign', engineering_fixture=True)
    adapter = campaign(request, ledger, spec())
    with pytest.raises(EvidenceError, match='go together'):
        runner.run_campaign(adapter, tmp_path/'campaign2', engineering_fixture=True,
                            gate_receipt={'ref': {'path': 'x', 'sha256': 'y'}, 'cohort': 'first'})
