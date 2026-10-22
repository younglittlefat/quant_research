"""Read-only saved AER243-01 compatibility proof; all outputs live on NAS.

The engineering technical receipt exercises the new branch only. It is never
registered in production and is explicitly distinct from the real continuation.
"""
import argparse
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', required=True, type=Path)
    parser.add_argument('--arm', choices=('A', 'B'), required=True)
    args = parser.parse_args()
    from quant_research.adapters.central import read_evidence_operation
    from quant_research.adapters.storage import read_json, write_json
    from quant_research.continuity import campaign_zero_account_repair as candidate
    from quant_research.continuity.contracts import verify_ref
    from quant_research.continuity.provider_binding import reference
    from quant_research.core.experiment import canonical_hash, EvidenceError
    from quant_research.core.nas_paths import resolved_nas_unc

    protocol = read_json(args.protocol)
    assert protocol['production_state_read_only'] is True
    root = Path(protocol['output_root'])/'regression'/args.arm
    assert resolved_nas_unc(root) is not None and not root.exists()
    root.mkdir(parents=True)
    def read(ref):
        return read_json(verify_ref(ref, Path.cwd()))
    def save(name, value):
        path = root/name
        assert not path.exists()
        write_json(path, value)
        return reference(path)
    module = candidate
    if args.arm == 'A':
        baseline = verify_ref(protocol['baseline_ref'], Path.cwd())
        definition = importlib.util.spec_from_file_location(
            'quant_research.continuity._round13_saved_zero_account_baseline', baseline)
        module = importlib.util.module_from_spec(definition)
        definition.loader.exec_module(module)
    receipt = read(protocol['correction_ref'])
    row = read(receipt['original_successor_row_ref'])
    body = read(protocol['snapshot_ref'])['record']
    spec = read(receipt['registered_full_spec_ref'])
    matching = deepcopy(spec)
    matching['plan_ref'] = deepcopy(row['new_plan_ref'])
    inputs = dict(row=row, body=body, new_spec=matching)
    input_hash = canonical_hash(inputs)
    tick, cpu = time.perf_counter(), time.process_time()
    with read_evidence_operation():
        result = module.validate_zero_account_successor(row, body, Path.cwd(), new_spec=matching)
    seconds, cpu_seconds = time.perf_counter()-tick, time.process_time()-cpu
    assert canonical_hash(inputs) == input_hash
    payload = dict(result=result, inputs=inputs)
    payload_ref = save('all-fields-payload.json', payload)
    expected = (row['old_comparison_id'], row['new_comparison_id'], row['zero_account_proof_ref'])
    assert result == expected
    checks = []
    def rejects(label, function):
        try:
            function()
        except (EvidenceError, AssertionError, KeyError, ValueError) as error:
            checks.append(dict(name=label, status='STOP_preserved', error=str(error)))
        else:
            raise AssertionError('expected STOP: '+label)
    rejects('mismatch_without_registered_correction', lambda:
            module.validate_zero_account_successor(row, body, Path.cwd(), new_spec=spec))
    rejects('generic_same_SHA_different_path', lambda:
            module._same_ref(spec['plan_ref'], row['new_plan_ref'], Path.cwd()))
    if args.arm == 'B':
        # This chain is an isolated engineering object, not a Source revision.
        qa_ref = save('fixture-QA.json', dict(engineering_fixture=True, status='passed',
            all_38_financial_sources_exact=True,
            logical_reference_correction_refs=[protocol['correction_ref']],
            changed_runtime_files=['continuity/campaign_zero_account_repair.py']))
        request_ref = save('fixture-request.json', dict(engineering_fixture=True, QA_ref=qa_ref))
        gate_ref = save('fixture-gate.json', dict(engineering_fixture=True, request_ref=request_ref))
        rep_ref = save('fixture-representative.json', dict(engineering_fixture=True,
            bindings=dict(gate_ref=gate_ref)))
        tech_ref = save('fixture-technical-result.json', dict(engineering_fixture=True,
            status='passed_original_AER_same_mandate_cached_runtime_only',
            same_run_id=body['run_id'],
            before_checkpoint=dict(Source_version=protocol.get('expected_Source_before', 187)),
            after_checkpoint=dict(Source_version=protocol.get('expected_Source_after', 188)),
            changed_mandate_fields=[],
            all_seven_original_tables_exact=True, financial_replays=0,
            new_M_N_PUBLIC=0, representative_ref=rep_ref))
        amended = deepcopy(body)
        amended.setdefault('logical_reference_corrections', []).append(dict(schema=candidate.PLAN_CORRECTION_LINK_SCHEMA,
            correction_ref=protocol['correction_ref'], technical_result_ref=tech_ref))
        amended_hash = canonical_hash(amended)
        with read_evidence_operation():
            corrected = candidate.validate_zero_account_successor(row, amended, Path.cwd(), new_spec=spec)
        assert corrected == expected and canonical_hash(amended) == amended_hash
        checks.append(dict(name='only_authorized_saved_relation', status='passed_same_full_return',
                           engineering_chain_only=True, production_registration=False))
        for label, key, value in (
                ('other_item', 'item_id', 'AER243-02'),
                ('changed_NI', 'accounts', {**spec['accounts'], 'tampered': {}}),
                ('changed_nonfinancial_field', 'name', 'altered')):
            changed = deepcopy(spec)
            changed[key] = value
            rejects(label, lambda changed=changed:
                candidate.validate_zero_account_successor(row, amended, Path.cwd(), new_spec=changed))
        changed_body = deepcopy(amended)
        changed_body['logical_reference_corrections'][-1]['correction_ref']['sha256'] = '0'*64
        rejects('unapproved_correction_receipt', lambda:
            candidate.validate_zero_account_successor(row, changed_body, Path.cwd(), new_spec=spec))
    report = dict(status='passed', arm=args.arm, wall_seconds=seconds, cpu_seconds=cpu_seconds,
        input_sha256=input_hash, full_payload_ref=payload_ref, full_payload_sha256=canonical_hash(payload),
        checks=checks, source_ref=reference(module.__file__), protocol_ref=reference(args.protocol),
        financial_replays=0, formal_PUBLIC_calls=0, production_state_writes=0,
        engineering_technical_chain_registered=False)
    save('result.json', report)
    print(json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
