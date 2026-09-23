"""Legacy stops stay frozen; new registered descriptive plans deliver real books."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import importlib.util

import pandas as pd
import pytest

from quant_research.adapters.storage import file_hash, write_json, read_json, RunStore
from quant_research.core.experiment import EvidenceError
from test_continuity import setup_case, direction, trial


@pytest.mark.parametrize('fail_after_finish', [False, True])
def test_target_precheck_uses_the_actual_ledger_insufficient_sample_state(tmp_path, monkeypatch, fail_after_finish):
    tool_root = Path(__file__).resolve().parents[1]/'tools'
    monkeypatch.syspath_prepend(str(tool_root))
    spec = importlib.util.spec_from_file_location('aer_development_gate_fixture', tool_root/'aer_development_evaluation.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    ledger, m, dates = setup_case(tmp_path/'fixture')
    m['criteria'].update(minimum_weight_gap=.05, minimum_interventions=12)
    ledger.revise({'mandate': m, 'reason': 'Freeze fixture activity requirements',
        'authorization_ref': {'path':'prices.csv','sha256':file_hash(ledger.workspace/'prices.csv')}})
    ledger.direction(direction('D2'))
    ledger.decide({'mode':'focused','direction_id':'D2','reason':'fixture','next_action':'register'})
    plan = trial(ledger, dates)
    plan.update(kind='diagnostic', stage='development', direction_id='D2',
                required_instruments={'information': [], 'control': []})
    ledger.plan(plan)
    index = pd.bdate_range(dates['start'], dates['end'])
    targets = pd.DataFrame({'ETF': .5}, index=index)
    monkeypatch.setattr(module, 'prepare', lambda *args, **kwargs: {
        'adapter':SimpleNamespace(sources={'fixture':'same frozen source'}), 'targets':targets.copy(),
        'details':{'receipt':pd.DataFrame({'formation_date':index})}})
    def unexpected_account(*args, **kwargs):
        raise AssertionError('Target precheck must stop before native accounts')
    monkeypatch.setattr(module, 'execute_account', unexpected_account)
    class FixtureArchive:
        def freeze_tree(self, out):
            path = out/'fixture-bundle.json'; write_json(path, {'fixture':True})
            return {'path':str(path), 'sha256':file_hash(path)}
    monkeypatch.setattr(module, 'CentralStore', FixtureArchive)
    providers = {r:deepcopy(plan['candidate']) for r in ['deployed','information','control']}
    out = ledger.workspace/'result'; out.mkdir()
    if fail_after_finish:
        def rejected_convergence(*args):
            raise RuntimeError('injected post-completion convergence rejection')
        monkeypatch.setattr(ledger, 'converge', rejected_convergence)
        with pytest.raises(RuntimeError, match='injected post-completion convergence rejection'):
            module.evaluate(ledger, ledger.workspace, out, m, providers, plan, 'control')
    else:
        result, _, metrics, _ = module.evaluate(ledger, ledger.workspace, out, m, providers, plan, 'control')
        assert result['status'] == 'insufficient_effective_sample' and result['stop_stage'] == 'target_activity'
        assert result['development_accounts'] == 0 and not result['full_candidate_replay_allowed'] and metrics == {}
        assert result['execution_scenarios']['completed_accounts'] == {}
        assert result['execution_scenarios']['planned']['cost'] == {'cost_multiple': 4., 'delay_sessions': 1}
    state = ledger.status()['state']
    assert state['lease'] is None
    assert state['trials']['T1']['status'] == 'completed'
    assert state['trials']['T1']['outcome']['finding']['status'] == 'insufficient_effective_sample'
    if not fail_after_finish:
        assert state['mode'] == 'broad_search'
        assert state['directions']['D2']['status'] == 'converged_inconclusive'
    assert state['used']['trials'] == state['used']['attempts'] == 1


@pytest.fixture
def descriptive_case(tmp_path, monkeypatch):
    tool_root = Path(__file__).resolve().parents[1]/'tools'
    monkeypatch.syspath_prepend(str(tool_root))
    spec = importlib.util.spec_from_file_location('aer_descriptive_fixture', tool_root/'aer_development_evaluation.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    ledger, m, dates = setup_case(tmp_path/'fixture', periods=80)
    m['benchmarks']['deployed'] = deepcopy(m['benchmarks']['research_champion'])
    m['target'] = 'deployed'
    m['criteria'].update(minimum_weight_gap=.05, minimum_interventions=12, minimum_effective_interventions=12,
        minimum_active_days=60, minimum_equity_gap=.001, minimum_active_return_gap=.00001,
        target_power=.8, minimum_meaningful_effect=.01)
    ledger.revise({'mandate': m, 'reason': 'Freeze descriptive fixture requirements',
        'authorization_ref': {'path':'prices.csv','sha256':file_hash(ledger.workspace/'prices.csv')}})
    ledger.direction(direction('D2'))
    ledger.decide({'mode':'focused','direction_id':'D2','reason':'fixture','next_action':'register'})
    plan = trial(ledger, dates)
    plan['candidate']['config']['block_weights'] = [.3, .7, .4, .8]
    control = deepcopy(plan['candidate']); control['config'] = {'instrument': 'RISK'}
    plan.update(kind='diagnostic', stage='development', direction_id='D2',
        required_instruments={'information': ['ALPHA'], 'control': ['RISK']}, controls={'control': control},
        comparison_protocol='descriptive_comparison_v1')
    plan['data_refs'].extend({'path': str(tool_root/name), 'sha256': file_hash(tool_root/name)}
        for name in ['aer_development_evaluation.py', 'aer_a12_decomposition.py', 'closeout.py'])
    providers = {'deployed': m['benchmarks']['deployed'], 'information': plan['candidate'], 'control': control}
    prepare = module.prepare
    def fixture_prepare(provider, request, root, *, role=None):
        p = prepare(provider, request, root)
        weights = provider['config'].get('block_weights')
        if weights:
            for i, start in enumerate(range(0, len(p['targets']), 20)):
                p['targets'].iloc[start:start+20, p['targets'].columns.get_loc('ALPHA')] = weights[i]
        return p
    monkeypatch.setattr(module, 'prepare', fixture_prepare)
    class FixtureArchive:
        def freeze_tree(self, out):
            path = out/'fixture-bundle.json'; write_json(path, {'fixture':True})
            return {'path':str(path), 'sha256':file_hash(path)}
    monkeypatch.setattr(module, 'CentralStore', FixtureArchive)
    # The public task registration is implemented by the parent change. Keep
    # this local fixture offline while asserting it precedes native execution.
    import quant_research.continuity.session as sessions
    registrations = []
    def register_comparison(ledger, **payload):
        assert not (payload['account_root']/'accounts').exists()
        registrations.append(payload)
    monkeypatch.setattr(sessions, 'register_comparison', register_comparison, raising=False)
    monkeypatch.setattr(sessions, 'record_evidence', lambda *args, **kwargs: kwargs)
    out = ledger.workspace/'result'; out.mkdir()
    return module, ledger, m, plan, providers, out, registrations


def test_four_interventions_deliver_all_accounts_and_reviews_without_qualification(descriptive_case):
    module, ledger, m, plan, providers, out, registrations = descriptive_case
    ledger.plan(plan)
    result, _, metrics, review = module.evaluate(ledger, ledger.workspace, out, m, providers, plan, 'control')
    assert {row['interventions'] for row in result['target_activity'].values()} == {4}
    assert result['descriptive_comparison_complete'] and result['economic_review_complete']
    assert len(metrics) == result['development_accounts'] == 9
    assert len(result['gates']) == 4 and not any(g['checks']['interventions'] for g in result['gates'].values())
    assert not result['full_candidate_replay_allowed'] and not result['deployment_qualified']
    assert result['status'] == 'insufficient_effective_sample'
    assert set(result['execution_scenarios']['planned']) == {'normal', 'cost', 'delay'}
    assert result['execution_scenarios']['planned']['delay'] == {'cost_multiple': 1., 'delay_sessions': 2}
    assert len(registrations) == 1 and len(registrations[0]['accounts']) == 9
    assert result['candidate_role'] == 'information' and result['base_role'] == 'deployed'
    assert set(result['required_account_roles']) == set(result['account_refs'])
    assert result['plan_hash'] == ledger.status()['state']['trials']['T1']['plan_hash']
    for key, reference in result['account_refs'].items():
        tables, manifest = RunStore(result['account_root']).load_account(reference['account_id'], reference['identity'], required=True)
        assert manifest['audit']['status'] == 'passed'
        assert len(tables['daily_equity']) == 80
        assert review['roles'][key]['daily_closure_error_cny'] < 1e-6
    assert len(review['comparisons']) == len(review['bad_windows']) == 6
    assert len(review['roles']) == 9 and review['cohort']['initial_cash'] == 50000.
    assert read_json(result['comparison_ref']['path']) == review['comparisons']
    assert file_hash(result['economic_review_ref']['path']) == result['economic_review_ref']['sha256']
    state = ledger.status()['state']
    assert state['lease'] is None and state['confirmations'] == 0 and state['mode'] == 'broad_search'


@pytest.mark.parametrize('tamper', ['protocol_after_registration', 'protocol_removed', 'provider', 'mandate', 'plan', 'unfrozen_evaluator'])
def test_call_time_changes_cannot_authorize_descriptive_accounts(descriptive_case, tamper):
    module, ledger, m, plan, providers, out, registrations = descriptive_case
    if tamper == 'protocol_after_registration':
        original = deepcopy(plan); original.pop('comparison_protocol'); ledger.plan(original)
    else:
        if tamper == 'unfrozen_evaluator': plan['data_refs'] = plan['data_refs'][:1]
        ledger.plan(plan)
    if tamper == 'protocol_removed': plan.pop('comparison_protocol')
    elif tamper == 'provider': providers['information'] = {**deepcopy(providers['information']), 'config': {'instrument': 'BASE'}}
    elif tamper == 'mandate': m['execution']['initial_cash'] = 100000.
    elif tamper == 'plan': plan['required_instruments']['control'] = []
    with pytest.raises(EvidenceError):
        module.evaluate(ledger, ledger.workspace, out, m, providers, plan, 'control')
    state = ledger.status()['state']
    assert state['lease'] is None and state['used']['attempts'] == 0
    assert not registrations and not (out/'run').exists()


@pytest.mark.parametrize('failure', ['unaffordable', 'data_missing', 'source_preflight', 'audit'])
def test_execution_failures_cannot_count_as_comparisons(descriptive_case, monkeypatch, failure):
    module, ledger, m, plan, providers, out, registrations = descriptive_case
    if failure == 'unaffordable':
        providers['information']['config']['block_weights'] = [.00001]*4
    ledger.plan(plan)
    if failure == 'data_missing': (ledger.workspace/'prices.csv').unlink()
    elif failure in ('source_preflight', 'audit'):
        prepare = module.prepare
        def failed_prepare(*args, **kwargs):
            if failure == 'source_preflight': raise EvidenceError('source', 'unresolved causal input')
            p = prepare(*args, **kwargs)
            p['adapter'].audit = lambda *args, **kwargs: {'status': 'failed'}
            return p
        monkeypatch.setattr(module, 'prepare', failed_prepare)
    if failure == 'unaffordable':
        result, _, metrics, _ = module.evaluate(ledger, ledger.workspace, out, m, providers, plan, 'control')
        assert result['status'] == 'blocked_qualification' and result['stop_stage'] == 'required_sleeve_feasibility'
        assert not result['descriptive_comparison_complete'] and not result['economic_review_complete']
        assert result['development_accounts'] == 0 and metrics == {} and not registrations
    else:
        with pytest.raises(EvidenceError):
            module.evaluate(ledger, ledger.workspace, out, m, providers, plan, 'control')
        assert not (out/'result.json').exists()
    assert ledger.status()['state']['lease'] is None


def test_unfilled_required_sleeve_still_gets_economic_review(descriptive_case, monkeypatch):
    module, ledger, m, plan, providers, out, _ = descriptive_case
    ledger.plan(plan)
    prepare = module.prepare
    def unfilled_control(provider, *args, **kwargs):
        p = prepare(provider, *args, **kwargs)
        if provider == providers['control']:
            # Frozen synthetic counterexample: feasible prices, zero executable
            # volume. Native runner must retain a cash-only control account.
            p['adapter'].quotes['volume'] *= 0
        return p
    monkeypatch.setattr(module, 'prepare', unfilled_control)
    result, _, metrics, review = module.evaluate(ledger, ledger.workspace, out, m, providers, plan, 'control')
    assert result['development_accounts'] == len(metrics) == 9
    assert not result['descriptive_comparison_complete'] and result['economic_review_complete']
    assert result['status'] == 'blocked_qualification' and result['stop_stage'] == 'required_sleeve_participation'
    assert result['gates'] == {} and not result['full_candidate_replay_allowed']
    assert metrics['control:normal']['total_return'] == 0
    assert review['roles']['control:normal']['filled_orders'] == 0
    assert not review['required_sleeve_participation']['control:normal']['passed']


def test_short_cohort_and_nondefault_capital_are_explained_in_review(descriptive_case):
    module, ledger, m, plan, providers, _, _ = descriptive_case
    m['execution']['initial_cash'] = 100000.
    plan['window']['end'] = str(pd.bdate_range(plan['window']['start'], periods=10)[-1].date())
    request = {'lane': m['lane'], 'window': plan['window'], 'execution': m['execution'],
               'constraints': m['constraints'], 'data_refs': plan['data_refs']}
    p = module.prepare(providers['information'], request, ledger.workspace)
    tables, _ = p['adapter'].replay(p['targets'], p['details'], cost=1., delay=1, withdrawal=False, account_id='short-fixture')
    review = module.financial_review({role+':normal': tables for role in ['information', 'deployed', 'control']},
        'control', initial_cash=100000., scenarios=['normal'])
    assert review['roles']['information:normal']['daily_closure_error_cny'] < 1e-6
    assert all(row['reason'] == 'Fewer than 20 matched sessions.' for row in review['bad_windows'].values())


@pytest.mark.parametrize('case,old_count,new_count,effective', [
    ('fixed',1,1,1), ('checkpoint',1,1,1), ('between',0,1,1),
    ('micro',1,1,1), ('unfilled',1,1,0), ('delayed_boundary',0,1,1)])
def test_event_sampling_scope_preserves_v1_and_versions_short_lived_events(case,old_count,new_count,effective,monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'tools'))
    import aer_development_evaluation as evaluator
    days=pd.bdate_range('2024-01-02',periods=60)
    a=pd.DataFrame({'A':0.},index=days); b=a.copy(); event=0
    if case in ('fixed','unfilled'): a['A']=.5
    elif case=='checkpoint': a.loc[days[20]:,'A']=.5; event=20
    elif case=='between': a.loc[days[5]:days[10],'A']=.5; event=5
    elif case=='micro': a['A']=[.3+i*.001 for i in range(60)]
    else: a.loc[days[19],'A']=.5; event=19
    criteria={'minimum_weight_gap':.1,'minimum_interventions':12,'minimum_effective_interventions':12,
        'minimum_active_return_gap':.00001,'minimum_active_days':60,'minimum_equity_gap':.001,
        'target_power':.8,'minimum_meaningful_effect':.01}
    daily=pd.DataFrame({'trade_date':days,'daily_return':0.,'nav_cny':50000.})
    trade=days[event+(2 if case=='delayed_boundary' else 1)]
    orders=pd.DataFrame({'trade_date':[trade],'signal_date':[days[event]],'ts_code':'A','filled_shares':[0 if case=='unfilled' else 100]})
    ta={'daily_equity':daily,'order_ledger':orders}
    tb={'daily_equity':daily,'order_ledger':orders.iloc[:0]}
    old=evaluator.target_activity(a,b,criteria)
    assert old['interventions']==old_count
    updated={**criteria,'activity_definition':'event_blocks_v2'}
    assert evaluator.target_activity(a,b,updated)['interventions']==new_count
    result=evaluator.effectiveness(ta,tb,a,b,updated)
    assert result['evidence']['effective_interventions']==effective
    assert result['evidence']['interventions']==new_count
    assert not result['passed']  # A counted event is not adequate power or qualification.
    assert evaluator.target_activity(a,b,criteria)==old


def test_new_activity_definition_does_not_double_count_adjacent_block_boundaries(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'tools'))
    from aer_a12_decomposition import target_events
    days=pd.bdate_range('2024-01-02',periods=65)
    candidate=pd.DataFrame({'A':0.},index=days);base=candidate.copy()
    candidate.loc[days[19],'A']=.5
    candidate.loc[days[20],'A']=.8
    candidate.loc[days[39],'A']=.5
    events=target_events(candidate,base,{'minimum_weight_gap':.1})
    assert list(events)==[days[19],days[39]]
    assert list(events.values())==[0,1]
