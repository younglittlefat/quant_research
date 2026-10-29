"""Read-only batch workload accounting; no trading or gate decisions."""
from collections import Counter
import json
from pathlib import Path

from quant_research.continuity.cell_spec import pinned


def read(ref):
    return json.loads(pinned(ref).read_bytes())


def connection_counts(store, before=None):
    values = getattr(store, 'measurements', None)
    if not isinstance(values, dict) or 'connections' not in values:
        return dict(available=False, connections=None,
                    scope='This backend exposes no physical MySQL connection counter; not assumed zero.')
    total = values['connections']
    result = dict(available=True, connections=total,
        scope='This parent CentralStore instance; independent worker connections are not included.',
        single_digit=total < 10, batch_scope_active=store.batch_connections_active)
    if values.get('cas_sharing_events'):
        result['cas_sharing_events'] = list(values['cas_sharing_events'])
        result['cas_sharing_wait_seconds'] = values.get('cas_sharing_wait_seconds', 0.)
    if before is not None and before.get('available'):
        result['created_in_stage'] = total-before['connections']
    return result


def workload(computed_ref, preparation_ref, *, original_compute_root=None):
    computed, preparation = read(computed_ref), read(preparation_ref)
    root = Path(original_compute_root) if original_compute_root is not None else Path(computed_ref['path']).parent
    contract = read(preparation['contract_ref'])
    contracts = {row['item']: row for row in contract['rows']}
    rows, fresh, requested = [], {}, {}
    unknown = []
    for cell in preparation['cells']:
        item = cell['item']
        folder = root/'items'/item
        clock_path = folder/'M-clock.json'
        if not clock_path.is_file():
            unknown.append(dict(item=item, reason='No successful M clock; partial/failed work is not guessed.'))
            continue
        summary_path = folder/'summary.json'
        if summary_path.is_file():
            result_path = Path(json.loads(summary_path.read_bytes())['result_ref']['path'])
        else:
            lane = read(contracts[item]['request_ref'])['lane']
            result_path = root/'M'/item/'campaign'/lane/'items'/cell['execution_item_id']/'result.json'
        pool_path = result_path.parent/'provider-pool-run.json'
        if not pool_path.is_file():
            unknown.append(dict(item=item, reason='Original pool result unavailable; fresh/cache mix unknown.'))
            continue
        pool = json.loads(pool_path.read_bytes())
        sessions = contracts[item]['sessions']
        accounts, reused, actual_fresh, models = {}, set(), set(), Counter()
        for job in pool['results']:
            assert job['status'] == 'completed'
            worker = read(job['result_ref'])
            models[worker['model_key']] += 1
            for value in worker['accounts'].values():
                identity = value['account_id']
                assert type(value['reused']) is bool
                accounts[identity] = sessions
                (reused if value['reused'] else actual_fresh).add(identity)
        assert not reused.intersection(actual_fresh), 'Same-cell cache status must be unambiguous'
        seconds = json.loads(clock_path.read_bytes())['wall_seconds']
        days = sessions*len(accounts)
        fresh_days = sessions*len(actual_fresh)
        rows.append(dict(item=item, M_seconds=seconds, sessions=sessions,
            requested_distinct_NI=len(accounts), newly_computed_NI=len(actual_fresh), reused_NI=len(reused),
            requested_NI_days=days, newly_computed_NI_days=fresh_days,
            M_seconds_per_requested_NI_day=seconds/days if days else None,
            M_seconds_per_new_NI_day=seconds/fresh_days if fresh_days else None,
            model_job_counts=dict(models)))
        for identity in accounts:
            assert identity not in requested or requested[identity] == sessions
            requested[identity] = sessions
        for identity in actual_fresh:
            assert identity not in fresh, 'Successful original NI must not be recomputed across cells'
            fresh[identity] = sessions
    seconds = sum(row['M_seconds'] for row in rows)
    return dict(schema='native_batch_original_M_workload_observation_v1',
        computed_ref=computed_ref, preparation_ref=preparation_ref, cells=rows,
        unknown_work=unknown, M_seconds_sum=seconds,
        logical_requested_NI_days=sum(row['requested_NI_days'] for row in rows),
        distinct_requested_NI=len(requested), distinct_requested_NI_days=sum(requested.values()),
        newly_computed_NI=len(fresh), newly_computed_NI_days=sum(fresh.values()),
        M_seconds_per_new_NI_day=seconds/sum(fresh.values()) if fresh else None,
        interpretation='Compare lane/model/cohort and fresh/cache mix. Work-normalized increase is a performance candidate, not proof of its cause; no gate/baseline/counter is changed.',
        performance_gate_action='record_only')
