"""Pre-account source repairs preserve failed campaigns without blocking successors."""
from copy import deepcopy
from pathlib import Path

import pytest

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
from quant_research.continuity.delivery import progress
from quant_research.core.experiment import EvidenceError
from test_campaign_delivery import campaign_case, run, review_all, archive_fixture_refs, fixture_resolver
import quant_research.runner as runner


def failed_campaign(ledger, adapter, root, monkeypatch, *, source='missing-carrier-input'):
    original = adapter.preflight
    original_sources = adapter.sources
    adapter.sources = {'fixture': source}
    def reject(*args, **kwargs):
        raise EvidenceError('source', 'candidate carrier absent before workload')
    monkeypatch.setattr(adapter, 'preflight', reject)
    with pytest.raises(EvidenceError, match='carrier absent'):
        run(ledger, adapter, root)
    monkeypatch.setattr(adapter, 'preflight', original)
    adapter.sources = original_sources
    return session.reference(root/adapter.lane/'plan.json')


def repair(ledger, old_ref, new_ref, **overrides):
    return session.link_campaign_repair(ledger, old_plan_ref=old_ref, new_plan_ref=new_ref,
        failure_ref=overrides.get('failure_ref', session.reference(Path(old_ref['path']).parent/'delivery-summary.json')),
        reason='Correct missing source carriers; economic definitions and conditions unchanged.')


def register_successor(ledger, adapter, root, old_ref, *, change=None):
    plan = deepcopy(read_json(old_ref['path']))
    plan['source_identities'] = {'fixture': 'corrected-source-'+root.name}
    if change: change(plan)
    path = root/adapter.lane/'plan.json'; write_json(path, plan)
    ref = session.reference(path)
    session.register_campaign(ledger, plan_ref=ref)
    return ref


def test_real_preflight_failure_repair_five_reviews_and_retired_original(tmp_path, monkeypatch):
    import quant_research.adapters.central as central
    original = tmp_path/'original'
    ledger, adapter, old_root = campaign_case(original, monkeypatch, count=5, periods=40)
    old_ref = failed_campaign(ledger, adapter, old_root, monkeypatch)
    new_root = original/'replacement'
    run(ledger, adapter, new_root)
    before = review_all(ledger)
    assert (before['N'], before['M'], before['R']) == (5, 5, 5)
    assert not before['ready'] and len(before['unbound_results']) == 5
    new_ref = session.reference(new_root/adapter.lane/'plan.json')
    link = repair(ledger, old_ref, new_ref)
    assert repair(ledger, old_ref, new_ref) == link
    after = session.task_progress(ledger)
    assert (after['N'], after['M'], after['R']) == (5, 5, 5)
    assert after['ready'] and after['economic_review_rate'] == 1 and not after['unbound_results']
    body, _, _ = session.load_session(ledger); state = ledger.status()['state']
    complete = progress(body, state, original)
    assert old_ref in complete['evidence_refs'] and link['failure_ref'] in complete['evidence_refs']
    archive = tmp_path/'objects'; archive_fixture_refs(complete['evidence_refs'], archive)
    retired = tmp_path/'retired'
    assert original.resolve().is_relative_to(tmp_path.resolve()) and not retired.exists()
    original.rename(retired)
    fresh = tmp_path/'fresh'; fresh.mkdir()
    monkeypatch.setattr(central, 'resolve_evidence', fixture_resolver(archive))
    recovered = progress(body, state, fresh)
    assert recovered['ready'] and recovered['candidates'] == complete['candidates']
    assert recovered['evidence_refs'] == complete['evidence_refs'] and not original.exists()
    # A missing original directory alone never proves zero accounts: lose a
    # frozen failure object and the archived repair must fail closed.
    failure_object = archive/link['failure_ref']['sha256']
    failure_object.rename(archive/'preserved-failure')
    with pytest.raises(EvidenceError, match='missing or changed'):
        progress(body, state, fresh)


def test_link_does_not_complete_an_unfinished_successor(tmp_path, monkeypatch):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, periods=40)
    old_ref = failed_campaign(ledger, adapter, root, monkeypatch)
    new_root = tmp_path/'replacement'
    run(ledger, adapter, new_root, limit=0)
    new_ref = session.reference(new_root/adapter.lane/'plan.json')
    repair(ledger, old_ref, new_ref)
    assert len(session.task_progress(ledger)['unbound_results']) == 2
    run(ledger, adapter, new_root)
    value = session.task_progress(ledger)
    assert (value['N'], value['M'], value['R']) == (1, 1, 0)
    assert not value['ready'] and not value['unbound_results']


@pytest.mark.parametrize('change', ['formula', 'window', 'roles', 'failure'])
def test_repair_rejects_changed_terms_or_missing_failure(tmp_path, monkeypatch, change):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, periods=40)
    old_ref = failed_campaign(ledger, adapter, root, monkeypatch)
    def mutate(plan):
        if change == 'formula': plan['experiments'][0]['formula'] += ' changed economics'
        if change == 'window': plan['delivery_contract']['sessions'] = plan['delivery_contract']['sessions'][1:]
        if change == 'roles': plan['account_jobs'] = plan['account_jobs'][:-1]
    new_ref = register_successor(ledger, adapter, tmp_path/'replacement', old_ref, change=mutate)
    options = {'failure_ref': {'path': str(root/adapter.lane/'delivery-summary.json'), 'sha256': '0'*64}} if change == 'failure' else {}
    with pytest.raises(EvidenceError, match='economic definition|cohort|failure evidence'):
        repair(ledger, old_ref, new_ref, **options)
    assert not session.load_session(ledger)[0].get('campaign_repairs')


