"""Read each current FIRE comparison and verify signed replacements against the central pointer."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from quant_research_backtest_service.historical_replacement import read_active_replacement
from quant_research_observatory.data import ObservatoryData


def replacements(store):
    pointers, reviews = {}, defaultdict(list)
    with store.connection() as con, con.cursor() as cur:
        cur.execute("""SELECT h.record_key, JSON_EXTRACT(r.body,'$.service_supersessions'),
                    JSON_EXTRACT(r.body,'$.deliveries') FROM qr_head h JOIN qr_record r
                    USING (kind,record_key,revision) WHERE h.kind='research_session'
                    AND h.record_key LIKE %s AND JSON_LENGTH(r.body,'$.service_supersessions')>0""",
                    ('bank_fire_cashflow/%',))
        for key, raw, deliveries in cur.fetchall():
            active = json.loads(raw)
            for cid, ptr in active.items():
                pointers[key, cid] = ptr
            for d in json.loads(deliveries):
                cid = d.get('comparison_id')
                if cid in active and d['status'] == 'completed' and d.get('economic_review_ref'):
                    if d['result_ref'] != active[cid]['result_ref']:
                        raise ValueError(f'Delivery and current service pointer differ for {cid}')
                    reviews[key, cid].append(d['economic_review_ref'])
    return pointers, reviews


def inspect(reader, row, pointers, reviews):
    cid = row['comparison_id']
    key = row['record_key'], cid
    entry = dict(comparison_id=cid, strategy_id=row['candidate_id'], result_sha256=row['result_ref']['sha256'],
                 delivery_status=row['status'])
    try:
        result = reader._json(row['result_ref'])
        if result.get('delivery_comparison_id', cid) != cid:
            raise ValueError('Result names a different comparison')
        if result.get('status') == 'blocked' and result.get('corrected_result_ref'):
            corrected = reader._json(result['corrected_result_ref'])
            entry.update(withdrawn=True, reason=result['reason'], corrected_result_ref=result['corrected_result_ref'],
                         corrected_comparison=corrected['delivery_comparison_id'])
            return entry
        books = result.get('accounts') or result.get('account_refs') or {}
        if key in pointers:
            result, verified = read_active_replacement(
                pointers[key], result_ref=row['result_ref'], comparison_id=cid, lane='bank_fire_cashflow',
                task_id=row['run_id'], original_plan_ref=row['plan_ref'], original_review_refs=reviews[key],
                store=reader.store)
            books = verified['accounts']
            entry['service'] = dict(run_id=result['service_run_id'], environment=result['environment'],
                                    build_sha256=result['build_sha256'], artifact_ref=result['artifact_ref'],
                                    roles=len(books), tables=sum(len(b['tables']) for b in books.values()))
        elif result.get('service_supersession'):
            raise ValueError('Missing central service pointer')
        role = row['candidate_role']
        if role not in books and role + ':normal' in books:
            role += ':normal'
        book = books.get(role, {})
        if row['status'] == 'completed' and not book.get('account_id'):
            raise ValueError(f'No candidate account for {role}')
        entry.update(role=role, account_id=book.get('account_id'), manifest_sha256=book.get('manifest_sha256'),
                     computation_files=book.get('identity', {}).get('computation_files', {}))
    except (RuntimeError, OSError, ValueError) as exc:
        entry['error'] = str(exc)
    return entry


if __name__ == '__main__':
    here = Path(__file__).resolve().parent
    scope = json.loads((here / 'scope.json').read_bytes())
    reader = ObservatoryData()
    pointers, reviews = replacements(reader.store)
    with ThreadPoolExecutor(max_workers=3) as workers:
        rows = list(workers.map(lambda r: inspect(reader, r, pointers, reviews), scope['comparisons']))
    (here / 'result-readback.json').write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
    print(Counter((r['delivery_status'], 'error' if 'error' in r else 'verified') for r in rows))
