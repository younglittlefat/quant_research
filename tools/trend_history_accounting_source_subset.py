"""Freeze completed financial pages for formula preparation during source capture."""
from pathlib import Path
import argparse
import shutil
import time

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'


def main(capture, out):
    require(not out.exists(), 'financial source subset already frozen')
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    trial = state['trials'][capture.parent.name]
    require(trial['status'] == 'running' and state['lease']['token'] == capture.name,
        'source subset does not belong to the active capture')
    plan = read_json(verify_ref(trial['network_requests_ref'], ROOT))
    require(read_json(capture / 'request-plan.json') == plan, 'running source plan differs')
    requested = {(endpoint, period) for endpoint in ['balancesheet_vip', 'income_vip'] for period in ['20260331', '20260630']}
    leaves = [r for r in read_json(capture / 'leaf-coverage.json') if (r['endpoint'], r['params'].get('period')) in requested]
    require(len(leaves) == 4 and {(r['endpoint'], r['params']['period']) for r in leaves} == requested and
        all(r['coverage'] == 'complete_pagination' for r in leaves), 'four complete financial pagination leaves required')
    receipts = {r['number']: r for r in read_json(capture / 'receipts.json')}
    numbers = sorted({number for r in leaves for number in r['completed_page_numbers']})
    out.mkdir(parents=True)
    started = time.perf_counter()
    shutil.copyfile(__file__, out / Path(__file__).name)
    copies, subset, relocation = [], [], {}
    for number in numbers:
        original = receipts[number]
        require(original['status'] in ['page_progress', 'empty_continuation'], 'failed page cannot enter completed subset')
        source = verify_ref(original['data_ref'], ROOT)
        target = out / 'raw' / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        copied = ref(target)
        require(copied['sha256'] == original['data_ref']['sha256'], 'financial source-copy bytes differ')
        relocation[number] = copied
        copies.append(dict(number=number, original_ref=original['data_ref'], copied_ref=copied))
        subset.append(dict(original, original_data_ref=original['data_ref'], data_ref=copied))
    updated_leaves = [dict(r, original_data_ref=r['data_ref'], data_ref=relocation[r['number']]) for r in leaves]
    write_json(out / 'receipts.json', subset)
    write_json(out / 'leaf-coverage.json', updated_leaves)
    write_json(out / 'summary.json', dict(status='raw_source_subset_frozen_not_admitted',
        parent_trial_id=trial['trial_id'], parent_lease_token=capture.name, parent_plan_ref=trial['network_requests_ref'],
        completed_subset=[dict(endpoint=e, period=p) for e, p in sorted(requested)],
        accounting_snapshot_ref=plan['accounting_snapshot_ref'], copy_provenance=copies,
        code_refs=[ref(out / Path(__file__).name)], candidate_returns_computed=0,
        provider_calls=0, source_queries=0, seconds=time.perf_counter() - started,
        boundary='Only the four completed financial pagination requests are copied and hashed for source-to-formula preparation. Source41 remains running and its other requests are not declared complete. Provider requests remain charged only by their original trial; copying grants no source or account admission.'))
    bundle = ledger.store.freeze_tree(out)
    print(dict(status='completed_financial_subset_frozen', pages=len(numbers), bundle=bundle), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--capture-root', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    main(Path(args.capture_root), Path(args.out))
