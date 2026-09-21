"""Runtime-only contract revision must preserve a frozen campaign's evidence."""
from copy import deepcopy

import pytest

from quant_research.adapters.storage import read_json
from quant_research.continuity import session
from quant_research.core.experiment import EvidenceError
import quant_research.runner as runner
from test_campaign_delivery import campaign_case, run


def revise_same_contract(ledger):
    state = ledger.status()['state']
    mandate = deepcopy(ledger.mandate(state))
    ledger.revise({'mandate':mandate, 'reason':'Fixture runtime-only refresh',
                   'authorization_ref':session.reference(ledger.workspace/'prices.csv')})
    return state['active_version']


def test_campaign_stale_runtime_is_rejected_before_targets(tmp_path, monkeypatch):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch)
    adapter.context = {'fixture':True}
    called = []
    monkeypatch.setattr('quant_research.continuity.central_ledger.MySQLResearchLedger', lambda *a,**k:ledger)
    monkeypatch.setattr('quant_research.continuity.ledger.runtime_identity', lambda:{'stale':'runtime'})
    monkeypatch.setattr(adapter, 'targets', lambda *a,**k:called.append(a))
    with pytest.raises(EvidenceError, match='frozen evaluator/runtime changed'):
        runner.run_campaign(adapter, root)
    assert called == [] and not (root/adapter.lane/'plan.json').exists()


def test_runtime_only_refresh_resumes_original_plan_and_preserves_failure(tmp_path, monkeypatch):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, count=2)
    first = run(ledger, adapter, root, limit=1)[0]
    folder = root/adapter.lane
    plan = folder/'plan.json'; first_result = folder/'items/C0/result.json'
    original_plan, original_result = plan.read_bytes(), first_result.read_bytes()
    execute = runner.execute_account; attempted = []
    def interrupt(*args, **kwargs):
        attempted.append(args[3])
        if len(attempted) == 2:
            raise RuntimeError('Preserved second-item interruption')
        return execute(*args, **kwargs)
    monkeypatch.setattr(runner, 'execute_account', interrupt)
    with pytest.raises(RuntimeError, match='second-item interruption'):
        run(ledger, adapter, root)
    failures = {p:p.read_bytes() for p in (folder/'items/C1').glob('failure-*.json')}
    assert failures
    original_version = revise_same_contract(ledger)
    assert ledger.status()['state']['active_version'] == original_version+1
    monkeypatch.setattr(runner, 'execute_account', execute)
    targets = adapter.targets; requested = []
    def observe_targets(key, direction):
        requested.append(key)
        return targets(key, direction)
    monkeypatch.setattr(adapter, 'targets', observe_targets)
    preflight = ledger._preflight; checked = []
    def observe_preflight(state):
        checked.append(state['active_version'])
        return preflight(state)
    monkeypatch.setattr(ledger, '_preflight', observe_preflight)
    results = run(ledger, adapter, root)
    assert len(results) == 2 and results[0] == first
    assert checked == [original_version+1]
    assert requested and set(requested) == {'A1'}
    assert plan.read_bytes() == original_plan and first_result.read_bytes() == original_result
    assert read_json(plan)['delivery_contract']['version'] == original_version
    assert all(p.read_bytes() == raw for p,raw in failures.items())


@pytest.mark.parametrize('changed', ['economic', 'source', 'code', 'cohort', 'stale_runtime'])
def test_runtime_refresh_does_not_waive_other_frozen_identities(tmp_path, monkeypatch, changed):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch)
    run(ledger, adapter, root, limit=0)
    plan = root/adapter.lane/'plan.json'; original = plan.read_bytes()
    mandate = deepcopy(ledger.mandate(ledger.status()['state']))
    if changed == 'economic':
        mandate['objective'] += ' Changed economic objective.'
    ledger.revise({'mandate':mandate, 'reason':'Fixture refresh',
                   'authorization_ref':session.reference(ledger.workspace/'prices.csv')})
    if changed == 'source':
        adapter.sources = {**adapter.sources, 'new_source':'0'*64}
    elif changed == 'code':
        identity = runner.code_identity()
        monkeypatch.setattr(runner, 'code_identity', lambda:{**identity,'runner.py':'0'*64})
    elif changed == 'cohort':
        adapter.quotes['close'] = adapter.quotes['close'].iloc[1:]
    elif changed == 'stale_runtime':
        monkeypatch.setattr('quant_research.continuity.ledger.runtime_identity', lambda:{'newer':'runtime'})
    targets = []
    monkeypatch.setattr(adapter, 'targets', lambda *a,**k:targets.append(a))
    with pytest.raises(EvidenceError, match='contract changed|resume differs|runtime changed'):
        run(ledger, adapter, root)
    assert targets == [] and plan.read_bytes() == original
    assert not list((root/'_accounts/accounts').glob('*/manifest.json'))
