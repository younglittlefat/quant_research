"""Reconcile the frozen source IDs against live references; keep full gaps off Git."""
from collections import Counter
from pathlib import Path
import json
import subprocess

from quant_research.adapters.central import CentralStore, check, encoded
from quant_research.adapters.storage import read_json, write_json
from migrate_storage import ROOT, OLD, LANES


def main():
    store=CentralStore();base=ROOT/'artifacts/storage-v1';report=ROOT/'reports/storage-v1'
    backup=Path('D:/bt_shared_data/quant_research/storage-v1')
    frozen=read_json(base/'plan-v2.json');initial=read_json(base/'migration.json')
    failed={e['sha256']:e.get('errors',[]) for e in initial['gaps'] if 'entries' in e}
    expected=[e for e in frozen['entries'] if e['source_system']=='backtesting']
    current={};lanes={};catalog={}
    with store.connection() as con,con.cursor() as c:
        c.execute('SELECT sha256,uri,byte_size FROM qr_object')
        catalog={d:{'uri':u,'byte_size':n} for d,u,n in c.fetchall()}
        for table in ['research_artifact_blob_ref','research_artifact_document']:
            ids=[e['id'] for e in expected if e['table']==table]
            for start in range(0,len(ids),500):
                chunk=ids[start:start+500]
                c.execute(f'SELECT id,object_uri,sha256 FROM {table} WHERE id IN ('+','.join(['%s']*len(chunk))+')',chunk)
                current.update({(table,i):(u,d) for i,u,d in c.fetchall()})
        c.execute('SELECT run_id,strategy_family FROM research_artifact_run WHERE strategy_family IN ('+','.join(['%s']*len(LANES))+')',LANES)
        lanes=dict(c.fetchall())
    counts={lane:Counter() for lane in LANES};gaps=[];samples={}
    for e in expected:
        row=current.get((e['table'],e['id']));digest=e['sha256'];lane=lanes[e['run_id']]
        check(row and row[1]==digest,'legacy source identity changed')
        counts[lane]['total_references']+=1
        if digest in catalog and row[0]==catalog[digest]['uri']:
            counts[lane]['archived_references']+=1
        else:
            check(row[0]==e['old_uri'],'unexplained reference URI change')
            reason='source_content_changed' if digest in failed else 'source_missing_or_unidentified'
            counts[lane][reason]+=1;gaps.append({**e,'lane':lane,'reason':reason,'copy_errors':failed.get(digest,[])})
    gap_path=backup/'remaining-gaps.json';write_json(gap_path,{'plan_sha256':frozen['sha256'],'entries':gaps})
    gap_object=store.stage_object(gap_path);store.register_objects([gap_object])
    # Exercise the original reader in its own environment, using external CSVs.
    with store.connection() as con,con.cursor() as c:
        for lane in LANES:
            c.execute('SELECT d.run_id,d.logical_name FROM research_artifact_document d JOIN research_artifact_run r ON r.run_id=d.run_id '
                'WHERE r.strategy_family=%s AND d.object_uri LIKE %s AND d.content_format=%s AND d.content_json IS NULL '
                'AND (d.content_text IS NULL OR d.content_text=%s) AND d.byte_size>64 ORDER BY d.byte_size ASC LIMIT 1',
                (lane,'bt-archive://quant_research/%','csv',''))
            row=c.fetchone();check(row,'no external CSV sample for lane')
            result=subprocess.run(['D:/miniconda3/envs/backtesting/python.exe','-B','-m','scripts.research_artifacts.query_repository',
                'table',row[0],row[1],'--head','1'],cwd=OLD,capture_output=True,text=True,encoding='utf-8')
            log=base/('legacy-reader-'+lane+'.log');log.write_text(result.stdout+result.stderr,encoding='utf-8')
            check(result.returncode==0 and 'bt-archive://quant_research/' in result.stdout,'original reader failed; inspect scoped log')
            samples[lane]={'run_id':row[0],'logical_name':row[1],'status':'passed'}
    recovery=read_json(report/'git-recovery.json')
    result={'plan_sha256':frozen['sha256'],'legacy_references':len(expected),
        'archived_legacy_references':sum(c['archived_references'] for c in counts.values()),
        'remaining_reference_gaps':len(gaps),'remaining_unique_hashes':len({e['sha256'] for e in gaps if e['sha256']}),
        'per_lane':{k:dict(v) for k,v in counts.items()},'gap_inventory':gap_object,
        'local_gap_inventory':str(gap_path),'git_recovered_objects':recovery['recovered_objects'],
        'original_reader_samples':samples,'source_files_deleted':0,
        'interpretation':'Reference counts are not unique files or lost runs. Unavailable external bytes do not invalidate all inline history.',
        'catalog_objects_at_audit':len(catalog),'catalog_bytes_at_audit':sum(o['byte_size'] for o in catalog.values())}
    write_json(report/'migration-final.json',result);print(encoded(result),flush=True)


if __name__=='__main__':main()
