"""Version the monthly/financial plan with evidenced completed-capture retries."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import argparse
import shutil
import time

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
import trend_history_index_financial_capture as capture

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'


def main(out):
    require(not out.exists(), 'followup plan version already exists')
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    require(state['lease'] is None, 'followup plan requires completed prior capture')
    trial_id = 'TREND-HISTORY-RECENT-SOURCES-41'
    trial = state['trials'][trial_id]
    require(trial['status'] == 'completed' and not trial.get('reflection', {}).get('pending'), 'source41 not completed and reflected')
    pointer_ref = ref(OUT / 'recent-sources-latest.json')
    pointer = read_json(verify_ref(pointer_ref, ROOT))
    source_root = Path(pointer['root'])
    require(source_root.parent.name == trial_id, 'completed source pointer names another trial')
    leaves_ref, receipts_ref = ref(source_root / 'leaf-coverage.json'), ref(source_root / 'receipts.json')
    leaves, receipts = read_json(verify_ref(leaves_ref, ROOT)), read_json(verify_ref(receipts_ref, ROOT))
    require(not read_json(source_root / 'pending-requests.json'), 'source41 has unplanned pending requests')
    previous_ref = ref(PREP / 'index-financial-source-plan-v1/plan.json')
    previous = read_json(verify_ref(previous_ref, ROOT))
    broad_ref = ref(source_root / 'request-plan.json')
    broad = read_json(verify_ref(broad_ref, ROOT))
    started = time.perf_counter()
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    shutil.copyfile(capture.__file__, out / Path(capture.__file__).name)
    plan = deepcopy(previous)
    weights_ref = ref(PREP / 'extended-margin-targets-v2/query-001.parquet')
    weights = pd.read_parquet(verify_ref(weights_ref, ROOT))
    requests = plan['requests']
    for request in requests:
        if request['endpoint'] == 'index_weight':
            members = weights.loc[weights.index_code.eq(request['params']['index_code']), 'con_code'].astype(str)
            has_hk = members.str.fullmatch(r'\d{4,5}\.HK').any()
            request['constituent_pattern'] = r'(?:\d{6}\.(?:SH|SZ|BJ)|\d{4,5}\.HK)' if has_hk else r'\d{6}\.(SH|SZ|BJ)'
    retries, excluded = [], []
    for leaf in leaves:
        if leaf['coverage'] in {'complete_pagination', 'complete_uncapped_query'}:
            continue
        if leaf['coverage'] != 'unresolved_error' or leaf.get('error_type') not in {'URLError', 'TimeoutError', 'ConnectionResetError', 'ConnectionAbortedError'}:
            excluded.append(leaf)
            continue
        original = next(r for r in broad['requests'] if r['query_id'] == leaf['query_id'])
        request = deepcopy(original)
        # Restart a failed paginated query from its registered first offset;
        # never call a tail page a complete new query.
        request.update(query_id=f'RETRY{len(retries) + 1:03d}', parent=None, attempt=1,
            prior_trial_id=trial_id, prior_query_id=leaf['query_id'], prior_leaf_number=leaf['number'])
        request['retry_boundary'] = 'One additional bounded capture, at most two attempts; prior failed receipts retained. Paginated requests restart their original query and retain prior pages separately.'
        retries.append(request)
        plan['fields'][request['endpoint']] = broad['fields'][request['endpoint']]
    require(len(retries) <= 10, 'transient retry scope exceeds this bounded followup')
    requests.extend(retries)
    starts = [r['params'].get('start_date', r.get('expected_period', '20260630')) for r in requests]
    first = min(starts)
    plan.update(code_ref=ref(out / Path(capture.__file__).name), preparation_code_ref=ref(out / Path(__file__).name),
        window=dict(start=f'{first[:4]}-{first[4:6]}-{first[6:]}', end='2026-09-08'),
        capture_engine_ref=ref(capture.engine.__file__), requests=requests, request_counts=dict(Counter(r['endpoint'] for r in requests)),
        source_refs=[*previous['source_refs'], previous_ref, pointer_ref, leaves_ref, receipts_ref, broad_ref, ref(out / Path(__file__).name)],
        previous_plan_ref=previous_ref, transient_retry_requests=retries, excluded_unresolved_leaves=excluded,
        preparation_seconds=previous['preparation_seconds'] + time.perf_counter() - started,
        preparation_data_calls=previous['preparation_data_calls'],
        preparation_counting='Retain the original five documentation operations; this version reads only existing source/central evidence and incurs no new market query. Raw retry/provider requests are charged on execution.',
        boundary=previous['boundary'] + ' Version2 admits the observed Hong Kong code types for the two original Hong Kong indices. Only explicitly classified transient failures from completed source41 receive one bounded new query. Permission failures and other unresolved evidence remain excluded and visible.')
    write_json(out / 'plan.json', plan)
    print(dict(plan_ref=ref(out / 'plan.json'), requests=len(requests), transient_retries=len(retries), excluded_unresolved=len(excluded)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))
