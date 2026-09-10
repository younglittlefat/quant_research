"""Explain the sealed storage cutoff using unique hashes, not reference totals."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import zipfile

from quant_research.adapters.central import CentralStore, check, encoded
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.core.experiment import canonical_hash


def main():
    root=Path(__file__).resolve().parents[1];backup=Path('D:/bt_shared_data/quant_research/storage-v1')
    receipt=read_json(root/'reports/storage-v1/release.json')
    snapshots=list(backup.glob('final-catalog-*.json'))
    snapshot_path=next(p for p in snapshots if file_hash(p)==receipt['catalog_snapshot']['sha256'])
    snapshot=read_json(snapshot_path);plan=read_json(backup/'plan-v2.json')
    check(canonical_hash({k:v for k,v in snapshot.items() if k!='sha256'})==snapshot['sha256'],'catalog identity differs')
    check(canonical_hash({k:v for k,v in plan.items() if k!='sha256'})==plan['sha256'],'plan identity differs')
    objects={digest:{'bytes':size,'uri':uri} for digest,size,uri in snapshot['tables']['object']}
    all_hashes=set(objects);groups=defaultdict(set);sources=defaultdict(list)
    for entry in plan['entries']:
        digest=entry.get('sha256')
        if digest in objects:
            groups[entry['source_system']].add(digest);sources[digest].append(entry)
    old=groups['backtesting'];new=groups['quant-research'];archives=groups['quant-archive']
    shared=old & new
    exclusive={'backtesting_only':old-new-archives,'shared_old_and_new':shared-archives,
        'quant_research_only':new-old-archives,'historical_zip_archives':archives,
        'migration_and_other_metadata':all_hashes-old-new-archives}
    check(sum(map(len,exclusive.values()))==len(objects),'categories overlap')
    summarize=lambda hashes:{'unique_objects':len(hashes),'bytes':sum(objects[h]['bytes'] for h in hashes)}
    store=CentralStore()
    with store.connection() as con,con.cursor() as c:
        lanes=plan['lanes']
        c.execute('SELECT run_id,strategy_family,run_type FROM research_artifact_run WHERE strategy_family IN ('+','.join(['%s']*len(lanes))+')',lanes)
        runs={r:{'lane':lane,'run_type':kind} for r,lane,kind in c.fetchall()}
    lane_hashes=defaultdict(set);lane_runs=defaultdict(set);lane_refs=Counter();table_refs=Counter()
    for entry in plan['entries']:
        if entry['source_system']=='backtesting' and entry.get('sha256') in objects:
            lane=runs[entry['run_id']]['lane'];lane_hashes[lane].add(entry['sha256']);lane_runs[lane].add(entry['run_id'])
            lane_refs[lane]+=1;table_refs[entry['table']]+=1
    legacy_types=defaultdict(set);new_folders=defaultdict(set)
    for digest in old:
        entry=next(e for e in sources[digest] if e['source_system']=='backtesting')
        legacy_types[Path(entry['path'] or entry['logical_name']).suffix.lower() or '(none)'].add(digest)
    for digest in new:
        entry=next(e for e in sources[digest] if e['source_system']=='quant-research')
        parts=Path(entry['relative']).parts;new_folders['/'.join(parts[:2])].add(digest)
    top=[]
    for digest in sorted(old,key=lambda h:objects[h]['bytes'],reverse=True)[:12]:
        entry=next(e for e in sources[digest] if e['source_system']=='backtesting')
        top.append({'sha256':digest,'bytes':objects[digest]['bytes'],'lane':runs[entry['run_id']]['lane'],
                    'run_id':entry['run_id'],'logical_name':entry['logical_name'],'source_path':entry['path']})
    run_types=Counter(r['run_type'] for r in runs.values())
    zip_overlap=[]
    for digest in sorted(archives):
        path=sources[digest][0]['path']
        with zipfile.ZipFile(path) as z:
            if 'ARCHIVE_CONTENTS.json' not in z.namelist():continue
            index=json.loads(z.read('ARCHIVE_CONTENTS.json'))['files']
            matched=[name for name,item in index.items() if item['sha256'] in objects]
            zip_overlap.append({'archive':path,'indexed_members':len(index),'members_also_in_cas':len(matched),
                'matched_uncompressed_bytes':sum(z.getinfo(n).file_size for n in matched),
                'matched_compressed_bytes':sum(z.getinfo(n).compress_size for n in matched)})
    result={'scope':'Exact catalog cutoff used by the 20.40 GB report; subsequent release ZIP and snapshots are separate.',
        'catalog_snapshot_sha256':receipt['catalog_snapshot']['sha256'],'plan_sha256':plan['sha256'],
        'catalog_total':summarize(all_hashes),'disjoint_storage_categories':{k:summarize(v) for k,v in exclusive.items()},
        'legacy':{'archived_references':sum(lane_refs.values()),'reference_tables':dict(table_refs),
            'unique_hashes':len(old),'runs_with_archived_external_refs':len(set().union(*lane_runs.values())),
            'registered_runs_now':len(runs),'registered_run_types_now':dict(run_types),
            'per_lane':{lane:{**summarize(lane_hashes[lane]),'archived_references':lane_refs[lane],
                'runs_with_archived_external_refs':len(lane_runs[lane]),'registered_runs_now':sum(r['lane']==lane for r in runs.values())} for lane in lanes},
            'formats':{k:summarize(v) for k,v in legacy_types.items()},'largest_objects':top},
        'new_framework_scattered_files':summarize(new),'new_framework_folders':{k:summarize(v) for k,v in new_folders.items()},
        'historical_zip_archives':[{'path':sources[h][0]['path'],**objects[h],'sha256':h} for h in sorted(archives)],
        'zip_member_overlap_from_indexes':zip_overlap,
        'structured_memory':{'record_json_bytes':sum(len(r[3].encode('utf-8')) for r in snapshot['tables']['record'] if r[0]=='memory'),
            'learning_event_json_bytes':sum(len(r[2].encode('utf-8')) for r in snapshot['tables']['event'])},
        'limits':['Lane hash sets can overlap; do not add lane bytes as physical bytes.',
            'CAS deduplicates identical file bytes, not equivalent CSV/Parquet encodings or ZIP members versus unpacked files.',
            'Archive bytes exclude retained original local copies and database physical overhead. Runs include probes, batches and reviews, not independent strategies.']}
    previous=read_json(root/'reports/storage-v1/migration-final.json')
    check(result['catalog_total']['bytes']==previous['catalog_bytes_at_audit'],'cutoff byte total differs')
    check(result['legacy']['archived_references']==previous['archived_legacy_references'],'legacy reference total differs')
    write_json(root/'reports/storage-v1/volume-breakdown.json',result)
    print(encoded({k:result[k] for k in ['catalog_total','disjoint_storage_categories','new_framework_scattered_files','structured_memory']}))
    print(encoded(result['legacy']))
    print(encoded({'new_framework_folders':result['new_framework_folders'],'archives':result['historical_zip_archives']}))
    print(encoded({'zip_member_overlap':zip_overlap}))


if __name__=='__main__':main()
