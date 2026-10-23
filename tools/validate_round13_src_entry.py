"""Validate actual src entry identities after the frozen saved-stage A/B.

This is an engineering fixture, never a financial or production entrypoint.
It reuses the pinned A/B isolation and original validation bodies. Unlike the
byte-comparison fixture, it does not reproduce a legacy producer identity.
PUBLIC waits for Root to read the context and exercise same-owner src signing.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
from unittest.mock import patch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('N', 'PUBLIC'))
    parser.add_argument('--item', choices=('AER244-01', 'AER244-02'))
    parser.add_argument('--admission', type=Path)
    parser.add_argument('--protocol', type=Path)
    parser.add_argument('--guard-receipt', type=Path)
    parser.add_argument('--current-profiles', type=Path)
    parser.add_argument('--N-measurement', type=Path)
    parser.add_argument('--prepare-saved-spec', action='store_true')
    parser.add_argument('--real-N-validation-clock', action='store_true')
    parser.add_argument('--N-producer-attempt', choices=('readback-parent-recovery',))
    parser.add_argument('--local-reference-authorization', type=Path)
    parser.add_argument('--structural-fixture-root', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.phase is None:
        print('DEFAULT STOP: no funds, formal PUBLIC, stage or recovery')
        return
    if args.phase == 'PUBLIC':
        assert sys.stdin.isatty(), 'PUBLIC fixture requires live stdin before any preparation'
    assert all(getattr(args, name) is not None for name in
               ('item', 'admission', 'protocol', 'guard_receipt', 'current_profiles', 'output'))
    assert sys.flags.dont_write_bytecode and not sys.flags.optimize
    workspace = Path.cwd().resolve()
    assert (workspace / 'src/quant_research').is_dir()
    assert Path(os.environ['PYTHONPATH']).resolve() == workspace / 'src'
    assert os.environ['PYTHONHASHSEED'] == '20261020'
    assert all(os.environ[key] == '1' for key in
               ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'))
    from quant_research.continuity.cell_spec import nas_output, pinned
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.stage_context import StageContext
    from quant_research.continuity.models import period_aer as model

    if args.phase == 'N':
        assert args.local_reference_authorization is not None, (
            'N fixture STOP: original src writes a tiny local reference; '
            'explicit storage-exception authorization is required before preparation')
        local_authority_ref = reference(args.local_reference_authorization)
        local_authority = json.loads(pinned(local_authority_ref).read_bytes())
        assert local_authority['schema'] == 'round13_two_saved_N_local_reference_authorization'
        assert local_authority['user_authorized'] is True
        assert set(local_authority['cases']) == {'AER244-01', 'AER244-02'}
        assert local_authority['local_files_max'] == 2
        assert local_authority['local_bytes_max_per_file'] == 2048
        assert local_authority['financial_replays_authorized'] is False

    output = nas_output(args.output)
    admission_ref = reference(args.admission)
    admission = json.loads(pinned(admission_ref).read_bytes())
    assert admission['schema'] == 'round13_full_stage_migration_AB_v1'
    assert admission['status'] == 'passed'
    assert admission['model_ref'] == reference(model.__file__)
    assert admission['pair_count'] >= 3 and admission['paired_median_B_over_A'] <= 1.05
    assert admission['all_fields_including_nonfinancial_exact'] is True
    assert admission['all_downstream_prewrite_barriers_passed'] is True
    assert admission['financial_replays'] == admission['formal_PUBLIC_calls'] == 0
    benchmark_path = pinned(admission.get('validation_benchmark_ref', admission['benchmark_ref']))
    if args.phase in ('N', 'PUBLIC'):
        assert args.structural_fixture_root is not None
        from round13_fixture_storage import fixture_output_root
        fixture_root = fixture_output_root(nas_output(args.structural_fixture_root))
        assert output.resolve().is_relative_to(fixture_root)
        fixture_root.mkdir(parents=True, exist_ok=False)
        # Historical A/B stays pinned and unchanged. Only fixture transport and
        # explicit output locations differ for this untimed correctness check.
        benchmark_path = Path(__file__).with_name('benchmark_round13_stages.py')
    loader = importlib.util.spec_from_file_location('_round13_pinned_saved_fixture', benchmark_path)
    harness = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(harness)
    protocol = harness.read(reference(args.protocol))
    case = next(row for row in protocol['cases'] if row['item'] == args.item)
    original_save = harness.save
    original_init = StageContext.__init__
    original_callable = StageContext.callable
    request_refs = {}
    source_ref = reference(model.__file__)
    branch_events = []

    def prepared_stage(ctx, request):
        """Exercise the saved-spec preparer against the same successful M."""
        if not args.prepare_saved_spec:
            return ctx, request
        if args.phase == 'N':
            n_request = request
            source_numeric_ref = case['N_ref']
        else:
            source_numeric_ref = request['N_ref']
            n_request = harness.read(harness.read(source_numeric_ref)['seven_table_original_refs'][0])
        money_ref = n_request['money_result_ref']
        money = harness.read(money_ref)
        numeric = harness.read(source_numeric_ref)
        assert numeric['money_result_ref'] == money_ref
        assert numeric['unique_account_count'] == 9 and numeric['physical_table_count'] == 63
        assert len(numeric['role_to_account']) == 12
        summary = harness.read(money['summary_ref'])
        comparison = harness.read(summary['comparison_spec_ref'])
        for role, account in comparison['accounts'].items():
            aid = numeric['role_to_account'][role]
            assert aid == account['account_id']
            harness.exact(numeric['unique_accounts'][aid]['identity'], account['identity'])
        context = harness.read(money['context_ref'])
        bootstrap_ref = context['bootstrap_ref']
        bootstrap = harness.read(bootstrap_ref)
        bootstrap_path = Path(bootstrap_ref['path'])
        assert bootstrap_path.name.endswith('-bootstrap.json')
        spec_path = bootstrap_path.with_name(bootstrap_path.name[:-len('-bootstrap.json')]+'.spec.json')
        original_spec_ref = reference(spec_path)
        original_spec = harness.read(original_spec_ref)
        assert original_spec['cells'][0]['stages'][0]['request_ref'] == bootstrap_ref
        root = output/'saved-spec-preparation'
        root.mkdir()
        proof = original_save(root/'reused-full-NI-metadata-proof.json', dict(
            author='/root', all_12_roles_full_typed_exact=True, distinct_NI=9,
            table_count=63, independent_reviewer=False, new_subagents=0,
            source_complete_N_ref=source_numeric_ref, source_all_fields_AB_ref=admission_ref,
            money_result_ref=money_ref, scope='Reuse already exact saved N/M metadata; no new funds'))
        handoff = original_save(root/'M-handoff.json', dict(money_result_ref=money_ref,
            full_typed_metadata_proof_ref=proof, money_archive_ref=n_request['money_archive_ref'],
            money_summary_ref=n_request['money_summary_ref'],
            Root_actual_M_read_token_ref=n_request['Root_actual_M_read_token_ref']))
        config = deepcopy(ctx.spec)
        config['dependencies']['native_utility'] = dict(module_ref=bootstrap['utility_ref'], function='point')
        preparation_ctx = StageContext(config, ctx.cell, ctx.stage)
        preparation_ctx.isolated_backend = ctx.isolated_backend
        preparation = dict(author='/root', actual_owner_PID=os.getpid(), phase=args.phase,
            funding_authorized=False, automatic_retry=False,
            guard_receipt_ref=reference(args.guard_receipt), M_owner_spec_ref=original_spec_ref,
            M_handoff_ref=handoff, performance_profile_ref=request['performance_profile_ref'],
            identity_ref=request['current_code_fact_ref'] if args.phase == 'N' else request['identity_ref'],
            output_root=str(root/'prepared'),
            template_request_ref=request_refs[args.phase+'-request.json'])
        if args.phase == 'N':
            preparation['stage_output_root'] = request['output_root']
        else:
            preparation.update(N_result_ref=request['N_ref'], N_archive_ref=request['N_archive_ref'],
                review_handoff_ref=reference(output/'fixture/cells'/args.item/'Root-review/handoff.json'),
                output_leaf=request['output_leaf'], material_leaf=request['material_leaf'], tag=request['tag'])
        prepared = model.prepare_saved_spec(preparation_ctx, preparation)
        assert prepared['financial_calls'] == prepared['PUBLIC_calls'] == 0
        frozen_spec = harness.read(prepared['spec_ref'])
        cell = frozen_spec['cells'][0]
        stage = cell['stages'][0]
        prepared_ctx = StageContext(frozen_spec, cell, stage)
        prepared_ctx.isolated_backend = ctx.isolated_backend
        prepared_request = harness.read(prepared['request_ref'])
        request_refs[args.phase+'-request.json'] = prepared['request_ref']
        branch_events.append(dict(branch='same_owner_prepare_saved_spec',
            preparation_result_ref=reference(root/'prepared/result.json'), spec_ref=prepared['spec_ref'],
            request_ref=prepared['request_ref']))
        return prepared_ctx, prepared_request

    def src_save(path, value):
        name = Path(path).name
        if name in ('N-fixture-acceptance.json', 'PUBLIC-fixture-acceptance.json'):
            value.update(entry_version=source_ref['sha256'], migration_result_ref=admission_ref)
            if name.startswith('N-') or 'reader_ref' in value:
                value['reader_ref'] = source_ref
        elif name in ('N-fixture-profile.json', 'PUBLIC-fixture-profile.json'):
            value.update(reader_ref=source_ref, entry_version=source_ref['sha256'])
        elif name == 'N-request.json':
            value.update(reader_ref=source_ref, Root_actual_single_research_PID=os.getpid())
        elif name == 'PUBLIC-request.json':
            value.update(helper_ref=source_ref, actual_owner_PID=os.getpid())
        result = original_save(path, value)
        if name in ('N-request.json', 'PUBLIC-request.json'):
            request_refs[name] = result
        return result

    def src_init(self, config, cell, stage):
        config = deepcopy(config)
        config.update(author='/root', new_subagents=0, max_workers=3,
                      automatic_retry=False, Backtesting_imported75='deferred')
        parameters = config['parameters']
        parameters.pop('saved_output_identity_ref', None)
        parameters.pop('saved_output_identity_refs', None)
        parameters.update(powershell_executable=shutil.which('pwsh') or shutil.which('powershell'),
                          owner_command_marker='tools/validate_round13_src_entry.py')
        dependencies = config['dependencies']
        dependencies['legacy_n'] = dict(module_ref=admission['legacy_n_ref'], function='main')
        dependencies['legacy_public'] = dict(module_ref=admission['legacy_public_ref'], function='main')
        original_init(self, config, cell, stage)

    def src_callable(self):
        function = original_callable(self)
        if self.stage['name'] not in ('N', 'PUBLIC'):
            return function

        def run(ctx, request):
            original_pointer = request.get('local_result_ref_path')
            ctx, request = prepared_stage(ctx, request)
            stage_function = original_callable(ctx) if ctx is not self else function
            if ctx.stage['name'] == 'N':
                # The original archive creates its leaf exclusively, not its
                # parents. Prepare only the independent fixture parents.
                produced = Path(request['output_root']).resolve()
                readback = (Path(ctx.parameters['readback_root']) /
                            produced.parent.parent.name / produced.parent.name / produced.name)
                assert readback.resolve().is_relative_to(fixture_root/'readback')
                assert not readback.exists()
                readback.parent.mkdir(parents=True, exist_ok=True)
                result = stage_function(ctx, request)
                if args.prepare_saved_spec:
                    # Keep the unchanged harness's tiny output pointer usable.
                    # The prepared request retains its genuine pointer path.
                    assert original_pointer != request['local_result_ref_path']
                    Path(original_pointer).write_bytes(Path(request['local_result_ref_path']).read_bytes())
                return result
            def root_input():
                # Bypass only the fixture's automatic signature generator.
                # The actual bind_public -> sign code and original guard run.
                context_path = (Path(ctx.parameters['working_root']) /
                                request['output_leaf'] /
                                'actual-context-before-Root-PUBLIC-signature.json')
                context_ref = reference(context_path)
                print(json.dumps(dict(STOP_FOR_Root_actual_src_context_read=True,
                    engineering_fixture=True, actual_owner_PID=os.getpid(),
                    context_ref=context_ref, PUBLIC_request_ref=request_refs['PUBLIC-request.json'],
                    required_next_key='Root_sign_request_ref')), flush=True)
                line = sys.__stdin__.readline()
                assert line, 'Root input absent; no automatic signature or retry'
                incoming = json.loads(line)
                assert set(incoming) == {'Root_sign_request_ref'}
                signature_request = harness.read(incoming['Root_sign_request_ref'])
                assert signature_request['PUBLIC_request_ref'] == request_refs['PUBLIC-request.json']
                assert signature_request['context_ref'] == context_ref
                assert signature_request['actual_owner_PID'] == os.getpid()
                branch_events.append(dict(branch='same_owner_src_sign', context_ref=context_ref,
                                          Root_sign_request_ref=incoming['Root_sign_request_ref']))
                return line
            with patch('builtins.input', root_input):
                return stage_function(ctx, request)
        return run

    with ExitStack() as stack:
        stack.enter_context(patch.object(harness, 'save', src_save))
        stack.enter_context(patch.object(StageContext, '__init__', src_init))
        stack.enter_context(patch.object(StageContext, 'callable', src_callable))
        if args.phase == 'N':
            measurement = harness.saved_n_arm(protocol, 'B', output, args.item,
                reference(args.guard_receipt), args.current_profiles,
                structural_root=fixture_root, real_producer_clocks=args.real_N_validation_clock,
                producer_attempt=args.N_producer_attempt)
        else:
            assert args.N_measurement is not None
            measurement = harness.saved_public_arm(protocol, 'B', output, args.item,
                reference(args.guard_receipt), args.current_profiles, reference(args.N_measurement),
                structural_root=fixture_root)
            measurement['closure_validation'] = harness.saved_closure_arm(
                'B', output, args.item, measurement, protocol,
                original_closure_ref=admission['legacy_closure_ref'], closure_io_workers=3,
                fixture_archive_root=measurement['fixture_archive_root'])
    result = dict(measurement, validation_schema='round13_actual_src_entry_validation_v1',
        admission_ref=admission_ref, validator_ref=reference(__file__),
        correctness_fixture_harness_ref=reference(benchmark_path),
        actual_src_entry_identity=True, historical_output_identity_override=False,
        actual_owner_PID=os.getpid(), signed_branch_events=branch_events,
        saved_spec_preparation_exercised=args.prepare_saved_spec,
        is_performance_AB=False, formal_PUBLIC_calls=0, financial_replays=0)
    assert reference(model.__file__) == source_ref
    result_ref = original_save(output/'result.json', result)
    print(json.dumps(result_ref), flush=True)


if __name__ == '__main__':
    main()
