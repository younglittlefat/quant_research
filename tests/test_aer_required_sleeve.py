"""An unfilled required control sleeve must stop statistics despite account activity."""
from copy import deepcopy
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.adapters.storage import file_hash, write_json
from test_continuity import setup_case, direction, trial


@pytest.fixture
def evaluator(monkeypatch):
    root = Path(__file__).resolve().parents[1] / 'tools'; monkeypatch.syspath_prepend(str(root))
    spec = importlib.util.spec_from_file_location('required_sleeve_fixture', root / 'aer_development_evaluation.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def table(buy=100, shares=100):
    return {'order_ledger': pd.DataFrame({'ts_code': ['SHORT'], 'filled_shares': [buy]}),
            'holding_ledger': pd.DataFrame({'trade_date': [pd.Timestamp('2021-01-05')],
                'ts_code': ['SHORT'], 'shares': [shares], 'market_value_cny': [shares * 125.]})}


def test_a_target_or_sell_without_a_held_purchase_is_not_implementation(evaluator):
    targets = pd.DataFrame({'SHORT': [.25]}, index=pd.to_datetime(['2021-01-04']))
    assert evaluator.required_sleeve_participation(targets, table(), ['SHORT'])['passed']
    for tables in [table(buy=-100), table(buy=0), table(shares=0)]:
        assert not evaluator.required_sleeve_participation(targets, tables, ['SHORT'])['passed']
    assert not evaluator.required_sleeve_participation(targets * 0, table(), ['SHORT'])['passed']


def test_undeclared_required_exposures_are_rejected_before_claim(evaluator):
    def forbidden(*args, **kwargs): raise AssertionError('No lease or consumption should occur')
    ledger = SimpleNamespace(claim=forbidden)
    with pytest.raises(ValueError, match='before claim'):
        evaluator.evaluate(ledger, None, None, {}, {'deployed': {}, 'information': {}, 'control': {}}, {}, 'control')


def test_warmup_zero_does_not_hide_later_unaffordable_required_sleeve(evaluator):
    dates = pd.to_datetime(['2021-01-04', '2021-01-05'])
    targets = pd.DataFrame({'SHORT': [0., .225]}, index=dates)
    marks = pd.DataFrame({'SHORT': [125., 125.]}, index=dates)
    assert not evaluator.required_sleeve_feasibility(targets, marks, 50000., ['SHORT'])['passed']
    assert evaluator.required_sleeve_feasibility(targets, marks, 100000., ['SHORT'])['passed']


@pytest.mark.parametrize('unaffordable', [False, True])
def test_empty_control_sleeve_blocks_power_and_return_summaries(tmp_path, monkeypatch, evaluator, unaffordable):
    ledger, m, dates = setup_case(tmp_path / 'fixture')
    m['criteria'].update(minimum_weight_gap=.05, minimum_interventions=12)
    ledger.revise({'mandate': m, 'reason': 'Fixture activity requirements',
        'authorization_ref': {'path': 'prices.csv', 'sha256': file_hash(ledger.workspace / 'prices.csv')}})
    ledger.direction(direction('D2')); ledger.decide({'mode': 'focused', 'direction_id': 'D2', 'reason': 'fixture', 'next_action': 'register'})
    plan = trial(ledger, dates)
    plan.update(kind='diagnostic', stage='development', direction_id='D2',
                required_instruments={'information': ['SHORT'], 'control': ['SHORT']})
    ledger.plan(plan); index = pd.bdate_range(dates['start'], dates['end'])
    targets = pd.DataFrame({'SHORT': .25}, index=index)
    adapter = SimpleNamespace(sources={'fixture': 'same'}, audit=lambda *args: {'status': 'passed'},
        quotes={'close': pd.DataFrame({'SHORT': 150. if unaffordable else 100.}, index=index)})
    monkeypatch.setattr(evaluator, 'prepare', lambda *args, **kwargs: {'adapter': adapter, 'targets': targets.copy(),
        'details': {'receipt': pd.DataFrame({'formation_date': index})}})
    monkeypatch.setattr(evaluator, 'target_activity', lambda *args: {'target_interventions_passed': True, 'interventions': 20})
    providers = {r: {**deepcopy(plan['candidate']), 'strategy_id': r} for r in ['deployed', 'information', 'control']}
    monkeypatch.setattr(evaluator, 'account_request', lambda request, provider, prepared, cost, delay:
        {'role': provider['strategy_id'], 'cost': cost, 'delay': delay})
    executed = {}
    def execute(*args, **kwargs):
        assert not unaffordable, 'Capital feasibility must stop before any account'
        identity = args[4]
        assert identity['cost'] == kwargs['cost'] and identity['delay'] == kwargs['delay']
        executed[args[3]] = {'cost_multiple': kwargs['cost'], 'delay_sessions': kwargs['delay']}
        return {}, {'account_id': args[3]}
    monkeypatch.setattr(evaluator, 'execute_account', execute)
    class FixtureRunStore:
        def __init__(self, *args): pass
        def load_account(self, account_id, identity, **kwargs):
            return table(buy=0, shares=0) if identity['role'] == 'control' else table(), {}
    monkeypatch.setattr(evaluator, 'RunStore', FixtureRunStore)
    def no_statistics(*args, **kwargs): raise AssertionError('An unimplemented control must stop before candidate statistics')
    for name in ['effectiveness', 'metrics', 'financial_review']: monkeypatch.setattr(evaluator, name, no_statistics)
    class FixtureArchive:
        def freeze_tree(self, out):
            path = out / 'fixture-bundle.json'; write_json(path, {'fixture': True})
            return {'path': str(path), 'sha256': file_hash(path)}
    monkeypatch.setattr(evaluator, 'CentralStore', FixtureArchive)
    out = ledger.workspace / 'result'; out.mkdir()
    result, _, summaries, _ = evaluator.evaluate(ledger, ledger.workspace, out, m, providers, plan, 'control')
    assert result['development_accounts'] == (0 if unaffordable else 6) and result['status'] == 'blocked_qualification'
    assert result['stop_stage'] == ('required_sleeve_feasibility' if unaffordable else 'required_sleeve_participation')
    assert not result['full_candidate_replay_allowed'] and result['candidate_full_return'] is None
    assert result['gates'] == {} and summaries == {}
    recorded = result['execution_scenarios']['completed_accounts']
    assert len(recorded) == (0 if unaffordable else 6)
    for key, row in recorded.items():
        assert {k: v for k, v in row.items() if k != 'account_id'} == executed[row['account_id']]
        assert row['delay_sessions'] == 1
        assert row['cost_multiple'] == (4. if key.endswith(':cost') else 1.)
    if not unaffordable: assert not result['required_sleeve_participation']['control:normal']['passed']
    state = ledger.status()['state']; assert state['lease'] is None and state['mode'] == 'broad_search'
    assert state['trials']['T1']['outcome']['finding']['status'] == 'blocked_qualification'



def test_aer_new_holding_role_uses_the_public_participation_rule(evaluator):
    from quant_research.continuity.implementation import prepare_check
    days=pd.bdate_range('2024-01-02',periods=8)
    targets=pd.DataFrame({'SHORT':.25},index=days)
    details={'decisions':days,'receipt':pd.DataFrame({'formation_date':days}),
        'implementation':{'version':2,'signal_start':str(days[3].date()),
                          'required_instruments':['SHORT'],'participation':{'SHORT':'holding'}}}
    check=prepare_check(SimpleNamespace(lane='adaptive_etf_rotation'),targets,details,days,
        {'assets':['SHORT'],'max_gross':1.,'holding_sessions':[1,20]})
    tables={'daily_equity':pd.DataFrame({'trade_date':days}),
        'holding_ledger':pd.DataFrame({'trade_date':days,'ts_code':'SHORT','shares':100,'market_value_cny':2500.}),
        'order_ledger':pd.DataFrame({'trade_date':[days[1]],'signal_date':[days[0]],'ts_code':'SHORT','filled_shares':100})}
    result=evaluator.required_sleeve_participation(targets,tables,['SHORT'],check=check,delay=1)
    assert result['passed'] and result['required_instruments']['SHORT']['new_signal_buys']==0
