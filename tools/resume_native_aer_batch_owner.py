"""One Root owner for diagnosed original M recovery and qualified saved N."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import traceback

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import nas_output
from run_native_aer_batch import read
import resume_native_aer_original_m as original_M
import resume_native_aer_saved_batch as saved_batch_N


def main(path):
    q = read_json(path)
    assert q['schema'] == 'Root_qualified_M_saved_N_batch_owner_v1'
    assert q['author'] == '/root' and q['subagents'] == 0 and q['max_workers'] == 3
    proof = read(q['full_original_runner_fixture_ref'])
    assert proof['status'] == 'passed_full_original_runner_N_PUBLIC_and_downstream'
    assert proof['original_runner_all_cells_terminal'] and proof['failed_cells_are_not_closed']
    assert proof['production_writes'] == proof['new_production_closed'] == 0
    assert q['original_M_entry_ref'] == reference(original_M.__file__)
    assert q['saved_N_owner_entry_ref'] == reference(saved_batch_N.__file__)
    root = nas_output(q['output_root'])
    assert '\\tests\\' not in str(root).lower() and not root.exists()
    root.mkdir(parents=True)
    (root/'executed-Root-owner.py').write_bytes(Path(__file__).read_bytes())
    write_json(root/'input-ref.json', reference(path))
    began, recoveries = time.perf_counter(), []
    def progress(stage, item=None):
        value = dict(stage=stage, item=item, recoveries=recoveries,
            observed_at=datetime.now(timezone.utc).isoformat(),
            formal_PUBLIC=0, new_closed=0, wall_seconds=time.perf_counter()-began)
        write_json(root/'progress.json', value)
        print(json.dumps(value, ensure_ascii=False), flush=True)
    for request_ref in q['original_M_recovery_request_refs']:
        request = read(request_ref)
        assert request['full_original_runner_fixture_ref'] == q['full_original_runner_fixture_ref']
        assert request['item'] in proof['completed_items']
        progress('original_M_recovery_running', request['item'])
        try:
            original_M.main(Path(request_ref['path']))
            result_ref = reference(Path(request['output_root'])/'result.json')
            assert read(result_ref)['status'] == 'passed_retained_original_M_recovery'
            recoveries.append(dict(item=request['item'], status='completed', result_ref=result_ref))
        except Exception as error:
            stop = root/(request['item']+'-original-M-STOP.json')
            write_json(stop, dict(status='STOP', item=request['item'], automatic_retry=False,
                delivery_comparison_id=request['comparison_id'], request_ref=request_ref,
                error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc(),
                completed_accounts_preserved=True, stage='original_M_recovery'))
            recoveries.append(dict(item=request['item'], status='STOP', failure_ref=reference(stop)))
        progress('original_M_recovery_terminal', request['item'])
    n = deepcopy(read(q['N_request_template_ref']))
    assert n['full_original_runner_fixture_ref'] == q['full_original_runner_fixture_ref']
    frozen = read(n['preparation_ref'])
    failed_M = {row['item']:row['failure_ref'] for row in recoveries if row['status'] == 'STOP'}
    selected, stops = [], deepcopy(n['retained_production_STOP_refs'])
    for cell in frozen['cells']:
        item = cell['item']
        if item in stops:
            continue
        assert item in proof['completed_items']
        if item in failed_M:
            stops[item] = failed_M[item]
        else:
            saved = Path(n['saved_M_output_root'])/item/'campaign/adaptive_etf_rotation/items'/item/'result.json'
            result = read_json(saved)
            assert result['status'] == 'completed' and result['delivery_comparison_id'] == cell['comparison_id']
            selected.append(item)
    assert selected, 'No qualified original M: retain all STOPs without entering N'
    n.update(selected_items=selected, retained_production_STOP_refs=stops)
    write_json(root/'N-request.json', n)
    progress('saved_N_running')
    saved_batch_N.main(root/'N-request.json')
    write_json(root/'awaiting-Root-review.json', dict(status='awaiting_Root_review',
        M_N_result_ref=reference(Path(n['output_root'])/'result.json'), recoveries=recoveries,
        Root_reading_packet_ref=reference(Path(n['output_root'])/'Root-reading-packet.json'),
        financial_replays=0, formal_PUBLIC=0, new_closed=0,
        wall_seconds=time.perf_counter()-began))
    progress('awaiting_Root_review')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    main(parser.parse_args().input)
