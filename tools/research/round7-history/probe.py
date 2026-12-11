"""Read only the thirteen registered Round7 historical evidence gaps."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json

ROOT = Path.cwd().resolve()
ART = ROOT / 'artifacts/round7-history'
REPORT = ROOT / 'reports/round7-history'


def items():
    old = read_json(ROOT / 'reports/round6-onboarding/history-repair.json')
    rows = []
    for r in old['results']:
        if r['status'] == 'restored_exact_old_sha':
            continue
        item = dict(r['original'])
        item['lane'] = 'trend_following' if 'trend_' in item['run_id'] else 'adaptive_etf_rotation'
        rows.append(item)
    for number, sha in [(10, 'e9d2149ea89874908353871192a9efae5fdb8765732e22819d2d7d8b64156796'),
                        (11, 'ab23c5d8ff463d812db44634b03adf0bc06941fdfc3360ab423b23a4e5769644')]:
        rows.append({'run_id': f'20260618_equity_market_neutral_iter{number}_research_retrospective',
                     'logical_name': 'artifact_paths/mechanism_cards', 'sha256': sha,
                     'lane': 'equity_market_neutral', 'reason': 'legacy document missing or size differs from archive'})
    assert len(rows) == 13
    return rows


def select(cursor, sql, args):
    cursor.execute(sql, args)
    cols = [v[0] for v in cursor.description]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]


def safe_document(row):
    out = dict(row)
    for field in ('content_json', 'content_text'):
        body = out.pop(field, None)
        if body is None:
            out[field + '_bytes'] = None
            continue
        raw = body.encode('utf-8') if isinstance(body, str) else bytes(body)
        digest = hashlib.sha256(raw).hexdigest()
        target = ART / 'inline-probes' / row['run_id'] / (digest + '.raw')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        out[field + '_bytes'] = {'path': str(target), 'byte_size': len(raw), 'sha256': digest,
                                'matches_registered': digest == row['sha256'] and len(raw) == row['byte_size']}
    return out


def economic_snapshot(store):
    # Read-only hashes of non-FIRE heads/streams; no account payloads or writes.
    lanes = ['adaptive_etf_rotation', 'trend_following', 'equity_market_neutral']
    with store.connection() as con, con.cursor() as cur:
        heads = select(cur, 'SELECT kind,record_key,revision FROM qr_head WHERE '
                       + ' OR '.join(['record_key LIKE %s'] * len(lanes)) + ' ORDER BY kind,record_key',
                       tuple('%' + x + '%' for x in lanes))
        streams = select(cur, 'SELECT stream_key,COUNT(*) AS events,MAX(seq) AS last_seq FROM qr_event WHERE '
                         + ' OR '.join(['stream_key LIKE %s'] * len(lanes)) + ' GROUP BY stream_key ORDER BY stream_key',
                         tuple('%' + x + '%' for x in lanes))
    return {'heads': heads, 'streams': streams}


def main():
    store = CentralStore()
    ART.mkdir(parents=True, exist_ok=True)
    write_json(ART / 'economic-before.json', economic_snapshot(store))
    output = []
    with store.connection() as con, con.cursor() as cursor:
        for item in items():
            run, logical, sha = item['run_id'], item['logical_name'], item.get('sha256')
            row = {'original': item}
            row['run'] = select(cursor, 'SELECT run_id,source_path,code_commit,metadata_json FROM research_artifact_run WHERE run_id=%s', (run,))
            # All names within this exact run are needed to establish aliases and absent names.
            docs = select(cursor, 'SELECT run_id,logical_name,content_format,content_json,content_text,object_uri,sha256,byte_size,metadata_json FROM research_artifact_document WHERE run_id=%s ORDER BY logical_name', (run,))
            row['documents'] = [safe_document(d) for d in docs]
            row['blobs'] = select(cursor, 'SELECT run_id,logical_name,object_uri,sha256,byte_size,metadata_json FROM research_artifact_blob_ref WHERE run_id=%s ORDER BY logical_name', (run,))
            if sha:
                row['same_sha_documents'] = [safe_document(d) for d in select(cursor, 'SELECT run_id,logical_name,content_format,content_json,content_text,object_uri,sha256,byte_size,metadata_json FROM research_artifact_document WHERE sha256=%s', (sha,))]
                row['same_sha_blobs'] = select(cursor, 'SELECT run_id,logical_name,object_uri,sha256,byte_size,metadata_json FROM research_artifact_blob_ref WHERE sha256=%s', (sha,))
                row['cas_registration'] = select(cursor, 'SELECT * FROM qr_object WHERE sha256=%s', (sha,))
                row['source_registrations'] = select(cursor, 'SELECT sha256,source_path FROM qr_source WHERE sha256=%s', (sha,))
                p = store.object_path(sha)
                row['cas_path'] = {'path': str(p), 'exists': p.is_file(), 'sha256': file_hash(p) if p.is_file() else None}
            output.append(row)
    write_json(ART / 'exact-catalog.json', {'observed_at_utc': datetime.now(timezone.utc).isoformat(), 'items': output})
    for row in output:
        original = row['original']
        exact = [d for d in row['documents'] if d['logical_name'] == original['logical_name']]
        print(json.dumps({'run': original['run_id'], 'registered': exact, 'document_names': [d['logical_name'] for d in row['documents']], 'blob_count': len(row['blobs'])}, ensure_ascii=False))


if __name__ == '__main__':
    main()
