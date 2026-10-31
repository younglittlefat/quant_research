"""Transport already admitted FIRE models to another frozen annual cohort.

No model, account, source, threshold or private fixture is invented here.
The original preparation, job validator and family transition remain callers.
"""
from copy import deepcopy
from pathlib import Path
import json
import time

STAGE_VERSION = 1


def _read(ref, workspace):
    from quant_research.continuity.contracts import verify_ref
    return json.loads(verify_ref(ref, workspace).read_bytes())


def associate_qualification(facts_ref, financial_ref, output, *, workspace):
    """Keep old private cells and their actual current-runtime continuation."""
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.cell_spec import nas_output
    from quant_research.adapters.storage import write_json

    out = nas_output(output)
    assert not out.exists()
    out.mkdir(parents=True)
    facts = _read(facts_ref, workspace)
    private = _read(facts['private_preparation_ref'], workspace)
    old = _read(facts['private_execution_ref'], workspace)
    current = _read(facts['current_execution_ref'], workspace)
    assert {k:v for k,v in old.items() if k != 'runtime'} == {
        k:v for k,v in current.items() if k != 'runtime'}
    assert current['runtime'] == runtime_identity()
    full = _read(facts['original_full_private_chain_ref'], workspace)
    assert full['status'] == 'passed_isolated_original_FIRE_batch_PUBLIC_and_native'
    assert full['fixture_closed_cells'] >= 2
    assert full['formal_closed_cells'] == full['production_writes'] == 0
    native = _read(full['native_ref'], workspace)
    public = _read(full['PUBLIC_ref'], workspace)
    assert native['newly_closed'] == full['fixture_closed_cells']
    assert public['status'] == 'passed'
    assert _read(public['archive_ref'], workspace)['status'] == 'passed'
    assert {c['comparison_id'] for c in native['cells']} <= {
        c['comparison_id'] for c in private['cells']}
    bridge = _read(facts['original_current_runtime_bridge_ref'], workspace)
    assert bridge['status'] == 'passed_isolated_FIRE_original_cached_runtime_binding_chain'
    assert bridge['production_writes'] == bridge['financial_replays'] == 0
    installed = _read(bridge['installed_binding_ref'], workspace)
    assert installed['status'] == 'passed'
    assert installed['Source_changes'] == installed['financial_calls'] == 0
    assert _read(installed['execution_ref'], workspace) == current
    finite = _read(bridge['cached_workers_ref'], workspace)
    assert finite['status'] == 'passed_saved_original_worker_runtime'
    assert finite['current_runtime'] == current['runtime']
    assert finite['financial_replays'] == finite['production_Gate_mutations'] == 0
    assert all(r['saved_full_books_exact'] and r['all_full_NI_original_checks_passed']
        for r in finite['results'])
    assert _read(bridge['saved_delivery_ref'], workspace)['full_NI_audit_and_financial_review_exact']
    finance = _read(financial_ref, workspace)['files']
    assert len(finance) == 38
    for row in finance:
        name = str(Path(row['path']).relative_to(Path(workspace)/'src/quant_research')).replace('\\', '/')
        assert reference(row['path'])['sha256'] == row['baseline_sha256']
        assert old['runtime'][name] == current['runtime'][name] == row['baseline_sha256']
    association = dict(schema='Root_FIRE_existing_family_runtime_association_v1',
        author='/root', execution_ref=facts['current_execution_ref'],
        cells=deepcopy(private['cells']),
        original_private_preparation_ref=facts['private_preparation_ref'],
        original_private_execution_ref=facts['private_execution_ref'],
        original_private_full_chain_ref=facts['original_full_private_chain_ref'],
        actual_current_runtime_bridge_ref=facts['original_current_runtime_bridge_ref'],
        all_nonruntime_core_fields_exact=True, all_financial38_SHA_exact=True,
        new_cohort_private_fixture_executed=False, financial_replays=0,
        scope='Original private2025 cells plus the actual Source62 runtime-only continuation; no2020-2023 fixture claimed.')
    write_json(out/'association.json', association)
    qualification = dict(schema='Root_FIRE_execution_family_qualification_v1',
        author='/root', status='passed', preparation_ref=reference(out/'association.json'),
        full_chain_ref=facts['original_full_private_chain_ref'],
        financial_source_check_ref=financial_ref,
        existing_model_current_runtime_association=True,
        actual_current_runtime_bridge_ref=facts['original_current_runtime_bridge_ref'],
        new_cohort_private_fixture_executed=False, financial_replays=0,
        production_SQL_writes=0, formal_closed=0)
    write_json(out/'result.json', qualification)
    return qualification, reference(out/'result.json')


