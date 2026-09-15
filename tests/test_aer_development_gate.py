"""Zero target activity must persist and converge without running an account."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import importlib.util

import pandas as pd
import pytest

from quant_research.adapters.storage import file_hash, write_json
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
    monkeypatch.setattr(module, 'prepare', lambda *args: {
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
