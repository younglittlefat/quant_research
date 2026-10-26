"""Prepare the fixed ordinary AER cohort queue; all stage logic lives in src."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import time

from quant_research.adapters.central import read_evidence_operation
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned, nas_output
from quant_research.continuity.stage_context import StageContext
from run_native_aer_batch import removed_process_guard_scope


def main(path):
    config = read_json(path)
    root = nas_output(config['output_root'])
    root.mkdir(parents=True, exist_ok=True)
    queue = read_json(pinned(config['queue_ref']))
    template = read_json(pinned(config['source_spec_ref']))
    base_request = read_json(pinned(template['cells'][0]['stages'][0]['request_ref']))
    groups = read_json(pinned(base_request['Base_catalog_ref']))['cohorts']
    rows, started = [], time.perf_counter()
    for cohort in config['cohorts']:
        assert cohort in ('continuous', 'cash_start_2020')
        for index in range(0, len(queue['cells']), 10):
            tag = cohort+'-'+str(index//10+1).zfill(2)
            folder = root/tag
            result_path = folder/'values/result.json'
            retained = config.get('retained_source_batches', {}).get(tag)
            if retained is not None:
                result = read_json(pinned(retained))
                old_request = read_json(pinned(result['request_ref']))
                assert result['items'] == [row['item'] for row in queue['cells'][index:index+10]]
                assert result['cohort'] == cohort and result['window'] == groups[cohort]['window']
                assert result['financial_calls'] == result['production_writes'] == 0
                for key in ('catalog_ref', 'original_mandate_ref', 'source_protocol_ref', 'Base_catalog_ref'):
                    assert old_request[key] == base_request[key]
                for provider in result['providers'].values():
                    if provider['status'] == 'prepared':
                        for key in ('target_ref', 'receipt_ref', 'details_ref', 'warnings_ref'):
                            pinned(provider[key])
                rows.append(dict(tag=tag, result_ref=retained, reused_completed_Source=True))
                continue
            if result_path.exists():
                result = read_json(result_path)
                assert result['financial_calls'] == result['production_writes'] == 0
                rows.append(dict(tag=tag, result_ref=reference(result_path), reused_completed_Source=True))
                continue
            folder.mkdir(exist_ok=True)
            request = deepcopy(base_request)
            request.update(cohort=cohort, window=groups[cohort]['window'],
                items=[row['item'] for row in queue['cells'][index:index+10]], output_root=str(folder/'values'))
            write_json(folder/'request.json', request)
            spec = deepcopy(template)
            cell = spec['cells'][0]
            cell['cell_id'] = tag
            cell['stages'][0]['request_ref'] = reference(folder/'request.json')
            cell['stages'][0]['module_ref'] = reference(Path.cwd()/'src/quant_research/continuity/models/period_aer_targets.py')
            write_json(folder/'spec.json', spec)
            context = StageContext(spec, cell, cell['stages'][0])
            with read_evidence_operation():
                result = context.callable()(context, request)
            rows.append(dict(tag=tag, result_ref=reference(result_path), reused_completed_Source=False))
            write_json(root/'progress.json', dict(source_batches=rows, financial_calls=0,
                SOURCE_admitted=False, wall_seconds=time.perf_counter()-started))
            print(json.dumps(dict(completed_Source_batches=len(rows), tag=tag, counts=result['counts'])), flush=True)
    write_json(root/'result.json', dict(source_batches=rows, financial_calls=0,
        SOURCE_admitted=False, wall_seconds=time.perf_counter()-started))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    selected = parser.parse_args().input
    with removed_process_guard_scope(read_json(selected)['external_process_policy_ref']):
        main(selected)
