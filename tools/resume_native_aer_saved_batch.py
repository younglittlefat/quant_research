"""Root supplies qualified read inputs to unchanged registered N, never M."""
import argparse
from copy import deepcopy
from pathlib import Path
import subprocess
import time
from types import SimpleNamespace
from unittest.mock import patch

from quant_research.adapters.storage import read_json, write_json, Snapshot
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import nas_output
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.batch_policy import authorized_batch
from quant_research.continuity.process_guard import wait_for_original_guard
from run_native_aer_batch import read
import read_native_aer_saved_n as saved_N


def main(path):
    from quant_research import runner
    from quant_research.adapters.central import CentralStore, read_evidence_operation
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.models import period_aer, period_aer_batch, period_aer_source
    from quant_research.continuity.provider_binding import require_binding
    q = read_json(path)
    assert q['author'] == '/root' and q['schema'] == 'Root_saved_M_batch_N_input_recovery_v1'
    assert q['max_workers'] == 3 and q['subagents'] == 0 and q['maximum_cells'] == 10
    assert q['qualified_Root_N_input_entry_ref'] == reference(saved_N.__file__)
    fixture = read(q['full_original_runner_fixture_ref'])
    assert fixture['status'] == 'passed_full_original_runner_N_PUBLIC_and_downstream'
    assert fixture['production_writes'] == fixture['new_production_closed'] == 0
    isolation = read(fixture['readonly_input_recovery_ref'])
    assert isolation['production_input_directory_creations'] == 0 and isolation['source_objects_have_no_write_methods']
    assert fixture['actual_runtime'] == runtime_identity()
    assert fixture['saved_N_core_ref'] == reference(period_aer.__file__)
    regression = read(q['saved_N_input_regression_ref'])
    assert regression['all_fields_exact'] and regression['candidate_ref'] == reference(saved_N.__file__)
    frozen = read(q['preparation_ref'])
    assert fixture['original_runner_all_cells_terminal'] is True
    private = read(fixture['preparation_ref'])
    private_cells = {row['item']:row for row in private['cells']}
    cells = {row['item']:row for row in frozen['cells']}
    completed = set(fixture['completed_items'])
    blocked = set(fixture['blocked_items'])
    assert not completed.intersection(blocked) and completed.union(blocked) == set(cells)
    assert fixture['private_closed'] == len(completed)
    assert fixture['private_blocked'] == len(blocked)
    assert set(private_cells) == set(cells) and len(cells) <= 10
    assert private['cohort'] == frozen['cohort']
    for item, cell in cells.items():
        assert private_cells[item]['native'] == cell['native']
        assert private_cells[item]['true_Base'] == cell['true_Base']
    selected = set(q['selected_items'])
    retained_stops = q['retained_production_STOP_refs']
    assert selected and selected <= completed
    assert set(retained_stops) == set(cells).difference(selected)
    for item, stop_ref in retained_stops.items():
        stop = read(stop_ref)
        assert stop['item'] == item and stop['delivery_comparison_id'] == cells[item]['comparison_id']
        assert stop['automatic_retry'] is False and stop['status'] == 'STOP'
    out = nas_output(q['output_root'])
    assert '\\tests\\' not in str(out).lower() and not out.exists()
    out.mkdir(parents=True)
    (out/'executed-Root-N-owner.py').write_bytes(Path(__file__).read_bytes())
    write_json(out/'input-ref.json', reference(path))
    config = deepcopy(read(q['context_template_ref']))
    config['purpose'] = 'research'
    config['parameters'].update(account_cache=q['account_cache'], numeric_function_bounds=[20,114], account_tables=q['account_tables'])
    config['dependencies']['selector'] = dict(module_ref=q['selector_ref'], function='prepare')
    config['dependencies']['numeric'] = dict(module_ref=q['numeric_ref'], function='numeric')
    stage = config['cells'][0]['stages'][0]
    stage.update(module_ref=reference(period_aer_batch.__file__), request_ref=reference(path),
        function_ref=dict(module=period_aer_batch.__name__, function='compute_batch', stage_version=period_aer_batch.STAGE_VERSION))
    write_json(out/'context-spec.json', config)
    ctx = StageContext(config, config['cells'][0], stage)
    old_module = StageContext.module
    def guarded_module(context, name):
        module = old_module(context, name)
        if name == 'guard':
            return SimpleNamespace(configure_inspected_receipt=module.configure_inspected_receipt,
                no_financial_process=lambda:wait_for_original_guard(module, out/'external-guard-STOPs'),
                UnexpectedPythonProcessError=module.UnexpectedPythonProcessError)
        return module
    def forbidden(*args, **kwargs):
        raise AssertionError('Saved N recovery cannot run M or execute an account')
    began, records, failures = time.perf_counter(), [], []
    with patch.object(StageContext, 'module', guarded_module), patch.object(runner, 'execute_account', forbidden), \
         patch.object(runner, 'run_campaign', forbidden), authorized_batch(q['policy_ref'], q['compute_observation_root'],
            defer_M_deliveries=True, lane='adaptive_etf_rotation'), ctx.import_paths(stage.get('python_paths',())), read_evidence_operation():
        guard = ctx.module('guard')
        guard.configure_inspected_receipt(q['guard_receipt_ref'])
        check_guard = lambda:wait_for_original_guard(guard, out/'external-guard-STOPs')
        check_guard()
        ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=Path.cwd(), store=CentralStore())
        utility = ctx.module('utility')
        status, body, cp = utility.point(ledger)
        assert status['state']['active_version'] == q['expected_Source'] == frozen['checkpoint']['Source_version']
        version = status['state']['versions'][q['expected_Source']]
        assert version['runtime'] == frozen['runtime'] == runtime_identity() and version['environment'] == environment_identity()
        assert body['provider_execution_ref'] == frozen['binding_ref']
        assert ledger._preflight(status['state'])['status'] == 'passed'
        require_binding(body, ledger.mandate(status['state']), Path.cwd(), dispatch=True)
        for row in read(q['financial_source_check_ref'])['files']:
            assert reference(row['path'])['sha256'] == row['baseline_sha256']
        pure, numeric = read(frozen['Pure_ref']), period_aer._original_numeric(ctx)
        for cell in frozen['cells']:
            item = cell['item']
            folder = out/item
            folder.mkdir()
            if item in retained_stops:
                failures.append(dict(item=item, failure_ref=retained_stops[item]))
                write_json(out/'progress.json', dict(records=records, failures=failures, formal_PUBLIC=0,
                    closed_cells=0, wall_seconds=time.perf_counter()-began))
                continue
            try:
                check_guard()
                result_path = Path(q['saved_M_output_root'])/item/'campaign/adaptive_etf_rotation/items'/item/'result.json'
                result = read_json(result_path)
                assert result['status'] == 'completed' and result['delivery_comparison_id'] == cell['comparison_id']
                with Snapshot.reuse_scope():
                    status, body, _ = utility.point(ledger)
                    assert body['provider_execution_ref'] == frozen['binding_ref']
                    session.require_session(ledger, status['state'], batch=True)
                    prepared = period_aer_source.prepare_cell(ctx, ledger, status, body, pure, item, q['selector_ref'])
                    assert prepared['native'] == cell['native'] and prepared['base'] == cell['true_Base']
                    records.append(saved_N.read_saved_one(ctx, q, ledger=ledger, frozen=frozen, cell=cell,
                        prepared=prepared, folder=folder, result_path=result_path, check_guard=check_guard, numeric=numeric))
            except Exception as error:
                import traceback
                stop = folder/'STOP.json'
                write_json(stop, dict(item=item, delivery_comparison_id=cell['comparison_id'], stage='saved_N_input_recovery',
                    error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc(),
                    automatic_retry=False, completed_accounts_preserved=True))
                failures.append(dict(item=item, failure_ref=reference(stop)))
            write_json(out/'progress.json', dict(records=records, failures=failures, formal_PUBLIC=0,
                closed_cells=0, wall_seconds=time.perf_counter()-began))
        write_json(out/'result.json', dict(schema='native_AER_batch_M_N_v1', status='awaiting_Root_review',
            records=records, failures=failures, preparation_ref=q['preparation_ref'], formal_PUBLIC=0,
            closed_cells=0, wall_seconds=time.perf_counter()-began, original_M_replayed=False))
    subprocess.run(['pwsh', '-NoProfile', '-File', str(Path(__file__).with_name('read_native_batch_review_packet.ps1')),
        '-BatchRoot', str(out), '-Output', str(out/'Root-reading-packet.json')], check=True)
    print(str(out/'Root-reading-packet.json'), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    main(parser.parse_args().input)
