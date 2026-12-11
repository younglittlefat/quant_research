"""Restore only the two proven byte identities; retain every other exact gap."""
from pathlib import Path
import hashlib
from datetime import datetime, timezone

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.core.experiment import EvidenceError

ROOT=Path.cwd().resolve();ART=ROOT/'artifacts/round6-onboarding';REPORT=ROOT/'reports/round6-onboarding'

def restore_bytes(source, destination, expected_source_sha256, expected_sha256, *, crlf=False):
    source=Path(source);destination=Path(destination)
    if file_hash(source) != expected_source_sha256:
        raise EvidenceError('history_repair','observed source version changed',path=str(source))
    raw=source.read_bytes()
    if crlf:
        if b'\r' in raw:
            raise EvidenceError('history_repair','expected observed LF-only source')
        raw=raw.replace(b'\n',b'\r\n')
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise EvidenceError('history_repair','recovered bytes differ from old registered identity')
    destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.exists() and destination.read_bytes()!=raw:
        raise EvidenceError('history_repair','refuse to overwrite different recovered evidence')
    destination.write_bytes(raw)
    return {'source_path':str(source),'source_sha256':expected_source_sha256,
            'restored_path':str(destination),'restored_sha256':expected_sha256,
            'bytes':len(raw),'transformation':'LF to CRLF only; entire old SHA matched' if crlf else 'exact unchanged bytes'}

def main():
    store=CentralStore();results=[]
    probes=read_json(ART/'exact-document-probe.json')
    paths=read_json(ART/'shared-path-probe.json')
    for record,path_record in zip(probes,paths):
        old=record['original'];row={'original':old,'observed_at_utc':datetime.now(timezone.utc).isoformat()}
        if old['sha256']:
            with store.connection() as con,con.cursor() as cursor:
                cursor.execute('SELECT sha256,object_uri,byte_size FROM research_artifact_document WHERE run_id=%s AND logical_name=%s',
                               (old['run_id'],old['logical_name']))
                identity,uri,size=cursor.fetchone()
            assert identity==old['sha256']
            available=next((p for p in path_record['paths'] if p['exists']),None)
            if available:
                repair=restore_bytes(available['path'],ART/'recovered'/old['run_id']/Path(available['path']).name,
                                     available['sha256'],identity,crlf=available['sha256']!=identity)
                assert repair['bytes']==size
                obj=store.stage_object(repair['restored_path'],identity)
                obj['sources']=[uri,available['path']]
                store.register_objects([obj])
                restored=store.legacy_document(old['run_id'],old['logical_name'])
                assert restored['sha256']==identity and file_hash(restored['path'])==identity
                row.update(status='restored_exact_old_sha',repair=repair,readback=restored)
            else:
                try: store.legacy_document(old['run_id'],old['logical_name'])
                except EvidenceError as exc: row.update(status='unresolved_original_bytes',reason=exc.reason)
                else: raise AssertionError('unplanned restoration observed; refresh evidence before deciding')
        else:
            try: store.legacy_document(old['run_id'],old['logical_name'])
            except EvidenceError as exc: row.update(status='unregistered_logical_name',reason=exc.reason)
            else: raise AssertionError('new original appeared; inspect explicitly')
        results.append(row)
    # Use the same bounded lexical scope as the original AER observation.
    search=store.legacy_search(query='月末',lane='adaptive_etf_rotation',limit=10)
    write_json(REPORT/'history-after-search.json',search)
    write_json(REPORT/'history-repair.json',{'observed_at_utc':datetime.now(timezone.utc).isoformat(),
        'scope':'exact ten AER registered SHA identities and three trend missing logical names; no whole-corpus download',
        'legacy_index_mutations':0,'economic_ledger_mutations':0,'results':results,
        'restored':sum(r['status']=='restored_exact_old_sha' for r in results),
        'remaining':sum(r['status']!='restored_exact_old_sha' for r in results),
        'search_external_scan':search['external_scan']})
    print({'restored':sum(r['status']=='restored_exact_old_sha' for r in results),
           'remaining':sum(r['status']!='restored_exact_old_sha' for r in results),
           'external_scan':{k:v for k,v in search['external_scan'].items() if k in ('selected_documents','searched_documents','eligible_scope_complete')}})

if __name__=='__main__': main()