def test_repair_cannot_erase_actual_partial_accounts(tmp_path, monkeypatch):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, periods=40)
    execute = runner.execute_account; calls = []
    def interrupt(*args, **kwargs):
        calls.append(args[3])
        if len(calls) == 2: raise RuntimeError('after actual candidate account')
        return execute(*args, **kwargs)
    monkeypatch.setattr(runner, 'execute_account', interrupt)
    with pytest.raises(RuntimeError, match='actual candidate'):
        run(ledger, adapter, root)
    old_ref = session.reference(root/adapter.lane/'plan.json')
    new_ref = register_successor(ledger, adapter, tmp_path/'replacement', old_ref)
    assert session.task_progress(ledger)['M'] == 1
    with pytest.raises(EvidenceError, match='discard'):
        repair(ledger, old_ref, new_ref)
    assert session.task_progress(ledger)['M'] == 1
    assert list((root/'_accounts').rglob('manifest.json'))


def test_repair_rejects_unexecuted_workload_cycles_and_second_successor(tmp_path, monkeypatch):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, periods=40)
    old_ref = failed_campaign(ledger, adapter, root, monkeypatch)
    new_ref = failed_campaign(ledger, adapter, tmp_path/'replacement', monkeypatch, source='second-missing-source')
    repair(ledger, old_ref, new_ref)
    with pytest.raises(EvidenceError, match='cycle'):
        repair(ledger, new_ref, old_ref)
    third = register_successor(ledger, adapter, tmp_path/'third', old_ref)
    with pytest.raises(EvidenceError, match='different successor'):
        repair(ledger, old_ref, third)
    write_json(root/adapter.lane/'items/C0/workload.json', {'partial': 'no account yet'})
    with pytest.raises(EvidenceError, match='discard'):
        session.task_progress(ledger)


def test_missing_original_cannot_be_asserted_unexecuted(tmp_path, monkeypatch):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, periods=40)
    old_ref = failed_campaign(ledger, adapter, root, monkeypatch)
    failure_ref = session.reference(root/adapter.lane/'delivery-summary.json')
    new_ref = register_successor(ledger, adapter, tmp_path/'replacement', old_ref)
    retired = tmp_path/'old-run-retired'
    assert root.resolve().is_relative_to(tmp_path.resolve()) and not retired.exists()
    root.rename(retired)
    with pytest.raises(EvidenceError, match='original run directory'):
        session.link_campaign_repair(ledger, old_plan_ref=old_ref, new_plan_ref=new_ref,
            failure_ref=failure_ref, reason='Cannot prove absence from a missing path.')


def test_pre_account_private_code_repair_preserves_both_sources(tmp_path, monkeypatch):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, periods=40)
    old_source = tmp_path/'provider_old.py'; old_source.write_text('SLOTS = 50\n', encoding='utf-8')
    new_source = tmp_path/'provider_fixed.py'; new_source.write_text('SLOTS = 50  # fixed allocator\n', encoding='utf-8')
    adapter.research_policy = {'slots': 50, 'provider_ref': session.reference(old_source), 'private_dependencies': []}
    old_ref = failed_campaign(ledger, adapter, root, monkeypatch)
    def mutate(plan): plan['research_policy']['provider_ref'] = session.reference(new_source)
    new_ref = register_successor(ledger, adapter, tmp_path/'replacement', old_ref, change=mutate)
    repair(ledger, old_ref, new_ref)
    body, _, _ = session.load_session(ledger)
    from quant_research.continuity.campaign_delivery import validate_repair
    _, _, refs = validate_repair(body['campaign_repairs'][0], body, ledger.status()['state'], tmp_path)
    assert session.reference(old_source) in refs and session.reference(new_source) in refs
    assert not session.task_progress(ledger)['ready']  # Source repair does not deliver research.
    new_source.write_text('SLOTS = 40\n', encoding='utf-8')
    with pytest.raises(EvidenceError, match='missing or changed'):
        session.task_progress(ledger)


@pytest.mark.parametrize('change', ['economic_policy', 'hidden_policy', 'missing_source', 'not_source', 'removed_declaration'])
def test_private_code_repair_keeps_economic_and_source_guards(tmp_path, monkeypatch, change):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, periods=40)
    source = tmp_path/'provider.py'; source.write_text('SLOTS = 50\n', encoding='utf-8')
    adapter.research_policy = {'slots': 50, 'provider_ref': session.reference(source), 'private_dependencies': []}
    old_ref = failed_campaign(ledger, adapter, root, monkeypatch)
    def mutate(plan):
        policy = plan['research_policy']
        if change == 'economic_policy': policy['slots'] = 40
        if change == 'hidden_policy': policy['provider_ref']['slots'] = 40
        if change == 'missing_source': policy['provider_ref']['sha256'] = '0'*64
        if change == 'not_source': policy['provider_ref']['path'] = str(tmp_path/'data.csv')
        if change == 'removed_declaration': del policy['provider_ref']
    new_ref = register_successor(ledger, adapter, tmp_path/'replacement', old_ref, change=mutate)
    with pytest.raises(EvidenceError): repair(ledger, old_ref, new_ref)
    assert not session.load_session(ledger)[0].get('campaign_repairs')
