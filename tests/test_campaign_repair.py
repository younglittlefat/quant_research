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


def planned_only_case(tmp_path):
    """Small frozen public-batch metadata; this fixture executes no accounts."""
    from quant_research.continuity.campaign_delivery import unexecuted_campaign_files
    from quant_research.core.experiment import canonical_hash
    lane, item = 'fixture_lane', 'C0'
    window = {'start': '2020-01-02', 'end': '2020-01-03'}
    roots = [tmp_path/'old'/item/'continuous', tmp_path/'new'/item/'continuous']
    states, plans, refs = [], [], []
    accounts = {}
    for role in ('candidate:normal', 'deployed:normal'):
        identity = {'initial_cash': 50000., 'sources': {'market': 'fixed'}, 'targets': role,
                    'account_window': window, 'computation_files': {'markets/engine.py': 'unchanged'}}
        accounts[role] = {'account_id': canonical_hash(identity), 'identity': identity}
    for number, root in enumerate(roots):
        provider = {'function': 'prepare_base', 'config': {'manifest_ref': {'version': number}}}
        mandate = {'lane': lane, 'target': 'deployed', 'execution': {'initial_cash': 50000.},
                   'constraints': {}, 'criteria': {}, 'statistics': {}, 'benchmarks': {'deployed': provider}}
        version = {'mandate': mandate, 'sha256': canonical_hash(mandate)}
        states.append(version)
        plan = {'lane': lane, 'experiments': [{'item_id': item, 'formula': 'fixed'}],
                'initial_cash': 50000., 'comparison_protocol': 'descriptive_comparison_v1',
                'evaluation_spec': {'gate': 'unchanged'}, 'source_identities': {'market': 'fixed'},
                'evaluation_inputs': {'providers': {'base': str(number)}, 'variants': [1, 2]},
                'delivery_contract': {'version': number, 'mandate_sha256': version['sha256'],
                    'base_role': 'deployed', 'base_provider': provider,
                    'sessions': list(window.values()), 'required_tables': ['daily_equity']}}
        plans.append(plan)
        path = root/lane/'plan.json'; write_json(path, plan); refs.append(session.reference(path))
        prepared = {**accounts['deployed:normal']['identity'], 'computation_files': {'checks:runtime': str(number)}}
        workload = {'item_id': item, 'plan_id': canonical_hash(plan), 'native_accounts': accounts,
                    'base_accounts': {'base:candidate:normal': accounts['deployed:normal']},
                    'base_equivalences': {'base:candidate:normal': {
                        'native_role': 'deployed:normal', 'prepared_identity': prepared}},
                    'computation_files': {'markets/engine.py': 'unchanged'}, 'comparisons': {},
                    'economic_mechanisms': 1, 'role_count': 2, 'unique_accounts': 2}
        write_json(root/lane/'items'/item/'workload.json', workload)
    old_root = roots[0]
    failure = {'planned': 1, 'completed': 0, 'items': [dict(item_id=item, status='not_delivered',
                reason='Owned process stopped before first account after memory overrun', result_path=None)]}
    write_json(old_root/lane/'delivery-summary.json', failure)
    declaration = {'output_root': str(tmp_path/'old'), 'account_cache': str(tmp_path/'original-cache')}
    write_json(tmp_path/'declaration.json', declaration)
    write_json(tmp_path/'manifest.json', {'lane': lane, 'items': {item: {}}, 'windows': {'continuous': window}})
    write_json(tmp_path/'provider.json', plans[0]['delivery_contract']['base_provider'])
    batch = {**declaration, 'schema': 'signal_role_batch_v1', 'run_id': 'fixture-run',
             'manifest_ref': session.reference(tmp_path/'manifest.json'),
             'provider_ref': session.reference(tmp_path/'provider.json'),
             'input_ref': session.reference(tmp_path/'declaration.json')}
    write_json(tmp_path/'batch.json', batch); batch_ref = session.reference(tmp_path/'batch.json')
    proof = {'schema': 1, 'root': str(old_root.resolve()), 'original_batch_ref': batch_ref,
             'files': unexecuted_campaign_files(old_root, original_batch_ref=batch_ref, workspace=tmp_path)}
    write_json(tmp_path/'proof.json', proof)
    row = {'old_plan_ref': refs[0], 'new_plan_ref': refs[1], 'unexecuted_ref': session.reference(tmp_path/'proof.json'),
           'failure_ref': session.reference(old_root/lane/'delivery-summary.json'), 'reason': 'Runtime-only repair'}
    body = {'run_id': 'fixture-run', 'comparisons': [], 'campaigns': [{'plan_ref': ref} for ref in refs]}
    return row, body, {'versions': states}, roots, accounts


def test_planned_zero_account_repair_retains_exact_physical_identities(tmp_path):
    from quant_research.continuity.campaign_delivery import validate_repair
    row, body, state, roots, _ = planned_only_case(tmp_path)
    old_id, new_id, refs = validate_repair(row, body, state, tmp_path)
    assert old_id != new_id
    assert session.reference(roots[0]/'fixture_lane/items/C0/workload.json') in refs
    assert session.reference(roots[1]/'fixture_lane/items/C0/workload.json') in refs


@pytest.mark.parametrize('damage', ['target', 'capital', 'engine', 'base_alias', 'gate', 'shared_account',
                                   'partial_local_account', 'registered_workload', 'undeclared_workload',
                                   'qualification'])
def test_planned_repair_rejects_economic_changes_or_any_account_output(tmp_path, damage):
    from quant_research.continuity.campaign_delivery import validate_repair
    from quant_research.core.experiment import canonical_hash
    row, body, state, roots, accounts = planned_only_case(tmp_path)
    workload_path = roots[1]/'fixture_lane/items/C0/workload.json'
    workload = read_json(workload_path)
    if damage in ('target', 'capital', 'engine'):
        field = {'target': 'targets', 'capital': 'initial_cash', 'engine': 'computation_files'}[damage]
        workload['native_accounts']['candidate:normal']['identity'][field] = 'changed'
        write_json(workload_path, workload)
    elif damage == 'base_alias':
        workload['base_equivalences']['base:candidate:normal']['native_role'] = 'candidate:normal'
        write_json(workload_path, workload)
    elif damage in ('gate', 'qualification'):
        plan = read_json(row['new_plan_ref']['path']); plan['evaluation_spec'] = {'gate': 'relaxed'}
        if damage == 'qualification':
            plan['evaluation_spec'] = {'gate': 'unchanged'}
            version = state['versions'][1]
            version['mandate']['qualification'] = {'function': 'relaxed_qualification'}
            version['sha256'] = canonical_hash(version['mandate'])
            plan['delivery_contract']['mandate_sha256'] = version['sha256']
        write_json(row['new_plan_ref']['path'], plan)
        row['new_plan_ref'] = session.reference(row['new_plan_ref']['path'])
        body['campaigns'][1]['plan_ref'] = row['new_plan_ref']
        workload['plan_id'] = canonical_hash(plan); write_json(workload_path, workload)
    elif damage in ('shared_account', 'partial_local_account'):
        root = tmp_path/'original-cache' if damage == 'shared_account' else roots[0]/'_accounts'
        (root/'accounts'/accounts['candidate:normal']['account_id']).mkdir(parents=True)
    elif damage == 'registered_workload':
        body['comparisons'] = [{'campaign_id': canonical_hash(read_json(row['old_plan_ref']['path']))}]
    else:
        write_json(roots[0]/'fixture_lane/items/OTHER/workload.json', {})
    with pytest.raises(EvidenceError):
        validate_repair(row, body, state, tmp_path)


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
