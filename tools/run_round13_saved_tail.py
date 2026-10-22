"""One Root owner freezes and executes one existing src saved N or PUBLIC stage.

No replay, implicit recovery, new gate key, automatic retry or next-cell loop.
PUBLIC retains its real stdin context-read/signature barrier in this owner.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='Strict reference to Root dispatch JSON')
    parser.add_argument('--finite-saved-read', action='store_true',
                        help='Read the successful M books in isolated NAS outputs; no gate mutation or dispatch')
    args = parser.parse_args()
    if args.input is None:
        print('DEFAULT STOP: no saved N, PUBLIC, funds, recovery or next cell')
        return
    from quant_research.adapters.storage import write_json
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity.cell_pipeline import reference, run_cells
    from quant_research.continuity.cell_spec import load_spec, nas_output, pinned
    from quant_research.continuity.models import period_aer as model
    from quant_research.continuity.stage_context import StageContext

    def read(ref):
        return json.loads(pinned(ref).read_bytes())
    authority_ref = json.loads(args.input.read_bytes())
    authority = read(authority_ref)
    if args.finite_saved_read:
        return finite_saved_read(authority_ref, authority, read)
    assert authority['schema'] == 'Root_Round13_one_saved_tail_dispatch_v1'
    assert authority['author'] == '/root' and authority['phase'] in ('N', 'PUBLIC')
    assert authority['funding_authorized'] is authority['automatic_retry'] is False
    assert authority['one_existing_saved_stage_authorized'] is True
    if authority['phase'] == 'PUBLIC':
        assert sys.stdin.isatty(), (
            'PUBLIC requires a verified live terminal for its original stdin signature barrier; '
            'stop before preparation or gate reservation')
    source_ref = reference(model.__file__)
    assert __debug__ and sys.flags.dont_write_bytecode and not sys.flags.optimize
    workspace = Path(model.__file__).resolve().parents[4]
    assert Path.cwd().resolve() == workspace and Path(os.environ['PYTHONPATH']).resolve() == workspace/'src'
    assert os.environ['PYTHONHASHSEED'] == '20261020'
    assert all(os.environ[key] == '1' for key in
        ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'))
    config = deepcopy(load_spec(authority['validated_context_spec_ref']))
    assert len(config['cells']) == len(config['cells'][0]['stages']) == 1
    cell = config['cells'][0]
    stage = cell['stages'][0]
    assert stage['name'] == authority['phase'] and stage['module_ref'] == source_ref
    config['purpose'] = 'research'
    parameters = config['parameters']
    assert not parameters.get('saved_output_identity_ref') and not parameters.get('saved_output_identity_refs')
    parameters['technical_continuation_ref'] = authority['technical_continuation_ref']
    parameters['working_root'] = str(nas_output(authority['working_root']))
    parameters['gate_root'] = str(nas_output(authority['gate_root']))
    parameters['owner_command_marker'] = 'tools/run_round13_saved_tail.py'
    ctx = StageContext(config, cell, stage)
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(authority['guard_receipt_ref'])
    guard.no_financial_process()
    profile = read(authority['performance_profile_ref'])
    assert profile['reader_ref'] == source_ref and profile['entry_version'] == source_ref['sha256']
    # A legacy reader acceptance lacks migrated-src admission fields. Check
    # before any owner/preparation output or dispatch, for N and PUBLIC alike.
    model._require_migration_admission(ctx, read(profile['acceptance_ref']))
    if authority['phase'] == 'PUBLIC':
        assert set(profile) == {
            'schema', 'lane', 'stage', 'comparable_key', 'entry_version',
            'max_inflight', 'parallel_pilot', 'baseline_ref', 'reader_ref',
            'Source_version', 'code_identity', 'runtime_identity',
            'environment_identity', 'gate_root', 'acceptance_ref'}
    assert Path(profile['gate_root']).resolve() == Path(parameters['gate_root']).resolve()
    decision = PerformanceGate(profile['gate_root']).check(
        profile['lane'], profile['comparable_key'], profile['entry_version'])
    assert decision['allowed'] is True and decision['pending_count'] == 0, (
        'Original performance STOP/recover must finish before saved dispatch', decision)
    output = nas_output(authority['owner_output_root'])
    assert not output.exists()
    output.mkdir()
    def save(name, value):
        path = output/name
        assert not path.exists()
        write_json(path, value)
        return reference(path)
    save('Root-input.json', dict(authority_ref=authority_ref, actual_owner_PID=os.getpid(),
        source_ref=source_ref, guard_receipt_ref=authority['guard_receipt_ref']))
    preparation = deepcopy(authority['preparation_request'])
    assert preparation['phase'] == authority['phase']
    preparation.update(author='/root', actual_owner_PID=os.getpid(), funding_authorized=False,
        automatic_retry=False, guard_receipt_ref=authority['guard_receipt_ref'],
        performance_profile_ref=authority['performance_profile_ref'], output_root=str(output/'prepared'))
    tick, cpu = time.perf_counter(), time.process_time()
    prepared = model.prepare_saved_spec(ctx, preparation)
    save('preparation-clock.json', dict(wall_seconds=time.perf_counter()-tick,
        CPU_seconds=time.process_time()-cpu, scope='Actual same-owner saved-spec preparation only'))
    save('preparation-result.json', prepared)
    guard.no_financial_process()
    result = run_cells(prepared['spec_ref'], output/'pipeline')
    save('result.json', result)
    print(json.dumps(reference(output/'result.json')), flush=True)


def finite_saved_read(authority_ref, authority, read):
    """Invoke existing src saved-book checks, retaining their limited scope."""
    from quant_research import runner
    from quant_research.adapters.storage import Snapshot, write_json
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.cell_spec import load_spec
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.models import period_aer as model
    from quant_research.continuity.stage_context import StageContext
    from quant_research.adapters import central
    from unittest.mock import patch
    from round13_fixture_storage import fixture_output_root, ReadOnlyProduction

    strict_read = read

    def read(ref):
        assert type(ref) is dict and set(ref) in ({'path', 'sha256'}, {'path', 'sha256', 'bytes'})
        actual = reference(ref['path'])
        assert all(actual[key] == value for key, value in ref.items())
        return strict_read(actual)

    assert authority['schema'] == 'Root_Round13_finite_saved_book_read_v1'
    assert authority['author'] == '/root'
    assert authority['financial_replay_authorized'] is authority['gate_mutation_authorized'] is False
    config = deepcopy(load_spec(authority['validated_context_spec_ref']))
    cell, stage = config['cells'][0], config['cells'][0]['stages'][0]
    assert stage['module_ref'] == reference(model.__file__)
    config['parameters']['technical_continuation_ref'] = authority['technical_continuation_ref']
    ctx = StageContext(config, cell, stage)
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(authority['guard_receipt_ref'])
    guard.no_financial_process()
    q = read(authority['saved_N_template_ref'])
    money = read(q['money_result_ref'])
    summary = read(q['money_summary_ref'])
    spec, observed = read(summary['comparison_spec_ref']), read(summary['observed_ref'])
    pure = read(q['pure_result_ref'])
    saved_cell = next(row for row in pure['rows']
                      if (row['item'], row['cohort']) == (q['item'], q['cohort']))
    pure_authority = read(q['pure_authority_ref'])
    entry = next(row for row in pure_authority['requests']
                 if (row['item'], row['cohort']) == (q['item'], q['cohort']))
    original_request, benchmark = read(entry['request_ref']), read(q['current_provider_ref'])
    bridge = model._effective_runtime_bridge(ctx, q['runtime_bridge_ref'])
    current_runtime = runtime_identity()
    assert bridge['current_runtime'] == current_runtime
    assert bridge['after_checkpoint']['Source_version'] == 187
    assert read(authority['technical_continuation_ref'])['financial_replays'] == 0
    request = {**original_request, 'runtime': current_runtime}
    output = fixture_output_root(authority['output_root'])
    assert not output.exists()
    output.mkdir()
    numeric = model._original_numeric(ctx)
    tick, cpu = time.perf_counter(), time.process_time()
    with patch.object(central, 'CentralStore', ReadOnlyProduction), \
            central.read_evidence_operation(), Snapshot.reuse_scope():
        adapter, receipt, evidence = model.prepare_saved_M_context(
            ctx, q, money, saved_cell, request, benchmark, bridge)
        unique, roles, books = model.read_saved_books(ctx, dict(
            adapter=adapter, spec=spec, observed=observed, account_root=Path(spec['account_root']),
            numeric=numeric, output=output, guard=guard.no_financial_process))
    wall, cpu_seconds = time.perf_counter()-tick, time.process_time()-cpu
    guard.no_financial_process()
    assert reference(model.__file__) == stage['module_ref']
    assert current_runtime == runtime_identity()
    result = dict(schema='Root_Round13_finite_saved_book_read_result_v1', status='passed',
        authority_ref=authority_ref, actual_owner_PID=os.getpid(), item=q['item'],
        model_ref=stage['module_ref'], wall_seconds=wall, CPU_seconds=cpu_seconds,
        code_identity=runner.code_identity(), runtime_identity=current_runtime,
        environment_identity=environment_identity(), preparation_receipt=receipt,
        unique_accounts=unique, role_to_account=roles, preparation_refs=evidence,
        book_refs=books, unique_NI=9, tables=63, all_original_metrics_exact=True,
        financial_replays=0, formal_PUBLIC_calls=0, gate_mutations=0,
        normal_sample=False, full_saved_N_stage=False,
        scope='Limited current-src successful-M context preparation plus original 9-NI/63-table numeric readback. Excludes saved-N metadata preflight and archive; not a full-stage or whole-cell timing.')
    path = output/'result.json'
    write_json(path, result)
    print(json.dumps(reference(path)), flush=True)


if __name__ == '__main__':
    main()
