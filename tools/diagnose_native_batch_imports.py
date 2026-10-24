"""Read-only diagnosis of a retained batch preparation's Python identities."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.cell_spec import pinned, nas_output


def main(spec_path, output):
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.process_guard import wait_for_original_guard
    from quant_research.continuity.batch_policy import authorized_batch
    spec = read_json(spec_path)
    ctx = StageContext(spec, spec['cells'][0], spec['cells'][0]['stages'][0])
    q = read_json(pinned(ctx.stage['request_ref']))
    out = nas_output(output)
    assert not out.exists()
    out.mkdir(parents=True)
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    wait_for_original_guard(guard, out/'external-guard-STOPs')
    u = ctx.module('utility')
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ctx.workspace, store=CentralStore())
    state, body, before = u.point(ledger)
    contract = read_json(pinned(q['contract_ref']))
    original = read_json(pinned(contract['request_refs'][0]['request_ref']))
    from quant_research.lanes.aer_actual import ActualDailyETF
    provider = u.native_provider(ledger.mandate(state['state'])['benchmarks']['deployed'], contract['scope_ref'], ctx.ref('selector'))
    with authorized_batch(q['policy_ref'], out/'flow', defer_M_deliveries=True, lane='adaptive_etf_rotation'), \
         patch.object(runner, 'execute_account', side_effect=AssertionError('read-only diagnosis')), \
         patch.object(runner, 'run_campaign', side_effect=AssertionError('read-only diagnosis')):
        prepared = prepare(provider, original, ctx.workspace, role='deployed')
    audit = prepared['adapter'].audit.__func__
    from quant_research.lanes.aer_actual import ActualDailyETF as AfterClass
    def identity(f):
        return dict(module=f.__module__, filename=f.__code__.co_filename,
                    source_sha256=file_hash(f.__code__.co_filename), name=f.__qualname__)
    result = dict(status='read_only_import_identity_diagnosis',
        before_import=identity(ActualDailyETF.audit), after_import=identity(AfterClass.audit),
        adapter=identity(audit), adapter_is_before=audit is ActualDailyETF.audit,
        adapter_is_after=audit is AfterClass.audit, before_is_after=ActualDailyETF is AfterClass,
        financial_calls=0, production_writes=0, original_spec_ref=reference(spec_path))
    after_state, after_body, after_cp = u.point(ledger)
    assert after_state == state and after_body == body and after_cp == before
    write_json(out/'result.json', result)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--spec', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    main(args.spec, args.output)
