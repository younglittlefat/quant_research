"""Add proven variable-table source gaps to the frozen recent acquisition plan."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import argparse
import json

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_recent_source_plan import ROOT, PREP, interval_job

FIELDS = {
    'pledge_detail': 'ts_code,ann_date,holder_name,pledge_amount,start_date,end_date,is_release,release_date,pledgor,holding_amount,pledged_amount,p_total_ratio,h_total_ratio,is_buyback',
    'cyq_perf': 'ts_code,trade_date,his_low,his_high,cost_5pct,cost_15pct,cost_50pct,cost_85pct,cost_95pct,weight_avg,winner_rate',
    'stk_managers': 'ts_code,ann_date,name,gender,lev,title,edu,national,birthday,begin_date,end_date',
    'stk_rewards': 'ts_code,ann_date,end_date,name,title,reward,hold_vol',
}


def supplement(prior, universe):
    body = deepcopy(prior)
    requests = body['requests']
    for code in universe['codes']:
        start = '20180101' if code in universe['outside_original']['cyq'] else '20251202'
        requests.append(interval_job('cyq_perf', start, '20260908', 6000, ts_code=code))
    request = interval_job('pledge_detail', '20260808', '20260908', 1000)
    request['date_field'] = 'ann_date'
    requests.append(request)
    # Original pledge backfill queried each stock's entire history. SOURCE_START
    # bounded its constituent union, not the announcement interval.
    for code in universe['outside_original']['pledge']:
        requests.append(dict(endpoint='pledge_detail', mode='pages', page_limit=1000, max_pages=40,
            params=dict(ts_code=code, limit=1000, offset=0), source_scope='full_history_for_new_constituent'))
    requests.append(dict(endpoint='stk_managers', mode='pages', page_limit=2000, max_pages=100,
        params=dict(start_date='20260813', end_date='20260908', limit=2000, offset=0), date_field='ann_date'))
    # Rewards has no announcement-range parameter. Full history retains late
    # prior-period filings as well as Q2 holdings; original PIT filters apply later.
    for offset in range(0, len(universe['codes']), 25):
        requests.append(dict(endpoint='stk_rewards', mode='pages', page_limit=2000, max_pages=100,
            params=dict(ts_code=','.join(universe['codes'][offset:offset + 25]), limit=2000, offset=0),
            source_scope='full_reporting_history_for_selected_constituents'))
    for number, request in enumerate(requests, 1):
        request.update(query_id=f'Q{number:04d}', attempt=1, parent=None)
    body['fields'].update(FIELDS)
    body.update(max_provider_calls=4000, max_seconds=14400,
        already_incurred_preparation_data_calls=77,
        preparation_charges=dict(documentation_operations=55, read_only_accounting_profiles=8,
            read_only_financial_snapshot_and_curve_profile=8, read_only_supplemental_metadata=6),
        request_counts=dict(Counter(r['endpoint'] for r in requests)),
        supplemental_scope=dict(constituents=len(universe['codes']),
            new_cyq_constituents=len(universe['outside_original']['cyq']),
            new_pledge_constituents=len(universe['outside_original']['pledge']),
            constituent_mapping='Conservative recent frozen-weight union; original per-formation mappings still determine actual consumption.'),
        resource_rationale='Initial requests plus empty continuation proof for all paged queries, mapped monthly holding requests, capped interval splits and one retry per failed leaf.4000 is a hard bound, not a promise of source completion.14400 seconds allows the existing1.05-second spacing plus network latency; unattempted work remains explicit.',
        window=dict(start='2018-01-01', end='2026-09-08',
            note='CYQ new-constituent warmup starts2018; pledge/rewards full history follows the original loaders. No NAV is computed.'))
    body['boundaries'].extend([
        'An original maximum date is only a horizon bound. Actual returned rows, source health and per-formation completeness require separate qualification.',
        'The old pledge/current-manager release and departure revisions remain current revisions; preserved old target prefixes cannot be replaced by revised historical values.',
        'Rewards reporting end_date and announcement ann_date have distinct meanings. A missing compensation value in a valid holding report is not imputed to zero.',
        'The original source-union files remain immutable; this request union is an explicit evidence extension, not an altered original approval.'])
    return body


def main(out):
    require(not out.exists(), 'source plan already exists')
    prior_ref = ref(PREP / 'recent-source-request-plan-v2.json')
    prior = read_json(verify_ref(prior_ref, ROOT))
    verify_ref(prior['code_ref'], ROOT)
    universe_ref = ref(PREP / 'supplemental-feature-request-universe-v1.json')
    universe = read_json(verify_ref(universe_ref, ROOT))
    weights = pd.read_parquet(verify_ref(universe['weight_ref'], ROOT))
    dates = weights.trade_date.astype(str).str.replace('-', '', regex=False).str[:8]
    selected = weights.loc[dates.between('20250801', '20260831'), 'con_code'].astype(str)
    actual = sorted(set(selected[selected.str.fullmatch(r'\d{6}\.(SH|SZ|BJ)')]))
    require(actual == universe['codes'], 'source request universe changed')
    for name, reference in universe['original_universe_refs'].items():
        original = pd.read_csv(verify_ref(reference, ROOT))
        require(sorted(set(actual) - set(original.ts_code)) == universe['outside_original'][name],
                'new-constituent identity changed')
    body = supplement(prior, universe)
    docs_prior = ref(PREP / 'recent-source-docs-v4.json')
    docs = read_json(verify_ref(docs_prior, ROOT))
    docs.update(previous_ref=docs_prior, documentation_tool_operations=55,
        counting=docs['counting'] + ' Added4 official raw field/date verifications for pledge, CYQ, managers and rewards; total55.')
    docs_path = out.with_name('recent-source-docs-v5.json')
    require(not docs_path.exists(), 'documentation record already exists')
    write_json(docs_path, docs)
    inventory_ref = ref(PREP / 'supplemental-feature-source-inventory-v1/inventory.json')
    inventory = read_json(verify_ref(inventory_ref, ROOT))
    body.update(code_ref=ref(__file__), prior_plan_ref=prior_ref, docs_ref=ref(docs_path),
        preparation_source_refs=[prior_ref, prior['code_ref'], universe_ref, universe['weight_ref'],
            *universe['original_universe_refs'].values(), inventory_ref,
            ref(PREP / 'supplemental-feature-source-inventory-v1/alternate-cyq-tables.json'),
            *[r['copied_ref'] for r in inventory['local_audit_refs']]],
        supplemental_preparation_seconds=inventory['seconds'])
    for reference in body['preparation_source_refs']:
        verify_ref(reference, ROOT)
    write_json(out, body)
    print(json.dumps(dict(initial_requests=len(body['requests']), request_counts=body['request_counts'],
        provider_call_bound=4000, preparation_calls=77, plan_ref=ref(out))), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    main(Path(args.out))
