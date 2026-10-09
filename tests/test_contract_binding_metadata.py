"""Binding reads task metadata; execution still verifies immutable workloads."""
from copy import deepcopy
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.adapters.storage import write_json
from quant_research.continuity import session, campaign_delivery
from quant_research.core.experiment import canonical_hash, EvidenceError
from test_research_session import ArchiveFixture
from test_session_account_storage import case


def binding_case(tmp_path, *, factored, checks):
    body = case(tmp_path)
    if not factored:
        del body['account_inventory_storage']
    body['completion_contract'] = {'implementation_checks': checks}
    mandate = {'lane': body['lane'], 'purpose': 'research',
               'execution': {'initial_cash': 100000.}, 'target': 'deployed',
               'benchmarks': {'deployed': {'original': 'Base provider'}}}
    version = {'mandate': mandate, 'sha256': canonical_hash(mandate)}
    state = {'lane': body['lane'], 'versions': [version], 'active_version': 0}
    ledger = SimpleNamespace(workspace=tmp_path, store=ArchiveFixture(tmp_path/'archive'),
                             status=lambda: {'state': state}, mandate=lambda _: mandate)
    path = tmp_path/'task.json'
    session._save(ledger, body, path)
    write_json(session._pointer(ledger, body['lane']), {'path': str(path)})
    adapter = SimpleNamespace(lane=body['lane'], initial_cash=100000.,
                              evaluation_sessions=pd.bdate_range('2020-01-02', periods=3),
                              account_tables=('daily_equity', 'orders'))
    return ledger, state, body, path, adapter


@pytest.mark.parametrize('factored', [False, True])
@pytest.mark.parametrize('checks', [False, True])
def test_binding_keeps_all_fields_without_materializing_accounts(tmp_path, monkeypatch, factored, checks):
    ledger, state, body, path, adapter = binding_case(tmp_path, factored=factored, checks=checks)
    before = deepcopy(ledger.store.records)
    old_task, _, _ = session.load_session(ledger, state=state)  # original full-read content
    assert old_task == body
    original = session.load_session
    calls = []
    def load(*args, **kwargs):
        calls.append(kwargs)
        return original(*args, **kwargs)
    monkeypatch.setattr(session, 'load_session', load)
    def cannot_expand(*args, **kwargs):
        pytest.fail('contract_binding unexpectedly materialized account data')
    monkeypatch.setattr(session, '_workload_accounts', cannot_expand)
    binding = campaign_delivery.contract_binding(ledger, adapter)
    expected = {'version': 0, 'mandate_sha256': state['versions'][0]['sha256'],
                'base_role': 'deployed', 'base_provider': {'original': 'Base provider'},
                'sessions': ['2020-01-02','2020-01-03','2020-01-06'],
                'required_tables': ['daily_equity','orders']}
    if old_task['completion_contract']['implementation_checks']:
        expected['implementation_checks'] = True
    assert binding == expected and calls == [{'state': state, 'materialize_accounts': False}]
    assert ledger.store.records == before


def test_binding_runtime_version_reuse_keeps_frozen_contract_checks(tmp_path):
    ledger, state, _, _, adapter = binding_case(tmp_path, factored=True, checks=True)
    original = campaign_delivery.contract_binding(ledger, adapter)
    plan = {'delivery_contract': original, 'lane': adapter.lane, 'initial_cash': adapter.initial_cash}
    state['versions'].append(deepcopy(state['versions'][0]));state['active_version'] = 1
    preflight = []
    ledger._preflight = lambda got: preflight.append(got)
    assert campaign_delivery.contract_binding(ledger, adapter, frozen=plan) is original
    assert preflight == [state]
    bad = deepcopy(plan);bad['delivery_contract']['required_tables'].append('unknown')
    with pytest.raises(EvidenceError, match='beyond runtime version'):
        campaign_delivery.contract_binding(ledger, adapter, frozen=bad)


@pytest.mark.parametrize('damage,match', [('body','context identity'),('revision','context identity'),
                                        ('runtime','another checkout'),('lane','another lane')])
def test_binding_metadata_still_checks_authority_and_runtime(tmp_path, damage, match):
    ledger, _, body, _, adapter = binding_case(tmp_path, factored=True, checks=True)
    key = ('research_session', body['lane']+'/'+body['run_id'])
    stored, revision = ledger.store.records[key]
    if damage == 'body':
        stored['run_id'] = 'tampered'  # unchanged authoritative revision must reject
    elif damage == 'revision':
        ledger.store.records[key] = (stored, '0'*64)
    elif damage == 'lane':
        stored['lane'] = 'another-lane'
        ledger.store.records[key] = (stored, canonical_hash(stored))
    else:
        (tmp_path/'src/quant_research').mkdir(parents=True)
    with pytest.raises(EvidenceError, match=match):
        campaign_delivery.contract_binding(ledger, adapter)


def test_metadata_binding_cannot_admit_damaged_workload_for_execution_or_save(tmp_path):
    ledger, state, body, path, adapter = binding_case(tmp_path, factored=True, checks=True)
    (tmp_path/'workload.json').write_text('{}', encoding='utf-8')
    assert campaign_delivery.contract_binding(ledger, adapter)['implementation_checks'] is True
    plan = tmp_path/'plan.json';write_json(plan, {})
    for full_check in [lambda: session.load_session(ledger, state=state),
                       lambda: session.require_session(ledger, state),
                       lambda: session.register_campaign(ledger, plan_ref=session.reference(plan)),
                       lambda: session._save(ledger, body, path)]:
        with pytest.raises(EvidenceError, match='evidence missing or changed'):
            full_check()