def transport_family(preparation_ref, admitted_binding_ref, output, *, workspace,
                     purpose, authorization_ref):
    """Rename generated model labels onto exact previously admitted contracts."""
    from quant_research.continuity import provider_pool
    from quant_research.continuity.provider_binding import load_binding
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.cell_spec import nas_output
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.adapters.storage import write_json
    from quant_research.core.experiment import canonical_hash

    began = time.perf_counter()
    out = nas_output(output)
    assert not out.exists()
    out.mkdir(parents=True)
    raw = _read(preparation_ref, workspace)
    assert raw['schema'] == 'native_FIRE_execution_family_preparation_v1'
    assert raw['status'] == 'passed_readonly_preparation'
    assert raw['financial_calls'] == 0 and 0 < len(raw['cells']) <= 10
    authorization = _read(authorization_ref, workspace)
    assert authorization['schema'] == 'Root_user_pipeline_authorization_20261031'
    assert authorization['financial_sources_rules_thresholds_PIT_unchanged'] is True
    assert 'cash_start_2020..2023' in authorization['cohort_policy']
    assert purpose in ('production', 'engineering_fixture')
    if purpose == 'production':
        assert raw['cohort'] in {'cash_start_2020','cash_start_2021','cash_start_2022','cash_start_2023'}
    generated = _read(raw['execution_ref'], workspace)
    admitted, pool, _ = load_binding(admitted_binding_ref, workspace,
        lane='bank_fire_cashflow')
    core = pool.core
    assert core['runtime'] == generated['runtime'] == runtime_identity()
    assert {k:v for k,v in generated.items() if k != 'approved_models'} == {
        k:v for k,v in core.items() if k != 'approved_models'}
    mapping = {}
    for name, contract in generated['approved_models'].items():
        matches = [key for key, value in core['approved_models'].items()
            if value == contract]
        assert len(matches) == 1, ('not_an_already_admitted_model_and_scenario', name)
        mapping[name] = matches[0]
    assert len(set(mapping.values())) == len(mapping)
    profile = deepcopy(pool.envelope)
    profile['output_root'] = str(out/'pool-workers')
    jobs = dict(schema='native_provider_execution_jobs_v2', comparisons={})
    cells, proofs = [], []
    for cell in raw['cells']:
        old_entry = cell['pool_inventory']
        entry = dict(model_key=mapping[old_entry['model_key']], jobs={},
            job_models={role:mapping[name] for role,name in old_entry['job_models'].items()})
        expected = {r['account_id']:r['identity'] for r in [
            *cell['native'].values(), *cell['true_Base'].values()]}
        actual = {}
        folder = out/'jobs'/cell['item']
        folder.mkdir(parents=True)
        for role, job_ref in old_entry['jobs'].items():
            original = _read(job_ref, workspace)
            job = deepcopy(original)
            job['model_key'] = mapping[original['model_key']]
            job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
            assert {k:v for k,v in job.items() if k not in ('model_key','financial_contract_sha256')} == {
                k:v for k,v in original.items() if k not in ('model_key','financial_contract_sha256')}
            auth = profile['authorizations'][job['model_key']]
            for key in auth:
                if job[key] not in auth[key]:
                    auth[key].append(job[key])
            provider_pool._validate_job(job, core, auth, rehash_inputs=True)
            assert job['request']['window'] == cell['window']
            for scenario in job['scenarios']:
                identity = scenario['expected_identity']
                aid = canonical_hash(identity)
                assert aid in expected and expected[aid] == identity and aid not in actual
                actual[aid] = identity
            path = folder/(role+'.json')
            write_json(path, job)
            entry['jobs'][role] = reference(path)
        assert actual == expected
        assert cell['native'] == cell['contract_row']['native_full_NI']
        assert cell['true_Base'] == cell['contract_row']['actual_Base_full_NI']
        jobs['comparisons'][cell['comparison_id']] = entry
        cells.append({**deepcopy(cell), 'pool_inventory':entry})
        proofs.append(dict(item=cell['item'], full_NI_exact=True,
            original_job_fields_except_model_label_and_derived_hash_exact=True))
    write_json(out/'profile.json', profile)
    write_json(out/'jobs.json', jobs)
    closure = deepcopy(admitted['closure_group'])
    assert {c['pool_inventory']['model_key'] for c in cells} == {closure['model_key']}
    closure['output_root'] = str(out/'delivery-observations')
    binding = dict(schema='native_provider_execution_binding_v1',
        profile_ref=reference(out/'profile.json'), jobs_ref=reference(out/'jobs.json'),
        closure_group=closure, pilot=admitted['pilot'])
    write_json(out/'binding.json', binding)
    for cell in cells:
        refs = list(cell['pool_inventory']['jobs'].values())
        selected = provider_pool._validate_binding(binding, binding['profile_ref'],
            refs, [_read(ref, workspace) for ref in refs], binding['pilot'], core,
            profile['groups'], profile['execution_ref']['sha256'])
        assert selected == cell['comparison_id']
    proof = dict(schema='Root_FIRE_admitted_annual_model_transport_v1',
        author='/root', original_generated_preparation_ref=preparation_ref,
        admitted_binding_ref=admitted_binding_ref, admitted_execution_ref=profile['execution_ref'],
        authorization_ref=authorization_ref, model_label_mapping=mapping,
        rows=proofs, all_original_financial_checks_retained=True,
        new_cohort_fixture_executed=False, financial_replays=0, production_SQL_writes=0,
        wall_seconds=time.perf_counter()-began)
    write_json(out/'transport-proof.json', proof)
    result = {**deepcopy(raw), 'cells':cells,
        'binding_ref':reference(out/'binding.json'),
        'execution_ref':profile['execution_ref'],
        'execution_contracts':core['approved_models'],
        'admitted_family_transport_ref':reference(out/'transport-proof.json')}
    write_json(out/'result.json', result)
    return result, reference(out/'result.json')
