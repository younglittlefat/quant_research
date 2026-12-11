"""Read the current result bytes and verify centrally superseded service accounts."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import json
from pathlib import Path

from quant_research_backtest_service.historical_replacement import read_active_replacement
from quant_research_observatory.data import ObservatoryData

ROOT = Path(__file__).resolve().parent


def pointers_and_reviews(reader, lane):
    pointers, reviews = {}, defaultdict(list)
    with reader.store.connection() as con, con.cursor() as cur:
        cur.execute("""SELECT h.record_key,JSON_EXTRACT(r.body,'$.service_supersessions'),
                       JSON_EXTRACT(r.body,'$.deliveries') FROM qr_head h JOIN qr_record r
                       USING(kind,record_key,revision) WHERE h.kind='research_session'
                       AND h.record_key LIKE %s AND JSON_LENGTH(r.body,'$.service_supersessions')>0""",
                    (lane + '/%',))
        for task, raw, entries in cur.fetchall():
            active = json.loads(raw)
            for cid, ptr in active.items():
                pointers[task, cid] = ptr
            for entry in json.loads(entries):
                cid = entry.get('comparison_id')
                if cid in active and entry.get('economic_review_ref') and entry['status'] == 'completed':
                    assert entry['result_ref'] == active[cid]['result_ref']
                    reviews[task, cid].append(entry['economic_review_ref'])
    return pointers, reviews


def inspect_lane(folder, retry=False):
    scope = json.loads((folder/'scope.json').read_bytes())
    reader = ObservatoryData()
    pointers, reviews = pointers_and_reviews(reader, scope['lane'])

    @lru_cache(maxsize=48)
    def doc(path, sha):
        return json.loads(reader.resolve_ref(dict(path=path, sha256=sha)).read_bytes())

    def read(ref):
        return doc(ref['path'], ref['sha256'])

    def inspect(c):
        cid, ref = c['comparison_id'], c['result_ref']
        rec = dict(comparison_id=cid, strategy_id=c['candidate_id'], result_sha256=ref['sha256'])
        try:
            result = read(ref)
            rec['result_read'] = True
            assert result.get('delivery_comparison_id', cid) == cid
            if c.get('dividend_delivery'):
                vr = result['verified_report']
                review = read(vr)
                assert review['run_id'] == result['service_run_id'] and result['candidate'] == c['dividend_candidate']
                cohort = c['dividend_cohort_key']
                metrics = review['accounts'].get(c['dividend_candidate'], {}).get('normal', {}).get(cohort)
                rec.update(service_run_id=result['service_run_id'], report_sha256=vr['sha256'],
                           role=c['dividend_candidate'], cohort=cohort, normal_summary=bool(metrics),
                           environment=result['environment'])
            elif (c['record_key'],cid) in pointers:
                key = c['record_key'],cid
                _, verified = read_active_replacement(pointers[key], result_ref=ref, comparison_id=cid,
                    lane=c['lane'], task_id=c['run_id'], original_plan_ref=c['plan_ref'],
                    original_review_refs=reviews[key], store=reader.store)
                accounts = verified['accounts']
                rec.update(service_run_id=result['service_run_id'], environment=result['environment'],
                           artifact_ref=result['artifact_ref'], service_roles=len(accounts),
                           service_tables=sum(len(b['tables']) for b in accounts.values()))
            else:
                assert not result.get('service_supersession')
            if result.get('accounts'):
                books = result['accounts']
                role = c['candidate_role']
                if role not in books and role + ':normal' in books:
                    role += ':normal'
                book = books[role]
                rec.update(role=role, account_id=book['account_id'], manifest_sha256=book.get('manifest_sha256'))
            if result.get('artifact_manifest_ref'):
                ref = result['artifact_manifest_ref']
                read(ref)
                rec['manifest_sha256'] = ref['sha256']
            rec['record_status'] = result.get('status',c['status'])
            if result.get('corrected_result_ref'):
                rec['corrected_result_ref'] = result['corrected_result_ref']
        except Exception as exc:
            rec['read_error'] = f'{type(exc).__name__}: {exc}'
        return rec

    output = folder/'readback.json'
    previous = {r['comparison_id']:r for r in json.loads(output.read_bytes())} if retry else {}
    def recover(c):
        old = previous.get(c['comparison_id'], {})
        if old.get('result_sha256') == c['result_ref']['sha256'] and not old.get('read_error'):
            return old
        row = inspect(c)
        if old.get('read_error'):
            row['prior_errors'] = [x for x in (old.get('first_read_error'),old['read_error']) if x]
        return row
    with ThreadPoolExecutor(max_workers=3) as pool:
        out = list(pool.map(recover, scope['comparisons']))
    output.write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    print(folder.name,len(out),Counter(r.get('read_error','OK')[:100] for r in out),flush=True)


if __name__ == '__main__':
    for scope_file in sorted(ROOT.glob('*/scope.json')):
        inspect_lane(scope_file.parent)
