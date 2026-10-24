"""Finite original/Base-job worker reproduction in NAS, never model admission.

A uses the actual original prepare_base proposal; B uses the src-derived job.
Both execute the unchanged production worker in its existing offline fixture
mode. Only fixture storage/purpose change; full original account NIs must match.
Root must read and sign the three actual NIs before six bounded scenario calls.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import sys
import time
from unittest.mock import patch

from benchmark_round13_stages import exact, fixture_time_module
from round13_fixture_storage import fixture_output_root
from validate_round13_aer_preparation import load, read, reference, save


def run(config_ref):
    from quant_research import runner
    from quant_research.adapters import storage
    from quant_research.continuity import provider_pool
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.core.experiment import canonical_hash
    q = read(config_ref)
    assert q['author'] == '/root' and q['production_writes_authorized'] is False
    assert q['automatic_retry'] is False and q['bounded_financial_fixture_authorized'] is True
    root = fixture_output_root(q['output_root'])
    root.mkdir(parents=True, exist_ok=False)
    save(root/'input-reference.json', config_ref)
    (root/'executed-worker-controller.py').write_bytes(Path(__file__).read_bytes())
    proof = read(q['NI_preparation_AB_ref'])
    assert proof['status'] == 'passed' and proof['all_native_and_Base_NI_and_contract_fields_typed_exact'] is True
    original = read(proof['original_contract_ref'])
    a = deepcopy(original['proposed_job'])
    b = read(proof['actual_src_job_ref'])
    a['request']['environment'] = environment_identity()
    a['model_key'] = b['model_key']
    a['financial_contract_sha256'] = canonical_hash(provider_pool._contract(a))
    counts = dict(nodes=0, leaves=0)
    exact(a, b, 'original_versus_src_complete_job', counts)
    model = a['model_key']
    assert model == 'AER2024_true_Base3_054ad8556b'
    assert len(a['scenarios']) == 3 and a['selection'] is None and a['computation_mode'] == 'continuity'
    assert a['request']['runtime'] == runtime_identity()
    financial = read(q['financial_source_check_ref'])
    assert len(financial['files']) == 38
    for row in financial['files']:
        assert reference(row['path'])['sha256'] == row['baseline_sha256']
    guard = load('_Root_point_Base_worker_original_guard', q['guard_ref']['path'])
    assert reference(q['guard_ref']['path']) == q['guard_ref']
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    context = dict(author='/root', actual_owner_PID=os.getpid(), model_key=model,
        original_contract_ref=proof['original_contract_ref'], actual_src_job_ref=proof['actual_src_job_ref'],
        expected_NI={r['name']: r['expected_identity'] for r in a['scenarios']},
        runtime_identity=runtime_identity(), environment_identity=environment_identity(),
        financial_source38_exact=True, financial_calls=0, maximum_scenario_calls=6,
        production_writes=0, PUBLIC_calls=0, only_engineering=True)
    context_ref = save(root/'actual-context-before-Root-signature.json', context)
    observed = time.monotonic()
    print(json.dumps(dict(STOP_FOR_Root_point_Base_worker_signature=True,
                          context_ref=context_ref, actual_owner_PID=os.getpid())), flush=True)
    incoming = json.loads(input())
    authority = read(incoming['Root_financial_authority_ref'])
    assert authority == dict(schema='Root_point_Base_financial_fixture_authority_v1',
        author='/root', actual_owner_PID=os.getpid(), context_ref=context_ref,
        six_scenario_calls_authorized=True, production_writes=False, PUBLIC_authorized=False,
        automatic_retry=False)
    assert 0 <= time.monotonic()-observed <= 600
    guard.no_financial_process()
    save(root/'Root-input.json', incoming)

    # Existing worker fixture policy, with no shared or production account writer.
    jobs = []
    for job in (a, b):
        job = deepcopy(job)
        job['request']['mandate']['purpose'] = 'engineering_fixture'
        job['request']['mandate']['account_cache'] = None
        job['request']['account_cache'] = None
        job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
        refs = {}
        for path, sha in provider_pool._nested_refs(provider_pool._contract(job)):
            actual = reference(path)
            assert actual['sha256'] == sha
            refs[(str(Path(path).resolve()).casefold(), sha)] = actual
        job['input_refs'] = list(refs.values())
        jobs.append(job)
    exact(jobs[0], jobs[1], 'offline_fixture_jobs', counts)
    job_ref = save(root/'same-input-job.json', jobs[0])
    contract = deepcopy(original['execution_contract'])
    contract['shared_account_cache'] = False
    core = dict(schema='provider_pool_execution_v2', purpose='engineering_fixture',
        runtime=runtime_identity(), environment=environment_identity(), max_workers=1,
        approved_models={model: dict(lane=jobs[0]['lane'], execution_contract=contract)})
    core_ref = save(root/'execution-core.json', core)
    accepted = save(root/'fixture-acceptance.json', dict(
        schema='performance_gate_acceptance_v1', lane=jobs[0]['lane'], comparable_key=model,
        stage='compute', entry_version=core_ref['sha256'], max_inflight=1,
        status='passed', correctness_passed=True, finite_worker_fixture_only=True,
        not_model_admission_or_normal_sample=True))
    profile_ref = save(root/'profile.json', dict(schema='provider_pool_profile_v2',
        execution_ref=core_ref, output_root=str(root/'workers'), gate_root=str(root/'gates'),
        parent_writer_authority_ref=None, groups={model: dict(lane=jobs[0]['lane'],
            comparable_key=model, stage='compute', acceptance_ref=accepted, baseline_ref=None)},
        authorizations={model: dict(provider_sha256=[jobs[0]['provider_sha256']],
            financial_contract_sha256=[jobs[0]['financial_contract_sha256']])}))
    fixed = datetime.now().astimezone()
    class ProducerDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed.astimezone(tz) if tz else fixed.replace(tzinfo=None)
    records = []
    for arm in ('A', 'B'):
        guard.no_financial_process()
        (root/'workers').mkdir(exist_ok=False)
        with ExitStack() as stack:
            for name, module in list(sys.modules.items()):
                if module is None or not name.startswith('quant_research'):
                    continue
                if getattr(module, 'datetime', None) is datetime:
                    stack.enter_context(patch.object(module, 'datetime', ProducerDateTime))
                if getattr(module, 'time', None) is time:
                    stack.enter_context(patch.object(module, 'time', fixture_time_module()))
            started = time.perf_counter()
            outcome = provider_pool._execute_job(job_ref, profile_ref, Path.cwd())
            seconds = time.perf_counter()-started
        save(root/('measurement-'+arm+'.json'), dict(arm=arm, wall_seconds=seconds, outcome=outcome))
        assert outcome['status'] == 'completed', outcome
        saved = root/'workers'/jobs[0]['job_id']
        result = read(reference(saved/'result.json'))
        assert len(result['accounts']) == 3
        for row in result['accounts'].values():
            books, manifest = storage.RunStore(saved).load_account(
                row['account_id'], row['identity'], required=True)
            assert len(books) == 7 and manifest['audit']['status'] == 'passed'
        guard.no_financial_process()
        shutil.move(str(root/'workers'), str(root/('arm-'+arm)))
        records.append(dict(arm=arm, wall_seconds=seconds))
    paths = sorted(p.relative_to(root/'arm-A') for p in (root/'arm-A').rglob('*') if p.is_file())
    assert paths == sorted(p.relative_to(root/'arm-B') for p in (root/'arm-B').rglob('*') if p.is_file())
    byte_exact = 0
    for path in paths:
        left, right = (root/'arm-A'/path).read_bytes(), (root/'arm-B'/path).read_bytes()
        if path.suffix == '.json':
            exact(json.loads(left), json.loads(right), str(path), counts)
        elif path.suffix == '.jsonl':
            exact([json.loads(v) for v in left.splitlines()], [json.loads(v) for v in right.splitlines()], str(path), counts)
        else:
            assert left == right, str(path)
            byte_exact += 1
    ratio = records[1]['wall_seconds']/records[0]['wall_seconds']
    save(root/'result.json', dict(status='passed' if ratio <= 1.10 else 'timing_regression_requires_AB_BA_AB',
        records=records, B_over_A=ratio, all_fields_including_nonfinancial_exact=True,
        comparison_counts=counts, byte_exact_files=byte_exact, financial_scenario_calls=6,
        unique_actual_Base_NI=3, production_writes=0, normal_samples=0, PUBLIC_calls=0,
        limits='Original-versus-src job worker reproduction only; not full M/N/PUBLIC, model admission or throughput.'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    run(reference(parser.parse_args().input))
